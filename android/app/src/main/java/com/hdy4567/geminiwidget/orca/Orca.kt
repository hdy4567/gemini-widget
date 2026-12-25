package com.hdy4567.geminiwidget.orca

import android.content.Context
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.core.orca.DONE
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import com.hdy4567.geminiwidget.core.orca.TODO
import com.hdy4567.geminiwidget.core.orca.objects
import com.hdy4567.geminiwidget.widget.orca.OrcaGlanceWidget
import com.hdy4567.geminiwidget.widget.refreshAll
import com.hdy4567.geminiwidget.window.Bounds
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.Windows
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.time.LocalTime
import kotlin.math.min

/** A message on the sky. Its button posts [body] to [path] of the board service; [START] opens Orca instead. */
data class Notice(
    val title: String, val detail: String = "", val action: String = "", val path: String = "", val body: String = "",
    val alert: Boolean = false, val card: String = "",
) {
    companion object {
        const val START = "start"
    }
}

/** What the Orca widget knows and does. The rules and texts are those of widgets/orca_widget.py. */
object Orca {
    private const val NOTICE_MS = 8_000L
    private const val ADD = "/add"
    private val prefs = App.instance.getSharedPreferences("orca", Context.MODE_PRIVATE)
    private val changes = Mutex()

    @Volatile
    var board: OrcaBoard = runCatching { OrcaBoard.parse(JSONObject(prefs.getString("board", "")!!)) }.getOrDefault(OrcaBoard.EMPTY)
        private set

    /** The VM answered the last time. */
    @Volatile
    var reachable = true
        private set

    @Volatile
    private var notice: Notice? = null

    /** Something was said that a hovering pointer shouldn't cover. */
    val noticed get() = notice != null

    /** Cards that are on their way to another column. */
    @Volatile
    var leaving: Set<String> = emptySet()
        private set

    var key: String
        get() = prefs.getString("key", "")!!
        set(value) = prefs.edit().putString("key", value).apply()

    var folded: Set<String>
        get() = prefs.getStringSet("folded", setOf(DONE))!!
        private set(value) = prefs.edit().putStringSet("folded", value).apply()

    /** Where on the home screen the widget was last seen. */
    var widgetPlace: Bounds?
        get() = prefs.getString("place", "")!!.split(",").mapNotNull(String::toIntOrNull).takeIf { it.size == 4 }?.let { Bounds(it[0], it[1], it[2], it[3]) }
        set(value) = prefs.edit().putString("place", value?.run { "$x,$y,$w,$h" }).apply()

    /** Shared while the VM was off. */
    private var queue: List<OrcaItem>
        get() = runCatching { JSONArray(prefs.getString("queue", "[]")).objects().map(OrcaItem::parse) }.getOrDefault(emptyList())
        set(value) = prefs.edit().putString("queue", JSONArray(value.map { it.toJson() }).toString()).apply()

    val waiting: List<OrcaItem> get() = (queue + board.pending).distinctBy { it.address }

    val hour: Int get() = (LocalTime.now().hour + prefs.getInt("sky_ahead", 0)).mod(24)

    /** Another sky than that of the clock is shown. */
    val otherSky get() = prefs.getInt("sky_ahead", 0) != 0

    val online get() = reachable && board.online

    /** Goes up with every change, for the window. */
    val changed = MutableStateFlow(0)

    /** The widget rests while the window shows the same. */
    private suspend fun redraw() {
        changed.update { it + 1 }
        if (!Windows.open.containsKey(Kind.ORCA)) OrcaGlanceWidget().refreshAll(App.instance)
    }

    // ---------------------------------------------------------------- following
    private var following: Job? = null
    private val wanted get() = key.isNotEmpty() && (Windows.open.containsKey(Kind.ORCA) || OrcaService.placed(App.instance))

