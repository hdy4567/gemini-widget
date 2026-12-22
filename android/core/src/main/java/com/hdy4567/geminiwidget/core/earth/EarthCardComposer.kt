package com.hdy4567.geminiwidget.core.earth

import android.content.Context
import android.graphics.Bitmap
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import java.time.Instant

/** Keeps the current place and draws its card at whatever size the widget has. */
class EarthCardComposer(context: Context) {
    private val store = WidgetSettingsStore(context)
    private val cache = WidgetCacheManager(context)

    init {
        CardFonts.init(context)
    }

    class Card(val bitmap: Bitmap, val clock: ClockPill)

    fun save(item: EarthItem) {
        val image = item.image
        if (image != null) cache.savePng(cache.earthSatelliteFile, image) else cache.earthSatelliteFile.delete()
        store.earthLastCountry = item.country
        store.earthLastCountryCode = item.countryCode
        store.earthLastLat = item.lat
        store.earthLastLon = item.lon
        store.earthLastTempC = item.tempC
        store.earthLastUnesco = item.unesco
        store.earthLastPlaceName = item.name
    }

    fun current(): EarthItem = EarthItem(
        name = store.earthLastPlaceName,
        lat = store.earthLastLat,
        lon = store.earthLastLon,
        zoom = 12,
        country = store.earthLastCountry,
        countryCode = store.earthLastCountryCode,
        unesco = store.earthLastUnesco,
        tempC = store.earthLastTempC,
        image = cache.loadBitmap(cache.earthSatelliteFile),
    )

    fun compose(width: Int, height: Int, scale: Float, density: Float = scale, now: Instant = Instant.now()): Card {
        val item = current()
        val bitmap = EarthCardRenderer.renderCard(
            item = item,
            width = width,
            height = height,
            homeLat = store.earthHomeLat,
            homeLon = store.earthHomeLon,
            homeCode = store.earthHomeCode,
            worldMap = cache.loadBitmap(cache.earthWorldMapFile),
            stubStyle = EarthStubStyle.fromKey(store.earthStubStyle),
            now = now,
            scale = scale,
            satScale = EarthRepository.SAT_SCALE,
            liveClock = true,
        )
        return Card(bitmap, EarthCardRenderer.clockPill(item, width, height, density, now))
    }
}
