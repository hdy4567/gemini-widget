package com.hdy4567.geminiwidget.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Key
import androidx.compose.material.icons.filled.OpenInBrowser
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.widget.refreshAll
import com.hdy4567.geminiwidget.core.gemini.GeminiResult
import com.hdy4567.geminiwidget.core.gemini.GeminiStatusTone
import com.hdy4567.geminiwidget.core.gemini.GeminiWebApiClient
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.gemini.GeminiGlanceWidget
import kotlinx.coroutines.launch

/**
 * Floating translucent Material 3 popup launched from GeminiGlanceWidget.
 * Hosts prompt input, GeminiWebApiClient call + response card, Task Memos, and API Key settings.
 */
class GeminiPromptActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val initialTab = intent?.getIntExtra(EXTRA_OPEN_TAB, TAB_ASK) ?: TAB_ASK
        val store = WidgetSettingsStore(this)

        setContent {
            GeminiWidgetTheme {
                GeminiPopupScreen(
                    store = store,
                    initialTab = initialTab,
                    onClose = { finish() },
                )
            }
        }
    }

    companion object {
        const val EXTRA_OPEN_TAB = "open_tab"
        const val TAB_ASK = 0
        const val TAB_MEMOS = 1
        const val TAB_API_KEY = 2
    }
}

