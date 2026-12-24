package com.hdy4567.geminiwidget.core.orca

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.math.sin

/** One hour of the sky. Colours are 0xRRGGBB; sun and moon are (px from the right edge, y). Port of widgets/orca_sky.py. */
class Look(
    val sky: List<Int>, val ridgeFar: Int, val ridgeNear: Int, val snow: Int, val sea: List<Int>, val foam: Int,
    val stars: Float, val dark: Boolean, val sun: Pair<Float, Float>?, val moon: Pair<Float, Float>?, val sunColor: Int, val glow: Int,
) {
    val ink get() = if (dark) 0xF0F4FA else 0x0E1E2E
    val inkSoft get() = if (dark) 0xC4D0E2 else 0x223244
    val alert get() = if (dark) 0xFFBAB0 else 0x701218
}

object OrcaSky {
    val SKY_AT = floatArrayOf(0f, 0.55f, 1f)
    val SEA_AT = floatArrayOf(0f, 0.10f, 0.42f, 1f)

    /** (first hour it stands for, picture): neighbouring hours look too much alike for the "next" button. */
    private val SCENES = listOf(6 to 6, 8 to 12, 17 to 17, 18 to 18, 19 to 19, 21 to 23)

    /** hour: 3 sky colours, far ridge, near ridge, snow, 4 sea colours, foam; and how clear the stars are. */
    private val KEYS = sortedMapOf(
        0 to (intArrayOf(0x0A1026, 0x162242, 0x2E3E62, 0x263252, 0x162038, 0x788AAE, 0x1A304C, 0x12243C, 0x0B182A, 0x060E1C, 0xAAC0DA) to 1.0f),
        4 to (intArrayOf(0x141C3A, 0x283258, 0x5C5C80, 0x3C4468, 0x222A48, 0x8C96B8, 0x243C58, 0x182C46, 0x0E1E32, 0x081222, 0xB8C6DC) to 0.8f),
        5 to (intArrayOf(0x2C3660, 0x48446C, 0xD69692, 0x665C80, 0x3E3E62, 0xC4AABE, 0x565870, 0x30405C, 0x182A42, 0x0C182A, 0xDECED4) to 0.3f),
        6 to (intArrayOf(0x92A6C6, 0xD4B8C4, 0xFCCCAC, 0xA098B2, 0x6A7092, 0xF4DEDC, 0x70707C, 0x384E64, 0x183046, 0x0D2032, 0xFAEADE) to 0.0f),
        8 to (intArrayOf(0x88B2D4, 0xB8CEDE, 0xF0E2D0, 0x98ACC4, 0x647E9A, 0xF6F4F4, 0x46788E, 0x24526A, 0x113248, 0x0C2335, 0xF8F6F0) to 0.0f),
        12 to (intArrayOf(0x70AEDE, 0x9ECCEA, 0xD8ECF4, 0x90B0CC, 0x587E9E, 0xFAFCFE, 0x36829C, 0x1C5670, 0x0E344B, 0x0C2537, 0xFAFCFC) to 0.0f),
        16 to (intArrayOf(0x8AB0D0, 0xC4CCCE, 0xFAE0AC, 0xA4A8B6, 0x6A7A92, 0xFCF0DC, 0x607C84, 0x2A4E62, 0x143046, 0x0D2234, 0xFCF4E2) to 0.0f),
        17 to (intArrayOf(0xA4B4C8, 0xF4D6A4, 0xFFDC82, 0xB0929C, 0x6C6280, 0xFFE4C4, 0x88706C, 0x40465C, 0x1B2C45, 0x0F1D30, 0xFFECCE) to 0.0f),
        18 to (intArrayOf(0x9692C0, 0xEE9E94, 0xFFBA6C, 0xAC7488, 0x62486A, 0xFFD2B6, 0x9E625E, 0x523E54, 0x222843, 0x101A2E, 0xFFE0C4) to 0.0f),
        19 to (intArrayOf(0x2E2C5C, 0x5E3866, 0xF08060, 0x70466C, 0x3C2E52, 0xD6969E, 0x704658, 0x3C3250, 0x1C223C, 0x0C1426, 0xF0BEB2) to 0.15f),
        20 to (intArrayOf(0x181E42, 0x30325E, 0x7E5C80, 0x46426A, 0x262A4A, 0x9C92B8, 0x343E5C, 0x202E4A, 0x111E34, 0x081222, 0xC8C4D8) to 0.6f),
        22 to (intArrayOf(0x0D142C, 0x1C284A, 0x3A486E, 0x2C385A, 0x1A243E, 0x8090B4, 0x1E3452, 0x142841, 0x0C1A2D, 0x07101E, 0xB0C4DE) to 1.0f),
    )

    fun nextScene(hour: Int): Int {
        val now = SCENES.indexOfLast { it.first <= hour.mod(24) } // -1, the night, before the first one
        return SCENES[(now + 1) % SCENES.size].second
    }

    fun mix(a: Int, b: Int, f: Float): Int = listOf(16, 8, 0).fold(0) { out, shift ->
        val x = a shr shift and 255
        val y = b shr shift and 255
        out or ((x + (y - x) * f).roundToInt() shl shift)
    }

    private fun path(t: Float, first: Float, last: Float, low: Float, high: Float) =
        first + (last - first) * t to low - (low - high) * sin(PI.toFloat() * t)

    fun look(at: Int): Look {
        val hour = at.mod(24)
        val start = KEYS.keys.last { it <= hour }
        val end = KEYS.keys.firstOrNull { it > hour } ?: 24
        val f = (hour - start) / (end - start).toFloat()
        val (a, starsA) = KEYS.getValue(start)
        val (b, starsB) = KEYS.getValue(end % 24)
        val c = a.indices.map { mix(a[it], b[it], f) }
        val behind = c[1]
        val day = (hour - 6) / 12f
        val low = abs(2 * day - 1).let { it * it } // 1 at the horizon, 0 at noon
        val night = (hour - 20).mod(24) / 8f
        return Look(
            sky = c.subList(0, 3), ridgeFar = c[3], ridgeNear = c[4], snow = c[5], sea = c.subList(6, 10), foam = c[10],
            stars = starsA + (starsB - starsA) * f,
            dark = (behind shr 16 and 255) + (behind shr 8 and 255) + (behind and 255) < 330,
            sun = if (hour in 6..18) path(day, 24f, 138f, 74f, 19f) else null,
            moon = if (hour >= 20 || hour <= 4) path(night, 22f, 106f, 42f, 19f) else null,
            sunColor = mix(0xFFFCEE, 0xFFF0C8, low), glow = mix(0xFFFFF6, 0xFFDA90, low),
        )
    }
}
