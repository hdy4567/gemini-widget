package com.hdy4567.geminiwidget.googlebook

import android.content.Context
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore

/** Window state and the settings the home-screen widgets do not have. */
object Prefs {
    private val p by lazy { App.instance.getSharedPreferences("windows", Context.MODE_PRIVATE) }

    /** API key, memos, address, stub and frame: same store class as the widget app. */
    val store by lazy { WidgetSettingsStore(App.instance) }

    fun bounds(kind: Kind): Bounds? {
        if (!p.contains("${kind.name}.x")) return null
        fun v(k: String, d: Int) = p.getInt("${kind.name}.$k", d)
        return Bounds(v("x", 0), v("y", 0), v("w", kind.width), v("h", kind.height))
    }

    fun saveBounds(kind: Kind, b: Bounds) = p.edit()
        .putInt("${kind.name}.x", b.x).putInt("${kind.name}.y", b.y).putInt("${kind.name}.w", b.w).putInt("${kind.name}.h", b.h).apply()

    fun clearPosition(kind: Kind) = p.edit().remove("${kind.name}.x").remove("${kind.name}.y").apply()

    fun topmost(kind: Kind) = p.getBoolean("${(kind.parent ?: kind).name}.topmost", true)
    fun setTopmost(kind: Kind, on: Boolean) = p.edit().putBoolean("${(kind.parent ?: kind).name}.topmost", on).apply()

    fun locked(kind: Kind) = p.getBoolean("${kind.name}.locked", false)
    fun setLocked(kind: Kind, on: Boolean) = p.edit().putBoolean("${kind.name}.locked", on).apply()

    var photoIntervalSec: Int
        get() = p.getInt("photo.interval", 10)
        set(v) = p.edit().putInt("photo.interval", v).apply()

    var autostart: Boolean
        get() = p.getBoolean("autostart", false)
        set(v) = p.edit().putBoolean("autostart", v).apply()

    const val EARTH_INTERVAL_SEC = 30
}
