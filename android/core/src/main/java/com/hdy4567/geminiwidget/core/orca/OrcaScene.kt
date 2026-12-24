package com.hdy4567.geminiwidget.core.orca

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RadialGradient
import android.graphics.Shader
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

/** What moves in the scene, with the names and values of the original's View. As created: nothing does. */
class OrcaMotion {
    var phase = 0f // wave position
    var swell = 0f // 0 calm .. 1 something is happening
    var spy = 0f // 0 cruising .. 1 head fully out of the water
    var lean = 0f // -1 .. 1, the head follows the pointer
    var nod = 0f // how far the head dips
    var splash = -1f // 0..1 progress of a splash, < 0: none
}

/**
 * The picture behind the Orca widget: a winter fjord seen in cross-section, as widgets/orca_render.py draws it.
 * The orca is only there while Orca runs. Units are the original's logical pixels (= dp).
 */
object OrcaScene {
    const val LIST_TOP = 103
    const val BOT_H = 25
    const val BOT_GAP = 3
    private const val WATER_Y = 98f
    private const val WIDTH = 320f
    private const val TEXT_MARGIN = 120f
    private const val SEA_DEPTH = 225f
    private const val SUN_R = 11f
    private const val MOON_R = 9f
    private const val LOW_SUN = 56f

    private const val BLACK = 0x11181E
    private const val WHITE = 0xF7F5F1
    private const val SADDLE = 0x86939E

    private val FAR = floatArrayOf(0f, 88f, 26f, 80f, 52f, 86f, 84f, 76f, 112f, 85f, 150f, 79f, 186f, 87f, 220f, 74f, 252f, 83f, 286f, 72f, 320f, 82f)
    private val NEAR = floatArrayOf(0f, 92f, 40f, 95f, 96f, 96f, 168f, 97f, 204f, 93f, 228f, 86f, 246f, 91f, 272f, 80f, 294f, 88f, 320f, 78f)

    /** x as a share of the width, y, radius, brightness: what the original's random generator gives. */
    private val STARS = floatArrayOf(
        0.2360f, 11.02f, 0.6f, 0.563f, 0.0901f, 5.35f, 0.9f, 0.805f, 0.8005f, 56.03f, 0.45f, 0.586f, 0.3602f, 57.02f, 0.45f, 0.444f, 0.9430f, 5.74f,
        0.9f, 0.744f, 0.8004f, 17.15f, 0.6f, 0.459f, 0.8673f, 69.34f, 0.6f, 0.348f, 0.6059f, 49.68f, 0.9f, 0.437f, 0.2473f, 23.04f, 0.9f, 0.762f,
        0.0072f, 23.85f, 0.9f, 0.785f, 0.8480f, 38.57f, 0.6f, 0.533f, 0.2882f, 34.69f, 0.45f, 0.468f, 0.8126f, 6.94f, 0.45f, 0.554f, 0.9975f, 39.28f,
        0.9f, 0.559f, 0.3428f, 71.81f, 0.45f, 0.337f, 0.9135f, 47.18f, 0.6f, 0.452f, 0.3558f, 54.79f, 0.6f, 0.649f, 0.1987f, 26.00f, 0.45f, 0.689f,
        0.2775f, 43.59f, 0.45f, 0.367f, 0.9346f, 23.78f, 0.45f, 0.324f, 0.6973f, 64.92f, 0.6f, 0.704f, 0.9599f, 5.24f, 0.6f, 0.477f, 0.1529f, 48.33f,
        0.9f, 0.674f, 0.0778f, 46.01f, 0.6f, 0.461f, 0.2500f, 44.72f, 0.45f, 0.482f, 0.0094f, 7.05f, 0.45f, 0.501f, 0.8043f, 71.81f, 0.9f, 0.353f,
        0.9817f, 32.83f, 0.45f, 0.362f, 0.0622f, 54.12f, 0.9f, 0.672f, 0.1496f, 6.78f, 0.6f, 0.620f, 0.3214f, 6.42f, 0.9f, 0.461f, 0.9969f, 48.31f,
        0.45f, 0.563f, 0.2419f, 31.92f, 0.45f, 0.420f, 0.4435f, 48.03f, 0.6f, 0.757f, 0.4986f, 6.15f, 0.6f, 0.439f, 0.5257f, 56.52f, 0.6f, 0.778f,
        0.1417f, 7.49f, 0.6f, 0.611f, 0.9906f, 31.40f, 0.9f, 0.660f, 0.7909f, 54.64f, 0.6f, 0.513f, 0.4301f, 67.24f, 0.9f, 0.795f, 0.9246f, 26.89f,
        0.9f, 0.559f, 0.9007f, 25.42f, 0.6f, 0.590f, 0.6547f, 50.65f, 0.6f, 0.486f, 0.3922f, 37.75f, 0.6f, 0.829f, 0.6684f, 7.03f, 0.9f, 0.370f,
        0.9685f, 49.37f, 0.45f, 0.779f, 0.6879f, 35.59f, 0.6f, 0.711f, 0.9275f, 18.86f, 0.45f, 0.416f, 0.1567f, 45.48f, 0.6f, 0.364f, 0.8099f, 57.24f,
        0.45f, 0.603f, 0.8787f, 17.71f, 0.9f, 0.635f, 0.8184f, 42.24f, 0.6f, 0.803f,
    )
    private val GLITTER = floatArrayOf(2.736f, 1.791f, -2.661f, -1.661f, 2.013f, 0.944f, 1.018f, -0.767f, 0.636f, 0.427f, 0.487f, -1.366f, -0.416f, -0.426f, 1.338f, 1.979f, 2.696f, 0.177f)