    /**
     * Shows changes made in Orca within seconds, in the window and the widget alike. There is one request open that the
     * VM only answers when something has changed, so this sleeps nearly all the time; with the screen off it asks nothing.
     */
    fun follow(): Job = following?.takeIf { it.isActive } ?: App.scope.launch {
        var pause = 0L
        var drawn = hour
        DragPermit.askIfMissing()
        while (wanted) {
            App.tick(pause)
            pause = if (sync(wait = true)) 0 else min(60_000, pause * 2 + 5_000)
            if (reachable) DragPermit.askIfMissing()
            if (hour != drawn) { // a new sky
                drawn = hour
                redraw()
            }
        }
    }.also { following = it }

    // ---------------------------------------------------------------- reading
    /** Reads the board, with [wait] only once it differs from the known one. False if the VM didn't answer. */
    suspend fun sync(wait: Boolean = false): Boolean = withContext(Dispatchers.IO) {
        if (key.isEmpty()) return@withContext false
        val before = board.rev to reachable
        try {
            val new = OrcaClient(key).board(if (wait && reachable) board.rev else "")
            reachable = true
            if (new.rev != board.rev) take(new)
            if (queue.isNotEmpty()) deliver()
        } catch (e: IOException) {
            reachable = false
        } catch (e: OrcaClient.Refused) {
            reachable = false
            if (e.code == 403) key = ""
        }
        if (board.rev to reachable != before) redraw()
        reachable
    }

    private fun take(new: OrcaBoard) {
        board = new
        prefs.edit().putString("board", new.source).apply()
    }

    // ---------------------------------------------------------------- messages
    suspend fun show(new: Notice) {
        notice = new
        redraw()
        App.scope.launch {
            delay(NOTICE_MS)
            if (notice === new) {
                notice = null
                redraw()
            }
        }
    }

    fun message(window: Boolean = false): Notice {
        notice?.let { return it }
        val idle = if (window) "폴더나 링크를 놓으세요" else "위로 끌어다 놓으세요"
        val names = waiting.firstOrNull()?.let { it.name + if (waiting.size > 1) " 외 ${waiting.size - 1}개" else "" }
        return when {
            key.isEmpty() -> Notice("VM과 연결해 주세요", "tools/orca-board 설명을 보세요")
            !reachable -> Notice("Linux VM이 꺼져 있어요", if (names != null) "켜지면 자동으로 넣을게요" else "켜지면 이어서 보여 줄게요", "Orca 켜기", Notice.START)
            names != null && board.online -> Notice("할 일에 넣는 중이에요", names)
            names != null -> Notice("Orca가 꺼져 있어요", "켜지면 자동으로 넣을게요", "Orca 켜기", Notice.START)
            !board.online -> Notice(idle, "Orca가 꺼져 있어도 담아 둘게요", "Orca 켜기", Notice.START)
            else -> Notice(idle, if (window) "탭과 앱도 끌어다 놓을 수 있어요" else "링크·탭·앱·폴더를 할 일로")
        }
    }

    // ---------------------------------------------------------------- changes
    /** Runs one change after the other, and shows [failed] when it doesn't work. */
    private suspend fun change(path: String, body: JSONObject, failed: String): JSONObject? = withContext(Dispatchers.IO) {
        val card = body.optString("key")
        leaving = leaving + card
        redraw()
        val result = changes.withLock {
            try {
                OrcaClient(key).post(path, body).also { take(OrcaClient(key).board()) }
            } catch (e: IOException) {
                reachable = false
                null
            } catch (e: OrcaClient.Refused) {
                when {
                    e.code == 503 -> show(Notice("Orca가 꺼져 있어요", "켜진 뒤에 다시 눌러 주세요", "Orca 켜기", Notice.START))
                    e.reason == "in use" -> show(Notice(failed, "지금 쓰고 있는 카드예요", alert = true))
                    else -> show(Notice(failed, "Orca가 요청을 받지 않았어요", alert = true))
                }
                null
            }
        }
        leaving = leaving - card
        redraw()
        result
    }

