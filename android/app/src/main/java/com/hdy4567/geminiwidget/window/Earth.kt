package com.hdy4567.geminiwidget.window

import com.hdy4567.geminiwidget.App
import android.graphics.Bitmap
import androidx.compose.foundation.Image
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
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.PointerIcon
import androidx.compose.ui.input.pointer.pointerHoverIcon
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.core.earth.EarthCardRenderer
import com.hdy4567.geminiwidget.core.earth.EarthGeo
import com.hdy4567.geminiwidget.core.earth.EarthItem
import com.hdy4567.geminiwidget.core.earth.EarthRepository
import com.hdy4567.geminiwidget.core.earth.EarthShelf
import com.hdy4567.geminiwidget.core.earth.EarthStubStyle
import com.hdy4567.geminiwidget.core.settings.WidgetSettingsStore
import com.hdy4567.geminiwidget.widget.Widgets
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

object EarthState {
    private const val QUEUE = 5
    private val repo by lazy { EarthRepository(WidgetCacheManager(App.instance)) }
    private val queue = ArrayDeque<EarthItem>()
    private var refill: Job? = null
    private var parking: Job? = null

    var item by mutableStateOf<EarthItem?>(null)
        private set
    var world by mutableStateOf<Bitmap?>(null)
        private set

    /** Goes up on every change of place, also when 🔄 restarts the countdown. */
    var steps by mutableIntStateOf(0)
        private set
    var style by mutableStateOf(EarthStubStyle.fromKey(Prefs.store.earthStubStyle))
        private set
    val ready get() = queue.size

    fun setStub(s: EarthStubStyle) {
        style = s
        Prefs.store.earthStubStyle = s.key
    }

    private fun size() = Windows.open[Kind.EARTH]?.bounds() ?: Windows.startBounds(Kind.EARTH)

    fun loadWorld() {
        if (world == null) App.scope.launch { world = repo.getOrFetchWorldMap() }
    }

    /** Keeps five places ready, so 🔄 answers at once. Stops with the window. */
    private fun fill() {
        if (refill?.isActive == true) return
        refill = App.scope.launch {
            while (queue.size < QUEUE && Windows.open.containsKey(Kind.EARTH)) {
                val b = size()
                val next = repo.fetchNextEarthItem(b.w, b.h)
                if (next.image == null) break // offline: try again with the next place
                queue.addLast(next)
            }
        }
    }

    /** Starts with the place the home-screen widget is showing. */
    suspend fun resume() {
        parking?.join()
        if (item != null) return
        val places = withContext(Dispatchers.IO) { EarthShelf(App.instance).load() }.filter { it.image != null }
        val first = Prefs.store.earthRotation.settle(places.size)
        queue.addAll(places.drop(first) + places.take(first))
        next()
    }

    /** The window is gone: leaves its places to the widget and keeps nothing in memory. */
    fun park() {
        refill?.cancel()
        val places = (listOfNotNull(item) + queue).filter { it.image != null }
        item = null
        world = null
        queue.clear()
        parking = App.scope.launch {
            if (places.isNotEmpty()) withContext(Dispatchers.IO) { EarthShelf(App.instance).save(places) }
            Widgets.changed(Kind.EARTH)
        }
    }

    fun next() {
        val ready = queue.removeFirstOrNull()
        item = ready ?: repo.curatedItem()
        steps++
        fill()
        fitPhoto()
    }

    /** Fetches the photo when it is missing, or when the window has outgrown it. */
    fun fitPhoto() {
        val now = item ?: return
        val b = size()
        val img = now.image
        if (img != null && img.width >= b.w * EarthRepository.SAT_SCALE && img.height >= b.h * EarthRepository.SAT_SCALE) return
        App.scope.launch {
            val photo = repo.fetchPhoto(now, b.w, b.h) ?: return@launch
            if (item === now) item = now.copy(image = photo)
        }
    }

    fun openEarth() = item?.let { App.openUrl(EarthGeo.buildGoogleEarthUrl(it.lat, it.lon)) }
    fun openFlights() = App.openUrl(EarthGeo.buildSkyscannerUrl(Prefs.store.earthHomeCode, item?.countryCode))
}

