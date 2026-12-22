package com.hdy4567.geminiwidget.widget

import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.glance.GlanceModifier
import androidx.glance.ImageProvider
import androidx.glance.action.Action
import androidx.glance.action.clickable
import androidx.glance.background
import androidx.glance.layout.Alignment
import androidx.glance.layout.Box
import androidx.glance.layout.Row
import androidx.glance.layout.RowScope
import androidx.glance.layout.padding
import androidx.glance.text.Text
import androidx.glance.text.TextStyle
import androidx.glance.unit.ColorProvider
import com.hdy4567.geminiwidget.R

/** Dark floating button bar of the photo and Earth widgets. */
@Composable
fun Pill(content: @Composable RowScope.() -> Unit) {
    Row(
        modifier = GlanceModifier.background(ImageProvider(R.drawable.widget_pill)).padding(horizontal = 4.dp, vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
        content = content,
    )
}

@Composable
fun PillButton(label: String, onClick: Action) {
    Box(
        modifier = GlanceModifier.clickable(onClick).padding(horizontal = 7.dp, vertical = 5.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(label, maxLines = 1, style = TextStyle(color = ColorProvider(Color(0xFFD8DEE9)), fontSize = 12.sp))
    }
}
