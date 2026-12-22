package com.hdy4567.geminiwidget.core.earth

import java.time.Instant
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.ZonedDateTime
import java.util.Locale
import kotlin.math.PI
import kotlin.math.asin
import kotlin.math.asinh
import kotlin.math.cos
import kotlin.math.ln
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan
import kotlin.random.Random

/**
 * Pure Kotlin port of geo & time helpers from widgets/earth_render.py and widgets/earth_widget.py.
 */
object EarthGeo {
    const val TILE_SIZE = 256
    const val EARTH_RADIUS_KM = 6371.0
    const val CRUISE_KMH = 830.0
    const val TAXI_CLIMB_H = 0.5

    val CURATED_LOCATIONS: List<CuratedEarthLocation> = listOf(
        CuratedEarthLocation("서울", "대한민국", "KR", 37.5665, 126.9780, 12, false),
        CuratedEarthLocation("그랜드 캐니언", "미국", "US", 36.1069, -112.1129, 12, false),
        CuratedEarthLocation("베네치아", "이탈리아", "IT", 45.4408, 12.3155, 13, false),
        CuratedEarthLocation("보라보라", "프랑스령 폴리네시아", "PF", -16.5004, -151.7415, 12, false),
        CuratedEarthLocation("후지산", "일본", "JP", 35.3606, 138.7274, 12, false),
        CuratedEarthLocation("사하라의 눈", "모리타니", "MR", 21.1240, -11.4020, 11, false),
        CuratedEarthLocation("그레이트 배리어 리프", "오스트레일리아", "AU", -18.2871, 147.6992, 11, false),
        CuratedEarthLocation("팜 주메이라", "아랍에미리트", "AE", 25.1124, 55.1390, 13, false),
        CuratedEarthLocation("산토리니", "그리스", "GR", 36.3932, 25.4615, 13, false),
        CuratedEarthLocation("말레 환초", "몰디브", "MV", 4.1755, 73.5093, 12, false),
        CuratedEarthLocation("마추픽추", "페루", "PE", -13.1631, -72.5450, 13, true),
        CuratedEarthLocation("앙코르 와트", "캄보디아", "KH", 13.4125, 103.8670, 13, true),
        CuratedEarthLocation("기자 피라미드", "이집트", "EG", 29.9792, 31.1342, 13, true),
        CuratedEarthLocation("페트라", "요르단", "JO", 30.3285, 35.4444, 13, true),
        CuratedEarthLocation("하롱베이", "베트남", "VN", 20.9101, 107.1839, 12, true),
        CuratedEarthLocation("옐로스톤", "미국", "US", 44.4280, -110.5885, 11, true),
    )

    private val CONTINENTAL_REGIONS = listOf(
        doubleArrayOf(35.0, 55.0, -10.0, 40.0),     // Europe
        doubleArrayOf(20.0, 50.0, 70.0, 140.0),     // Asia
        doubleArrayOf(25.0, 50.0, -125.0, -70.0),   // North America
        doubleArrayOf(-35.0, 5.0, -75.0, -35.0),    // South America
        doubleArrayOf(-30.0, 30.0, -15.0, 45.0),    // Africa
        doubleArrayOf(-38.0, -15.0, 115.0, 152.0),  // Australia
    )

    private class Zone(val country: String, val lat: Double, val lon: Double, val id: String)

    /** tzdata's zone.tab: the reference city of every time zone. */
    private val zones: List<Zone> by lazy {
        val text = runCatching {
            EarthGeo::class.java.classLoader?.getResourceAsStream("geo/zone.tab")?.bufferedReader()?.use { it.readText() }
        }.getOrNull().orEmpty()
        text.lineSequence().filter { it.isNotBlank() && !it.startsWith("#") }.mapNotNull { line ->
            val f = line.split('\t')
            val split = f[1].indexOfLast { it == '+' || it == '-' }
            runCatching { Zone(f[0], iso6709(f[1].substring(0, split), 2), iso6709(f[1].substring(split), 3), f[2]) }.getOrNull()
        }.toList()
    }

    private fun iso6709(s: String, degDigits: Int): Double {
        val v = s.substring(1, 1 + degDigits).toInt() + s.substring(1 + degDigits, 3 + degDigits).toInt() / 60.0 +
            (s.substring(3 + degDigits).toIntOrNull() ?: 0) / 3600.0
        return if (s[0] == '-') -v else v
    }

    /** Time zone of the nearest reference city, within the country when it is known. */
    fun nearestZone(lat: Double, lon: Double, countryCode: String = ""): ZoneId? {
        val same = zones.filter { it.country == countryCode.uppercase() }
        return same.ifEmpty { zones }.minByOrNull { haversineKm(lat, lon, it.lat, it.lon) }
            ?.let { runCatching { ZoneId.of(it.id) }.getOrNull() }
    }

