package com.hdy4567.geminiwidget

import android.content.Intent
import android.os.BatteryManager
import android.os.Looper
import android.os.PowerManager
import com.hdy4567.geminiwidget.orca.Awake
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
class AwakeTest {
    private lateinit var awake: Awake

    private fun pass(ms: Long) = shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(ms))
    private fun screen(on: Boolean) = shadowOf(App.instance.getSystemService(PowerManager::class.java)).turnScreenOn(on)

    @Suppress("DEPRECATION")
    private fun battery(level: Int, plugged: Int = 0) = App.instance.sendStickyBroadcast(
        Intent(Intent.ACTION_BATTERY_CHANGED).putExtra(BatteryManager.EXTRA_LEVEL, level).putExtra(BatteryManager.EXTRA_SCALE, 100).putExtra(BatteryManager.EXTRA_PLUGGED, plugged),
    )

    /** Whether it is held after a look at an AI at work. */
    private fun works(): Boolean {
        pass(Awake.AFTER_MS + 1000) // what was before is over
        awake.look(true)
        return awake.held
    }

    @Before
    fun screenOffOnBattery() {
        battery(80)
        screen(true)
        awake = Awake(App.instance)
        screen(false)
    }

    @Test
    fun endsTwoMinutesAfterTheWork() {
        awake.look(false)
        assertEquals("nobody works", false, awake.held)
        repeat(30) { // twice as long as one lock
            awake.look(true)
            pass(8_000)
            assertEquals(true, awake.held)
        }
        awake.look(false)
        pass(Awake.AFTER_MS - 10_000)
        assertEquals("a short break", true, awake.held)
        pass(10_000)
        assertEquals("over", false, awake.held)
    }

    @Test
    fun sparesTheBattery() {
        battery(Awake.LOW_PERCENT + 1)
        assertEquals(true, works())
        battery(Awake.LOW_PERCENT)
        assertEquals("low", false, works())
        battery(Awake.LOW_PERCENT, plugged = BatteryManager.BATTERY_PLUGGED_USB)
        assertEquals("low, but charging", true, works())
    }

    @Test
    fun endsAfterThreeHoursAlone() {
        pass(Awake.ALONE_MS)
        assertEquals(false, works())
        battery(80, plugged = BatteryManager.BATTERY_PLUGGED_AC)
        assertEquals("charging", true, works())
        battery(80)
        screen(true)
        assertEquals("somebody is back", true, works())
        screen(false)
        assertEquals(true, works())
    }
}
