package com.hdy4567.geminiwidget.core.render

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sqrt
import kotlin.random.Random

/** Open-licensed stand-ins for the Windows fonts used by widgets/ (see assets/fonts/LICENSE.txt). */
object CardFonts {
    @Volatile
    private var appContext: Context? = null
    private val cache = ConcurrentHashMap<String, Typeface>()

    fun init(context: Context) {
        appContext = context.applicationContext
    }

    private fun load(name: String, fallback: Typeface): Typeface {
        cache[name]?.let { return it }
        val ctx = appContext ?: return fallback
        return runCatching { Typeface.createFromAsset(ctx.assets, "fonts/$name.ttf") }
            .getOrNull()?.also { cache[name] = it } ?: fallback
    }

    val din get() = load("barlow_400regular", Typeface.DEFAULT)                  // bahnschrift.ttf
    val dinSemiBold get() = load("barlow_600semibold", Typeface.DEFAULT_BOLD)    // bahnschrift.ttf SemiBold
    val dinBold get() = load("barlow_700bold", Typeface.DEFAULT_BOLD)            // bahnschrift.ttf Bold
    val serifItalic get() = load("gelasio_400regular_italic", Typeface.SERIF)    // georgiai.ttf
    val serifBold get() = load("gelasio_700bold", Typeface.SERIF)                // georgiab.ttf
    val mono get() = load("inconsolata_400regular", Typeface.MONOSPACE)          // consola.ttf
    val monoBold get() = load("inconsolata_700bold", Typeface.MONOSPACE)         // consolab.ttf
    val typewriter get() = load("courierprime_700bold", Typeface.MONOSPACE)      // courbd.ttf
    val bookBold get() = load("caladea_700bold", Typeface.SERIF)                 // cambriab.ttf
    val black get() = load("archivoblack_400regular", Typeface.DEFAULT_BOLD)     // ariblk.ttf
    val hand get() = load("patrickhand_400regular", Typeface.DEFAULT)            // segoepr.ttf
    val symbol get() = load("gw_symbols", Typeface.DEFAULT)                      // seguisym.ttf
    val ko: Typeface get() = Typeface.DEFAULT                                    // malgun.ttf
    val koBold: Typeface get() = Typeface.DEFAULT_BOLD                           // malgunbd.ttf
}

/**
 * A bitmap addressed in the logical pixels of the desktop widgets (320x240 etc.) but
 * drawn at [scale] device pixels each, so layouts match the original and stay sharp.
 */
internal class Surface(val w: Int, val h: Int, val scale: Float) {
    val bitmap: Bitmap = Bitmap.createBitmap(
        max(1, (w * scale).roundToInt()), max(1, (h * scale).roundToInt()), Bitmap.Config.ARGB_8888,
    )
    val canvas = Canvas(bitmap).apply { scale(bitmap.width / w.toFloat(), bitmap.height / h.toFloat()) }
    private val full get() = RectF(0f, 0f, w.toFloat(), h.toFloat())

