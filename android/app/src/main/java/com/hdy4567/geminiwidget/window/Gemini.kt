package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.App
import android.content.ClipData
import android.content.ClipboardManager
import android.view.KeyEvent
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsHoveredAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.PointerIcon
import androidx.compose.ui.input.pointer.pointerHoverIcon
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.gemini.GeminiResult
import com.hdy4567.geminiwidget.core.gemini.GeminiStatusTone
import com.hdy4567.geminiwidget.core.gemini.GeminiWebApiClient
import com.hdy4567.geminiwidget.widget.Widgets
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// widgets/widget.py
private val Surface = Color(0xFF1D1B26)
private val Card = Color(0xFF292536)
private val Outline = Color(0xFFA855F7)
private val Primary = Color(0xFFD0BCFF)
private val PrimaryHover = Color(0xFFEADDFF)
private val OnPrimary = Color(0xFF381E72)
private val TextMain = Color(0xFFF3EDF7)
private val TextMuted = Color(0xFFCAC4D0)
private val Success = Color(0xFFA8DAB5)
private val Warning = Color(0xFFF28B82)
private val Handle = Color(0xFF9A82DB)
private val Dark = Color(0xFF1E1F20)
private val DarkBar = Color(0xFF282A2C)
private val Blue = Color(0xFF8AB4F8)
private val Light = Color(0xFFE3E3E3)
private val DarkBtn = Color(0xFF3C4043)
private const val IDLE = "질문을 작성하고 Enter를 누르세요"

object GeminiState {
    var input by mutableStateOf(TextFieldValue(""))
    var status by mutableStateOf(IDLE)
        private set
    var statusColor by mutableStateOf(TextMuted)
        private set
    var question by mutableStateOf(Prefs.store.lastPrompt)
    var answer by mutableStateOf(Prefs.store.lastResponse)
    var memos by mutableStateOf(Prefs.store.taskMemos)
        private set
    private var reset: Job? = null

    fun flash(message: String, color: Color = Success, ms: Long = 2500) {
        reset?.cancel()
        status = message
        statusColor = color
        reset = App.scope.launch {
            delay(ms)
            status = IDLE
            statusColor = TextMuted
        }
    }

    fun copy(text: String) = App.instance.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("Gemini", text))

    fun saveMemos(list: List<String>) {
        memos = list
        Prefs.store.taskMemos = list
    }

    fun submit() {
        val content = input.text.trim()
        if (content.isEmpty()) return flash("⚠️ 질문을 먼저 입력해주세요", Warning)
        input = TextFieldValue("")
        if (Prefs.store.apiKey.isBlank()) {
            // The desktop pastes into the browser by itself; Android keeps other apps out of reach.
            copy(content)
            App.openUrl(Prefs.store.targetUrl)
            return flash("📋 질문을 복사했어요. 웹에 붙여넣으세요", Primary, 3500)
        }
        flash("🌐 [1/2] Gemini Web API 요청 전송 중...", Primary, 5000)
        App.scope.launch {
            val result = GeminiWebApiClient(apiKey = Prefs.store.apiKey, model = Prefs.store.geminiModel).generateContent(
                content,
                onStatus = { msg, tone -> App.scope.launch { flash(msg, color(tone), 4000) } },
            )
            when (result) {
                is GeminiResult.Success -> {
                    question = content
                    answer = result.text
                    Prefs.store.lastPrompt = content
                    Prefs.store.lastResponse = result.text
                    Prefs.store.lastStatus = "✨ ${content.take(24)}"
                    Windows.show(Kind.ANSWER)
                    flash("✨ 실제 응답 수신 완료!", Success, 3500)
                }
                is GeminiResult.Error -> {
                    // Nothing typed since: give the question back for another try.
                    if (input.text.isEmpty()) input = TextFieldValue(content, TextRange(content.length))
                    Prefs.store.lastStatus = "❌ ${result.message}"
                    flash("❌ ${result.message}", Warning, 4000)
                }
            }
            Widgets.changed(Kind.GEMINI)
        }
    }

    private fun color(tone: GeminiStatusTone) = when (tone) {
        GeminiStatusTone.SUCCESS -> Color(0xFF81C995)
        GeminiStatusTone.WARNING -> Color(0xFFFDD663)
        GeminiStatusTone.ERROR -> Warning
        else -> Blue
    }

    /** A click on a memo sends it at once, through the input box. */
    fun send(memo: String) {
        input = TextFieldValue(memo.trim())
        submit()
    }
}

