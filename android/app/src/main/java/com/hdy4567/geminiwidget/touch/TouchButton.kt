package com.hdy4567.geminiwidget.touch

import android.accessibilityservice.AccessibilityButtonController
import android.accessibilityservice.AccessibilityButtonController.AccessibilityButtonCallback
import android.accessibilityservice.AccessibilityService
import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.app.KeyguardManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ApplicationInfo
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.RadialGradient
import android.graphics.Shader
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityEvent
import android.view.animation.OvershootInterpolator
import androidx.core.graphics.PathParser
import kotlin.math.roundToInt

/**
 * A moon on the lock screen: a tap turns the screen off. There is no window at all while the computer is unlocked.
 * The same moon in Android's accessibility menu: two taps lock, and the screen stays on.
 *
 * It costs nothing while nothing happens: no timer and no thread. The budget is in docs/android-port.md.
 */
class TouchButton : AccessibilityService() {
    private val main = Handler(Looper.getMainLooper())
    private val manager by lazy { getSystemService(WindowManager::class.java) }
    private val keyguard by lazy { getSystemService(KeyguardManager::class.java) }
    private val look = Runnable { look() }
    private var moon: Moon? = null

    private val watch = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action == Intent.ACTION_SCREEN_OFF) stayOn() else look()
        }
    }

    private var tapped = 0L
    private var stay = false
    private val menu = object : AccessibilityButtonCallback() {
        override fun onClicked(controller: AccessibilityButtonController) = tap()
    }

    public override fun onServiceConnected() {
        if (on) return
        on = true
        registerReceiver(watch, IntentFilter(Intent.ACTION_SCREEN_ON).apply { addAction(Intent.ACTION_USER_PRESENT); addAction(Intent.ACTION_SCREEN_OFF) })
        accessibilityButtonController.registerAccessibilityButtonCallback(menu)
        look()
    }

    /**
     * Ctrl+L and the screen corner lock without turning the screen off, and Android tells apps nothing about that. But
     * the lock screen is a window of the system UI, the only app whose events res/xml/touch_button.xml asks for.
     */
    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        look()
        main.removeCallbacks(look)
        main.postDelayed(look, SETTLED_MS) // the event can come before the lock
    }

    override fun onInterrupt() = Unit

    override fun onUnbind(intent: Intent?): Boolean {
        close()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        close()
        super.onDestroy()
    }

    /** Only the second of two quick taps locks, so that a stray one does nothing. */
    fun tap() {
        val now = SystemClock.uptimeMillis()
        val second = tapped != 0L && now - tapped <= DOUBLE_MS
        tapped = if (second) 0 else now
        if (second && !keyguard.isKeyguardLocked) stay = performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN)
    }

    /**
     * Android's lock for apps turns the screen off too. Folded into a tablet, only unfolding would bring it back: the
     * touch screen, the keyboard and the power button do not wake this computer. So it is turned on again at once.
     */
    @Suppress("DEPRECATION") // the only way without an activity
    private fun stayOn() {
        if (!stay) return
        stay = false
        getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ACQUIRE_CAUSES_WAKEUP or PowerManager.ON_AFTER_RELEASE, "GeminiWidget:lock")
            .acquire(WAKE_MS)
    }

    private fun look() {
        val locked = on && keyguard.isKeyguardLocked
        if (locked == (moon != null)) return
        moon = if (locked) Moon(this).also { manager.addView(it, it.params) } else null.also { manager.removeViewImmediate(moon) }
    }

    private fun close() {
        if (!on) return
        on = false
        main.removeCallbacks(look)
        unregisterReceiver(watch)
        accessibilityButtonController.unregisterAccessibilityButtonCallback(menu)
        look()
    }

    companion object {
        const val SETTLED_MS = 400L
        const val DOUBLE_MS = 400L
        private const val WAKE_MS = 1_000L
        var on = false
            private set
    }
}

/** Without this Android draws every window with the GPU, which takes megabytes for a window this small. */
private class NoGpu(context: Context) : ContextWrapper(context) {
    private val info = ApplicationInfo(context.applicationInfo).apply { flags = flags and ApplicationInfo.FLAG_HARDWARE_ACCELERATED.inv() }
    override fun getApplicationInfo() = info
}

/**
 * The moon afloat over a pool of light, in Google's four colors on dark glass, with specks that rise around it. It
 * floats up once when it appears, then stands still, and sinks a little under the finger.
 */
@SuppressLint("ViewConstructor")
class Moon(private val service: AccessibilityService) : View(NoGpu(service)) {
    private val dp = resources.displayMetrics.density
    private val size = (SIZE_DP * dp).roundToInt()
    private val center = size / 2f
    private val radius = BUTTON_DP / 2 * dp

    val params = LayoutParams(size, size, LayoutParams.TYPE_ACCESSIBILITY_OVERLAY, LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT).apply {
        gravity = Gravity.BOTTOM or Gravity.RIGHT
        title = "Lock screen moon"
        windowAnimations = 0
        x = (MARGIN_DP * dp).roundToInt()
        y = x
    }

