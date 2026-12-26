package com.hdy4567.geminiwidget.orca

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsHoveredAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.drawable.toBitmap
import com.hdy4567.adbport.PortFinder
import com.hdy4567.geminiwidget.App
import com.hdy4567.geminiwidget.R
import com.hdy4567.geminiwidget.core.orca.OrcaCard
import com.hdy4567.geminiwidget.core.orca.OrcaClient
import com.hdy4567.geminiwidget.core.orca.OrcaItem
import com.hdy4567.geminiwidget.core.orca.objects
import com.hdy4567.geminiwidget.widget.orca.PANEL
import com.hdy4567.geminiwidget.widget.orca.ROW_SOFT
import com.hdy4567.geminiwidget.widget.orca.ROW_TEXT
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.IOException

/** What can be picked from a list. It can be dropped too, but not without [DragPermit], and icons of the taskbar never. */
enum class Pick(val title: String, val search: String) {
    TABS("열린 탭", "탭을 찾는 중이에요"),
    APPS("앱", "앱을 찾는 중이에요"),
}

class Choice(val item: OrcaItem, val icon: ImageBitmap? = null)

/** [choices], or in [problem] why there are none. */
class Found(val choices: List<Choice> = emptyList(), val problem: String = "", val hint: String = "", val settings: Boolean = false)

private suspend fun find(what: Pick): Found = withContext(Dispatchers.IO) { if (what == Pick.TABS) tabs() else Found(apps()) }

private fun apps(): List<Choice> {
    val packages = App.instance.packageManager
    val size = (24 * App.instance.resources.displayMetrics.density).toInt()
    return installedApps().map { app ->
        Choice(app, runCatching { packages.getApplicationIcon(app.address.removePrefix(OrcaItem.APP)).toBitmap(size, size).asImageBitmap() }.getOrNull())
    }.sortedBy { it.item.name.lowercase() }
}

/** The apps with an icon in the launcher, without this one. */
fun installedApps(): List<OrcaItem> = App.instance.packageManager.run {
    queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
        .distinctBy { it.activityInfo.packageName }
        .filter { it.activityInfo.packageName != App.instance.packageName }
        .map { OrcaItem(it.loadLabel(this).toString(), OrcaItem.APP + it.activityInfo.packageName) }
}

/** The VM reads them over wireless debugging, whose port changes each time it is switched on. */
private suspend fun tabs(): Found {
    val port = PortFinder.find(App.instance, 4_000) ?: 0
    return try {
        foundTabs(OrcaClient(Orca.key).post("/tabs", JSONObject().put("port", port)), port)
    } catch (e: IOException) {
        Found(problem = "Linux VM이 꺼져 있어요", hint = "터미널 앱을 켠 뒤에 다시 열어 주세요")
    } catch (e: OrcaClient.Refused) {
        if (e.code == 403) Found(problem = "VM과 연결해 주세요", hint = "tools/orca-board 설명을 보세요")
        else Found(problem = "VM 서비스가 오래됐어요", hint = "VM에서 tools/orca-board/install.sh를 다시 실행해 주세요")
    }
}

internal fun foundTabs(answer: JSONObject, port: Int): Found = when (answer.optString("error")) {
    "" -> answer.getJSONArray("tabs").objects().map { Choice(OrcaItem.parse(it)) }.let {
        if (it.isEmpty()) Found(problem = "열린 웹 페이지가 없어요") else Found(it)
    }
    "chrome" -> Found(problem = "Chrome의 탭을 읽지 못했어요", hint = "Chrome을 켠 뒤에 다시 열어 주세요")
    else -> if (port == 0) Found(problem = "무선 디버깅이 꺼져 있어요", hint = "켜져 있는 동안만 탭을 읽을 수 있어요", settings = true)
    else Found(problem = "VM이 무선 디버깅에 연결하지 못했어요", hint = "처음이라면 VM에서 adb pair로 한 번 짝지어 주세요", settings = true)
}

