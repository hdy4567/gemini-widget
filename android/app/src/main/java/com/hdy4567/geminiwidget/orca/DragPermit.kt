package com.hdy4567.geminiwidget.orca

import android.app.Activity
import android.app.Instrumentation
import android.app.UiAutomation
import android.graphics.Rect
import android.os.Bundle
import android.os.Process
import android.provider.Settings
import android.util.Log
import com.hdy4567.adbport.PortFinder
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.window.Bounds
import com.hdy4567.geminiwidget.window.DropCatcher
import com.hdy4567.geminiwidget.window.Windows
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * Android tells only windows with a mark of the system about dragged tabs and app icons. Over wireless debugging the VM
 * starts this, which borrows the permission of the debugging shell for the moment in which [DropCatcher] adds its
 * window. The mark then stays on that window for as long as the app runs, also after wireless debugging is off again.
 */
class DragPermit : Instrumentation() {
    override fun onCreate(arguments: Bundle?) = start()

    override fun onStart() {
        val done = runCatching {
            val shell = getUiAutomation(UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES or UiAutomation.FLAG_DONT_USE_ACCESSIBILITY)
            shell.adoptShellPermissionIdentity("android.permission.MANAGE_ACTIVITY_TASKS", "android.permission.SYSTEM_APPLICATION_OVERLAY")
            var failed: Throwable? = null
            try {
                runOnMainSync { failed = runCatching { DropCatcher.add() }.exceptionOrNull() }
            } finally {
                shell.dropShellPermissionIdentity()
            }
            failed?.let { throw it }
        }.onFailure { Log.w("orca", "drags stay hidden", it) }
        finish(if (done.isSuccess) Activity.RESULT_OK else Activity.RESULT_CANCELED, Bundle())
    }

    /** What was found on the home screen: the [app] that was asked for, and what [covers] the widget, in pixels. */
    class Home(val app: OrcaItem?, val covers: List<Rect>)

    companion object {
        private const val FIRST_PAUSE = 60_000L
        private var asking = false
        private var pause = FIRST_PAUSE
        private var askAgainAt = 0L
        private var wasOn = false

        /** Port of wireless debugging when it was last looked for; the VM checks it. */
        @Volatile
        var port = 0
            private set

        private var lookedAt = 0L

        /** Nothing tells when the widget is put elsewhere, so its place is only trusted for a while. */
        val mayHaveMoved get() = debugging && System.currentTimeMillis() - lookedAt > 60_000

        private val user get() = Process.myUid() / 100_000

        /** Hidden setting; if it can't be read, asking finds out. */
        private val debugging
            get() = runCatching { Settings.Global.getInt(App.instance.contentResolver, "adb_wifi_enabled", 0) == 1 }.getOrDefault(true)

        /** Called with every answer of the VM; does something only while the mark is missing and could be had. */
        fun askIfMissing() {
            val on = debugging
            if (on && !wasOn) {
                pause = FIRST_PAUSE
                askAgainAt = 0
                if (DropCatcher.added) App.scope.launch { look() } // the widget may have been moved meanwhile
            }
            wasOn = on
            val now = System.currentTimeMillis()
            if (!on || asking || DropCatcher.added || !Windows.canFloat || now < askAgainAt) return
            asking = true
            App.scope.launch {
                runCatching { ask("/arm") }.onFailure { Log.w("orca", "no permit: $it") }
                if (DropCatcher.added) look()
                askAgainAt = System.currentTimeMillis() + pause
                pause = min(pause * 2, 900_000)
                asking = false
            }
        }

        /** With the port that worked last; looking for it takes a moment, and is only needed after it has changed. */
        private suspend fun ask(path: String, more: Map<String, Any> = emptyMap()): JSONObject = withContext(Dispatchers.IO) {
            fun post() = OrcaClient(Orca.key).post(path, JSONObject(more).put("port", port).put("user", user))
            if (port > 0) post().takeIf { it.optString("error") != "adb" }?.let { return@withContext it }
            port = PortFinder.find(App.instance, 4_000) ?: 0
            post()
        }

        /**
         * Finds the widget on the home screen, the app whose icon is at [spot], in pixels, and with [covers] what hides
         * the widget. Null without wireless debugging.
         */
        suspend fun look(spot: Pair<Int, Int>? = null, covers: Boolean = false): Home? = runCatching {
            if (!debugging) return null
            val points = spot?.let { mapOf("x" to it.first, "y" to it.second) }.orEmpty() +
                if (covers) mapOf("covers" to 1) else emptyMap()
            val seen = ask("/home", points)
            if (seen.has("error")) return null
            lookedAt = System.currentTimeMillis()
            seen.optJSONArray("place")?.let { at ->
                val d = Windows.density()
                fun dp(i: Int) = (at.getInt(i) / d).roundToInt()
                Orca.widgetPlace = Bounds(dp(0), dp(1), dp(2), dp(3))
            }
            val id = seen.optString("app")
            Home(if (id.isEmpty()) null else installedApps().find { it.address == OrcaItem.APP + id }, seen.optJSONArray("covers")?.run {
                List(length()) { i -> getJSONArray(i).run { Rect(getInt(0), getInt(1), getInt(2), getInt(3)) } }
            }.orEmpty())
        }.onFailure { Log.w("orca", "home: $it") }.getOrNull()

        /** The number of the window of an [app]; 0 without one or without wireless debugging. */
        suspend fun windowOf(app: String): Int =
            if (!debugging) 0 else runCatching { ask("/task", mapOf("app" to app)).optInt("task") }.onFailure { Log.w("orca", "task: $it") }.getOrDefault(0)

        /** Chrome gives only the address of a dragged tab. */
        suspend fun titleOf(address: String): String = withContext(Dispatchers.IO) {
            runCatching {
                foundTabs(OrcaClient(Orca.key).post("/tabs", JSONObject().put("port", port)), port).choices.find { it.item.address == address }?.item?.name
            }.getOrNull().orEmpty()
        }
    }
}
