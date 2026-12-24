package com.hdy4567.geminiwidget.window

import android.content.ClipData
import android.net.Uri
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class OrcaDropTest {
    @Test
    fun readsWhatChromeDrops() {
        val link = ClipData.newPlainText(null, "끌어 볼 링크 글\nhttps://example.com/drop-test")
        assertEquals(listOf(OrcaItem("끌어 볼 링크 글", "https://example.com/drop-test")), read(link))
        assertEquals(listOf(OrcaItem("", "https://example.com/")), read(ClipData.newRawUri(null, Uri.parse("https://example.com/"))))
    }

    @Test
    fun refusesWhatHasNoAddress() {
        assertEquals(emptyList<OrcaItem>(), read(ClipData.newPlainText(null, "그냥 글")))
        assertEquals(emptyList<OrcaItem>(), read(ClipData.newRawUri(null, Uri.parse("content://files/1"))))
        assertEquals(emptyList<OrcaItem>(), read(null))
    }
}
