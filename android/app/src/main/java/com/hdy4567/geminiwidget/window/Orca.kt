package com.hdy4567.geminiwidget.window

import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.provider.DocumentsContract.Document.MIME_TYPE_DIR
import android.view.MotionEvent
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.draganddrop.dragAndDropTarget
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsHoveredAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.draganddrop.DragAndDropEvent
import androidx.compose.ui.draganddrop.DragAndDropTarget
import androidx.compose.ui.draganddrop.toAndroidDragEvent
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.PointerIcon
import androidx.compose.ui.input.pointer.PointerType
import androidx.compose.ui.input.pointer.pointerHoverIcon
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.pointerInteropFilter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.orca.Ai
import com.hdy4567.geminiwidget.core.orca.DONE
import com.hdy4567.geminiwidget.core.orca.Look
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaBot
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.OrcaLine
import com.hdy4567.geminiwidget.core.orca.OrcaList
import com.hdy4567.geminiwidget.core.orca.OrcaMotion
import com.hdy4567.geminiwidget.core.orca.OrcaScene
import com.hdy4567.geminiwidget.core.orca.OrcaSky
import com.hdy4567.geminiwidget.core.orca.TODO
import com.hdy4567.geminiwidget.orca.Notice
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.orca.OrcaActionActivity
import com.hdy4567.geminiwidget.orca.OrcaPicker
import com.hdy4567.geminiwidget.orca.Pick
import com.hdy4567.geminiwidget.orca.OrcaIcons
import com.hdy4567.geminiwidget.orca.iconOf
import com.hdy4567.geminiwidget.orca.installedApps
import com.hdy4567.geminiwidget.orca.openAddress
import com.hdy4567.geminiwidget.orca.pathOf
import com.hdy4567.geminiwidget.widget.Widgets
import com.hdy4567.geminiwidget.widget.orca.DOTS
import com.hdy4567.geminiwidget.widget.orca.MAX_BOTS
import com.hdy4567.geminiwidget.widget.orca.PANEL
import com.hdy4567.geminiwidget.widget.orca.ROBOTS
import com.hdy4567.geminiwidget.widget.orca.ROW_SOFT
import com.hdy4567.geminiwidget.widget.orca.ROW_TEXT
import com.hdy4567.geminiwidget.widget.orca.rgb
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.roundToInt
import kotlin.math.sin

private const val BOT_TOP = 91
private const val FRAME_MS = 33L
private val CALL = Color(0xFFFFCD6E)
private val GLOW = Color(0xFFF3D0BD)
private val BUBBLES = listOf(0.8f to 1f, -1.2f to 0.7f, 0.2f to 1.5f, -0.7f to 0.8f, 1.2f to 1.2f, -0.3f to 0.7f)

/**
 * What moves in the window and why, after _animate() of widgets/orca_widget.py. Times are in seconds. Unlike there the
 * water stays calm when the pointer comes: that would take 0.7 s of CPU time each time (measured on the Googlebook).
 */
class OrcaScenery {
    val motion = OrcaMotion()

    /** Read while drawing only: a new frame repaints the scene, it doesn't lay out anything. */
    var frame by mutableIntStateOf(0)
        private set

    /** Goes up when something starts to move. */
    var wakes by mutableIntStateOf(0)
        private set
    val glow = mutableMapOf<String, Float>()

    /** A drag is over the window. */
    var held = false
    var gaze = 0f
    private var droppedAt = -99f
    private var splashAt = -99f
    private var nodAt = -99f
    private var shakeAt = -99f
    private var last = 0f
    private val now get() = (System.nanoTime() - START) / 1e9f

    fun wake() { wakes++ }
    fun arrive() { held = true; splashAt = now; wake() }
    fun leave() { held = false; wake() }
    fun drop() { held = false; droppedAt = now; splashAt = now; nodAt = now; wake() }
    fun shake() { shakeAt = now; wake() }
    fun light(key: String) { glow[key] = now; wake() }

    /** For drawing only. A row that doesn't glow isn't painted again with every frame. */
    fun glowOf(key: String): Float {
        wakes
        val since = glow[key] ?: return 0f
        frame
        return (1 - (now - since) / 2.5f).coerceIn(0f, 1f)
    }

    suspend fun run(online: () -> Boolean, waiting: () -> Boolean) {
        last = now
        while (true) {
            withFrameNanos { }
            val moving = step(online(), waiting())
            frame++
            if (!moving) return
            delay(FRAME_MS - 8) // with the wait for the next frame about 30 a second, as the original
        }
    }

