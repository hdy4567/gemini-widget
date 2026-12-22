package com.hdy4567.geminiwidget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.workDataOf
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardComposer
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.photo.PhotoCardComposer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.work.EarthUpdateWorker
import com.hdy4567.geminiwidget.work.PhotoUpdateWorker
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.io.FileOutputStream

@RunWith(RobolectricTestRunner::class)
class WorkerAndWidgetTest {
    private val ctx: Context = ApplicationProvider.getApplicationContext()
    private val cache = WidgetCacheManager(ctx)
    private val store = WidgetSettingsStore(ctx)

    private fun bitmap(w: Int, h: Int, color: Int) = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).apply { eraseColor(color) }

    @Test
    fun photoStepWrapsAroundAndCardIsDrawnAtTheAskedSize() = runTest {
        cache.clearRawPhotos()
        for (i in 0..1) {
            FileOutputStream(File(cache.photosRawDir, "photo_00$i.jpg")).use {
                bitmap(120, 90, Color.rgb(80, 140, 200)).compress(Bitmap.CompressFormat.JPEG, 90, it)
            }
        }
        store.photoFrameStyle = PhotoFrameShape.TRAVEL_CARD.key
        store.photoCurrentIndex = 0

        val worker = TestListenableWorkerBuilder<PhotoUpdateWorker>(ctx)
            .setInputData(workDataOf(PhotoUpdateWorker.KEY_DELTA to -1)).build()
        assertEquals(ListenableWorker.Result.success(), worker.doWork())
        assertEquals(1, store.photoCurrentIndex)

        val card = PhotoCardComposer(ctx).compose(312, 232, 2f)
        assertNotNull(card)
        assertEquals(624, card!!.width)
        assertEquals(464, card.height)
    }

    /** The settings screen used to paint the finished card onto itself. */
    @Test
    fun redrawingEarthKeepsTheRawSatellitePhotoAndDetails() = runTest {
        val composer = EarthCardComposer(ctx)
        composer.save(
            EarthItem(
                "마추픽추", -13.1631, -72.5450, 13, country = "페루", countryCode = "PE", unesco = true, tempC = 17.5,
                image = bitmap(96, 85, Color.rgb(30, 80, 120)),
            ),
        )
        val before = cache.earthSatelliteFile.readBytes()

        val worker = TestListenableWorkerBuilder<EarthUpdateWorker>(ctx)
            .setInputData(workDataOf(EarthUpdateWorker.KEY_RERENDER_ONLY to true)).build()
        assertEquals(ListenableWorker.Result.success(), worker.doWork())

        assertArrayEquals(before, cache.earthSatelliteFile.readBytes())
        val item = composer.current()
        assertTrue(item.unesco)
        assertEquals(17.5, item.tempC!!, 0.01)

        val card = composer.compose(320, 284, 1f)
        assertEquals(320, card.bitmap.width)
        assertEquals("America/Lima", card.clock.zoneId)
    }
}
