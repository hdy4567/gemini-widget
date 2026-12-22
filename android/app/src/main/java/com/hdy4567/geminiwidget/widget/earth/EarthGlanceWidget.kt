package com.hdy4567.geminiwidget.widget.earth

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.TypedValue
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.unit.dp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.LocalSize
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.AndroidRemoteViews
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.ContentScale
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import androidx.datastore.preferences.core.Preferences
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardComposer
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthGeo
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.EarthConfigActivity
import com.hdy4567.geminiwidget.widget.CONTROLS
import com.hdy4567.geminiwidget.widget.CardSize
import com.hdy4567.geminiwidget.widget.Pill
import com.hdy4567.geminiwidget.widget.PillButton
import com.hdy4567.geminiwidget.widget.REVISION
import com.hdy4567.geminiwidget.widget.toggleControls
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class EarthWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = EarthGlanceWidget()
}

class EarthGlanceWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val cache = WidgetCacheManager(context)
        if (WidgetSettingsStore(context).earthLastPlaceName.isEmpty()) {
            EarthCardComposer(context).save(EarthRepository(cache).curatedItem())
        }
        if (!cache.earthSatelliteFile.exists()) WidgetWorkScheduler.enqueueEarthRefreshNow(context)
        provideContent { EarthWidgetContent() }
    }
}

@Composable
private fun EarthWidgetContent() {
    val context = LocalContext.current
    val size = LocalSize.current
    val prefs = currentState<Preferences>()
    val dims = CardSize.of(context, size)
    val metrics = context.resources.displayMetrics
    val density = metrics.density
    val card = remember(prefs[REVISION], size) { EarthCardComposer(context).compose(dims.width, dims.height, dims.scale, density) }
    val store = WidgetSettingsStore(context)
    val openFlights = actionStartActivity(view(EarthGeo.buildSkyscannerUrl(store.earthHomeCode, store.earthLastCountryCode)))

    Box(modifier = GlanceModifier.fillMaxSize(), contentAlignment = Alignment.TopStart) {
        Image(
            provider = ImageProvider(card.bitmap),
            contentDescription = store.earthLastPlaceName,
            contentScale = ContentScale.FillBounds,
            modifier = GlanceModifier.fillMaxSize().clickable(actionRunCallback<ToggleEarthControls>()),
        )

        // Live local time. One row, so nothing overlaps when a launcher reports a slightly wrong size.
        val pill = card.clock
        AndroidRemoteViews(
            remoteViews = RemoteViews(context.packageName, R.layout.earth_clock).apply {
                setViewPadding(R.id.earth_pill, 0, (pill.top * density).toInt(), (pill.right * density).toInt(), 0)
                setImageViewBitmap(R.id.earth_before, pill.before.apply { this.density = metrics.densityDpi })
                setImageViewBitmap(R.id.earth_after, pill.after.apply { this.density = metrics.densityDpi })
                setImageViewBitmap(R.id.earth_strut, pill.after)
                setString(R.id.earth_clock, "setTimeZone", pill.zoneId)
                setTextViewTextSize(R.id.earth_clock, TypedValue.COMPLEX_UNIT_DIP, pill.textSize)
            },
            modifier = GlanceModifier.fillMaxSize(),
        )

        // The whole boarding-pass stub opens the flight search.
        Column(modifier = GlanceModifier.fillMaxSize()) {
            Spacer(modifier = GlanceModifier.defaultWeight())
            Box(
                modifier = GlanceModifier.fillMaxWidth()
                    .height(EarthCardRenderer.stubHeight(dims.width, dims.height).dp)
                    .clickable(openFlights),
            ) {}
        }

        if (prefs[CONTROLS] == true) {
            Box(modifier = GlanceModifier.fillMaxWidth().padding(10.dp), contentAlignment = Alignment.TopEnd) {
                Pill {
                    PillButton("🎨", actionStartActivity(Intent(context, EarthConfigActivity::class.java)))
                    PillButton("🔄", actionRunCallback<RefreshEarthAction>())
                    PillButton("✈️", openFlights)
                    PillButton("🌐", actionStartActivity(view(EarthGeo.buildGoogleEarthUrl(store.earthLastLat, store.earthLastLon))))
                }
            }
        }
    }
}

private fun view(url: String) = Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

class ToggleEarthControls : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        EarthGlanceWidget().toggleControls(context, glanceId)
    }
}

class RefreshEarthAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        WidgetWorkScheduler.enqueueEarthRefreshNow(context)
    }
}
