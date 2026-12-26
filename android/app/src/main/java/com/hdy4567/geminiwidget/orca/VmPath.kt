package com.hdy4567.geminiwidget.orca

import android.net.Uri
import android.provider.DocumentsContract

/** The same folders have an address in the Files app and a path in the VM. */
private const val SHARED = "/mnt/shared"
private const val STORAGE = "/storage/emulated/0"
private const val VM_FILES = "com.android.virtualization.terminal.guestdocuments"
private const val DEVICE_FILES = "com.android.externalstorage.documents"

/** Where the VM finds a document of the Files app. What the device doesn't share with it, the VM reports as missing. */
internal fun pathOf(uri: Uri?): String? {
    if (uri?.scheme != "content") return null
    val id = runCatching { DocumentsContract.getDocumentId(uri) }.getOrNull() ?: return null
    val path = when (uri.authority) {
        VM_FILES -> id
        DEVICE_FILES -> if (id.startsWith("primary:")) "$SHARED/" + id.substringAfter(':') else return null
        "com.android.providers.downloads.documents" ->
            if (id.startsWith("raw:$STORAGE/")) "$SHARED/" + id.substringAfter("raw:$STORAGE/") else return null
        else -> return null
    }
    return path.takeIf { it.startsWith("/") }?.trimEnd('/')?.ifEmpty { "/" }
}

/**
 * The other way round, for a folder: what the Files app can open, and the way that is left from there. It only finds
 * folders of the device by itself. Of the VM it opens the top, the home folder: its provider has no findDocumentPath.
 */
internal fun openIn(folder: String): Triple<Uri, String, String> =
    if (folder == SHARED || folder.startsWith("$SHARED/")) {
        val id = "primary:" + folder.removePrefix(SHARED).removePrefix("/")
        Triple(DocumentsContract.buildDocumentUri(DEVICE_FILES, id), DocumentsContract.Document.MIME_TYPE_DIR, "")
    } else {
        Triple(DocumentsContract.buildRootUri(VM_FILES, "guest_root"), DocumentsContract.Root.MIME_TYPE_ITEM, folder.replace(Regex("^/home/[^/]+/?"), ""))
    }
