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
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.Widgets
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.PHOTO_INTERVALS
import com.hdy4567.geminiwidget.window.PhotoState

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

        setContent {
            GeminiWidgetTheme {
                var selectedShape by remember { mutableStateOf(PhotoFrameShape.fromKey(store.photoFrameStyle)) }
                var intervalSec by remember { mutableIntStateOf(store.photoIntervalSec) }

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
                            text = "🖼 Photo 설정",
                            color = GeminiPalette.Primary,
                            fontSize = 20.sp,
                            fontWeight = FontWeight.Bold,
                        )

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

                        Text("전환 간격", color = GeminiPalette.TextMain, fontWeight = FontWeight.SemiBold)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            PHOTO_INTERVALS.forEach { (sec, label) ->
                                FilterChip(
                                    selected = intervalSec == sec,
                                    onClick = { intervalSec = sec },
                                    label = { Text(label) },
                                )
                            }
                        }

                        Spacer(modifier = Modifier.height(8.dp))

                        Button(
                            onClick = {
                                PhotoState.setFrame(selectedShape)
                                PhotoState.setEvery(intervalSec)
                                Widgets.changed(Kind.PHOTO)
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
                            Text("저장 및 적용")
                        }
                    }
                }
            }
        }
    }
}
