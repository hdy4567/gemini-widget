package com.hdy4567.geminiwidget.widget.orca

import android.annotation.SuppressLint
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.graphics.Bitmap
import android.os.Bundle
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.ColorFilter
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.LocalSize
import androidx.glance.action.Action
import androidx.glance.action.ActionParameters
import androidx.glance.action.actionParametersOf
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.compose
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.lazy.LazyColumn
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.ContentScale
import androidx.glance.layout.Row
import androidx.glance.layout.RowScope
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxHeight
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.size
import androidx.glance.layout.width
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.orca.Ai
import com.hdy4567.geminiwidget.core.orca.Look
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.OrcaLine
import com.hdy4567.geminiwidget.core.orca.OrcaList
import com.hdy4567.geminiwidget.core.orca.OrcaScene
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import com.hdy4567.geminiwidget.orca.Notice
import com.hdy4567.geminiwidget.orca.DragPermit
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.orca.OrcaActionActivity
import com.hdy4567.geminiwidget.orca.OrcaIcons
import com.hdy4567.geminiwidget.orca.OrcaService
import com.hdy4567.geminiwidget.orca.iconOf
import com.hdy4567.geminiwidget.widget.CardSize
import com.hdy4567.geminiwidget.widget.OpenAsWindow
import com.hdy4567.geminiwidget.widget.OpenWindowActivity
import com.hdy4567.geminiwidget.widget.sizeNow
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.Windows
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.CoroutineContext

class OrcaWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = OrcaGlanceWidget()

    /** When it is placed, after a restart and every 30 minutes. */
    @SuppressLint("MissingSuperCall") // it would draw with a job, see [OrcaWidget]
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        OrcaService.start(context)
        App.scope.launch {
            Orca.redraw()
            Orca.sync()
        }
    }

    override fun onAppWidgetOptionsChanged(context: Context, manager: AppWidgetManager, id: Int, options: Bundle) {
        super.onAppWidgetOptionsChanged(context, manager, id, options)
        App.scope.launch { // it has another size
            Orca.redraw()
            DragPermit.look()
        }
    }

    override fun onDisabled(context: Context) {
        super.onDisabled(context)
        OrcaService.stop(context)
    }
}

/** Everything a tap does without leaving the home screen. */
class OrcaTap : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        OrcaService.start(context)
        val key = parameters[KEY].orEmpty()
        when (parameters[WHAT]) {
            "done" -> Orca.toggleDone(key)
            "fold" -> Orca.toggleFold(key)
            "sky" -> Orca.nextSky()
            "undo" -> Orca.undo(key, parameters[BODY].orEmpty())
        }
    }

    companion object {
        private val WHAT = ActionParameters.Key<String>("what")
        private val KEY = ActionParameters.Key<String>("key")
        private val BODY = ActionParameters.Key<String>("body")

        fun action(what: String, key: String = "", body: String = ""): Action =
            actionRunCallback<OrcaTap>(actionParametersOf(WHAT to what, KEY to key, BODY to body))
    }
}

/** Orca's board below the water, one message above it: widgets/orca_render.py with its measures (1 px = 1 dp). */
class OrcaGlanceWidget(private val size: DpSize? = null) : GlanceAppWidget() {
    override val sizeMode = SizeMode.Single // one picture for the way the screen is held, not a second one for the other

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        provideContent { OrcaWidgetContent(size ?: LocalSize.current) }
    }
}

internal const val MAX_BOTS = 3
internal val ROW_TEXT = Color(0xFFF0F4F5)
internal val ROW_SOFT = Color(0xFFBCD1DC)
internal val PANEL = Color(0xFF0E2230)
internal val ROBOTS = listOf(Color(0xFFF0BE78), Color(0xFF96CDEB), Color(0xFFBED78C), Color(0xFFE1AACD))
internal val DOTS = mapOf("working" to Color(0xFF7ACDF5), "answered" to Color(0xFF8CE2A0), "failed" to Color(0xFFFF8C7A))

