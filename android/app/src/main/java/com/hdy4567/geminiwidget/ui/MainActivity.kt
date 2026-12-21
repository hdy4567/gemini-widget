package com.hdy4567.geminiwidget.ui

import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.earth.EarthWidgetReceiver
import com.hdy4567.geminiwidget.widget.gemini.GeminiWidgetReceiver
import com.hdy4567.geminiwidget.widget.photo.PhotoWidgetReceiver

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val store = WidgetSettingsStore(this)

        setContent {
            GeminiWidgetTheme {
                MainDashboard(store = store)
            }
        }
    }
}

@Composable
private fun MainDashboard(store: WidgetSettingsStore) {
    val context = LocalContext.current

    fun pinWidget(receiverClass: Class<*>) {
        val awm = AppWidgetManager.getInstance(context)
        if (awm.isRequestPinAppWidgetSupported) {
            awm.requestPinAppWidget(ComponentName(context, receiverClass), null, null)
        }
    }

    Scaffold(containerColor = GeminiPalette.BgSurface) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text(
                text = "✦ Gemini Widgets (Android)",
                color = GeminiPalette.Primary,
                fontSize = 22.sp,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = "Android 호스트용 Jetpack Glance 위젯 대시보드",
                color = GeminiPalette.TextMuted,
                fontSize = 13.sp,
            )

            WidgetDashboardCard(
                title = "1. Gemini 퀵 위젯",
                subtitle = if (store.apiKey.isNotBlank()) "API 키 등록됨 · 모델: ${store.geminiModel}" else "API 키 미등록 (탭하여 등록)",
                primaryActionLabel = "팝업 입력창 열기",
                onPrimaryAction = {
                    context.startActivity(Intent(context, GeminiPromptActivity::class.java))
                },
                onPin = { pinWidget(GeminiWidgetReceiver::class.java) },
            )

            WidgetDashboardCard(
                title = "2. Earth 위성 보딩패스 위젯",
                subtitle = "스텁 스타일: ${store.earthStubStyle} · 갱신 주기: ${store.earthIntervalMinutes}분",
                primaryActionLabel = "Earth 설정",
                onPrimaryAction = {
                    context.startActivity(Intent(context, EarthConfigActivity::class.java))
                },
                onPin = { pinWidget(EarthWidgetReceiver::class.java) },
            )

            WidgetDashboardCard(
                title = "3. Photo 액자 위젯",
                subtitle = "프레임: ${store.photoFrameStyle} · 갱신 주기: ${store.photoIntervalMinutes}분",
                primaryActionLabel = "사진 및 프레임 설정",
                onPrimaryAction = {
                    context.startActivity(Intent(context, PhotoConfigActivity::class.java))
                },
                onPin = { pinWidget(PhotoWidgetReceiver::class.java) },
            )

            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                colors = CardDefaults.cardColors(containerColor = GeminiPalette.BgCard),
                border = BorderStroke(1.dp, GeminiPalette.TextMuted.copy(alpha = 0.35f)),
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Text(
                        text = "4. Orca 상태 위젯 (3단계 · 임시 보류)",
                        color = GeminiPalette.TextMuted,
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 15.sp,
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "PC Orca 상태 JSON 연동은 현재 임시 보류 상태입니다.",
                        color = GeminiPalette.TextMuted,
                        fontSize = 12.sp,
                    )
                }
            }
        }
    }
}

@Composable
private fun WidgetDashboardCard(
    title: String,
    subtitle: String,
    primaryActionLabel: String,
    onPrimaryAction: () -> Unit,
    onPin: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.cardColors(containerColor = GeminiPalette.BgCard),
        border = BorderStroke(1.dp, GeminiPalette.Outline.copy(alpha = 0.6f)),
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Text(title, color = GeminiPalette.TextMain, fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Spacer(modifier = Modifier.height(4.dp))
            Text(subtitle, color = GeminiPalette.TextMuted, fontSize = 12.sp)
            Spacer(modifier = Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onPrimaryAction, modifier = Modifier.weight(1f)) {
                    Text(primaryActionLabel)
                }
                OutlinedButton(onClick = onPin) {
                    Text("홈 화면 추가")
                }
            }
        }
    }
}
