package com.hdy4567.geminiwidget.window

import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** Every window of the app with the size limits of the desktop original (1 px = 1 dp). */
enum class Kind(
    val title: String,
    val width: Int,
    val height: Int,
    val minW: Int = width,
    val minH: Int = height,
    val maxW: Int = width,
    val maxH: Int = height,
    val takesText: Boolean = false,
    /** Opens next to this window and shares its 📌 setting. */
    val parent: Kind? = null,
) {
    GEMINI("Gemini", 320, 240, takesText = true),
    PHOTO("Photo", 457, 342, 180, 140, 800, 600),
    EARTH("Earth", 345, 315, 240, 200, 800, 710),
    ORCA("Orca", 320, 284, 300, 202, 800, 1000),
    ANSWER("Gemini Response", 380, 320, parent = GEMINI),
    MEMOS("Task Memos", 280, 240, minW = 220, maxW = 700, takesText = true, parent = GEMINI),
    API_KEY("Gemini API 키 설정", 380, 240, takesText = true, parent = GEMINI);

    val resizable get() = minW != maxW

    /** Its widget changes by itself, so only the window or the widget may be at it. */
    val hasWidgetOfItsOwn get() = this == PHOTO || this == EARTH || this == ORCA

    companion object {
        val MAIN = listOf(GEMINI, PHOTO, EARTH, ORCA)
    }
}

data class Bounds(val x: Int, val y: Int, val w: Int, val h: Int)

/** widgets/default_layout.json with the arithmetic of widgets/layout.py. */
object DefaultLayout {
    private const val SCREEN_W = 1707
    private const val SCREEN_H = 1067
    private val items = mapOf(
        "gemini" to Bounds(1336, 375, 320, 240),
        "earth" to Bounds(1336, 40, 345, 315),
        "dev" to Bounds(984, 386, 320, 284),
        "photo" to Bounds(852, 8, 457, 342),
        "orca" to Bounds(1336, 635, 320, 284),
    )

    fun position(kind: Kind, screenW: Int, screenH: Int): Pair<Int, Int> {
        val item = items.getValue(kind.name.lowercase())
        fun axis(pos: (Bounds) -> Int, size: (Bounds) -> Int, baseScreen: Int, screen: Int): Int {
            val start = items.values.minOf(pos)
            val length = items.values.maxOf { pos(it) + size(it) } - start
            val free = baseScreen - length
            val ratio = if (free > 0) (start / free.toDouble()).coerceIn(0.0, 1.0) else 0.0
            val value = (max(0, screen - length) * ratio).roundToInt() + pos(item) - start
            return max(0, min(value, screen - size(item)))
        }
        return axis({ it.x }, { it.w }, SCREEN_W, screenW) to axis({ it.y }, { it.h }, SCREEN_H, screenH)
    }
}