internal fun rgb(value: Int) = Color(0xFF000000 or value.toLong())

/** Number that Glance gives the view of the list; it has no way to ask for it. OrcaWidgetTest checks it. */
internal const val LIST_ID = 6

/**
 * Draws the widget and hands it to the launcher itself. Glance's own update() starts a job each time and holds it for
 * 45 seconds. Android stops an app's jobs after 20 minutes in an hour, and on a busy board a tap then changed nothing
 * that could be seen. Glance can't scroll either, Android can.
 */
object OrcaWidget {
    private val drawing = Mutex()
    private val due = AtomicBoolean()

    suspend fun draw(context: Context) {
        due.set(true)
        drawing.withLock {
            if (!due.getAndSet(false)) return // the one before has already drawn the same
            val manager = AppWidgetManager.getInstance(context)
            val ids = manager.getAppWidgetIds(ComponentName(context, OrcaWidgetReceiver::class.java))
            val reveal = if (ids.isEmpty()) null else Orca.takeReveal()
            for (id in ids) manager.updateAppWidget(id, views(context, sizeNow(context, id), reveal) ?: continue)
        }
    }

    /** The sea and the sky. They only change with the hour and the number of bots, so the last picture mostly still fits. */
    @Synchronized
    internal fun scene(card: CardSize): Bitmap {
        val of = listOf(card.width, card.height, card.scale, Orca.hour, minOf(Orca.board.bots.size, MAX_BOTS), Orca.online)
        last?.let { (what, picture) -> if (what == of) return picture }
        return OrcaScene.draw(card.width, card.height, card.scale, Orca.hour, of[4] as Int, Orca.online).also { last = of to it }
    }

    private var last: Pair<List<Any>, Bitmap>? = null

    /**
     * On the main thread, as Glance does it itself, and without the number of the widget: Glance allows one drawing
     * per number at a time and crashes the app on the second. Null if it got stuck, so that the next one can go on.
     */
    internal suspend fun views(context: Context, size: DpSize?, reveal: String?, on: CoroutineContext = Dispatchers.Main): RemoteViews? = withContext(on) {
        if (size != null) withContext(Dispatchers.Default) { scene(CardSize.of(context, size)) } // the slow part, not on this thread
        val views = withTimeoutOrNull(5_000) { OrcaGlanceWidget(size).compose(context) } ?: return@withContext null
        val line = if (reveal == null || size == null) -1 else listIn(CardSize.of(context, size)).lineToShow(reveal)
        if (line >= 0) views.setScrollPosition(LIST_ID, line)
        views
    }
}

private fun listIn(card: CardSize) =
    OrcaList(card.width, card.height, minOf(Orca.board.bots.size, MAX_BOTS), OrcaList.lines(Orca.board, Orca.waiting, Orca.folded, Orca.leaving))

