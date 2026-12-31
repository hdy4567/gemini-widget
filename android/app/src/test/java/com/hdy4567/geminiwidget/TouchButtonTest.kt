package com.hdy4567.geminiwidget

import android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_LOCK_SCREEN
import android.app.KeyguardManager
import android.content.Intent
import android.os.Looper
import android.os.SystemClock
import android.view.MotionEvent
import android.view.WindowManager.LayoutParams
import com.hdy4567.geminiwidget.touch.Moon
import com.hdy4567.geminiwidget.touch.TouchButton
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowPowerManager
import org.robolectric.util.ReflectionHelpers
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
class TouchButtonTest {
    private lateinit var service: TouchButton

    private val moon: Moon? get() = ReflectionHelpers.getField(service, "moon")
    private val done get() = shadowOf(service).globalActionsPerformed
    private fun pass(ms: Long) = shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(ms))
    private fun lock(on: Boolean) = shadowOf(App.instance.getSystemService(KeyguardManager::class.java)).setKeyguardLocked(on)

    private fun tell(action: String) {
        App.instance.sendBroadcast(Intent(action))
        pass(10)
    }

    private fun touch(action: Int, x: Float = 10f) {
        val now = SystemClock.uptimeMillis()
        val e = MotionEvent.obtain(now, now, action, x, 10f, 0)
        moon!!.dispatchTouchEvent(e)
        e.recycle()
    }

    @Before
    fun start() {
        lock(false)
        service = Robolectric.buildService(TouchButton::class.java).create().get()
        service.onServiceConnected()
    }

    @After
    fun stop() = service.onDestroy()

    @Test
    fun hasNoWindowWhileUnlocked() {
        assertNull(moon)
        tell(Intent.ACTION_SCREEN_ON)
        service.onAccessibilityEvent(null)
        pass(1_000)
        assertNull(moon)
        assertEquals("nothing is planned", Duration.ZERO, shadowOf(Looper.getMainLooper()).nextScheduledTaskTime)
    }

    @Test
    fun comesWithTheLockScreenAndLeavesWithIt() {
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        val first = moon
        assertNotNull(first)
        tell(Intent.ACTION_SCREEN_ON)
        assertTrue("only one", first === moon)
        lock(false)
        tell(Intent.ACTION_USER_PRESENT)
        assertNull(moon)
        assertFalse(first!!.isAttachedToWindow)
    }

    @Test
    fun comesWhenLockedWithTheScreenOn() {
        service.onAccessibilityEvent(null) // a little before the lock
        lock(true)
        assertNull(moon)
        pass(TouchButton.SETTLED_MS)
        assertNotNull(moon)
    }

    @Test
    fun tapTurnsTheScreenOff() {
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        touch(MotionEvent.ACTION_DOWN)
        assertTrue(done.isEmpty())
        touch(MotionEvent.ACTION_UP)
        assertEquals(listOf(GLOBAL_ACTION_LOCK_SCREEN), done)
    }

    @Test
    fun slidingOffDoesNothing() {
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        touch(MotionEvent.ACTION_DOWN)
        touch(MotionEvent.ACTION_MOVE, -50f)
        touch(MotionEvent.ACTION_UP, -50f)
        assertTrue(done.isEmpty())
    }

    @Test
    fun drawsWithoutTheGpu() {
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        assertEquals(0, (moon!!.layoutParams as LayoutParams).flags and LayoutParams.FLAG_HARDWARE_ACCELERATED)
    }

    @Test
    fun twoQuickTapsInTheMenuLockAndTheScreenComesBack() {
        ShadowPowerManager.reset()
        service.tap()
        assertTrue("one tap does nothing", done.isEmpty())
        pass(TouchButton.DOUBLE_MS + 1)
        service.tap()
        assertTrue("too late to be the second", done.isEmpty())
        pass(100)
        service.tap()
        assertEquals(listOf(GLOBAL_ACTION_LOCK_SCREEN), done)
        assertNull(ShadowPowerManager.getLatestWakeLock())
        tell(Intent.ACTION_SCREEN_OFF)
        assertTrue(ShadowPowerManager.getLatestWakeLock().isHeld)
        pass(2_000)
        assertFalse("it lets go by itself", ShadowPowerManager.getLatestWakeLock().isHeld)
    }

    @Test
    fun theScreenStaysOffWhenSomethingElseTurnedItOff() {
        ShadowPowerManager.reset()
        service.tap()
        tell(Intent.ACTION_SCREEN_OFF)
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        touch(MotionEvent.ACTION_DOWN)
        touch(MotionEvent.ACTION_UP)
        tell(Intent.ACTION_SCREEN_OFF)
        assertNull(ShadowPowerManager.getLatestWakeLock())
    }

    @Test
    fun leavesNothingBehind() {
        lock(true)
        tell(Intent.ACTION_SCREEN_ON)
        val last = moon!!
        service.onUnbind(null)
        assertNull(moon)
        assertFalse(last.isAttachedToWindow)
        assertFalse(TouchButton.on)
        tell(Intent.ACTION_SCREEN_ON)
        assertNull("it no longer listens", moon)
    }
}
