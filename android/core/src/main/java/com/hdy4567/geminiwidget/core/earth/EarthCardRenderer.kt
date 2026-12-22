package com.hdy4567.geminiwidget.core.earth

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import com.hdy4567.geminiwidget.core.render.CLEAR
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.core.render.Surface
import com.hdy4567.geminiwidget.core.render.blur
import com.hdy4567.geminiwidget.core.render.fill
import com.hdy4567.geminiwidget.core.render.fitText
import com.hdy4567.geminiwidget.core.render.grain
import com.hdy4567.geminiwidget.core.render.hDashes
import com.hdy4567.geminiwidget.core.render.mix
import com.hdy4567.geminiwidget.core.render.outline
import com.hdy4567.geminiwidget.core.render.px
import com.hdy4567.geminiwidget.core.render.ring
import com.hdy4567.geminiwidget.core.render.scaleOf
import com.hdy4567.geminiwidget.core.render.stroke
import com.hdy4567.geminiwidget.core.render.textMid
import com.hdy4567.geminiwidget.core.render.textPaint
import java.time.Instant
import java.time.format.DateTimeFormatter
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt

/**
 * Contents of the local-time pill of a card rendered with `liveClock = true`: a clock view goes
 * between [before] (icon and label) and [after] (temperature). Distances are logical pixels.
 */
class ClockPill(
    val before: Bitmap,
    val after: Bitmap,
    val top: Float,
    val right: Float,
    val textSize: Float,
    val zoneId: String,
)

/**
 * Port of widgets/earth_render.py and widgets/earth_stubs.py. width/height are the desktop
 * widget's pixels (320x284 by default); `scale` only adds resolution.
 */
object EarthCardRenderer {
    private val LIVE_CLOCK_FACE: Typeface get() = Typeface.create("sans-serif", Typeface.NORMAL)

    fun stubHeight(w: Int, h: Int): Int = px(44, scaleOf(w, h), 34)

    fun renderCard(
        item: EarthItem,
        width: Int = 320,
        height: Int = 284,
        homeLat: Double = 37.5665,
        homeLon: Double = 126.9780,
        homeCode: String = "SEL",
        worldMap: Bitmap? = null,
        stubStyle: EarthStubStyle = EarthStubStyle.DEFAULT,
        now: Instant = Instant.now(),
        scale: Float = 1f,
        satScale: Float = 1f,
        liveClock: Boolean = false,
        flightHover: Boolean = false,
    ): Bitmap {
        val k = scaleOf(width, height)
        val pad = px(14, k, 10)
        val stubH = stubHeight(width, height)
        val photoH = height - stubH
        val s = Surface(width, height, scale)
        val c = s.canvas
        c.drawColor(Color.rgb(214, 210, 200))
        satellite(c, item.image, width, photoH, height, satScale)

        val mmW = px(78, k, 56)
        val mmH = px(42, k, 30)
        miniMap(c, worldMap, RectF(pad.toFloat(), pad.toFloat(), (pad + mmW).toFloat(), (pad + mmH).toFloat()), homeLat, homeLon, item.lat, item.lon, k)
        timePill(s, pill(item, width, height, now, liveClock), liveClock)

        if (item.unesco) {
            val p = textPaint(CardFonts.din, px(8, k, 7), Color.rgb(40, 28, 0))
            val cw = p.measureText("UNESCO") + px(12, k, 8)
            val ch = px(15, k, 12).toFloat()
            val top = (pad + mmH + px(6, k, 4)).toFloat()
            c.drawRoundRect(RectF(pad.toFloat(), top, pad + cw, top + ch), ch / 2, ch / 2, fill(Color.rgb(255, 196, 64)))
            c.textMid("UNESCO", pad + cw / 2, top + ch / 2, p, 0.5f)
        }

        val ySub = (photoH - px(8, k, 6)).toFloat()
        val name = textPaint(CardFonts.koBold, px(16, k, 12), Color.WHITE)
        c.drawText(fitText(item.name, name, (width - 2 * pad).toFloat()), pad.toFloat(), ySub - px(16, k, 12), name)
        var x = pad.toFloat()
        if (item.country.isNotEmpty()) {
            val p = textPaint(CardFonts.ko, px(10, k, 8), Color.rgb(214, 222, 234))
            c.drawText("${item.country}  ·  ", x, ySub, p)
            x += p.measureText("${item.country}  ·  ")
        }
        c.drawText(EarthGeo.formatCoords(item.lat, item.lon), x, ySub, textPaint(CardFonts.mono, px(10, k, 8), Color.rgb(170, 184, 204)))

        val notch = px(5, k, 4)
        Stub(
            s, k, pad, photoH, stubH, notch, homeCode, item.countryCode.ifEmpty { "—" }.uppercase(), item.country,
            EarthGeo.haversineKm(homeLat, homeLon, item.lat, item.lon), flightHover,
        ).draw(stubStyle)

        return s.rounded(px(20, k, 12)) {
            drawCircle(0f, photoH.toFloat(), notch.toFloat(), CLEAR)
            drawCircle(width.toFloat(), photoH.toFloat(), notch.toFloat(), CLEAR)
            if (stubStyle == EarthStubStyle.COUPON) {
                val r = px(4, k, 3).toFloat()
                for (sx in -2 until width + px(10, k, 8) step px(10, k, 8)) drawCircle(sx.toFloat(), height.toFloat(), r, CLEAR)
            }
        }.bitmap
    }

