package com.hdy4567.geminiwidget.core.orca

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONException
import org.json.JSONObject
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Socket
import java.net.URI
import java.util.concurrent.TimeUnit

/** Talks to tools/orca-board in the Linux VM; Android forwards the VM's port to its own 127.0.0.1. */
class OrcaClient(private val key: String, private val base: String = "http://127.0.0.1:7010") {
    /** It answered, but not with what was asked for: 403 wrong key, 503 Orca is closed, 409 Orca refused. */
    class Refused(val code: Int, val reason: String) : Exception("$code $reason")

    /** Whether the VM runs right now. While it is off nobody listens on the port, so the no comes at once. */
    fun listening(): Boolean = runCatching { Socket().use { it.connect(URI(base).run { InetSocketAddress(host, port) }, 500) } }.isSuccess

    /** Waits up to 25 seconds for a board that differs from [seen]; without [seen] it answers at once. */
    fun board(seen: String = ""): OrcaBoard = OrcaBoard.parse(call(Request.Builder().url("$base/board?seen=$seen")))

    fun post(path: String, body: JSONObject): JSONObject =
        call(Request.Builder().url(base + path).post(body.toString().toRequestBody("application/json".toMediaType())))

    private fun call(request: Request.Builder): JSONObject =
        HTTP.newCall(request.header("Authorization", "Bearer $key").build()).execute().use { r ->
            val body = try {
                JSONObject(r.body?.string().orEmpty())
            } catch (e: JSONException) {
                throw IOException("not the board", e)
            }
            if (!r.isSuccessful) throw Refused(r.code, body.optString("error"))
            body
        }

    private companion object {
        val HTTP = OkHttpClient.Builder().connectTimeout(3, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build()
    }
}