    private fun step(online: Boolean, waiting: Boolean): Boolean {
        val t = now
        val dt = (t - last).coerceIn(0f, 0.1f)
        last = t
        val m = motion
        // The orca looks at what is held above it, then keeps an eye on it until it is in the list below.
        val watching = held || online && waiting && t - droppedAt < 12 || t - droppedAt < 1.2f
        val spy = if (watching && online) 1f else 0f
        glow.values.removeAll { t - it >= 2.5f }
        val splashing = t - splashAt < 0.9f
        val swell = if (watching || splashing) 1f else 0f
        val shaking = (t - shakeAt) / 0.6f
        val lean = if (shaking < 1) sin(shaking * 19) * (1 - shaking) * 0.8f else if (watching) gaze else 0f
        m.spy += (spy - m.spy) * (1 - exp(-dt * 9))
        m.swell += (swell - m.swell) * (1 - exp(-dt * 3))
        m.lean += (lean - m.lean) * (1 - exp(-dt * if (shaking < 1) 30 else 8))
        m.phase = (m.phase + dt * (1 + 2.6f * m.swell)) % (20 * PI.toFloat()) // whole periods of both waves
        val nod = (t - nodAt) / 0.3f
        m.nod = if (nod < 1) 7 * sin(PI.toFloat() * nod) else 0f
        m.splash = if (splashing && online) (t - splashAt) / 0.9f else -1f
        if (abs(spy - m.spy) < 0.01f) m.spy = spy
        val atRest = m.spy == spy && m.swell < 0.04f && abs(m.lean) < 0.02f
        return watching || splashing || glow.isNotEmpty() || nod < 1 || shaking < 1 || !atRest
    }

    private companion object {
        val START = System.nanoTime()
    }
}

/** What is only true for this window: where the pointer is, how far the list is scrolled. */
internal class OrcaView {
    var hot by mutableStateOf("")
    var scroll by mutableFloatStateOf(0f)

    /** The list to pick from that covers the window. */
    var picking by mutableStateOf<Pick?>(null)

    /** Label of what is held above the window; null: nothing. */
    var dragged by mutableStateOf<String?>(null)
    var draggedFits = false
    var pressed = ""
    var grasp = 0f
    var scrolledFrom = 0f
}

/** The bots that fit, the most urgent first. With more of them the last line only counts the rest. */
private fun shownBots(bots: List<OrcaBot>) = bots.sortedBy { it.ai.urgency }.let { if (it.size <= MAX_BOTS) it else it.take(MAX_BOTS - 1) }

private fun launch(job: suspend () -> Unit) = App.scope.launch { job() }
private fun act(what: String, key: String = "") = App.instance.startActivity(OrcaActionActivity.intent(App.instance, what, key))

