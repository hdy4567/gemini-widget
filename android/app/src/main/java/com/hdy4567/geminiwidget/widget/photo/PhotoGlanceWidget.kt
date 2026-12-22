package com.hdy4567.geminiwidget.widget.photo

import android.content.Context
import android.content.Intent
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.Preferences
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.LocalSize
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.ContentScale
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.padding
import androidx.glance.text.Text
import androidx.glance.text.TextAlign
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoCardComposer
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.PhotoConfigActivity
import com.hdy4567.geminiwidget.widget.CONTROLS
import com.hdy4567.geminiwidget.widget.CardSize
import com.hdy4567.geminiwidget.widget.Pill
import com.hdy4567.geminiwidget.widget.PillButton
import com.hdy4567.geminiwidget.widget.REVISION
import com.hdy4567.geminiwidget.widget.refresh
import com.hdy4567.geminiwidget.widget.toggleControls
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class PhotoWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = PhotoGlanceWidget()
}

class PhotoGlanceWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        provideContent { PhotoWidgetContent() }
    }
}

@Composable
private fun PhotoWidgetContent() {
    val context = LocalContext.current
    val size = LocalSize.current
    val prefs = currentState<Preferences>()
    val dims = CardSize.of(context, size, margin = 8)
    val card = remember(prefs[REVISION], size) { PhotoCardComposer(context).compose(dims.width, dims.height, dims.scale) }
    val openConfig = actionStartActivity(Intent(context, PhotoConfigActivity::class.java))

    if (card == null) {
        Box(
            modifier = GlanceModifier.fillMaxSize().background(ColorProvider(Color(0xFF1F242D))).clickable(openConfig),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "☁️\n\nGoogle Photos 사진을 선택하세요",
                style = TextStyle(color = ColorProvider(Color(0xFF9AA5B1)), fontSize = 13.sp, textAlign = TextAlign.Center),
            )
        }
        return
    }

    // Nothing is drawn behind the frame, so cut-outs show the wallpaper like on the desktop.
    Box(modifier = GlanceModifier.fillMaxSize()) {
        Image(
            provider = ImageProvider(card),
            contentDescription = "사진 액자",
            contentScale = ContentScale.FillBounds,
            modifier = GlanceModifier.fillMaxSize().padding(4.dp).clickable(actionRunCallback<TogglePhotoControls>()),
        )
        if (prefs[CONTROLS] == true) {
            val store = WidgetSettingsStore(context)
            val total = WidgetCacheManager(context).listRawPhotoFiles().size
            Box(modifier = GlanceModifier.fillMaxWidth().padding(12.dp), contentAlignment = Alignment.TopEnd) {
                Pill {
                    PillButton("🎨", openConfig)
                    PillButton("☁️", openConfig)
                }
            }
            Box(modifier = GlanceModifier.fillMaxSize().padding(bottom = 12.dp), contentAlignment = Alignment.BottomCenter) {
                Pill {
                    Text(
                        "${store.photoCurrentIndex % total.coerceAtLeast(1) + 1}/$total (${store.photoIntervalMinutes}분)",
                        style = TextStyle(color = ColorProvider(Color(0xFF9AA5B1)), fontSize = 11.sp),
                        modifier = GlanceModifier.padding(horizontal = 6.dp),
                    )
                    PillButton("◀", actionRunCallback<PrevPhotoAction>())
                    PillButton(if (store.photoPaused) "▶" else "⏸\uFE0E", actionRunCallback<TogglePausePhotoAction>())
                    PillButton("▶", actionRunCallback<NextPhotoAction>())
                }
            }
        }
    }
}

class TogglePhotoControls : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        PhotoGlanceWidget().toggleControls(context, glanceId)
    }
}

class NextPhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        WidgetWorkScheduler.enqueuePhotoStep(context, delta = 1)
        WidgetWorkScheduler.hideControlsLater(context)
    }
}

class PrevPhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        WidgetWorkScheduler.enqueuePhotoStep(context, delta = -1)
        WidgetWorkScheduler.hideControlsLater(context)
    }
}

class TogglePausePhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        val store = WidgetSettingsStore(context)
        store.photoPaused = !store.photoPaused
        PhotoGlanceWidget().refresh(context, glanceId)
        WidgetWorkScheduler.hideControlsLater(context)
    }
}
