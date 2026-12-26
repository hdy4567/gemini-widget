package com.hdy4567.geminiwidget.orca

import android.app.ActivityManager
import android.util.Log
import com.hdy4567.geminiwidget.App
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Brings Orca's window to the front as it is. Starting the web app instead makes Chrome load all of Orca again: some
 * seconds without the chat. An app may move the window of another one, but isn't told its number; the VM can look that up
 * over wireless debugging. The number stays the same until the window is closed, so it is only asked for once.
 */
object OrcaWindow {
    private var number = 0

    /** False if the window isn't known or is gone. [inFront] tells whether the calling activity is still the front one. */
    suspend fun toFront(app: String, inFront: StateFlow<Boolean>): Boolean {
        if (number > 0 && move(inFront)) return true
        number = 0
        val asked = App.scope.async { number = DragPermit.windowOf(app) }
        withTimeoutOrNull(2_500) { asked.await() }
        return number > 0 && move(inFront)
    }

    /** Android doesn't say that a number is of no window any more; then nothing comes in front of the activity. */
    private suspend fun move(inFront: StateFlow<Boolean>): Boolean {
        withTimeoutOrNull(1_000) { inFront.first { it } } ?: return false
        runCatching { App.instance.getSystemService(ActivityManager::class.java).moveTaskToFront(number, 0) }
            .onFailure { Log.w("orca", "window: $it"); return false }
        return withTimeoutOrNull(700) { inFront.first { !it } } != null
    }
}
