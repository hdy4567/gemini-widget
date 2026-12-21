package com.hdy4567.geminiwidget

import android.app.Application
import androidx.work.Configuration
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class GeminiWidgetApplication : Application(), Configuration.Provider {
    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder()
            .setMinimumLoggingLevel(android.util.Log.INFO)
            .build()

    override fun onCreate() {
        super.onCreate()
        val store = WidgetSettingsStore(this)
        WidgetWorkScheduler.ensurePeriodicSchedules(this, store)
    }
}
