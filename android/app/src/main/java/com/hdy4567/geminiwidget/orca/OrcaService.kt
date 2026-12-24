package com.hdy4567.geminiwidget.orca

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.util.Log
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.ui.MainActivity
import com.hdy4567.geminiwidget.widget.orca.OrcaGlanceWidget
import com.hdy4567.geminiwidget.widget.orca.OrcaWidgetReceiver
import com.hdy4567.geminiwidget.widget.refreshAll
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlin.math.min

/**
 * Shows changes made in Orca within seconds. It has one request open that the VM only answers when something has
 * changed, so it sleeps nearly all the time; with the screen off it asks nothing.
 */
class OrcaService : Service() {
    private var job: Job? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startInForeground()
        if (job?.isActive != true) job = App.scope.launch { follow() }
        return START_STICKY
    }

    private suspend fun follow() {
        var pause = 0L
        var drawn = Orca.hour
        while (wanted(this)) {
            App.tick(pause)
            pause = if (Orca.sync(wait = true)) 0 else min(60_000, pause * 2 + 5_000)
            if (Orca.hour != drawn) { // a new sky
                drawn = Orca.hour
                OrcaGlanceWidget().refreshAll(this)
            }
        }
        stopSelf()
    }

    override fun onDestroy() {
        job?.cancel()
        super.onDestroy()
    }

    private fun startInForeground() {
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel(CHANNEL, "Orca 위젯", NotificationManager.IMPORTANCE_MIN))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(this, CHANNEL).setSmallIcon(R.drawable.ic_gemini_widget)
            .setContentTitle("Orca 보드를 보고 있어요").setContentIntent(open).setOngoing(true).build()
        if (Build.VERSION.SDK_INT >= 34) startForeground(2, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE) else startForeground(2, n)
    }

    companion object {
        private const val CHANNEL = "orca"

        fun placed(context: Context) = AppWidgetManager.getInstance(context)
            .getAppWidgetIds(ComponentName(context, OrcaWidgetReceiver::class.java)).isNotEmpty()

        private fun wanted(context: Context) = Orca.key.isNotEmpty() && placed(context)

        /** Android refuses this now and then while the app is in the background; the next tap on the widget brings it back. */
        fun start(context: Context) {
            if (!wanted(context)) return
            try {
                context.startForegroundService(Intent(context, OrcaService::class.java))
            } catch (e: IllegalStateException) {
                Log.w("orca", "not allowed to start now")
            }
        }

        fun stop(context: Context) = context.stopService(Intent(context, OrcaService::class.java))
    }
}
