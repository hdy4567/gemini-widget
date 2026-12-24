package com.hdy4567.geminiwidget.window

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.util.Log
import android.view.Display
import android.view.DragEvent
import android.view.Gravity
import android.view.MotionEvent
import android.view.SurfaceControl
import android.view.WindowManager
import android.view.WindowManager.LayoutParams as WindowParams
import android.widget.FrameLayout
import androidx.compose.ui.platform.ComposeView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleRegistry
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.orca.DragPermit
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.orca.OrcaService
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.async
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/**
 * Brings the home screen widget to life while something is dragged that Orca can take. The window waits as an invisible
 * dot. When a drag begins it shows the Orca panel in the place of the widget, or of the open Orca window, above
 * everything else; once the drag is over it is a dot again. [DragPermit] explains why it hears about tabs and app icons.
 */
@SuppressLint("ViewConstructor")
class DropCatcher private constructor(context: Context) : FrameLayout(context), WindowHost, SavedStateRegistryOwner {
    private val manager = context.getSystemService(WindowManager::class.java)
    private val density = context.resources.displayMetrics.density
    private val registry = LifecycleRegistry(this)
    private val saved = SavedStateRegistryController.create(this)
    override val lifecycle: Lifecycle get() = registry
    override val savedStateRegistry get() = saved.savedStateRegistry

    private var rect = Bounds(0, 0, 1, 1)
    private var items = emptyList<OrcaItem>()

    /** Where an icon of the home screen was picked up, in pixels: Android doesn't say which one it is. */
    private var from: Pair<Int, Int>? = null
    private var search: Deferred<DragPermit.Home?>? = null
    private var panel: ComposeView? = null
    private var drop: OrcaDrop? = null
    private var inside = false

    /** Icons are mostly dragged to tidy up the home screen, so the panel stays out of sight until one is over the widget. */
    private var icon = false
    private val unasked get() = if (icon) 0f else 1f
    private var dropped = false
    private val rest = Runnable { rest() }

    private val params = WindowParams(
        1, 1, WindowParams.TYPE_APPLICATION_OVERLAY,
        IDLE or WindowParams.FLAG_NOT_TOUCHABLE, PixelFormat.TRANSLUCENT,
    ).apply {
        gravity = Gravity.TOP or Gravity.LEFT
        title = "Orca drop"
        windowAnimations = 0
        // Not in the SDK, but not blocked either: told about all drags, and not hidden by the Files app.
        val flags = WindowParams::class.java.getField("privateFlags")
        flags.setInt(this, flags.getInt(this) or INTERCEPT_DRAGS or SYSTEM_OVERLAY)
    }

    init {
        saved.performRestore(null)
        setViewTreeLifecycleOwner(this)
        setViewTreeSavedStateRegistryOwner(this)
        manager.addView(this, params)
        registry.currentState = Lifecycle.State.RESUMED
    }

    // ---------------------------------------------------------------- the drag
    /** Handled for the panel, which is only there once the drag has begun: too late to be asked itself. */
    override fun onDragEvent(e: DragEvent): Boolean {
        when (e.action) {
            DragEvent.ACTION_DRAG_STARTED -> {
                items = read(e.clipData, e.clipDescription)
                icon = e.clipDescription?.hasMimeType(APP_ICON) == true
                from = (e.x.toInt() to e.y.toInt()).takeIf { icon && items.isEmpty() && e.clipDescription.label.isNullOrEmpty() }
                if (items.isEmpty() && from == null || Orca.key.isEmpty() || from?.let(::isOnWidget) == true) return false
                if (!Windows.open.containsKey(Kind.ORCA) && !OrcaService.placed(context)) return false
                show()
            }
            DragEvent.ACTION_DRAG_ENTERED -> { inside = true; alpha = 1f; drop?.enter(label()) }
            DragEvent.ACTION_DRAG_LOCATION -> drop?.move(e.x / density)
            DragEvent.ACTION_DRAG_EXITED -> { inside = false; alpha = unasked; drop?.leave() }
            DragEvent.ACTION_DROP -> {
                clear(e)
                items = read(e.clipData, e.clipDescription).ifEmpty { items }
                dropped = true
                val looking = search
                when {
                    from != null && items.isEmpty() -> drop?.drop { listOfNotNull(looking?.await()?.app) }
                    e.clipDescription?.hasMimeType(TAB) == true -> drop?.drop { items.map { it.copy(name = DragPermit.titleOf(it.address)) } }
                    else -> drop?.drop(items)
                }
                // The launcher would take a yes as "moved away" and might clear the icon; for Chrome a no opens a new window.
                return e.clipDescription?.hasMimeType(APP_ICON) != true
            }
            DragEvent.ACTION_DRAG_ENDED -> {
                inside = false
                drop?.leave()
                restIn(if (dropped) AFTER_DROP else AFTER_DRAG)
            }
        }
        return true
    }

