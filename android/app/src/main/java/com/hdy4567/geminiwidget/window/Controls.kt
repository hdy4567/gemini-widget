package com.hdy4567.geminiwidget.window

import android.annotation.SuppressLint
import android.os.SystemClock
import android.view.MotionEvent
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsHoveredAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.PointerIcon
import androidx.compose.ui.input.pointer.PointerType
import androidx.compose.ui.input.pointer.pointerHoverIcon
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.pointerInteropFilter
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntRect
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupPositionProvider
import androidx.compose.ui.window.PopupProperties
import kotlinx.coroutines.delay
import kotlin.math.abs
import kotlin.math.roundToInt

val PillBg = Color(0xFF121722)
val PillHover = Color(0xFF232B3B)
val PillEdge = Color(0xFF2D3545)
val PillText = Color(0xFFD8DEE9)

/** Buttons appear while the mouse is over the window; a finger tap shows them for a while. */
class Hover {
    var mouse by mutableStateOf(false)
    var y by mutableStateOf(-1f)
    var taps by mutableIntStateOf(0)
    var tapped by mutableStateOf(false)
    val shown get() = mouse || tapped

    /** There is one mouse: entering a window is leaving the previous one. */
    fun enter(at: Float) {
        if (under !== this) under?.leave()
        under = this
        mouse = true
        y = at
    }

    fun leave() {
        mouse = false
        y = -1f
    }

    private companion object {
        var under: Hover? = null
    }
}

@Composable
fun rememberHover(): Hover {
    val h = remember { Hover() }
    LaunchedEffect(h.taps) {
        if (h.taps > 0 && h.tapped) {
            delay(6000)
            h.tapped = false
        }
    }
    return h
}

fun Modifier.trackHover(h: Hover) = pointerInput(h) {
    awaitPointerEventScope {
        while (true) {
            val e = awaitPointerEvent(PointerEventPass.Initial)
            val c = e.changes.firstOrNull() ?: continue
            if (c.type != PointerType.Mouse) continue
            when (e.type) {
                PointerEventType.Exit -> h.leave()
                else -> h.enter(c.position.y / density)
            }
        }
    }
}

/**
 * Drag to move, click, double click, right click (or a long press with a finger). Works in screen
 * coordinates, because the window moves under the pointer. Positions are dp inside the element.
 */
@OptIn(ExperimentalComposeUiApi::class)
@SuppressLint("ComposableNaming")
@Composable
fun Modifier.windowGestures(
    host: WindowHost,
    locked: Boolean,
    onClick: (y: Float, mouse: Boolean) -> Unit = { _, _ -> },
    onDoubleClick: () -> Unit = {},
    onMenu: (x: Float, y: Float) -> Unit = { _, _ -> },
): Modifier {
    val view = LocalView.current
    val click by rememberUpdatedState(onClick)
    val double by rememberUpdatedState(onDoubleClick)
    val menu by rememberUpdatedState(onMenu)
    val lock by rememberUpdatedState(locked)
    val g = remember { GestureState() }
    val d = view.resources.displayMetrics.density
    return pointerInteropFilter { e ->
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                view.removeCallbacks(g.longPress)
                g.start(e, host.bounds())
                if (e.buttonState and MotionEvent.BUTTON_SECONDARY != 0) {
                    g.done = true
                    menu(e.x / d, e.y / d)
                } else if (e.getToolType(0) == MotionEvent.TOOL_TYPE_FINGER) {
                    val (x, y) = e.x / d to e.y / d
                    g.longPress = Runnable { if (!g.moved) { g.done = true; menu(x, y) } }
                    view.postDelayed(g.longPress, 500)
                }
            }
            MotionEvent.ACTION_MOVE -> if (!g.done) {
                val dx = (e.rawX - g.x) / d
                val dy = (e.rawY - g.y) / d
                if (abs(dx) > 4 || abs(dy) > 4) g.moved = true
                if (g.moved && !lock) host.moveTo(g.from.x + dx.roundToInt(), g.from.y + dy.roundToInt())
            }
            MotionEvent.ACTION_UP -> {
                view.removeCallbacks(g.longPress)
                if (g.moved) {
                    host.settle()
                } else if (!g.done) {
                    click(e.y / d, e.getToolType(0) != MotionEvent.TOOL_TYPE_FINGER)
                    val now = SystemClock.uptimeMillis()
                    if (now - g.lastClick < 400) { double(); g.lastClick = 0 } else g.lastClick = now
                }
            }
            MotionEvent.ACTION_CANCEL -> view.removeCallbacks(g.longPress)
        }
        true
    }
}

internal class GestureState {
    var x = 0f
    var y = 0f
    var from = Bounds(0, 0, 0, 0)
    var moved = false
    var done = false
    var lastClick = 0L
    var longPress = Runnable {}

    fun start(e: MotionEvent, b: Bounds) {
        x = e.rawX; y = e.rawY; from = b; moved = false; done = false
    }
}

/** ↘ in the corner. Locked windows keep their size, like on the desktop. */
@OptIn(ExperimentalComposeUiApi::class)
@Composable
fun ResizeGrip(host: WindowHost, locked: Boolean, modifier: Modifier = Modifier) {
    if (!host.floating) return
    val d = LocalView.current.resources.displayMetrics.density
    val g = remember { GestureState() }
    val lock by rememberUpdatedState(locked)
    Text(
        "↘", color = Color(0xFF9AA5B1), fontSize = 10.7.sp, fontWeight = FontWeight.Bold,
        modifier = modifier
            .pointerHoverIcon(PointerIcon(android.view.PointerIcon.TYPE_TOP_LEFT_DIAGONAL_DOUBLE_ARROW))
            .background(PillBg).padding(horizontal = 4.dp)
            .pointerInteropFilter { e ->
                when (e.actionMasked) {
                    MotionEvent.ACTION_DOWN -> g.start(e, host.bounds())
                    MotionEvent.ACTION_MOVE -> if (!lock) {
                        host.resizeTo(g.from.w + ((e.rawX - g.x) / d).roundToInt(), g.from.h + ((e.rawY - g.y) / d).roundToInt())
                    }
                    MotionEvent.ACTION_UP -> host.settle()
                }
                true
            },
    )
}