private val SIZES = listOf(Triple(240, 213, "소형"), Triple(320, 284, "기본"), Triple(420, 373, "중형"), Triple(520, 462, "대형"))

@Composable
fun EarthPanel(host: WindowHost) {
    val s = EarthState
    val t = remember { WindowToggles(host) }
    val hover = rememberHover()
    val menu = remember { MenuState() }
    var card by remember { mutableStateOf<Bitmap?>(null) }
    var minute by remember { mutableLongStateOf(0L) }

    LaunchedEffect(Unit) {
        s.loadWorld()
        s.resume()
        while (true) { // the clock on the card
            delay(60_000 - System.currentTimeMillis() % 60_000)
            minute = System.currentTimeMillis() / 60_000
        }
    }
    LaunchedEffect(s.steps) {
        if (s.steps == 0) return@LaunchedEffect
        App.tick(WidgetSettingsStore.EARTH_INTERVAL_SEC * 1000L)
        s.next()
    }

    BoxWithConstraints(Modifier.fillMaxSize().trackHover(hover)) {
        val w = maxWidth.asInt()
        val h = maxHeight.asInt()
        val stub = EarthCardRenderer.stubHeight(w, h)
        val overStub = hover.y >= h - stub
        LaunchedEffect(s.item, s.world, s.style, w, h, overStub, minute) {
            val item = s.item ?: return@LaunchedEffect
            card = withContext(Dispatchers.Default) {
                EarthCardRenderer.renderCard(
                    item, w, h, Prefs.store.earthHomeLat, Prefs.store.earthHomeLon, Prefs.store.earthHomeCode, s.world, s.style,
                    scale = Windows.density().coerceAtLeast(1f), satScale = EarthRepository.SAT_SCALE, flightHover = overStub,
                )
            }
        }
        LaunchedEffect(w, h) {
            delay(400) // the size has settled
            s.fitPhoto()
        }

        val drag = Modifier.windowGestures(
            host, t.locked,
            onClick = { y, mouse ->
                if (y >= h - stub) s.openFlights() else if (!mouse) { hover.tapped = !hover.tapped; hover.taps++ }
            },
            onDoubleClick = { s.openEarth() },
            onMenu = { x, y ->
                menu.open(x, y, listOf(
                    Item("📐 크기 조절", enabled = !t.locked && host.floating, sub = SIZES.map { (sw, sh, label) ->
                        Item("$label ($sw×$sh)") { host.resizeTo(sw, sh); host.settle() }
                    }),
                    t.lockItem(),
                    null,
                    Item("✕ 종료") { Windows.hide(Kind.EARTH) },
                ))
            },
        ).pointerHoverIcon(if (overStub) PointerIcon.Hand else PointerIcon.Default)
        val now = card
        if (now == null) {
            Box(Modifier.fillMaxSize().background(Color(0xFF131722)).then(drag), contentAlignment = Alignment.Center) {
                Text("🛰  위성 사진 불러오는 중...", color = Color(0xFF94A3B8), fontSize = 12.sp)
            }
        } else {
            Image(now.asImageBitmap(), s.item?.name, Modifier.fillMaxSize().then(drag), contentScale = ContentScale.FillBounds)
        }

        if (hover.shown || menu.items != null) {
            Pill(Modifier.align(Alignment.TopEnd).padding(10.dp)) {
                IconBtn("🖥") { Widgets.pin(Kind.EARTH) }
                IconBtn("🎨") {
                    menu.open((w - 200).toFloat(), 36f, EarthStubStyle.entries.flatMap { f ->
                        val item = Item((if (s.style == f) "✓ " else "   ") + f.label) { s.setStub(f) }
                        if (f == EarthStubStyle.DEFAULT) listOf(item, null) else listOf(item)
                    })
                }
                IconBtn("🔄") { s.next() }
                IconBtn("✈️") { s.openFlights() }
                IconBtn("🌐") { s.openEarth() }
                IconBtn("📌", t.topmost) { t.toggleTopmost() }
                IconBtn("—") { Windows.hide(Kind.EARTH) }
                IconBtn("✕") { Windows.hide(Kind.EARTH) }
            }
            ResizeGrip(host, t.locked, Modifier.align(Alignment.BottomEnd).padding(end = 8.dp, bottom = (stub + 8).dp))
        }
        Menu(menu)
    }
}
