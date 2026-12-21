package com.hdy4567.geminiwidget.core.photo

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.random.Random

/**
 * Android Bitmap/Canvas port of photo frame renderers from widgets/photo_widget.py,
 * stamp_frames.py, craft_frames.py, and travel_frames.py.
 */
object PhotoFrameRenderer {

    private val WEEKDAY_KO = arrayOf("일", "월", "화", "수", "목", "금", "토")
    private val WEEKDAY_EN = arrayOf("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")
    private val MONTH_EN = arrayOf("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")

    private fun scaleFactor(w: Int, h: Int): Float = min(w, h) / 232f
    private fun px(base: Float, k: Float, minPx: Int = 1): Int = max(minPx, (base * k).roundToInt())

    fun render(
        shape: PhotoFrameShape,
        photo: Bitmap,
        width: Int = 640,
        height: Int = 480,
        dateStr: String = "",
        index: Int = 1,
        tripDay: Int = 1,
        stripExtras: List<Bitmap> = emptyList(),
    ): Bitmap {
        val date = dateStr.ifEmpty { SimpleDateFormat("yyyy.MM.dd", Locale.US).format(Date()) }
        val parsedDate = parseDate(date)
        return when (shape) {
            PhotoFrameShape.ROUNDED -> renderMaskedShape(photo, width, height) { c, w, h, p ->
                val r = px(26f, scaleFactor(w, h), 14).toFloat()
                c.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), r, r, p)
            }
            PhotoFrameShape.CIRCLE -> renderMaskedShape(photo, width, height) { c, w, h, p ->
                val d = min(w, h).toFloat()
                val ox = (w - d) / 2f
                val oy = (h - d) / 2f
                c.drawOval(RectF(ox, oy, ox + d, oy + d), p)
            }
            PhotoFrameShape.PILL -> renderMaskedShape(photo, width, height) { c, w, h, p ->
                val r = min(w, h) / 2f
                c.drawRoundRect(RectF(0f, 0f, w.toFloat(), h.toFloat()), r, r, p)
            }
            PhotoFrameShape.FLOWER -> renderMaskedShape(photo, width, height) { c, w, h, p ->
                c.drawPath(flowerPath(w, h), p)
            }
            PhotoFrameShape.HEXAGON -> renderMaskedShape(photo, width, height) { c, w, h, p ->
                c.drawPath(hexagonPath(w, h), p)
            }
            PhotoFrameShape.ARCH -> renderArch(photo, width, height)
            PhotoFrameShape.POLAROID -> renderPolaroid(photo, width, height, date)
            PhotoFrameShape.FILM -> renderFilm(photo, width, height)
            PhotoFrameShape.STAMP -> renderStamp(photo, width, height, date, "430", withPostmark = false)
            PhotoFrameShape.POSTMARK -> renderStamp(photo, width, height, date, "430", withPostmark = true)
            PhotoFrameShape.AIRMAIL -> renderAirmail(photo, width, height, date)
            PhotoFrameShape.TICKET -> renderTicket(photo, width, height, date, index)
            PhotoFrameShape.TAPE -> renderTape(photo, width, height, date, index)
            PhotoFrameShape.TAG -> renderTag(photo, width, height, date)
            PhotoFrameShape.TRAVEL_CARD -> renderTravelCard(photo, width, height, parsedDate, tripDay)
            PhotoFrameShape.BOARDING -> renderBoarding(photo, width, height, parsedDate, tripDay)
            PhotoFrameShape.GLASS -> renderGlass(photo, width, height, parsedDate)
            PhotoFrameShape.FILM_DATE -> renderFilmDate(photo, width, height, parsedDate)
            PhotoFrameShape.PASSPORT -> renderPassport(photo, width, height, parsedDate)
            PhotoFrameShape.STRIP -> renderStrip(listOf(photo) + stripExtras, width, height, parsedDate)
        }
    }

    private fun renderMaskedShape(
        photo: Bitmap,
        w: Int,
        h: Int,
        drawMask: (Canvas, Int, Int, Paint) -> Unit,
    ): Bitmap {
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val maskPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
        drawMask(canvas, w, h, maskPaint)
        val srcPaint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG).apply {
            xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_IN)
        }
        canvas.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, h), Rect(0, 0, w, h), srcPaint)
        return out
    }

    private fun renderArch(photo: Bitmap, w: Int, h: Int): Bitmap {
        val k = scaleFactor(w, h)
        val archD = min(w, h).toFloat()
        val archR = archD / 2f
        val r = px(14f, k, 8).toFloat()
        val out = renderMaskedShape(photo, w, h) { c, width, height, p ->
            val path = Path().apply {
                addArc(RectF(0f, 0f, width.toFloat(), archD), 180f, 180f)
                lineTo(width.toFloat(), height - r)
                quadTo(width.toFloat(), height.toFloat(), width - r, height.toFloat())
                lineTo(r, height.toFloat())
                quadTo(0f, height.toFloat(), 0f, height - r)
                close()
            }
            c.drawPath(path, p)
        }
        val c = Canvas(out)
        val rim = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.argb(210, 240, 232, 215)
            style = Paint.Style.STROKE
            strokeWidth = px(2f, k, 2).toFloat()
        }
        val path = Path().apply {
            addArc(RectF(1f, 1f, w - 1f, archD), 180f, 180f)
            lineTo(w - 1f, h - r)
            quadTo(w - 1f, h - 1f, w - r, h - 1f)
            lineTo(r, h - 1f)
            quadTo(1f, h - 1f, 1f, h - r)
            close()
        }
        c.drawPath(path, rim)
        return out
    }

    private fun renderPolaroid(photo: Bitmap, w: Int, h: Int, date: String): Bitmap {
        val k = scaleFactor(w, h)
        val pad = max(10, (min(w, h) * 0.045f).roundToInt())
        val bottomPad = max(26, (h * 0.17f).roundToInt())
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(out)
        c.drawRoundRect(
            RectF(0f, 0f, w.toFloat(), h.toFloat()),
            px(8f, k, 6).toFloat(),
            px(8f, k, 6).toFloat(),
            Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(248, 249, 250) },
        )
        val box = Rect(pad, pad, w - pad, h - bottomPad)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))
        c.drawRect(
            RectF(box),
            Paint().apply {
                color = Color.rgb(224, 228, 234)
                style = Paint.Style.STROKE
                strokeWidth = 1.5f
            },
        )
        val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(95, 102, 114)
            textSize = max(10f, min(w, h) * 0.052f)
            typeface = Typeface.SERIF
            textAlign = Paint.Align.CENTER
        }
        drawCenteredText(c, date, w / 2f, pad + box.height() + bottomPad / 2f, textPaint)
        return out
    }

    private fun renderFilm(photo: Bitmap, w: Int, h: Int): Bitmap {
        val k = scaleFactor(w, h)
        val band = max(20, (h * 0.12f).roundToInt())
        val sidePad = px(10f, k, 8)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawRoundRect(
            RectF(0f, 0f, w.toFloat(), h.toFloat()),
            px(10f, k, 6).toFloat(),
            px(10f, k, 6).toFloat(),
            Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(22, 25, 31) },
        )
        val box = Rect(sidePad, band, w - sidePad, h - band)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))

        val holeW = px(11f, k, 8).toFloat()
        val holeH = max(7f, band - px(10f, k, 6).toFloat())
        val step = px(22f, k, 16)
        val topY = (band - holeH) / 2f
        val botY = h - band + (band - holeH) / 2f
        val clear = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) }
        var x = px(14f, k, 10)
        while (x <= w - px(14f, k, 10) - holeW) {
            c.drawRoundRect(RectF(x.toFloat(), topY, x + holeW, topY + holeH), 3f, 3f, clear)
            c.drawRoundRect(RectF(x.toFloat(), botY, x + holeW, botY + holeH), 3f, 3f, clear)
            x += step
        }
        return raw
    }

    private fun renderStamp(photo: Bitmap, w: Int, h: Int, date: String, value: String, withPostmark: Boolean): Bitmap {
        val k = scaleFactor(w, h)
        val pad = max(12, (13f * k).roundToInt())
        val bottom = max(19, (19f * k).roundToInt())
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        val paperColor = Color.rgb(248, 246, 240)
        val inkColor = Color.rgb(55, 58, 66)
        c.drawColor(paperColor)

        val box = Rect(pad, pad, w - pad, h - bottom)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))
        c.drawRect(
            RectF(box),
            Paint().apply {
                color = Color.rgb(195, 192, 185)
                style = Paint.Style.STROKE
                strokeWidth = 1.5f
            },
        )

        val textPx = max(11f, 11f * k)
        val capY = (box.bottom + h - 1) / 2f
        val leftP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = inkColor
            textSize = textPx
            typeface = Typeface.SERIF
        }
        val rightP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = inkColor
            textSize = textPx
            typeface = Typeface.DEFAULT_BOLD
            textAlign = Paint.Align.RIGHT
        }
        drawLeftMiddleText(c, date, box.left.toFloat(), capY, leftP)
        drawRightMiddleText(c, value, box.right.toFloat(), capY, rightP)

        if (withPostmark) {
            val cx = box.left + min(w, h) * 0.22f
            val cy = box.top + min(w, h) * 0.20f
            val r = min(w, h) * 0.14f
            val stampP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.argb(210, 55, 58, 66)
                style = Paint.Style.STROKE
                strokeWidth = px(2.5f, k, 2).toFloat()
            }
            c.drawCircle(cx, cy, r, stampP)
            c.drawCircle(cx, cy, r * 0.7f, stampP)
            val shortDate = if (date.length == 10) date.substring(2) else date
            drawCenteredText(c, shortDate, cx, cy, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.argb(220, 55, 58, 66)
                textSize = max(9f, r * 0.36f)
                typeface = Typeface.MONOSPACE
            })
        }

        // Perforate edges
        val s = min(w, h)
        val target = max(14f, s * 0.065f)
        val r = max(4f, target * 0.32f)
        val clear = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) }
        val nx = max(2, ((w - 1) / target).roundToInt())
        val stepX = (w - 1).toFloat() / nx
        for (i in 0..nx) {
            val pxPos = i * stepX
            c.drawCircle(pxPos, 0f, r, clear)
            c.drawCircle(pxPos, (h - 1).toFloat(), r, clear)
        }
        val ny = max(2, ((h - 1) / target).roundToInt())
        val stepY = (h - 1).toFloat() / ny
        for (i in 0..ny) {
            val pyPos = i * stepY
            c.drawCircle(0f, pyPos, r, clear)
            c.drawCircle((w - 1).toFloat(), pyPos, r, clear)
        }
        return raw
    }

    private fun renderAirmail(photo: Bitmap, w: Int, h: Int, date: String): Bitmap {
        val k = scaleFactor(w, h)
        val s = min(w, h)
        val band = max(10f, s * 0.06f)
        val cream = Color.rgb(248, 244, 236)
        val colors = intArrayOf(Color.rgb(200, 40, 50), cream, Color.rgb(30, 70, 150), cream)
        val stripe = band * 1.6f
        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(out)
        c.drawColor(cream)
        var x = -(w + h).toFloat()
        var idx = 0
        val stripeP = Paint(Paint.ANTI_ALIAS_FLAG)
        while (x < w + h) {
            stripeP.color = colors[idx % 4]
            val path = Path().apply {
                moveTo(x, 0f)
                lineTo(x + stripe, 0f)
                lineTo(x + stripe + h, h.toFloat())
                lineTo(x + h, h.toFloat())
                close()
            }
            c.drawPath(path, stripeP)
            x += stripe
            idx++
        }
        c.drawRect(band, band, w - band, h - band, Paint().apply { color = cream })

        val pad = (band + max(6f, s * 0.035f)).roundToInt()
        val capH = (s * 0.09f).roundToInt()
        val box = Rect(pad, pad, w - pad, h - pad - capH)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))

        val ink = Color.rgb(30, 60, 130)
        drawLeftMiddleText(c, "AIR MAIL · ✈", pad.toFloat(), h - band - capH / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = ink
            textSize = px(10f, k, 9).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        })
        drawRightMiddleText(c, date, (w - pad).toFloat(), h - band - capH / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = ink
            textSize = px(10f, k, 9).toFloat()
            typeface = Typeface.MONOSPACE
        })
        return roundClip(out, px(12f, k, 8).toFloat())
    }

    private fun renderTicket(photo: Bitmap, w: Int, h: Int, date: String, index: Int): Bitmap {
        val k = scaleFactor(w, h)
        val pad = px(15f, k, 10)
        val stubW = px(40f, k, 28)
        val notchR = px(9f, k, 6).toFloat()
        val radius = px(8f, k, 5).toFloat()
        val paper = Color.rgb(246, 240, 226)
        val ink = Color.rgb(36, 92, 98)

        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawColor(paper)
        val stubX = w - stubW
        val box = Rect(pad, pad, stubX - pad / 2, h - pad)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))

        val dash = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = ink
            strokeWidth = px(1f, k, 1).toFloat()
            pathEffect = DashPathEffect(floatArrayOf(px(5f, k, 3).toFloat(), px(4f, k, 3).toFloat()), 0f)
        }
        c.drawLine(stubX.toFloat(), notchR + 4f, stubX.toFloat(), h - notchR - 4f, dash)

        c.save()
        c.rotate(-90f, stubX + stubW / 2f, h / 2f)
        drawCenteredText(c, String.format(Locale.US, "No.%02d · %s", index, date), stubX + stubW / 2f, h / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = ink
            textSize = px(11f, k, 9).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        })
        c.restore()

        val out = roundClip(raw, radius)
        val maskC = Canvas(out)
        val clear = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) }
        maskC.drawCircle(stubX.toFloat(), 0f, notchR, clear)
        maskC.drawCircle(stubX.toFloat(), h.toFloat(), notchR, clear)
        return out
    }

    private fun renderTape(photo: Bitmap, w: Int, h: Int, date: String, index: Int): Bitmap {
        val k = scaleFactor(w, h)
        val inset = px(9f, k, 6)
        val pad = px(10f, k, 7)
        val bottom = px(19f, k, 14)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawRect(inset.toFloat(), inset.toFloat(), (w - inset).toFloat(), (h - inset).toFloat(), Paint().apply { color = Color.rgb(250, 250, 247) })
        val box = Rect(inset + pad, inset + pad, w - inset - pad, h - inset - bottom)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))
        drawRightMiddleText(c, date, (w - inset - pad).toFloat(), (box.bottom + h - inset) / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(90, 90, 96)
            textSize = px(10f, k, 9).toFloat()
        })

        val tapePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(200, 236, 218, 168) }
        val tl = px(58f, k, 36).toFloat()
        val tw = px(18f, k, 12).toFloat()
        c.save()
        c.translate(inset + tl * 0.25f, inset + tl * 0.14f)
        c.rotate(-36f + (index % 3) * 2f)
        c.drawRect(-tl / 2f, -tw / 2f, tl / 2f, tw / 2f, tapePaint)
        c.restore()
        c.save()
        c.translate(w - inset - tl * 0.25f, inset + tl * 0.14f)
        c.rotate(36f - (index % 3) * 2f)
        c.drawRect(-tl / 2f, -tw / 2f, tl / 2f, tw / 2f, tapePaint)
        c.restore()
        return raw
    }

    private fun renderTag(photo: Bitmap, w: Int, h: Int, date: String): Bitmap {
        val k = scaleFactor(w, h)
        val pad = px(15f, k, 10)
        val bottom = px(19f, k, 14)
        val leftW = px(38f, k, 26)
        val chamfer = px(26f, k, 18).toFloat()
        val holeR = px(7f, k, 5).toFloat()

        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawColor(Color.rgb(206, 174, 130))
        val box = Rect(leftW, pad, w - pad, h - bottom)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, box.width(), box.height()), box, Paint(Paint.FILTER_BITMAP_FLAG))
        drawRightMiddleText(c, date, box.right.toFloat(), (box.bottom + h) / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(78, 52, 30)
            textSize = px(10f, k, 9).toFloat()
            typeface = Typeface.MONOSPACE
        })

        val hx = leftW / 2f + 1f
        val hy = h / 2f
        c.drawCircle(hx, hy, holeR + px(4f, k, 3), Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(232, 214, 184) })

        val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val oc = Canvas(out)
        val path = Path().apply {
            moveTo(chamfer, 0f)
            lineTo(w.toFloat(), 0f)
            lineTo(w.toFloat(), h.toFloat())
            lineTo(chamfer, h.toFloat())
            lineTo(0f, h - chamfer)
            lineTo(0f, chamfer)
            close()
        }
        oc.drawPath(path, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE })
        oc.drawCircle(hx, hy, holeR, Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) })
        oc.drawBitmap(raw, 0f, 0f, Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_IN) })
        return out
    }

    private fun renderTravelCard(photo: Bitmap, w: Int, h: Int, dt: Date?, day: Int): Bitmap {
        val k = scaleFactor(w, h)
        val pad = px(16f, k, 12).toFloat()
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, h), Rect(0, 0, w, h), Paint(Paint.FILTER_BITMAP_FLAG))
        drawBottomScrim(c, w, h)

        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val month = cal.get(java.util.Calendar.MONTH) + 1
        val dom = cal.get(java.util.Calendar.DAY_OF_MONTH)
        val year = cal.get(java.util.Calendar.YEAR)
        val dow = WEEKDAY_KO[cal.get(java.util.Calendar.DAY_OF_WEEK) - 1]

        c.drawText("${month}월 ${dom}일", pad, h - pad - px(18f, k, 14), Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = px(22f, k, 16).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        })
        c.drawText("$year · ${dow}요일", pad, h - pad, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(225, 230, 238)
            textSize = px(11f, k, 9).toFloat()
        })

        val chip = "DAY $day"
        val chipP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(20, 24, 32)
            textSize = px(10f, k, 9).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val ch = px(22f, k, 18).toFloat()
        val cw = chipP.measureText(chip) + ch * 0.8f
        c.drawRoundRect(RectF(pad, pad, pad + cw, pad + ch), ch / 2f, ch / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE })
        drawCenteredText(c, chip, pad + cw / 2f, pad + ch / 2f, chipP)
        return roundClip(raw, px(22f, k, 14).toFloat())
    }

    private fun renderBoarding(photo: Bitmap, w: Int, h: Int, dt: Date?, day: Int): Bitmap {
        val k = scaleFactor(w, h)
        val stub = px(62f, k, 48)
        val side = px(18f, k, 12).toFloat()
        val ph = (h - stub).coerceAtLeast(1)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawColor(Color.WHITE)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, ph), Rect(0, 0, w, ph), Paint(Paint.FILTER_BITMAP_FLAG))

        val dash = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(200, 205, 214)
            strokeWidth = 1.5f
            pathEffect = DashPathEffect(floatArrayOf(px(4f, k, 3).toFloat(), px(5f, k, 3).toFloat()), 0f)
        }
        c.drawLine(px(14f, k, 10).toFloat(), ph.toFloat(), w - px(14f, k, 10).toFloat(), ph.toFloat(), dash)

        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val leftVal = String.format(Locale.US, "%02d.%02d", cal.get(java.util.Calendar.MONTH) + 1, cal.get(java.util.Calendar.DAY_OF_MONTH))
        val rightVal = String.format(Locale.US, "%02d", day)
        val smallP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(130, 138, 150)
            textSize = px(8f, k, 7).toFloat()
        }
        val bigP = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(22, 28, 40)
            textSize = px(22f, k, 16).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val labelY = ph + px(12f, k, 9).toFloat()
        val valueY = ph + px(31f, k, 24).toFloat()
        drawLeftMiddleText(c, "DATE", side, labelY, smallP)
        drawLeftMiddleText(c, leftVal, side, valueY, bigP)
        drawRightMiddleText(c, "DAY", w - side, labelY, smallP)
        drawRightMiddleText(c, rightVal, w - side, valueY, bigP)

        val lx0 = side + bigP.measureText(leftVal) + px(12f, k, 8)
        val lx1 = w - side - bigP.measureText(rightVal) - px(12f, k, 8)
        if (lx1 > lx0 + 10) {
            c.drawLine(lx0, valueY, lx1, valueY, dash)
            drawCenteredText(c, "✈", (lx0 + lx1) / 2f, valueY - 1f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.rgb(37, 99, 235)
                textSize = px(16f, k, 12).toFloat()
            })
        }

        val footY = h - px(11f, k, 8).toFloat()
        val dow = WEEKDAY_EN[cal.get(java.util.Calendar.DAY_OF_WEEK) - 1]
        drawLeftMiddleText(c, "${cal.get(java.util.Calendar.YEAR)} · $dow", side, footY, smallP)
        drawRightMiddleText(c, "BOARDING PASS", w - side, footY, smallP)

        val out = roundClip(raw, px(16f, k, 10).toFloat())
        val notchR = px(9f, k, 6).toFloat()
        val clear = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.CLEAR) }
        Canvas(out).apply {
            drawCircle(0f, ph.toFloat(), notchR, clear)
            drawCircle(w.toFloat(), ph.toFloat(), notchR, clear)
        }
        return out
    }

    private fun renderGlass(photo: Bitmap, w: Int, h: Int, dt: Date?): Bitmap {
        val k = scaleFactor(w, h)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, h), Rect(0, 0, w, h), Paint(Paint.FILTER_BITMAP_FLAG))

        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val text = String.format(
            Locale.US,
            "%d.%02d.%02d · %s요일",
            cal.get(java.util.Calendar.YEAR),
            cal.get(java.util.Calendar.MONTH) + 1,
            cal.get(java.util.Calendar.DAY_OF_MONTH),
            WEEKDAY_KO[cal.get(java.util.Calendar.DAY_OF_WEEK) - 1],
        )
        val m = px(12f, k, 8).toFloat()
        val bh = px(30f, k, 22).toFloat()
        val f = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.WHITE
            textSize = px(11f, k, 9).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val tw = f.measureText(text)
        val box = RectF(m, h - m - bh, m + tw + px(28f, k, 20), h - m)
        c.drawRoundRect(box, bh / 2f, bh / 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(140, 20, 24, 34) })
        c.drawRoundRect(
            box,
            bh / 2f,
            bh / 2f,
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.argb(200, 255, 255, 255)
                style = Paint.Style.STROKE
                strokeWidth = 1.5f
            },
        )
        drawCenteredText(c, text, box.centerX(), box.centerY(), f)
        return roundClip(raw, px(22f, k, 14).toFloat())
    }

    private fun renderFilmDate(photo: Bitmap, w: Int, h: Int, dt: Date?): Bitmap {
        val k = scaleFactor(w, h)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, h), Rect(0, 0, w, h), Paint(Paint.FILTER_BITMAP_FLAG))
        c.drawRect(0f, 0f, w.toFloat(), h.toFloat(), Paint().apply { color = Color.argb(28, 255, 160, 60) })

        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val stamp = String.format(
            Locale.US,
            "'%02d %02d %02d",
            cal.get(java.util.Calendar.YEAR) % 100,
            cal.get(java.util.Calendar.MONTH) + 1,
            cal.get(java.util.Calendar.DAY_OF_MONTH),
        )
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(255, 140, 40)
            textSize = px(15f, k, 11).toFloat()
            typeface = Typeface.MONOSPACE
            textAlign = Paint.Align.RIGHT
            setShadowLayer(4f * k, 0f, 0f, Color.rgb(255, 120, 20))
        }
        c.drawText(stamp, w - px(16f, k, 10).toFloat(), h - px(14f, k, 9).toFloat(), p)
        return roundClip(raw, px(18f, k, 12).toFloat())
    }

    private fun renderPassport(photo: Bitmap, w: Int, h: Int, dt: Date?): Bitmap {
        val k = scaleFactor(w, h)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawBitmap(photo, centerCropRect(photo.width, photo.height, w, h), Rect(0, 0, w, h), Paint(Paint.FILTER_BITMAP_FLAG))

        val sw = px(100f, k, 76).toFloat()
        val sh = px(58f, k, 44).toFloat()
        val cx = w - sw * 0.62f
        val cy = h - sh * 0.72f
        val col = Color.argb(230, 176, 30, 60)

        c.save()
        c.rotate(-12f, cx, cy)
        val rect = RectF(cx - sw / 2f, cy - sh / 2f, cx + sw / 2f, cy + sh / 2f)
        c.drawRoundRect(rect, px(10f, k, 7).toFloat(), px(10f, k, 7).toFloat(), Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = col
            style = Paint.Style.STROKE
            strokeWidth = px(3f, k, 2).toFloat()
        })
        val inset = px(5f, k, 3).toFloat()
        c.drawRoundRect(
            RectF(rect.left + inset, rect.top + inset, rect.right - inset, rect.bottom - inset),
            px(7f, k, 5).toFloat(),
            px(7f, k, 5).toFloat(),
            Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = col
                style = Paint.Style.STROKE
                strokeWidth = 1.5f
            },
        )
        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val small = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = col
            textSize = px(9f, k, 7).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        val mid = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = col
            textSize = px(16f, k, 12).toFloat()
            typeface = Typeface.DEFAULT_BOLD
        }
        drawCenteredText(c, "ARRIVED", cx, rect.top + sh * 0.25f, small)
        drawCenteredText(
            c,
            String.format(Locale.US, "%02d %s", cal.get(java.util.Calendar.DAY_OF_MONTH), MONTH_EN[cal.get(java.util.Calendar.MONTH)]),
            cx,
            rect.top + sh * 0.53f,
            mid,
        )
        drawCenteredText(c, cal.get(java.util.Calendar.YEAR).toString(), cx, rect.top + sh * 0.80f, small)
        c.restore()
        return roundClip(raw, px(20f, k, 12).toFloat())
    }

    private fun renderStrip(photos: List<Bitmap>, w: Int, h: Int, dt: Date?): Bitmap {
        val k = scaleFactor(w, h)
        val pad = px(9f, k, 6)
        val gap = px(6f, k, 4)
        val foot = px(22f, k, 16)
        val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val c = Canvas(raw)
        c.drawColor(Color.rgb(24, 24, 28))

        val cw = (w - 2 * pad - 2 * gap) / 3
        val ch = (h - 2 * pad - foot).coerceAtLeast(1)
        val r = px(8f, k, 5).toFloat()
        for (i in 0 until 3) {
            val bmp = photos.getOrElse(i) { photos.first() }
            val left = pad + i * (cw + gap)
            val cell = roundClip(centerCropBitmap(bmp, cw, ch), r)
            c.drawBitmap(cell, left.toFloat(), pad.toFloat(), null)
        }
        val cal = java.util.Calendar.getInstance().apply { if (dt != null) time = dt }
        val footText = String.format(
            Locale.US,
            "%d.%02d.%02d",
            cal.get(java.util.Calendar.YEAR),
            cal.get(java.util.Calendar.MONTH) + 1,
            cal.get(java.util.Calendar.DAY_OF_MONTH),
        )
        drawRightMiddleText(c, footText, (w - pad).toFloat(), h - foot / 2f - 2f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(175, 180, 190)
            textSize = px(9f, k, 7).toFloat()
            typeface = Typeface.MONOSPACE
        })
        return roundClip(raw, px(16f, k, 10).toFloat())
    }

    private fun drawBottomScrim(c: Canvas, w: Int, h: Int) {
        val start = h * 0.5f
        val p = Paint().apply {
            shader = android.graphics.LinearGradient(
                0f, start, 0f, h.toFloat(),
                Color.argb(0, 8, 12, 20),
                Color.argb(210, 8, 12, 20),
                android.graphics.Shader.TileMode.CLAMP,
            )
        }
        c.drawRect(0f, start, w.toFloat(), h.toFloat(), p)
    }

    private fun roundClip(src: Bitmap, radius: Float): Bitmap {
        val out = Bitmap.createBitmap(src.width, src.height, Bitmap.Config.ARGB_8888)
        val c = Canvas(out)
        c.drawRoundRect(
            RectF(0f, 0f, src.width.toFloat(), src.height.toFloat()),
            radius,
            radius,
            Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE },
        )
        c.drawBitmap(src, 0f, 0f, Paint(Paint.ANTI_ALIAS_FLAG).apply {
            xfermode = PorterDuffXfermode(PorterDuff.Mode.SRC_IN)
        })
        return out
    }

    private fun flowerPath(w: Int, h: Int, steps: Int = 60, margin: Float = 4f): Path {
        val cx = w / 2f
        val cy = h / 2f
        val rx = w / 2f - margin
        val ry = h / 2f - margin
        return Path().apply {
            for (i in 0 until steps) {
                val ang = 2.0 * PI * i / steps
                val scallop = 1.0 + 0.06 * cos(8.0 * ang)
                val x = (cx + rx * scallop * cos(ang)).toFloat()
                val y = (cy + ry * scallop * sin(ang)).toFloat()
                if (i == 0) moveTo(x, y) else lineTo(x, y)
            }
            close()
        }
    }

    private fun hexagonPath(w: Int, h: Int, margin: Float = 4f): Path {
        val dx = max(16f, (w - 2 * margin) * 0.24f)
        return Path().apply {
            moveTo(margin + dx, margin)
            lineTo(w - margin - dx, margin)
            lineTo(w - margin, h / 2f)
            lineTo(w - margin - dx, h - margin)
            lineTo(margin + dx, h - margin)
            lineTo(margin, h / 2f)
            close()
        }
    }

    private fun centerCropBitmap(src: Bitmap, dstW: Int, dstH: Int): Bitmap {
        val out = Bitmap.createBitmap(dstW, dstH, Bitmap.Config.ARGB_8888)
        val c = Canvas(out)
        c.drawBitmap(src, centerCropRect(src.width, src.height, dstW, dstH), Rect(0, 0, dstW, dstH), Paint(Paint.FILTER_BITMAP_FLAG))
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

    private fun parseDate(date: String): Date? = runCatching {
        SimpleDateFormat("yyyy.MM.dd", Locale.US).parse(date)
    }.getOrNull()

    private fun drawCenteredText(canvas: Canvas, text: String, cx: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.CENTER
        val fm = paint.fontMetrics
        canvas.drawText(text, cx, cy - (fm.ascent + fm.descent) / 2f, paint)
        paint.textAlign = oldAlign
    }

    private fun drawLeftMiddleText(canvas: Canvas, text: String, x: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.LEFT
        val fm = paint.fontMetrics
        canvas.drawText(text, x, cy - (fm.ascent + fm.descent) / 2f, paint)
        paint.textAlign = oldAlign
    }

    private fun drawRightMiddleText(canvas: Canvas, text: String, x: Float, cy: Float, paint: Paint) {
        val oldAlign = paint.textAlign
        paint.textAlign = Paint.Align.RIGHT
        val fm = paint.fontMetrics
        canvas.drawText(text, x, cy - (fm.ascent + fm.descent) / 2f, paint)
        paint.textAlign = oldAlign
    }
}
