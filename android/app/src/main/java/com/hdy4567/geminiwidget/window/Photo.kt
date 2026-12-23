package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.App
import android.content.Intent
import android.graphics.Bitmap
import android.os.Bundle
import android.provider.MediaStore
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.photo.PhotoCardComposer
import com.hdy4567.geminiwidget.core.photo.PhotoFrameShape
import com.hdy4567.geminiwidget.core.photo.PhotoStorageManager
import com.hdy4567.geminiwidget.widget.Widgets
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

object PhotoState {
    private val cache by lazy { WidgetCacheManager(App.instance) }
    var count by mutableIntStateOf(cache.listRawPhotoFiles().size)
        private set
    var index by mutableIntStateOf(0)
        private set

    /** Goes up on every step, so a manual ◀ ▶ restarts the countdown even with one photo. */
    var steps by mutableIntStateOf(0)
        private set

    /** Goes up when other photos were picked. */
    var album by mutableIntStateOf(0)
        private set
    var paused by mutableStateOf(Prefs.store.photoPaused)
        private set
    var interval by mutableIntStateOf(Prefs.store.photoIntervalSec)
        private set
    var shape by mutableStateOf(PhotoFrameShape.fromKey(Prefs.store.photoFrameStyle))
        private set
    var status by mutableStateOf("${Prefs.store.photoIntervalSec}s")

    /** The home-screen widget may have moved on, or picked and paused, since the window was last open. */
    fun resume() {
        count = cache.listRawPhotoFiles().size
        index = Prefs.store.photoRotation.settle(count)
        paused = Prefs.store.photoPaused
    }

    fun togglePause() {
        paused = !paused
        Prefs.store.photoPaused = paused
    }

    fun step(delta: Int) {
        if (count == 0) return
        index = (index + delta).mod(count)
        steps++
    }

    fun setEvery(sec: Int) {
        interval = sec
        Prefs.store.photoIntervalSec = sec
        status = "${sec}초 간격"
    }

    fun setFrame(s: PhotoFrameShape) {
        shape = s
        Prefs.store.photoFrameStyle = s.key
        status = "디자인: ${s.key}"
    }

    fun picked() {
        count = cache.listRawPhotoFiles().size
        index = 0
        Prefs.store.photoRotation.started(1)
        Prefs.store.photoCurrentIndex = 0
        album++
        steps++
        Widgets.changed(Kind.PHOTO)
    }

    fun pick(account: Boolean = false) = App.instance.startActivity(
        Intent(App.instance, PickerActivity::class.java).putExtra(PickerActivity.ACCOUNT, account).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
    )
}

/** Hosts the system photo picker (device and Google Photos), which only an activity can open. */
class PickerActivity : ComponentActivity() {
    private val picker = registerForActivityResult(ActivityResultContracts.PickMultipleVisualMedia()) { uris ->
        if (uris.isEmpty()) return@registerForActivityResult finish()
        PhotoState.status = "사진 가져오는 중..."
        App.scope.launch {
            PhotoStorageManager(App.instance, WidgetCacheManager(App.instance)).importUris(uris)
            PhotoState.picked()
            finish()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) return
        if (intent.getBooleanExtra(ACCOUNT, false)) {
            // The picker keeps its Google account in its own settings page.
            val ok = runCatching { startActivity(Intent(MediaStore.ACTION_PICK_IMAGES_SETTINGS)) }.isSuccess
            if (ok) return finish()
        }
        picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
    }

    companion object {
        const val ACCOUNT = "account"
    }
}

private val SIZES = listOf(Triple(240, 180, "소형"), Triple(320, 240, "기본"), Triple(420, 315, "중형"), Triple(520, 390, "대형"))
val PHOTO_INTERVALS = listOf(5 to "5초", 10 to "10초", 30 to "30초", 60 to "1분", 300 to "5분")
private val LAST_OF_GROUP = setOf(PhotoFrameShape.FLOWER, PhotoFrameShape.AIRMAIL, PhotoFrameShape.TAG, PhotoFrameShape.STRIP)
private const val FADE_MS = 210 // 6 steps of 35 ms

