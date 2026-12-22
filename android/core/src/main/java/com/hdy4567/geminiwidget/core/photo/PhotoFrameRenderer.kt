package com.hdy4567.geminiwidget.core.photo

import android.graphics.Bitmap
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import com.hdy4567.geminiwidget.core.render.CLEAR
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.core.render.Surface
import com.hdy4567.geminiwidget.core.render.blur
import com.hdy4567.geminiwidget.core.render.fill
import com.hdy4567.geminiwidget.core.render.hDashes
import com.hdy4567.geminiwidget.core.render.luma
import com.hdy4567.geminiwidget.core.render.mix
import com.hdy4567.geminiwidget.core.render.outline
import com.hdy4567.geminiwidget.core.render.photo
import com.hdy4567.geminiwidget.core.render.px
import com.hdy4567.geminiwidget.core.render.ring
import com.hdy4567.geminiwidget.core.render.scaleOf
import com.hdy4567.geminiwidget.core.render.shrinkFor
import com.hdy4567.geminiwidget.core.render.stroke
import com.hdy4567.geminiwidget.core.render.textMid
import com.hdy4567.geminiwidget.core.render.textPaint
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.random.Random

/**
 * Port of the photo frames in widgets/photo_widget.py, stamp_frames.py, craft_frames.py and
 * travel_frames.py. [render]'s width/height are the desktop widget's pixels; `scale` only adds
 * resolution, so every number below is the one used by the original.
 */
