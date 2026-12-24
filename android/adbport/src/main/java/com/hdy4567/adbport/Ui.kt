package com.hdy4567.adbport

import android.content.Context
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.updateAll
import kotlinx.coroutines.flow.MutableStateFlow
import java.util.logging.Logger

/** logcat에만 남는다: adb logcat -s adbport */
val log: Logger = Logger.getLogger("adbport")

enum class Phase(val layout: Int) {
    ON(R.layout.pill_on),
    OFF(R.layout.pill_off),
    DRAIN(R.layout.pill_drain),
    FILL(R.layout.pill_fill),
    FINISH(R.layout.pill_finish),
    WAIT(R.layout.pill_wait),
    ERROR(R.layout.pill_off),
}

/** 위젯에 그릴 내용 전부. */
data class Ui(val text: String, val phase: Phase)

const val NO_PORT = "-----"

object UiStore {
    private const val PREFS = "ui"
    private var flow: MutableStateFlow<Ui>? = null

    /** 프로세스가 죽었다 살아나도 마지막 모습을 그리도록 저장된 값에서 시작한다. */
    @Synchronized
    fun state(context: Context): MutableStateFlow<Ui> = flow ?: MutableStateFlow(load(context)).also { flow = it }

    suspend fun show(context: Context, ui: Ui) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString("text", ui.text).putString("phase", ui.phase.name).apply()
        val state = state(context)
        if (state.value == ui) return
        state.value = ui
        // 이미 그리고 있는 위젯은 값만 바꿔도 갱신된다. 두 번 보내면 애니메이션이 처음부터 다시 돈다.
        val widgets = GlanceAppWidgetManager(context).getGlanceIds(PortWidget::class.java).size
        if (state.subscriptionCount.value < widgets) PortWidget().updateAll(context)
    }

    private fun load(context: Context): Ui {
        val p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        return Ui(
            p.getString("text", null) ?: NO_PORT,
            Phase.entries.find { it.name == p.getString("phase", null) } ?: Phase.OFF,
        )
    }
}
