package com.hdy4567.geminiwidget

import android.app.Application
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.res.Configuration
import android.net.Uri
import android.os.PowerManager
import com.hdy4567.geminiwidget.core.render.CardFonts
import com.hdy4567.geminiwidget.orca.Orca
import com.hdy4567.geminiwidget.orca.OrcaService
import com.hdy4567.geminiwidget.widget.isWide
import com.hdy4567.geminiwidget.window.Prefs
import com.hdy4567.geminiwidget.window.Windows
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class App : Application() {
    private var wide = true

    override fun onCreate() {
        super.onCreate()
        instance = this
        wide = isWide(this)
        CardFonts.init(this)
    }

    /** The Orca widget is only drawn for the way the screen is held. */
    override fun onConfigurationChanged(config: Configuration) {
        super.onConfigurationChanged(config)
        if (isWide(this) == wide) return
        wide = !wide
        scope.launch { Orca.redraw() }
    }

    companion object {
        lateinit var instance: App
            private set
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

        fun openUrl(url: String) = runCatching {
            instance.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }

        /** A slideshow tick: [ms] of waiting, then on until somebody can see the screen, or [anyway]. */
        suspend fun tick(ms: Long, anyway: () -> Boolean = { false }) {
            delay(ms)
            val power = instance.getSystemService(PowerManager::class.java)
            while (!power.isInteractive && !anyway()) delay(1000)
        }
    }
}

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        OrcaService.start(context) // these are the moments in which Android allows it
        if (intent.action == Intent.ACTION_BOOT_COMPLETED && Prefs.autostart) Windows.showAll(skipPlaced = true)
    }
}
