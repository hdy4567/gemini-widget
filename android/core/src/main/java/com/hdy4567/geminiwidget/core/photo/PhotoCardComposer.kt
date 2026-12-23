package com.hdy4567.geminiwidget.core.photo

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore

/** Draws the current photo in the chosen frame at whatever size the widget has. */
class PhotoCardComposer(context: Context) {
    private val store = WidgetSettingsStore(context)
    private val storage = PhotoStorageManager(context, WidgetCacheManager(context))

    init {
        CardFonts.init(context)
    }

    fun compose(width: Int, height: Int, scale: Float, index: Int = store.photoCurrentIndex): Bitmap? {
        val photos = storage.listCachedPhotos()
        if (photos.isEmpty()) return null
        val i = index.mod(photos.size)
        val photo = BitmapFactory.decodeFile(photos[i].absolutePath) ?: return null
        val shape = PhotoFrameShape.fromKey(store.photoFrameStyle)
        val date = storage.readPhotoDate(photos[i])
        val showsDay = shape == PhotoFrameShape.TRAVEL_CARD || shape == PhotoFrameShape.BOARDING
        return PhotoFrameRenderer.render(
            shape = shape,
            photo = photo,
            width = width,
            height = height,
            dateStr = date,
            index = i + 1,
            tripDay = if (showsDay) PhotoFrameRenderer.tripDay(date, photos.map { storage.readPhotoDate(it) }) else 1,
            stripExtras = if (shape == PhotoFrameShape.STRIP) {
                (1..2).mapNotNull { BitmapFactory.decodeFile(photos[(i + it) % photos.size].absolutePath) }
            } else {
                emptyList()
            },
            scale = scale,
            seed = photos[i].name.hashCode(),
        )
    }
}
