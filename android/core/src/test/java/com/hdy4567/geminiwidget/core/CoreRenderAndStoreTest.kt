package com.hdy4567.geminiwidget.core

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import androidx.test.core.app.ApplicationProvider
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.photo.PhotoFrameRenderer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class CoreRenderAndStoreTest {
    @Test
    fun settingsStorePersistsValuesAndMemos() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val store = WidgetSettingsStore(ctx)
        store.apiKey = "  my-test-key  "
        assertEquals("my-test-key", store.apiKey)

        store.addTaskMemo("오늘 일정 정리")
        store.addTaskMemo("안드로이드 위젯 확인")
        assertEquals(listOf("안드로이드 위젯 확인", "오늘 일정 정리"), store.taskMemos)

        store.removeTaskMemo("오늘 일정 정리")
        assertEquals(listOf("안드로이드 위젯 확인"), store.taskMemos)

        store.earthStubStyle = EarthStubStyle.AURORA.key
        assertEquals("aurora", store.earthStubStyle)
    }

    @Test
    fun earthCardRendererSupportsAllStubStyles() {
        val sat = Bitmap.createBitmap(320, 240, Bitmap.Config.ARGB_8888).apply {
            eraseColor(Color.rgb(30, 80, 120))
        }
        val item = EarthItem(
            name = "마추픽추",
            lat = -13.1631,
            lon = -72.5450,
            zoom = 13,
            country = "페루",
            countryCode = "PE",
            unesco = true,
            tempC = 17.4,
            image = sat,
        )

        for (style in EarthStubStyle.entries) {
            val rendered = EarthCardRenderer.renderCard(
                item = item,
                width = 320,
                height = 284,
                stubStyle = style,
            )
            assertEquals(320, rendered.width)
            assertEquals(284, rendered.height)
            // Corner pixel is transparent due to rounded card clipping
            assertEquals(0, Color.alpha(rendered.getPixel(0, 0)))
        }
    }

    @Test
    fun photoFrameRendererSupportsAllShapesAndCache() {
        val ctx = ApplicationProvider.getApplicationContext<Context>()
        val cache = WidgetCacheManager(ctx)
        val photo = Bitmap.createBitmap(320, 240, Bitmap.Config.ARGB_8888).apply {
            eraseColor(Color.rgb(120, 160, 200))
        }

        for (shape in PhotoFrameShape.entries) {
            val rendered = PhotoFrameRenderer.render(
                shape = shape,
                photo = photo,
                width = 320,
                height = 240,
                dateStr = "2026.12.21",
                index = 1,
                tripDay = 3,
                stripExtras = listOf(photo, photo),
            )
            assertEquals(320, rendered.width)
            assertEquals(240, rendered.height)
        }

        val last = PhotoFrameRenderer.render(PhotoFrameShape.POLAROID, photo, 320, 240)
        cache.savePng(cache.earthSatelliteFile, last)
        assertTrue(cache.earthSatelliteFile.exists())
        assertNotNull(cache.loadBitmap(cache.earthSatelliteFile))
    }

    @Test
    fun tripDayCountsFromTheEarliestPhoto() {
        val all = listOf("2026.12.21", "2026.12.19", "2026.12.25")
        assertEquals(1, PhotoFrameRenderer.tripDay("2026.12.19", all))
        assertEquals(3, PhotoFrameRenderer.tripDay("2026.12.21", all))
    }
}