private fun pt(size: Int) = (size * 96f / 72f).sp

@Composable
private fun Field(
    value: String, onChange: (String) -> Unit, modifier: Modifier, bg: Color, fg: Color, cursor: Color, size: Int, onEnter: () -> Unit = {}, pad: Int = 4,
) = BasicTextField(
    value = value, onValueChange = onChange, singleLine = true,
    textStyle = TextStyle(color = fg, fontSize = pt(size)), cursorBrush = SolidColor(cursor),
    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done), keyboardActions = KeyboardActions(onDone = { onEnter() }),
    modifier = modifier.background(bg).onPreviewKeyEvent { e ->
        val enter = e.key == Key.Enter || e.key == Key.NumPadEnter
        if (enter && e.type == KeyEventType.KeyDown) onEnter()
        enter
    }.padding(horizontal = pad.dp, vertical = pad.dp),
)

@Composable
private fun FlatButton(label: String, bg: Color, fg: Color, size: Int, bold: Boolean = false, hoverBg: Color = bg, padX: Int = 10, padY: Int = 4, onClick: () -> Unit) {
    val src = remember { MutableInteractionSource() }
    val hovered by src.collectIsHoveredAsState()
    Text(
        label, color = fg, fontSize = pt(size), fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal, maxLines = 1,
        modifier = Modifier.hoverable(src).pointerHoverIcon(PointerIcon.Hand).background(if (hovered) hoverBg else bg)
            .clickable(interactionSource = src, indication = null, onClick = onClick).padding(horizontal = padX.dp, vertical = padY.dp),
    )
}

