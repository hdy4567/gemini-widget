package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.orca.canOpen
import com.hdy4567.geminiwidget.orca.foundTabs
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class OrcaPickTest {
    @Test
    fun saysWhyThereAreNoTabs() {
        val tabs = foundTabs(JSONObject("""{"tabs":[{"name":"A","address":"https://a.example/"}]}"""), 1)
        assertEquals(listOf(OrcaItem("A", "https://a.example/")), tabs.choices.map { it.item })
        fun problem(answer: String, port: Int) = foundTabs(JSONObject(answer), port).problem
        assertEquals("열린 웹 페이지가 없어요", problem("""{"tabs":[]}""", 1))
        assertEquals("무선 디버깅이 꺼져 있어요", problem("""{"error":"adb"}""", 0))
        assertEquals("VM이 무선 디버깅에 연결하지 못했어요", problem("""{"error":"adb"}""", 4711))
        assertEquals("Chrome의 탭을 읽지 못했어요", problem("""{"error":"chrome"}""", 4711))
    }

    @Test
    fun opensPagesAndAppsButNoFolders() {
        assertTrue(canOpen("https://a.example/") && canOpen(OrcaItem.APP + "com.example.app"))
        assertFalse(canOpen("/home/droid"))
    }
}
