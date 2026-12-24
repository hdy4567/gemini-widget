package com.hdy4567.adbport

import android.appwidget.AppWidgetManager
import android.content.Context
import android.widget.RemoteViews
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.ColorFilter
import androidx.glance.GlanceId
import androidx.glance.GlanceModifier
import androidx.glance.Image
import androidx.glance.ImageProvider
import androidx.glance.LocalContext
import androidx.glance.action.ActionParameters
import androidx.glance.action.clickable
import androidx.glance.appwidget.AndroidRemoteViews
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.ActionCallback
import androidx.glance.appwidget.action.actionRunCallback
import androidx.glance.appwidget.provideContent
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Column
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.fillMaxWidth
import androidx.glance.layout.height
import androidx.glance.layout.size
import androidx.glance.semantics.contentDescription
import androidx.glance.semantics.semantics
import androidx.glance.text.FontWeight
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider

class PortWidget : GlanceAppWidget() {
    override suspend fun provideGlance(context: Context, id: GlanceId) {
        val state = UiStore.state(context)
        provideContent {
            val ui by state.collectAsState()
            Pill(ui)
        }
    }
}

@Composable
private fun Pill(ui: Ui) {
    val fill = RemoteViews(LocalContext.current.packageName, ui.phase.layout)
    val dim = ui.phase == Phase.OFF || ui.phase == Phase.DRAIN
    val dotColor = when {
        ui.phase == Phase.ERROR -> Color(0xFFFF6B6B)
        dim -> Color(0xFF9EA3AA)
        else -> Color.White
    }
    val textColor = if (dim) Color(0xFFD0D3D8) else Color.White

    Box(GlanceModifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Box(
            GlanceModifier.fillMaxWidth().height(48.dp)
                .clickable(actionRunCallback<RestartAction>())
                .semantics { contentDescription = "무선 디버깅 포트 ${ui.text}, 누르면 껐다 켜기" },
            contentAlignment = Alignment.Center,
        ) {
            AndroidRemoteViews(fill, GlanceModifier.fillMaxSize())
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Image(
                    ImageProvider(R.drawable.dot),
                    contentDescription = null,
                    modifier = GlanceModifier.size(6.dp),
                    colorFilter = ColorFilter.tint(ColorProvider(dotColor)),
                )
                Text(
                    ui.text,
                    maxLines = 1,
                    style = TextStyle(
                        color = ColorProvider(textColor),
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                    ),
                )
            }
        }
    }
}

class RestartAction : ActionCallback {
    override suspend fun onAction(context: Context, glanceId: GlanceId, parameters: ActionParameters) =
        AdbWorker.restart(context)
}

class PortWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget = PortWidget()

    /** 위젯을 놓았을 때, 재부팅 후, 그리고 30분마다 불린다. */
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) {
        super.onUpdate(context, manager, ids)
        AdbWorker.refresh(context)
        AdbWorker.watch(context)
    }

    override fun onDisabled(context: Context) {
        super.onDisabled(context)
        AdbWorker.stopWatching(context)
    }
}
