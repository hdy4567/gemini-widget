package com.hdy4567.geminiwidget.core.orca

import org.json.JSONArray
import org.json.JSONObject

const val TODO = "todo"
const val DONE = "completed"

/** The board as tools/orca-board/orca_board.py sends it. */
class OrcaBoard(
    val rev: String, val online: Boolean, val cards: List<OrcaCard>, val bots: List<OrcaBot>, val pending: List<OrcaItem>,
    /** What it was read from, to keep it over a restart. */
    val source: String = "",
) {
    /** Some AI is at work, even if its card says that another one there waits for an answer. */
    val working get() = cards.any { it.ai.working > 0 } || bots.any { it.ai.working > 0 }

    companion object {
        /** id: name, "move it there", how full the circle of its cards is. */
        val COLUMNS = linkedMapOf(
            TODO to Triple("할 일", "할 일로", 0),
            "in-progress" to Triple("진행 중", "진행 중으로", 50),
            "in-review" to Triple("검토 중", "검토 중으로", 75),
            DONE to Triple("완료", "완료로", 100),
        )
        val EMPTY = OrcaBoard("", false, emptyList(), emptyList(), emptyList())

        fun parse(o: JSONObject) = OrcaBoard(
            o.getString("rev"), o.getBoolean("online"),
            o.getJSONArray("cards").objects().map {
                OrcaCard(
                    it.getString("key"), it.getString("name"), it.getString("address"), it.getString("column"),
                    Ai(it.optString("ai"), it.optInt("working")), it.optString("bot"), it.optBoolean("removable"), it.optBoolean("file"),
                )
            },
            o.getJSONArray("bots").objects().map {
                OrcaBot(it.getString("key"), it.getString("name"), Ai(it.optString("ai"), it.optInt("working")), it.optString("words"))
            },
            o.getJSONArray("pending").objects().map(OrcaItem::parse),
            o.toString(),
        )
    }
}

fun JSONArray.objects(): List<JSONObject> = (0 until length()).map(::getJSONObject)

/** [file]: the address is that of a file in the VM, not of a folder. */
class OrcaCard(
    val key: String, val name: String, val address: String, val column: String, val ai: Ai, val bot: String, val removable: Boolean,
    val file: Boolean = false,
) {
    val shortAddress get() = short(address)
}

/** [words]: what it said last. */
class OrcaBot(val key: String, val name: String, val ai: Ai, val words: String)

/** What the agents of a card or bot are up to. */
data class Ai(val state: String, val working: Int) {
    val urgency = ORDER.indexOf(state).let { if (it < 0) ORDER.size else it }
    val label get() = when (state) {
        "asking" -> "답 기다림"
        "failed" -> "멈춤"
        "working" -> if (working > 1) "작업 중 $working" else "작업 중"
        "answered" -> "새 답"
        else -> ""
    }

    /** The same as a whole sentence. */
    val sentence get() = when (state) {
        "asking" -> "AI가 답이나 허락을 기다려요"
        "failed" -> "AI가 오류로 멈췄어요"
        "working" -> if (working > 1) "AI ${working}개가 일하고 있어요" else "AI가 일하고 있어요"
        "answered" -> "아직 안 본 AI 답이 있어요"
        else -> ""
    }

    private companion object {
        val ORDER = listOf("asking", "failed", "working", "answered")
    }
}

/** The address without the parts that say nothing. */
private fun short(address: String) = address.replace(Regex("^(https?://(www\\.)?|${OrcaItem.APP})", RegexOption.IGNORE_CASE), "").trimEnd('/').ifEmpty { address }
    .replace(Regex("^/home/[^/]+"), "~")

/** A web address, a path in the VM or an Android app ([APP] and its package), on its way to the board. */
data class OrcaItem(val name: String, val address: String, val file: Boolean = false) {
    val shortAddress get() = short(address)

    fun toJson(): JSONObject = JSONObject().put("name", name).put("address", address).put("file", file)

    companion object {
        const val APP = "android-app://"
        private val WEB = Regex("https?://[^\\s\"'<>]+", RegexOption.IGNORE_CASE)

        fun parse(o: JSONObject) = OrcaItem(o.getString("name"), o.getString("address"), o.optBoolean("file"))

        /** From shared or copied text: browsers send the address alone, with the title as [subject], or both in one text. */
        fun read(text: String?, subject: String? = null): OrcaItem? {
            val found = WEB.find(text ?: return null)?.value ?: return null
            val around = text.replace(found, " ").replace(Regex("\\s+"), " ").trim(' ', '"', '-', ':', '|')
            return OrcaItem(subject?.trim()?.ifEmpty { null } ?: around.take(200), found)
        }
    }
}
