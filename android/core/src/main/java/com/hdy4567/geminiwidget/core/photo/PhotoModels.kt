package com.hdy4567.geminiwidget.core.photo

enum class PhotoFrameShape(val key: String, val label: String) {
    ROUNDED("rounded", "⬜ 둥글둥글 라운드 (기본)"),
    CIRCLE("circle", "⚪ 원형 액자 (Circle)"),
    PILL("pill", "💊 캡슐형 (Pill)"),
    POLAROID("polaroid", "🖼 폴라로이드 액자 (Polaroid)"),
    FLOWER("flower", "🌸 구글 포토 꽃잎 (Flower)"),
    STAMP("stamp", "📮 빈티지 우표 (Stamp)"),
    POSTMARK("postmark", "📬 소인 찍힌 우표 (Postmark)"),
    AIRMAIL("airmail", "✈️ 항공우편 (Airmail)"),
    TICKET("ticket", "🎟 입장권 티켓 (Ticket)"),
    TAPE("tape", "🩹 마스킹테이프 (Tape)"),
    TAG("tag", "🏷 꼬리표 (Tag)"),
    TRAVEL_CARD("travel_card", "🧳 여행 카드 (Travel Card)"),
    BOARDING("boarding", "🛫 보딩패스 (Boarding Pass)"),
    GLASS("glass", "🫧 글래스 날짜 (Glass)"),
    FILM_DATE("film_date", "📷 필름카메라 날짜 (Film Date)"),
    PASSPORT("passport", "🛂 여권 입국 도장 (Passport)"),
    STRIP("strip", "🎞 3컷 포토 스트립 (Strip)"),
    FILM("film", "🎞 시네마 필름 (Film)"),
    ARCH("arch", "🏛 아치 창문 (Arch)"),
    HEXAGON("hexagon", "⬡ 헥사곤 (Hexagon)");

    companion object {
        fun fromKey(key: String?): PhotoFrameShape =
            entries.firstOrNull { it.key == key } ?: ROUNDED
    }
}
