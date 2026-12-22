package com.hdy4567.geminiwidget.googlebook

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder

/** Keeps the windows alive. Its notification plays the part of the Windows tray icon. */
class WindowService : Service() {
    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startInForeground()
        when (intent?.action) {
            SHOW -> intent.getStringExtra(KIND)?.let { name ->
                val kind = Kind.valueOf(name)
                val now = Windows.open[kind]
                if (now is FloatingWindow) now.focus() else FloatingWindow(this, kind).open(intent.getBooleanExtra(FOCUS, false))
            }
            SHOW_ALL -> Windows.showAll()
            HIDE_ALL -> Windows.hideAll()
            QUIT -> Windows.quit()
        }
        return START_NOT_STICKY
    }

    private fun startInForeground() {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel(CHANNEL, "위젯 창", NotificationManager.IMPORTANCE_LOW))
        fun action(name: String) = PendingIntent.getForegroundService(
            this, name.hashCode(), Intent(this, WindowService::class.java).setAction(name), PendingIntent.FLAG_IMMUTABLE,
        )
        val n = Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_gemini_widget)
            .setContentTitle("Gemini 위젯")
            .setContentText("누르면 위젯 창을 모두 엽니다")
            .setContentIntent(action(SHOW_ALL))
            .setOngoing(true)
            .addAction(Notification.Action.Builder(null, "모두 열기", action(SHOW_ALL)).build())
            .addAction(Notification.Action.Builder(null, "숨기기", action(HIDE_ALL)).build())
            .addAction(Notification.Action.Builder(null, "완전 종료", action(QUIT)).build())
            .build()
        if (Build.VERSION.SDK_INT >= 34) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE) else startForeground(1, n)
    }

    companion object {
        private const val CHANNEL = "windows"
        private const val SHOW = "show"
        private const val SHOW_ALL = "show_all"
        private const val HIDE_ALL = "hide_all"
        private const val QUIT = "quit"
        private const val KIND = "kind"
        private const val FOCUS = "focus"

        fun start(kind: Kind?, focus: Boolean) {
            val i = Intent(App.instance, WindowService::class.java)
            if (kind != null) i.setAction(SHOW).putExtra(KIND, kind.name).putExtra(FOCUS, focus)
            App.instance.startForegroundService(i)
        }

        fun stop() = App.instance.stopService(Intent(App.instance, WindowService::class.java))
    }
}
