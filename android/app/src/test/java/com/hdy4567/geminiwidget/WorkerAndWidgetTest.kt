package com.hdy4567.geminiwidget

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.widget.FrameLayout
import android.widget.RemoteViews
import android.widget.ViewFlipper
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthShelf
import com.hdy4567.geminiwidget.core.photo.PhotoCardComposer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.cardBudget
import com.hdy4567.geminiwidget.widget.flipper
import com.hdy4567.geminiwidget.work.PhotoUpdateWorker
import kotlinx.coroutines.test.runTest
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

    private fun photos(n: Int) {
        cache.clearRawPhotos()
        for (i in 0 until n) {
            FileOutputStream(File(cache.photosRawDir, "photo_00$i.jpg")).use {
                bitmap(120, 90, Color.rgb(80, 140, 200)).compress(Bitmap.CompressFormat.JPEG, 90, it)
            }
        }
    }

    @Test
    fun photoWidgetGetsTheNextPhotosAndWrapsAround() = runTest {
        photos(3)
        store.photoPaused = false
        store.photoCurrentIndex = 1
        store.photoRotation.started(2)
        assertEquals(ListenableWorker.Result.success(), TestListenableWorkerBuilder<PhotoUpdateWorker>(ctx).build().doWork())
        assertEquals(0, store.photoCurrentIndex)

        store.photoPaused = true
        store.photoRotation.started(2)
        TestListenableWorkerBuilder<PhotoUpdateWorker>(ctx).build().doWork()
        assertEquals(0, store.photoCurrentIndex)
    }

    @Test
    fun photoCardIsDrawnAtTheAskedSizeForAnyIndex() {
        photos(2)
        store.photoFrameStyle = PhotoFrameShape.TRAVEL_CARD.key
        val card = PhotoCardComposer(ctx).compose(312, 232, 2f, index = 5)
        assertNotNull(card)
        assertEquals(624, card!!.width)
        assertEquals(464, card.height)
    }

    /** The launcher never says which card it shows, so it is worked out from the time. */
    @Test
    fun rotationFollowsTheClock() {
        store.photoIntervalSec = 10
        store.photoCurrentIndex = 4
        store.photoRotation.started(3, now = 1_000_000)
        assertEquals(0, store.photoRotation.settle(5, now = 1_015_000))
        // Settled: the same card stays first however late it is asked again.
        assertEquals(0, store.photoRotation.settle(5, now = 9_000_000))
        // Three cards were handed over: the fourth turn is back at the first.
        store.photoRotation.started(3, now = 0)
        assertEquals(0, store.photoRotation.settle(5, now = 30_000))
        assertEquals(0, store.photoRotation.settle(0))
    }

    @Test
    fun earthShelfKeepsPlacesInOrderAndDropsOldPictures() {
        val shelf = EarthShelf(ctx)
        val peru = EarthItem(
            "마추픽추", -13.1631, -72.5450, 13, country = "페루", countryCode = "PE", unesco = true, tempC = 17.5,
            image = bitmap(96, 85, Color.rgb(30, 80, 120)),
        )
        shelf.save(listOf(peru, peru.copy(name = "둘째")))
        shelf.save(listOf(peru, peru.copy(name = "사진 없음", image = null, tempC = null)))
        val back = shelf.load()
        assertEquals(listOf("마추픽추", "사진 없음"), back.map { it.name })
        assertTrue(back[0].unesco)
        assertEquals(17.5, back[0].tempC!!, 0.01)
        assertNotNull(back[0].image)
        assertEquals(null, back[1].image)
        assertEquals(1, cache.earthDir.listFiles { f -> f.name.startsWith("place_") }!!.size)

        val card = shelf.compose(back[0], 320, 284, 1f)
        assertEquals(320, card.bitmap.width)
        assertEquals("America/Lima", card.clock.zoneId)
    }

    @Test
    fun widgetTurnsItsCardsByItself() {
        val cards = List(3) {
            RemoteViews(ctx.packageName, R.layout.photo_card).apply { setImageViewBitmap(R.id.card_image, bitmap(10, 10, Color.RED)) }
        }
        val view = flipper(ctx, cards, 30).apply(ctx, FrameLayout(ctx)) as ViewFlipper
        assertEquals(3, view.childCount)
        assertEquals(30_000, view.flipInterval)
        assertTrue(view.isAutoStart)
    }

    /** All cards of an update must stay well below Android's limit of 1.5 screens of pictures. */
    @Test
    fun cardsStayBelowTheSystemLimit() {
        val screen = 2880L * 1800
        for (sizes in 1..4) for (card in listOf(200_000L, 420_000L, 1_440_000L)) {
            val n = cardBudget(screen, sizes, card)
            assertTrue(n in 1..8)
            if (n > 1) assertTrue(n * sizes * card <= screen)
        }
    }
}
