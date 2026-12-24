package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.App
import android.content.Context
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore

/** Window state and the settings only windows have. */
object Prefs {
    private val p by lazy { App.instance.getSharedPreferences("windows", Context.MODE_PRIVATE) }

    /** Everything the windows share with the home-screen widgets. */
    val store by lazy { WidgetSettingsStore(App.instance) }

    fun bounds(kind: Kind): Bounds? {
        if (!p.contains("${kind.name}.x")) return null
        fun v(k: String, d: Int) = p.getInt("${kind.name}.$k", d)
        return Bounds(v("x", 0), v("y", 0), v("w", kind.width), v("h", kind.height))
    }

    fun saveBounds(kind: Kind, b: Bounds) = p.edit()
        .putInt("${kind.name}.x", b.x).putInt("${kind.name}.y", b.y).putInt("${kind.name}.w", b.w).putInt("${kind.name}.h", b.h).apply()

    fun clearPosition(kind: Kind) = p.edit().remove("${kind.name}.x").remove("${kind.name}.y").apply()

    /** Android hides floating windows while the Files app is visible, and Orca takes folders from there. */
    fun topmost(kind: Kind) = (kind.parent ?: kind).let { p.getBoolean("${it.name}.topmost", it != Kind.ORCA) }
    fun setTopmost(kind: Kind, on: Boolean) = p.edit().putBoolean("${(kind.parent ?: kind).name}.topmost", on).apply()

    fun locked(kind: Kind) = p.getBoolean("${kind.name}.locked", false)
    fun setLocked(kind: Kind, on: Boolean) = p.edit().putBoolean("${kind.name}.locked", on).apply()

    /** How much of the Orca window's height is there for the bots. */
    var orcaLift: Int
        get() = p.getInt("ORCA.lift", 0)
        set(v) = p.edit().putInt("ORCA.lift", v).apply()

    var autostart: Boolean
        get() = p.getBoolean("autostart", false)
        set(v) = p.edit().putBoolean("autostart", v).apply()
}