object PhotoFrameRenderer {
    private const val WEEKDAY_KO = "월화수목금토일"
    private val WEEKDAY_EN = arrayOf("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
    private val MONTH_EN = arrayOf("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
    private val DATE = DateTimeFormatter.ofPattern("yyyy.MM.dd", Locale.US)
    private val GREY = Color.rgb(128, 128, 128)

    fun parseDate(date: String): LocalDate? = runCatching { LocalDate.parse(date, DATE) }.getOrNull()

    /** 1-based day of the trip: days since the earliest photo of the set (travel_frames.trip_day). */
    fun tripDay(current: String, all: List<String>): Int {
        val cur = parseDate(current) ?: return 1
        val first = all.mapNotNull { parseDate(it) }.minOrNull() ?: return 1
        return (cur.toEpochDay() - first.toEpochDay()).toInt() + 1
    }

    fun render(
        shape: PhotoFrameShape,
        photo: Bitmap,
        width: Int = 312,
        height: Int = 232,
        dateStr: String = "",
        index: Int = 1,
        tripDay: Int = 1,
        stripExtras: List<Bitmap> = emptyList(),
        scale: Float = 1f,
        seed: Int = 1,
    ): Bitmap {
        val date = dateStr.ifEmpty { LocalDate.now().format(DATE) }
        val dt = parseDate(date)
        val s = Surface(width, height, scale)
        val img = shrinkFor(photo, s.bitmap.width, s.bitmap.height)
        return when (shape) {
            PhotoFrameShape.POLAROID -> polaroid(s, img, date)
            PhotoFrameShape.FILM -> film(s, img)
            PhotoFrameShape.STAMP -> stamp(s, img, date)
            PhotoFrameShape.POSTMARK -> postmark(s, img, date, seed)
            PhotoFrameShape.AIRMAIL -> airmail(s, img, date)
            PhotoFrameShape.TICKET -> ticket(s, img, date, index)
            PhotoFrameShape.TAPE -> tape(s, img, date, seed)
            PhotoFrameShape.TAG -> tag(s, img, date)
            PhotoFrameShape.TRAVEL_CARD -> travelCard(s, img, dt, tripDay)
            PhotoFrameShape.BOARDING -> boarding(s, img, dt, tripDay)
            PhotoFrameShape.GLASS -> glass(s, img, dt)
            PhotoFrameShape.FILM_DATE -> filmDate(s, img, dt)
            PhotoFrameShape.PASSPORT -> passport(s, img, dt, seed)
            PhotoFrameShape.STRIP -> strip(s, listOf(img) + stripExtras, dt)
            else -> cutout(shape, s, img)
        }.bitmap
    }

    // ------------------------------------------------------------------ photo_widget.py
    private fun cutout(shape: PhotoFrameShape, s: Surface, img: Bitmap): Surface {
        val w = s.w.toFloat()
        val h = s.h.toFloat()
        val d = min(w, h)
        s.canvas.photo(img, Rect(0, 0, s.w, s.h))
        val arch = archPath(w, h, 0f)
        val out = s.masked { p ->
            when (shape) {
                PhotoFrameShape.CIRCLE -> drawCircle(w / 2, h / 2, d / 2, p)
                PhotoFrameShape.PILL -> drawRoundRect(RectF(0f, 0f, w, h), d / 2, d / 2, p)
                PhotoFrameShape.FLOWER -> drawPath(flowerPath(w, h), p)
                PhotoFrameShape.HEXAGON -> drawPath(hexagonPath(w, h), p)
                PhotoFrameShape.ARCH -> drawPath(arch, p)
                else -> drawRoundRect(RectF(0f, 0f, w, h), 26f, 26f, p)
            }
        }
        // Rim colours as the desktop shows them: translucent lines over the near-black colour key.
        when (shape) {
            PhotoFrameShape.ROUNDED -> out.canvas.outline(0f, 0f, w, h, 26f, 2f, Color.rgb(46, 46, 46))
            PhotoFrameShape.HEXAGON -> out.canvas.drawPath(hexagonPath(w, h), stroke(Color.rgb(149, 157, 170), 2f))
            PhotoFrameShape.ARCH -> out.canvas.drawPath(archPath(w, h, 1f), stroke(Color.rgb(198, 191, 177), 2f))
            else -> Unit
        }
        return out
    }

    private fun archPath(w: Float, h: Float, i: Float) = Path().apply {
        val d = min(w, h)
        val r = 14f - i
        arcTo(RectF(i, i, w - i, d - i), 180f, 180f)
        lineTo(w - i, h - i - r)
        arcTo(RectF(w - i - 2 * r, h - i - 2 * r, w - i, h - i), 0f, 90f)
        lineTo(i + r, h - i)
        arcTo(RectF(i, h - i - 2 * r, i + 2 * r, h - i), 90f, 90f)
        close()
    }

    private fun flowerPath(w: Float, h: Float) = Path().apply {
        for (i in 0 until 60) {
            val a = 2 * PI * i / 60
            val m = 1.0 + 0.06 * cos(8 * a)
            val x = (w / 2 + (w / 2 - 4) * m * cos(a)).toFloat()
            val y = (h / 2 + (h / 2 - 4) * m * sin(a)).toFloat()
            if (i == 0) moveTo(x, y) else lineTo(x, y)
        }
        close()
    }

    private fun hexagonPath(w: Float, h: Float) = Path().apply {
        val m = 2f
        val dx = max(16f, ((w - 2 * m) * 0.24f).toInt().toFloat())
        moveTo(m + dx, m)
        lineTo(w - m - dx, m)
        lineTo(w - m, h / 2)
        lineTo(w - m - dx, h - m)
        lineTo(m + dx, h - m)
        lineTo(m, h / 2)
        close()
    }

    private fun polaroid(s: Surface, img: Bitmap, date: String): Surface {
        val (w, h) = s.w to s.h
        val pad = max(10, (min(w, h) * 0.045f).toInt())
        val bottom = max(26, (h * 0.17f).toInt())
        val c = s.canvas
        c.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), 6f, 6f, fill(Color.rgb(248, 249, 250)))
        c.outline(0f, 0f, w.toFloat(), h.toFloat(), 6f, 1f, Color.rgb(218, 222, 228))
        val box = Rect(pad, pad, w - pad, h - bottom)
        c.photo(img, box)
        c.frame(box, Color.rgb(224, 228, 234))
        c.textMid(
            date, w / 2f, box.bottom + (bottom / 2).toFloat(),
            textPaint(CardFonts.serifItalic, max(9, (min(w, h) * 0.052f).toInt()), Color.rgb(95, 102, 114)), 0.5f,
        )
        return s
    }