    fun clockPill(item: EarthItem, width: Int, height: Int, scale: Float, now: Instant = Instant.now()): ClockPill {
        val p = pill(item, width, height, now, live = true)
        val h = p.height.toInt()
        fun part(w: Float, draw: Canvas.() -> Unit) = Surface(max(1, ceil(w).toInt()), h, scale).apply { canvas.draw() }.bitmap
        return ClockPill(
            before = part(p.clockX - p.iconX) {
                textMid(p.icon, 0f, h / 2f, p.iconP)
                textMid("현지 ", p.labelX - p.iconX, h / 2f + 1, p.label)
            },
            after = part(p.label.measureText(p.temp)) { textMid(p.temp, 0f, h / 2f + 1, p.tempP) },
            top = p.top,
            right = width - p.right + px(10, scaleOf(width, height), 7),
            textSize = p.clock.textSize,
            zoneId = EarthGeo.localTime(item.lat, item.lon, item.countryCode, now).zone.id,
        )
    }

    /** One satellite pixel is 1/[satScale] widget pixels, i.e. the photo is cropped, not zoomed. */
    private fun satellite(c: Canvas, sat: Bitmap?, w: Int, photoH: Int, h: Int, satScale: Float) {
        val dst = Rect(0, 0, w, photoH)
        if (sat != null) {
            val f = min(1f, min(sat.width / (w * satScale), sat.height / (h * satScale)))
            val sw = (w * satScale * f).roundToInt().coerceIn(1, sat.width)
            val sh = (photoH * satScale * f).roundToInt().coerceIn(1, sat.height)
            val l = (sat.width - sw) / 2
            val t = (sat.height - sh) / 2
            c.drawBitmap(sat, Rect(l, t, l + sw, t + sh), dst, Paint(Paint.FILTER_BITMAP_FLAG))
        } else {
            c.drawRect(dst, fill(Color.rgb(18, 24, 36)))
        }
        val stops = 17
        c.drawRect(0f, photoH * 0.38f, w.toFloat(), photoH.toFloat(), Paint().apply {
            shader = LinearGradient(
                0f, photoH * 0.38f, 0f, photoH.toFloat(),
                IntArray(stops) { Color.argb(((it / (stops - 1f)).pow(1.5f) * 220).toInt(), 6, 10, 18) }, null, Shader.TileMode.CLAMP,
            )
        })
    }

