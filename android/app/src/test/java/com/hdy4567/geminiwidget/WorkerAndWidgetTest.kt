package com.hdy4567.geminiwidget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.workDataOf
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.work.EarthUpdateWorker
import com.hdy4567.geminiwidget.work.PhotoUpdateWorker
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.io.FileOutputStream

@RunWith(RobolectricTestRunner::class)
class WorkerAndWidgetTest {
    @Test
    fun photoUpdateWorkerRendersCachedPhotoIntoRenderedCard() = runTest {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val cache = WidgetCacheManager(ctx)
        cache.clearRawPhotos()

        val rawPhoto = File(cache.photosRawDir, "photo_000.jpg")
        val bmp = Bitmap.createBitmap(120, 90, Bitmap.Config.ARGB_8888).apply {
            eraseColor(Color.rgb(80, 140, 200))
        }
        FileOutputStream(rawPhoto).use { out ->
            bmp.compress(Bitmap.CompressFormat.JPEG, 90, out)
        }

        val store = WidgetSettingsStore(ctx)
        store.photoFrameStyle = PhotoFrameShape.TRAVEL_CARD.key
        store.photoCurrentIndex = 0

        val worker = TestListenableWorkerBuilder<PhotoUpdateWorker>(ctx)
            .setInputData(workDataOf(PhotoUpdateWorker.KEY_DELTA to 0))
            .build()

        val result = worker.doWork()
        assertEquals(ListenableWorker.Result.success(), result)
        assertTrue(cache.photoCurrentRenderedFile.exists())
    }

    @Test
    fun earthUpdateWorkerRerendersCuratedFallbackWhenOffline() = runTest {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val cache = WidgetCacheManager(ctx)
        val store = WidgetSettingsStore(ctx)
        store.earthLastPlaceName = "서울"
        store.earthLastCountry = "대한민국"
        store.earthLastCountryCode = "KR"
        store.earthLastLat = 37.5665
        store.earthLastLon = 126.9780

        val worker = TestListenableWorkerBuilder<EarthUpdateWorker>(ctx)
            .setInputData(workDataOf(EarthUpdateWorker.KEY_RERENDER_ONLY to true))
            .build()

        val result = worker.doWork()
        assertEquals(ListenableWorker.Result.success(), result)
        assertTrue(cache.earthCurrentCardFile.exists())
    }
}
