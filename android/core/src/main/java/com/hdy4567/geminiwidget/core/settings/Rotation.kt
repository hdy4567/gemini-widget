package com.hdy4567.geminiwidget.core.settings

import android.content.SharedPreferences

/**
 * Which card is on a home-screen widget. The launcher turns the cards by itself and never reports
 * back, so the place is worked out from the time the cards were handed over.
 */
class Rotation(
    private val prefs: SharedPreferences,
    private val name: String,
    private val first: () -> Int,
    private val setFirst: (Int) -> Unit,
    private val everySec: () -> Int,
) {
    /** [cards] cards were handed over, starting with the first one. */
    fun started(cards: Int, now: Long = System.currentTimeMillis()) =
        prefs.edit().putInt("${name}_shown", cards).putLong("${name}_shown_at", now).apply()

    /** Makes the card on screen the first one and returns it. */
    fun settle(total: Int, now: Long = System.currentTimeMillis()): Int {
        if (total <= 0) return 0
        val shown = prefs.getInt("${name}_shown", 1)
        val turns = ((now - prefs.getLong("${name}_shown_at", now)).coerceAtLeast(0) / (everySec().coerceAtLeast(1) * 1000L))
        val at = (first() + (turns % shown.coerceAtLeast(1)).toInt()).mod(total)
        started(1, now)
        setFirst(at)
        return at
    }

    /** Moves on to the cards after the ones that were handed over. */
    fun nextBatch(total: Int) {
        if (total <= 0) return
        val shown = prefs.getInt("${name}_shown", 1).coerceAtLeast(1)
        started(1)
        setFirst((first() + shown).mod(total))
    }
}
