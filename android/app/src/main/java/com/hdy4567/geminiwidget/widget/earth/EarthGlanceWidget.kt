package com.hdy4567.geminiwidget.widget.earth

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.TypedValue
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.unit.dp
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
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.Spacer
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.padding
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthGeo
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.earth.EarthShelf
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.EarthConfigActivity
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
import com.hdy4567.geminiwidget.window.Windows
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class EarthWidgetReceiver : CardWidgetReceiver(Kind.EARTH) {
    override val glanceAppWidget: GlanceAppWidget = EarthGlanceWidget()
}

class EarthGlanceWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        if (!Windows.open.containsKey(Kind.EARTH)) {
            val shelf = EarthShelf(context)
            val places = shelf.load()
            if (places.isEmpty()) shelf.save(listOf(EarthRepository(WidgetCacheManager(context)).curatedItem()))
            if (places.none { it.image != null }) WidgetWorkScheduler.fetchEarthNow(context)
        }
        provideContent { EarthWidgetContent() }
    }
}

private class Cards(val views: RemoteViews, val first: EarthItem)

@Composable
private fun EarthWidgetContent() {
    val context = LocalContext.current
    val size = LocalSize.current
    val id = LocalGlanceId.current
    val prefs = currentState<Preferences>()
    val controls = prefs[CONTROLS] == true
    if (Windows.open.containsKey(Kind.EARTH)) return OpenAsWindow(Kind.EARTH)

    val store = WidgetSettingsStore(context)
    val dims = CardSize.of(context, size)
    val stub = EarthCardRenderer.stubHeight(dims.width, dims.height)
    val cards = remember(prefs[REVISION], size) {
        val shelf = EarthShelf(context)
        val places = shelf.load()
        if (places.isEmpty()) return@remember null
        val first = store.earthRotation.settle(places.size)
        val count = if (controls) 1 else minOf(places.size, cardBudget(context, id, dims))
        val views = (0 until count).map { i -> earthCard(context, shelf, places[(first + i) % places.size], dims, stub) }
        store.earthRotation.started(views.size)
        Cards(flipper(context, views, WidgetSettingsStore.EARTH_INTERVAL_SEC), places[first])
    } ?: return

    Box(modifier = GlanceModifier.fillMaxSize(), contentAlignment = Alignment.TopStart) {
        AndroidRemoteViews(cards.views, modifier = GlanceModifier.fillMaxSize())
        // Leaves the stub free: every card opens the flights to its own place.
        Column(modifier = GlanceModifier.fillMaxSize()) {
            Box(modifier = GlanceModifier.fillMaxWidth().defaultWeight().clickable(actionRunCallback<ToggleEarthControls>())) {}
            Spacer(modifier = GlanceModifier.height(stub.dp))
        }
        if (controls) {
            Box(modifier = GlanceModifier.fillMaxWidth().padding(10.dp), contentAlignment = Alignment.TopEnd) {
                Pill {
                    PillButton("🖥", actionStartActivity(OpenWindowActivity.intent(context, Kind.EARTH)))
                    PillButton("🎨", actionStartActivity(Intent(context, EarthConfigActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)))
                    PillButton("🔄", actionRunCallback<NextEarthAction>())
                    PillButton("✈️", actionStartActivity(flights(store, cards.first)))
                    PillButton("🌐", actionStartActivity(view(EarthGeo.buildGoogleEarthUrl(cards.first.lat, cards.first.lon))))
                }
            }
        }
    }
}

private fun earthCard(context: Context, shelf: EarthShelf, item: EarthItem, dims: CardSize, stub: Int): RemoteViews {
    val metrics = context.resources.displayMetrics
    val density = metrics.density
    val card = shelf.compose(item, dims.width, dims.height, dims.scale, density)
    val pill = card.clock
    val flights = flights(WidgetSettingsStore(context), item)
    return RemoteViews(context.packageName, R.layout.earth_card).apply {
        setImageViewBitmap(R.id.card_image, card.bitmap)
        // Live local time. One row, so nothing overlaps when a launcher reports a slightly wrong size.
        setViewPadding(R.id.earth_pill, 0, (pill.top * density).toInt(), (pill.right * density).toInt(), 0)
        setImageViewBitmap(R.id.earth_before, pill.before.apply { this.density = metrics.densityDpi })
        setImageViewBitmap(R.id.earth_after, pill.after.apply { this.density = metrics.densityDpi })
        setImageViewBitmap(R.id.earth_strut, pill.after)
        setString(R.id.earth_clock, "setTimeZone", pill.zoneId)
        setTextViewTextSize(R.id.earth_clock, TypedValue.COMPLEX_UNIT_DIP, pill.textSize)
        setViewLayoutHeight(R.id.earth_stub, stub.toFloat(), TypedValue.COMPLEX_UNIT_DIP)
        setOnClickPendingIntent(R.id.earth_stub, PendingIntent.getActivity(context, 0, flights, PendingIntent.FLAG_IMMUTABLE))
    }
}

private fun flights(store: WidgetSettingsStore, item: EarthItem) = view(EarthGeo.buildSkyscannerUrl(store.earthHomeCode, item.countryCode))

private fun view(url: String) = Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

class ToggleEarthControls : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        EarthGlanceWidget().toggleControls(context, glanceId)
    }
}

class NextEarthAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) {
        val store = WidgetSettingsStore(context)
        val total = EarthShelf(context).load().size
        if (total > 0) store.earthIndex = (store.earthRotation.settle(total) + 1) % total
        EarthGlanceWidget().refresh(context, glanceId)
        WidgetWorkScheduler.hideControlsLater(context)
    }
}
