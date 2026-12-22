package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.glance.appwidget.updateAll
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.earth.EarthGlanceWidget

class EarthUpdateWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val store = WidgetSettingsStore(applicationContext)
        val cache = WidgetCacheManager(applicationContext)
        val repo = EarthRepository(cache)

        val rerenderOnly = inputData.getBoolean(KEY_RERENDER_ONLY, false)
        val worldMap = runCatching { repo.getOrFetchWorldMap() }.getOrNull()

        val item: EarthItem = if (rerenderOnly && store.earthLastPlaceName.isNotEmpty()) {
            val cachedCardSat = cache.loadBitmap(cache.earthCurrentCardFile)
            EarthItem(
                name = store.earthLastPlaceName,
                lat = store.earthLastLat,
                lon = store.earthLastLon,
                zoom = 12,
                country = store.earthLastCountry,
                countryCode = store.earthLastCountryCode,
                image = cachedCardSat,
            )
        } else {
            runCatching { repo.fetchNextEarthItem(CARD_W, CARD_H) }
                .getOrElse { repo.curatedItem() }
        }

        if (!rerenderOnly || store.earthLastPlaceName.isEmpty()) {
            store.earthLastPlaceName = item.name
            store.earthLastCountry = item.country
            store.earthLastCountryCode = item.countryCode
            store.earthLastLat = item.lat
            store.earthLastLon = item.lon
        }

        val rendered = EarthCardRenderer.renderCard(
            item = item,
            width = CARD_W,
            height = CARD_H,
            homeLat = store.earthHomeLat,
            homeLon = store.earthHomeLon,
            homeCode = store.earthHomeCode,
            worldMap = worldMap,
            stubStyle = EarthStubStyle.fromKey(store.earthStubStyle),
        )
        cache.savePng(cache.earthCurrentCardFile, rendered)
        EarthGlanceWidget().updateAll(applicationContext)
        return Result.success()
    }

    companion object {
        const val KEY_RERENDER_ONLY = "rerender_only"
        const val CARD_W = 640
        const val CARD_H = 568
    }
}
