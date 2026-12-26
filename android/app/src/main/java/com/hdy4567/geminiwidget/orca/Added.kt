package com.hdy4567.geminiwidget.orca

import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.TODO
import org.json.JSONArray
import org.json.JSONObject

internal fun namesOf(names: List<String>) = names.firstOrNull().orEmpty() + if (names.size > 1) " 외 ${names.size - 1}개" else ""

/** One message for everything that was dropped together, from what the VM answered to each; null if it only keeps them. */
internal fun noticeOf(answers: List<Pair<OrcaItem, JSONObject>>): Notice? {
    val done = answers.filterNot { it.second.has("waiting") }
    val refused = done.count { it.second.optString("error") == "missing" }
    val failed = done.filter { it.second.has("error") && it.second.optString("error") != "missing" }
    val changes = done.filterNot { it.second.has("error") }.map { it.second }
    fun before(o: JSONObject) = if (o.isNull("before")) null else o.getString("before")
    val (known, added) = changes.partition { before(it) == it.optString("column") }
    fun names(all: List<JSONObject>) = namesOf(all.map { it.optString("name") })
    fun keys(all: List<JSONObject>) = all.map { it.optString("key") }
    return when {
        failed.isNotEmpty() -> Notice(
            "할 일에 넣지 못했어요", namesOf(failed.map { (item, said) -> said.optString("name").ifEmpty { item.name.ifEmpty { item.address } } }),
            "다시 시도", Notice.ADD, JSONArray(failed.map { it.first.toJson() }).toString(), alert = true,
        )
        added.isNotEmpty() -> {
            val extra = listOfNotNull("${known.size}개는 이미 있어요".takeIf { known.isNotEmpty() }, "${refused}개는 못 넣었어요".takeIf { refused > 0 })
            val undo = added.map { JSONObject().put("path", if (before(it) == null) "/remove" else "/move").put("key", it.optString("key")).put("column", before(it)) }
            Notice(
                if (added.size == 1) "할 일에 넣었어요" else "${added.size}개를 할 일에 넣었어요", extra.joinToString(" · ").ifEmpty { names(added) },
                "되돌리기", Notice.UNDO, JSONArray(undo).toString(), cards = keys(added),
            )
        }
        known.size == 1 && known[0].optString("column") != TODO -> Notice(
            "이미 ${OrcaBoard.COLUMNS.getValue(known[0].getString("column")).first}이에요", names(known), "할 일로 옮기기",
            "/move", JSONObject().put("key", known[0].optString("key")).put("column", TODO).toString(), cards = keys(known),
        )
        known.isNotEmpty() -> Notice(
            if (known.all { it.optString("column") == TODO }) "이미 할 일에 있어요" else "이미 Orca에 있어요", names(known), cards = keys(known),
        )
        refused > 0 -> Notice(
            "Linux VM에서 안 보이는 항목이에요", if (refused == 1) "터미널 앱에서 VM과 공유한 폴더만 넣을 수 있어요" else "${refused}개 항목", alert = true,
        )
        else -> null
    }
}
