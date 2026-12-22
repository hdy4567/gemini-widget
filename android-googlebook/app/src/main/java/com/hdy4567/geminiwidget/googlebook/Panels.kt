package com.hdy4567.geminiwidget.googlebook

import androidx.compose.runtime.Composable

@Composable
fun Panel(host: WindowHost) = when (host.kind) {
    Kind.GEMINI -> GeminiPanel(host)
    Kind.PHOTO -> PhotoPanel(host)
    Kind.EARTH -> EarthPanel(host)
    Kind.ANSWER -> AnswerPanel(host)
    Kind.MEMOS -> MemoPanel(host)
    Kind.API_KEY -> ApiKeyPanel(host)
}
