package com.hdy4567.geminiwidget.widget

import android.content.Context
import androidx.compose.ui.unit.DpSize
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.glance.GlanceId
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.state.updateAppWidgetState
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler
import kotlin.math.max
import kotlin.math.min

/** Bumped on every refresh: a running Glance session only recomposes when its state changes. */
val REVISION = longPreferencesKey("revision")

/** The desktop widgets show their buttons on hover; here a tap shows them for a few seconds. */
val CONTROLS = booleanPreferencesKey("controls")

suspend fun GlanceAppWidget.refresh(context: Context, id: GlanceId, controls: Boolean? = null) {
    updateAppWidgetState(context, id) { prefs ->
        prefs[REVISION] = (prefs[REVISION] ?: 0L) + 1
        if (controls != null) prefs[CONTROLS] = controls
    }
    update(context, id)
}

suspend fun GlanceAppWidget.refreshAll(context: Context, controls: Boolean? = null) {
    GlanceAppWidgetManager(context).getGlanceIds(javaClass).forEach { refresh(context, it, controls) }
}

suspend fun GlanceAppWidget.toggleControls(context: Context, id: GlanceId) {
    var shown = false
    updateAppWidgetState(context, id) { prefs ->
        shown = !(prefs[CONTROLS] ?: false)
        prefs[CONTROLS] = shown
    }
    update(context, id)
    if (shown) WidgetWorkScheduler.hideControlsLater(context)
}

/** Card size in the desktop widgets' pixels (= dp) and the resolution to draw it at. */
class CardSize(val width: Int, val height: Int, val scale: Float) {
    companion object {
        private const val MAX_BITMAP_PX = 1200f

        fun of(context: Context, size: DpSize, margin: Int = 0): CardSize {
            val w = max(120, size.width.value.toInt() - margin)
            val h = max(100, size.height.value.toInt() - margin)
            val density = context.resources.displayMetrics.density
            return CardSize(w, h, min(max(1.5f, density), MAX_BITMAP_PX / max(w, h)))
        }
    }
}