@Composable
private fun OrcaWidgetContent(size: DpSize) {
    val context = LocalContext.current
    val card = CardSize.of(context, size)
    if (Windows.open.containsKey(Kind.ORCA)) return OpenAsWindow(Kind.ORCA)
    val board = Orca.board
    val message = Orca.message()
    val look = OrcaSky.look(Orca.hour)
    val bots = minOf(board.bots.size, MAX_BOTS)
    val list = listIn(card)
    val lines = list.lines
    val rowHeight = list.rowHeight

    Box(GlanceModifier.fillMaxSize().cornerRadius(20.dp)) {
        Image(
            ImageProvider(OrcaWidget.scene(card)),
            contentDescription = null, contentScale = ContentScale.FillBounds, modifier = GlanceModifier.fillMaxSize(),
        )
        // The list comes before all that comes and goes, so that it always has the same [LIST_ID].
        Column(GlanceModifier.fillMaxSize()) {
            Spacer(GlanceModifier.height(list.top.dp))
            LazyColumn(GlanceModifier.fillMaxWidth().defaultWeight()) {
                items(lines.size) { i ->
                    when (val line = lines[i]) {
                        is OrcaLine.Head -> Head(line)
                        is OrcaLine.Waiting -> WaitingRow(line.item, rowHeight)
                        is OrcaLine.Card -> CardRow(line.card, rowHeight, lit = line.card.key in message.cards, robot = board.bots.indexOfFirst { it.name == line.card.bot })
                    }
                }
            }
            Spacer(GlanceModifier.height(8.dp))
        }
        Column(GlanceModifier.fillMaxWidth().height(list.top.dp)) {
            Message(message, look, (card.width - 136).dp)
            if (bots > 0) Bots(board, (card.width - 134).dp)
        }
        Column(GlanceModifier.fillMaxSize().padding(top = 10.dp, end = 12.dp), horizontalAlignment = Alignment.End) {
            Row(GlanceModifier.height(24.dp).background(ImageProvider(R.drawable.orca_controls))) {
                Control(R.drawable.orca_add, "할 일에 넣기", actionStartActivity(OrcaActionActivity.intent(context, OrcaActionActivity.ADD)))
                Control(R.drawable.orca_next, "다음 하늘", OrcaTap.action("sky"))
            }
            // The orca: opens the window, onto which links can be dropped.
            Box(GlanceModifier.width(112.dp).height((list.top - 40).dp).clickable(actionStartActivity(OpenWindowActivity.intent(context, Kind.ORCA)))) {
                Image(ImageProvider(R.drawable.orca_nothing), "창으로 열기", GlanceModifier.fillMaxSize())
            }
        }
    }
}

@Composable
private fun Control(icon: Int, about: String, action: Action) =
    Box(GlanceModifier.width(28.dp).fillMaxHeight().clickable(action), contentAlignment = Alignment.Center) {
        Image(ImageProvider(icon), about, GlanceModifier.size(12.dp), colorFilter = ColorFilter.tint(ColorProvider(Color(0xFFB0BEC8))))
    }

@Composable
private fun Message(message: Notice, look: Look, width: Dp) {
    val ink = rgb(if (message.alert) look.alert else look.ink)
    val soft = rgb(if (message.alert) look.alert else look.inkSoft)
    Column(GlanceModifier.width(width + 16.dp).height(91.dp).padding(start = 16.dp, top = 9.dp)) {
        Line(18.dp) { Label("Orca 브릿지", rgb(look.inkSoft), 9f, bold = true) }
        Line(20.dp) { Label(message.title, ink, 13f, bold = true) }
        Line(16.dp) { Label(message.detail, soft, 9.5f) }
        if (message.action.isNotEmpty()) {
            val action = if (message.path == Notice.START) {
                actionStartActivity(OrcaActionActivity.intent(LocalContext.current, OrcaActionActivity.START))
            } else {
                OrcaTap.action("undo", message.path, message.body)
            }
            Spacer(GlanceModifier.height(3.dp))
            Box(
                GlanceModifier.height(20.dp).padding(horizontal = 9.dp).clickable(action)
                    .background(ImageProvider(if (look.dark) R.drawable.orca_button_light else R.drawable.orca_button_dark)),
                contentAlignment = Alignment.Center,
            ) { Label(message.action, if (look.dark) PANEL else Color(0xFFF7F5F1), 9.5f, bold = true) }
        }
    }
}

