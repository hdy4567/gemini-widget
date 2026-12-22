package com.hdy4567.geminiwidget.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

object GeminiPalette {
    val BgSurface = Color(0xFF1D1B26)
    val BgCard = Color(0xFF292536)
    val Outline = Color(0xFFA855F7)
    val Primary = Color(0xFFD0BCFF)
    val OnPrimary = Color(0xFF381E72)
    val TextMain = Color(0xFFF3EDF7)
    val TextMuted = Color(0xFFCAC4D0)
    val Success = Color(0xFFA8DAB5)
    val Warning = Color(0xFFF28B82)
}

private val DarkScheme = darkColorScheme(
    primary = GeminiPalette.Primary,
    onPrimary = GeminiPalette.OnPrimary,
    surface = GeminiPalette.BgSurface,
    surfaceVariant = GeminiPalette.BgCard,
    background = GeminiPalette.BgSurface,
    onSurface = GeminiPalette.TextMain,
    onSurfaceVariant = GeminiPalette.TextMuted,
    outline = GeminiPalette.Outline,
    error = GeminiPalette.Warning,
)

@Composable
fun GeminiWidgetTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DarkScheme,
        content = content,
    )
}
