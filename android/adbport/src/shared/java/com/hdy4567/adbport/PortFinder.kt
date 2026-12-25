package com.hdy4567.adbport

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withTimeoutOrNull
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.util.logging.Logger

/** 무선 디버깅이 mDNS로 알리는 포트 중 이 기기의 것을 찾는다. app 모듈(Orca의 탭 목록)도 이 파일을 함께 컴파일한다. */
object PortFinder {
    private val log = Logger.getLogger("adbport")
    private const val SERVICE = "_adb-tls-connect._tcp"

    suspend fun find(context: Context, timeoutMs: Long): Int? = withTimeoutOrNull(timeoutMs) {
        announced(context)
            // 껐다 켠 직후에는 예전 포트가 mDNS 캐시에 남아 있을 수 있어 실제로 열려 있는지도 본다.
            .map { info -> info.port.takeIf { it > 0 && isMine(info) && isOpen(it) } }
            .flowOn(Dispatchers.IO)
            .first { it != null }
    }

    private fun isMine(info: NsdServiceInfo): Boolean {
        val mine = NetworkInterface.getNetworkInterfaces().asSequence()
            .flatMap { it.inetAddresses.asSequence() }
            .mapNotNull { it.address?.toList() }.toSet()
        return info.hostAddresses.any { it.address.toList() in mine }
    }

    private fun isOpen(port: Int): Boolean = runCatching {
        Socket().use { it.connect(InetSocketAddress("127.0.0.1", port), 500) }
    }.isSuccess

    private fun announced(context: Context): Flow<NsdServiceInfo> = callbackFlow {
        val nsd = context.getSystemService(NsdManager::class.java)
        val executor = context.mainExecutor
        val watching = mutableListOf<NsdManager.ServiceInfoCallback>()

        val discovery = object : NsdManager.DiscoveryListener {
            override fun onServiceFound(found: NsdServiceInfo) {
                val callback = object : NsdManager.ServiceInfoCallback {
                    override fun onServiceUpdated(info: NsdServiceInfo) { trySend(info) }
                    override fun onServiceLost() = Unit
                    override fun onServiceInfoCallbackUnregistered() = Unit
                    override fun onServiceInfoCallbackRegistrationFailed(errorCode: Int) {
                        log.warning("mdns resolve failed code=$errorCode")
                    }
                }
                synchronized(watching) { watching += callback }
                runCatching { nsd.registerServiceInfoCallback(found, executor, callback) }
                    .onFailure { log.warning("mdns resolve error $it") }
            }

            override fun onStartDiscoveryFailed(type: String, errorCode: Int) {
                log.warning("mdns discovery failed code=$errorCode")
                close()
            }

            override fun onServiceLost(info: NsdServiceInfo) = Unit
            override fun onDiscoveryStarted(type: String) = Unit
            override fun onDiscoveryStopped(type: String) = Unit
            override fun onStopDiscoveryFailed(type: String, errorCode: Int) = Unit
        }

        nsd.discoverServices(SERVICE, NsdManager.PROTOCOL_DNS_SD, discovery)
        awaitClose {
            runCatching { nsd.stopServiceDiscovery(discovery) }
            synchronized(watching) { watching.toList() }
                .forEach { runCatching { nsd.unregisterServiceInfoCallback(it) } }
        }
    }
}