/** The bots that fit, the most urgent first. With more of them the last line only counts the rest. */
@Composable
private fun Bots(board: OrcaBoard, width: Dp) {
    val sorted = board.bots.sortedBy { it.ai.urgency }
    val shown = if (sorted.size <= MAX_BOTS) sorted else sorted.take(MAX_BOTS - 1)
    Column(GlanceModifier.width(width + 10.dp).padding(start = 10.dp)) {
        for (bot in shown) {
            BotLine(OrcaActionActivity.intent(LocalContext.current, OrcaActionActivity.OPEN, bot.key)) {
                Image(ImageProvider(R.drawable.orca_robot), null, GlanceModifier.size(18.dp), colorFilter = tint(ROBOTS[board.bots.indexOf(bot) % ROBOTS.size]))
                Spacer(GlanceModifier.width(6.dp))
                Label(bot.name, ROW_TEXT, 10f, bold = true, modifier = GlanceModifier.defaultWeight())
                if (Orca.online) Tag(bot.ai, idle = "쉬는 중")
            }
        }
        if (sorted.size > shown.size) {
            BotLine(OrcaActionActivity.intent(LocalContext.current, OrcaActionActivity.START)) { Label("외 ${sorted.size - shown.size}개", ROW_TEXT, 10f) }
        }
    }
}

@Composable
private fun BotLine(open: android.content.Intent, content: @Composable RowScope.() -> Unit) =
    Box(GlanceModifier.fillMaxWidth().height((OrcaScene.BOT_H + OrcaScene.BOT_GAP).dp)) {
        Row(
            GlanceModifier.fillMaxWidth().height(OrcaScene.BOT_H.dp).background(ImageProvider(R.drawable.orca_bot))
                .padding(horizontal = 8.dp).clickable(actionStartActivity(open)),
            verticalAlignment = Alignment.CenterVertically, content = content,
        )
    }

@Composable
private fun Head(head: OrcaLine.Head) = Row(
    GlanceModifier.fillMaxWidth().height(OrcaList.HEAD_H.dp).padding(start = 16.dp).clickable(OrcaTap.action("fold", head.column)),
    verticalAlignment = Alignment.CenterVertically,
) {
    Label(OrcaBoard.COLUMNS.getValue(head.column).first, ROW_TEXT, 9.5f, bold = true)
    Spacer(GlanceModifier.width(6.dp))
    if (head.count > 0 || Orca.online) Label("${head.count}", ROW_TEXT, 9.5f) // while Orca is closed: unknown, not 0
    Spacer(GlanceModifier.width(5.dp))
    if (head.count > 0) Image(ImageProvider(if (head.folded) R.drawable.orca_right else R.drawable.orca_down), null, GlanceModifier.size(9.dp))
}

@Composable
private fun CardRow(card: OrcaCard, height: Int, lit: Boolean, robot: Int) {
    val context = LocalContext.current
    val open = actionStartActivity(OrcaActionActivity.intent(context, OrcaActionActivity.OPEN, card.key))
    val menu = actionStartActivity(OrcaActionActivity.intent(context, OrcaActionActivity.MENU, card.key))
    ListRow(height, lit) {
        Icon(picture(card.address, card.file), height, menu, robot)
        Names(card.name, card.shortAddress.takeIf { height == OrcaList.ROW_H }, open)
        if (Orca.online) Tag(card.ai)
        Box(GlanceModifier.width(32.dp).fillMaxHeight().clickable(OrcaTap.action("done", card.key)), contentAlignment = Alignment.Center) {
            Image(ImageProvider(CIRCLES.getValue(OrcaBoard.COLUMNS.getValue(card.column).third)), "완료로 옮기기", GlanceModifier.size(18.dp))
        }
    }
}

private val CIRCLES = mapOf(0 to R.drawable.orca_circle_0, 50 to R.drawable.orca_circle_50, 75 to R.drawable.orca_circle_75, 100 to R.drawable.orca_circle_100)

@Composable
private fun WaitingRow(item: OrcaItem, height: Int) {
    val menu = actionStartActivity(OrcaActionActivity.intent(LocalContext.current, OrcaActionActivity.WAITING, item.address))
    val note = if (Orca.online) "넣는 중이에요" else "Orca가 켜지면 넣을게요"
    ListRow(height, lit = false) {
        Icon(picture(item.address, item.file), height, menu)
        Names(item.name.ifEmpty { item.address }, note.takeIf { height == OrcaList.ROW_H }, menu)
        if (height != OrcaList.ROW_H) Label(note, ROW_SOFT, 9f)
        Spacer(GlanceModifier.width(10.dp))
    }
}

