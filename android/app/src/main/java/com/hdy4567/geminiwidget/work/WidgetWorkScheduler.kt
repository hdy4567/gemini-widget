package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import java.util.concurrent.TimeUnit

object WidgetWorkScheduler {
    private const val EARTH_PERIODIC_WORK = "earth_widget_periodic_update"
    private const val EARTH_IMMEDIATE_WORK = "earth_widget_immediate_update"
    private const val PHOTO_PERIODIC_WORK = "photo_widget_periodic_update"
    private const val PHOTO_IMMEDIATE_WORK = "photo_widget_immediate_update"
    private const val HIDE_CONTROLS_WORK = "hide_widget_controls"

    fun hideControlsLater(context: Context) {
        val req = OneTimeWorkRequestBuilder<HideControlsWorker>().setInitialDelay(6, TimeUnit.SECONDS).build()
        WorkManager.getInstance(context).enqueueUniqueWork(HIDE_CONTROLS_WORK, ExistingWorkPolicy.REPLACE, req)
    }

    fun ensurePeriodicSchedules(context: Context, store: WidgetSettingsStore) {
        scheduleEarthPeriodic(context, store.earthIntervalMinutes)
        schedulePhotoPeriodic(context, store.photoIntervalMinutes)
    }

    fun scheduleEarthPeriodic(context: Context, intervalMinutes: Long) {
        val clamped = intervalMinutes.coerceAtLeast(15L)
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
        val req = PeriodicWorkRequestBuilder<EarthUpdateWorker>(clamped, TimeUnit.MINUTES)
            .setConstraints(constraints)
            .build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            EARTH_PERIODIC_WORK,
            ExistingPeriodicWorkPolicy.UPDATE,
            req,
        )
    }

    fun enqueueEarthRefreshNow(context: Context, rerenderOnly: Boolean = false) {
        val req = OneTimeWorkRequestBuilder<EarthUpdateWorker>()
            .setInputData(workDataOf(EarthUpdateWorker.KEY_RERENDER_ONLY to rerenderOnly))
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            EARTH_IMMEDIATE_WORK,
            ExistingWorkPolicy.REPLACE,
            req,
        )
    }

    fun schedulePhotoPeriodic(context: Context, intervalMinutes: Long) {
        val clamped = intervalMinutes.coerceAtLeast(15L)
        val req = PeriodicWorkRequestBuilder<PhotoUpdateWorker>(clamped, TimeUnit.MINUTES).build()
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            PHOTO_PERIODIC_WORK,
            ExistingPeriodicWorkPolicy.UPDATE,
            req,
        )
    }

    fun enqueuePhotoStep(context: Context, delta: Int) {
        val req = OneTimeWorkRequestBuilder<PhotoUpdateWorker>()
            .setInputData(workDataOf(PhotoUpdateWorker.KEY_DELTA to delta))
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(
            PHOTO_IMMEDIATE_WORK,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            req,
        )
    }
}
