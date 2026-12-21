package com.hdy4567.geminiwidget.widget.gemini

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.action.ActionParameters
import androidx.glance.action.actionParametersOf
import androidx.glance.action.actionStartActivity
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
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.ui.GeminiPromptActivity

class GeminiWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget = GeminiGlanceWidget()
}

class GeminiGlanceWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val store = WidgetSettingsStore(context)
        val hasApiKey = store.apiKey.isNotBlank()
        val lastPrompt = store.lastPrompt
        val lastResponse = store.lastResponse
        val lastStatus = store.lastStatus
        val targetUrl = store.targetUrl

        provideContent {
            GeminiWidgetContent(
                context = context,
                hasApiKey = hasApiKey,
                lastPrompt = lastPrompt,
                lastResponse = lastResponse,
                lastStatus = lastStatus,
                targetUrl = targetUrl,
            )
        }
    }
}

@Composable
private fun GeminiWidgetContent(
    context: Context,
    hasApiKey: Boolean,
    lastPrompt: String,
    lastResponse: String,
    lastStatus: String,
    targetUrl: String,
) {
    val bgSurface = ColorProvider(Color(0xFF1D1B26))
    val bgCard = ColorProvider(Color(0xFF292536))
    val primary = ColorProvider(Color(0xFFD0BCFF))
    val onPrimary = ColorProvider(Color(0xFF381E72))
    val textMain = ColorProvider(Color(0xFFF3EDF7))
    val textMuted = ColorProvider(Color(0xFFCAC4D0))
    val outline = ColorProvider(Color(0xFFA855F7))

    val openPromptIntent = Intent(context, GeminiPromptActivity::class.java)
    val openKeyIntent = Intent(context, GeminiPromptActivity::class.java).apply {
        putExtra(GeminiPromptActivity.EXTRA_OPEN_TAB, GeminiPromptActivity.TAB_API_KEY)
    }
    val openMemosIntent = Intent(context, GeminiPromptActivity::class.java).apply {
        putExtra(GeminiPromptActivity.EXTRA_OPEN_TAB, GeminiPromptActivity.TAB_MEMOS)
    }
    val openWebIntent = Intent(Intent.ACTION_VIEW, Uri.parse(targetUrl)).apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    Column(
        modifier = GlanceModifier
            .fillMaxSize()
            .background(bgSurface)
            .cornerRadius(24.dp)
            .padding(14.dp),
    ) {
        // Header Bar
        Row(
            modifier = GlanceModifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "✦ Gemini",
                style = TextStyle(
                    color = primary,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                ),
            )
            Spacer(modifier = GlanceModifier.defaultWeight())
            HeaderChip("📝", bgCard, textMain, actionStartActivity(openMemosIntent))
            Spacer(modifier = GlanceModifier.width(6.dp))
            HeaderChip(
                label = if (hasApiKey) "🔑" else "🔑!",
                bg = bgCard,
                fg = if (hasApiKey) textMain else ColorProvider(Color(0xFFF28B82)),
                onClick = actionStartActivity(openKeyIntent),
            )
            Spacer(modifier = GlanceModifier.width(6.dp))
            HeaderChip("🌐", bgCard, textMain, actionStartActivity(openWebIntent))
        }

        Spacer(modifier = GlanceModifier.height(6.dp))

        // Status Chip
        Text(
            text = lastStatus,
            maxLines = 1,
            style = TextStyle(
                color = textMuted,
                fontSize = 11.sp,
            ),
        )

        Spacer(modifier = GlanceModifier.height(8.dp))

        // Prompt Input Launcher Box (tapping opens floating popup input Activity)
        Box(
            modifier = GlanceModifier
                .fillMaxWidth()
                .background(bgCard)
                .cornerRadius(14.dp)
                .clickable(actionStartActivity(openPromptIntent))
                .padding(horizontal = 12.dp, vertical = 10.dp),
        ) {
            Column(modifier = GlanceModifier.fillMaxWidth()) {
                Text(
                    text = if (lastPrompt.isNotBlank()) "Q. $lastPrompt" else "Gemini에게 물어볼 내용을 입력하세요...",
                    maxLines = 2,
                    style = TextStyle(
                        color = if (lastPrompt.isNotBlank()) textMain else textMuted,
                        fontSize = 12.sp,
                    ),
                )
            }
        }

        if (lastResponse.isNotBlank()) {
            Spacer(modifier = GlanceModifier.height(8.dp))
            Column(
                modifier = GlanceModifier
                    .fillMaxWidth()
                    .defaultWeight()
                    .background(bgCard)
                    .cornerRadius(12.dp)
                    .clickable(actionStartActivity(openPromptIntent))
                    .padding(10.dp),
            ) {
                Text(
                    text = lastResponse,
                    maxLines = 4,
                    style = TextStyle(
                        color = textMain,
                        fontSize = 11.sp,
                    ),
                )
            }
        } else {
            Spacer(modifier = GlanceModifier.defaultWeight())
        }

        Spacer(modifier = GlanceModifier.height(8.dp))

        // Bottom Action Row
        Row(
            modifier = GlanceModifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (lastResponse.isNotBlank()) {
                Box(
                    modifier = GlanceModifier
                        .background(bgCard)
                        .cornerRadius(12.dp)
                        .clickable(
                            actionRunCallback<CopyResponseAction>(
                                actionParametersOf(CopyResponseAction.PARAM_TEXT to lastResponse),
                            ),
                        )
                        .padding(horizontal = 10.dp, vertical = 6.dp),
                ) {
                    Text(
                        text = "📋 복사",
                        style = TextStyle(color = textMain, fontSize = 11.sp),
                    )
                }
            } else {
                Text(
                    text = "탭하여 팝업 입력창 열기",
                    style = TextStyle(color = outline, fontSize = 11.sp),
                )
            }

            Spacer(modifier = GlanceModifier.defaultWeight())

            Box(
                modifier = GlanceModifier
                    .background(primary)
                    .cornerRadius(14.dp)
                    .clickable(actionStartActivity(openPromptIntent))
                    .padding(horizontal = 14.dp, vertical = 6.dp),
            ) {
                Text(
                    text = "질문하기 ✦",
                    style = TextStyle(
                        color = onPrimary,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                    ),
                )
            }
        }
    }
}

@Composable
private fun HeaderChip(
    label: String,
    bg: ColorProvider,
    fg: ColorProvider,
    onClick: androidx.glance.action.Action,
) {
    Box(
        modifier = GlanceModifier
            .background(bg)
            .cornerRadius(10.dp)
            .clickable(onClick)
            .padding(horizontal = 8.dp, vertical = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            style = TextStyle(color = fg, fontSize = 12.sp),
        )
    }
}

class CopyResponseAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters,
    ) {
        val text = parameters[PARAM_TEXT].orEmpty()
        if (text.isNotBlank()) {
            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            cm.setPrimaryClip(ClipData.newPlainText("Gemini Response", text))
            val store = WidgetSettingsStore(context)
            store.lastStatus = "📋 답변 복사 완료!"
            GeminiGlanceWidget().update(context, glanceId)
        }
    }

    companion object {
        val PARAM_TEXT = ActionParameters.Key<String>("response_text")
    }
}