@Composable
private fun ListRow(height: Int, lit: Boolean, content: @Composable RowScope.() -> Unit) =
    Box(GlanceModifier.fillMaxWidth().height(height.dp).padding(start = 10.dp, end = 10.dp, bottom = if (height == OrcaList.ROW_H) 4.dp else 3.dp)) {
        Row(
            GlanceModifier.fillMaxSize().background(ImageProvider(if (lit) R.drawable.orca_row_lit else R.drawable.orca_row)),
            verticalAlignment = Alignment.CenterVertically, content = content,
        )
    }

private fun picture(address: String, file: Boolean) = OrcaIcons.of(address, file)?.let(::ImageProvider) ?: ImageProvider(iconOf(address, file))

/** Opens the menu that the original has on the right mouse button. */
@Composable
private fun Icon(icon: ImageProvider, height: Int, menu: Action, robot: Int = -1) {
    val edge = if (height == OrcaList.ROW_H) 22.dp else 16.dp
    Box(GlanceModifier.width(edge + 17.dp).fillMaxHeight().clickable(menu), contentAlignment = Alignment.Center) {
        Box(GlanceModifier.size(edge + 2.dp), contentAlignment = Alignment.BottomEnd) {
            Box(GlanceModifier.fillMaxSize(), contentAlignment = Alignment.Center) { Image(icon, "메뉴", GlanceModifier.size(edge)) }
            if (robot >= 0) Image(ImageProvider(R.drawable.orca_robot), null, GlanceModifier.size(edge * 0.64f), colorFilter = tint(ROBOTS[robot % ROBOTS.size]))
        }
    }
}

/** A name like "project · workspace" has its second part in a quieter font. */
@Composable
private fun RowScope.Names(name: String, address: String?, open: Action) {
    val (main, more) = name.split(" · ", limit = 2).let { it[0] to it.getOrNull(1) }
    Column(GlanceModifier.defaultWeight().fillMaxHeight().clickable(open), verticalAlignment = Alignment.CenterVertically) {
        Row {
            Label(main, ROW_TEXT, 10.5f, bold = true)
            if (more != null) Label(" · $more", ROW_SOFT, 10.5f)
        }
        if (address != null) Label(address, ROW_SOFT, 9f)
    }
}

/** What the agents are up to. Only the one that waits for the user stands out. */
@Composable
private fun Tag(ai: Ai, idle: String = "") {
    Spacer(GlanceModifier.width(6.dp))
    if (ai.state == "asking") {
        Box(GlanceModifier.height(16.dp).padding(horizontal = 6.dp).background(ImageProvider(R.drawable.orca_call)), contentAlignment = Alignment.Center) {
            Label(ai.label, PANEL, 8.5f, bold = true)
        }
        return
    }
    val dot = DOTS[ai.state] ?: return Label(idle, ROW_SOFT, 8.5f)
    Image(ImageProvider(R.drawable.orca_dot), null, GlanceModifier.size(6.dp), colorFilter = tint(dot))
    Spacer(GlanceModifier.width(4.dp))
    Label(ai.label, ROW_TEXT, 8.5f)
}

private fun tint(color: Color) = ColorFilter.tint(ColorProvider(color))

@Composable
private fun Line(height: Dp, content: @Composable () -> Unit) =
    Box(GlanceModifier.fillMaxWidth().height(height), contentAlignment = Alignment.CenterStart, content = content)

@Composable
private fun Label(text: String, color: Color, size: Float, bold: Boolean = false, modifier: GlanceModifier = GlanceModifier) = Text(
    text, modifier, maxLines = 1,
    style = TextStyle(color = ColorProvider(color), fontSize = size.sp, fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal),
)
