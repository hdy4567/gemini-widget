package com.hdy4567.geminiwidget.work

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.glance.appwidget.updateAll
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoFrameRenderer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.photo.PhotoStorageManager
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.photo.PhotoGlanceWidget

class PhotoUpdateWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val store = WidgetSettingsStore(applicationContext)
        val cache = WidgetCacheManager(applicationContext)
        val storage = PhotoStorageManager(applicationContext, cache)
        val photos = storage.listCachedPhotos()

        if (photos.isEmpty()) {
            PhotoGlanceWidget().updateAll(applicationContext)
            return Result.success()
        }

        val delta = inputData.getInt(KEY_DELTA, if (store.photoPaused) 0 else 1)
        val count = photos.size
        val nextIndex = (((store.photoCurrentIndex + delta) % count) + count) % count
        store.photoCurrentIndex = nextIndex

        val targetFile = photos[nextIndex]
        val bmp = BitmapFactory.decodeFile(targetFile.absolutePath)
        if (bmp != null) {
            val shape = PhotoFrameShape.fromKey(store.photoFrameStyle)
            val extras = mutableListOf<Bitmap>()
            if (shape == PhotoFrameShape.STRIP && count > 1) {
                for (offset in 1..2) {
                    val extraFile = photos[(nextIndex + offset) % count]
                    BitmapFactory.decodeFile(extraFile.absolutePath)?.let { extras.add(it) }
                }
            }
            val dateStr = storage.readPhotoDate(targetFile)
            val rendered = PhotoFrameRenderer.render(
                shape = shape,
                photo = bmp,
                width = CARD_W,
                height = CARD_H,
                dateStr = dateStr,
                index = nextIndex + 1,
                tripDay = nextIndex + 1,
                stripExtras = extras,
            )
            cache.savePng(cache.photoCurrentRenderedFile, rendered)
        }

        PhotoGlanceWidget().updateAll(applicationContext)
        return Result.success()
    }

    companion object {
        const val KEY_DELTA = "photo_delta"
        const val CARD_W = 640
        const val CARD_H = 480
    }
}