    private fun film(s: Surface, img: Bitmap): Surface {
        val (w, h) = s.w to s.h
        val band = max(20, (h * 0.12f).toInt())
        val c = s.canvas
        c.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), 10f, 10f, fill(Color.rgb(22, 25, 31)))
        val box = Rect(10, band, w - 10, h - band)
        c.photo(img, box)
        c.frame(box, Color.rgb(58, 65, 78))
        val hole = max(7, band - 10)
        val top = (band - hole) / 2
        for (x in 14..(w - 25) step 22) {
            for (y in intArrayOf(top, h - band + top)) {
                c.drawRoundRect(RectF(x.toFloat(), y.toFloat(), x + 12f, y + hole + 1f), 2f, 2f, CLEAR)
            }
        }
        return s
    }

    /** One-pixel line just outside a pasted photo. */
    private fun Canvas.frame(b: Rect, color: Int) =
        outline(b.left - 1f, b.top - 1f, b.right + 1f, b.bottom + 1f, 0f, 1f, color)

    // ------------------------------------------------------------------ stamp_frames.py
    private fun paper(color: Int) = mix(color, GREY, 0.035f)

    private fun rule(color: Int) = mix(Color.BLACK, color, 0.78f)

    private fun perforate(s: Surface) {
        val t = max(14f, min(s.w, s.h) * 0.065f)
        val r = max(4, (t * 0.32f).roundToInt()).toFloat()
        fun edge(len: Int, draw: (Float) -> Unit) {
            val n = max(2, (len / t).roundToInt())
            for (i in 0..n) draw(i * len / n.toFloat())
        }
        edge(s.w) { s.canvas.drawCircle(it, 0f, r, CLEAR); s.canvas.drawCircle(it, s.h.toFloat(), r, CLEAR) }
        edge(s.h) { s.canvas.drawCircle(0f, it, r, CLEAR); s.canvas.drawCircle(s.w.toFloat(), it, r, CLEAR) }
    }

    private fun stampBase(s: Surface, img: Bitmap, box: Rect, paper: Int, ink: Int, date: String, textPx: Int, dy: Int) {
        val c = s.canvas
        c.drawColor(paper(paper))
        c.photo(img, box)
        c.frame(box, rule(paper))
        val perfR = max(4, (max(14f, min(s.w, s.h) * 0.065f) * 0.32f).roundToInt())
        val cy = ((box.bottom + s.h - 1 - perfR) / 2 + dy).toFloat()
        c.textMid(date, box.left.toFloat(), cy, textPaint(CardFonts.serifItalic, textPx, ink))
        c.textMid("430", box.right.toFloat(), cy, textPaint(CardFonts.serifBold, textPx, ink), 1f)
    }

    private fun stamp(s: Surface, img: Bitmap, date: String): Surface {
        val m = min(s.w, s.h)
        val pad = max(12, (m * 0.06f).toInt())
        val caption = max(4, (m * 0.018f).toInt())
        stampBase(
            s, img, Rect(pad, pad, s.w - pad, s.h - pad - caption),
            Color.rgb(248, 247, 244), Color.rgb(55, 58, 66), date, max(11, (11 * m / 232f).roundToInt()), 0,
        )
        perforate(s)
        return s
    }

    private fun postmark(s: Surface, img: Bitmap, date: String, seed: Int): Surface {
        val m = min(s.w, s.h)
        val k = m / 232f
        val pad = max(12, (13 * k).roundToInt())
        val bottom = max(19, (19 * k).roundToInt())
        val (paper, ink) = palette(img)
        val box = Rect(pad, pad, s.w - pad, s.h - bottom)
        stampBase(s, img, box, paper, ink, date, max(11, (11 * k).roundToInt()), 1)
        cancellation(s, box.left + (m * 0.17f).toInt(), box.top + (m * 0.15f).toInt(), (m * 0.16f).toInt(), date, ink, seed)
        perforate(s)
        return s
    }

    /** Circular date cancellation with wavy lines; white ink on dark photos. */
    private fun cancellation(s: Surface, cx: Int, cy: Int, r: Int, date: String, ink: Int, seed: Int) {
        val x0 = max(0, cx - r)
        val y0 = max(0, cy - r)
        val x1 = min(s.w, (cx + r * 2.6f).toInt())
        val y1 = min(s.h, cy + r)
        var sum = 0f
        var n = 0
        for (y in y0 until y1 step 2) for (x in x0 until x1 step 2) {
            sum += luma(
                s.bitmap.getPixel(
                    (x * s.scale).toInt().coerceAtMost(s.bitmap.width - 1),
                    (y * s.scale).toInt().coerceAtMost(s.bitmap.height - 1),
                ),
            )
            n++
        }
        val base = if (n > 0 && sum / n < 55) Color.rgb(245, 244, 240) else ink
        val col = Color.argb(217, Color.red(base), Color.green(base), Color.blue(base))
        val layer = Surface(s.w, s.h, s.scale)
        val c = layer.canvas
        val (fx, fy) = cx.toFloat() to cy.toFloat()
        c.ring(fx, fy, r.toFloat(), 3f, col)
        c.ring(fx, fy, r * 0.7f, 2f, col)
        val short = if (date.length == 10) date.drop(2) else date
        c.textMid(short, fx, fy, textPaint(CardFonts.monoBold, max(10, (r * 0.38f).roundToInt()), col), 0.5f)

        val label = "PHOTO POST"
        val letter = textPaint(CardFonts.monoBold, max(8, (r * 0.25f).roundToInt()), col)
        label.forEachIndexed { i, ch ->
            val deg = -90f - 60f + 120f * i / (label.length - 1)
            val a = Math.toRadians(deg.toDouble())
            val tx = (cx + r * 0.85 * cos(a)).toFloat()
            val ty = (cy + r * 0.85 * sin(a)).toFloat()
            c.save()
            c.rotate(deg + 90f, tx, ty)
            c.textMid(ch.toString(), tx, ty, letter, 0.5f)
            c.restore()
        }
        for (line in 0 until 4) {
            val yy = cy - r * 0.45f + line * r * 0.3f
            val path = Path()
            for ((i, x) in ((cx + r + 4) until (cx + r * 3.2f).toInt() step 2).withIndex()) {
                val y = yy + sin((x - cx) / (r * 0.28f)) * r * 0.08f
                if (i == 0) path.moveTo(x.toFloat(), y) else path.lineTo(x.toFloat(), y)
            }
            c.drawPath(path, stroke(col, 3f))
        }
        layer.speckle(share = 0.15f, low = 0.6f, seed = seed)
        layer.drawOn(s.canvas, 0f, 0f)
    }

    /** (paper, ink) tuned to the photo: beige with a hint of its average tone, ink from its darker hues. */
    private fun palette(img: Bitmap): Pair<Int, Int> {
        val small = Bitmap.createScaledBitmap(img, 48, 48, true)
        val px = IntArray(48 * 48)
        small.getPixels(px, 0, 48, 0, 0, 48, 48)
        fun mean(p: List<Int>) = Color.rgb(
            p.sumOf { Color.red(it) } / p.size, p.sumOf { Color.green(it) } / p.size, p.sumOf { Color.blue(it) } / p.size,
        )
        val avg = mean(px.toList())
        val channels = listOf<(Int) -> Int>(Color::red, Color::green, Color::blue)
        fun spread(b: List<Int>, ch: (Int) -> Int) = b.maxOf(ch) - b.minOf(ch)
        val boxes = mutableListOf(px.toList())
        while (boxes.size < 6) { // median cut
            val b = boxes.maxByOrNull { x -> channels.maxOf { spread(x, it) } * x.size.toLong() } ?: break
            val ch = channels.maxByOrNull { spread(b, it) } ?: break
            if (spread(b, ch) == 0) break
            boxes.remove(b)
            val sorted = b.sortedBy(ch)
            boxes += sorted.take(sorted.size / 2)
            boxes += sorted.drop(sorted.size / 2)
        }
        val base = boxes.map { mean(it) }.filter { luma(it) > 35 && luma(it) < 150 }.minByOrNull { luma(it) } ?: avg
        val f = 70f / max(1f, luma(base))
        fun ch(v: Int) = (v * f).toInt().coerceIn(2, 120)
        return mix(Color.rgb(247, 242, 231), avg, 0.12f) to Color.rgb(ch(Color.red(base)), ch(Color.green(base)), ch(Color.blue(base)))
    }

    private fun airmail(s: Surface, img: Bitmap, date: String): Surface {
        val (w, h) = s.w to s.h
        val m = min(w, h)
        val band = max(10, (m * 0.06f).toInt())
        val cream = Color.rgb(248, 244, 236)
        val colors = intArrayOf(Color.rgb(200, 40, 50), cream, Color.rgb(30, 70, 150), cream)
        val stripe = band * 1.6f
        val c = s.canvas
        c.drawColor(cream)
        var x = -(w + h).toFloat()
        var i = 0
        while (x < w + h) {
            c.drawPath(
                Path().apply {
                    moveTo(x, 0f); lineTo(x + stripe, 0f); lineTo(x + stripe + h, h.toFloat()); lineTo(x + h, h.toFloat()); close()
                },
                fill(colors[i % 4]),
            )
            x += stripe
            i++
        }
        c.drawRect(band.toFloat(), band.toFloat(), (w - band).toFloat(), (h - band).toFloat(), fill(cream))
        val pad = band + max(6, (m * 0.035f).toInt())
        val box = Rect(pad, pad, w - pad, h - pad - (m * 0.09f).toInt())
        c.photo(img, box)
        val ink = Color.rgb(30, 70, 150)
        val cy = ((box.bottom + h - band) / 2).toFloat()
        c.textMid("PAR AVION", box.left.toFloat(), cy, textPaint(CardFonts.serifBold, max(9, (m * 0.052f).toInt()), ink))
        c.textMid(date, box.right.toFloat(), cy, textPaint(CardFonts.serifItalic, max(9, (m * 0.048f).toInt()), ink), 1f)
        return s.rounded(max(8, (m * 0.04f).toInt()))
    }

    // ------------------------------------------------------------------ craft_frames.py
    private fun ticket(s: Surface, img: Bitmap, date: String, index: Int): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val pad = px(15, k, 10)
        val stubW = px(40, k, 28)
        val notch = px(9, k, 6)
        val ink = Color.rgb(36, 92, 98)
        val stubX = w - stubW
        val c = s.canvas
        c.drawColor(paper(Color.rgb(246, 240, 226)))
        val box = Rect(pad, pad, stubX - pad / 2, h - pad)
        c.photo(img, box)
        c.frame(box, Color.rgb(214, 204, 182))
        val dash = px(5, k, 3)
        val gap = px(4, k, 3)
        var y = notch + gap
        while (y < h - notch - gap) {
            c.drawRect(stubX.toFloat(), y.toFloat(), stubX + 1f, min(y + dash, h - notch - gap) + 1f, Paint().apply { color = ink })
            y += dash + gap
        }
        val label = String.format(Locale.US, "No.%02d  ·  %s", index, date)
        val p = textPaint(CardFonts.din, px(11, k, 9), ink)
        if (p.measureText(label) + 4 <= h - 2 * notch) {
            val cx = stubX + stubW / 2f
            c.save()
            c.rotate(-90f, cx, h / 2f)
            c.textMid(label, cx, h / 2f, p, 0.5f)
            c.restore()
        }
        return s.rounded(px(8, k, 5)) {
            drawCircle(stubX.toFloat(), 0f, notch.toFloat(), CLEAR)
            drawCircle(stubX.toFloat(), h.toFloat(), notch.toFloat(), CLEAR)
        }
    }

    private fun tapePath(cx: Float, cy: Float, length: Float, width: Float, deg: Float, rnd: Random) = Path().apply {
        val a = Math.toRadians(deg.toDouble())
        val ux = cos(a).toFloat()
        val uy = sin(a).toFloat()
        val teeth = 5
        fun at(u: Float, v: Float) = (cx + ux * u - uy * v) to (cy + uy * u + ux * v)
        fun tooth(i: Int) = (rnd.nextFloat() * 4f - 2f) * if (i % 2 == 1) 1 else -1
        val pts = mutableListOf(at(-length / 2, -width / 2), at(length / 2, -width / 2))
        for (i in 1 until teeth) pts += at(length / 2 + tooth(i), -width / 2 + width * i / teeth)
        pts += at(length / 2, width / 2)
        pts += at(-length / 2, width / 2)
        for (i in teeth - 1 downTo 1) pts += at(-length / 2 + tooth(i), -width / 2 + width * i / teeth)
        pts.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x, y) else lineTo(x, y) }
        close()
    }

    private fun tape(s: Surface, img: Bitmap, date: String, seed: Int): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val rnd = Random(seed)
        val inset = px(9, k, 6)
        val pad = px(10, k, 7)
        val bottom = px(19, k, 14)
        val c = s.canvas
        val sheet = RectF(inset.toFloat(), inset.toFloat(), (w - inset).toFloat(), (h - inset).toFloat())
        c.drawRect(sheet, fill(paper(Color.rgb(250, 250, 247))))
        val box = Rect(inset + pad, inset + pad, w - inset - pad, h - inset - bottom)
        c.photo(img, box)
        c.textMid(
            date, (w - inset - pad).toFloat(), (box.bottom + h - inset) / 2f,
            textPaint(CardFonts.hand, px(10, k, 9), Color.rgb(90, 90, 96)), 1f,
        )
        val tl = px(64, k, 40).toFloat()
        val tw = px(18, k, 12).toFloat()
        val strips = listOf(
            tapePath(inset + tl * 0.22f, inset + tl * 0.12f, tl, tw, -38f + rnd.nextFloat() * 10f - 5f, rnd),
            tapePath(w - inset - tl * 0.22f, inset + tl * 0.12f, tl, tw, 38f + rnd.nextFloat() * 10f - 5f, rnd),
        )
        // Translucent over the paper, opaque where it hangs over the edge.
        for (p in strips) {
            c.save()
            c.clipRect(sheet)
            c.drawPath(p, fill(Color.argb(184, 236, 218, 168)))
            c.restore()
            c.save()
            c.clipOutRect(sheet)
            c.drawPath(p, fill(Color.rgb(236, 218, 168)))
            c.restore()
        }
        return s
    }

    private fun tag(s: Surface, img: Bitmap, date: String): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val pad = px(15, k, 10)
        val leftW = px(38, k, 26)
        val chamfer = px(26, k, 18).toFloat()
        val hole = px(7, k, 5).toFloat()
        val edge = Color.rgb(170, 138, 98)
        val c = s.canvas
        c.drawColor(paper(Color.rgb(206, 174, 130)))
        val box = Rect(leftW, pad, w - pad, h - px(19, k, 14))
        c.photo(img, box)
        c.frame(box, edge)
        c.textMid(date, box.right.toFloat(), ((box.bottom + h) / 2).toFloat(), textPaint(CardFonts.monoBold, px(10, k, 9), Color.rgb(78, 52, 30)), 1f)
        val hx = leftW / 2 + 1f
        val hy = (h / 2).toFloat()
        val ring = hole + px(4, k, 3)
        c.drawCircle(hx, hy, ring, fill(Color.rgb(232, 214, 184)))
        c.ring(hx, hy, ring, 1f, edge)
        return s.masked { p ->
            drawPath(
                Path().apply {
                    moveTo(chamfer, 0f); lineTo(w.toFloat(), 0f); lineTo(w.toFloat(), h.toFloat())
                    lineTo(chamfer, h.toFloat()); lineTo(0f, h - chamfer); lineTo(0f, chamfer); close()
                },
                p,
            )
            drawCircle(hx, hy, hole, CLEAR)
        }
    }

    // ------------------------------------------------------------------ travel_frames.py
    private fun travelCard(s: Surface, img: Bitmap, dt: LocalDate?, day: Int): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val pad = px(16, k, 12).toFloat()
        val c = s.canvas
        c.photo(img, Rect(0, 0, w, h))
        val stops = 17
        c.drawRect(0f, h * 0.5f, w.toFloat(), h.toFloat(), Paint().apply {
            shader = LinearGradient(
                0f, h * 0.5f, 0f, h.toFloat(),
                IntArray(stops) { Color.argb(((it / (stops - 1f)).pow(1.6f) * 210).toInt(), 8, 12, 20) }, null, Shader.TileMode.CLAMP,
            )
        })
        if (dt != null) {
            c.drawText(
                "${dt.monthValue}월 ${dt.dayOfMonth}일", pad, h - pad - px(18, k, 14),
                textPaint(CardFonts.koBold, px(22, k, 16), Color.WHITE),
            )
            c.drawText(
                "${dt.year} · ${WEEKDAY_KO[dt.dayOfWeek.value - 1]}요일", pad, h - pad,
                textPaint(CardFonts.ko, px(11, k, 9), Color.rgb(225, 230, 238)),
            )
        }
        val p = textPaint(CardFonts.koBold, px(10, k, 9), Color.rgb(20, 24, 32))
        val ch = px(22, k, 18).toFloat()
        val cw = p.measureText("DAY $day") + ch * 0.8f
        c.drawRoundRect(RectF(pad, pad, pad + cw, pad + ch), ch / 2, ch / 2, fill(Color.WHITE))
        c.textMid("DAY $day", pad + cw / 2, pad + ch / 2, p, 0.5f)
        return s.rounded(px(22, k, 14))
    }

    private fun boarding(s: Surface, img: Bitmap, dt: LocalDate?, day: Int): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val side = px(18, k, 12).toFloat()
        val ph = h - px(62, k, 48)
        val c = s.canvas
        c.drawColor(Color.WHITE)
        c.photo(img, Rect(0, 0, w, ph))
        val m = px(14, k, 10)
        c.hDashes(m.toFloat(), (w - m).toFloat(), ph.toFloat(), Color.rgb(200, 205, 214), px(4, k, 3), px(5, k, 3))
        val small = textPaint(CardFonts.din, px(8, k, 7), Color.rgb(130, 138, 150))
        val big = textPaint(CardFonts.din, px(24, k, 17), Color.rgb(22, 28, 40))
        val labelY = ph + px(12, k, 9).toFloat()
        val valueY = ph + px(31, k, 24).toFloat()
        val left = dt?.let { String.format(Locale.US, "%02d.%02d", it.monthValue, it.dayOfMonth) } ?: "--.--"
        val right = String.format(Locale.US, "%02d", day)
        c.textMid("DATE", side, labelY, small)
        c.textMid(left, side, valueY, big)
        c.textMid("DAY", w - side, labelY, small, 1f)
        c.textMid(right, w - side, valueY, big, 1f)
        val lx0 = side + big.measureText(left) + px(12, k, 8)
        val lx1 = w - side - big.measureText(right) - px(12, k, 8)
        val on = px(3, k, 2)
        c.hDashes(lx0, lx1, valueY, Color.rgb(170, 178, 190), on, px(6, k, 4) - on)
        c.textMid("✈", (lx0 + lx1) / 2, valueY - 1, textPaint(CardFonts.symbol, px(16, k, 12), Color.rgb(37, 99, 235)), 0.5f)
        val footY = h - px(11, k, 8).toFloat()
        if (dt != null) c.textMid("${dt.year} · ${WEEKDAY_EN[dt.dayOfWeek.value - 1]}", side, footY, small)
        c.textMid("BOARDING PASS", w - side, footY, small, 1f)
        val r = px(9, k, 6).toFloat()
        return s.rounded(px(16, k, 10)) {
            drawCircle(0f, ph.toFloat(), r, CLEAR)
            drawCircle(w.toFloat(), ph.toFloat(), r, CLEAR)
        }
    }

    private fun glass(s: Surface, img: Bitmap, dt: LocalDate?): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        s.canvas.photo(img, Rect(0, 0, w, h))
        if (dt != null) {
            val m = px(12, k, 8)
            val bh = px(30, k, 22)
            val text = "${dt.format(DATE)} · ${WEEKDAY_KO[dt.dayOfWeek.value - 1]}요일"
            val p = textPaint(CardFonts.koBold, px(11, k, 9), Color.WHITE)
            val box = Rect(m, h - m - bh, min(w, (m + p.measureText(text) + px(28, k, 20)).toInt()), h - m)
            val r = (bh / 2).toFloat()
            val mean = s.glass(box, r, px(14, k, 8).toFloat(), Color.WHITE, 0.32f)
            s.canvas.outline(box.left.toFloat(), box.top.toFloat(), box.right.toFloat(), box.bottom.toFloat(), r, 1f, Color.WHITE)
            if (mean > 150) p.color = Color.rgb(20, 24, 32)
            s.canvas.textMid(text, box.exactCenterX(), box.exactCenterY(), p, 0.5f)
        }
        return s.rounded(px(22, k, 14))
    }

    private fun filmDate(s: Surface, img: Bitmap, dt: LocalDate?): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val c = s.canvas
        c.photo(img, Rect(0, 0, w, h), Paint(Paint.FILTER_BITMAP_FLAG).apply {
            colorFilter = ColorMatrixColorFilter(ColorMatrix().apply { setScale(1.05f, 1f, 0.93f, 1f) })
        })
        vignette(c, w, h, px(40, k, 20).toFloat())
        c.drawColor(Color.argb(13, 128, 128, 128)) // faded film base
        if (dt != null) {
            val text = String.format(Locale.US, "'%02d %02d %02d", dt.year % 100, dt.monthValue, dt.dayOfMonth)
            val p = textPaint(CardFonts.monoBold, px(15, k, 11), Color.rgb(255, 140, 40))
            val x = w - px(16, k, 10) - p.measureText(text)
            val y = (h - px(14, k, 9)).toFloat()
            val glow = Paint(p).apply { maskFilter = BlurMaskFilter(2.2f * k / 0.577f, BlurMaskFilter.Blur.NORMAL) }
            repeat(2) { c.drawText(text, x, y, glow) }
            c.drawText(text, x, y, p)
        }
        return s.rounded(px(18, k, 12))
    }

    private fun vignette(c: Canvas, w: Int, h: Int, sigma: Float) {
        val mw = max(1, w / 4)
        val mh = max(1, h / 4)
        val m = Bitmap.createBitmap(mw, mh, Bitmap.Config.ARGB_8888)
        Canvas(m).drawOval(RectF(-mw * 0.25f, -mh * 0.25f, mw * 1.25f, mh * 1.25f), fill(Color.WHITE))
        val px = IntArray(mw * mh)
        m.getPixels(px, 0, mw, 0, 0, mw, mh)
        blur(px, mw, mh, sigma / 4)
        for (i in px.indices) px[i] = Color.argb(((255 - (px[i] ushr 24)) * 0.45f).toInt(), 10, 8, 6)
        c.drawBitmap(
            Bitmap.createBitmap(px, mw, mh, Bitmap.Config.ARGB_8888), null,
            RectF(0f, 0f, w.toFloat(), h.toFloat()), Paint(Paint.FILTER_BITMAP_FLAG),
        )
    }

    private fun passport(s: Surface, img: Bitmap, dt: LocalDate?, seed: Int): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        s.canvas.photo(img, Rect(0, 0, w, h))
        val sw = px(100, k, 76)
        val sh = px(58, k, 44)
        val m = px(10, k, 8)
        val col = Color.argb(235, 176, 30, 60)
        val layer = Surface(sw + 2 * m, sh + 2 * m, s.scale)
        val c = layer.canvas
        val (l, t, r, b) = floatArrayOf(m.toFloat(), m.toFloat(), (m + sw).toFloat(), (m + sh).toFloat())
        c.outline(l, t, r, b, px(10, k, 7).toFloat(), px(3, k, 2).toFloat(), col)
        val i = px(5, k, 3)
        c.outline(l + i, t + i, r - i, b - i, px(7, k, 5).toFloat(), 1f, col)
        val cx = m + sw / 2f
        val small = textPaint(CardFonts.din, px(9, k, 7), col)
        c.textMid("ARRIVED", cx, m + sh * 0.25f, small, 0.5f)
        if (dt != null) {
            c.textMid(
                String.format(Locale.US, "%02d %s", dt.dayOfMonth, MONTH_EN[dt.monthValue - 1]), cx, m + sh * 0.53f,
                textPaint(CardFonts.din, px(17, k, 12), col), 0.5f,
            )
            c.textMid(dt.year.toString(), cx, m + sh * 0.80f, small, 0.5f)
        }
        layer.speckle(share = 0.166f, low = 1 / 3f, seed = seed)
        val a = Math.toRadians(12.0)
        val rw = (abs(layer.w * cos(a)) + abs(layer.h * sin(a))).toFloat()
        val rh = (abs(layer.w * sin(a)) + abs(layer.h * cos(a))).toFloat()
        val x = w - px(4, k, 2) - rw / 2
        val y = h - px(2, k, 1) - rh / 2
        s.canvas.save()
        s.canvas.rotate(12f, x, y)
        layer.drawOn(s.canvas, x - layer.w / 2f, y - layer.h / 2f)
        s.canvas.restore()
        return s.rounded(px(20, k, 12))
    }

    private fun strip(s: Surface, photos: List<Bitmap>, dt: LocalDate?): Surface {
        val (w, h) = s.w to s.h
        val k = scaleOf(w, h)
        val pad = px(9, k, 6)
        val gap = px(6, k, 4)
        val foot = px(22, k, 16)
        val c = s.canvas
        c.drawColor(Color.rgb(24, 24, 28))
        val cw = (w - 2 * pad - 2 * gap) / 3
        val ch = h - 2 * pad - foot
        val r = px(8, k, 5).toFloat()
        for (i in 0 until 3) {
            val x = pad + i * (cw + gap)
            val img = shrinkFor(photos.getOrElse(i) { photos.first() }, (cw * s.scale).toInt(), (ch * s.scale).toInt())
            val cell = Surface(cw, ch, s.scale)
            cell.canvas.photo(img, Rect(0, 0, cw, ch))
            cell.rounded(r.toInt()).drawOn(c, x.toFloat(), pad.toFloat())
        }
        val cy = h - pad - foot / 2f + 2
        if (dt != null) {
            c.textMid(
                String.format(Locale.US, "%d.%02d", dt.year, dt.monthValue), pad + 2f, cy,
                textPaint(CardFonts.din, px(10, k, 8), Color.rgb(230, 230, 236)),
            )
        }
        c.textMid("● ● ●", w - pad - 2f, cy, textPaint(CardFonts.symbol, px(7, k, 6), Color.rgb(120, 120, 130)), 1f)
        return s.rounded(px(16, k, 10))
    }
}
