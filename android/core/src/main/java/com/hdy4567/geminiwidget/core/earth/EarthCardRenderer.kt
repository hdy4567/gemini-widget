package com.hdy4567.geminiwidget.core.earth

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import java.time.Instant
import java.time.format.DateTimeFormatter
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.random.Random

/**
 * Android Bitmap/Canvas port of widgets/earth_render.py and widgets/earth_stubs.py.
 */
object EarthCardRenderer {

    private fun scaleFactor(w: Int, h: Int): Float = min(w, h) / 232f
    private fun px(base: Float, k: Float, minPx: Int = 1): Int = max(minPx, (base * k).roundToInt())
    fun stubHeight(w: Int, h: Int): Int = px(44f, scaleFactor(w, h), 34)

    fun renderCard(
        item: EarthItem,
        width: Int = 640,
        height: Int = 568,
        homeLat: Double = 37.5665,
        homeLon: Double = 126.9780,
        homeCode: String = "SEL",
        worldMap: Bitmap? = null,
        stubStyle: EarthStubStyle = EarthStubStyle.DEFAULT,
        now: Instant = Instant.now(),
    ): Bitmap {
        val k = scaleFactor(width, height)
        val pad = px(14f, k, 10).toFloat()
        val stubH = stubHeight(width, height)
        val photoH = (height - stubH).coerceAtLeast(1)

        val raw = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(raw)
        canvas.drawColor(Color.rgb(214, 210, 200))

        // 1. Satellite photo area
        drawSatelliteArea(canvas, item.image, width, photoH)

        // 2. Top-left mini world map with route
        val mmW = px(78f, k, 56).toFloat()
        val mmH = px(42f, k, 30).toFloat()
        drawMiniMap(canvas, worldMap, RectF(pad, pad, pad + mmW, pad + mmH), homeLat, homeLon, item.lat, item.lon, k)

        // 3. UNESCO chip under mini map
        if (item.unesco) {
            val fChip = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.rgb(40, 28, 0)
                textSize = px(8f, k, 7).toFloat()
                typeface = Typeface.DEFAULT_BOLD
            }
            val cw = fChip.measureText("UNESCO") + px(12f, k, 8)
            val ch = px(15f, k, 12).toFloat()
            val cy0 = pad + mmH + px(6f, k, 4)
            val chipPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(255, 196, 64) }
            canvas.drawRoundRect(RectF(pad, cy0, pad + cw, cy0 + ch), ch / 2f, ch / 2f, chipPaint)
            drawCenteredText(canvas, "UNESCO", pad + cw / 2f, cy0 + ch / 2f, fChip)
        }

        // 4. Top-right local time pill
        drawLocalTimePill(canvas, item, width, pad, k, now)

        // 5. Place name, country, coordinates at bottom of satellite area
        val maxW = width - 2 * pad
        val namePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = px(16f, k, 12).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val subPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(214, 222, 234)
            textSize = px(10f, k, 8).toFloat()
        }
        val coordPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(170, 184, 204)
            textSize = px(10f, k, 8).toFloat()
            typeface = Typeface.MONOSPACE
        }

        val ySub = photoH - px(8f, k, 6).toFloat()
        val yName = ySub - px(16f, k, 12).toFloat()
        canvas.drawText(fitText(item.name, namePaint, maxW), pad, yName, namePaint)

        var x = pad
        if (item.country.isNotEmpty()) {
            val countryStr = "${item.country}  ·  "
            canvas.drawText(countryStr, x, ySub, subPaint)
            x += subPaint.measureText(countryStr)
        }
        canvas.drawText(EarthGeo.formatCoords(item.lat, item.lon), x, ySub, coordPaint)

        // 6. Boarding-pass stub
        val km = EarthGeo.haversineKm(homeLat, homeLon, item.lat, item.lon)
        val notchR = px(5f, k, 4).toFloat()
        drawStub(
            canvas = canvas,
            style = stubStyle,
            w = width,
            h = height,
            top = photoH.toFloat(),
            stubH = stubH.toFloat(),
            pad = pad,
            k = k,
            notchR = notchR,
            homeCode = homeCode,
            destCode = item.countryCode.ifEmpty { "—" }.uppercase(),
            country = item.country,
            km = km,
        )

        // 7. Cut rounded corners, side perforation notches, and optional coupon scallops
        return applyCardMask(raw, width, height, photoH.toFloat(), notchR, k, stubStyle)
    }

    private fun drawSatelliteArea(canvas: Canvas, sat: Bitmap?, w: Int, photoH: Int) {
        val dst = Rect(0, 0, w, photoH)
        if (sat != null) {
            val srcRect = centerCropRect(sat.width, sat.height, w, photoH)
            canvas.drawBitmap(sat, srcRect, dst, Paint(Paint.FILTER_BITMAP_FLAG))
        } else {
            canvas.drawRect(dst, Paint().apply { color = Color.rgb(18, 24, 36) })
        }

        // Bottom scrim
        val scrimTop = photoH * 0.38f
        val scrimPaint = Paint().apply {
            shader = LinearGradient(
                0f, scrimTop, 0f, photoH.toFloat(),
                Color.argb(0, 6, 10, 18),
                Color.argb(220, 6, 10, 18),
                Shader.TileMode.CLAMP,
            )
        }
        canvas.drawRect(0f, scrimTop, w.toFloat(), photoH.toFloat(), scrimPaint)
    }

    private fun drawMiniMap(
        canvas: Canvas,
        world: Bitmap?,
        box: RectF,
        homeLat: Double,
        homeLon: Double,
        destLat: Double,
        destLon: Double,
        k: Float,
    ) {
        val radius = px(8f, k, 5).toFloat()
        val path = Path().apply { addRoundRect(box, radius, radius, Path.Direction.CW) }
        val save = canvas.save()
        canvas.clipPath(path)

        val topPx = EarthGeo.worldPx(72.0, 0.0, 1).second.toFloat()
        val botPx = EarthGeo.worldPx(-60.0, 0.0, 1).second.toFloat()
        if (world != null) {
            val src = Rect(0, topPx.roundToInt(), world.width, botPx.roundToInt())
            canvas.drawBitmap(world, src, box, Paint(Paint.FILTER_BITMAP_FLAG))
            canvas.drawRect(box, Paint().apply { color = Color.argb(90, 8, 12, 20) })
        } else {
            canvas.drawRect(box, Paint().apply { color = Color.rgb(18, 24, 36) })
        }

        fun toMap(lat: Double, lon: Double): Pair<Float, Float> {
            val (pxVal, pyVal) = EarthGeo.worldPx(lat, lon, 1)
            val mx = box.left + (pxVal / 512.0 * box.width()).toFloat()
            val my = box.top + ((pyVal - topPx) / (botPx - topPx) * box.height()).toFloat()
            return mx to my
        }

        val (hx, hy) = toMap(homeLat, homeLon)
        val (dx, dy) = toMap(destLat, destLon)
        val dxWrapped = if (abs(dx - hx) > box.width() / 2f) {
            if (dx > hx) dx - box.width() else dx + box.width()
        } else {
            dx
        }

        val routePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            style = Paint.Style.STROKE
            strokeWidth = px(1.2f, k, 1).toFloat()
            pathEffect = DashPathEffect(floatArrayOf(px(3f, k, 2).toFloat(), px(3f, k, 2).toFloat()), 0f)
        }
        canvas.drawLine(hx, hy, dxWrapped, dy, routePaint)

        val rHome = px(2.2f, k, 2).toFloat()
        val rDest = px(3f, k, 2).toFloat()
        canvas.drawCircle(hx, hy, rHome, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE })
        canvas.drawCircle(dx, dy, rDest + 1.5f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE })
        canvas.drawCircle(dx, dy, rDest, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(255, 72, 72) })

        canvas.restoreToCount(save)
        canvas.drawRoundRect(
            box,
            radius,
            radius,
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.WHITE
                style = Paint.Style.STROKE
                strokeWidth = px(1f, k, 1).toFloat()
            },
        )
    }

    private fun drawLocalTimePill(canvas: Canvas, item: EarthItem, w: Int, pad: Float, k: Float, now: Instant) {
        val lt = EarthGeo.localTime(item.lon, item.countryCode, now)
        val day = EarthGeo.isDaytime(item.lon, now)
        val icon = if (day) "☀" else "☾"
        val label = "현지 "
        val clock = lt.format(DateTimeFormatter.ofPattern("HH:mm"))
        val tempStr = item.tempC?.let { " · ${it.roundToInt()}°C" }.orEmpty()

        val iconPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = if (day) Color.rgb(255, 205, 80) else Color.rgb(200, 214, 255)
            textSize = px(12f, k, 9).toFloat()
        }
        val lblPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(210, 218, 230)
            textSize = px(9f, k, 8).toFloat()
        }
        val clockPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = px(13f, k, 10).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val tempPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(186, 230, 253)
            textSize = px(9f, k, 8).toFloat()
        }

        val innerW = iconPaint.measureText(icon) + px(5f, k, 3) +
            lblPaint.measureText(label) + clockPaint.measureText(clock) +
            (if (tempStr.isNotEmpty()) tempPaint.measureText(tempStr) else 0f)
        val pillH = px(24f, k, 18).toFloat()
        val px1 = w - pad
        val px0 = px1 - innerW - px(20f, k, 14)
        val rect = RectF(px0, pad, px1, pad + pillH)

        canvas.drawRoundRect(
            rect,
            pillH / 2f,
            pillH / 2f,
            Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(150, 10, 14, 22) },
        )

        val cy = pad + pillH / 2f
        var x = px0 + px(10f, k, 7)
        drawLeftMiddleText(canvas, icon, x, cy, iconPaint)
        x += iconPaint.measureText(icon) + px(5f, k, 3)
        drawLeftMiddleText(canvas, label, x, cy + 1f, lblPaint)
        x += lblPaint.measureText(label)
        drawLeftMiddleText(canvas, clock, x, cy, clockPaint)
        if (tempStr.isNotEmpty()) {
            x += clockPaint.measureText(clock)
            drawLeftMiddleText(canvas, tempStr, x, cy + 1f, tempPaint)
        }
    }

    private fun drawStub(
        canvas: Canvas,
        style: EarthStubStyle,
        w: Int,
        h: Int,
        top: Float,
        stubH: Float,
        pad: Float,
        k: Float,
        notchR: Float,
        homeCode: String,
        destCode: String,
        country: String,
        km: Double,
    ) {
        val cy = top + stubH / 2f
        when (style) {
            EarthStubStyle.DEFAULT -> {
                val paper = Color.rgb(214, 210, 200)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                drawPerforation(canvas, notchR, w, top, Color.rgb(166, 162, 152), k)
                val tabW = px(44f, k, 36).toFloat()
                val tx0 = w - tabW
                canvas.drawRect(tx0, top + 1f, w.toFloat(), h.toFloat(), Paint().apply { color = Color.rgb(28, 41, 68) })
                drawVPerf(canvas, tx0, top + 3f, h - 3f, Color.rgb(166, 162, 152), k)
                val planePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.rgb(125, 211, 252)
                    textSize = px(12f, k, 10).toFloat()
                }
                drawCenteredText(canvas, "✈", tx0 + tabW / 2f, cy, planePaint)
                drawRoute(
                    canvas, k, pad, cy, tx0 - px(12f, k, 8), paper,
                    ink = Color.rgb(28, 35, 48), sub = Color.rgb(110, 106, 98),
                    line = Color.rgb(150, 146, 136), plane = Color.rgb(3, 105, 161),
                    meta = Color.rgb(3, 105, 161), homeCode = homeCode, destCode = destCode,
                    country = country, km = km,
                )
            }

            EarthStubStyle.NEOBRUTAL -> {
                val paper = Color.rgb(214, 200, 255)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                drawPerforation(canvas, notchR, w, top, Color.rgb(40, 30, 70), k)
                val bw = px(38f, k, 30).toFloat()
                val bh = px(24f, k, 20).toFloat()
                val bx1 = w - pad
                val bx0 = bx1 - bw
                val by0 = cy - bh / 2f
                val by1 = cy + bh / 2f
                val r = px(8f, k, 5).toFloat()
                canvas.drawRoundRect(RectF(bx0 + 3f, by0 + 3f, bx1 + 3f, by1 + 3f), r, r, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.BLACK })
                canvas.drawRoundRect(RectF(bx0, by0, bx1, by1), r, r, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(150, 240, 190) })
                canvas.drawRoundRect(
                    RectF(bx0, by0, bx1, by1), r, r,
                    Paint(Paint.ANTI_ALIAS_FLAG).apply {
                        color = Color.BLACK
                        this.style = Paint.Style.STROKE
                        strokeWidth = px(2f, k, 1).toFloat()
                    },
                )
                drawCenteredText(canvas, "✈", (bx0 + bx1) / 2f, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.BLACK
                    textSize = px(13f, k, 10).toFloat()
                })
                drawRoute(
                    canvas, k, pad, cy, bx0 - px(12f, k, 8), paper,
                    ink = Color.rgb(20, 16, 40), sub = Color.rgb(70, 60, 110),
                    line = Color.rgb(20, 16, 40), plane = Color.rgb(20, 16, 40),
                    meta = Color.rgb(60, 40, 120), homeCode = homeCode, destCode = destCode,
                    country = country, km = km,
                )
            }

            EarthStubStyle.RETRO70S -> {
                val paper = Color.rgb(246, 232, 200)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                drawPerforation(canvas, notchR, w, top, Color.rgb(170, 120, 70), k)
                val tabW = px(46f, k, 38).toFloat()
                val tx0 = w - tabW
                val bands = intArrayOf(Color.rgb(236, 120, 40), Color.rgb(200, 70, 30), Color.rgb(240, 180, 50))
                val bw = tabW / 3f
                for (i in 0..2) {
                    canvas.drawRect(tx0 + i * bw, top + 1f, tx0 + (i + 1) * bw + 1f, h.toFloat(), Paint().apply { color = bands[i] })
                }
                drawCenteredText(canvas, "✈", tx0 + tabW / 2f, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.WHITE
                    textSize = px(14f, k, 11).toFloat()
                })
                drawRoute(
                    canvas, k, pad, cy, tx0 - px(12f, k, 8), paper,
                    ink = Color.rgb(92, 46, 20), sub = Color.rgb(150, 100, 60),
                    line = Color.rgb(180, 120, 70), plane = Color.rgb(220, 100, 30),
                    meta = Color.rgb(170, 80, 30), homeCode = homeCode, destCode = destCode,
                    country = country, km = km,
                )
            }

            EarthStubStyle.KRAFT -> {
                val paper = Color.rgb(196, 160, 116)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                drawGrainDots(canvas, 0f, top, w.toFloat(), h.toFloat(), seed = 5)
                drawPerforation(canvas, notchR, w, top, Color.rgb(120, 90, 60), k)
                val ink = Color.rgb(60, 36, 20)
                val codePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = ink
                    textSize = px(16f, k, 12).toFloat()
                    typeface = Typeface.MONOSPACE
                }
                val subPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.rgb(90, 60, 36)
                    textSize = px(8f, k, 7).toFloat()
                }
                if (km < 10.0) {
                    drawLeftMiddleText(canvas, "$homeCode · 현재 위치", pad, cy - 4f, codePaint)
                } else {
                    drawLeftMiddleText(canvas, "$homeCode — $destCode", pad, cy - 4f, codePaint)
                    val line = EarthGeo.formatFlight(km) + if (country.isNotEmpty()) " · $country" else ""
                    drawLeftMiddleText(canvas, fitText(line, subPaint, w - pad * 2 - 50f), pad, cy + px(12f, k, 9), subPaint)
                }
                val r = px(18f, k, 14).toFloat()
                val scx = w - pad - r - 2f
                val red = Color.argb(225, 186, 36, 36)
                val stampPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = red
                    this.style = Paint.Style.STROKE
                    strokeWidth = px(2f, k, 1).toFloat()
                }
                canvas.save()
                canvas.rotate(-14f, scx, cy)
                canvas.drawCircle(scx, cy, r, stampPaint)
                drawCenteredText(canvas, "✈", scx, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = red
                    textSize = px(15f, k, 11).toFloat()
                })
                canvas.restore()
            }

            EarthStubStyle.SUNSET -> {
                val grad = Paint().apply {
                    shader = LinearGradient(
                        0f, top, w.toFloat(), top,
                        intArrayOf(Color.rgb(255, 110, 90), Color.rgb(255, 170, 110), Color.rgb(190, 100, 200)),
                        null,
                        Shader.TileMode.CLAMP,
                    )
                }
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), grad)
                drawGrainDots(canvas, 0f, top, w.toFloat(), h.toFloat(), seed = 9)
                val r = px(15f, k, 12).toFloat()
                val bcx = w - pad - r
                canvas.drawCircle(bcx, cy, r, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE })
                drawCenteredText(canvas, "✈", bcx, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.rgb(230, 90, 120)
                    textSize = px(13f, k, 10).toFloat()
                })
                drawRoute(
                    canvas, k, pad, cy, bcx - r - px(10f, k, 6), null,
                    ink = Color.WHITE, sub = Color.rgb(255, 236, 226),
                    line = Color.WHITE, plane = Color.WHITE, meta = Color.WHITE,
                    homeCode = homeCode, destCode = destCode, country = country, km = km,
                )
            }

            EarthStubStyle.COUPON -> {
                val paper = Color.rgb(255, 236, 214)
                val red = Color.rgb(180, 50, 40)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                val bw = px(38f, k, 30).toFloat()
                val bh = px(26f, k, 22).toFloat()
                val bx1 = w - pad + 2f
                val bx0 = bx1 - bw
                val by0 = cy - bh / 2f - 1f
                val by1 = cy + bh / 2f - 1f
                canvas.drawRoundRect(
                    RectF(bx0, by0, bx1, by1),
                    px(4f, k, 3).toFloat(),
                    px(4f, k, 3).toFloat(),
                    Paint(Paint.ANTI_ALIAS_FLAG).apply {
                        color = red
                        this.style = Paint.Style.STROKE
                        strokeWidth = px(1.5f, k, 1).toFloat()
                    },
                )
                drawCenteredText(canvas, "✈", (bx0 + bx1) / 2f, cy + 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = red
                    textSize = px(13f, k, 10).toFloat()
                })
                drawRoute(
                    canvas, k, pad, cy, bx0 - px(12f, k, 8), paper,
                    ink = red, sub = Color.rgb(190, 120, 90),
                    line = Color.rgb(220, 150, 120), plane = red, meta = Color.rgb(170, 70, 50),
                    homeCode = homeCode, destCode = destCode, country = country, km = km,
                )
            }

            EarthStubStyle.AURORA -> {
                val paper = Color.rgb(16, 20, 40)
                canvas.drawRect(0f, top, w.toFloat(), h.toFloat(), Paint().apply { color = paper })
                drawPerforation(canvas, notchR, w, top, Color.rgb(60, 70, 110), k)
                val tabW = px(44f, k, 36).toFloat()
                val tx0 = w - tabW
                val auroraPaint = Paint().apply {
                    shader = LinearGradient(
                        tx0, top, w.toFloat(), h.toFloat(),
                        intArrayOf(Color.rgb(40, 220, 200), Color.rgb(60, 40, 140), Color.rgb(200, 80, 220)),
                        null,
                        Shader.TileMode.CLAMP,
                    )
                }
                canvas.drawRect(tx0, top, w.toFloat(), h.toFloat(), auroraPaint)
                drawCenteredText(canvas, "✈", tx0 + tabW / 2f, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                    color = Color.WHITE
                    textSize = px(14f, k, 11).toFloat()
                })
                drawRoute(
                    canvas, k, pad, cy, tx0 - px(12f, k, 8), paper,
                    ink = Color.rgb(240, 244, 255), sub = Color.rgb(140, 150, 190),
                    line = Color.rgb(70, 80, 130), plane = Color.rgb(120, 230, 210),
                    meta = Color.rgb(150, 200, 230), homeCode = homeCode, destCode = destCode,
                    country = country, km = km,
                )
            }
        }
    }

    private fun drawRoute(
        canvas: Canvas,
        k: Float,
        pad: Float,
        cy: Float,
        rightX: Float,
        paperBg: Int?,
        ink: Int,
        sub: Int,
        line: Int,
        plane: Int,
        meta: Int,
        homeCode: String,
        destCode: String,
        country: String,
        km: Double,
    ) {
        val codePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = ink
            textSize = px(19f, k, 14).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val tinyPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = sub
            textSize = px(8f, k, 7).toFloat()
        }
        val metaPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = meta
            textSize = px(8f, k, 7).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val codeCy = cy - px(2f, k, 1)
        val subCy = cy + px(13f, k, 10)

        drawLeftMiddleText(canvas, homeCode, pad, codeCy, codePaint)
        drawLeftMiddleText(canvas, "출발", pad, subCy, tinyPaint)

        var lx0 = max(
            pad + codePaint.measureText(homeCode) + px(10f, k, 6),
            pad + tinyPaint.measureText("출발") + px(10f, k, 6),
        )

        if (km < 10.0) {
            drawLeftMiddleText(canvas, "현재 위치", lx0, codeCy, metaPaint)
            return
        }

        drawRightMiddleText(canvas, destCode, rightX, codeCy, codePaint)
        val fitCountry = if (country.isNotEmpty()) fitText(country, tinyPaint, px(48f, k, 36).toFloat()) else ""
        if (fitCountry.isNotEmpty()) {
            drawRightMiddleText(canvas, fitCountry, rightX, subCy, tinyPaint)
        }

        val rightW = max(codePaint.measureText(destCode), tinyPaint.measureText(fitCountry))
        val lx1 = rightX - rightW - px(10f, k, 6)
        if (lx1 > lx0 + 8f) {
            val dashPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = line
                strokeWidth = px(1.2f, k, 1).toFloat()
                pathEffect = DashPathEffect(floatArrayOf(px(3f, k, 2).toFloat(), px(3f, k, 2).toFloat()), 0f)
            }
            val mid = (lx0 + lx1) / 2f
            val planePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = plane
                textSize = px(11f, k, 9).toFloat()
            }
            val pw = planePaint.measureText("✈") + px(8f, k, 6)
            if (paperBg != null) {
                canvas.drawLine(lx0, codeCy, lx1, codeCy, dashPaint)
                canvas.drawRect(mid - pw / 2f, codeCy - 8f, mid + pw / 2f, codeCy + 6f, Paint().apply { color = paperBg })
            } else {
                canvas.drawLine(lx0, codeCy, mid - pw / 2f, codeCy, dashPaint)
                canvas.drawLine(mid + pw / 2f, codeCy, lx1, codeCy, dashPaint)
            }
            drawCenteredText(canvas, "✈", mid, codeCy, planePaint)
            drawCenteredText(canvas, fitText(EarthGeo.formatFlight(km), metaPaint, max(20f, lx1 - lx0)), mid, subCy, metaPaint)
        }
    }

    private fun drawPerforation(canvas: Canvas, notchR: Float, w: Int, y: Float, color: Int, k: Float) {
        val dash = px(5f, k, 3).toFloat()
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            this.color = color
            strokeWidth = px(1f, k, 1).toFloat()
            pathEffect = DashPathEffect(floatArrayOf(dash, dash), 0f)
        }
        canvas.drawLine(notchR + 4f, y, w - notchR - 4f, y, p)
    }

    private fun drawVPerf(canvas: Canvas, x: Float, y0: Float, y1: Float, color: Int, k: Float) {
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            this.color = color
            strokeWidth = px(1f, k, 1).toFloat()
            pathEffect = DashPathEffect(floatArrayOf(px(3f, k, 2).toFloat(), px(3f, k, 2).toFloat()), 0f)
        }
        canvas.drawLine(x, y0, x, y1, p)
    }

    private fun drawGrainDots(canvas: Canvas, x0: Float, y0: Float, x1: Float, y1: Float, seed: Int) {
        val rnd = Random(seed)
        val p = Paint()
        for (i in 0 until 220) {
            val x = rnd.nextFloat() * (x1 - x0) + x0
            val y = rnd.nextFloat() * (y1 - y0) + y0
            p.color = if (rnd.nextBoolean()) Color.argb(26, 255, 255, 255) else Color.argb(26, 0, 0, 0)
            canvas.drawPoint(x, y, p)
        }
    }

    private fun applyCardMask(
        src: Bitmap,
        w: Int,
        h: Int,
        photoH: Float,
        notchR: Float,
        k: Float,
        style: EarthStubStyle,
    ): Bitmap {
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val r = px(20f, k, 12).toFloat()

        val maskPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
        canvas.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), r, r, maskPaint)

        val clearPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR)
        }
        canvas.drawCircle(0f, photoH, notchR, clearPaint)
        canvas.drawCircle(w.toFloat(), photoH, notchR, clearPaint)

        if (style == EarthStubStyle.COUPON) {
            val step = px(10f, k, 8)
            val sr = px(4f, k, 3).toFloat()
            var sx = -2
            while (sx < w + step) {
                canvas.drawCircle(sx.toFloat(), h.toFloat(), sr, clearPaint)
                sx += step
            }
        }

        val srcPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_IN)
        }
        canvas.drawBitmap(src, 0f, 0f, srcPaint)
        return out
    }

    private fun centerCropRect(srcW: Int, srcH: Int, dstW: Int, dstH: Int): Rect {
        val srcRatio = srcW.toFloat() / srcH
        val dstRatio = dstW.toFloat() / dstH
        return if (srcRatio > dstRatio) {
            val newW = (srcH * dstRatio).roundToInt()
            val left = (srcW - newW) / 2
            Rect(left, 0, left + newW, srcH)
        } else {
            val newH = (srcW / dstRatio).roundToInt()
            val top = (srcH - newH) / 2
            Rect(0, top, srcW, top + newH)
        }
    }

    private fun fitText(text: String, paint: Paint, maxW: Float): String {
        if (paint.measureText(text) <= maxW) return text
        var t = text
        while (t.isNotEmpty() && paint.measureText("$t…") > maxW) {
            t = t.dropLast(1)
        }
        return "$t…"
    }

    private fun drawCenteredText(canvas: Canvas, text: String, cx: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.CENTER
        val fm = paint.fontMetrics
        val baseline = cy - (fm.ascent + fm.descent) / 2f
        canvas.drawText(text, cx, baseline, paint)
        paint.textAlign = oldAlign
    }

    private fun drawLeftMiddleText(canvas: Canvas, text: String, x: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.LEFT
        val fm = paint.fontMetrics
        val baseline = cy - (fm.ascent + fm.descent) / 2f
        canvas.drawText(text, x, baseline, paint)
        paint.textAlign = oldAlign
    }

    private fun drawRightMiddleText(canvas: Canvas, text: String, x: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.RIGHT
        val fm = paint.fontMetrics
        val baseline = cy - (fm.ascent + fm.descent) / 2f
        canvas.drawText(text, x, baseline, paint)
        paint.textAlign = oldAlign
    }
}