@Composable
fun GeminiPanel(host: WindowHost) {
    val s = GeminiState
    val t = remember { WindowToggles(host) }
    val menu = remember { MenuState() }
    val focus = remember { FocusRequester() }
    var url by remember { mutableStateOf(Prefs.store.targetUrl) }
    var focused by remember { mutableStateOf(false) }
    var newline by remember { mutableStateOf(false) }
    val view = LocalView.current

    fun pin() {
        if (t.toggleTopmost()) s.flash(if (t.topmost) "📌 항상 위 고정 꺼짐" else "📌 항상 위 고정 켜짐", Primary, 1500)
    }
    fun resetPosition() {
        Windows.resetPosition(Kind.GEMINI)
        s.flash("📍 위치가 기본값으로 복원되었습니다", Primary, 1500)
    }
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }

    val shape = RoundedCornerShape(28.dp)
    Box(Modifier.fillMaxSize().padding(2.dp).background(Surface, shape).border(1.5.dp, Outline, shape)) {
        Box(
            Modifier.fillMaxSize().windowGestures(host, t.locked, onMenu = { x, y ->
                menu.open(x, y, listOf(
                    Item("📌 항상 위에 고정 토글") { pin() },
                    t.lockItem { s.flash(it, Primary, 1800) },
                    Item("📍 기본 위치로 리셋") { resetPosition() },
                    Item("🔑 Gemini API 키 설정") { Windows.show(Kind.API_KEY) },
                    null,
                    Item("_ 트레이로 숨기기") { Windows.hide(Kind.GEMINI) },
                    Item("✕ 완전 종료") { Windows.quit() },
                ))
            }),
        )
        Column(Modifier.fillMaxSize().padding(horizontal = 10.dp, vertical = 6.dp)) {
            Box(Modifier.fillMaxWidth().height(34.dp), contentAlignment = Alignment.Center) {
                Box(Modifier.align(Alignment.Center).padding(end = 60.dp).size(32.dp, 4.dp).background(Handle, RoundedCornerShape(2.dp)))
                Row(Modifier.align(Alignment.CenterStart), verticalAlignment = Alignment.CenterVertically) {
                    Text("✦", color = Primary, fontSize = pt(12), fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 4.dp, end = 3.dp))
                    Text("Gemini", color = TextMain, fontSize = pt(10), fontWeight = FontWeight.Bold)
                }
                Row(Modifier.align(Alignment.CenterEnd)) {
                    IconBtn("🖥", true, TextMuted, Card, TextMain) { Widgets.pin(Kind.GEMINI) }
                    IconBtn("📝", true, TextMuted, Card, TextMain) { Windows.toggle(Kind.MEMOS) }
                    IconBtn("🔑", true, TextMuted, Card, TextMain) { Windows.show(Kind.API_KEY) }
                    IconBtn("📌", t.topmost, TextMuted, Card, TextMain) { pin() }
                    IconBtn("—", true, TextMuted, Card, TextMain) { Windows.hide(Kind.GEMINI) }
                    IconBtn("✕", true, TextMuted, Color(0xFFD93025), Color.White) { Windows.hide(Kind.GEMINI) }
                }
            }
            Text(s.status, color = s.statusColor, fontSize = pt(8), maxLines = 1, modifier = Modifier.padding(start = 4.dp, bottom = 4.dp))
            Row(Modifier.fillMaxWidth().padding(horizontal = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("🌐", fontSize = pt(8), modifier = Modifier.padding(start = 2.dp, end = 4.dp))
                Field(url, { url = it; Prefs.store.targetUrl = it }, Modifier.weight(1f), Card, TextMuted, Primary, 8, pad = 3)
            }
            Spacer(Modifier.height(6.dp))
            Box(
                Modifier.fillMaxWidth().weight(1f).padding(horizontal = 2.dp).background(Card).border(1.dp, if (focused) Primary else Outline)
                    .padding(horizontal = 9.dp, vertical = 7.dp),
            ) {
                BasicTextField(
                    value = s.input, onValueChange = { s.input = it },
                    textStyle = TextStyle(color = TextMain, fontSize = pt(10)), cursorBrush = SolidColor(Primary),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send), keyboardActions = KeyboardActions(onSend = { s.submit() }),
                    decorationBox = { inner ->
                        if (s.input.text.isEmpty()) Text("Gemini에게 물어볼 내용을 입력하세요...", color = TextMuted, fontSize = pt(10))
                        inner()
                    },
                    modifier = Modifier.fillMaxSize().focusRequester(focus).onFocusChanged { focused = it.isFocused }.onPreviewKeyEvent { e ->
                        if (newline || (e.key != Key.Enter && e.key != Key.NumPadEnter)) return@onPreviewKeyEvent false
                        if (e.type == KeyEventType.KeyDown) {
                            if (e.isShiftPressed) {
                                // The field itself has to insert the line break: replacing its text from
                                // outside restarts the keyboard, which swallows the next letter.
                                newline = true
                                for (action in intArrayOf(KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP)) {
                                    view.dispatchKeyEvent(KeyEvent(action, KeyEvent.KEYCODE_ENTER))
                                }
                                newline = false
                            } else {
                                s.submit()
                            }
                        }
                        true
                    },
                )
            }
            Row(Modifier.fillMaxWidth().padding(start = 2.dp, end = 2.dp, top = 8.dp, bottom = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Enter 전송 | Shift+Enter 줄바꿈 | Esc 숨김", color = TextMuted, fontSize = pt(7), maxLines = 1, modifier = Modifier.weight(1f))
                FlatButton("전송 ✦", Primary, OnPrimary, 9, bold = true, hoverBg = PrimaryHover, padX = 12, padY = 3) { s.submit() }
            }
        }
        Menu(menu, DarkBar, DarkBtn, Light)
    }
}

/** Title strip of the secondary windows: the desktop has a system title bar there. */
@Composable
private fun TitleBar(host: WindowHost, text: String, bg: Color, fg: Color, size: Int = 9) =
    Box(Modifier.fillMaxWidth().height(32.dp).background(bg)) {
        Box(Modifier.fillMaxSize().windowGestures(host, false))
        Text(text, color = fg, fontSize = pt(size), fontWeight = FontWeight.Bold, maxLines = 1, modifier = Modifier.align(Alignment.CenterStart).padding(start = 8.dp, end = 34.dp))
        Box(Modifier.align(Alignment.CenterEnd).padding(end = 6.dp)) { IconBtn("✕", color = Light, hoverBg = DarkBtn, size = 10.7f) { Windows.hide(host.kind) } }
    }