/**
 * The Orca bridge as a window: widgets/orca_widget.py with its measures (1 px = 1 dp). With [onDropper] it is only shown
 * for a drag, which the caller passes on, and has no buttons of a window.
 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun OrcaPanel(host: WindowHost, onDropper: ((OrcaDrop) -> Unit)? = null) = BoxWithConstraints(Modifier.fillMaxSize().then(if (host.floating) Modifier.clip(RoundedCornerShape(20.dp)) else Modifier)) {
    val changes by Orca.changed.collectAsState()
    val w = maxWidth.asInt()
    val h = maxHeight.asInt()
    val v = remember { OrcaView() }
    val scenery = remember { OrcaScenery() }
    val hover = rememberHover()
    val menu = remember { MenuState() }
    val toggles = remember { WindowToggles(host) }

    val board = remember(changes) { Orca.board }
    val waiting = remember(changes) { Orca.waiting }
    val online = remember(changes) { Orca.online }
    val hour = remember(changes) { Orca.hour }
    val folded = remember(changes) { Orca.folded }
    val leaving = remember(changes) { Orca.leaving }
    val state = remember(changes) { Orca.message(window = true) }
    var gone by remember { mutableStateOf(emptySet<String>()) }
    LaunchedEffect(leaving) {
        if (leaving.isNotEmpty()) delay(300) // they fade out first
        gone = leaving
    }
    val bots = minOf(board.bots.size, MAX_BOTS)
    val list = remember(changes, gone, w, h) { OrcaList(w, h, bots, OrcaList.lines(board, waiting, folded, gone)) }
    val now by rememberUpdatedState(list)
    if (v.scroll > list.lastScroll) v.scroll = list.lastScroll

    // The sky grows with the bots, the list keeps its room.
    LaunchedEffect(bots) {
        val lift = OrcaScene.lift(bots)
        if (onDropper == null && host.floating && lift != Prefs.orcaLift) {
            host.resizeTo(host.bounds().w, host.bounds().h + lift - Prefs.orcaLift)
            Prefs.orcaLift = lift
            host.settle()
        }
    }
    LaunchedEffect(state) {
        if (state.alert) scenery.shake()
        for (card in board.cards.filter { it.key in state.cards }.asReversed()) { // the first one last, so it is certainly in view
            scenery.light(card.key)
            if (card.column != DONE) v.scroll = now.reveal("row:${card.key}", v.scroll) // after ticking one off the list stays
        }
    }
    val before = remember { arrayOf(folded) }
    LaunchedEffect(folded) {
        (before[0] - folded + (folded - before[0])).singleOrNull()?.let { v.scroll = now.revealSection(it, v.scroll) }
        before[0] = folded
    }
    LaunchedEffect(scenery.wakes) { scenery.run({ Orca.online }, { Orca.waiting.isNotEmpty() }) }
    LaunchedEffect(hover.shown) { if (!hover.shown) v.hot = "" }

    val width by rememberUpdatedState(w)
    val drop = remember { OrcaDrop(v, scenery) { width - 70 } }
    LaunchedEffect(Unit) { onDropper?.invoke(drop) }
    Box(
        Modifier.fillMaxSize().trackHover(hover).trackPointer(v) { now }
            .dragAndDropTarget(shouldStartDragAndDrop = { onDropper == null }, target = remember { drop.asTarget() }),
    ) {
        val scale = Windows.density()
        val backdrop = remember(w, h, hour, bots) { OrcaScene.backdrop(w, h, scale, hour, bots).asImageBitmap() }
        Image(backdrop, null, Modifier.fillMaxSize(), contentScale = ContentScale.FillBounds)
        Box(Modifier.fillMaxSize().orcaGestures(host, toggles.locked, v, { now }, { key -> click(key) }, { key, x, y -> if (onDropper == null) menu.open(x, y, items(key, v, host, toggles)) }, {
            hover.tapped = !hover.tapped
            hover.taps++
        }))
        // A layer of its own and no larger than what moves, so a frame leaves the rest of the window alone.
        Canvas(Modifier.fillMaxWidth().height((list.top + 31).dp).graphicsLayer { }) {
            scenery.frame
            drawIntoCanvas {
                val c = it.nativeCanvas
                c.save()
                c.scale(density, density)
                OrcaScene.front(c, w, h, hour, bots, online, scenery.motion)
                c.restore()
            }
        }

        Lines(list, v, scenery, board, leaving, online)
        Bots(board, online, v.hot, w)
        Message(message(v, state, board, folded, host), OrcaSky.look(hour), (w - 136).dp)
        val shown = hover.shown || menu.items != null
        if (v.dragged == null && onDropper == null) {
            Row(Modifier.align(Alignment.TopEnd).padding(top = 10.dp, end = 12.dp).height(24.dp).background(PANEL.copy(alpha = 0.93f), RoundedCornerShape(12.dp))) {
                Control(R.drawable.orca_add, "add", v) { menu.open(w - 242f, 36f, adding(v)) } // always there: what it adds can't be dropped
                if (shown) {
                    Control(R.drawable.orca_pin, "pin", v) { Widgets.pin(Kind.ORCA) }
                    Control(R.drawable.orca_next, "next", v) { launch { Orca.nextSky() } }
                    Control(R.drawable.orca_top, "top", v, on = toggles.topmost) { toggles.toggleTopmost() }
                    Control(R.drawable.orca_close, "close", v) { Windows.hide(Kind.ORCA) }
                }
            }
            if (shown && host.floating && !toggles.locked) {
                Canvas(Modifier.align(Alignment.BottomEnd).size(20.dp)) { // follows the card's corner
                    val r = 15.dp.toPx()
                    drawArc(ROW_SOFT.copy(alpha = if (v.hot == "grip") 1f else 0.6f), 22f, 46f, false, Offset(-r, -r), Size(2 * r, 2 * r), style = Stroke(2.dp.toPx()))
                }
            }
        }
        Menu(menu, PANEL, Color(0xFF264C63), ROW_TEXT)
    }
    v.picking?.let { OrcaPicker(it, Modifier.fillMaxSize()) { v.picking = null } }
}

// ------------------------------------------------------------------ dropping
/** What a drag does to the window, whoever hears about it: the window itself or [DropCatcher]. */
class OrcaDrop internal constructor(private val v: OrcaView, private val scenery: OrcaScenery, private val orcaX: () -> Int) {
    fun enter(label: String, fits: Boolean = true) {
        v.draggedFits = fits
        v.dragged = label
        scenery.arrive()
    }

    /** [x] in dp. */
    fun move(x: Float) {
        scenery.gaze = ((x - orcaX()) / 130).coerceIn(-1f, 1f)
    }

    fun leave() {
        if (v.dragged == null) return
        v.dragged = null
        scenery.leave()
    }

