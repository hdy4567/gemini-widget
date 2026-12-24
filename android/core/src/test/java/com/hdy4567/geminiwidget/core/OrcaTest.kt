package com.hdy4567.geminiwidget.core

import android.graphics.Bitmap
import com.hdy4567.geminiwidget.core.orca.Ai
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.OrcaScene
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.Assert.assertEquals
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
    fun findsTheAddressInWhatIsShared() {
        assertEquals(OrcaItem("Title", "https://a.example/x"), OrcaItem.read("https://a.example/x", "Title"))
        assertEquals(OrcaItem("Some page", "https://a.example/x"), OrcaItem.read("Some page - https://a.example/x"))
        assertEquals(OrcaItem("", "https://a.example"), OrcaItem.read("https://a.example"))
        assertNull(OrcaItem.read("no address"))
        assertNull(OrcaItem.read(null))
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
}
