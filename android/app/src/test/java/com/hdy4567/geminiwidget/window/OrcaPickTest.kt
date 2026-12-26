package com.hdy4567.geminiwidget.window

import android.provider.DocumentsContract
import com.hdy4567.geminiwidget.core.orca.Ai
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.orca.OrcaIcons
import com.hdy4567.geminiwidget.orca.folderOf
import com.hdy4567.geminiwidget.orca.foundTabs
import com.hdy4567.geminiwidget.orca.noticeOf
import com.hdy4567.geminiwidget.orca.openIn
import com.hdy4567.geminiwidget.orca.pathOf
import org.json.JSONObject
import org.junit.Assert.assertEquals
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
    fun opensFoldersInTheFilesApp() {
        val shared = openIn("/mnt/shared/Controller/내 폴더")
        assertEquals("/mnt/shared/Controller/내 폴더", pathOf(shared.first))
        assertEquals("", shared.third)
        assertEquals("primary:", DocumentsContract.getDocumentId(openIn("/mnt/shared").first))
        assertEquals("guest_root", DocumentsContract.getRootId(openIn("/home/droid/my work").first)) // the top of the VM, and the way from there
        assertEquals(listOf("my work/a", "", "/opt/x"), listOf("/home/droid/my work/a", "/home/droid", "/opt/x").map { openIn(it).third })
        fun card(address: String, file: Boolean) = OrcaCard("k", "n", address, "todo", Ai("", 0), "", false, file)
        assertEquals("/home/droid/a.b", folderOf(card("/home/droid/a.b", false)))
        assertEquals("/home/droid", folderOf(card("/home/droid/a.pdf", true)))
        assertEquals("/", folderOf(card("/a.pdf", true)))
    }

    @Test
    fun cardsOfOneSiteOrKindShareAPicture() {
        assertEquals("https://a.example", OrcaIcons.keyOf("https://a.example/x?y=1", false))
        assertEquals("https://a.example:8443", OrcaIcons.keyOf("http://A.example:8443/", false))
        assertEquals(null, OrcaIcons.keyOf("http://localhost:7000/", false))
        assertEquals(null, OrcaIcons.keyOf("http://127.0.0.1:8000/", false))
        assertEquals(null, OrcaIcons.keyOf("/home/droid/a.b", false))
        assertEquals("type:application/octet-stream", OrcaIcons.keyOf("/home/droid.x/noext", true))
        assertEquals(OrcaItem.APP + "a.b", OrcaIcons.keyOf(OrcaItem.APP + "a.b", false))
    }

    @Test
    fun findsTheIconsAPageNames() {
        val page = """<link rel="stylesheet" href="/a.css"><link rel="icon" href="/i.svg"><LINK href='/i.png?a=1&amp;b=2' rel='shortcut icon'>
            <link rel="apple-touch-icon" sizes="180x180" href="https://cdn.example/t.png">"""
        assertEquals(listOf("https://cdn.example/t.png", "/i.png?a=1&b=2"), OrcaIcons.linksIn(page))
    }

    @Test
    fun tellsTogetherWhatWasDroppedTogether() {
        fun said(json: String) = OrcaItem("n", "/n") to JSONObject(json)
        val new = said("""{"key":"a","name":"A","before":null,"column":"todo"}""")
        val back = said("""{"key":"b","name":"B","before":"completed","column":"todo"}""")
        val known = said("""{"key":"c","name":"C","before":"todo","column":"todo"}""")
        val busy = said("""{"key":"d","name":"D","before":"in-progress","column":"in-progress"}""")
        val missing = said("""{"error":"missing","name":"E"}""")
        fun text(vararg all: Pair<OrcaItem, JSONObject>) = noticeOf(all.toList())?.let { listOf(it.title, it.detail, it.action) }

        assertEquals(listOf("할 일에 넣었어요", "A", "되돌리기"), text(new))
        assertEquals(listOf("2개를 할 일에 넣었어요", "A 외 1개", "되돌리기"), text(new, back))
        assertEquals(listOf("할 일에 넣었어요", "1개는 이미 있어요 · 1개는 못 넣었어요", "되돌리기"), text(new, known, missing))
        assertEquals(listOf("이미 할 일에 있어요", "C", ""), text(known))
        assertEquals(listOf("이미 진행 중이에요", "D", "할 일로 옮기기"), text(busy))
        assertEquals(listOf("이미 Orca에 있어요", "C 외 1개", ""), text(known, busy))
        assertEquals("Linux VM에서 안 보이는 항목이에요", text(missing)!![0])
        assertEquals(listOf("할 일에 넣지 못했어요", "n", "다시 시도"), text(new, said("""{"error":"failed"}""")))
        assertEquals(null, text(said("""{"waiting":true}""")))

        val undo = noticeOf(listOf(new, back))!!
        assertEquals(listOf("a", "b"), undo.cards)
        assertEquals("""[{"path":"/remove","key":"a"},{"path":"/move","key":"b","column":"completed"}]""", undo.body.replace("\\/", "/"))
    }
}
