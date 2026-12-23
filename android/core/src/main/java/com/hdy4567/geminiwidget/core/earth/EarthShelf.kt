package com.hdy4567.geminiwidget.core.earth

import android.content.Context
import android.graphics.Bitmap
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant

/** The places that are ready to be shown, on disk: the window and the home-screen widget hand them to each other. */
class EarthShelf(context: Context) {
    private val store = WidgetSettingsStore(context)
    private val cache = WidgetCacheManager(context)
    private val index = File(cache.earthDir, "shelf.json")

    init {
        CardFonts.init(context)
    }

    class Card(val bitmap: Bitmap, val clock: ClockPill)

    /** Pictures first, then the list: a crash in between leaves the old shelf usable. */
    @Synchronized
    fun save(items: List<EarthItem>) {
        val stamp = System.nanoTime()
        val list = JSONArray()
        items.forEachIndexed { i, item ->
            val name = item.image?.let { "place_${stamp}_$i.jpg".also { n -> cache.saveJpeg(File(cache.earthDir, n), item.image) } }
            list.put(
                JSONObject().put("name", item.name).put("lat", item.lat).put("lon", item.lon).put("zoom", item.zoom)
                    .put("country", item.country).put("cc", item.countryCode).put("unesco", item.unesco)
                    .putOpt("temp", item.tempC).putOpt("image", name),
            )
        }
        val tmp = File(cache.earthDir, "shelf.json.tmp")
        tmp.writeText(list.toString())
        tmp.renameTo(index)
        cache.earthDir.listFiles { f -> f.name.startsWith("place_") && !f.name.startsWith("place_${stamp}_") }?.forEach { it.delete() }
        store.earthIndex = 0
        store.earthRotation.started(1)
    }

    @Synchronized
    fun load(): List<EarthItem> = runCatching {
        val list = JSONArray(index.readText())
        (0 until list.length()).map { i ->
            val o = list.getJSONObject(i)
            EarthItem(
                name = o.getString("name"), lat = o.getDouble("lat"), lon = o.getDouble("lon"), zoom = o.getInt("zoom"),
                country = o.getString("country"), countryCode = o.getString("cc"), unesco = o.getBoolean("unesco"),
                tempC = if (o.has("temp")) o.getDouble("temp") else null,
                image = o.optString("image").takeIf { it.isNotEmpty() }?.let { cache.loadBitmap(File(cache.earthDir, it)) },
            )
        }
    }.getOrDefault(emptyList())

    /** The card without its clock, which the widget draws live from [Card.clock]. */
    fun compose(item: EarthItem, width: Int, height: Int, scale: Float, density: Float = scale, now: Instant = Instant.now()) = Card(
        EarthCardRenderer.renderCard(
            item = item, width = width, height = height,
            homeLat = store.earthHomeLat, homeLon = store.earthHomeLon, homeCode = store.earthHomeCode,
            worldMap = cache.loadBitmap(cache.earthWorldMapFile), stubStyle = EarthStubStyle.fromKey(store.earthStubStyle),
            now = now, scale = scale, satScale = EarthRepository.SAT_SCALE, liveClock = true,
        ),
        EarthCardRenderer.clockPill(item, width, height, density, now),
    )
}
