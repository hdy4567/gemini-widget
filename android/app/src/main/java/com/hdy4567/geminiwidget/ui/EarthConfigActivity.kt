package com.hdy4567.geminiwidget.ui

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler

class EarthConfigActivity : ComponentActivity() {
    @OptIn(ExperimentalLayoutApi::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val appWidgetId = intent?.extras?.getInt(
            AppWidgetManager.EXTRA_APPWIDGET_ID,
            AppWidgetManager.INVALID_APPWIDGET_ID,
        ) ?: AppWidgetManager.INVALID_APPWIDGET_ID

        if (appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
            setResult(
                Activity.RESULT_CANCELED,
                Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId),
            )
        }

        val store = WidgetSettingsStore(this)

        setContent {
            GeminiWidgetTheme {
                var selectedStyle by remember { mutableStateOf(EarthStubStyle.fromKey(store.earthStubStyle)) }
                var homeCode by remember { mutableStateOf(store.earthHomeCode) }
                var homeLat by remember { mutableStateOf(store.earthHomeLat.toString()) }
                var homeLon by remember { mutableStateOf(store.earthHomeLon.toString()) }
                var intervalMin by remember { mutableLongStateOf(store.earthIntervalMinutes) }

                Scaffold(containerColor = GeminiPalette.BgSurface) { innerPadding ->
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(innerPadding)
                            .padding(16.dp)
                            .verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Text(
                            text = "🌍 Earth 위젯 설정",
                            color = GeminiPalette.Primary,
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                        )

                        Text("보딩패스 스텁 디자인", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            EarthStubStyle.entries.forEach { style ->
                                FilterChip(
                                    selected = selectedStyle == style,
                                    onClick = { selectedStyle = style },
                                    label = { Text(style.label) },
                                )
                            }
                        }

                        Text("출발 공항 / 홈 좌표", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
                        OutlinedTextField(
                            value = homeCode,
                            onValueChange = { homeCode = it.take(4).uppercase() },
                            label = { Text("출발 코드 (예: SEL)") },
                            modifier = Modifier.fillMaxWidth(),
                            singleLine = true,
                        )
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(
                                value = homeLat,
                                onValueChange = { homeLat = it },
                                label = { Text("위도") },
                                modifier = Modifier.weight(1f),
                                singleLine = true,
                            )
                            OutlinedTextField(
                                value = homeLon,
                                onValueChange = { homeLon = it },
                                label = { Text("경도") },
                                modifier = Modifier.weight(1f),
                                singleLine = true,
                            )
                        }

                        Text("WorkManager 자동 갱신 주기", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            listOf(15L to "15분", 30L to "30분", 60L to "1시간", 360L to "6시간").forEach { (mins, label) ->
                                FilterChip(
                                    selected = intervalMin == mins,
                                    onClick = { intervalMin = mins },
                                    label = { Text(label) },
                                )
                            }
                        }

                        Spacer(modifier = Modifier.height(8.dp))

                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = {
                                    store.earthStubStyle = selectedStyle.key
                                    store.earthHomeCode = homeCode
                                    homeLat.toDoubleOrNull()?.let { store.earthHomeLat = it }
                                    homeLon.toDoubleOrNull()?.let { store.earthHomeLon = it }
                                    store.earthIntervalMinutes = intervalMin
                                    WidgetWorkScheduler.scheduleEarthPeriodic(this@EarthConfigActivity, intervalMin)
                                    WidgetWorkScheduler.enqueueEarthRefreshNow(
                                        this@EarthConfigActivity,
                                        rerenderOnly = store.earthLastPlaceName.isNotEmpty(),
                                    )
                                    if (appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
                                        setResult(
                                            Activity.RESULT_OK,
                                            Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId),
                                        )
                                    }
                                    finish()
                                },
                                modifier = Modifier.weight(1f),
                            ) {
                                Text("저장 및 적용")
                            }

                            OutlinedButton(
                                onClick = {
                                    store.earthStubStyle = selectedStyle.key
                                    WidgetWorkScheduler.enqueueEarthRefreshNow(
                                        this@EarthConfigActivity,
                                        rerenderOnly = false,
                                    )
                                    finish()
                                },
                            ) {
                                Text("새 위치 불러오기")
                            }
                        }
                    }
                }
            }
        }
    }
}
