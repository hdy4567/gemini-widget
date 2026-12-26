package com.hdy4567.geminiwidget

import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.ListView
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.compose
import com.hdy4567.geminiwidget.core.orca.OrcaList
import com.hdy4567.geminiwidget.orca.Notice
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.widget.orca.LIST_ID
import com.hdy4567.geminiwidget.widget.orca.OrcaGlanceWidget
import com.hdy4567.geminiwidget.widget.orca.OrcaWidget
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import kotlin.coroutines.EmptyCoroutineContext

@RunWith(RobolectricTestRunner::class)
class OrcaWidgetTest {
    private fun lists(view: View): List<Int> = when (view) {
        is ListView -> listOf(view.id)
        is ViewGroup -> (0 until view.childCount).flatMap { lists(view.getChildAt(it)) }
        else -> emptyList()
    }

    /** Scrolling goes to this number; a wrong one would hit another view. */
    @Test
    fun theListKeepsItsNumber() = runBlocking {
        val app = App.instance
        suspend fun numbers() = lists(OrcaGlanceWidget().compose(app, size = DpSize(469.dp, 469.dp)).apply(app, FrameLayout(app)))
        assertEquals(listOf(LIST_ID), numbers())
        Orca.show(Notice("할 일에 넣었어요", "A", "되돌리기", Notice.UNDO, "[]")) // with a button
        assertEquals(listOf(LIST_ID), numbers())
    }

    /** A section that was opened scrolls into view. */
    @Test
    fun scrollingReachesTheList() = runBlocking {
        val app = App.instance
        Orca.toggleFold("completed")
        val views = OrcaWidget.views(app, DpSize(469.dp, 469.dp), "head:completed", EmptyCoroutineContext)!!
        val list = views.apply(app, FrameLayout(app)).findViewById<ListView>(LIST_ID)
        val lines = OrcaList.lines(Orca.board, Orca.waiting, Orca.folded, Orca.leaving)
        assertEquals(lines.lastIndex, shadowOf(list).smoothScrolledPosition)
    }
}