    /** For what [find] has to ask about first. */
    fun drop(find: suspend () -> List<OrcaItem>) {
        v.dragged = null
        v.scroll = 0f
        scenery.drop()
        launch {
            Orca.show(Notice("할 일에 넣는 중이에요", "이름을 확인하고 있어요"))
            val items = find()
            if (items.isEmpty()) Orca.show(Notice("어떤 앱인지 알아내지 못했어요", "‘모든 앱’ 목록에서 끌어 보세요", alert = true))
            Orca.add(items)
        }
    }

    fun drop(items: List<OrcaItem>): Boolean {
        v.dragged = null
        if (items.isEmpty()) {
            scenery.leave()
            launch { Orca.show(NO_ADDRESS) }
            return false
        }
        v.scroll = 0f
        scenery.drop()
        launch { Orca.add(items) }
        return true
    }
}

private fun OrcaDrop.asTarget() = object : DragAndDropTarget {
    override fun onEntered(event: DragAndDropEvent) {
        val what = event.toAndroidDragEvent().clipDescription
        enter(what?.label?.toString().orEmpty(), fits = what != null && what.mimeTypeCount > 0) // files come with a type of their own
    }

    override fun onMoved(event: DragAndDropEvent) = move(event.toAndroidDragEvent().x / Windows.density())
    override fun onExited(event: DragAndDropEvent) = leave()
    override fun onEnded(event: DragAndDropEvent) = leave()
    override fun onDrop(event: DragAndDropEvent) = event.toAndroidDragEvent().let { drop(read(it.clipData, it.clipDescription)) }
}

private val NO_ADDRESS = Notice("주소가 없는 항목이에요", "링크, 탭, 앱, 폴더를 놓으세요", alert = true)

/**
 * The links, tabs, apps, folders and files in a drop. Chrome puts the text of a link in the first line and its address in
 * the second, and of a tab only the address; the Files app sends a document, the launcher something of its own.
 */
internal fun read(clip: ClipData?, about: ClipDescription? = clip?.description): List<OrcaItem> = (0 until (clip?.itemCount ?: 0)).mapNotNull { i ->
    val item = clip!!.getItemAt(i)
    if (about?.hasMimeType(DropCatcher.APP_ICON) == true) return@mapNotNull installedApps().find { it.name == about.label?.toString() }
    pathOf(item.uri)?.let { path -> path.substringAfterLast('/').ifEmpty { path }.let { OrcaItem(it, path, isFile(it, about)) } } ?: OrcaItem.read((item.text ?: item.uri)?.toString())
}.distinctBy { it.address }

/** The drag only tells which kinds are among its documents. */
private fun isFile(name: String, about: ClipDescription?): Boolean {
    val kinds = (0 until (about?.mimeTypeCount ?: 0)).map { about!!.getMimeType(it) } - ClipDescription.MIMETYPE_TEXT_URILIST
    return kinds.any { it != MIME_TYPE_DIR } && (MIME_TYPE_DIR !in kinds || '.' in name)
}

// ------------------------------------------------------------------ pointer
private fun Modifier.trackPointer(v: OrcaView, list: () -> OrcaList) = pointerInput(v) {
    awaitPointerEventScope {
        while (true) {
            val e = awaitPointerEvent(PointerEventPass.Initial)
            val c = e.changes.firstOrNull()?.takeIf { it.type == PointerType.Mouse } ?: continue
            if (e.type == PointerEventType.Scroll) {
                v.scroll = (v.scroll + c.scrollDelta.y * 40).coerceIn(0f, list().lastScroll)
                c.consume()
            }
            if (e.type != PointerEventType.Exit) {
                val key = hit(list(), v, c.position.x / density, c.position.y / density)
                if (key.isNotEmpty() || v.hot !in CONTROLS) v.hot = key // the buttons look after themselves
            }
        }
    }
}

private val CONTROLS = setOf("add", "pin", "next", "top", "close")

private fun hit(list: OrcaList, v: OrcaView, x: Float, y: Float): String {
    if (x >= list.width - 28 && y >= list.height - 11 || x >= list.width - 10 && y >= list.height - 28) return "grip"
    val sorted = Orca.board.bots.let(::shownBots)
    val lines = minOf(Orca.board.bots.size, MAX_BOTS)
    val at = y - BOT_TOP
    val step = OrcaScene.BOT_H + OrcaScene.BOT_GAP
    if (lines > 0 && at >= 0 && at < lines * step && at % step < OrcaScene.BOT_H && x >= 10 && x < list.width - 124) {
        return "bot:" + (sorted.getOrNull((at / step).toInt())?.key ?: "more")
    }
    return list.hit(x, y, v.scroll)
}

