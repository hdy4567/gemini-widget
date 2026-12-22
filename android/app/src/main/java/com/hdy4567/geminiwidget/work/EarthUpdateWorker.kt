package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardComposer
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.earth.EarthGlanceWidget
import com.hdy4567.geminiwidget.widget.refreshAll

/** Picks the next place. With [KEY_RERENDER_ONLY] it keeps the place and only redraws the card. */
class EarthUpdateWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val repo = EarthRepository(WidgetCacheManager(applicationContext))
        val keep = inputData.getBoolean(KEY_RERENDER_ONLY, false) &&
            WidgetSettingsStore(applicationContext).earthLastPlaceName.isNotEmpty()
        runCatching { repo.getOrFetchWorldMap() }
        if (!keep) {
            val item = repo.fetchNextEarthItem()
            // Offline: keep the last good card instead of replacing it with an empty photo.
            if (item.image != null || !WidgetCacheManager(applicationContext).earthSatelliteFile.exists()) {
                EarthCardComposer(applicationContext).save(item)
            }
        }
        EarthGlanceWidget().refreshAll(applicationContext)
        return Result.success()
    }

    companion object {
        const val KEY_RERENDER_ONLY = "rerender_only"
    }
}
