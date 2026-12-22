package com.hdy4567.geminiwidget.widget.gemini

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.datastore.preferences.core.Preferences
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.LocalSize
import androidx.glance.action.Action
import androidx.glance.action.clickable
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.SizeMode
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.cornerRadius
import androidx.glance.appwidget.provideContent
import androidx.glance.background
import androidx.glance.currentState
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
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
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.GeminiPalette
import com.hdy4567.geminiwidget.ui.GeminiPromptActivity
import com.hdy4567.geminiwidget.widget.REVISION

class GeminiWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = GeminiGlanceWidget()
}

class GeminiGlanceWidget : GlanceAppWidget() {
    override val sizeMode = SizeMode.Exact

    override suspend fun provideGlance(context: Context, id: GlanceId) {
        provideContent { GeminiWidgetContent() }
    }
}

/**
 * Same layout as widgets/widget.py. Android widgets cannot hold a text field, so the input box
 * opens the popup; window-only buttons (desktop pin, always on top, minimise, close) are left out.
 */
@Composable
private fun GeminiWidgetContent() {
    val context = LocalContext.current
    val height = LocalSize.current.height
    currentState<Preferences>()[REVISION] // re-read the settings below on every refresh
    val store = WidgetSettingsStore(context)
    fun popup(tab: Int) = actionStartActivity(
        // A distinct data URI per tab: otherwise the buttons would share one PendingIntent.
        Intent(context, GeminiPromptActivity::class.java)
            .setData(Uri.parse("geminiwidget://popup/$tab"))
            .putExtra(GeminiPromptActivity.EXTRA_OPEN_TAB, tab),
    )
    val ask = popup(GeminiPromptActivity.TAB_ASK)
    val web = actionStartActivity(
        Intent(Intent.ACTION_VIEW, Uri.parse(store.targetUrl)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
    )

    Column(
        modifier = GlanceModifier.fillMaxSize()
            .background(ImageProvider(R.drawable.widget_card))
            .padding(horizontal = 12.dp, vertical = 8.dp),
    ) {
        Box(modifier = GlanceModifier.fillMaxWidth().height(34.dp), contentAlignment = Alignment.Center) {
            Box(modifier = GlanceModifier.width(32.dp).height(4.dp).background(HANDLE).cornerRadius(2.dp)) {}
            Row(modifier = GlanceModifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Label("✦", GeminiPalette.Primary, 16f, bold = true)
                Spacer(modifier = GlanceModifier.width(4.dp))
                Label("Gemini", GeminiPalette.TextMain, 13.3f, bold = true)
                Spacer(modifier = GlanceModifier.defaultWeight())
                HeaderIcon("📝", popup(GeminiPromptActivity.TAB_MEMOS))
                HeaderIcon("🔑", popup(GeminiPromptActivity.TAB_API_KEY))
            }
        }

        Label(store.lastStatus, GeminiPalette.TextMuted, 10.7f)
        Spacer(modifier = GlanceModifier.height(4.dp))

        Row(modifier = GlanceModifier.fillMaxWidth().clickable(web), verticalAlignment = Alignment.CenterVertically) {
            Label("🌐", GeminiPalette.TextMuted, 10.7f)
            Spacer(modifier = GlanceModifier.width(5.dp))
            Box(modifier = GlanceModifier.defaultWeight().background(ColorProvider(GeminiPalette.BgCard)).padding(horizontal = 4.dp, vertical = 3.dp)) {
                Label(store.targetUrl, GeminiPalette.TextMuted, 10.7f)
            }
        }
        Spacer(modifier = GlanceModifier.height(6.dp))

        Box(
            modifier = GlanceModifier.fillMaxWidth().defaultWeight()
                .background(ImageProvider(R.drawable.widget_input))
                .clickable(ask)
                .padding(horizontal = 10.dp, vertical = 8.dp),
        ) {
            Label("Gemini에게 물어볼 내용을 입력하세요...", GeminiPalette.TextMuted, 13.3f, lines = 2)
        }

        // Extra room (the desktop widget has a fixed height): keep the last answer in view.
        if (height > 300.dp && store.lastResponse.isNotBlank()) {
            Spacer(modifier = GlanceModifier.height(6.dp))
            Box(
                modifier = GlanceModifier.fillMaxWidth().defaultWeight()
                    .background(ColorProvider(ANSWER_BG)).clickable(ask).padding(8.dp),
            ) {
                Label(store.lastResponse, ANSWER_TEXT, 12f, lines = 12)
            }
        }

        Row(modifier = GlanceModifier.fillMaxWidth().padding(top = 8.dp, bottom = 2.dp), verticalAlignment = Alignment.CenterVertically) {
            Label("Enter 전송 | Shift+Enter 줄바꿈", GeminiPalette.TextMuted, 9.3f)
            Spacer(modifier = GlanceModifier.defaultWeight())
            Box(
                modifier = GlanceModifier.background(ImageProvider(R.drawable.widget_send)).clickable(ask)
                    .padding(horizontal = 14.dp, vertical = 5.dp),
            ) {
                Label("전송 ✦", GeminiPalette.OnPrimary, 12f, bold = true)
            }
        }
    }
}

private val HANDLE = ColorProvider(Color(0xFF9A82DB))
private val ANSWER_BG = Color(0xFF1E1F20)
private val ANSWER_TEXT = Color(0xFFE3E3E3)

@Composable
private fun Label(text: String, color: Color, size: Float, bold: Boolean = false, lines: Int = 1) = Text(
    text = text,
    maxLines = lines,
    style = TextStyle(
        color = ColorProvider(color),
        fontSize = size.sp,
        fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
    ),
)

@Composable
private fun HeaderIcon(label: String, onClick: Action) {
    Box(modifier = GlanceModifier.clickable(onClick).padding(horizontal = 5.dp, vertical = 5.dp)) {
        Label(label, GeminiPalette.TextMuted, 12f)
    }
}