/** One handler for everything below the buttons, as the window moves under the pointer. */
@SuppressLint("ComposableNaming")
@OptIn(ExperimentalComposeUiApi::class)
@Composable
private fun Modifier.orcaGestures(
    host: WindowHost, locked: Boolean, v: OrcaView, list: () -> OrcaList,
    onClick: (String) -> Unit, onMenu: (String, Float, Float) -> Unit, onTouch: () -> Unit,
): Modifier {
    val view = LocalView.current
    val d = view.resources.displayMetrics.density
    val g = remember { GestureState() }
    val lock by rememberUpdatedState(locked)
    val menu by rememberUpdatedState(onMenu)
    fun pull(y: Float) {
        val bar = list().bar(v.scroll) ?: return
        v.scroll = ((y - v.grasp - list().top) / bar.travel).coerceIn(0f, 1f) * list().lastScroll
    }
    return pointerInteropFilter { e ->
        val x = e.x / d
        val y = e.y / d
        val finger = e.getToolType(0) == MotionEvent.TOOL_TYPE_FINGER
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                view.removeCallbacks(g.longPress)
                g.start(e, host.bounds())
                v.scrolledFrom = v.scroll
                v.pressed = hit(list(), v, x, y)
                if (e.buttonState and MotionEvent.BUTTON_SECONDARY != 0) {
                    g.done = true
                    menu(v.pressed, x, y)
                } else if (v.pressed == "bar") {
                    // The handle is taken where it was touched; beside it, it comes to the pointer first.
                    list().bar(v.scroll)?.let { v.grasp = if (y >= it.top && y < it.top + it.length) y - it.top else it.length / 2 }
                    pull(y)
                } else if (finger) {
                    g.longPress = Runnable { if (!g.moved) { g.done = true; menu(v.pressed, x, y) } }
                    view.postDelayed(g.longPress, 500)
                }
            }
            MotionEvent.ACTION_MOVE -> if (!g.done) {
                val dx = (e.rawX - g.x) / d
                val dy = (e.rawY - g.y) / d
                if (abs(dx) > 4 || abs(dy) > 4) g.moved = true
                when {
                    v.pressed == "bar" -> pull(y)
                    !g.moved -> Unit
                    finger && list().lastScroll > 0 && (g.y / d - g.from.y) > list().top && v.pressed != "grip" ->
                        v.scroll = (v.scrolledFrom - dy).coerceIn(0f, list().lastScroll)
                    lock -> Unit
                    v.pressed == "grip" -> host.resizeTo(g.from.w + dx.roundToInt(), g.from.h + dy.roundToInt())
                    else -> host.moveTo(g.from.x + dx.roundToInt(), g.from.y + dy.roundToInt())
                }
            }
            MotionEvent.ACTION_UP -> {
                view.removeCallbacks(g.longPress)
                if (g.moved) {
                    host.settle()
                } else if (!g.done && v.pressed != "bar" && v.pressed != "grip") {
                    if (v.pressed.isEmpty() && finger) onTouch() else if (v.pressed == hit(list(), v, x, y)) onClick(v.pressed)
                }
            }
            MotionEvent.ACTION_CANCEL -> view.removeCallbacks(g.longPress)
        }
        true
    }
}

