package com.hdy4567.geminiwidget.ui

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.photo.PhotoStorageManager
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.work.WidgetWorkScheduler
import kotlinx.coroutines.launch

class PhotoConfigActivity : ComponentActivity() {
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
        val cache = WidgetCacheManager(this)
        val storage = PhotoStorageManager(this, cache)

        setContent {
            GeminiWidgetTheme {
                val scope = rememberCoroutineScope()
                var selectedShape by remember { mutableStateOf(PhotoFrameShape.fromKey(store.photoFrameStyle)) }
                var intervalMin by remember { mutableLongStateOf(store.photoIntervalMinutes) }
                var cachedCount by remember { mutableIntStateOf(storage.listCachedPhotos().size) }
                var statusMsg by remember { mutableStateOf("현재 캐시된 사진: ${cachedCount}장") }

                val pickerLauncher = rememberLauncherForActivityResult(
                    contract = ActivityResultContracts.PickMultipleVisualMedia(maxItems = 50),
                ) { uris ->
                    if (uris.isNotEmpty()) {
                        statusMsg = "사진 캐싱 중..."
                        scope.launch {
                            val imported = storage.importUris(uris, replaceExisting = true)
                            cachedCount = imported.size
                            store.photoCurrentIndex = 0
                            statusMsg = "${imported.size}장 캐시 저장 완료!"
                            WidgetWorkScheduler.enqueuePhotoStep(this@PhotoConfigActivity, delta = 0)
                        }
                    }
                }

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
                            text = "🖼 Photo 위젯 설정",
                            color = GeminiPalette.Primary,
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                        )

                        Text(statusMsg, color = GeminiPalette.TextMuted, fontSize = 13.sp)

                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = {
                                    pickerLauncher.launch(
                                        PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
                                    )
                                },
                                modifier = Modifier.weight(1f),
                            ) {
                                Text("📷 사진 선택 (Android Picker)")
                            }
                            if (cachedCount > 0) {
                                OutlinedButton(
                                    onClick = {
                                        cache.clearRawPhotos()
                                        cachedCount = 0
                                        statusMsg = "사진 캐시 비움"
                                        WidgetWorkScheduler.enqueuePhotoStep(this@PhotoConfigActivity, delta = 0)
                                    },
                                ) {
                                    Text("비우기")
                                }
                            }
                        }

                        Text("액자 프레임 (20종)", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
                        FlowRow(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            PhotoFrameShape.entries.forEach { shape ->
                                FilterChip(
                                    selected = selectedShape == shape,
                                    onClick = { selectedShape = shape },
                                    label = { Text(shape.label) },
                                )
                            }
                        }

                        Text("WorkManager 슬라이드 주기", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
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

                        Button(
                            onClick = {
                                store.photoFrameStyle = selectedShape.key
                                store.photoIntervalMinutes = intervalMin
                                WidgetWorkScheduler.schedulePhotoPeriodic(this@PhotoConfigActivity, intervalMin)
                                WidgetWorkScheduler.enqueuePhotoStep(this@PhotoConfigActivity, delta = 0)
                                if (appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
                                    setResult(
                                        Activity.RESULT_OK,
                                        Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId),
                                    )
                                }
                                finish()
                            },
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text("저장 및 위젯에 적용")
                        }
                    }
                }
            }
        }
    }
}
