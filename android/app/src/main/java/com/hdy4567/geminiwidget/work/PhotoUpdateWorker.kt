package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.photo.PhotoGlanceWidget
import com.hdy4567.geminiwidget.widget.refreshAll

/** Moves the slideshow by [KEY_DELTA] photos (default: 1, or 0 while paused) and redraws the widget. */
class PhotoUpdateWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val store = WidgetSettingsStore(applicationContext)
        val count = WidgetCacheManager(applicationContext).listRawPhotoFiles().size
        if (count > 0) {
            val delta = inputData.getInt(KEY_DELTA, if (store.photoPaused) 0 else 1)
            store.photoCurrentIndex = (store.photoCurrentIndex + delta).mod(count)
        }
        PhotoGlanceWidget().refreshAll(applicationContext)
        return Result.success()
    }

    companion object {
        const val KEY_DELTA = "photo_delta"
    }
}
