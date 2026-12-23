package com.hdy4567.geminiwidget.window

import android.annotation.SuppressLint
import android.app.Service
import android.content.Context
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.view.Display
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.widget.FrameLayout
import androidx.compose.ui.platform.ComposeView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleRegistry
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.lifecycle.setViewTreeViewModelStoreOwner
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import kotlin.math.roundToInt

/** Borderless always-on-top window with a see-through background, like the Tk originals. */
class FloatingWindow(service: Service, override val kind: Kind) : WindowHost, SavedStateRegistryOwner, ViewModelStoreOwner {
    private val context: Context = service
        .createDisplayContext(service.getSystemService(DisplayManager::class.java).getDisplay(Display.DEFAULT_DISPLAY))
        .createWindowContext(LayoutParams.TYPE_APPLICATION_OVERLAY, null)
    private val manager = context.getSystemService(WindowManager::class.java)
    private val density = context.resources.displayMetrics.density
    private var rect = Windows.startBounds(kind)

    private val registry = LifecycleRegistry(this)
    private val saved = SavedStateRegistryController.create(this)
    override val lifecycle: Lifecycle get() = registry
    override val savedStateRegistry get() = saved.savedStateRegistry
    override val viewModelStore = ViewModelStore()

    private val params = LayoutParams(
        0, 0, LayoutParams.TYPE_APPLICATION_OVERLAY,
        LayoutParams.FLAG_NOT_FOCUSABLE or LayoutParams.FLAG_NOT_TOUCH_MODAL or LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH or
            LayoutParams.FLAG_HARDWARE_ACCELERATED,
        PixelFormat.TRANSLUCENT,
    ).apply {
        gravity = Gravity.TOP or Gravity.LEFT
        title = "Gemini Widgets ${kind.title}"
        softInputMode = LayoutParams.SOFT_INPUT_ADJUST_NOTHING
        windowAnimations = 0
        if (kind == Kind.GEMINI) alpha = 0.98f
    }

    /**
     * An overlay that can take the keyboard keeps it from every app below, so text windows only
     * hold the focus from the click into them until the next click elsewhere. Android reports
     * outside clicks only to windows above the clicked one, hence [focus] clears the others itself.
     */
    private val root = object : FrameLayout(context) {
        @SuppressLint("ClickableViewAccessibility")
        override fun dispatchTouchEvent(e: MotionEvent): Boolean {
            if (e.actionMasked == MotionEvent.ACTION_OUTSIDE) setFocus(false)
            if (e.actionMasked == MotionEvent.ACTION_DOWN) focus()
            return super.dispatchTouchEvent(e)
        }

        override fun dispatchKeyEvent(e: KeyEvent): Boolean {
            if (e.keyCode == KeyEvent.KEYCODE_ESCAPE || e.keyCode == KeyEvent.KEYCODE_BACK) {
                if (e.action == KeyEvent.ACTION_UP) Windows.hide(kind)
                return true
            }
            return super.dispatchKeyEvent(e)
        }
    }

    override val floating = true
    private var added = false

    fun open(focus: Boolean) {
        Windows.opening(kind)
        saved.performRestore(null)
        registry.currentState = Lifecycle.State.CREATED
        root.setViewTreeLifecycleOwner(this)
        root.setViewTreeViewModelStoreOwner(this)
        root.setViewTreeSavedStateRegistryOwner(this)
        root.addView(ComposeView(context).apply { setContent { Panel(this@FloatingWindow) } })
        apply()
        manager.addView(root, params)
        added = true
        registry.currentState = Lifecycle.State.RESUMED
        Windows.opened(this)
        if (focus) focus()
    }

    override fun dismiss() {
        registry.currentState = Lifecycle.State.DESTROYED
        viewModelStore.clear()
        added = false
        manager.removeViewImmediate(root)
    }

    fun focus() {
        Windows.open.values.forEach { if (it is FloatingWindow && it !== this) it.setFocus(false) }
        if (kind.takesText) setFocus(true)
    }

    private fun setFocus(on: Boolean) {
        val flags = if (on) params.flags and LayoutParams.FLAG_NOT_FOCUSABLE.inv() else params.flags or LayoutParams.FLAG_NOT_FOCUSABLE
        if (flags == params.flags) return
        params.flags = flags
        update()
    }

    private fun apply() {
        params.x = (rect.x * density).roundToInt()
        params.y = (rect.y * density).roundToInt()
        params.width = (rect.w * density).roundToInt()
        params.height = (rect.h * density).roundToInt()
    }

    private fun update() {
        if (added) manager.updateViewLayout(root, params)
    }

    override fun bounds() = rect

    override fun moveTo(x: Int, y: Int) {
        rect = rect.copy(x = x, y = y)
        apply()
        update()
    }

    override fun resizeTo(w: Int, h: Int) {
        rect = rect.copy(w = w.coerceIn(kind.minW, kind.maxW), h = h.coerceIn(kind.minH, kind.maxH))
        apply()
        update()
    }

    override fun settle() {
        if (kind.parent == null) Prefs.saveBounds(kind, rect)
    }
}
