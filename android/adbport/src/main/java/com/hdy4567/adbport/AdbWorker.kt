package com.hdy4567.adbport

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.provider.Settings
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.concurrent.TimeUnit

/** 껐다 켜기(restart)와 현재 상태 읽기(refresh)를 한 번에 하나씩 처리한다. */
class AdbWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val mode = inputData.getString(MODE)
        try {
            lock.withLock { if (mode == RESTART) restart() else refresh() }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            log.warning("$mode error $e")
            fail("실패")
        }
        if (mode == WATCH) watch(applicationContext, ExistingWorkPolicy.APPEND_OR_REPLACE)
        return Result.success()
    }

    private suspend fun restart() {
        val wasOn = isOn()
        log.info("restart begin on=$wasOn")
        if (applicationContext.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) !=
            PackageManager.PERMISSION_GRANTED
        ) return fail("권한")
        if (!hasWifi()) return fail("Wi-Fi")

        if (wasOn) {
            setOn(false)
            show(UiStore.state(applicationContext).value.text, Phase.DRAIN)
            delay(1_500)
        }

        setOn(true)
        show("·····", Phase.FILL)
        delay(1_100)
        val port = PortFinder.find(applicationContext, 15_000)
        log.info("restart end on=${isOn()} port=$port")
        // Wi-Fi가 없거나 처음 쓰는 네트워크를 허용하지 않으면 시스템이 다시 끈다.
        if (port == null) return fail("실패")
        show("$port", Phase.FINISH)
        delay(600)
        show("$port", Phase.ON)
    }

    private suspend fun refresh() {
        if (!isOn()) {
            log.info("refresh on=false")
            return show(NO_PORT, Phase.OFF)
        }
        val port = PortFinder.find(applicationContext, 8_000)
        log.info("refresh on=true port=$port")
        if (port != null) show("$port", Phase.ON) else show(NO_PORT, Phase.WAIT)
    }

    private suspend fun show(text: String, phase: Phase) =
        UiStore.show(applicationContext, Ui(text, phase))

    private suspend fun fail(reason: String) {
        log.warning("fail $reason")
        show(reason, Phase.ERROR)
    }

    private fun isOn() = Settings.Global.getInt(applicationContext.contentResolver, ADB_WIFI, 0) == 1

    private fun setOn(on: Boolean) {
        val ok = Settings.Global.putInt(applicationContext.contentResolver, ADB_WIFI, if (on) 1 else 0)
        log.info("set on=$on ok=$ok")
    }

    @Suppress("DEPRECATION") // VPN이 기본 네트워크여도 Wi-Fi를 찾으려면 전체 목록이 필요하다.
    private fun hasWifi(): Boolean {
        val cm = applicationContext.getSystemService(ConnectivityManager::class.java)
        return cm.allNetworks.any {
            cm.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        }
    }

    companion object {
        private const val ADB_WIFI = "adb_wifi_enabled"
        private const val MODE = "mode"
        private const val RESTART = "restart"
        private const val REFRESH = "refresh"
        private const val WATCH = "watch"
        private val lock = Mutex()

        /** 연달아 눌러도 진행 중인 한 번만 돈다. */
        fun restart(context: Context) = enqueueNow(context, RESTART)

        fun refresh(context: Context) = enqueueNow(context, REFRESH)

        private fun enqueueNow(context: Context, mode: String) {
            val request = OneTimeWorkRequestBuilder<AdbWorker>()
                .setInputData(workDataOf(MODE to mode))
                .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork(mode, ExistingWorkPolicy.KEEP, request)
        }

        /** 설정 화면 등 위젯 밖에서 무선 디버깅이 바뀌면 깨어나 refresh하고, 다시 감시를 건다. */
        fun watch(context: Context, policy: ExistingWorkPolicy = ExistingWorkPolicy.KEEP) {
            val constraints = Constraints.Builder()
                .addContentUriTrigger(Settings.Global.getUriFor(ADB_WIFI), false)
                .setTriggerContentUpdateDelay(1, TimeUnit.SECONDS)
                .setTriggerContentMaxDelay(5, TimeUnit.SECONDS)
                .build()
            val request = OneTimeWorkRequestBuilder<AdbWorker>()
                .setInputData(workDataOf(MODE to WATCH))
                .setConstraints(constraints)
                .build()
            // 기본은 이미 걸려 있으면 그대로 둔다. 워커가 스스로 다시 걸 때는 자신을 취소하지 않게 뒤에 잇는다.
            WorkManager.getInstance(context).enqueueUniqueWork(WATCH, policy, request)
        }

        fun stopWatching(context: Context) {
            WorkManager.getInstance(context).cancelUniqueWork(WATCH)
        }
    }
}
