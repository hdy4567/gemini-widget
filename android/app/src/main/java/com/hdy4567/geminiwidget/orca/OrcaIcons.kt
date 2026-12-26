package com.hdy4567.geminiwidget.orca

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.webkit.MimeTypeMap
import androidx.core.graphics.drawable.toBitmap
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit

/**
 * The real pictures of cards: an app's own icon, a site's icon, and what the system shows for a kind of file. Those that
 * have to be looked up appear a moment later; until then, and for what has none, [iconOf] has a picture.
 */
object OrcaIcons {
    private const val SIZE = 24 // dp
    private const val RETRY = 3_600_000L
    private const val NONE_FOR = 7 * 24 * RETRY
    private const val MOST = 1L shl 20
    private val known = ConcurrentHashMap<String, Bitmap>()
    private val asked = ConcurrentHashMap<String, Long>()
    private val http by lazy { OkHttpClient.Builder().callTimeout(8, TimeUnit.SECONDS).build() }
    private val px get() = (SIZE * App.instance.resources.displayMetrics.density).toInt()

    /** Null for folders, and while it isn't known. */
    fun of(address: String, file: Boolean): Bitmap? {
        val key = keyOf(address, file) ?: return null
        known[key]?.let { return it }
        val now = System.currentTimeMillis()
        if (now - (asked[key] ?: 0) > RETRY && asked.put(key, now).let { it == null || now - it > RETRY }) {
            App.scope.launch(Dispatchers.IO) {
                known[key] = runCatching { load(key) }.getOrNull() ?: return@launch
                Orca.redraw()
            }
        }
        return null
    }

    /** Cards that share a picture share a key. */
    internal fun keyOf(address: String, file: Boolean): String? = when {
        address.startsWith("http", true) -> siteOf(address)
        address.startsWith(OrcaItem.APP) -> address
        file -> "type:" + (MimeTypeMap.getSingleton().getMimeTypeFromExtension(address.substringAfterLast('/').substringAfterLast('.', "").lowercase()) ?: "application/octet-stream")
        else -> null
    }

    /** Only the site is ever asked, never the page itself. Nothing on this device is: Orca listens there too. */
    private fun siteOf(address: String): String? {
        val uri = Uri.parse(address)
        val host = uri.host?.lowercase() ?: return null
        if (host == "localhost" || host.startsWith("127.") || host.startsWith("[") || host == "0.0.0.0") return null
        return "https://$host" + if (uri.port > 0 && uri.port != 80) ":${uri.port}" else ""
    }

    private fun load(key: String): Bitmap? = when {
        key.startsWith(OrcaItem.APP) -> App.instance.packageManager.getApplicationIcon(key.removePrefix(OrcaItem.APP)).toBitmap(px, px)
        key.startsWith("type:") -> App.instance.contentResolver.getTypeInfo(key.removePrefix("type:")).icon.loadDrawable(App.instance)?.toBitmap(px, px)
        else -> site(key)
    }

    /** Kept on the device, also that a site has none. */
    private fun site(site: String): Bitmap? {
        val file = File(App.instance.cacheDir, "orca_icons/" + site.replace(Regex("[^A-Za-z0-9.-]"), "_"))
        if (file.length() > 0) return decode(file.readBytes())
        if (file.exists() && System.currentTimeMillis() - file.lastModified() < NONE_FOR) return null
        val found = usable(get("$site/favicon.ico")) ?: get("$site/")?.let { page ->
            linksIn(String(page)).firstNotNullOfOrNull { usable(get(Uri.decode(java.net.URI("$site/").resolve(it).toString()))) }
        }
        file.parentFile?.mkdirs()
        file.writeBytes(found ?: ByteArray(0))
        return found?.let(::decode)
    }

    private fun usable(data: ByteArray?) = data?.takeIf { decode(it) != null }

    /** Null if the site has no such thing. Without a network it throws, and is asked again later. */
    private fun get(url: String): ByteArray? {
        if (!url.startsWith("https://")) return null
        return http.newCall(Request.Builder().url(url).header("User-Agent", "Mozilla/5.0").build()).execute().use { r ->
            if (r.code >= 500) throw IOException("${r.code}")
            val body = r.body?.source()?.takeIf { r.isSuccessful } ?: return null
            body.request(MOST)
            body.buffer.readByteArray(minOf(body.buffer.size, MOST))
        }
    }

    /** The icons a page names, the best to shrink first. Android can't draw SVG by itself. */
    internal fun linksIn(page: String): List<String> = Regex("<link\\b[^>]*>", RegexOption.IGNORE_CASE).findAll(page).map { it.value }
        .filter { Regex("\\brel=[\"']?[^\"'>]*icon", RegexOption.IGNORE_CASE).containsMatchIn(it) }
        .sortedByDescending { "apple-touch" in it }
        .mapNotNull { Regex("\\bhref=[\"']?([^\"'\\s>]+)", RegexOption.IGNORE_CASE).find(it)?.groupValues?.get(1)?.replace("&amp;", "&") }
        .filter { !it.substringBefore('?').endsWith(".svg", true) && !it.startsWith("data:") }.take(3).toList()

    private fun decode(data: ByteArray): Bitmap? {
        val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, size)
        val edge = maxOf(size.outWidth, size.outHeight)
        if (edge <= 0) return null
        return BitmapFactory.decodeByteArray(data, 0, data.size, BitmapFactory.Options().apply { inSampleSize = maxOf(1, edge / px) })
    }
}
