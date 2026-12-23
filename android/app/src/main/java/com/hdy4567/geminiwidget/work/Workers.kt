package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.earth.EarthShelf
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.Widgets
import com.hdy4567.geminiwidget.window.Kind

/** Gives the photo widget the next few photos; the launcher turns them by itself. */
class PhotoUpdateWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val store = WidgetSettingsStore(applicationContext)
        if (!store.photoPaused) store.photoRotation.nextBatch(WidgetCacheManager(applicationContext).listRawPhotoFiles().size)
        Widgets.refresh(applicationContext, Kind.PHOTO)
        return Result.success()
    }
}

/** Fetches new places for the Earth widget. Offline it keeps the ones it has. */
class EarthUpdateWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val repo = EarthRepository(WidgetCacheManager(applicationContext))
        runCatching { repo.getOrFetchWorldMap() }
        val places = buildList {
            repeat(PLACES) {
                val next = repo.fetchNextEarthItem()
                if (next.image == null) return@buildList
                add(next)
            }
        }
        if (places.isEmpty()) return Result.retry()
        // Opened as a window in the meantime: that one looks after the shelf now.
        if (!Widgets.live(applicationContext, Kind.EARTH)) return Result.success()
        EarthShelf(applicationContext).save(places)
        Widgets.refresh(applicationContext, Kind.EARTH)
        return Result.success()
    }

    companion object {
        const val PLACES = 5
    }
}

/** Puts the floating buttons away again, like moving the mouse off a desktop widget. */
class HideControlsWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        Widgets.hideControls(applicationContext)
        return Result.success()
    }
}
