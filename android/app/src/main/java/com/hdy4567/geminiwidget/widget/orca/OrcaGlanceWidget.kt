package com.hdy4567.geminiwidget.widget.orca

import android.appwidget.AppWidgetManager
import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.Preferences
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
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.lazy.LazyColumn
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.currentState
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
import com.hdy4567.geminiwidget.core.orca.OrcaScene
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import com.hdy4567.geminiwidget.core.orca.TODO
import com.hdy4567.geminiwidget.orca.Notice
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.orca.OrcaActionActivity
import com.hdy4567.geminiwidget.orca.OrcaService
import com.hdy4567.geminiwidget.widget.CardSize
import com.hdy4567.geminiwidget.widget.REVISION
import kotlinx.coroutines.launch

class OrcaWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = OrcaGlanceWidget()

    /** When it is placed, after a restart and every 30 minutes. */
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        super.onUpdate(context, manager, ids)
        OrcaService.start(context)
        App.scope.launch { Orca.sync() }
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
class OrcaGlanceWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        provideContent { OrcaWidgetContent() }
    }
}

private const val MAX_BOTS = 3
private const val HEAD_H = 18
private const val ROW_H = 41
private val SLIM_H = 23..28
private val ROW_TEXT = Color(0xFFF0F4F5)
private val ROW_SOFT = Color(0xFFBCD1DC)
private val PANEL = Color(0xFF0E2230)
private val ROBOTS = listOf(Color(0xFFF0BE78), Color(0xFF96CDEB), Color(0xFFBED78C), Color(0xFFE1AACD))
private val DOTS = mapOf("working" to Color(0xFF7ACDF5), "answered" to Color(0xFF8CE2A0), "failed" to Color(0xFFFF8C7A))

private fun rgb(value: Int) = Color(0xFF000000 or value.toLong())

private sealed interface Line {
    class Head(val column: String, val count: Int, val folded: Boolean) : Line
    class Waiting(val item: OrcaItem) : Line
    class Card(val card: OrcaCard) : Line
}

/** The list from top to bottom. Little ever is in review, so that heading is only there when needed. */
private fun lines(board: OrcaBoard, waiting: List<OrcaItem>, folded: Set<String>, leaving: Set<String>) = buildList {
    for (column in OrcaBoard.COLUMNS.keys) {
        val rows = (if (column == TODO) waiting.reversed().map(Line::Waiting) else emptyList()) +
            board.cards.filter { it.column == column && it.key !in leaving }.map(Line::Card)
        if (rows.isEmpty() && column == "in-review") continue
        add(Line.Head(column, rows.size, column in folded))
        if (column !in folded) addAll(rows)
    }
}

@Composable
private fun OrcaWidgetContent() {
    val context = LocalContext.current
    currentState<Preferences>()[REVISION] // read everything below again on every refresh
    val card = CardSize.of(context, LocalSize.current)
    val board = Orca.board
    val message = Orca.message()
    val look = OrcaSky.look(Orca.hour)
    val bots = minOf(board.bots.size, MAX_BOTS)
    val top = OrcaScene.LIST_TOP + OrcaScene.lift(bots)
    val lines = lines(board, Orca.waiting, Orca.folded, Orca.leaving)

    // Rows show name and address if all of them fit that way, otherwise only the name.
    val heads = lines.count { it is Line.Head }
    val room = maxOf(0, card.height - top - 8 - HEAD_H * heads)
    val rows = lines.size - heads
    val rowHeight = if (rows * ROW_H <= room) ROW_H else (room / rows).coerceIn(SLIM_H)

    Box(GlanceModifier.fillMaxSize().cornerRadius(20.dp)) {
        Image(
            ImageProvider(OrcaScene.draw(card.width, card.height, card.scale, Orca.hour, bots, Orca.online)),
            contentDescription = null, contentScale = ContentScale.FillBounds, modifier = GlanceModifier.fillMaxSize(),
        )
        Column(GlanceModifier.fillMaxSize()) {
            Column(GlanceModifier.fillMaxWidth().height(top.dp)) {
                Message(message, look, (card.width - 136).dp)
                if (bots > 0) Bots(board, (card.width - 134).dp)
            }
            LazyColumn(GlanceModifier.fillMaxWidth().defaultWeight()) {
                items(lines.size) { i ->
                    when (val line = lines[i]) {
                        is Line.Head -> Head(line)
                        is Line.Waiting -> WaitingRow(line.item, rowHeight)
                        is Line.Card -> CardRow(line.card, rowHeight, lit = line.card.key == message.card, robot = board.bots.indexOfFirst { it.name == line.card.bot })
                    }
                }
            }
            Spacer(GlanceModifier.height(8.dp))
        }
        Box(GlanceModifier.fillMaxSize().padding(top = 10.dp, end = 12.dp), contentAlignment = Alignment.TopEnd) {
            Row(GlanceModifier.height(24.dp).background(ImageProvider(R.drawable.orca_controls))) {
                Control(R.drawable.orca_add, "복사한 주소를 할 일로", actionStartActivity(OrcaActionActivity.intent(context, OrcaActionActivity.PASTE)))
                Control(R.drawable.orca_next, "다음 하늘", OrcaTap.action("sky"))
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
private fun Head(head: Line.Head) = Row(
    GlanceModifier.fillMaxWidth().height(HEAD_H.dp).padding(start = 16.dp).clickable(OrcaTap.action("fold", head.column)),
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
        Icon(if (card.isWeb) R.drawable.orca_web else R.drawable.orca_folder, height, menu, robot)
        Names(card.name, card.shortAddress.takeIf { height == ROW_H }, open)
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
        Icon(R.drawable.orca_web, height, menu)
        Names(item.name.ifEmpty { item.address }, note.takeIf { height == ROW_H }, menu)
        if (height != ROW_H) Label(note, ROW_SOFT, 9f)
        Spacer(GlanceModifier.width(10.dp))
    }
}

@Composable
private fun ListRow(height: Int, lit: Boolean, content: @Composable RowScope.() -> Unit) =
    Box(GlanceModifier.fillMaxWidth().height(height.dp).padding(start = 10.dp, end = 10.dp, bottom = if (height == ROW_H) 4.dp else 3.dp)) {
        Row(
            GlanceModifier.fillMaxSize().background(ImageProvider(if (lit) R.drawable.orca_row_lit else R.drawable.orca_row)),
            verticalAlignment = Alignment.CenterVertically, content = content,
        )
    }

/** Opens the menu that the original has on the right mouse button. */
@Composable
private fun Icon(icon: Int, height: Int, menu: Action, robot: Int = -1) {
    val edge = if (height == ROW_H) 22.dp else 16.dp
    Box(GlanceModifier.width(edge + 17.dp).fillMaxHeight().clickable(menu), contentAlignment = Alignment.Center) {
        Box(GlanceModifier.size(edge + 2.dp), contentAlignment = Alignment.BottomEnd) {
            Box(GlanceModifier.fillMaxSize(), contentAlignment = Alignment.Center) { Image(ImageProvider(icon), "메뉴", GlanceModifier.size(edge)) }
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