    /** Copy of this surface that only keeps what [mask] paints; paint holes with [CLEAR]. */
    fun masked(mask: Canvas.(Paint) -> Unit): Surface {
        val out = Surface(w, h, scale)
        out.canvas.mask(fill(Color.WHITE))
        out.canvas.drawBitmap(bitmap, null, full, Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_IN) })
        return out
    }

    fun rounded(radius: Int, holes: Canvas.() -> Unit = {}): Surface = masked { p ->
        drawRoundRect(full, radius.toFloat(), radius.toFloat(), p)
        holes()
    }

    /** Uneven ink: lowers the alpha of random logical pixels to [low]. */
    fun speckle(share: Float, low: Float, seed: Int) {
        val rnd = Random(seed)
        val px = IntArray(w * h) { Color.argb(if (rnd.nextFloat() < share) (low * 255).toInt() else 255, 0, 0, 0) }
        canvas.drawBitmap(
            Bitmap.createBitmap(px, w, h, Bitmap.Config.ARGB_8888), null, full,
            Paint().apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN) },
        )
    }

    fun drawOn(target: Canvas, x: Float, y: Float) =
        target.drawBitmap(bitmap, null, RectF(x, y, x + w, y + h), Paint(Paint.FILTER_BITMAP_FLAG))

    /** Frosted pill: blurs what is under [box], tints it and returns its mean brightness (0..255). */
    fun glass(box: Rect, radius: Float, sigma: Float, tint: Int, alpha: Float): Float {
        val sx = bitmap.width / w.toFloat()
        val sy = bitmap.height / h.toFloat()
        val l = (box.left * sx).toInt().coerceIn(0, bitmap.width - 1)
        val t = (box.top * sy).toInt().coerceIn(0, bitmap.height - 1)
        val rw = (box.width() * sx).roundToInt().coerceIn(1, bitmap.width - l)
        val rh = (box.height() * sy).roundToInt().coerceIn(1, bitmap.height - t)
        val px = IntArray(rw * rh)
        bitmap.getPixels(px, 0, rw, l, t, rw, rh)
        blur(px, rw, rh, sigma * sx)
        var sum = 0.0
        for (i in px.indices) {
            px[i] = mix(px[i], tint, alpha)
            sum += luma(px[i])
        }
        val shader = BitmapShader(
            Bitmap.createBitmap(px, rw, rh, Bitmap.Config.ARGB_8888), Shader.TileMode.CLAMP, Shader.TileMode.CLAMP,
        ).apply {
            setLocalMatrix(Matrix().apply {
                setScale(box.width() / rw.toFloat(), box.height() / rh.toFloat())
                postTranslate(box.left.toFloat(), box.top.toFloat())
            })
        }
        canvas.drawRoundRect(RectF(box), radius, radius, Paint(Paint.ANTI_ALIAS_FLAG).apply { this.shader = shader })
        return (sum / px.size).toFloat()
    }
}

internal val CLEAR = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) }

internal fun scaleOf(w: Int, h: Int): Float = min(w, h) / 232f
internal fun px(base: Int, k: Float, lo: Int = 1): Int = max(lo, (base * k).roundToInt())

internal fun fill(color: Int) = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }
internal fun stroke(color: Int, width: Float) = fill(color).apply {
    style = Paint.Style.STROKE
    strokeWidth = width
}

internal fun textPaint(face: Typeface, size: Int, color: Int) = fill(color).apply {
    typeface = face
    textSize = size.toFloat()
    isSubpixelText = true
}

/** [ax]: 0 left, 0.5 centre, 1 right. Vertically centred on [cy] like Pillow's "?m" anchors. */
internal fun Canvas.textMid(text: String, x: Float, cy: Float, p: Paint, ax: Float = 0f) {
    val fm = p.fontMetrics
    drawText(text, x - p.measureText(text) * ax, cy - (fm.ascent + fm.descent) / 2f, p)
}

/** Pillow draws outlines inside the box; Android centres them on the edge. */
internal fun Canvas.outline(l: Float, t: Float, r: Float, b: Float, radius: Float, width: Float, color: Int) {
    val i = width / 2f
    drawRoundRect(RectF(l + i, t + i, r - i, b - i), max(0f, radius - i), max(0f, radius - i), stroke(color, width))
}

internal fun Canvas.ring(cx: Float, cy: Float, r: Float, width: Float, color: Int) =
    drawCircle(cx, cy, r - width / 2f, stroke(color, width))

internal fun Canvas.hDashes(x0: Float, x1: Float, y: Float, color: Int, on: Int = 2, off: Int = 2) {
    val p = Paint().apply { this.color = color }
    var x = x0
    while (x < x1) {
        drawRect(x, y, min(x + on, x1) + 1f, y + 1f, p)
        x += on + off
    }
}

