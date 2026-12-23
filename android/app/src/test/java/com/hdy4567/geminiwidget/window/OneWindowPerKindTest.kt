package com.hdy4567.geminiwidget.window

import android.content.Intent
import androidx.test.core.app.ApplicationProvider
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class OneWindowPerKindTest {
    private class FakeWindow(override val kind: Kind, override val floating: Boolean) : WindowHost {
        var dismissed = 0
        override fun bounds() = Bounds(0, 0, kind.width, kind.height)
        override fun moveTo(x: Int, y: Int) = Unit
        override fun resizeTo(w: Int, h: Int) = Unit
        override fun settle() = Unit
        override fun dismiss() { dismissed++ }
    }

    @After
    fun clear() = Windows.open.clear()

    @Test
    fun floatingWindowReplacesThePopupAndTheOtherWayRound() {
        for (floating in listOf(true, false)) {
            val old = FakeWindow(Kind.GEMINI, !floating)
            val new = FakeWindow(Kind.GEMINI, floating)
            Windows.opened(old)
            Windows.opened(new)
            assertEquals(1, old.dismissed)
            assertEquals(0, new.dismissed)
            assertSame(new, Windows.open[Kind.GEMINI])

            Windows.hide(Kind.GEMINI)
            assertEquals(1, new.dismissed)
            assertTrue(Windows.open.isEmpty())
        }
    }

    @Test
    fun otherKindsAndTheSameWindowStay() {
        val gemini = FakeWindow(Kind.GEMINI, true)
        val memos = FakeWindow(Kind.MEMOS, true)
        Windows.opened(gemini)
        Windows.opened(memos)
        Windows.opened(gemini)
        assertEquals(0, gemini.dismissed + memos.dismissed)
        assertEquals(2, Windows.open.size)
    }

    /** The replaced popup is destroyed later and must not unregister the window that took its place. */
    @Test
    fun replacedPopupClosesWithoutTouchingTheNewWindow() {
        val intent: Intent = PanelActivity.intent(ApplicationProvider.getApplicationContext(), Kind.GEMINI)
        val popup = Robolectric.buildActivity(PanelActivity::class.java, intent).create()
        assertSame(popup.get(), Windows.open[Kind.GEMINI])
        assertFalse(popup.get().isFinishing)

        val window = FakeWindow(Kind.GEMINI, true)
        Windows.opened(window)
        assertTrue(popup.get().isFinishing)
        popup.destroy()
        assertSame(window, Windows.open[Kind.GEMINI])
        assertEquals(0, window.dismissed)
    }
}