    fun worldPx(lat: Double, lon: Double, zoom: Int): Pair<Double, Double> {
        val clampedLat = lat.coerceIn(-85.05112878, 85.05112878)
        val n = TILE_SIZE * 2.0.pow(zoom)
        val x = (lon + 180.0) / 360.0 * n
        val s = sin(Math.toRadians(clampedLat))
        val y = (0.5 - ln((1.0 + s) / (1.0 - s)) / (4.0 * PI)) * n
        return x to y
    }

    fun latLonToTile(lat: Double, lon: Double, zoom: Int): Pair<Int, Int> {
        val latRad = Math.toRadians(lat.coerceIn(-85.05112878, 85.05112878))
        val n = 2.0.pow(zoom)
        val xTile = ((lon + 180.0) / 360.0 * n).toInt()
        val yTile = ((1.0 - asinh(tan(latRad)) / PI) / 2.0 * n).toInt()
        return xTile to yTile
    }

    fun haversineKm(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val rLat1 = Math.toRadians(lat1)
        val rLon1 = Math.toRadians(lon1)
        val rLat2 = Math.toRadians(lat2)
        val rLon2 = Math.toRadians(lon2)
        val dLat = rLat2 - rLat1
        val dLon = rLon2 - rLon1
        val h = sin(dLat / 2).pow(2) + cos(rLat1) * cos(rLat2) * sin(dLon / 2).pow(2)
        return 2.0 * EARTH_RADIUS_KM * asin(min(1.0, sqrt(h)))
    }

    fun flightHours(km: Double): Double? {
        if (km < 150.0) return null
        return km / CRUISE_KMH + TAXI_CLIMB_H
    }

    fun formatFlight(km: Double): String {
        val hours = flightHours(km)
        val dist = String.format(Locale.US, "%,.0fkm", km)
        if (hours == null) return "$dist · 가까운 곳"
        var h = hours.toInt()
        var m = ((((hours - h) * 60.0) / 5.0).roundToInt() * 5)
        if (m == 60) {
            h += 1
            m = 0
        }
        return if (h > 0) {
            String.format(Locale.US, "%s · 약 %d시간 %02d분", dist, h, m)
        } else {
            String.format(Locale.US, "%s · 약 %d분", dist, m)
        }
    }

    fun formatCoords(lat: Double, lon: Double): String {
        val ns = if (lat >= 0) "N" else "S"
        val ew = if (lon >= 0) "E" else "W"
        return String.format(Locale.US, "%.2f°%s %.2f°%s", kotlin.math.abs(lat), ns, kotlin.math.abs(lon), ew)
    }

    fun cleanWikiTitle(title: String?): String {
        val raw = title.orEmpty().trim()
        val stripped = raw.replace(Regex("""\s*\([^)]*\)\s*$"""), "").trim()
        return stripped.ifEmpty { raw }
    }

    fun pickRandomLandCoords(random: Random = Random.Default): Triple<Double, Double, Int> {
        val box = CONTINENTAL_REGIONS[random.nextInt(CONTINENTAL_REGIONS.size)]
        val lat = ((random.nextDouble(box[0], box[1])) * 10000.0).roundToInt() / 10000.0
        val lon = ((random.nextDouble(box[2], box[3])) * 10000.0).roundToInt() / 10000.0
        val zoom = random.nextInt(10, 14)
        return Triple(lat, lon, zoom)
    }

    fun localTime(lat: Double, lon: Double, countryCode: String = "", now: Instant = Instant.now()): ZonedDateTime =
        now.atZone(nearestZone(lat, lon, countryCode) ?: ZoneOffset.ofHours((lon / 15.0).roundToInt().coerceIn(-12, 14)))

    fun isDaytime(lon: Double, now: Instant = Instant.now()): Boolean {
        val utc = now.atZone(ZoneOffset.UTC)
        val rawSolar = utc.hour + utc.minute / 60.0 + lon / 15.0
        val solar = ((rawSolar % 24.0) + 24.0) % 24.0
        return solar >= 6.0 && solar < 18.0
    }

    fun buildGoogleEarthUrl(lat: Double, lon: Double): String =
        "https://earth.google.com/web/@$lat,$lon,15000a,35y,0h,0t,0r"

    fun buildSkyscannerUrl(homeCode: String, countryCode: String?): String {
        val origin = homeCode.trim().lowercase().ifEmpty { "sel" }
        val cc = countryCode?.trim()?.lowercase().orEmpty()
        return if (cc.isNotEmpty() && cc != origin && cc != "kr") {
            "https://www.skyscanner.co.kr/transport/flights/$origin/$cc/"
        } else {
            "https://www.skyscanner.co.kr/transport/flights-from/$origin/"
        }
    }
}
