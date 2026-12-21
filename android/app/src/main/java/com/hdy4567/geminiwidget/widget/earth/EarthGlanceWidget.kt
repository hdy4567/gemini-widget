package com.hdy4567.geminiwidget.widget.earth

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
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
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthGeo
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.EarthConfigActivity
import com.hdy4567.geminiwidget.work.EarthUpdateWorker
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class EarthWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = EarthGlanceWidget()
}

class EarthGlanceWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val store = WidgetSettingsStore(context)
        val cache = WidgetCacheManager(context)
        var cardBitmap: Bitmap? = cache.loadBitmap(cache.earthCurrentCardFile)

        if (cardBitmap == null) {
            val fallback = EarthRepository(cache).curatedItem()
            store.earthLastPlaceName = fallback.name
            store.earthLastCountry = fallback.country
            store.earthLastCountryCode = fallback.countryCode
            store.earthLastLat = fallback.lat
            store.earthLastLon = fallback.lon
            cardBitmap = EarthCardRenderer.renderCard(
                item = fallback,
                width = EarthUpdateWorker.CARD_W,
                height = EarthUpdateWorker.CARD_H,
                homeLat = store.earthHomeLat,
                homeLon = store.earthHomeLon,
                homeCode = store.earthHomeCode,
                stubStyle = EarthStubStyle.fromKey(store.earthStubStyle),
            )
            cache.savePng(cache.earthCurrentCardFile, cardBitmap)
            WidgetWorkScheduler.enqueueEarthRefreshNow(context)
        }

        val earthUrl = EarthGeo.buildGoogleEarthUrl(store.earthLastLat, store.earthLastLon)
        val flightUrl = EarthGeo.buildSkyscannerUrl(store.earthHomeCode, store.earthLastCountryCode)

        provideContent {
            EarthWidgetContent(
                context = context,
                bitmap = cardBitmap,
                placeName = store.earthLastPlaceName,
                earthUrl = earthUrl,
                flightUrl = flightUrl,
            )
        }
    }
}

@Composable
private fun EarthWidgetContent(
    context: Context,
    bitmap: Bitmap?,
    placeName: String,
    earthUrl: String,
    flightUrl: String,
) {
    val openEarthIntent = Intent(Intent.ACTION_VIEW, Uri.parse(earthUrl)).apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    val openFlightIntent = Intent(Intent.ACTION_VIEW, Uri.parse(flightUrl)).apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    val openConfigIntent = Intent(context, EarthConfigActivity::class.java)

    Box(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(ColorProvider(Color(0xFF131722)))
            .cornerRadius(20.dp),
    ) {
        if (bitmap != null) {
            Image(
                provider = ImageProvider(bitmap),
                contentDescription = placeName.ifEmpty { "Earth satellite view" },
                contentScale = ContentScale.Crop,
                modifier = GlanceModifier
                    .fillMaxSize()
                    .clickable(actionStartActivity(openEarthIntent)),
            )
        } else {
            Column(
                modifier = GlanceModifier.fillMaxSize().padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text(
                    text = "🛰 위성 사진 불러오는 중...",
                    style = TextStyle(color = ColorProvider(Color(0xFFF0F9FF)), fontSize = 13.sp),
                )
            }
        }

        // Top-right subtle action overlay
        Row(
            modifier = GlanceModifier
                .fillMaxWidth()
                .padding(8.dp),
            horizontalAlignment = Alignment.End,
            verticalAlignment = Alignment.Top,
        ) {
            ActionPill("✈", actionStartActivity(openFlightIntent))
            Spacer(modifier = GlanceModifier.width(4.dp))
            ActionPill("🔄", actionRunCallback<RefreshEarthAction>())
            Spacer(modifier = GlanceModifier.width(4.dp))
            ActionPill("🎨", actionStartActivity(openConfigIntent))
        }
    }
}

@Composable
private fun ActionPill(label: String, onClick: androidx.glance.action.Action) {
    Box(
        modifier = GlanceModifier
            .background(ColorProvider(Color(0xAA121722)))
            .cornerRadius(10.dp)
            .clickable(onClick)
            .padding(horizontal = 7.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            style = TextStyle(
                color = ColorProvider(Color(0xFFD8DEE9)),
                fontSize = 11.sp,
                fontWeight = FontWeight.Medium,
            ),
        )
    }
}

class RefreshEarthAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters,
    ) {
        WidgetWorkScheduler.enqueueEarthRefreshNow(context, rerenderOnly = false)
    }
}
