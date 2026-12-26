package com.hdy4567.geminiwidget.widget

import android.appwidget.AppWidgetManager
import android.content.Context
import android.util.SizeF
import android.view.WindowManager
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.LocalContext
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.cornerRadius
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.fillMaxSize
import androidx.glance.text.Text
import androidx.glance.text.TextAlign
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.window.Kind

private const val MAX_CARDS = 8

/** [cards] on top of each other; the launcher shows the next one every [everySec] seconds. */
fun flipper(context: Context, cards: List<RemoteViews>, everySec: Int) =
    RemoteViews(context.packageName, R.layout.card_flipper).apply {
        removeAllViews(R.id.card_flipper)
        cards.forEach { addView(R.id.card_flipper, it) }
        setInt(R.id.card_flipper, "setFlipInterval", everySec * 1000)
    }

/** Not displayMetrics: while the app has a small window open, those describe that window. */
private fun screen(context: Context) = context.getSystemService(WindowManager::class.java).maximumWindowMetrics.bounds

fun isWide(context: Context) = screen(context).let { it.width() >= it.height() }

/** The size of the widget on the screen as it is held now; null while the launcher hasn't told it. */
fun sizeNow(context: Context, id: Int): DpSize? {
    val options = AppWidgetManager.getInstance(context).getAppWidgetOptions(id)
    val (width, height) = if (isWide(context)) {
        options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_WIDTH) to options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT)
    } else {
        options.getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH) to options.getInt(AppWidgetManager.OPTION_APPWIDGET_MAX_HEIGHT)
    }
    return if (width > 0 && height > 0) DpSize(width.dp, height.dp) else null
}

/**
 * How many cards one update may carry. Android rejects a widget whose pictures take more than
 * 1.5 screens; Glance sends one set for every size the launcher asks for.
 */
fun cardBudget(context: Context, id: GlanceId, card: CardSize): Int {
    val screen = screen(context).let { it.width().toLong() * it.height() }
    val options = AppWidgetManager.getInstance(context).getAppWidgetOptions(GlanceAppWidgetManager(context).getAppWidgetId(id))
    @Suppress("DEPRECATION")
    val sizes = options.getParcelableArrayList<SizeF>(AppWidgetManager.OPTION_APPWIDGET_SIZES)?.distinct()?.size?.coerceAtLeast(1) ?: 2
    return cardBudget(screen, sizes, (card.width * card.scale * card.height * card.scale).toLong())
}

fun cardBudget(screenPx: Long, sizes: Int, cardPx: Long): Int = (screenPx * 0.9 / sizes / cardPx.coerceAtLeast(1)).toInt().coerceIn(1, MAX_CARDS)

/** Shown while the same thing is open as a window: no pictures, no timers. */
@Composable
fun OpenAsWindow(kind: Kind) = Box(
    modifier = GlanceModifier.fillMaxSize().cornerRadius(16.dp).background(ColorProvider(Color(0xCC1F242D)))
        .clickable(actionStartActivity(OpenWindowActivity.intent(LocalContext.current, kind))),
    contentAlignment = Alignment.Center,
) {
    Text(
        "${kind.title}\n창으로 보는 중",
        style = TextStyle(color = ColorProvider(Color(0xFF9AA5B1)), fontSize = 13.sp, textAlign = TextAlign.Center),
    )
}
