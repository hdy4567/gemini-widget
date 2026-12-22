package com.hdy4567.geminiwidget.work

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.hdy4567.geminiwidget.widget.earth.EarthGlanceWidget
import com.hdy4567.geminiwidget.widget.photo.PhotoGlanceWidget
import com.hdy4567.geminiwidget.widget.refreshAll

/** Puts the floating buttons away again, like moving the mouse off a desktop widget. */
class HideControlsWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        EarthGlanceWidget().refreshAll(applicationContext, controls = false)
        PhotoGlanceWidget().refreshAll(applicationContext, controls = false)
        return Result.success()
    }
}