internal fun fitText(text: String, p: Paint, maxW: Float): String {
    if (p.measureText(text) <= maxW) return text
    var t = text
    while (t.isNotEmpty() && p.measureText("$t…") > maxW) t = t.dropLast(1)
    return "$t…"
}

internal fun centerCrop(sw: Int, sh: Int, dw: Float, dh: Float): Rect =
    if (sw / sh.toFloat() > dw / dh) {
        val nw = (sh * dw / dh).roundToInt().coerceIn(1, sw)
        Rect((sw - nw) / 2, 0, (sw - nw) / 2 + nw, sh)
    } else {
        val nh = (sw * dh / dw).roundToInt().coerceIn(1, sh)
        Rect(0, (sh - nh) / 2, sw, (sh - nh) / 2 + nh)
    }

internal fun Canvas.photo(src: Bitmap, box: Rect, paint: Paint = Paint(Paint.FILTER_BITMAP_FLAG)) =
    drawBitmap(src, centerCrop(src.width, src.height, box.width().toFloat(), box.height().toFloat()), box, paint)

/** Halves big photos first: plain bilinear filtering shimmers below half size. */
internal fun shrinkFor(src: Bitmap, needW: Int, needH: Int): Bitmap {
    var b = src
    while (b.width / 2 >= needW && b.height / 2 >= needH) {
        b = Bitmap.createScaledBitmap(b, b.width / 2, b.height / 2, true)
    }
    return b
}

internal fun mix(a: Int, b: Int, t: Float): Int = Color.rgb(
    (Color.red(a) + (Color.red(b) - Color.red(a)) * t).roundToInt(),
    (Color.green(a) + (Color.green(b) - Color.green(a)) * t).roundToInt(),
    (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * t).roundToInt(),
)

internal fun luma(c: Int): Float = 0.299f * Color.red(c) + 0.587f * Color.green(c) + 0.114f * Color.blue(c)

/** Opaque [w]x[h] grain: every pixel of [base] shifted by the same random amount on all channels. */
internal fun grain(w: Int, h: Int, amount: Int, seed: Int, base: (Int) -> Int): Bitmap {
    val rnd = Random(seed)
    val row = IntArray(w) { base(it) }
    val px = IntArray(w * h) { i ->
        val c = row[i % w]
        val n = rnd.nextInt(-amount, amount + 1)
        Color.rgb(
            (Color.red(c) + n).coerceIn(0, 255), (Color.green(c) + n).coerceIn(0, 255), (Color.blue(c) + n).coerceIn(0, 255),
        )
    }
    return Bitmap.createBitmap(px, w, h, Bitmap.Config.ARGB_8888)
}

/** Gaussian blur (three box passes, edges repeated). */
internal fun blur(px: IntArray, w: Int, h: Int, sigma: Float) {
    val r = ((sqrt(4f * sigma * sigma + 1f) - 1f) / 2f).roundToInt()
    if (r < 1) return
    val tmp = IntArray(px.size)
    repeat(3) {
        boxPass(px, tmp, w, h, r, 1, w)
        boxPass(tmp, px, h, w, r, w, 1)
    }
}

private fun boxPass(src: IntArray, dst: IntArray, n: Int, lines: Int, r: Int, step: Int, lineStep: Int) {
    val d = 2 * r + 1
    for (line in 0 until lines) {
        val o = line * lineStep
        var a = 0; var red = 0; var g = 0; var b = 0
        fun add(i: Int, s: Int) {
            val c = src[o + i.coerceIn(0, n - 1) * step]
            a += s * (c ushr 24); red += s * (c shr 16 and 255); g += s * (c shr 8 and 255); b += s * (c and 255)
        }
        for (i in -r..r) add(i, 1)
        for (i in 0 until n) {
            dst[o + i * step] = (a / d shl 24) or (red / d shl 16) or (g / d shl 8) or (b / d)
            add(i + r + 1, 1)
            add(i - r, -1)
        }
    }
}
