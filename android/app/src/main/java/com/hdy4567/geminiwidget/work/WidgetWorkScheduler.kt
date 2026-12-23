package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.ListenableWorker
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequest
import androidx.work.WorkManager
import com.hdy4567.geminiwidget.window.Kind
import java.util.concurrent.TimeUnit

object WidgetWorkScheduler {
    private const val HIDE_CONTROLS_WORK = "hide_widget_controls"
    private const val EARTH_NOW_WORK = "earth_widget_now"
    private const val EVERY_MIN = 15L // the shortest Android allows

    private fun name(kind: Kind) = "${kind.name.lowercase()}_widget_periodic"

    /** Only a widget that is showing its own cards gets woken up. */
    fun schedule(context: Context, kind: Kind, live: Boolean) {
        val worker: Class<out ListenableWorker> = when (kind) {
            Kind.PHOTO -> PhotoUpdateWorker::class.java
            Kind.EARTH -> EarthUpdateWorker::class.java
            else -> return
        }
        val work = WorkManager.getInstance(context)
        if (!live) {
            work.cancelUniqueWork(name(kind))
            return
        }
        val request = PeriodicWorkRequest.Builder(worker, EVERY_MIN, TimeUnit.MINUTES).setInitialDelay(EVERY_MIN, TimeUnit.MINUTES)
        if (kind == Kind.EARTH) request.setConstraints(online())
        work.enqueueUniquePeriodicWork(name(kind), ExistingPeriodicWorkPolicy.KEEP, request.build())
    }

    private fun online() = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    fun fetchEarthNow(context: Context) {
        val request = OneTimeWorkRequestBuilder<EarthUpdateWorker>().setConstraints(online()).build()
        WorkManager.getInstance(context).enqueueUniqueWork(EARTH_NOW_WORK, ExistingWorkPolicy.KEEP, request)
    }

    fun hideControlsLater(context: Context) {
        val request = OneTimeWorkRequestBuilder<HideControlsWorker>().setInitialDelay(6, TimeUnit.SECONDS).build()
        WorkManager.getInstance(context).enqueueUniqueWork(HIDE_CONTROLS_WORK, ExistingWorkPolicy.REPLACE, request)
    }
}
