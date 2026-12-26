package com.hdy4567.geminiwidget.core.orca

import kotlin.math.max

/** A line of the list below the water. [key] is what a click on it is about. */
sealed interface OrcaLine {
    val key: String

    class Head(val column: String, val count: Int, val folded: Boolean) : OrcaLine {
        override val key get() = "head:$column"
    }

    class Waiting(val item: OrcaItem) : OrcaLine {
        override val key get() = "wait:${item.address}"
    }

    class Card(val card: OrcaCard) : OrcaLine {
        override val key get() = "row:${card.key}"
    }
}

/** Where the lines of the board are on a card of [width] x [height] with [bots] in its sky. Shared by window and widget. */
class OrcaList(val width: Int, val height: Int, bots: Int, val lines: List<OrcaLine>) {
    val top = OrcaScene.LIST_TOP + OrcaScene.lift(bots)
    val room = max(0, height - top - 8)

    /** Rows show name and address if all of them fit that way, otherwise only the name. */
    val rowHeight: Int = run {
        val heads = lines.count { it is OrcaLine.Head }
        val rows = lines.size - heads
        val free = max(0, room - HEAD_H * heads)
        if (rows * ROW_H <= free) ROW_H else (free / rows).coerceIn(SLIM_H)
    }

    fun height(line: OrcaLine) = if (line is OrcaLine.Head) HEAD_H else rowHeight

    private val total = lines.sumOf(::height)
    val lastScroll = max(0, total - room).toFloat()

    /** Handle of the scrollbar: its top, its length, and how far it can travel. Null if the whole list fits. */
    fun bar(scroll: Float): Bar? {
        if (lastScroll == 0f) return null
        val track = room - 20f // stops above the resize grip
        val length = max(26f, track * room / total)
        return Bar(top + (track - length) * (scroll / lastScroll).coerceIn(0f, 1f), length, track - length)
    }

    class Bar(val top: Float, val length: Float, val travel: Float)

    /** What is at (x, y) of the list: "bar", the key of a line, "done:key" for the circle of a card, or "". */
    fun hit(x: Float, y: Float, scroll: Float): String {
        if (y < top || y >= top + room) return ""
        if (x >= width - 10) return if (lastScroll > 0 && y < top + room - 20) "bar" else ""
        if (x < 10) return ""
        var at = top - scroll
        for (line in lines) {
            val end = at + height(line)
            if (y >= at && y < end) {
                return when {
                    line is OrcaLine.Head -> if (line.count > 0 && x < width - 30) line.key else ""
                    line is OrcaLine.Card && x >= width - 42 -> "done:${line.card.key}"
                    else -> line.key
                }
            }
            at = end
        }
        return ""
    }

    /** The scroll position closest to [scroll] that shows the line [key]. */
    fun reveal(key: String, scroll: Float): Float {
        var at = 0
        for (line in lines) {
            val end = at + height(line)
            if (line.key == key) return scroll.coerceIn(minOf(end - room, at).toFloat(), at.toFloat()).coerceIn(0f, lastScroll)
            at = end
        }
        return scroll.coerceIn(0f, lastScroll)
    }

    /** The scroll position after a section was folded or opened: its last row is in view, its heading in any case. */
    fun revealSection(column: String, scroll: Float): Float {
        val head = lines.indexOfFirst { it is OrcaLine.Head && it.column == column }
        if (head < 0) return scroll
        val last = lines.drop(head + 1).takeWhile { it !is OrcaLine.Head }.lastOrNull()
        return reveal(lines[head].key, last?.let { reveal(it.key, scroll) } ?: scroll)
    }

    /**
     * For the home screen widget, whose list only scrolls until a line is in view: the line to ask for so that [key] is
     * seen, and of a section as many rows as there is room for below its heading. -1 without such a line.
     */
    fun lineToShow(key: String): Int {
        val at = lines.indexOfFirst { it.key == key }
        if (lines.getOrNull(at) !is OrcaLine.Head) return at
        val rows = lines.drop(at + 1).takeWhile { it !is OrcaLine.Head }.size
        return at + minOf(rows, (room - HEAD_H) / rowHeight)
    }

    companion object {
        const val HEAD_H = 18
        const val ROW_H = 41

        /** Up to 28 in the original. A small sharp screen needs more, so the rows grow into the room that is left. */
        private val SLIM_H = 23..36

        /** Edge of the icon in a row of [height]: a slim row has less of it, but always some space around it. */
        fun iconEdge(height: Int) = if (height == ROW_H) 22 else (height - 5).coerceAtMost(20)

        /** The board from top to bottom. Little ever is in review, so that heading is only there when needed. */
        fun lines(board: OrcaBoard, waiting: List<OrcaItem>, folded: Set<String>, gone: Set<String>) = buildList {
            for (column in OrcaBoard.COLUMNS.keys) {
                val rows = (if (column == TODO) waiting.reversed().map(OrcaLine::Waiting) else emptyList()) +
                    board.cards.filter { it.column == column && it.key !in gone }.map(OrcaLine::Card)
                if (rows.isEmpty() && column == "in-review") continue
                add(OrcaLine.Head(column, rows.size, column in folded))
                if (column !in folded) addAll(rows)
            }
        }
    }
}
