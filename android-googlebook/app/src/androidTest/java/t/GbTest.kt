package t
import android.content.*
import android.graphics.*
import android.os.*
import android.view.*
import androidx.test.platform.app.InstrumentationRegistry
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import com.hdy4567.geminiwidget.googlebook.*
import com.hdy4567.geminiwidget.googlebook.Kind
import org.junit.Test
import java.io.File
class GbTest {
  val ins = InstrumentationRegistry.getInstrumentation(); val ctx: Context = ins.targetContext
  val d get() = ctx.resources.displayMetrics.density
  val out by lazy { File(ctx.getExternalFilesDir(null), "log.txt").apply { delete() } }
  fun log(s: String) { out.appendText(s + "\n"); android.util.Log.i("GBTEST", s) }
  fun shot(n: String) { val b = ins.uiAutomation.takeScreenshot() ?: return log("no shot $n"); File(ctx.getExternalFilesDir(null), "$n.jpg").outputStream().use { b.compress(Bitmap.CompressFormat.JPEG, 88, it) } }
  fun <T> ui(f: () -> T): T { var r: T? = null; ins.runOnMainSync { r = f() }; @Suppress("UNCHECKED_CAST") return r as T }
  var top = 0
  fun send(a: Int, x: Float, y: Float, t: Long, mouse: Boolean, btn: Int = 0) {
    val pp = arrayOf(MotionEvent.PointerProperties().apply { id = 0; toolType = if (mouse) MotionEvent.TOOL_TYPE_MOUSE else MotionEvent.TOOL_TYPE_FINGER })
    val pc = arrayOf(MotionEvent.PointerCoords().apply { this.x = x * d; this.y = y * d + top; pressure = 1f; size = 1f })
    val e = MotionEvent.obtain(t, SystemClock.uptimeMillis(), a, 1, pp, pc, 0, btn, 1f, 1f, 0, 0, if (mouse) InputDevice.SOURCE_MOUSE else InputDevice.SOURCE_TOUCHSCREEN, 0)
    ins.uiAutomation.injectInputEvent(e, true)
  }
  fun hover(x: Float, y: Float) { val t = SystemClock.uptimeMillis(); send(MotionEvent.ACTION_HOVER_MOVE, x, y, t, true); Thread.sleep(80); send(MotionEvent.ACTION_HOVER_MOVE, x + 1, y, t, true); Thread.sleep(900) }
  fun click(x: Float, y: Float, right: Boolean = false, mouse: Boolean = false) { val t = SystemClock.uptimeMillis(); val b = if (right) MotionEvent.BUTTON_SECONDARY else if (mouse) MotionEvent.BUTTON_PRIMARY else 0
    send(MotionEvent.ACTION_DOWN, x, y, t, mouse || right, b); Thread.sleep(60); send(MotionEvent.ACTION_UP, x, y, t, mouse || right, 0); if (mouse) hover(x, y); Thread.sleep(700) }
  fun drag(x: Float, y: Float, dx: Float, dy: Float) { val t = SystemClock.uptimeMillis(); send(MotionEvent.ACTION_DOWN, x, y, t, true, 1)
    for (i in 1..10) { Thread.sleep(25); send(MotionEvent.ACTION_MOVE, x + dx * i / 10, y + dy * i / 10, t, true, 1) }; send(MotionEvent.ACTION_UP, x + dx, y + dy, t, true); Thread.sleep(60); hover(x + dx, y + dy) }
  fun key(c: Int, meta: Int = 0) { val t = SystemClock.uptimeMillis(); for (a in 0..1) ins.uiAutomation.injectInputEvent(KeyEvent(t, t, a, c, 0, meta), true); Thread.sleep(300) }
  fun type(s: String) { KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD).getEvents(s.toCharArray()).forEach { ins.uiAutomation.injectInputEvent(KeyEvent.changeTimeRepeat(it, SystemClock.uptimeMillis(), 0), true) }; Thread.sleep(500) }
  fun b(k: Kind) = ui { Windows.open[k]?.bounds() }
  fun step(n: String, f: () -> Unit) { try { f() } catch (e: Throwable) { log("STEP $n FAILED ${e.stackTraceToString().take(900)}") } }
  @Test fun all() {
    val cache = WidgetCacheManager(ctx); cache.clearRawPhotos()
    val src = ins.context.assets.open("sample.png").use { BitmapFactory.decodeStream(it) }
    for (i in 0..3) { val m = src.copy(Bitmap.Config.ARGB_8888, true); Canvas(m).drawText("${i + 1}", 420f, 420f, Paint().apply { textSize = 300f; color = -1 }); File(cache.photosRawDir, "photo_00$i.jpg").outputStream().use { m.compress(Bitmap.CompressFormat.JPEG, 92, it) } }
    ui { PhotoState.picked() }
    ctx.startActivity(Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); Thread.sleep(4000); shot("0_main")
    log("canFloat=${Windows.canFloat} screen=${Windows.screen()} density=$d")
    ui { Windows.showAll() }; Thread.sleep(6000)
    top = ctx.resources.getIdentifier("status_bar_height", "dimen", "android").let { if (it > 0) ctx.resources.getDimensionPixelSize(it) else 0 }
    log("open=${ui { Windows.open.keys.toList() }} bounds=${Kind.MAIN.map { b(it) }} top=$top")
    shot("1_open")
    // timing
    val t0 = SystemClock.elapsedRealtime(); var pi = PhotoState.index; var es = EarthState.steps; var pt = 0L; var et = 0L
    while (SystemClock.elapsedRealtime() - t0 < 1000) { Thread.sleep(50); val n = SystemClock.elapsedRealtime()
      if (PhotoState.index != pi) { pi = PhotoState.index; log("photo -> ${pi + 1} after ${if (pt == 0L) "-" else (n - pt).toString()} ms"); pt = n }
      if (EarthState.steps != es) { es = EarthState.steps; log("earth -> ${EarthState.item?.name} image=${EarthState.item?.image != null} queue=${EarthState.ready} after ${if (et == 0L) "-" else (n - et).toString()} ms"); et = n } }
    shot("2_after95s")
    val p = b(Kind.PHOTO)!!; val e = b(Kind.EARTH)!!; val g = b(Kind.GEMINI)!!
    step("photo") {
      hover(p.x + p.w / 2f, p.y + p.h / 2f); shot("3_photo_hover")
      ui { PhotoState.paused = true }
      click(p.x + p.w / 2f, p.y + p.h / 2f, right = true); shot("4_photo_menu"); key(KeyEvent.KEYCODE_ESCAPE)
      log("photo open after esc on menu=${b(Kind.PHOTO) != null}")
      drag(p.x + 100f, p.y + 100f, -60f, 40f); log("photo dragged ${p} -> ${b(Kind.PHOTO)}")
      val q = b(Kind.PHOTO)!!; hover(q.x + q.w / 2f, q.y + q.h / 2f); drag(q.x + q.w - 15f, q.y + q.h - 15f, -80f, -60f); log("photo resized ${q} -> ${b(Kind.PHOTO)}")
      ui { com.hdy4567.geminiwidget.core.photo.PhotoFrameShape.POSTMARK.let { PhotoState.setFrame(it) } }; Thread.sleep(1500)
    }
    step("earth") {
      log("photo buttons should go away when the mouse moves on")
      hover(e.x + e.w / 2f, e.y + e.h - 20f); shot("5_earth_stub_hover")
      hover(e.x + e.w / 2f, e.y + 120f); val s0 = EarthState.steps; val n0 = EarthState.item?.name; ui { EarthState.next() }; Thread.sleep(300); log("refresh ${n0} -> ${EarthState.item?.name} image=${EarthState.item?.image != null} steps+${EarthState.steps - s0}")
      click(e.x + e.w / 2f, e.y + 120f, right = true); shot("6_earth_menu"); key(KeyEvent.KEYCODE_ESCAPE)
    }
    step("gemini") {
      click(g.x + 150f, g.y + 140f, mouse = true); type("start")
      repeat(8) { i -> key(KeyEvent.KEYCODE_ENTER, KeyEvent.META_SHIFT_ON or KeyEvent.META_SHIFT_LEFT_ON); type("line$i") }
      log("typed=" + GeminiState.input.text.replace("\n", "\\n")); shot("7_gemini_typed")
      ui { Prefs.store.apiKey = "bad-key" }; val a0 = SystemClock.uptimeMillis(); key(KeyEvent.KEYCODE_ENTER); val st = StringBuilder(); repeat(20) { Thread.sleep(150); if (!st.endsWith(GeminiState.status)) st.append(" | ").append(GeminiState.status) }
      log("after enter input='${GeminiState.input.text}' status$st")
      ui { Prefs.store.apiKey = "" ; Windows.toggle(Kind.MEMOS) }; Thread.sleep(1500); val m = b(Kind.MEMOS)!!
      click(m.x + 90f, m.y + 50f, mouse = true); type("memo one"); shot("12_memo"); log("memo bounds $m windowFocus=" + ui { Windows.open.map { (k, w) -> k.name + ":" + (w as? FloatingWindow)?.let { f -> FloatingWindow::class.java.getDeclaredField("root").apply { isAccessible = true }.get(f) as View }?.hasWindowFocus() } }); key(KeyEvent.KEYCODE_ENTER); type("memo two"); key(KeyEvent.KEYCODE_ENTER); Thread.sleep(500); log("memos=${GeminiState.memos}"); shot("13_memo")
      ui { Windows.show(Kind.API_KEY); GeminiState.question = "What is the weather like in Seoul"; GeminiState.answer = "이것은 답변 카드 확인용 글입니다.\n".repeat(30); Windows.show(Kind.ANSWER) }; Thread.sleep(2000); shot("8_gemini_windows")
      ui { Windows.hide(Kind.API_KEY); Windows.hide(Kind.ANSWER); Windows.hide(Kind.MEMOS) }; Thread.sleep(500)
      click(g.x + 60f, g.y + 25f, right = true); shot("9_gemini_menu"); key(KeyEvent.KEYCODE_ESCAPE); Thread.sleep(500)
      drag(g.x + 60f, g.y + 25f, -100f, 50f); log("gemini dragged $g -> ${b(Kind.GEMINI)}")
      ui { Windows.resetPosition(Kind.GEMINI) }; log("gemini reset -> ${b(Kind.GEMINI)}")
      click(g.x + 150f, g.y + 140f, mouse = true); key(KeyEvent.KEYCODE_ESCAPE); Thread.sleep(700); log("gemini hidden by esc=${b(Kind.GEMINI) == null}")
    }
    step("doubleclick+lock") { val q = b(Kind.PHOTO)!!; Prefs.setLocked(Kind.PHOTO, true); ui { Windows.hide(Kind.PHOTO); Windows.show(Kind.PHOTO) }; Thread.sleep(2500); drag(q.x + 80f, q.y + 80f, 50f, 50f); log("locked photo $q -> ${b(Kind.PHOTO)}")
      ui { Prefs.setLocked(Kind.PHOTO, false); PhotoState.setEvery(5); PhotoState.paused = false }; val i0 = PhotoState.index; val t1 = SystemClock.elapsedRealtime(); while (PhotoState.index == i0 && SystemClock.elapsedRealtime() - t1 < 9000) Thread.sleep(20); log("5s interval took ${SystemClock.elapsedRealtime() - t1} ms"); Thread.sleep(80); shot("11_fade") }
    step("unpin") { ui { Windows.setTopmost(Kind.PHOTO, false) }; Thread.sleep(3000); log("photo floating=${ui { Windows.open[Kind.PHOTO]?.floating }}"); shot("10_photo_activity") }
    step("quit") { ui { Windows.quit() }; Thread.sleep(1500); log("open after quit=${ui { Windows.open.size }}") }
  }
}