    private fun miniMap(
        c: Canvas, world: Bitmap?, box: RectF, homeLat: Double, homeLon: Double, lat: Double, lon: Double, k: Float,
    ) {
        val radius = px(8, k, 5).toFloat()
        val top = EarthGeo.worldPx(72.0, 0.0, 1).second.toFloat()
        val bottom = EarthGeo.worldPx(-60.0, 0.0, 1).second.toFloat()
        c.save()
        c.clipPath(Path().apply { addRoundRect(box, radius, radius, Path.Direction.CW) })
        if (world != null) {
            c.drawBitmap(world, Rect(0, top.roundToInt(), world.width, bottom.roundToInt()), box, Paint(Paint.FILTER_BITMAP_FLAG))
            c.drawRect(box, fill(Color.argb(89, 8, 12, 20)))
        } else {
            c.drawRect(box, fill(Color.rgb(18, 24, 36)))
        }
        c.restore()
        c.outline(box.left, box.top, box.right, box.bottom, radius, 1f, Color.WHITE)

        fun at(la: Double, lo: Double): Pair<Float, Float> {
            val (x, y) = EarthGeo.worldPx(la, lo, 1)
            return (box.left + x / 512 * box.width()).toFloat() to (box.top + (y - top) / (bottom - top) * box.height()).toFloat()
        }
        val (hx, hy) = at(homeLat, homeLon)
        val (dx, dy) = at(lat, lon)
        val wrapped = if (abs(dx - hx) > box.width() / 2) (if (dx > hx) dx - box.width() else dx + box.width()) else dx
        val line = stroke(Color.WHITE, 1f)
        for (i in 0 until 24 step 2) {
            val ax = hx + (wrapped - hx) * i / 24
            val bx = hx + (wrapped - hx) * (i + 1) / 24
            if (ax in box.left..box.right && bx in box.left..box.right) {
                c.drawLine(ax, hy + (dy - hy) * i / 24, bx, hy + (dy - hy) * (i + 1) / 24, line)
            }
        }
        val rDest = px(3, k, 2).toFloat()
        c.drawCircle(hx, hy, px(2, k, 2) + 0.5f, fill(Color.WHITE))
        c.drawCircle(dx, dy, rDest + 1.5f, fill(Color.WHITE))
        c.drawCircle(dx, dy, rDest + 0.5f, fill(Color.rgb(255, 72, 72)))
    }

    private class Pill(
        val left: Float, val top: Float, val right: Float, val height: Float, val iconX: Float, val labelX: Float, val clockX: Float,
        val clockW: Float, val icon: String, val clockText: String, val temp: String, val iconP: Paint, val label: Paint, val clock: Paint,
    ) {
        val tempP get() = Paint(label).apply { color = Color.rgb(186, 230, 253) }
    }

    private fun pill(item: EarthItem, w: Int, h: Int, now: Instant, live: Boolean): Pill {
        val k = scaleOf(w, h)
        val pad = px(14, k, 10).toFloat()
        val day = EarthGeo.isDaytime(item.lon, now)
        val icon = if (day) "☀" else "☾"
        val iconP = textPaint(CardFonts.symbol, px(12, k, 9), if (day) Color.rgb(255, 205, 80) else Color.rgb(200, 214, 255))
        val label = textPaint(CardFonts.ko, px(9, k, 8), Color.rgb(210, 218, 230))
        val clock = textPaint(if (live) LIVE_CLOCK_FACE else CardFonts.din, px(13, k, 10), Color.WHITE)
        val text = EarthGeo.localTime(item.lat, item.lon, item.countryCode, now).format(DateTimeFormatter.ofPattern("HH:mm"))
        val temp = item.tempC?.let { " · ${it.roundToInt()}°C" }.orEmpty()
        val clockW = if (live) clock.measureText("00:00") else clock.measureText(text)
        val iconW = iconP.measureText(icon) + px(5, k, 3)
        val labelW = label.measureText("현지 ")
        val left = (w - pad - (iconW + labelW + clockW + label.measureText(temp)) - px(20, k, 14)).toInt().toFloat()
        val iconX = left + px(10, k, 7)
        return Pill(
            left, pad, w - pad, px(24, k, 18).toFloat(), iconX, iconX + iconW, iconX + iconW + labelW, clockW,
            icon, text, temp, iconP, label, clock,
        )
    }

