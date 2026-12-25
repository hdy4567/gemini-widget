package com.hdy4567.geminiwidget.window

import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipDescription
import android.content.Context
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.Region
import android.hardware.display.DisplayManager
import android.os.Parcel
import android.os.Parcelable
import android.os.SystemClock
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
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.math.roundToInt

/**
 * Brings the home screen widget to life while something is held over it that Orca can take, like the original, which
 * hears of a drag only then. An Android widget never does, so this window waits as an invisible dot. When a drag begins
 * it lies down over the widget, still empty: that costs next to nothing. Only what arrives there makes it draw the Orca
 * panel, and what leaves takes it away again. [DragPermit] explains why it hears about tabs and app icons.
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
    private var held: ClipData? = null
    private var about: ClipDescription? = null
    private var items = emptyList<OrcaItem>()

    /** Where an icon of the home screen was picked up, in pixels: Android doesn't say which one it is. */
    private var from: Pair<Int, Int>? = null
    private var search: Deferred<DragPermit.Home?>? = null

    /** What lies on the widget; null until it is known. */
    private var covers: List<Rect>? = null
    private var panel: ComposeView? = null
    private var shown = false
    private var drop: OrcaDrop? = null

    /** A drop that was faster than the panel. */
    private var late: ((OrcaDrop) -> Unit)? = null
    private var inside = false
    private var at = 0 to 0
    private var dropped = false

    /** When something came over the widget, for the log. */
    private var since = 0L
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
    /** Handled for the panel, which isn't there yet when the drag begins, and couldn't be asked itself. */
    override fun onDragEvent(e: DragEvent): Boolean {
        when (e.action) {
            DragEvent.ACTION_DRAG_STARTED -> return start(e)
            DragEvent.ACTION_DRAG_ENTERED -> {
                inside = true
                since = SystemClock.uptimeMillis()
            }
            DragEvent.ACTION_DRAG_LOCATION -> {
                at = (params.x + e.x).toInt() to (params.y + e.y).toInt()
                if (search == null) ask() else if (free) show()
                drop?.move(e.x / density)
            }
            DragEvent.ACTION_DRAG_EXITED -> {
                inside = false
                if (!dropped) clear()
            }
            DragEvent.ACTION_DROP -> {
                takePicture(e)
                inside = false
                take(e.clipData ?: held)
                // The launcher would take a yes as "moved away" and might clear the icon; for Chrome a no opens a new window.
                return !isIcon
            }
            DragEvent.ACTION_DRAG_ENDED -> {
                inside = false
                if (dropped) restIn(AFTER_DROP) else rest()
            }
        }
        return true
    }

    /** The widget can be seen where the pointer is; false until that is known. The system hears of [makeWay] a little later. */
    private val free get() = covers?.none { it.contains(at.first, at.second) } == true

    private val isIcon get() = about?.hasMimeType(APP_ICON) == true

    /** False if the drag is nothing for Orca. */
    private fun start(e: DragEvent): Boolean {
        removeCallbacks(rest)
        rest()
        held = e.clipData
        about = e.clipDescription
        dropped = false
        val place = place()
        if (Orca.key.isEmpty() || place == null) return false
        if (isIcon) {
            from = (e.x.toInt() to e.y.toInt()).takeIf { about?.label.isNullOrEmpty() }
        } else {
            items = read(held, about)
            if (items.isEmpty()) return false
        }
        resize(place, touchable = true)
        if (DragPermit.mayHaveMoved && !Windows.open.containsKey(Kind.ORCA)) App.scope.launch {
            DragPermit.look()
            if (rect.w > 1 && search == null) place()?.let { if (it != rect) resize(it, touchable = true) }
        }
        return true
    }

    /**
     * Something is held over the widget's place, for the first time in this drag. Where another window lies on the widget
     * the original doesn't answer, and so this one isn't there either, until the panel is shown above everything else.
     * The panel is made ready while the VM looks, because each takes about as long as the other.
     */
    private fun ask() {
        val spot = from
        val window = Windows.open[Kind.ORCA]
        val asked = App.scope.async { if (window == null || spot != null) DragPermit.look(spot, covers = window == null) else null }
        search = asked
        prepare()
        App.scope.launch {
            val home = withTimeoutOrNull(PATIENCE) { asked.await() }
            if (search !== asked || dropped) return@launch
            if (spot != null && home != null && home.app == null) { // a folder
                clear()
                return@launch resize(Bounds(0, 0, 1, 1), touchable = false)
            }
            if (isIcon) items = home?.app?.let(::listOf) ?: read(held, about)
            covers = home?.covers.orEmpty()
            place()?.let { if (it != rect) resize(it, touchable = true) } // the widget was moved
            makeWay()
            if (inside && rect.has(at) && free) show() else clear() // the pointer may rest
        }
    }

    private fun makeWay() {
        val hidden = covers.orEmpty().takeIf { !shown && it.isNotEmpty() }
        rootSurfaceControl?.setTouchableRegion(hidden?.let {
            Region(0, 0, params.width, params.height).apply {
                it.forEach { r -> op(r.left - params.x, r.top - params.y, r.right - params.x, r.bottom - params.y, Region.Op.DIFFERENCE) }
            }
        })
    }

    private fun take(clip: ClipData?) {
        dropped = true
        val looking = search
        items = read(clip, about).ifEmpty { items }
        val act: (OrcaDrop) -> Unit = when {
            items.isEmpty() && from != null -> { { it.drop { listOfNotNull(looking?.await()?.app) } } }
            about?.hasMimeType(TAB) == true -> items.let { tabs -> { it.drop { tabs.map { tab -> tab.copy(name = DragPermit.titleOf(tab.address)) } } } }
            else -> items.let { all -> { it.drop(all) } }
        }
        if (drop == null) late = act
        show()
        drop?.let(act)
    }

    /** The system leaves the picture under the pointer to a window with this mark, where it would stay for seconds. */
    private fun takePicture(e: DragEvent) {
        runCatching {
            val picture = pictureOf(e) ?: return
            SurfaceControl.Transaction().use { it.reparent(picture, null).apply() }
            picture.release()
        }.onFailure { Log.w("orca", "picture stays: $it") }
    }

    /**
     * The event has no public way to its picture, but writes it into a parcel, with its name in the middle. How far
     * that is from the beginning shows a picture of our own.
     */
    private fun pictureOf(e: DragEvent): SurfaceControl? {
        val own = SurfaceControl.Builder().setName(PICTURE).build()
        val parcels = listOf<Parcelable>(own, e).map { Parcel.obtain().apply { it.writeToParcel(this, 0) } }
        try {
            val (before, name) = parcels.map(::nameIn)
            if (before < 0 || name < before) return null
            parcels[1].setDataPosition(name - before)
            return SurfaceControl.CREATOR.createFromParcel(parcels[1]).takeIf { it.isValid }
        } finally {
            parcels.forEach { it.recycle() }
            own.release()
        }
    }

    /** Where the name of the picture stands, in UTF-16; -1 without one. */
    private fun nameIn(parcel: Parcel): Int {
        val name = PICTURE.chunked(2) { it[0].code or (it[1].code shl 16) }
        return (parcel.dataSize() - name.size * Int.SIZE_BYTES downTo 0 step Int.SIZE_BYTES).firstOrNull { at ->
            parcel.setDataPosition(at)
            name.all { it == parcel.readInt() }
        } ?: -1
    }

    private fun label() = items.firstOrNull()?.let { it.name.ifEmpty { it.shortAddress } + if (items.size > 1) " 외 ${items.size - 1}개" else "" } ?: "앱"

    private fun Bounds.has(at: Pair<Int, Int>) = at.first / density >= x && at.first / density < x + w && at.second / density >= y && at.second / density < y + h

    // ---------------------------------------------------------------- the window
    private fun place(): Bounds? = Windows.open[Kind.ORCA]?.bounds() ?: Orca.widgetPlace?.takeIf { OrcaService.placed(context) }

    /** Composes the panel, but doesn't show it yet. */
    private fun prepare() {
        if (panel != null) return
        panel = ComposeView(context).also {
            it.visibility = INVISIBLE
            it.setContent {
                OrcaPanel(this) { ready ->
                    drop = ready
                    late?.invoke(ready) ?: if (shown && inside) ready.enter(label()) else Unit
                    late = null
                }
            }
            addView(it, LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT)
        }
    }

    private fun show() {
        if (shown) return
        prepare()
        shown = true
        panel?.visibility = VISIBLE
        if (inside) drop?.enter(label())
        makeWay()
        val from = since
        viewTreeObserver.registerFrameCommitCallback { Log.i("orca", "whale after ${SystemClock.uptimeMillis() - from} ms") }
    }

    private fun clear() {
        removeAllViews()
        panel = null
        shown = false
        drop = null
        late = null
        makeWay()
    }

    private fun restIn(ms: Long) {
        removeCallbacks(rest)
        postDelayed(rest, ms)
    }

    private fun rest() {
        search = null
        covers = null
        clear()
        held = null
        items = emptyList()
        from = null
        if (rect.w > 1) resize(Bounds(0, 0, 1, 1), touchable = false)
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
        private const val PICTURE = "drag surface"
        private const val INTERCEPT_DRAGS = 1 shl 31
        private const val SYSTEM_OVERLAY = 1 shl 3
        private const val IDLE = WindowParams.FLAG_NOT_FOCUSABLE or WindowParams.FLAG_NOT_TOUCH_MODAL or
            WindowParams.FLAG_LAYOUT_IN_SCREEN or WindowParams.FLAG_LAYOUT_NO_LIMITS or WindowParams.FLAG_HARDWARE_ACCELERATED
        private const val PATIENCE = 400L // for the VM's answer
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