    /** Drops thrown up beside the head: side, speed outwards, speed upwards, radius. */
    private val DROPS = floatArrayOf(-1f, 16.8f, 111.3f, 1.6f, -1f, 16.8f, 137.2f, 0.8f, -1f, 7.5f, 107.0f, 0.8f, -1f, 4.3f, 88.7f, 0.6f, -1f, 19.9f, 140.4f, 0.6f, -1f, 21.8f, 96.9f, 1.6f, -1f, 23.9f, 116.2f, 0.8f, -1f, 22.8f, 135.2f, 0.6f, -1f, 3.1f, 78.7f, 0.8f, 1f, 22.0f, 130.5f, 1.1f, 1f, 16.4f, 136.1f, 0.8f, 1f, 23.4f, 106.0f, 0.6f, 1f, 17.0f, 86.5f, 0.6f, 1f, 25.8f, 89.7f, 0.8f, 1f, 19.0f, 64.6f, 0.6f, 1f, 15.0f, 136.5f, 1.6f, 1f, 3.3f, 63.5f, 0.6f, 1f, 8.5f, 143.6f, 0.6f)
    private const val SCENE_BELOW = 36f // the scene moves down to here below the waterline
    private val STILL = OrcaMotion()

    /** How much more sky there is to hold the bots. */
    fun lift(bots: Int) = if (bots > 0) bots * (BOT_H + BOT_GAP) - 2 else 0

