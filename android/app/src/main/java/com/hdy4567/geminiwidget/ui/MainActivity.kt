package com.hdy4567.geminiwidget.ui

import android.Manifest
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import com.hdy4567.geminiwidget.touch.TouchButton
import com.hdy4567.geminiwidget.widget.Widgets
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.Prefs
import com.hdy4567.geminiwidget.window.Windows
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Control panel: opens the windows (run_all), asks for the permission they need, autostart. */
class MainActivity : ComponentActivity() {
    private var canFloat by mutableStateOf(false)
    private var touchButton by mutableStateOf(false)
    private val askNotifications = registerForActivityResult(ActivityResultContracts.RequestPermission()) {}

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 33 && savedInstanceState == null) askNotifications.launch(Manifest.permission.POST_NOTIFICATIONS)
        setContent { MaterialTheme(colorScheme = darkColorScheme(primary = Color(0xFFD0BCFF), onPrimary = Color(0xFF381E72))) { Screen() } }
    }

    override fun onResume() {
        super.onResume()
        canFloat = Windows.canFloat
        touchButton = TouchButton.on
    }

    @Composable
    private fun Screen() = Column(
        Modifier.fillMaxSize().background(Color(0xFF1D1B26)).safeDrawingPadding().verticalScroll(rememberScrollState()).padding(20.dp).widthIn(max = 520.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        var autostart by remember { mutableStateOf(Prefs.autostart) }
        Text("✦ Gemini Widgets", color = Color(0xFFD0BCFF), fontSize = 22.sp, fontWeight = FontWeight.Bold)
        Text("창으로 열거나 🖥로 홈 화면에 고정하세요. 한 번에 한쪽만 움직입니다.", color = Color(0xFFCAC4D0), fontSize = 13.sp)
        if (!canFloat) {
            Line("'다른 앱 위에 표시'를 허용하면 원본처럼 테두리 없이 항상 위에 떠요. 허용하지 않으면 일반 창으로 열립니다.") {
                Button(onClick = { startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName"))) }) { Text("허용하기") }
            }
        }
        for (kind in Kind.MAIN) {
            Line(kind.title) {
                val open = Windows.open.containsKey(kind)
                if (kind == Kind.EARTH) TextButton(onClick = { startActivity(Intent(this@MainActivity, EarthConfigActivity::class.java)) }) { Text("출발지") }
                TextButton(onClick = { Widgets.pin(kind) }) { Text("🖥 고정") }
                OutlinedButton(onClick = { Windows.toggle(kind) }) { Text(if (open) "숨기기" else "열기") }
            }
        }
        Line("잠금 화면 달 버튼 — 누르면 화면 끄기") {
            TextButton(onClick = { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) }) { Text(if (touchButton) "끄기" else "켜기") }
        }
        Line("로그인하면 자동으로 열기") {
            Switch(checked = autostart, onCheckedChange = { autostart = it; Prefs.autostart = it })
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { Windows.showAll() }) { Text("모두 열기") }
            OutlinedButton(onClick = { Windows.quit() }) { Text("완전 종료") }
        }
    }

    @Composable
    private fun Line(text: String, action: @Composable () -> Unit) = Row(
        Modifier.fillMaxWidth().background(Color(0xFF292536), RoundedCornerShape(12.dp)).padding(horizontal = 14.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(text, color = Color(0xFFF3EDF7), fontSize = 14.sp, modifier = Modifier.weight(1f).padding(end = 10.dp))
        action()
    }
}