    /** The system leaves the picture under the pointer to a window with this mark, where it would stay for seconds. */
    private fun clear(e: DragEvent) {
        runCatching {
            val picture = DragEvent::class.java.getMethod("getDragSurface").invoke(e) as? SurfaceControl ?: return
            SurfaceControl.Transaction().use { it.reparent(picture, null).apply() }
            picture.release()
        }.onFailure { Log.w("orca", "picture stays: $it") }
    }

    private fun label() = items.firstOrNull()?.let { it.name.ifEmpty { it.shortAddress } + if (items.size > 1) " 외 ${items.size - 1}개" else "" } ?: "앱"

    /** The widget itself is being moved. */
    private fun isOnWidget(at: Pair<Int, Int>) = Orca.widgetPlace?.run {
        at.first / density >= x && at.first / density < x + w && at.second / density >= y && at.second / density < y + h
    } == true

    // ---------------------------------------------------------------- the window
    private fun place(): Bounds = Windows.open[Kind.ORCA]?.bounds() ?: Orca.widgetPlace ?: Windows.startBounds(Kind.ORCA)

    private fun show() {
        removeCallbacks(rest)
        dropped = false
        alpha = unasked
        resize(place(), touchable = true)
        if (panel == null) {
            panel = ComposeView(context).also {
                it.setContent {
                    OrcaPanel(this) { ready ->
                        drop = ready
                        if (inside) ready.enter(label())
                    }
                }
                addView(it, LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT)
            }
        }
        look()
    }

    /** The widget may have been moved since the last time, and an icon needs a name. */
    private fun look() {
        val spot = from
        if (spot == null && Windows.open.containsKey(Kind.ORCA)) return
        val asked = App.scope.async { DragPermit.look(spot) }
        search = asked
        App.scope.launch {
            val home = asked.await() ?: return@launch
            if (search !== asked || panel == null || dropped) return@launch
            if (spot != null) {
                items = listOfNotNull(home.app)
                if (items.isEmpty()) return@launch rest() // a folder or a widget is being moved
                if (inside) drop?.enter(label())
            }
            if (place() != rect && !inside) resize(place(), touchable = true)
        }
    }

    private fun restIn(ms: Long) {
        removeCallbacks(rest)
        postDelayed(rest, ms)
    }

    private fun rest() {
        removeAllViews()
        panel = null
        drop = null
        search = null
        items = emptyList()
        resize(Bounds(0, 0, 1, 1), touchable = false)
    }

    private fun resize(to: Bounds, touchable: Boolean) {
        rect = to
        params.x = (to.x * density).roundToInt()
        params.y = (to.y * density).roundToInt()
        params.width = if (touchable) (to.w * density).roundToInt() else 1
        params.height = if (touchable) (to.h * density).roundToInt() else 1
        params.flags = if (touchable) IDLE else IDLE or WindowParams.FLAG_NOT_TOUCHABLE
        manager.updateViewLayout(this, params)
    }

    /** Stays a little longer under a hand that is about to press 되돌리기. */
    override fun dispatchTouchEvent(e: MotionEvent): Boolean {
        if (dropped) restIn(AFTER_TOUCH)
        return super.dispatchTouchEvent(e)
    }

    // ---------------------------------------------------------------- what the panel asks for
    override val kind = Kind.ORCA
    override val floating = true
    override fun bounds() = rect
    override fun moveTo(x: Int, y: Int) = Unit
    override fun resizeTo(w: Int, h: Int) = Unit
    override fun settle() = Unit
    override fun dismiss() = rest()

    companion object {
        const val TAB = "chrome/tab"
        const val APP_ICON = "vnd.android.launcher3/app-item"
        private const val INTERCEPT_DRAGS = 1 shl 31
        private const val SYSTEM_OVERLAY = 1 shl 3
        private const val IDLE = WindowParams.FLAG_NOT_FOCUSABLE or WindowParams.FLAG_NOT_TOUCH_MODAL or
            WindowParams.FLAG_LAYOUT_IN_SCREEN or WindowParams.FLAG_LAYOUT_NO_LIMITS or WindowParams.FLAG_HARDWARE_ACCELERATED
        private const val AFTER_DRAG = 250L
        private const val AFTER_DROP = 8_000L // as long as the message with the button stays
        private const val AFTER_TOUCH = 3_000L

        @SuppressLint("StaticFieldLeak") // it lives as long as the app
        private var catcher: DropCatcher? = null
        val added get() = catcher != null

        /** Only works while [DragPermit] holds the permission. */
        fun add() {
            if (catcher != null) return
            val display = App.instance.getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY)
            catcher = DropCatcher(App.instance.createDisplayContext(display).createWindowContext(WindowParams.TYPE_APPLICATION_OVERLAY, null))
        }
    }
}
