package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.App
import android.app.ActivityOptions
import android.content.Intent
import android.graphics.Rect
import android.net.Uri
import android.provider.Settings
import android.util.DisplayMetrics
import android.view.WindowManager
import androidx.compose.runtime.mutableStateMapOf
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.widget.Widgets

/** What a window's content may ask of the window it lives in. */
interface WindowHost {
    val kind: Kind

    /** Floating window: the app moves and sizes it. Otherwise the system's title bar does. */
    val floating: Boolean
    fun bounds(): Bounds
    fun moveTo(x: Int, y: Int)
    fun resizeTo(w: Int, h: Int)
    fun settle()

    /** Takes the window off the screen. Use [Windows.hide] to close one. */
    fun dismiss()
}

/** Opens, hides and switches windows. */
object Windows {
    private val app get() = App.instance

    /** Windows on screen, whichever way they are hosted. */
    val open = mutableStateMapOf<Kind, WindowHost>()

    val canFloat get() = Settings.canDrawOverlays(app)

    fun screen(): Pair<Int, Int> {
        val b = app.getSystemService(WindowManager::class.java).maximumWindowMetrics.bounds
        val d = density()
        return (b.width() / d).toInt() to (b.height() / d).toInt()
    }

    fun density(): Float = app.resources.displayMetrics.density.takeIf { it > 0 } ?: (DisplayMetrics.DENSITY_DEFAULT / 160f)

    /** Saved place, the desktop's default arrangement, or beside the parent window. */
    fun startBounds(kind: Kind): Bounds {
        val (sw, sh) = screen()
        val parent = kind.parent?.let { open[it]?.bounds() ?: startBounds(it) }
        if (parent != null) {
            val gap = if (kind == Kind.API_KEY) return Bounds(max0(parent.x - 30, sw - kind.width), max0(parent.y + 20, sh - kind.height), kind.width, kind.height) else 10
            val x = if (parent.x > kind.width + gap) parent.x - kind.width - gap else parent.x + parent.w + gap
            return Bounds(max0(x, sw - kind.width), max0(parent.y, sh - kind.height), kind.width, kind.height)
        }
        val saved = Prefs.bounds(kind)
        val w = (saved?.w ?: kind.width).coerceIn(kind.minW, kind.maxW)
        val h = (saved?.h ?: kind.height).coerceIn(kind.minH, kind.maxH)
        val (x, y) = saved?.let { it.x to it.y } ?: DefaultLayout.position(kind, sw, sh)
        return Bounds(max0(x, sw - w), max0(y, sh - h), w, h)
    }

    private fun max0(v: Int, hi: Int) = v.coerceIn(0, hi.coerceAtLeast(0))

    fun show(kind: Kind, focus: Boolean = true) {
        if (floats(kind)) WindowService.start(kind, focus) else openActivity(kind)
    }

    /** Answers, memos and the key open the way their parent did, also when that was a popup of the widget. */
    private fun floats(kind: Kind) = canFloat && (open[kind.parent]?.floating ?: Prefs.topmost(kind))

    private fun openActivity(kind: Kind) {
        val b = startBounds(kind)
        val d = density()
        val rect = Rect((b.x * d).toInt(), (b.y * d).toInt(), ((b.x + b.w) * d).toInt(), ((b.y + b.h) * d).toInt())
        app.startActivity(
            Intent(app, PanelActivity::class.java).setData(Uri.parse("window://${kind.name}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            ActivityOptions.makeBasic().setLaunchBounds(rect).toBundle(),
        )
    }

    fun showAll(skipPlaced: Boolean = false) =
        Kind.MAIN.filterNot { skipPlaced && Widgets.placed(app, it) }.forEach { show(it, focus = false) }

    /** Picks up where the home-screen widget is, before the window draws anything. */
    fun opening(kind: Kind) {
        if (kind == Kind.PHOTO) PhotoState.resume()
    }

    /** The newest window of a kind replaces the one before: a widget's popup and a floating window never show side by side. */
    fun opened(host: WindowHost) {
        val before = open.put(host.kind, host)
        if (before != null && before !== host) {
            before.dismiss()
            if (open.values.none { it.floating }) WindowService.leave(keepNotice = true)
        }
        if (host.kind.hasWidgetOfItsOwn) Widgets.changed(host.kind)
        if (host.kind == Kind.ORCA) Orca.follow()
    }

    /** [toWidget]: the home screen shows it from now on, so the notification is not needed either. */
    fun closed(kind: Kind, toWidget: Boolean = false) {
        when (kind) {
            Kind.EARTH -> EarthState.park() // tells the widget when the places are saved
            Kind.PHOTO, Kind.ORCA -> Widgets.changed(kind)
            else -> Unit
        }
        if (open.values.none { it.floating }) WindowService.leave(keepNotice = !toWidget)
    }

    fun hide(kind: Kind, toWidget: Boolean = false) {
        Kind.entries.filter { it.parent == kind }.forEach { hide(it) }
        val host = open.remove(kind) ?: return
        host.dismiss()
        closed(kind, toWidget)
    }

    fun hideAll() = Kind.MAIN.forEach { hide(it) }

    fun toggle(kind: Kind) = if (open.containsKey(kind)) hide(kind) else show(kind)

    /** 📌: a floating window that stays on top, or an ordinary app window. */
    fun setTopmost(kind: Kind, on: Boolean): Boolean {
        if (on && !canFloat) {
            app.startActivity(
                Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:${app.packageName}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
            return false
        }
        Prefs.setTopmost(kind, on)
        hide(kind)
        show(kind)
        return true
    }

    fun resetPosition(kind: Kind) {
        Prefs.clearPosition(kind)
        val host = open[kind] ?: return
        val (sw, sh) = screen()
        val (x, y) = DefaultLayout.position(kind, sw, sh)
        host.moveTo(x, y)
        host.settle()
    }

    fun quit() {
        hideAll()
        WindowService.leave(keepNotice = false)
        WindowService.removeNotice()
    }
}
