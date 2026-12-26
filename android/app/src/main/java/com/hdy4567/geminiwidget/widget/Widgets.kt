package com.hdy4567.geminiwidget.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.BroadcastReceiver
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.state.getAppWidgetState
import androidx.glance.state.PreferencesGlanceStateDefinition
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.widget.earth.EarthGlanceWidget
import com.hdy4567.geminiwidget.widget.earth.EarthWidgetReceiver
import com.hdy4567.geminiwidget.widget.gemini.GeminiGlanceWidget
import com.hdy4567.geminiwidget.widget.gemini.GeminiWidgetReceiver
import com.hdy4567.geminiwidget.widget.orca.OrcaGlanceWidget
import com.hdy4567.geminiwidget.widget.orca.OrcaWidget
import com.hdy4567.geminiwidget.widget.orca.OrcaWidgetReceiver
import com.hdy4567.geminiwidget.widget.photo.PhotoGlanceWidget
import com.hdy4567.geminiwidget.widget.photo.PhotoWidgetReceiver
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.Windows
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/**
 * The home-screen side of a window. One rule keeps the two from running at once: a widget rests
 * while its window is open and takes over when it closes. Nothing about it is stored, so a killed
 * app cannot leave the wrong one running.
 */
object Widgets {
    private fun receiver(kind: Kind): Class<out GlanceAppWidgetReceiver> = when (kind) {
        Kind.PHOTO -> PhotoWidgetReceiver::class.java
        Kind.EARTH -> EarthWidgetReceiver::class.java
        Kind.ORCA -> OrcaWidgetReceiver::class.java
        else -> GeminiWidgetReceiver::class.java
    }

    private fun widget(kind: Kind): GlanceAppWidget = when (kind) {
        Kind.PHOTO -> PhotoGlanceWidget()
        Kind.EARTH -> EarthGlanceWidget()
        Kind.ORCA -> OrcaGlanceWidget()
        else -> GeminiGlanceWidget()
    }

    fun placed(context: Context, kind: Kind) =
        AppWidgetManager.getInstance(context).getAppWidgetIds(ComponentName(context, receiver(kind))).isNotEmpty()

    fun live(context: Context, kind: Kind) = placed(context, kind) && !Windows.open.containsKey(kind)

    suspend fun refresh(context: Context, kind: Kind) = if (kind == Kind.ORCA) OrcaWidget.draw(context) else widget(kind).refreshAll(context)

    /** After anything that decides who shows the cards, or what is on them. */
    fun changed(kind: Kind) {
        val app = App.instance
        App.scope.launch(Dispatchers.Default) {
            WidgetWorkScheduler.schedule(app, kind, live(app, kind))
            if (placed(app, kind)) refresh(app, kind)
        }
    }

    /** 🖥: hands the window over to the home screen. The window stays until a widget is there. */
    fun pin(kind: Kind) {
        val app = App.instance
        if (placed(app, kind)) return Windows.hide(kind, toWidget = true)
        val done = PendingIntent.getBroadcast(
            app, kind.ordinal, Intent(app, PinnedReceiver::class.java).setData(Uri.parse("pinned://${kind.name}")),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val awm = AppWidgetManager.getInstance(app)
        val asked = awm.isRequestPinAppWidgetSupported &&
            runCatching { awm.requestPinAppWidget(ComponentName(app, receiver(kind)), null, done) }.getOrDefault(false)
        if (!asked) Toast.makeText(app, "홈 화면을 길게 눌러 위젯 목록에서 추가해 주세요", Toast.LENGTH_LONG).show()
    }

    suspend fun hideControls(context: Context) {
        for (kind in listOf(Kind.PHOTO, Kind.EARTH)) {
            val widget = widget(kind)
            for (id in GlanceAppWidgetManager(context).getGlanceIds(widget.javaClass)) {
                if (getAppWidgetState(context, PreferencesGlanceStateDefinition, id)[CONTROLS] == true) widget.refresh(context, id, controls = false)
            }
        }
    }
}

/** The launcher added the widget that [Widgets.pin] asked for. */
class PinnedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        Kind.entries.firstOrNull { it.name.equals(intent.data?.host, ignoreCase = true) }?.let { Windows.hide(it, toWidget = true) }
    }
}

/** Starts and stops the updates when the user adds the first widget of a kind or removes the last. */
abstract class CardWidgetReceiver(private val kind: Kind) : GlanceAppWidgetReceiver() {
    override fun onEnabled(context: Context) {
        super.onEnabled(context)
        WidgetWorkScheduler.schedule(context, kind, Widgets.live(context, kind))
    }

    override fun onDisabled(context: Context) {
        super.onDisabled(context)
        WidgetWorkScheduler.schedule(context, kind, false)
    }
}
