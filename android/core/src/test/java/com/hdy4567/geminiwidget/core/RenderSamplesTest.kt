package com.hdy4567.geminiwidget.core

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import androidx.test.core.app.ApplicationProvider
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.photo.PhotoFrameRenderer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.render.CardFonts
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import java.io.File
import java.time.Instant

/**
 * Draws every frame and stub with real graphics into build/render-samples, to compare with the
 * desktop widgets. The satellite and photo are synthetic: src/test/resources/sample.png.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class RenderSamplesTest {
    private val out = File("build/render-samples").apply { mkdirs() }
    private val sample: Bitmap = javaClass.classLoader!!.getResourceAsStream("sample.png").use { BitmapFactory.decodeStream(it) }

    init {
        CardFonts.init(ApplicationProvider.getApplicationContext<Context>())
    }

    private fun save(name: String, b: Bitmap) = File(out, "$name.png").outputStream().use { b.compress(Bitmap.CompressFormat.PNG, 100, it) }

    @Test
    fun photoFrames() {
        for (shape in PhotoFrameShape.entries) {
            val b = PhotoFrameRenderer.render(
                shape, sample, 312, 232, "2026.12.21", index = 1, tripDay = 3, stripExtras = listOf(sample, sample), scale = 2f,
            )
            assertEquals(624, b.width)
            // Every frame leaves its corners open, so the wallpaper shows through.
            if (shape != PhotoFrameShape.TAPE) assertEquals(shape.key, 0, Color.alpha(b.getPixel(0, 0)))
            save("photo_${shape.key}", b)
        }
    }

    @Test
    fun earthStubs() {
        val item = EarthItem(
            "마추픽추", -13.1631, -72.5450, 13, country = "페루", countryCode = "PE", unesco = true, tempC = 17.4, image = sample,
        )
        for (style in EarthStubStyle.entries) {
            save(
                "earth_${style.key}",
                EarthCardRenderer.renderCard(item, stubStyle = style, now = Instant.parse("2026-12-22T15:00:00Z"), scale = 2f, satScale = 2f),
            )
        }
    }
}
