package com.hdy4567.geminiwidget.window

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.KeyEvent
import android.view.WindowInsetsController
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.ui.Modifier
import android.os.Build

/** The same window with 📌 off: an ordinary app window that others can cover. */
class PanelActivity : ComponentActivity(), WindowHost {
    override lateinit var kind: Kind
    override val floating = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val name = intent.data?.host?.uppercase()
        kind = Kind.entries.firstOrNull { it.name == name } ?: return finish()
        title = kind.title
        enableEdgeToEdge()
        if (Build.VERSION.SDK_INT >= 35) {
            window.insetsController?.setSystemBarsAppearance(
                WindowInsetsController.APPEARANCE_TRANSPARENT_CAPTION_BAR_BACKGROUND,
                WindowInsetsController.APPEARANCE_TRANSPARENT_CAPTION_BAR_BACKGROUND,
            )
        }
        Windows.opening(kind)
        Windows.opened(this)
        setContent { Box(Modifier.fillMaxSize().safeDrawingPadding()) { Panel(this@PanelActivity) } }
    }

    override fun onDestroy() {
        if (this::kind.isInitialized && Windows.open[kind] === this) {
            Windows.open.remove(kind)
            Windows.closed(kind)
        }
        super.onDestroy()
    }

    override fun onKeyUp(keyCode: Int, event: KeyEvent): Boolean {
        if (keyCode != KeyEvent.KEYCODE_ESCAPE) return super.onKeyUp(keyCode, event)
        Windows.hide(kind)
        return true
    }

    override fun bounds(): Bounds {
        val b = windowManager.currentWindowMetrics.bounds
        val d = resources.displayMetrics.density
        return Bounds((b.left / d).toInt(), (b.top / d).toInt(), (b.width() / d).toInt(), (b.height() / d).toInt())
    }

    companion object {
        /** Opens [kind] as an ordinary window from a home-screen widget. */
        fun intent(context: Context, kind: Kind) =
            Intent(context, PanelActivity::class.java).setData(Uri.parse("window://${kind.name}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    override fun moveTo(x: Int, y: Int) = Unit
    override fun resizeTo(w: Int, h: Int) = Unit
    override fun settle() = Unit
    override fun dismiss() = finishAndRemoveTask()
}
