package com.hdy4567.geminiwidget.widget

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import com.hdy4567.geminiwidget.window.Kind
import com.hdy4567.geminiwidget.window.Windows

/** 🖥 on a widget. An activity without a screen, because only those may always open a window. */
class OpenWindowActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Kind.entries.firstOrNull { it.name.equals(intent.data?.host, ignoreCase = true) }?.let { Windows.show(it) }
        finish()
    }

    companion object {
        fun intent(context: Context, kind: Kind) =
            Intent(context, OpenWindowActivity::class.java).setData(Uri.parse("open://${kind.name}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
}
