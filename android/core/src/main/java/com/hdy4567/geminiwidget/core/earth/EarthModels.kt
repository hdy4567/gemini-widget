package com.hdy4567.geminiwidget.core.earth

import android.graphics.Bitmap

enum class EarthStubStyle(val key: String, val label: String) {
    DEFAULT("default", "🎫 기본 (절취 탭)"),
    NEOBRUTAL("neobrutal", "🟪 네오브루탈 파스텔"),
    RETRO70S("retro70s", "🟧 70s 레트로 스트라이프"),
    KRAFT("kraft", "📦 크라프트지 · 잉크 도장"),
    SUNSET("sunset", "🌅 그레인 선셋"),
    COUPON("coupon", "🎟 쿠폰 스캘럽"),
    AURORA("aurora", "🌌 오로라 · 딥 네이비");

    companion object {
        fun fromKey(key: String?): EarthStubStyle =
            entries.firstOrNull { it.key == key } ?: DEFAULT
    }
}

data class CuratedEarthLocation(
    val name: String,
    val country: String,
    val countryCode: String,
    val lat: Double,
    val lon: Double,
    val zoom: Int,
    val unesco: Boolean,
)

data class EarthItem(
    val name: String,
    val lat: Double,
    val lon: Double,
    val zoom: Int,
    val country: String = "",
    val countryCode: String = "",
    val unesco: Boolean = false,
    val tempC: Double? = null,
    val image: Bitmap? = null,
)
