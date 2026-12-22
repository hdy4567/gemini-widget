package com.hdy4567.geminiwidget.widget.photo

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.ContentScale
import androidx.glance.layout.Row
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.glance.layout.width
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoStorageManager
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.PhotoConfigActivity
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class PhotoWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = PhotoGlanceWidget()
}

class PhotoGlanceWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val store = WidgetSettingsStore(context)
        val cache = WidgetCacheManager(context)
        val storage = PhotoStorageManager(context, cache)
        val photos = storage.listCachedPhotos()
        val rendered: Bitmap? = if (photos.isNotEmpty()) {
            cache.loadBitmap(cache.photoCurrentRenderedFile)
        } else {
            null
        }

        provideContent {
            PhotoWidgetContent(
                context = context,
                bitmap = rendered,
                currentIndex = store.photoCurrentIndex,
                totalCount = photos.size,
                paused = store.photoPaused,
            )
        }
    }
}

@Composable
private fun PhotoWidgetContent(
    context: Context,
    bitmap: Bitmap?,
    currentIndex: Int,
    totalCount: Int,
    paused: Boolean,
) {
    val openConfig = Intent(context, PhotoConfigActivity::class.java)

    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(ColorProvider(Color(0xFF1F242D)))
            .cornerRadius(20.dp),
    ) {
        if (bitmap != null) {
            Image(
                provider = ImageProvider(bitmap),
                contentDescription = "Photo Frame Widget",
                contentScale = ContentScale.Fit,
                modifier = GlanceModifier
                    .fillMaxSize()
                    .clickable(actionStartActivity(openConfig)),
            )
        } else {
            Column(
                modifier = GlanceModifier
                    .fillMaxSize()
                    .clickable(actionStartActivity(openConfig))
                    .padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text("🖼", style = TextStyle(fontSize = 26.sp))
                Spacer(modifier = GlanceModifier.height(8.dp))
                Text(
                    text = "탭하여 사진을 선택하세요",
                    style = TextStyle(color = ColorProvider(Color(0xFFECEFF4)), fontSize = 13.sp),
                )
            }
        }

        // Top-right config button
        Row(
            modifier = GlanceModifier.fillMaxWidth().padding(8.dp),
            horizontalAlignment = Alignment.End,
        ) {
            PhotoPill("🎨", actionStartActivity(openConfig))
        }

        // Bottom playback controls when photos exist
        if (totalCount > 0) {
            Column(
                modifier = GlanceModifier.fillMaxSize().padding(bottom = 8.dp),
                verticalAlignment = Alignment.Bottom,
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Row(
                    modifier = GlanceModifier
                        .background(ColorProvider(Color(0xBB141820)))
                        .cornerRadius(14.dp)
                        .padding(horizontal = 8.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "${(currentIndex % totalCount) + 1}/$totalCount",
                        style = TextStyle(color = ColorProvider(Color(0xFF9AA5B1)), fontSize = 10.sp),
                    )
                    Spacer(modifier = GlanceModifier.width(8.dp))
                    PhotoControl("◀", actionRunCallback<PrevPhotoAction>())
                    Spacer(modifier = GlanceModifier.width(6.dp))
                    PhotoControl(if (paused) "▶" else "⏸", actionRunCallback<TogglePausePhotoAction>())
                    Spacer(modifier = GlanceModifier.width(6.dp))
                    PhotoControl("▶", actionRunCallback<NextPhotoAction>())
                }
            }
        }
    }
}

@Composable
private fun PhotoPill(label: String, onClick: androidx.glance.action.Action) {
    Box(
        modifier = GlanceModifier
            .background(ColorProvider(Color(0xAA141820)))
            .cornerRadius(10.dp)
            .clickable(onClick)
            .padding(horizontal = 7.dp, vertical = 4.dp),
    ) {
        Text(text = label, style = TextStyle(color = ColorProvider(Color(0xFFD8DEE9)), fontSize = 11.sp))
    }
}

@Composable
private fun PhotoControl(label: String, onClick: androidx.glance.action.Action) {
    Box(
        modifier = GlanceModifier
            .clickable(onClick)
            .padding(horizontal = 4.dp, vertical = 2.dp),
    ) {
        Text(text = label, style = TextStyle(color = ColorProvider(Color(0xFFECEFF4)), fontSize = 11.sp))
    }
}

class NextPhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        WidgetWorkScheduler.enqueuePhotoStep(context, delta = 1)
    }
}

class PrevPhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        WidgetWorkScheduler.enqueuePhotoStep(context, delta = -1)
    }
}

class TogglePausePhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        val store = WidgetSettingsStore(context)
        store.photoPaused = !store.photoPaused
        PhotoGlanceWidget().update(context, glanceId)
    }
}
