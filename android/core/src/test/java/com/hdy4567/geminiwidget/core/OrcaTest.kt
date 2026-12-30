package com.hdy4567.geminiwidget.core

import android.graphics.Bitmap
import android.graphics.Canvas
import com.hdy4567.geminiwidget.core.orca.Ai
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaBot
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.OrcaLine
import com.hdy4567.geminiwidget.core.orca.OrcaList
import com.hdy4567.geminiwidget.core.orca.OrcaMotion
import com.hdy4567.geminiwidget.core.orca.OrcaScene
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import java.io.File

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class OrcaTest {
    private val board = """{"rev":"r1","online":true,
        "cards":[{"key":"id:a","name":"proj · a","address":"https://www.example.com/x/","column":"todo","ai":"working","working":2,"bot":"","removable":true},
                 {"key":"id:b","name":"b","address":"/home/droid/b","column":"completed","ai":"","working":0,"bot":"Bo","removable":false}],
        "bots":[{"key":"id:h","name":"Bo","ai":"asking","working":0,"words":"?","chat":""}],
        "pending":[{"name":"n","address":"https://n.example"}]}"""

    @Test
    fun readsTheBoard() {
        val b = OrcaBoard.parse(JSONObject(board))
        assertEquals(listOf("example.com/x", "~/b"), b.cards.map { it.shortAddress })
        assertEquals("작업 중 2", b.cards[0].ai.label)
        assertEquals("답 기다림", b.bots[0].ai.label)
        assertTrue(b.bots[0].ai.urgency < b.cards[0].ai.urgency && Ai("", 0).urgency > b.cards[0].ai.urgency)
        assertEquals("https://n.example", b.pending.single().address)
    }

    @Test
    fun knowsWhetherAnAiWorks() {
        fun works(vararg ai: Pair<String, Int>) = OrcaBoard("", true, ai.map { (state, n) -> OrcaCard("k", "n", "a", "todo", Ai(state, n), "", false) }, emptyList(), emptyList()).working
        assertTrue(works("" to 0, "working" to 1) && works("asking" to 1))
        assertFalse(works() || works("asking" to 0, "failed" to 0, "answered" to 0, "" to 0))
        assertTrue("a bot", OrcaBoard("", true, emptyList(), listOf(OrcaBot("k", "n", Ai("working", 1), "")), emptyList()).working)
    }

    @Test
    fun findsTheAddressInWhatIsShared() {
        assertEquals(OrcaItem("Title", "https://a.example/x"), OrcaItem.read("https://a.example/x", "Title"))
        assertEquals(OrcaItem("Some page", "https://a.example/x"), OrcaItem.read("Some page - https://a.example/x"))
        assertEquals(OrcaItem("", "https://a.example"), OrcaItem.read("https://a.example"))
        assertEquals("com.example.app", OrcaItem("App", OrcaItem.APP + "com.example.app").shortAddress)
        assertNull(OrcaItem.read("no address"))
        assertNull(OrcaItem.read(null))
    }

    @Test
    fun vmIsThereWhileItsPortAnswers() {
        val server = MockWebServer().apply { start() }
        val client = OrcaClient("", server.url("").toString().trimEnd('/'))
        assertTrue(client.listening())
        server.shutdown()
        assertFalse(client.listening())
    }

    @Test
    fun talksToTheVm() = MockWebServer().use { server ->
        server.enqueue(MockResponse().setBody(board))
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"error":"closed"}"""))
        val client = OrcaClient("K", server.url("").toString().trimEnd('/'))
        assertEquals("r1", client.board("r0").rev)
        val asked = server.takeRequest()
        assertEquals("/board?seen=r0", asked.path)
        assertEquals("Bearer K", asked.getHeader("Authorization"))
        assertEquals(503, assertThrows(OrcaClient.Refused::class.java) { client.post("/move", JSONObject()) }.code)
    }

    /** Values of widgets/orca_sky.py. */
    @Test
    fun skyFollowsTheOriginal() {
        assertEquals(listOf(23, 23, 6, 6, 12, 12, 17, 18, 19, 23), listOf(19, 20, 23, 0, 6, 7, 12, 17, 18, 19).map(OrcaSky::nextScene))
        assertEquals(0xB8CEDE, OrcaSky.look(8).sky[1])
        assertEquals(listOf(true, true, false, false, true), listOf(0, 5, 6, 18, 19).map { OrcaSky.look(it).dark })
        assertEquals(19f, OrcaSky.look(12).sun!!.second, 0.01f)
        assertNull(OrcaSky.look(19).sun ?: OrcaSky.look(19).moon)
    }

    @Test
    fun drawsTheScene() {
        val out = File("build/render-samples").apply { mkdirs() }
        for ((w, h, bots) in listOf(Triple(320, 284, 0), Triple(480, 400, 2))) {
            for (hour in listOf(0, 6, 9, 12, 17, 18, 19, 21)) {
                val b = OrcaScene.draw(w, h, 2f, hour, bots, online = true)
                assertEquals(w * 2, b.width)
                File(out, "orca_%02d_%d.png".format(hour, w)).outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
            }
        }
        val fin = { online: Boolean -> OrcaScene.draw(320, 284, 1f, 12, 0, online).getPixel(320 - 136 + 68, 98 - 30) }
        assertNotEquals("no orca while Orca is closed", fin(true), fin(false))
    }

    @Test
    fun drawsTheOrcaLookingUp() {
        val b = OrcaScene.backdrop(320, 284, 2f, 12, 0)
        val c = Canvas(b).apply { scale(2f, 2f) }
        OrcaScene.front(c, 320, 284, 12, 0, true, OrcaMotion().apply { spy = 1f; swell = 1f; lean = -0.4f; splash = 0.4f; phase = 2f })
        File("build/render-samples").apply { mkdirs() }.resolve("orca_spy.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }
        assertNotEquals("the head is out of the water", OrcaScene.backdrop(320, 284, 2f, 12, 0).getPixel(500, 100), b.getPixel(500, 100))
    }

    @Test
    fun findsWhatIsUnderThePointer() {
        val lines = OrcaList.lines(OrcaBoard.parse(JSONObject(board)), emptyList(), setOf("completed"), emptySet())
        assertEquals(listOf("head:todo", "row:id:a", "head:in-progress", "head:completed"), lines.map { it.key })
        val list = OrcaList(320, 284, 0, lines)
        assertEquals(listOf("", "head:todo", "row:id:a", "done:id:a", ""), listOf(50f to 50f, 50f to 110f, 50f to 130f, 290f to 130f, 50f to 170f).map { (x, y) -> list.hit(x, y, 0f) })
        assertNull(list.bar(0f))
    }

    @Test
    fun slimRowsGrowIntoTheRoomThatIsLeft() {
        fun heightOf(rows: Int) = OrcaList(469, 469, 0, (1..rows).map { OrcaLine.Waiting(OrcaItem("n$it", "https://a.example/$it")) }).rowHeight
        assertEquals("358 for the rows", listOf(41, 36, 35, 29, 23, 23), listOf(8, 9, 10, 12, 15, 30).map(::heightOf))
        assertEquals("space around the icon", listOf(18, 20, 20, 22), listOf(23, 25, 36, 41).map(OrcaList::iconEdge))
    }

    @Test
    fun scrollsWhenTheListIsTooLong() {
        val lines = listOf(OrcaLine.Head("todo", 20, false)) + (1..20).map { OrcaLine.Waiting(OrcaItem("n$it", "https://a.example/$it")) }
        val list = OrcaList(320, 284, 0, lines)
        assertEquals(23, list.rowHeight)
        assertEquals(18 + 20 * 23f - 173, list.lastScroll, 0f)
        assertEquals("the last line ends at the bottom", list.lastScroll, list.reveal("wait:https://a.example/20", 0f), 0f)
        assertEquals("what is in view stays there", 5f, list.reveal("wait:https://a.example/2", 5f), 0f)
        assertEquals("bar", list.hit(315f, 150f, 0f))
        val two = OrcaList(320, 284, 0, lines + OrcaLine.Head("in-progress", 1, false) + OrcaLine.Waiting(OrcaItem("m", "https://a.example/m")))
        assertEquals("a section that fits is shown to its last row", two.lastScroll, two.revealSection("in-progress", 0f), 0f)
        assertEquals("of a longer one the heading", 0f, two.revealSection("todo", 0f), 0f)
        assertEquals("the widget shows a long section from its heading on", 6, two.lineToShow("head:todo"))
        assertEquals(22, two.lineToShow("head:in-progress"))
        assertEquals(20, two.lineToShow("wait:https://a.example/20"))
        assertEquals(-1, two.lineToShow("row:gone"))
        val end = list.bar(list.lastScroll)!!
        assertEquals(list.top + end.travel, end.top, 0.01f)
    }
}