private fun click(key: String) {
    val (kind, id) = key.split(":", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
    when (kind) {
        "row" -> if (id !in Orca.leaving) act(OrcaActionActivity.OPEN, id)
        "done" -> launch { Orca.toggleDone(id) }
        "head" -> launch { Orca.toggleFold(id) }
        "bot" -> if (id == "more") act(OrcaActionActivity.START) else act(OrcaActionActivity.OPEN, id)
    }
}

private fun adding(v: OrcaView) = Pick.entries.map { Item("${it.title}에서 골라 넣기") { v.picking = it } }

/** The menu of the right mouse button, for what is under it. */
private fun items(key: String, v: OrcaView, host: WindowHost, toggles: WindowToggles): List<Item?> = buildList {
    val (kind, id) = key.split(":", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
    val card = Orca.board.cards.find { it.key == id }.takeIf { kind == "row" || kind == "done" }
    if (card != null) {
        add(Item("Orca에서 열기") { act(OrcaActionActivity.OPEN, id) })
        add(Item("주소 열기") { openAddress(card) })
        add(Item("주소 복사") { copy(card) })
        add(null)
        for ((column, about) in OrcaBoard.COLUMNS) {
            if (column != card.column) add(Item("${about.second} 옮기기") { launch { Orca.move(id, column) } })
        }
        if (card.removable) add(Item("Orca에서 빼기") { launch { Orca.remove(card) } })
        add(null)
    } else if (kind == "bot" && id != "more") {
        add(Item("Orca에서 열기") { act(OrcaActionActivity.OPEN, id) })
        add(null)
    } else if (kind == "wait") {
        add(Item("넣지 않기") { launch { Orca.cancel(id) } })
        add(null)
    }
    addAll(adding(v))
    add(Item(if (Orca.online) "Orca 앞으로 가져오기" else "Orca 켜기") { act(OrcaActionActivity.START) })
    if (Orca.otherSky) add(Item("지금 시각 하늘로") { launch { Orca.realSky() } })
    add(Item("새로 고침") { launch { Orca.sync() } })
    if (host.floating) add(toggles.lockItem())
    add(Item("창 닫기") { Windows.hide(Kind.ORCA) })
}

private fun copy(card: OrcaCard) {
    App.instance.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("주소", card.address))
    launch { Orca.show(Notice("주소를 복사했어요", card.shortAddress)) }
}

// ------------------------------------------------------------------ looks
/** What the top of the card says right now. */
private fun message(v: OrcaView, state: Notice, board: OrcaBoard, folded: Set<String>, host: WindowHost): Notice {
    v.dragged?.let {
        return if (v.draggedFits) Notice("놓으면 할 일에 추가", it) else NO_ADDRESS
    }
    if (v.hot == "add") return Notice("탭·앱 골라 넣기", "끌어올 수 없는 것은 목록에서 골라요")
    if (v.hot == "pin") return Notice("홈 화면에 고정하기", "창을 닫고 위젯으로 봐요")
    if (v.hot == "top") return Notice("항상 위에 표시" + if (host.floating) " 중" else "", "다른 창에 가려지지 않아요")
    if (Orca.noticed || Orca.waiting.isNotEmpty() || !Orca.online) return state
    val (kind, id) = v.hot.split(":", limit = 2).let { it[0] to it.getOrElse(1) { "" } }
    if (kind == "bot") {
        val bot = board.bots.find { it.key == id } ?: return state
        return Notice(bot.name, bot.words.ifEmpty { bot.ai.sentence.ifEmpty { "누르면 Orca에서 열려요" } })
    }
    val card = board.cards.find { it.key == id }?.takeIf { it.column !in folded } ?: return state
    return when (kind) {
        "row" -> Notice(card.name, card.ai.sentence.ifEmpty { card.shortAddress })
        "done" -> Notice(OrcaBoard.COLUMNS.getValue(if (card.column == DONE) TODO else DONE).second + " 옮기기", card.name)
        else -> state
    }
}

@Composable
private fun Message(message: Notice, look: Look, width: Dp) {
    val soft = rgb(if (message.alert) look.alert else look.inkSoft)
    Label("Orca 브릿지", rgb(look.inkSoft), 9f, Modifier.at(16f, 9f, width, 18f), bold = true)
    Label(message.title, rgb(if (message.alert) look.alert else look.ink), 13f, Modifier.at(16f, 27f, width, 20f), bold = true)
    if (message.action.isEmpty()) {
        // What a bot said may take two lines.
        Text(message.detail, Modifier.offset(16.dp, 48.dp).width(width), color = soft, fontSize = 9.5.sp, lineHeight = 14.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
        return
    }
    Label(message.detail, soft, 9.5f, Modifier.at(16f, 47f, width, 16f))
    Box(
        Modifier.offset(16.dp, 66.dp).height(20.dp).background(rgb(look.ink), RoundedCornerShape(10.dp)).pointerHoverIcon(PointerIcon.Hand).clickable {
            if (message.path == Notice.START) act(OrcaActionActivity.START) else launch { Orca.undo(message.path, message.body) }
        }.padding(horizontal = 9.dp),
        contentAlignment = Alignment.Center,
    ) { Label(message.action, if (look.dark) PANEL else Color(0xFFF7F5F1), 9.5f, bold = true) }
}

@Composable
private fun Control(icon: Int, key: String, v: OrcaView, on: Boolean = false, action: () -> Unit) {
    val src = remember { MutableInteractionSource() }
    val hovered by src.collectIsHoveredAsState()
    LaunchedEffect(hovered) { if (hovered) v.hot = key else if (v.hot == key) v.hot = "" }
    val color = if (on) Color(0xFF8ED3F0) else if (hovered) Color(0xFFF7F5F1) else Color(0xFFB0BEC8)
    Box(
        Modifier.width(26.dp).fillMaxHeight().hoverable(src).pointerHoverIcon(PointerIcon.Hand).clickable(src, null, onClick = action),
        contentAlignment = Alignment.Center,
    ) { Image(painterResource(icon), key, Modifier.size(12.dp), colorFilter = ColorFilter.tint(color)) }
}

@Composable
private fun Bots(board: OrcaBoard, online: Boolean, hot: String, w: Int) {
    val shown = shownBots(board.bots)
    val rest = board.bots.size - shown.size
    val step = OrcaScene.BOT_H + OrcaScene.BOT_GAP
    for (i in 0 until shown.size + if (rest > 0) 1 else 0) {
        val bot = shown.getOrNull(i)
        val lit = hot == "bot:${bot?.key ?: "more"}"
        Row(
            Modifier.at(10f, BOT_TOP + i * step.toFloat(), (w - 134).dp, OrcaScene.BOT_H.toFloat())
                .background(PANEL.copy(alpha = 0.87f), RoundedCornerShape(8.dp)).background(Color.White.copy(alpha = if (lit) 0.1f else 0f), RoundedCornerShape(8.dp))
                .padding(start = 7.dp, end = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (bot == null) return@Row Label("외 ${rest}개", ROW_TEXT, 10f)
            Image(painterResource(R.drawable.orca_robot), null, Modifier.size(18.dp), colorFilter = ColorFilter.tint(robot(board.bots.indexOf(bot))))
            Label(bot.name, ROW_TEXT, 10f, Modifier.weight(1f).padding(start = 6.dp), bold = true)
            if (online) Tag(bot.ai, "쉬는 중")
        }
    }
}

private fun robot(i: Int) = ROBOTS[i % ROBOTS.size]

@Composable
private fun Lines(list: OrcaList, v: OrcaView, scenery: OrcaScenery, board: OrcaBoard, leaving: Set<String>, online: Boolean) {
    Box(Modifier.offset(y = list.top.dp).fillMaxWidth().height(list.room.dp).clipToBounds()) {
        var y = -v.scroll
        for (line in list.lines) {
            val height = list.height(line)
            if (y + height > 0 && y < list.room) {
                val place = Modifier.offset(y = y.dp).fillMaxWidth().height(height.dp)
                when (line) {
                    is OrcaLine.Head -> Head(line, v.hot == line.key, online, place)
                    is OrcaLine.Waiting -> WaitingRow(line.item, height, online, place)
                    is OrcaLine.Card -> CardRow(line.card, height, v.hot, scenery, board, line.card.key in leaving, online, place)
                }
            }
            y += height
        }
        val bar = list.bar(v.scroll) ?: return@Box
        val hot = v.hot == "bar"
        val foam = rgb(OrcaSky.look(Orca.hour).foam)
        Canvas(Modifier.fillMaxSize()) { bubbles(bar, list, foam, hot) }
    }
}

/** Scrollbar in the right margin: a handle of foam on a trail of rising bubbles. */
private fun DrawScope.bubbles(bar: OrcaList.Bar, list: OrcaList, foam: Color, hot: Boolean) {
    val x = list.width - 5.5f
    val top = bar.top - list.top
    var y = bar.length + bar.travel - 3
    var i = 0
    while (y > 0) {
        val (side, r) = BUBBLES[i++ % BUBBLES.size]
        if (y <= top - 3 || y >= top + bar.length + 3) drawCircle(foam.copy(alpha = if (hot) 0.86f else 0.55f), r.dp.toPx(), Offset((x + side).dp.toPx(), y.dp.toPx()))
        y -= 8
    }
    val half = if (hot) 2.6f else 1.7f
    drawRoundRect(
        foam.copy(alpha = if (hot) 0.96f else 0.69f), Offset((x - half).dp.toPx(), top.dp.toPx()), Size((2 * half).dp.toPx(), bar.length.dp.toPx()), CornerRadius(half.dp.toPx()),
    )
}

@Composable
private fun Head(head: OrcaLine.Head, hot: Boolean, online: Boolean, modifier: Modifier) = Row(modifier.padding(start = 16.dp), verticalAlignment = Alignment.CenterVertically) {
    Label(OrcaBoard.COLUMNS.getValue(head.column).first, ROW_TEXT, 9.5f, bold = true)
    Spacer(Modifier.width(6.dp))
    if (head.count > 0 || online) Label("${head.count}", ROW_TEXT, 9.5f) // while Orca is closed: unknown, not 0
    Spacer(Modifier.width(5.dp))
    if (head.count > 0) {
        val icon = if (head.folded) R.drawable.orca_right else R.drawable.orca_down
        Image(painterResource(icon), null, Modifier.size(9.dp), colorFilter = ColorFilter.tint(if (hot) ROW_TEXT else ROW_SOFT))
    }
}

@Composable
private fun CardRow(card: OrcaCard, height: Int, hot: String, scenery: OrcaScenery, board: OrcaBoard, leaving: Boolean, online: Boolean, modifier: Modifier) {
    val pointed = hot == "done:${card.key}"
    val lit = pointed || hot == "row:${card.key}"
    val done = card.column == DONE
    val fade by animateFloatAsState(if (leaving) 0f else 1f, tween(300), label = "leaving")
    ListRow(height, lit, { scenery.glowOf(card.key) }, modifier.graphicsLayer { alpha = fade * if (done && !lit) 0.7f else 1f }) {
        Icon(card.address, card.file, height, board.bots.indexOfFirst { it.name == card.bot })
        Names(card.name, card.shortAddress.takeIf { height == OrcaList.ROW_H }, Modifier.weight(1f))
        if (online) Tag(card.ai)
        Box(Modifier.width(32.dp).fillMaxHeight(), contentAlignment = Alignment.Center) {
            // Under the pointer the circle shows what a click makes of it: done, or to do again.
            val icon = when {
                pointed != done -> R.drawable.orca_check
                done || card.column == TODO -> R.drawable.orca_circle_0
                card.column == "in-review" -> R.drawable.orca_circle_75
                else -> R.drawable.orca_circle_50
            }
            Image(painterResource(icon), "완료로 옮기기", Modifier.size(18.dp))
        }
    }
}

@Composable
private fun WaitingRow(item: OrcaItem, height: Int, online: Boolean, modifier: Modifier) {
    val note = if (online) "넣는 중이에요" else "Orca가 켜지면 넣을게요"
    val slim = height != OrcaList.ROW_H
    ListRow(height, false, { 0f }, modifier) {
        Box(Modifier.alpha(0.45f)) { Icon(item.address, item.file, height, -1) }
        Names(item.name.ifEmpty { item.address }, note.takeIf { !slim }, Modifier.weight(1f).alpha(0.62f))
        if (slim) Label(note, ROW_SOFT, 9f, Modifier.padding(start = 8.dp).alpha(0.62f))
        Spacer(Modifier.width(10.dp))
    }
}

@Composable
private fun ListRow(height: Int, lit: Boolean, glow: () -> Float, modifier: Modifier, content: @Composable RowScope.() -> Unit) {
    val slim = height != OrcaList.ROW_H
    Row(
        modifier.padding(start = 10.dp, end = 10.dp, bottom = if (slim) 3.dp else 4.dp).drawBehind {
            val round = CornerRadius((if (slim) 8 else 10).dp.toPx())
            drawRoundRect(Color.White.copy(alpha = if (lit) 0.15f else 0.08f), cornerRadius = round)
            val light = glow()
            if (light > 0) drawRoundRect(GLOW.copy(alpha = 0.25f * light), cornerRadius = round) // caught some light
        },
        verticalAlignment = Alignment.CenterVertically, content = content,
    )
}

@Composable
private fun Icon(address: String, file: Boolean, height: Int, robot: Int) {
    val slim = height != OrcaList.ROW_H
    val edge = if (slim) 16.dp else 22.dp
    Box(Modifier.padding(start = 9.dp, end = if (slim) 7.dp else 9.dp).size(edge)) {
        val picture = OrcaIcons.of(address, file)
        if (picture != null) Image(remember(picture) { picture.asImageBitmap() }, null, Modifier.size(edge), filterQuality = FilterQuality.Medium)
        else Image(painterResource(iconOf(address, file)), null, Modifier.size(edge))
        if (robot >= 0) {
            Image(painterResource(R.drawable.orca_robot), null, Modifier.align(Alignment.BottomEnd).offset(2.dp, 1.5.dp).size(edge * 0.64f), colorFilter = ColorFilter.tint(robot(robot)))
        }
    }
}

/** A name like "project · workspace" has its second part in a quieter font. */
@Composable
private fun Names(name: String, address: String?, modifier: Modifier) = Column(modifier) {
    val (main, more) = name.split(" · ", limit = 2).let { it[0] to it.getOrNull(1) }
    Text(
        buildAnnotatedString {
            withStyle(SpanStyle(ROW_TEXT, fontWeight = FontWeight.Bold)) { append(main) }
            if (more != null) append(" · $more")
        },
        color = ROW_SOFT, fontSize = 10.5.sp, lineHeight = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
    )
    if (address != null) Label(address, ROW_SOFT, 9f)
}

/** What the agents are up to. Only the one that waits for the user stands out. */
@Composable
private fun Tag(ai: Ai, idle: String = "") {
    Spacer(Modifier.width(8.dp))
    if (ai.state == "asking") {
        Box(Modifier.height(16.dp).background(CALL, RoundedCornerShape(8.dp)).padding(horizontal = 6.dp), contentAlignment = Alignment.Center) {
            Label(ai.label, PANEL, 8.5f, bold = true)
        }
        return
    }
    val dot = DOTS[ai.state] ?: return Label(idle, ROW_SOFT, 8.5f)
    Box(Modifier.size(6.dp).background(dot, CircleShape))
    Spacer(Modifier.width(4.dp))
    Label(ai.label, ROW_TEXT, 8.5f)
}

@Composable
private fun Label(text: String, color: Color, size: Float, modifier: Modifier = Modifier, bold: Boolean = false) = Text(
    text, modifier, color = color, fontSize = size.sp, lineHeight = (size * 1.4f).sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
    fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
)

private fun Modifier.at(x: Float, y: Float, width: Dp, height: Float) = offset(x.dp, y.dp).width(width).height(height.dp)
