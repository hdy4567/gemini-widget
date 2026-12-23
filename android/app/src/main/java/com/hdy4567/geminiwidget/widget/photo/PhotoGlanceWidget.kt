package com.hdy4567.geminiwidget.widget.photo

import android.content.Context
import android.content.Intent
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.Preferences
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.LocalContext
import androidx.glance.LocalGlanceId
import androidx.glance.LocalSize
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.AndroidRemoteViews
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.padding
import androidx.glance.text.Text
import androidx.glance.text.TextAlign
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoCardComposer
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.PhotoConfigActivity
import com.hdy4567.geminiwidget.widget.CONTROLS
import com.hdy4567.geminiwidget.widget.CardSize
import com.hdy4567.geminiwidget.widget.CardWidgetReceiver
import com.hdy4567.geminiwidget.widget.OpenAsWindow
import com.hdy4567.geminiwidget.widget.OpenWindowActivity
import com.hdy4567.geminiwidget.widget.Pill
import com.hdy4567.geminiwidget.widget.PillButton
import com.hdy4567.geminiwidget.widget.REVISION
import com.hdy4567.geminiwidget.widget.cardBudget
import com.hdy4567.geminiwidget.widget.flipper
import com.hdy4567.geminiwidget.widget.refresh
import com.hdy4567.geminiwidget.widget.toggleControls
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.PickerActivity
import com.hdy4567.geminiwidget.window.Windows
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class PhotoWidgetReceiver : CardWidgetReceiver(Kind.PHOTO) {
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
    val id = LocalGlanceId.current
    val prefs = currentState<Preferences>()
    val controls = prefs[CONTROLS] == true
    if (Windows.open.containsKey(Kind.PHOTO)) return OpenAsWindow(Kind.PHOTO)

    val store = WidgetSettingsStore(context)
    val total = remember(prefs[REVISION]) { WidgetCacheManager(context).listRawPhotoFiles().size }
    val pick = actionStartActivity(Intent(context, PickerActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    if (total == 0) {
        Box(
            modifier = GlanceModifier.fillMaxSize().background(ColorProvider(Color(0xFF1F242D))).clickable(pick),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                "☁️\n\nGoogle Photos 사진을 선택하세요",
                style = TextStyle(color = ColorProvider(Color(0xFF9AA5B1)), fontSize = 13.sp, textAlign = TextAlign.Center),
            )
        }
        return
    }

    val cards = remember(prefs[REVISION], size) {
        val dims = CardSize.of(context, size, margin = 8)
        val first = store.photoRotation.settle(total)
        // The buttons work on the photo in view, so it stays while they are out.
        val count = if (controls || store.photoPaused) 1 else minOf(total, cardBudget(context, id, dims))
        val composer = PhotoCardComposer(context)
        val views = (0 until count).mapNotNull { i ->
            composer.compose(dims.width, dims.height, dims.scale, first + i)?.let { card ->
                RemoteViews(context.packageName, R.layout.photo_card).apply { setImageViewBitmap(R.id.card_image, card) }
            }
        }
        store.photoRotation.started(views.size)
        flipper(context, views, store.photoIntervalSec)
    }

    // Nothing is drawn behind the frame, so cut-outs show the wallpaper like on the desktop.
    Box(modifier = GlanceModifier.fillMaxSize()) {
        AndroidRemoteViews(cards, modifier = GlanceModifier.fillMaxSize().padding(4.dp))
        Box(modifier = GlanceModifier.fillMaxSize().clickable(actionRunCallback<TogglePhotoControls>())) {}
        if (controls) {
            Box(modifier = GlanceModifier.fillMaxWidth().padding(12.dp), contentAlignment = Alignment.TopEnd) {
                Pill {
                    PillButton("🖥", actionStartActivity(OpenWindowActivity.intent(context, Kind.PHOTO)))
                    PillButton("🎨", actionStartActivity(Intent(context, PhotoConfigActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)))
                    PillButton("☁️", pick)
                }
            }
            Box(modifier = GlanceModifier.fillMaxSize().padding(bottom = 12.dp), contentAlignment = Alignment.BottomCenter) {
                Pill {
                    Text(
                        "${store.photoCurrentIndex.mod(total) + 1}/$total (${store.photoIntervalSec}s)",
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
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) = step(context, glanceId, 1)
}

class PrevPhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) = step(context, glanceId, -1)
}

private suspend fun step(context: Context, id: GlanceId, delta: Int) {
    val store = WidgetSettingsStore(context)
    val total = WidgetCacheManager(context).listRawPhotoFiles().size
    if (total > 0) store.photoCurrentIndex = (store.photoRotation.settle(total) + delta).mod(total)
    PhotoGlanceWidget().refresh(context, id)
    WidgetWorkScheduler.hideControlsLater(context)
}

class TogglePausePhotoAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        val store = WidgetSettingsStore(context)
        store.photoPaused = !store.photoPaused
        PhotoGlanceWidget().refresh(context, glanceId)
        WidgetWorkScheduler.hideControlsLater(context)
    }
}