    suspend fun move(key: String, column: String) {
        val to = OrcaBoard.COLUMNS.getValue(column).second
        val done = change("/move", JSONObject().put("key", key).put("column", column), "$to 옮기지 못했어요") ?: return
        val undo = JSONObject().put("key", key).put("column", done.getString("before"))
        show(Notice("$to 옮겼어요", done.getString("name"), "되돌리기", "/move", undo.toString(), card = key))
    }

    suspend fun toggleDone(key: String) {
        val card = board.cards.find { it.key == key } ?: return
        if (key !in leaving) move(key, if (card.column == DONE) TODO else DONE)
    }

    suspend fun remove(card: OrcaCard) {
        change("/remove", JSONObject().put("key", card.key), "Orca에서 빼지 못했어요") ?: return
        show(Notice("Orca에서 뺐어요", "원본은 그대로 있어요"))
    }

    /** The button of the message: takes the last change back, or tries again to add what failed. */
    suspend fun undo(path: String, body: String) {
        notice = null
        if (path == ADD) return add(OrcaItem.parse(JSONObject(body)))
        val name = change(path, JSONObject(body), "되돌리지 못했어요")?.optString("name") ?: return
        show(Notice("되돌렸어요", name))
    }

    suspend fun open(key: String) {
        change("/open", JSONObject().put("key", key), "열지 못했어요")
    }

    suspend fun cancel(address: String) {
        queue = queue.filter { it.address != address }
        change("/cancel", JSONObject().put("address", address), "빼지 못했어요")
    }

    suspend fun add(item: OrcaItem) = withContext(Dispatchers.IO) {
        queue = (queue + item).distinctBy { it.address }
        redraw()
        if (key.isNotEmpty()) deliver()
        redraw()
    }

    /** Hands the queue over to the VM, which keeps the items until Orca runs. */
    private suspend fun deliver() = changes.withLock {
        for (item in queue) {
            val done = try {
                OrcaClient(key).post(ADD, item.toJson())
            } catch (e: IOException) {
                reachable = false
                return@withLock
            } catch (e: OrcaClient.Refused) {
                if (e.code != 400) return@withLock
                JSONObject().put("error", "bad")
            }
            queue = queue - item
            announce(done, item)
        }
        runCatching { take(OrcaClient(key).board()) }
    }

    private suspend fun announce(done: JSONObject, item: OrcaItem) {
        val name = done.optString("name").ifEmpty { item.address }
        val card = done.optString("key")
        val body = JSONObject().put("key", card)
        val before = if (done.isNull("before")) null else done.getString("before")
        val column = done.optString("column")
        when {
            done.has("waiting") -> Unit // the idle message says so
            done.optString("error") == "missing" ->
                show(Notice("Linux VM에서 안 보이는 항목이에요", "터미널 앱에서 VM과 공유한 폴더만 넣을 수 있어요", alert = true))
            done.has("error") -> show(Notice("할 일에 넣지 못했어요", name, "다시 시도", ADD, item.toJson().toString(), alert = true))
            before == null -> show(Notice("할 일에 넣었어요", name, "되돌리기", "/remove", body.toString(), card = card))
            before != column -> show(Notice("할 일에 넣었어요", name, "되돌리기", "/move", body.put("column", before).toString(), card = card))
            column == TODO -> show(Notice("이미 할 일에 있어요", name, card = card))
            else -> show(
                Notice("이미 ${OrcaBoard.COLUMNS.getValue(column).first}이에요", name, "할 일로 옮기기", "/move", body.put("column", TODO).toString(), card = card),
            )
        }
    }

    // ---------------------------------------------------------------- looks
    suspend fun toggleFold(column: String) {
        folded = if (column in folded) folded - column else folded + column
        redraw()
    }

    suspend fun nextSky() {
        prefs.edit().putInt("sky_ahead", (OrcaSky.nextScene(hour) - LocalTime.now().hour).mod(24)).apply()
        redraw()
    }

    suspend fun realSky() {
        prefs.edit().remove("sky_ahead").apply()
        redraw()
    }
}
