package com.hdy4567.geminiwidget.orca

import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.PowerManager
import android.os.SystemClock

/**
 * Keeps the computer awake while an AI in Orca works. Without it the VM stops a second after the screen went off. The
 * screen still goes off and locks as usual. With the lid closed it sleeps all the same: Googlebook then takes the wake
 * locks of all apps away, and gives them back when it is opened.
 *
 * There is nothing to stop: each look at a working AI asks for [AFTER_MS] more, and Android ends it when nobody asks.
 */
class Awake(private val context: Context) {
    private val power = context.getSystemService(PowerManager::class.java)
    private val lock = power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "orca:work").apply { setReferenceCounted(false) }

    /** When the screen was last seen on. */
    private var seen = SystemClock.elapsedRealtime()

    val held get() = lock.isHeld

    fun look(working: Boolean) {
        if (power.isInteractive) seen = SystemClock.elapsedRealtime()
        if (working && (plugged() || SystemClock.elapsedRealtime() - seen < ALONE_MS && !low())) lock.acquire(AFTER_MS)
    }

    /** Android keeps the last one, so nothing has to listen. */
    private fun battery(): Intent? = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
    private fun plugged() = (battery()?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0
    private fun low() = battery()?.run { getIntExtra(BatteryManager.EXTRA_LEVEL, 100) * 100 / getIntExtra(BatteryManager.EXTRA_SCALE, 100) <= LOW_PERCENT } ?: false

    companion object {
        const val AFTER_MS = 2 * 60_000L
        const val ALONE_MS = 3 * 3_600_000L
        const val LOW_PERCENT = 20
    }
}