@Composable
private fun GeminiPopupScreen(
    store: WidgetSettingsStore,
    initialTab: Int,
    onClose: () -> Unit,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var selectedTab by remember { mutableIntStateOf(initialTab) }
    var promptText by remember { mutableStateOf("") }
    var statusText by remember { mutableStateOf(store.lastStatus) }
    var statusTone by remember { mutableStateOf(GeminiStatusTone.INFO) }
    var responseText by remember { mutableStateOf(store.lastResponse) }
    var lastPromptTitle by remember { mutableStateOf(store.lastPrompt) }
    var isLoading by remember { mutableStateOf(false) }

    var apiKeyInput by remember { mutableStateOf(store.apiKey) }
    var modelInput by remember { mutableStateOf(store.geminiModel) }
    var memos by remember { mutableStateOf(store.taskMemos) }
    var newMemoText by remember { mutableStateOf("") }

    fun submitPrompt(text: String) {
        val clean = text.trim()
        if (isLoading) return
        if (clean.isEmpty()) {
            statusText = "⚠️ 질문을 먼저 입력해주세요"
            statusTone = GeminiStatusTone.WARNING
            return
        }
        if (store.apiKey.isBlank()) {
            // Same as the desktop widget without a key: hand the question to the web page.
            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
            cm.setPrimaryClip(ClipData.newPlainText("Gemini Prompt", clean))
            promptText = ""
            statusText = "📋 질문을 복사했어요. Gemini 웹에 붙여넣으세요"
            statusTone = GeminiStatusTone.INFO
            context.startActivity(
                Intent(Intent.ACTION_VIEW, Uri.parse(store.targetUrl)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
            return
        }
        isLoading = true
        lastPromptTitle = clean
        promptText = ""
        selectedTab = GeminiPromptActivity.TAB_ASK

        scope.launch {
            val client = GeminiWebApiClient(
                apiKeyProvider = { store.apiKey },
                model = store.geminiModel,
            )
            val result = client.generateContent(
                prompt = clean,
                onStatus = { msg, tone ->
                    statusText = msg
                    statusTone = tone
                },
            )
            when (result) {
                is GeminiResult.Success -> {
                    responseText = result.text
                    store.lastPrompt = clean
                    store.lastResponse = result.text
                    store.lastStatus = "✨ 응답 수신 완료 (${result.usage?.totalTokenCount ?: 0} tok)"
                    statusText = store.lastStatus
                    statusTone = GeminiStatusTone.SUCCESS
                }
                is GeminiResult.Error -> {
                    store.lastStatus = "❌ ${result.message}"
                    statusText = store.lastStatus
                    statusTone = GeminiStatusTone.ERROR
                }
            }
            GeminiGlanceWidget().refreshAll(context)
            isLoading = false
        }
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.45f))
            .imePadding()
            .padding(16.dp),
        contentAlignment = Alignment.Center,
    ) {
        Card(
            modifier = Modifier.widthIn(max = 420.dp).fillMaxWidth(),
            shape = RoundedCornerShape(28.dp),
            colors = CardDefaults.cardColors(containerColor = GeminiPalette.BgSurface),
            border = BorderStroke(1.5.dp, GeminiPalette.Outline),
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                // Header
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "✦ Gemini",
                        color = GeminiPalette.Primary,
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    Spacer(modifier = Modifier.weight(1f))
                    IconButton(onClick = {
                        context.startActivity(
                            Intent(Intent.ACTION_VIEW, Uri.parse(store.targetUrl)).apply {
                                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                            },
                        )
                    }) {
                        Icon(Icons.Default.OpenInBrowser, contentDescription = "Open Web", tint = GeminiPalette.TextMuted)
                    }
                    IconButton(onClick = onClose) {
                        Icon(Icons.Default.Close, contentDescription = "Close", tint = GeminiPalette.TextMuted)
                    }
                }

                // Tab chips
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = selectedTab == GeminiPromptActivity.TAB_ASK,
                        onClick = { selectedTab = GeminiPromptActivity.TAB_ASK },
                        label = { Text("질문") },
                    )
                    FilterChip(
                        selected = selectedTab == GeminiPromptActivity.TAB_MEMOS,
                        onClick = { selectedTab = GeminiPromptActivity.TAB_MEMOS },
                        label = { Text("📝 메모 (${memos.size})") },
                    )
                    FilterChip(
                        selected = selectedTab == GeminiPromptActivity.TAB_API_KEY,
                        onClick = { selectedTab = GeminiPromptActivity.TAB_API_KEY },
                        label = { Text("🔑 API 키") },
                    )
                }

                Spacer(modifier = Modifier.height(8.dp))

                when (selectedTab) {
                    GeminiPromptActivity.TAB_ASK -> {
                        Text(
                            text = statusText,
                            color = when (statusTone) {
                                GeminiStatusTone.SUCCESS -> GeminiPalette.Success
                                GeminiStatusTone.WARNING, GeminiStatusTone.ERROR -> GeminiPalette.Warning
                                else -> GeminiPalette.TextMuted
                            },
                            fontSize = 12.sp,
                        )
                        Spacer(modifier = Modifier.height(8.dp))

                        OutlinedTextField(
                            value = promptText,
                            onValueChange = { promptText = it },
                            modifier = Modifier.fillMaxWidth().onPreviewKeyEvent { e ->
                                val enter = e.key == Key.Enter || e.key == Key.NumPadEnter
                                if (enter && !e.isShiftPressed) {
                                    if (e.type == KeyEventType.KeyDown) submitPrompt(promptText)
                                    true
                                } else {
                                    false
                                }
                            },
                            placeholder = { Text("Gemini에게 물어볼 내용을 입력하세요...", color = GeminiPalette.TextMuted) },
                            minLines = 3,
                            maxLines = 5,
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedBorderColor = GeminiPalette.Primary,
                                unfocusedBorderColor = GeminiPalette.Outline.copy(alpha = 0.6f),
                                focusedContainerColor = GeminiPalette.BgCard,
                                unfocusedContainerColor = GeminiPalette.BgCard,
                                focusedTextColor = GeminiPalette.TextMain,
                                unfocusedTextColor = GeminiPalette.TextMain,
                            ),
                        )

                        Spacer(modifier = Modifier.height(10.dp))

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            if (promptText.isNotBlank()) {
                                TextButton(onClick = {
                                    store.addTaskMemo(promptText)
                                    memos = store.taskMemos
                                    statusText = "📝 메모에 저장됨"
                                    statusTone = GeminiStatusTone.INFO
                                }) {
                                    Text("메모 저장", color = GeminiPalette.Primary)
                                }
                            }
                            Spacer(modifier = Modifier.weight(1f))
                            Button(
                                onClick = { submitPrompt(promptText) },
                                enabled = !isLoading,
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = GeminiPalette.Primary,
                                    contentColor = GeminiPalette.OnPrimary,
                                ),
                            ) {
                                if (isLoading) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.height(18.dp).width(18.dp),
                                        strokeWidth = 2.dp,
                                        color = GeminiPalette.OnPrimary,
                                    )
                                } else {
                                    Text("전송 ✦", fontWeight = FontWeight.Bold)
                                }
                            }
                        }

                        if (responseText.isNotBlank()) {
                            Spacer(modifier = Modifier.height(12.dp))
                            Column(modifier = Modifier.fillMaxWidth().background(AnswerBg)) {
                                Text(
                                    text = "✨ Gemini: ${lastPromptTitle.take(16)}...",
                                    color = AnswerBlue,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.Bold,
                                    maxLines = 1,
                                    modifier = Modifier.fillMaxWidth().background(AnswerHeader).padding(8.dp),
                                )
                                Box(
                                    modifier = Modifier.fillMaxWidth().heightIn(max = 240.dp)
                                        .verticalScroll(rememberScrollState()).padding(10.dp),
                                ) {
                                    Text(responseText, color = AnswerText, fontSize = 13.sp, lineHeight = 19.sp)
                                }
                                Row(modifier = Modifier.fillMaxWidth().padding(8.dp)) {
                                    AnswerButton("📋 답변 복사", AnswerBlue, Color(0xFF131314)) {
                                        val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                                        cm.setPrimaryClip(ClipData.newPlainText("Gemini Response", responseText))
                                        statusText = "📋 답변 복사 완료!"
                                        statusTone = GeminiStatusTone.SUCCESS
                                    }
                                    Spacer(modifier = Modifier.weight(1f))
                                    AnswerButton("🌐 웹에서 열기", Color(0xFF3C4043), AnswerText) {
                                        context.startActivity(
                                            Intent(Intent.ACTION_VIEW, Uri.parse(store.targetUrl)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                                        )
                                    }
                                }
                            }
                        }
                    }

                    GeminiPromptActivity.TAB_MEMOS -> {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            OutlinedTextField(
                                value = newMemoText,
                                onValueChange = { newMemoText = it },
                                modifier = Modifier.weight(1f),
                                placeholder = { Text("새 Task 메모...", color = GeminiPalette.TextMuted) },
                                singleLine = true,
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Button(onClick = {
                                if (newMemoText.isNotBlank()) {
                                    store.addTaskMemo(newMemoText)
                                    memos = store.taskMemos
                                    newMemoText = ""
                                }
                            }) {
                                Text("추가")
                            }
                        }
                        Spacer(modifier = Modifier.height(8.dp))
                        LazyColumn(modifier = Modifier.heightIn(max = 260.dp)) {
                            items(memos) { memo ->
                                Card(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(vertical = 4.dp)
                                        .clickable { submitPrompt(memo) },
                                    colors = CardDefaults.cardColors(containerColor = GeminiPalette.BgCard),
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                    ) {
                                        Text(
                                            text = memo,
                                            color = GeminiPalette.TextMain,
                                            modifier = Modifier.weight(1f),
                                            fontSize = 13.sp,
                                        )
                                        IconButton(onClick = {
                                            store.removeTaskMemo(memo)
                                            memos = store.taskMemos
                                        }) {
                                            Icon(Icons.Default.Delete, contentDescription = "Delete", tint = GeminiPalette.TextMuted)
                                        }
                                    }
                                }
                            }
                        }
                    }

                    GeminiPromptActivity.TAB_API_KEY -> {
                        OutlinedTextField(
                            value = apiKeyInput,
                            onValueChange = { apiKeyInput = it },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text("Gemini API Key") },
                            visualTransformation = PasswordVisualTransformation(),
                            singleLine = true,
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        OutlinedTextField(
                            value = modelInput,
                            onValueChange = { modelInput = it },
                            modifier = Modifier.fillMaxWidth(),
                            label = { Text("Model") },
                            singleLine = true,
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = {
                                    store.apiKey = apiKeyInput
                                    store.geminiModel = modelInput
                                    statusText = if (store.apiKey.isNotBlank()) "🔑 API 키 저장됨" else "API 키가 비어 있습니다"
                                    statusTone = GeminiStatusTone.SUCCESS
                                    scope.launch { GeminiGlanceWidget().refreshAll(context) }
                                    selectedTab = GeminiPromptActivity.TAB_ASK
                                },
                            ) {
                                Icon(Icons.Default.Key, contentDescription = null)
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("저장")
                            }
                            OutlinedButton(onClick = {
                                context.startActivity(
                                    Intent(Intent.ACTION_VIEW, Uri.parse(GeminiWebApiClient.AI_STUDIO_KEY_URL)).apply {
                                        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                                    },
                                )
                            }) {
                                Text("AI Studio 발급")
                            }
                        }
                    }
                }
            }
        }
    }
}

private val AnswerBg = Color(0xFF1E1F20)
private val AnswerHeader = Color(0xFF282A2C)
private val AnswerBlue = Color(0xFF8AB4F8)
private val AnswerText = Color(0xFFE3E3E3)

@Composable
private fun AnswerButton(label: String, bg: Color, fg: Color, onClick: () -> Unit) {
    Text(
        text = label,
        color = fg,
        fontSize = 11.sp,
        fontWeight = FontWeight.Bold,
        modifier = Modifier.clickable(onClick = onClick).background(bg).padding(horizontal = 10.dp, vertical = 6.dp),
    )
}