    private val disc = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(center, center + 14 * dp, 34 * dp, 0xFF242A3A.toInt(), 0xFF0D0F15.toInt(), Shader.TileMode.CLAMP)
        setShadowLayer(5 * dp, 0f, 2 * dp, 0x66000000)
    }
    private val rim = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = dp
        shader = LinearGradient(0f, center - radius, 0f, center + radius, 0x59FFFFFF, 0x0DFFFFFF, Shader.TileMode.CLAMP)
    }

    /** One pixel wide, stretched when drawn. */
    private val pool = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(0f, 0f, 1f, intArrayOf(0x8C6FA8FF.toInt(), 0x336FA8FF, 0), floatArrayOf(0f, 0.5f, 1f), Shader.TileMode.CLAMP)
    }
    private val speck = Paint(Paint.ANTI_ALIAS_FLAG).apply { strokeCap = Paint.Cap.ROUND }

    private val icon = PathParser.createPathFromPathData(BEDTIME).apply {
        val scale = ICON_DP * dp / 960
        transform(Matrix().apply {
            setScale(scale, scale)
            postTranslate(center - 480 * scale, center - 4 * dp - 480 * scale)
        })
    }
    private val glyph = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = LinearGradient(
            center - 11 * dp, center - 13 * dp, center + 11 * dp, center + 7 * dp,
            intArrayOf(BLUE, BLUE, GREEN, YELLOW, RED), floatArrayOf(0f, 0.3f, 0.55f, 0.76f, 1f), Shader.TileMode.CLAMP,
        )
    }

    /** From 0, below its place, to 1. */
    private var up = 0f
    private val rise = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = RISE_MS
        interpolator = OvershootInterpolator(1.4f)
        addUpdateListener {
            up = it.animatedValue as Float
            invalidate()
        }
    }

    init {
        contentDescription = "화면 끄기"
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        rise.start()
    }

    override fun onDetachedFromWindow() {
        rise.cancel()
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        if (isPressed) canvas.scale(0.94f, 0.94f, center, center)
        canvas.drawCircle(center, center, radius, disc)
        canvas.drawCircle(center, center, radius - dp / 2, rim)

        canvas.save()
        canvas.translate(center, center + 16.5f * dp)
        canvas.scale((13 - 3 * up) * dp, 3.2f * dp) // smaller the higher the moon is
        canvas.drawCircle(0f, 0f, 1f, pool)
        canvas.restore()

        for (i in SPECKS.indices step 3) {
            val x = center + SPECKS[i] * dp
            val y = center + (SPECKS[i + 1] + (1 - up) * 8) * dp
            speck.color = COLORS[i / 3 % COLORS.size]
            speck.alpha = (up * 215).roundToInt().coerceIn(0, 255)
            speck.strokeWidth = SPECKS[i + 2] * dp
            canvas.drawLine(x, y, x, y + 1.3f * dp, speck)
        }

        canvas.translate(0f, ((1 - up) * 9 + if (isPressed) 3 else 0) * dp)
        canvas.rotate((up - 1) * 40, center, center)
        canvas.drawPath(icon, glyph)
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> press(true)
            MotionEvent.ACTION_MOVE -> press(inside(e)) // slide off to change one's mind
            MotionEvent.ACTION_CANCEL -> press(false)
            MotionEvent.ACTION_UP -> {
                press(false)
                if (inside(e)) performClick()
            }
        }
        return true
    }

    override fun performClick(): Boolean {
        super.performClick()
        return service.performGlobalAction(AccessibilityService.GLOBAL_ACTION_LOCK_SCREEN)
    }

    private fun inside(e: MotionEvent) = e.x >= 0 && e.y >= 0 && e.x < size && e.y < size

    private fun press(on: Boolean) {
        if (isPressed == on) return
        isPressed = on
        invalidate()
    }

    companion object {
        private const val BUTTON_DP = 56f
        private const val ICON_DP = 27f
        private const val SIZE_DP = 72 // room for the shadow
        private const val MARGIN_DP = 16
        private const val RISE_MS = 500L

        private const val BLUE = 0xFF3186FF.toInt()
        private const val RED = 0xFFFC413D.toInt()
        private const val YELLOW = 0xFFFFCC00.toInt()
        private const val GREEN = 0xFF00B95C.toInt()
        private val COLORS = intArrayOf(BLUE, RED, YELLOW, GREEN)

        /** Right of the center, below the center, width: in dp. */
        private val SPECKS = floatArrayOf(
            -17f, 5f, 1.65f, 13f, 10f, 1.35f, 18f, -2f, 1.8f, 9f, -11f, 1.5f,
            14f, -15f, 1.05f, -14f, -13f, 1.2f, 3f, -20f, 1.2f,
        )

        /** "bedtime" of Google's Material Symbols (Rounded, filled), Apache License 2.0, 960 x 960. */
        private const val BEDTIME = "M524,920Q440,920 366.5,888Q293,856 238.5,801.5Q184,747 152,673.5Q120,600 120,516Q120,388 192,284Q264,180 385,138" +
            "Q407,130 426,143.5Q445,157 444,180Q441,265 471,342Q501,419 561,479Q621,539 698,569Q775,599 860,596Q886,595 898.5,613.5Q911,632 903,655" +
            "Q859,775 755.5,847.5Q652,920 524,920Z"
    }
}
