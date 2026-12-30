package com.hdy4567.geminiwidget.orca

import android.app.Activity
import android.app.AlertDialog
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.core.orca.OrcaBoard
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private fun Activity.add(item: OrcaItem?) {
    val text = if (item == null) "웹 주소가 없어요" else "Orca 할 일에 넣을게요"
    Toast.makeText(applicationContext, text, Toast.LENGTH_SHORT).show()
    if (item != null) App.scope.launch { Orca.add(item) }
    finish()
}

/** What comes from outside: a page shared from the browser, and the link that connects the app with the VM. */
class OrcaInboxActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val key = intent.data?.takeIf { it.scheme == "geminiwidget" }?.getQueryParameter("key")
        if (intent.action == Intent.ACTION_SEND) {
            val title = intent.getStringExtra(Intent.EXTRA_SUBJECT) ?: intent.getStringExtra(Intent.EXTRA_TITLE)
            return add(OrcaItem.read(intent.getStringExtra(Intent.EXTRA_TEXT), title))
        }
        if (key.isNullOrEmpty()) return finish()
        AlertDialog.Builder(this).setTitle("Orca 위젯 연결").setMessage("이 앱이 Linux VM의 Orca 보드를 읽고 바꿀 수 있게 할까요?")
            .setPositiveButton("연결") { _, _ ->
                Orca.key = key
                App.scope.launch {
                    val ok = Orca.sync()
                    Toast.makeText(applicationContext, if (ok) "연결됐어요" else "VM이 답하지 않아요", Toast.LENGTH_SHORT).show()
                }
                OrcaService.start(this)
            }
            .setNegativeButton("취소", null).setOnDismissListener { finish() }.show()
    }
}

/** What needs an activity when the widget is tapped: opening Orca, the menu of a card, the clipboard. */
class OrcaActionActivity : Activity() {
    private val inFront = MutableStateFlow(false)

    override fun onTopResumedActivityChanged(isTopResumedActivity: Boolean) {
        inFront.value = isTopResumedActivity
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        OrcaService.start(this)
        val key = intent.data?.fragment.orEmpty()
        when (intent.data?.host) {
            START -> showOrca()
            OPEN -> open(key)
            MENU -> menu(Orca.board.cards.find { it.key == key } ?: return finish())
            WAITING -> dialog(key, listOf("넣지 않기" to { App.scope.launch { Orca.cancel(key) } }))
            ADD -> dialog(
                "할 일에 넣기",
                listOf(
                    "복사한 주소" to { startActivity(intent(this, PASTE)) },
                    "열린 탭에서 고르기" to { startActivity(OrcaPickActivity.intent(this, Pick.TABS)) },
                    "앱에서 고르기" to { startActivity(OrcaPickActivity.intent(this, Pick.APPS)) },
                ),
            )
            PASTE -> Unit // the clipboard can only be read once the window has the focus
            else -> finish()
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus || isFinishing || intent.data?.host != PASTE) return
        add(OrcaItem.read(getSystemService(ClipboardManager::class.java).primaryClip?.getItemAt(0)?.coerceToText(this)?.toString()))
    }

    private fun open(key: String) {
        if (Orca.online) App.scope.launch { Orca.open(key) }
        showOrca()
    }

    /**
     * Brings Orca's window to the front, or else does what a click on Orca's icon does. There must not be a second window:
     * orca-web-bridge only knows one, and ends the work in Orca when that one closes. If the VM is off, the Terminal app
     * starts it first; Orca's window waits for it by itself.
     */
    private fun showOrca() {
        val page = Uri.parse("http://localhost:7000/web-index.html")
        val app = packageManager.queryIntentActivities(Intent(Intent.ACTION_VIEW, page).addCategory(Intent.CATEGORY_BROWSABLE), 0)
            .map { it.activityInfo.packageName }.find { it.startsWith("org.chromium.webapk") }
        App.scope.launch {
            val vmRuns = withContext(Dispatchers.IO) { OrcaClient(Orca.key).listening() }
            if (!vmRuns) packageManager.getLaunchIntentForPackage(TERMINAL)?.let(::startActivity)
            if (!vmRuns || app == null || !OrcaWindow.toFront(app, inFront)) {
                startActivity(app?.let(packageManager::getLaunchIntentForPackage) ?: Intent(Intent.ACTION_VIEW, page))
            }
            finish()
        }
    }

    private fun menu(card: OrcaCard) = dialog(
        card.name,
        buildList {
            add("Orca에서 열기" to { open(card.key) })
            add("주소 열기" to { openAddress(card) })
            add("주소 복사" to { getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("주소", card.address)) })
            for ((column, about) in OrcaBoard.COLUMNS) {
                if (column != card.column) add("${about.second} 옮기기" to { App.scope.launch { Orca.move(card.key, column) } })
            }
            if (card.removable) add("Orca에서 빼기" to { App.scope.launch { Orca.remove(card) } })
            add("새로 고침" to { App.scope.launch { Orca.sync() } })
            if (Orca.otherSky) add("지금 시각 하늘로" to { App.scope.launch { Orca.realSky() } })
        },
    )

    private fun dialog(title: String, entries: List<Pair<String, () -> Any>>) {
        AlertDialog.Builder(this).setTitle(title)
            .setItems(entries.map { it.first }.toTypedArray()) { _, i -> entries[i].second() }
            .setOnDismissListener { finish() }.show()
    }

    companion object {
        private const val TERMINAL = "com.android.virtualization.terminal"
        const val START = "start"
        const val OPEN = "open"
        const val MENU = "menu"
        const val WAITING = "waiting"
        const val ADD = "add"
        const val PASTE = "paste"

        /** [what] and [key] are in the address, so each row of the widget has an intent of its own. */
        fun intent(context: Context, what: String, key: String = ""): Intent = Intent(context, OrcaActionActivity::class.java)
            .setData(Uri.Builder().scheme("orca").authority(what).fragment(key).build())
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
    }
}