@Composable
fun PhotoPanel(host: WindowHost) {
    val s = PhotoState
    val t = remember { WindowToggles(host) }
    val hover = rememberHover()
    val menu = remember { MenuState() }
    var card by remember { mutableStateOf<Bitmap?>(null) }
    var before by remember { mutableStateOf<Bitmap?>(null) }
    val fade = remember { Animatable(1f) }

    LaunchedEffect(s.steps, s.paused, s.interval, s.count) {
        if (s.paused || s.count == 0) return@LaunchedEffect
        App.tick(s.interval * 1000L)
        s.step(1)
    }

    BoxWithConstraints(Modifier.fillMaxSize().trackHover(hover)) {
        val w = maxWidth.asInt()
        val h = maxHeight.asInt()
        LaunchedEffect(s.index, s.album, s.shape, w, h) {
            if (s.count == 0) return@LaunchedEffect
            val scale = Windows.density().coerceAtLeast(1f)
            Prefs.store.photoCurrentIndex = s.index
            val next = withContext(Dispatchers.Default) {
                PhotoCardComposer(App.instance).compose((w - 8).coerceAtLeast(60), (h - 8).coerceAtLeast(60), scale)
            } ?: return@LaunchedEffect
            val old = card
            val slide = lastShown != null && lastShown != s.index to s.album
            lastShown = s.index to s.album
            s.status = "${s.index + 1}/${s.count} (${s.interval}s)"
            if (slide && old != null && old.width == next.width && old.height == next.height) {
                before = old
                fade.snapTo(0f)
                card = next
                fade.animateTo(1f, tween(FADE_MS, easing = LinearEasing))
            } else {
                fade.snapTo(1f)
                card = next
            }
            before = null
        }

        val drag = Modifier.windowGestures(
            host, t.locked,
            onClick = { _, mouse -> if (!mouse) { hover.tapped = !hover.tapped; hover.taps++ } },
            onMenu = { x, y ->
                menu.open(x, y, listOf(
                    Item("📐 크기 조절", enabled = !t.locked && host.floating, sub = SIZES.map { (sw, sh, label) ->
                        Item("$label ($sw×$sh)") { host.resizeTo(sw, sh); host.settle() }
                    }),
                    t.lockItem { s.status = it },
                    null,
                    Item("👤 Google 계정 전환/선택") { s.pick(account = true) },
                    null,
                ) + PHOTO_INTERVALS.map { (sec, label) -> Item("⏱ 전환 간격: $label") { s.setEvery(sec) } } + listOf(
                    null,
                    Item("✕ 종료") { Windows.hide(Kind.PHOTO) },
                ))
            },
        )
        val now = card
        if (now == null) {
            Box(Modifier.fillMaxSize().padding(4.dp).background(Color(0xFF1F242D)).then(drag), contentAlignment = Alignment.Center) {
                Text("☁️\n\nGoogle Photos 사진을 선택하세요", color = Color(0xFF9AA5B1), fontSize = 13.3.sp, textAlign = TextAlign.Center)
            }
        } else {
            Canvas(Modifier.fillMaxSize().padding(4.dp).then(drag).graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }) {
                val to = IntSize(size.width.toInt(), size.height.toInt())
                val old = before
                if (old != null) drawImage(old.asImageBitmap(), dstSize = to, alpha = 1f - fade.value)
                drawImage(now.asImageBitmap(), dstSize = to, alpha = fade.value, blendMode = if (old != null) BlendMode.Plus else BlendMode.SrcOver)
            }
        }

        if (hover.shown || menu.items != null) {
            Pill(Modifier.align(Alignment.TopEnd).padding(12.dp)) {
                IconBtn("🖥") { Widgets.pin(Kind.PHOTO) }
                IconBtn("🎨") {
                    menu.open((w - 180).toFloat(), 38f, PhotoFrameShape.entries.flatMap { f ->
                        val item = Item((if (s.shape == f) "✓ " else "   ") + f.label) { s.setFrame(f) }
                        if (f in LAST_OF_GROUP) listOf(item, null) else listOf(item)
                    })
                }
                IconBtn("☁️") { s.pick() }
                IconBtn("📌", t.topmost) { t.toggleTopmost() }
                IconBtn("—") { Windows.hide(Kind.PHOTO) }
                IconBtn("✕") { Windows.hide(Kind.PHOTO) }
            }
            Pill(Modifier.align(Alignment.BottomCenter).padding(12.dp)) {
                Text(s.status, color = Color(0xFF9AA5B1), fontSize = 10.7.sp, maxLines = 1, modifier = Modifier.padding(start = 8.dp, end = 4.dp))
                IconBtn("◀", size = 10.7f) { s.step(-1) }
                IconBtn(if (s.paused) "▶" else "❚❚", size = 10.7f) { s.togglePause() }
                IconBtn("▶", size = 10.7f) { s.step(1) }
            }
            ResizeGrip(host, t.locked, Modifier.align(Alignment.BottomEnd).padding(8.dp))
        }
        Menu(menu, Color(0xFF282E38), PillHover, Color(0xFFECEFF4))
    }
}

private var lastShown: Pair<Int, Int>? = null