    private fun timePill(s: Surface, p: Pill, live: Boolean) {
        val c = s.canvas
        s.glass(
            Rect(p.left.toInt(), p.top.toInt(), p.right.toInt(), (p.top + p.height).toInt()),
            (p.height / 2).toInt().toFloat(), 6f, Color.rgb(10, 14, 22), 0.55f,
        )
        if (live) return
        val cy = p.top + p.height / 2
        c.textMid(p.icon, p.iconX, cy, p.iconP)
        c.textMid("현지 ", p.labelX, cy + 1, p.label)
        c.textMid(p.clockText, p.clockX, cy, p.clock)
        if (p.temp.isNotEmpty()) c.textMid(p.temp, p.clockX + p.clockW, cy + 1, p.tempP)
    }

    // ------------------------------------------------------------------ earth_stubs.py
    private class Stub(
        val s: Surface, val k: Float, val pad: Int, val top: Int, val stubH: Int, val notch: Int,
        val home: String, val dest: String, val country: String, val km: Double,
        val hover: Boolean,
    ) {
        val c = s.canvas
        val w = s.w
        val h = s.h
        val cy = top + stubH / 2

        fun p(v: Int, lo: Int = 1) = px(v, k, lo)
        fun plane(size: Int, color: Int) = textPaint(CardFonts.symbol, p(size, size - 2), color)
        fun paper(color: Int) = c.drawRect(0f, top.toFloat(), w.toFloat(), h.toFloat(), fill(color))
        fun perforation(color: Int) =
            c.hDashes(notch + 4f, w - notch - 4f, top.toFloat(), color, p(5, 3), p(5, 3))

        fun route(
            rightX: Float, paper: Int?, ink: Int, sub: Int, line: Int, plane: Int, meta: Int,
            face: Typeface, size: Int, on: Int = 2, off: Int = 2,
        ) {
            val code = textPaint(face, size, ink)
            val tiny = textPaint(CardFonts.ko, p(8, 7), sub)
            val bold = textPaint(CardFonts.koBold, p(8, 7), meta)
            val codeY = (cy - p(2, 1)).toFloat()
            val subY = (cy + p(13, 10)).toFloat()
            c.textMid(home, pad.toFloat(), codeY, code)
            c.textMid("출발", pad.toFloat(), subY, tiny)
            var x0 = pad + code.measureText(home) + p(10, 6)
            if (km < 10) {
                c.textMid("현재 위치", x0, codeY, textPaint(CardFonts.koBold, p(10, 8), meta))
                return
            }
            c.textMid(dest, rightX, codeY, code, 1f)
            val place = if (country.isEmpty()) "" else fitText(country, tiny, p(48, 36).toFloat())
            c.textMid(place, rightX, subY, tiny, 1f)
            if (paper != null) x0 = max(x0, pad + tiny.measureText("출발") + p(10, 6))
            val x1 = rightX - max(code.measureText(dest), tiny.measureText(place)) - p(10, 6)
            val mid = (x0 + x1) / 2
            val icon = plane(if (paper != null) 11 else 12, plane)
            if (paper != null) {
                c.hDashes(x0, x1, codeY, line, on, off)
                val pw = icon.measureText("✈") + 8
                c.drawRect(mid - pw / 2, codeY - 8, mid + pw / 2, codeY + 7, Paint().apply { color = paper })
            } else {
                c.hDashes(x0, mid - 9, codeY, line, on, off)
                c.hDashes(mid + 9, x1, codeY, line, on, off)
            }
            c.textMid("✈", mid, codeY, icon, 0.5f)
            c.textMid(fitText(EarthGeo.formatFlight(km), bold, max(20f, x1 - x0)), mid, subY, bold, 0.5f)
        }

        fun draw(style: EarthStubStyle) = when (style) {
            EarthStubStyle.DEFAULT -> default()
            EarthStubStyle.NEOBRUTAL -> neobrutal()
            EarthStubStyle.RETRO70S -> retro()
            EarthStubStyle.KRAFT -> kraft()
            EarthStubStyle.SUNSET -> sunset()
            EarthStubStyle.COUPON -> coupon()
            EarthStubStyle.AURORA -> aurora()
        }

        private fun default() {
            val stone = Color.rgb(214, 210, 200)
            val dash = Color.rgb(166, 162, 152)
            paper(stone)
            perforation(dash)
            val tab = p(44, 36)
            val x = w - tab
            c.drawRect(x.toFloat(), top + 1f, w.toFloat(), h.toFloat(), fill(if (hover) Color.rgb(44, 60, 94) else Color.rgb(28, 41, 68)))
            for (y in top + 3 until h - 3 step 6) {
                c.drawRect(x.toFloat(), y.toFloat(), x + 1f, min(y + 3, h - 3) + 1f, Paint().apply { color = dash })
            }
            c.textMid("✈", x + tab / 2f - p(2, 1), cy.toFloat(), plane(12, Color.rgb(125, 211, 252)), 0.5f)
            val blue = Color.rgb(3, 105, 161)
            route(
                (x - p(12, 8)).toFloat(), stone, Color.rgb(28, 35, 48), Color.rgb(110, 106, 98), Color.rgb(150, 146, 136), blue, blue,
                CardFonts.din, p(20, 15),
            )
        }

        private fun neobrutal() {
            val bg = Color.rgb(214, 200, 255)
            val ink = Color.rgb(20, 16, 40)
            paper(bg)
            perforation(Color.rgb(40, 30, 70))
            val bh = p(24, 20)
            val r = (w - pad).toFloat()
            val l = r - p(38, 30)
            val t = (cy - bh / 2).toFloat()
            val b = (cy + bh / 2).toFloat()
            c.drawRoundRect(RectF(l + 3, t + 3, r + 4, b + 4), 8f, 8f, fill(Color.BLACK))
            val o = if (hover) 2f else 0f // pressed-in look
            c.drawRoundRect(RectF(l + o, t + o, r + o + 1, b + o + 1), 8f, 8f, fill(if (hover) Color.rgb(120, 230, 175) else Color.rgb(150, 240, 190)))
            c.outline(l + o, t + o, r + o + 1, b + o + 1, 8f, 2f, Color.BLACK)
            c.textMid("✈", (l + r) / 2 + o, cy + o, plane(13, Color.BLACK), 0.5f)
            route(l - p(12, 8), bg, ink, Color.rgb(70, 60, 110), ink, ink, Color.rgb(60, 40, 120), CardFonts.black, p(15, 12), 3, 3)
        }

        private fun retro() {
            val bg = Color.rgb(246, 232, 200)
            paper(bg)
            perforation(Color.rgb(170, 120, 70))
            val tab = p(46, 38)
            val x = w - tab
            val bands = if (hover) {
                listOf(Color.rgb(248, 140, 60), Color.rgb(220, 90, 46), Color.rgb(250, 196, 70))
            } else {
                listOf(Color.rgb(236, 120, 40), Color.rgb(200, 70, 30), Color.rgb(240, 180, 50))
            }
            bands.forEachIndexed { i, color ->
                c.drawRect(x + (i * tab / 3f).toInt().toFloat(), top + 1f, w.toFloat(), h.toFloat(), Paint().apply { this.color = color })
            }
            c.textMid("✈", x + tab / 2f, cy.toFloat(), plane(14, Color.WHITE), 0.5f)
            route(
                (x - p(12, 8)).toFloat(), bg, Color.rgb(92, 46, 20), Color.rgb(150, 100, 60), Color.rgb(180, 120, 70),
                Color.rgb(220, 100, 30), Color.rgb(170, 80, 30), CardFonts.bookBold, p(18, 14), 3, 3,
            )
        }

        private fun noise(amount: Int, seed: Int, base: (Int) -> Int) = c.drawBitmap(
            grain(w, stubH, amount, seed, base), null, RectF(0f, top.toFloat(), w.toFloat(), h.toFloat()), Paint(),
        )

        private fun kraft() {
            noise(14, 5) { Color.rgb(196, 160, 116) }
            perforation(Color.rgb(120, 90, 60))
            val ink = Color.rgb(60, 36, 20)
            if (km < 10) {
                c.textMid("$home · 현재 위치", pad.toFloat(), cy - 4f, textPaint(CardFonts.koBold, p(12, 9), ink))
            } else {
                c.textMid("$home — $dest", pad.toFloat(), cy - 4f, textPaint(CardFonts.typewriter, p(16, 12), ink))
                val tiny = textPaint(CardFonts.ko, p(8, 7), Color.rgb(90, 60, 36))
                val text = EarthGeo.formatFlight(km) + if (country.isEmpty()) "" else " · $country"
                c.textMid(fitText(text, tiny, w - pad * 2 - 50f), pad.toFloat(), (cy + p(12, 9)).toFloat(), tiny)
            }
            val size = p(40, 32)
            val red = if (hover) Color.argb(245, 210, 40, 40) else Color.argb(225, 186, 36, 36)
            val x = w - pad - size / 2f - 2
            c.save()
            c.rotate(if (hover) 4f else 14f, x, cy.toFloat())
            c.ring(x, cy.toFloat(), size / 2f - 2, 2f, red)
            c.textMid("✈", x, cy.toFloat(), plane(15, red), 0.5f)
            c.restore()
        }

        private fun sunset() {
            val stops = intArrayOf(Color.rgb(255, 110, 90), Color.rgb(255, 170, 110), Color.rgb(190, 100, 200))
            noise(16, 9) { x ->
                val t = x / max(1f, w - 1f) * 2
                val i = min(1, t.toInt())
                mix(stops[i], stops[i + 1], t - i)
            }
            val r = p(15, 12)
            val x = (w - pad - r).toFloat()
            if (hover) c.drawCircle(x, cy.toFloat(), r + 2.5f, fill(Color.argb(120, 255, 255, 255)))
            c.drawCircle(x, cy.toFloat(), r + 0.5f, fill(Color.WHITE))
            c.textMid("✈", x, cy.toFloat(), plane(13, Color.rgb(230, 90, 120)), 0.5f)
            route(
                x - r - p(10, 6), null, Color.WHITE, Color.rgb(255, 236, 226), Color.WHITE, Color.WHITE, Color.WHITE,
                CardFonts.dinBold, p(20, 15),
            )
        }

        private fun coupon() {
            val bg = Color.rgb(255, 236, 214)
            val red = Color.rgb(180, 50, 40)
            paper(bg)
            val bh = p(26, 22)
            val r = w - pad + 2f
            val l = r - p(38, 30)
            val t = cy - bh / 2 - 1f
            val fg = if (hover) bg else red
            if (hover) {
                c.drawRoundRect(RectF(l, t, r + 1, cy + bh / 2f), 4f, 4f, fill(red))
            } else {
                c.outline(l, t, r + 1, cy + bh / 2f, 4f, 1f, red)
            }
            c.hDashes(l + 4, r - 4, t + 4, fg)
            c.textMid("✈", (l + r) / 2, cy + 2f, plane(13, fg), 0.5f)
            route(
                l - p(12, 8), bg, red, Color.rgb(190, 120, 90), Color.rgb(220, 150, 120), red, Color.rgb(170, 70, 50),
                CardFonts.dinBold, p(19, 15),
            )
        }

        private fun aurora() {
            val bg = Color.rgb(16, 20, 40)
            paper(bg)
            perforation(Color.rgb(60, 70, 110))
            val tab = p(44, 36)
            val x = w - tab
            val blob = Surface(tab, stubH, 1f)
            blob.canvas.drawColor(Color.rgb(60, 40, 140))
            blob.canvas.drawOval(RectF(-10f, -10f, 31f, 31f), fill(Color.rgb(40, 220, 200)))
            blob.canvas.drawOval(RectF(14f, 14f, 61f, 61f), fill(if (hover) Color.rgb(230, 100, 240) else Color.rgb(200, 80, 220)))
            val px = IntArray(tab * stubH)
            blob.bitmap.getPixels(px, 0, tab, 0, 0, tab, stubH)
            blur(px, tab, stubH, 9f)
            blob.bitmap.setPixels(px, 0, tab, 0, 0, tab, stubH)
            blob.drawOn(c, x.toFloat(), top.toFloat())
            c.textMid("✈", x + tab / 2f, cy.toFloat(), plane(14, Color.WHITE), 0.5f)
            route(
                (x - p(12, 8)).toFloat(), bg, Color.rgb(240, 244, 255), Color.rgb(140, 150, 190), Color.rgb(70, 80, 130),
                Color.rgb(120, 230, 210), Color.rgb(150, 200, 230), CardFonts.dinSemiBold, p(20, 15),
            )
        }
    }
}