@Composable
fun Pill(modifier: Modifier = Modifier, content: @Composable RowScope.() -> Unit) = Row(
    modifier = modifier.background(PillBg).border(1.dp, PillEdge).padding(horizontal = 3.dp, vertical = 2.dp),
    verticalAlignment = Alignment.CenterVertically,
    content = content,
)

/** Flat icon button. [on] = false dims it, as the desktop greys out 📌. */
@Composable
fun IconBtn(
    label: String,
    on: Boolean = true,
    color: Color = PillText,
    hoverBg: Color = PillHover,
    hoverColor: Color = Color.White,
    size: Float = 12f,
    onClick: () -> Unit,
) {
    val src = remember { MutableInteractionSource() }
    val hovered by src.collectIsHoveredAsState()
    Box(
        modifier = Modifier.hoverable(src).pointerHoverIcon(PointerIcon.Hand)
            .background(if (hovered) hoverBg else Color.Transparent)
            .clickable(interactionSource = src, indication = null, onClick = onClick)
            .defaultMinSize(minWidth = 22.dp, minHeight = 22.dp).padding(horizontal = 3.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(label, color = if (hovered) hoverColor else color, fontSize = size.sp, maxLines = 1, modifier = Modifier.alpha(if (on) 1f else 0.4f))
    }
}

/** One row of a menu; null in a list is a separator. */
class Item(val label: String, val enabled: Boolean = true, val sub: List<Item?>? = null, val action: () -> Unit = {})

class MenuState {
    var items by mutableStateOf<List<Item?>?>(null)
    var x by mutableStateOf(0f)
    var y by mutableStateOf(0f)

    fun open(x: Float, y: Float, items: List<Item?>) {
        this.x = x; this.y = y; this.items = items
    }
}

/** Context menu. It may stick out of its window, but never out of the screen. */
@Composable
fun Menu(state: MenuState, bg: Color = PillBg, hover: Color = PillHover, fg: Color = PillText) {
    val items = state.items ?: return
    val view = LocalView.current
    val d = view.resources.displayMetrics.density
    val place = remember(state.x, state.y) {
        object : PopupPositionProvider {
            override fun calculatePosition(anchorBounds: IntRect, windowSize: IntSize, layoutDirection: LayoutDirection, popupContentSize: IntSize): IntOffset {
                val at = IntArray(2).also { view.getLocationOnScreen(it) }
                val (sw, sh) = Windows.screen()
                fun fit(origin: Int, want: Float, size: Int, screen: Int) =
                    (origin + want * d).toInt().coerceIn(0, (screen * d - size).toInt().coerceAtLeast(0)) - origin
                return IntOffset(fit(at[0], state.x, popupContentSize.width, sw), fit(at[1], state.y, popupContentSize.height, sh - 48))
            }
        }
    }
    Popup(popupPositionProvider = place, onDismissRequest = { state.items = null }, properties = PopupProperties(focusable = true, clippingEnabled = false)) {
        val focus = remember { FocusRequester() }
        LaunchedEffect(Unit) { focus.requestFocus() }
        Column(Modifier.onPreviewKeyEvent { e ->
            if (e.key != Key.Escape) return@onPreviewKeyEvent false
            if (e.type == KeyEventType.KeyUp) state.items = null
            true
        }.focusRequester(focus).focusable().width(230.dp).heightIn(max = 460.dp).background(bg).border(1.dp, PillEdge).padding(vertical = 3.dp).verticalScroll(rememberScrollState())) {
            for (item in items) {
                if (item == null) {
                    Box(Modifier.fillMaxWidth().padding(vertical = 3.dp).height(1.dp).background(PillEdge))
                    continue
                }
                val src = remember(item) { MutableInteractionSource() }
                val hovered by src.collectIsHoveredAsState()
                Text(
                    item.label + if (item.sub != null) "  ▸" else "", color = if (item.enabled) fg else fg.copy(alpha = 0.4f), fontSize = 12.sp, maxLines = 1,
                    modifier = Modifier.fillMaxWidth().hoverable(src).background(if (hovered && item.enabled) hover else Color.Transparent)
                        .clickable(interactionSource = src, indication = null, enabled = item.enabled) {
                            if (item.sub != null) state.items = item.sub else { state.items = null; item.action() }
                        }.padding(horizontal = 12.dp, vertical = 5.dp),
                )
            }
        }
    }
}

/** 📌 and the lock of a window. */
class WindowToggles(private val host: WindowHost) {
    var locked by mutableStateOf(Prefs.locked(host.kind))
        private set
    val topmost = host.floating

    fun lockItem(done: (String) -> Unit = {}) = Item(if (locked) "🔓 위치 잠금 해제" else "🔒 위치 잠금", enabled = host.floating) {
        locked = !locked
        Prefs.setLocked(host.kind, locked)
        done(if (locked) "🔒 위치 잠금" else "🔓 위치 잠금 해제")
    }

    fun toggleTopmost() = Windows.setTopmost(host.kind, !topmost)
}

@Composable
fun Dp.asInt() = value.toInt()
