package com.hdy4567.geminiwidget.window

import android.content.ClipData
import android.content.ClipDescription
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
    fun readsWhatTheFilesAppDrops() {
        fun drop(uri: String) = read(ClipData.newRawUri(null, Uri.parse("content://$uri"))).singleOrNull()
        val storage = "com.android.externalstorage.documents/document"
        assertEquals(OrcaItem("내 폴더", "/mnt/shared/Controller/내 폴더"), drop("$storage/primary%3AController%2F" + Uri.encode("내 폴더")))
        assertEquals(OrcaItem("Controller", "/mnt/shared/Controller"), drop("$storage/primary%3AController"))
        assertEquals(
            OrcaItem("wintest", "/home/droid/wintest"),
            drop("com.android.virtualization.terminal.guestdocuments/document/%2Fhome%2Fdroid%2Fwintest"),
        )
        assertEquals(
            OrcaItem("a.pdf", "/mnt/shared/Download/a.pdf"),
            drop("com.android.providers.downloads.documents/document/raw%3A%2Fstorage%2Femulated%2F0%2FDownload%2Fa.pdf"),
        )
        assertEquals(null, drop("$storage/1234-5678%3AUSB"))
        assertEquals(null, drop("com.example.other/document/%2Fhome%2Fdroid"))
    }

    @Test
    fun knowsFilesFromFolders() {
        fun drop(name: String, vararg kinds: String) =
            read(ClipData(ClipDescription(null, arrayOf(*kinds)), ClipData.Item(Uri.parse("content://com.android.externalstorage.documents/document/primary%3A$name")))).single().file
        val folder = "vnd.android.document/directory"
        assertEquals(false, drop("a.b", folder))
        assertEquals(true, drop("a", "text/plain", "text/uri-list"))
        assertEquals(true, drop("a.txt", "text/plain", folder))
        assertEquals(false, drop("a", "text/plain", folder))
    }

    @Test
    fun refusesWhatHasNoAddress() {
        assertEquals(emptyList<OrcaItem>(), read(ClipData.newPlainText(null, "그냥 글")))
        assertEquals(emptyList<OrcaItem>(), read(ClipData.newRawUri(null, Uri.parse("content://files/1"))))
        assertEquals(emptyList<OrcaItem>(), read(null))
    }
}