    private fun paint(rgb: Int, alpha: Float = 1f) = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = argb(rgb, alpha) }
    private fun argb(rgb: Int, alpha: Float = 1f) = ((255 * alpha).roundToInt().coerceIn(0, 255) shl 24) or rgb

    /** The whole scene at rest. */
    fun draw(w: Int, h: Int, scale: Float, hour: Int, bots: Int, online: Boolean): Bitmap =
        backdrop(w, h, scale, hour, bots).also { bitmap ->
            val c = Canvas(bitmap)
            c.scale(scale, scale)
            front(c, w, h, hour, bots, online, STILL)
        }

    /** What never moves: the sky, and the sea without its surface. */
    fun backdrop(w: Int, h: Int, scale: Float, hour: Int, bots: Int): Bitmap {
        val bitmap = Bitmap.createBitmap((w * scale).roundToInt(), (h * scale).roundToInt(), Bitmap.Config.ARGB_8888)
        val c = Canvas(bitmap)
        c.scale(scale, scale)
        val look = OrcaSky.look(hour)
        val lift = lift(bots).toFloat()
        val water = WATER_Y + lift
        val width = w.toFloat()

        sky(c, width, water, lift, look)
        c.save()
        c.clipRect(0f, water + 4, width, h.toFloat())
        sea(c, width, h.toFloat(), water, look)
        c.restore()
        return bitmap
    }

    /** The orca and the surface of the water, over the [backdrop]. */
    fun front(c: Canvas, w: Int, h: Int, hour: Int, bots: Int, online: Boolean, m: OrcaMotion) {
        val look = OrcaSky.look(hour)
        val water = WATER_Y + lift(bots)
        val width = w.toFloat()
        if (online) {
            c.save()
            c.clipRect(0f, 0f, width, water + SCENE_BELOW)
            if (m.spy < 0.98f) { // back and fin, diving as the head comes up
                c.save()
                c.translate(width - 136, water - 50 + 58 * min(1f, m.spy * 1.7f) + sin(m.phase * 0.8f) * 1.2f * m.swell)
                orca(c)
                c.restore()
            }
            if (m.spy > 0.02f) {
                c.save()
                c.translate(width - 106, water - 79 * m.spy + m.nod + 6 * (1 - m.spy))
                c.rotate(m.lean * 7, 34f, 118f)
                head(c)
                c.restore()
            }
            c.restore()
        }
        waves(c, width, h.toFloat(), water, look, m)
        if (online && m.splash in 0f..<1f) splash(c, width - 69, water, m.splash, look.foam)
    }

    private fun sky(c: Canvas, w: Float, water: Float, lift: Float, look: Look) {
        val horizon = water + 4
        val same = (WATER_Y + 4) / horizon // the sky behind the text keeps its colours when there is more of it
        val middle = OrcaSky.SKY_AT[1] * same
        val (top, behind, low) = look.sky
        val colors = if (lift > 0) intArrayOf(top, behind, behind, low) else intArrayOf(top, behind, low)
        val at = if (lift > 0) floatArrayOf(0f, middle, middle + (1 - same) * 0.8f, 1f) else OrcaSky.SKY_AT
        val gradient = LinearGradient(0f, 0f, 0f, horizon, colors.map { argb(it) }.toIntArray(), at, Shader.TileMode.CLAMP)
        c.drawRect(0f, 0f, w, horizon, Paint().apply { shader = gradient })

        if (look.stars > 0) {
            val textEnd = if (lift > 0) 79 else 64
            for (i in STARS.indices step 4) {
                val x = STARS[i] * w
                val y = STARS[i + 1] * (1 + lift / WATER_Y)
                val behindText = x <= w - TEXT_MARGIN && y > 8 && textEnd > y
                if (!behindText) c.drawCircle(x, y, STARS[i + 2], paint(0xE2EAFA, STARS[i + 3] * look.stars))
            }
        }
        // High up they stay there in a taller sky, low ones stay low.
        fun aloft(y: Float) = y + lift * ((y - 19) / 55).coerceIn(0f, 1f)
        look.sun?.let { (right, y) ->
            val x = w - right
            for ((radius, strength) in listOf(62f to 0.55f, 28f to 0.5f)) {
                val halo = RadialGradient(x, aloft(y), radius, argb(look.glow, strength), argb(look.glow, 0f), Shader.TileMode.CLAMP)
                c.drawCircle(x, aloft(y), radius, Paint().apply { shader = halo })
            }
            c.drawCircle(x, aloft(y), SUN_R, paint(look.sunColor))
        }
        look.moon?.let { (right, y) ->
            val disc = Path().apply { addCircle(w - right, aloft(y), MOON_R, Path.Direction.CW) }
            disc.op(Path().apply { addCircle(w - right - 4.5f, aloft(y) - 2, MOON_R, Path.Direction.CW) }, Path.Op.DIFFERENCE)
            c.drawPath(disc, paint(0xF4F0DE))
        }
        c.save()
        c.translate(0f, lift)
        ridge(c, FAR, look.ridgeFar, w, 79f, look.snow)
        ridge(c, NEAR, look.ridgeNear, w, 84f, look.snow)
        c.restore()
    }

    /** Mountains standing on the waterline, with snow on the peaks above [snowLine]. */
    private fun ridge(c: Canvas, points: FloatArray, color: Int, w: Float, snowLine: Float, white: Int) {
        val p = points.toList().chunked(2) { (x, y) -> x * w / WIDTH to y }
        c.drawPath(polygon(p + listOf(w + 1 to WATER_Y + 8, 0f to WATER_Y + 8)), paint(color))
        for ((a, peak, b) in p.windowed(3)) {
            val (x1, y1) = peak
            if (y1 >= a.second || y1 >= b.second || y1 >= snowLine) continue
            val left = x1 + (a.first - x1) * min(1f, (snowLine - y1) / (a.second - y1))
            val right = x1 + (b.first - x1) * min(1f, (snowLine - y1) / (b.second - y1))
            val cap = listOf(
                peak, right to snowLine, x1 + (right - x1) * .35f to snowLine - 2.5f, x1 to snowLine + 1.5f,
                x1 - (x1 - left) * .45f to snowLine - 2, left to snowLine,
            )
            c.drawPath(polygon(cap), paint(white))
        }
    }

    private fun sea(c: Canvas, w: Float, h: Float, water: Float, look: Look) {
        val top = water - 8
        val reach = min(1f, SEA_DEPTH / (h - top)) // a taller card is deeper, its surface is not thicker
        val gradient = LinearGradient(
            0f, top, 0f, h, look.sea.map { argb(it) }.toIntArray(), OrcaSky.SEA_AT.map { it * reach }.toFloatArray(), Shader.TileMode.CLAMP,
        )
        c.drawRect(0f, top, w, h, Paint().apply { shader = gradient })
        val sun = look.sun?.takeIf { it.second > LOW_SUN } ?: return
        val strength = min(1f, (sun.second - LOW_SUN) / 18)
        for (i in 0 until 9) {
            val half = 15 - i * 1.3f + GLITTER[2 * i]
            val x = w - sun.first + GLITTER[2 * i + 1]
            val y = water + 1.5f + i * 1.7f
            c.drawRoundRect(x - half, y, x + half, y + 0.8f, 0.4f, 0.4f, paint(look.glow, max(0f, 0.8f - i * 0.08f) * strength))
        }
    }

    /** Back and tall dorsal fin gliding to the left. */
    private fun orca(c: Canvas) {
        c.drawPath(BACK, paint(BLACK))
        c.drawPath(FIN, paint(BLACK))
        c.drawPath(PATCH, paint(SADDLE))
        oval(c, 20f, 49.5f, 7f, 2.5f, -12f, WHITE)
    }

    private val BACK by lazy { spline(2f, 60f, 10f, 49f, 24f, 42f, 42f, 38f, 62f, 37f, 84f, 40f, 106f, 47f, 126f, 60f, 64f, 66f) }
    private val FIN by lazy { spline(50f, 40f, 56f, 29f, 61.5f, 15f, 67f, 4f, 71f, 1.5f, 72f, 8f, 71.5f, 20f, 74f, 31f, 81f, 42f) }
    private val PATCH by lazy { spline(80f, 41f, 90f, 42.5f, 101f, 47.5f, 99f, 50f, 88f, 47.5f, 80f, 44f) }

    /** Head and chest standing upright in the water, belly towards the message on the left. The nose is at (31, 5). */
    private fun head(c: Canvas) {
        c.drawPath(CHEST, paint(BLACK))
        c.drawPath(BELLY, paint(WHITE))
        oval(c, 42.5f, 43f, 4.6f, 11.5f, -13f, WHITE) // eye patch
        oval(c, 34f, 34.5f, 1.5f, 1.8f, 0f, 0x5C6C78) // eye, just off black so it reads as wet
        c.drawPath(FLIPPER, paint(BLACK))
    }

    private val CHEST by lazy {
        spline(
            31f, 5f, 39f, 7f, 48f, 15f, 55.5f, 29f, 60.5f, 50f, 63.5f, 76f, 65f, 126f,
            5f, 127f, 7f, 79f, 11.5f, 53f, 17.5f, 32f, 23f, 16f, 27.5f, 8f, // the belly, inset or black shows along its edge
        )
    }
    private val BELLY by lazy {
        spline(
            27f, 7f, 26.5f, 14f, 27.5f, 22f, 29.5f, 30f, 25.5f, 38f, 24.5f, 54f, 22f, 78f, 20f, 126f,
            3f, 126f, 5f, 78f, 9.5f, 52f, 15.5f, 31f, 21f, 15f, 25.5f, 7f,
        )
    }
    private val FLIPPER by lazy { spline(9f, 84f, 20f, 80f, 27f, 92f, 24f, 112f, 12f, 122f, 4f, 112f) }

    private fun oval(c: Canvas, x: Float, y: Float, rx: Float, ry: Float, angle: Float, color: Int) {
        c.save()
        c.rotate(angle, x, y)
        c.drawOval(x - rx, y - ry, x + rx, y + ry, paint(color))
        c.restore()
    }

    /** Rings spreading on the surface in front of the body, and drops beside it. */
    private fun splash(c: Canvas, x: Float, water: Float, p: Float, foam: Int) {
        for (delay in floatArrayOf(0f, 0.22f)) {
            val q = (p - delay) / (1 - delay)
            if (q <= 0) continue
            val rx = 32 + 36 * q
            val ry = 2.5f + 5 * q
            val ring = paint(foam, 210 / 255f * (1 - q)).apply { style = Paint.Style.STROKE; strokeWidth = 1.2f }
            c.drawArc(x - rx, water - ry, x + rx, water + ry, -12f, 204f, false, ring)
        }
        val drop = paint(foam, min(1f, 3 * (1 - p)))
        for (i in DROPS.indices step 4) {
            val up = DROPS[i + 2] * p - 150 * p * p
            if (up > 0) c.drawCircle(x + DROPS[i] * (31 + DROPS[i + 1] * p), water - up, DROPS[i + 3] * (1 - 0.3f * p), drop)
        }
    }

    /** Lays the sea over the lower part of the scene; just under the surface it stays a little see-through. */
    private fun waves(c: Canvas, w: Float, h: Float, water: Float, look: Look, m: OrcaMotion) {
        val end = water + SCENE_BELOW
        val height = 1.1f + 1.9f * m.swell
        val crest = Path()
        var x = 0f
        while (x <= w + 6) {
            val y = water + height * (sin(x / 27 + m.phase) * 0.62f + sin(x / 11.5f - m.phase * 1.7f) * 0.38f)
            if (x == 0f) crest.moveTo(x, y) else crest.lineTo(x, y)
            x += 3
        }
        c.save()
        c.clipRect(0f, water - 8, w, end)
        val layer = c.saveLayer(0f, water - 8, w, end, null)
        sea(c, w, h, water, look)
        val clarity = LinearGradient(0f, water - 8, 0f, end, argb(0, 205 / 255f), argb(0), Shader.TileMode.CLAMP)
        c.drawPaint(Paint().apply { shader = clarity; xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN) })
        val above = Path(crest).apply { lineTo(x, water - 9); lineTo(0f, water - 9); close() }
        c.drawPath(above, Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) })
        c.restoreToCount(layer)
        c.restore()
        c.drawPath(crest, paint(look.foam, 200 / 255f).apply { style = Paint.Style.STROKE; strokeWidth = 1.5f })
    }

    private fun polygon(points: List<Pair<Float, Float>>) = Path().apply {
        points.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x, y) else lineTo(x, y) }
        close()
    }

    /** Closed Catmull-Rom curve. */
    private fun spline(vararg xy: Float): Path {
        val n = xy.size / 2
        fun at(i: Int, axis: Int) = xy[i.mod(n) * 2 + axis]
        return polygon((0 until n).flatMap { i ->
            (0 until 10).map { j ->
                val t = j / 10f
                fun value(axis: Int): Float {
                    val a = at(i - 1, axis); val b = at(i, axis); val c = at(i + 1, axis); val d = at(i + 2, axis)
                    return 0.5f * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t)
                }
                value(0) to value(1)
            }
        })
    }
}