/** The list, in the window or over the home screen. */
@Composable
fun OrcaPicker(what: Pick, modifier: Modifier = Modifier, onClose: () -> Unit) {
    val found by produceState<Found?>(null, what) { value = find(what) }
    Column(modifier.background(PANEL).pointerInput(Unit) { }.padding(top = 8.dp)) { // nothing gets through to what is below
        Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Words("할 일에 넣을 ${what.title}", 13f, Modifier.weight(1f), bold = true)
            Box(Modifier.size(28.dp).clickable(onClick = onClose), contentAlignment = Alignment.Center) {
                Image(painterResource(R.drawable.orca_close), "닫기", Modifier.size(12.dp), colorFilter = ColorFilter.tint(ROW_SOFT))
            }
        }
        val all = found
        if (all == null || all.problem.isNotEmpty()) {
            Column(Modifier.padding(horizontal = 16.dp, vertical = 10.dp)) {
                Words(all?.problem ?: what.search, 11f)
                if (all != null) Words(all.hint, 9.5f, color = ROW_SOFT, lines = 2)
                if (all?.settings == true) {
                    Box(Modifier.padding(top = 8.dp).clip(RoundedCornerShape(10.dp)).background(ROW_TEXT).clickable { openSettings(); onClose() }.padding(horizontal = 9.dp, vertical = 3.dp)) {
                        Words("설정 열기", 9.5f, color = PANEL, bold = true)
                    }
                }
            }
            return@Column
        }
        LazyColumn(Modifier.fillMaxSize().padding(horizontal = 8.dp)) {
            items(all.choices) { choice ->
                ChoiceRow(choice) {
                    App.scope.launch { Orca.add(choice.item) }
                    onClose()
                }
            }
        }
    }
}

private fun openSettings() = runCatching {
    App.instance.startActivity(Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

@Composable
private fun ChoiceRow(choice: Choice, onPick: () -> Unit) {
    val src = remember { MutableInteractionSource() }
    val hovered by src.collectIsHoveredAsState()
    Row(
        Modifier.fillMaxWidth().height(38.dp).clip(RoundedCornerShape(8.dp)).background(if (hovered) Color(0xFF264C63) else Color.Transparent)
            .hoverable(src).clickable(src, null, onClick = onPick).padding(horizontal = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (choice.icon != null) Image(choice.icon, null, Modifier.size(22.dp)) else Image(painterResource(iconOf(choice.item.address)), null, Modifier.size(20.dp))
        Column(Modifier.padding(start = 10.dp)) {
            Words(choice.item.name, 10.5f, bold = true)
            if (choice.icon == null) Words(choice.item.shortAddress, 9f, color = ROW_SOFT)
        }
    }
}

@Composable
private fun Words(text: String, size: Float, modifier: Modifier = Modifier, color: Color = ROW_TEXT, bold: Boolean = false, lines: Int = 1) = Text(
    text, modifier, color = color, fontSize = size.sp, lineHeight = (size * 1.4f).sp, maxLines = lines, overflow = TextOverflow.Ellipsis,
    fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal,
)

/** The picture of a card or a waiting item for which [OrcaIcons] has none. */
fun iconOf(address: String, file: Boolean = false) = when {
    address.startsWith("http", true) -> R.drawable.orca_web
    address.startsWith(OrcaItem.APP) -> R.drawable.orca_app
    file -> R.drawable.orca_file
    else -> R.drawable.orca_folder
}

/** Goes to what a card stands for: the page, the app, or the folder in the Files app; of a file the folder it is in. */
fun openAddress(card: OrcaCard) {
    val address = card.address
    val done = runCatching {
        when {
            address.startsWith("http", true) -> App.openUrl(address)
            address.startsWith(OrcaItem.APP) ->
                App.instance.startActivity(App.instance.packageManager.getLaunchIntentForPackage(address.removePrefix(OrcaItem.APP))!!)
            else -> {
                val (uri, type, rest) = openIn(folderOf(card))
                App.instance.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri, type).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                if (rest.isNotEmpty()) App.scope.launch { Orca.show(Notice("Linux VM을 열었어요", "여기로 들어가세요: $rest")) }
            }
        }
    }
    if (done.isFailure) App.scope.launch { Orca.show(Notice("열 수 없는 주소예요", card.shortAddress, alert = true)) }
}

internal fun folderOf(card: OrcaCard) = if (card.file) card.address.substringBeforeLast('/').ifEmpty { "/" } else card.address

/** The list for the home screen widget. */
class OrcaPickActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val what = Pick.entries.find { it.name == intent.data?.host?.uppercase() } ?: return finish()
        setContent {
            Box(Modifier.fillMaxSize().clickable(remember { MutableInteractionSource() }, null) { finish() }, contentAlignment = Alignment.Center) {
                OrcaPicker(what, Modifier.size(340.dp, 420.dp).clip(RoundedCornerShape(20.dp))) { finish() }
            }
        }
    }

    companion object {
        fun intent(context: Context, what: Pick): Intent = Intent(context, OrcaPickActivity::class.java)
            .setData(Uri.Builder().scheme("orca").authority(what.name.lowercase()).build())
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
    }
}