@Composable
fun AnswerPanel(host: WindowHost) = Column(Modifier.fillMaxSize().background(Dark)) {
    val s = GeminiState
    TitleBar(host, "✨ Gemini: ${s.question.take(16)}...", DarkBar, Blue)
    Box(Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()).padding(8.dp)) {
        SelectionContainer { Text(s.answer, color = Light, fontSize = pt(10)) }
    }
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 6.dp), horizontalArrangement = Arrangement.SpaceBetween) {
        FlatButton("📋 답변 복사", Blue, Color(0xFF131314), 8, bold = true) { s.copy(s.answer); s.flash("📋 답변 복사 완료!") }
        FlatButton("🌐 웹에서 열기", DarkBtn, Light, 8) { App.openUrl(GeminiWebApiClient.GEMINI_WEB_URL) }
    }
}

@Composable
fun MemoPanel(host: WindowHost) = Box(Modifier.fillMaxSize().background(Surface)) {
    val s = GeminiState
    var text by remember { mutableStateOf("") }
    val focus = remember { FocusRequester() }
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    fun add() {
        if (text.isNotBlank()) s.saveMemos(s.memos + text.trim())
        text = ""
    }
    Column(Modifier.fillMaxSize()) {
        TitleBar(host, "📝 Task 메모 (클릭 시 즉시 전송)", Surface, Primary)
        Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Field(text, { text = it }, Modifier.weight(1f).focusRequester(focus), Card, TextMain, Primary, 9, ::add)
            Spacer(Modifier.width(4.dp))
            FlatButton("+", Primary, OnPrimary, 9, bold = true) { add() }
        }
        Column(Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 8.dp, vertical = 4.dp)) {
            s.memos.forEachIndexed { i, memo ->
                val src = remember { MutableInteractionSource() }
                val hovered by src.collectIsHoveredAsState()
                Row(Modifier.fillMaxWidth().padding(vertical = 2.dp).background(Card), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        memo, color = if (hovered) Color.White else TextMain, fontSize = pt(9), maxLines = 1,
                        modifier = Modifier.weight(1f).hoverable(src).pointerHoverIcon(PointerIcon.Hand).background(if (hovered) Outline else Color.Transparent)
                            .clickable(interactionSource = src, indication = null) { s.send(memo) }.padding(horizontal = 6.dp, vertical = 5.dp),
                    )
                    IconBtn("✕", color = TextMuted, hoverBg = Card, size = 10.7f) { s.saveMemos(s.memos.filterIndexed { n, _ -> n != i }) }
                }
            }
        }
    }
    ResizeGrip(host, false, Modifier.align(Alignment.BottomEnd))
}

@Composable
fun ApiKeyPanel(host: WindowHost) = Column(Modifier.fillMaxSize().background(Dark)) {
    var key by remember { mutableStateOf(Prefs.store.apiKey) }
    var model by remember { mutableStateOf(Prefs.store.geminiModel) }
    fun save() {
        Prefs.store.geminiModel = model
        if (key.isNotBlank()) {
            Prefs.store.apiKey = key
            GeminiState.flash("🔑 API 키 저장 완료!")
        }
        Windows.hide(Kind.API_KEY)
    }
    TitleBar(host, "🔑 Gemini Web API 키 설정", Dark, Blue, 11)
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 6.dp)) {
        Text("Google AI Studio에서 무료로 발급받은 API 키를 입력하면\n실제 Web API로 위젯 내에서 즉시 응답을 받습니다.", color = Color(0xFF9AA0A6), fontSize = pt(8), lineHeight = 15.sp)
        Spacer(Modifier.height(10.dp))
        Field(key, { key = it }, Modifier.fillMaxWidth(), DarkBar, Light, Blue, 9, ::save, pad = 6)
        Spacer(Modifier.height(8.dp))
        Text("모델", color = Color(0xFF9AA0A6), fontSize = pt(8))
        Field(model, { model = it }, Modifier.fillMaxWidth(), DarkBar, Light, Blue, 9, ::save, pad = 6)
        Spacer(Modifier.height(12.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            FlatButton("저장", Blue, Color(0xFF131314), 9, bold = true, padX = 14) { save() }
            FlatButton("무료 API 키 발급받기 ↗", DarkBtn, Blue, 8) { App.openUrl(GeminiWebApiClient.AI_STUDIO_KEY_URL) }
        }
    }
}
