package com.hdy4567.geminiwidget.core.earth

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class EarthGeoTest {
    @Test
    fun haversineAndFlightFormatting() {
        // Seoul to Tokyo ~1150 km
        val km = EarthGeo.haversineKm(37.5665, 126.9780, 35.6762, 139.6503)
        assertTrue(km in 1100.0..1220.0)
        val formatted = EarthGeo.formatFlight(km)
        assertTrue(formatted.contains("km"))
        assertTrue(formatted.contains("약"))

        assertNull(EarthGeo.flightHours(80.0))
        assertEquals("80km · 가까운 곳", EarthGeo.formatFlight(80.0))
    }

    @Test
    fun formatCoordsHandlesHemispheres() {
        assertEquals("37.57°N 126.98°E", EarthGeo.formatCoords(37.5665, 126.9780))
        assertEquals("13.16°S 72.55°W", EarthGeo.formatCoords(-13.1631, -72.5450))
    }

    @Test
    fun cleanWikiTitleDropsDisambiguationSuffix() {
        assertEquals("애버라본", EarthGeo.cleanWikiTitle("애버라본 (영국 의회 선거구)"))
        assertEquals("서울", EarthGeo.cleanWikiTitle("서울"))
    }

    @Test
    fun daytimeCalculationForUtcNoon() {
        val noonUtc = Instant.parse("2026-12-21T12:00:00Z")
        assertTrue(EarthGeo.isDaytime(0.0, noonUtc))
        assertFalse(EarthGeo.isDaytime(180.0, noonUtc))
    }

    @Test
    fun urlsFormatCorrectly() {
        assertEquals(
            "https://earth.google.com/web/@37.5665,126.978,15000a,35y,0h,0t,0r",
            EarthGeo.buildGoogleEarthUrl(37.5665, 126.978),
        )
        assertEquals(
            "https://www.skyscanner.co.kr/transport/flights/sel/jp/",
            EarthGeo.buildSkyscannerUrl("SEL", "JP"),
        )
        assertEquals(
            "https://www.skyscanner.co.kr/transport/flights-from/sel/",
            EarthGeo.buildSkyscannerUrl("SEL", "KR"),
        )
    }

    @Test
    fun localTimeUsesTheNearestReferenceCity() {
        val summer = Instant.parse("2026-07-01T03:00:00Z")
        val winter = Instant.parse("2026-12-22T03:00:00Z")
        fun offset(lat: Double, lon: Double, cc: String, at: Instant) = EarthGeo.localTime(lat, lon, cc, at).offset.id
        assertEquals("-06:00", offset(44.4280, -110.5885, "US", summer)) // Yellowstone, daylight saving
        assertEquals("+11:00", offset(-33.87, 151.21, "AU", winter))     // Sydney, daylight saving
        assertEquals("+05:30", offset(28.61, 77.21, "IN", winter))       // Delhi, half-hour zone
        assertEquals("+09:00", offset(37.5665, 126.9780, "KR", winter))
    }
}
