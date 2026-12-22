package com.hdy4567.geminiwidget.core.earth

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import com.hdy4567.geminiwidget.core.cache.WidgetCacheManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.concurrent.TimeUnit
import kotlin.math.floor
import kotlin.math.pow
import kotlin.random.Random

/**
 * Fetches curated/random Earth locations, satellite tile mosaics, world map cache,
 * Nominatim reverse geocoding, and Open-Meteo temperatures.
 */
class EarthRepository(
    private val cacheManager: WidgetCacheManager,
    private val httpClient: OkHttpClient = defaultHttpClient(),
) {
    private val nominatimMutex = Mutex()
    private var lastNominatimMs = 0L

    /** [width]x[height]: the widget size the photo has to fill. */
    suspend fun fetchNextEarthItem(width: Int = 480, height: Int = 426): EarthItem =
        withContext(Dispatchers.IO) {
            var item: EarthItem? = null
            if (Random.nextDouble() >= CURATED_PROBABILITY) {
                for (attempt in 0 until RANDOM_PICK_ATTEMPTS) {
                    val (lat, lon, zoom) = EarthGeo.pickRandomLandCoords()
                    val wiki = findWikipediaLandmark(lat, lon)
                    val targetLat = wiki?.second ?: lat
                    val targetLon = wiki?.third ?: lon
                    val geo = reverseGeocodeInfo(targetLat, targetLon)
                    if (geo.country.isEmpty()) continue
                    val name = wiki?.first?.let { EarthGeo.cleanWikiTitle(it) }
                        ?.takeIf { it.isNotEmpty() }
                        ?: geo.place.ifEmpty { geo.country }
                    item = EarthItem(
                        name = name,
                        lat = targetLat,
                        lon = targetLon,
                        zoom = zoom,
                        country = geo.country,
                        countryCode = geo.countryCode,
                    )
                    break
                }
            }

            val base = item ?: curatedItem()
            val satBitmap = fetchPhoto(base, width, height)
            val tempC = runCatching { fetchTemperature(base.lat, base.lon) }.getOrNull()
            base.copy(image = satBitmap, tempC = tempC)
        }

    /** One zoom level deeper at twice the size: same area as the desktop widget, sharper. */
    suspend fun fetchPhoto(item: EarthItem, width: Int, height: Int): Bitmap? = runCatching {
        fetchMosaic(item.lat, item.lon, item.zoom + 1, (width * SAT_SCALE).toInt(), (height * SAT_SCALE).toInt())
    }.getOrNull()

    fun curatedItem(random: Random = Random.Default): EarthItem {
        val pick = EarthGeo.CURATED_LOCATIONS[random.nextInt(EarthGeo.CURATED_LOCATIONS.size)]
        return EarthItem(
            name = pick.name,
            lat = pick.lat,
            lon = pick.lon,
            zoom = pick.zoom,
            country = pick.country,
            countryCode = pick.countryCode,
            unesco = pick.unesco,
        )
    }

    suspend fun getOrFetchWorldMap(): Bitmap? = withContext(Dispatchers.IO) {
        cacheManager.loadBitmap(cacheManager.earthWorldMapFile)?.let { return@withContext it }
        val map = Bitmap.createBitmap(512, 512, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(map)
        var fetched = 0
        for (ty in 0..1) {
            for (tx in 0..1) {
                val tile = runCatching { fetchSatelliteTile(tx, ty, 1) }.getOrNull()
                if (tile != null) {
                    canvas.drawBitmap(tile, (tx * EarthGeo.TILE_SIZE).toFloat(), (ty * EarthGeo.TILE_SIZE).toFloat(), null)
                    fetched++
                }
            }
        }
        if (fetched == 0) return@withContext null
        cacheManager.savePng(cacheManager.earthWorldMapFile, map)
        map
    }

    suspend fun fetchMosaic(
        lat: Double,
        lon: Double,
        zoom: Int,
        widthPx: Int,
        heightPx: Int,
    ): Bitmap? = withContext(Dispatchers.IO) {
        val (cx, cy) = EarthGeo.worldPx(lat, lon, zoom)
        val n = 2.0.pow(zoom).toInt()
        val maxPx = EarthGeo.TILE_SIZE * n
        val left = cx - widthPx / 2.0
        val top = (cy - heightPx / 2.0).coerceIn(0.0, (maxPx - heightPx).toDouble().coerceAtLeast(0.0))

        val tx0 = floor(left / EarthGeo.TILE_SIZE).toInt()
        val ty0 = floor(top / EarthGeo.TILE_SIZE).toInt()
        val tx1 = floor((left + widthPx - 1) / EarthGeo.TILE_SIZE).toInt()
        val ty1 = floor((top + heightPx - 1) / EarthGeo.TILE_SIZE).toInt()

        val mosaicW = (tx1 - tx0 + 1) * EarthGeo.TILE_SIZE
        val mosaicH = (ty1 - ty0 + 1) * EarthGeo.TILE_SIZE
        val mosaic = Bitmap.createBitmap(mosaicW, mosaicH, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(mosaic)
        canvas.drawColor(Color.rgb(20, 24, 32))

        var got = 0
        for (ty in ty0..ty1) {
            if (ty !in 0 until n) continue
            for (tx in tx0..tx1) {
                val wrappedTx = ((tx % n) + n) % n
                val tile = runCatching { tileOrParent(wrappedTx, ty, zoom, maxUp = 3) }.getOrNull()
                if (tile != null) {
                    canvas.drawBitmap(
                        tile,
                        ((tx - tx0) * EarthGeo.TILE_SIZE).toFloat(),
                        ((ty - ty0) * EarthGeo.TILE_SIZE).toFloat(),
                        null,
                    )
                    got++
                }
            }
        }
        if (got == 0) return@withContext null

        val ox = (left - tx0 * EarthGeo.TILE_SIZE).toInt().coerceIn(0, (mosaicW - widthPx).coerceAtLeast(0))
        val oy = (top - ty0 * EarthGeo.TILE_SIZE).toInt().coerceIn(0, (mosaicH - heightPx).coerceAtLeast(0))
        val cropW = minOf(widthPx, mosaicW - ox)
        val cropH = minOf(heightPx, mosaicH - oy)
        Bitmap.createBitmap(mosaic, ox, oy, cropW, cropH)
    }

    private fun tileOrParent(x: Int, y: Int, zoom: Int, maxUp: Int): Bitmap {
        val direct = runCatching { fetchSatelliteTile(x, y, zoom) }.getOrNull()
        if (direct != null) return direct
        if (maxUp <= 0 || zoom <= 1) {
            throw IllegalStateException("Tile unavailable at z=$zoom x=$x y=$y")
        }
        val parent = tileOrParent(x / 2, y / 2, zoom - 1, maxUp - 1)
        val half = EarthGeo.TILE_SIZE / 2
        val qx = (x % 2) * half
        val qy = (y % 2) * half
        val out = Bitmap.createBitmap(EarthGeo.TILE_SIZE, EarthGeo.TILE_SIZE, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        val paint = Paint(Paint.FILTER_BITMAP_FLAG)
        canvas.drawBitmap(
            parent,
            Rect(qx, qy, qx + half, qy + half),
            Rect(0, 0, EarthGeo.TILE_SIZE, EarthGeo.TILE_SIZE),
            paint,
        )
        return out
    }

    private fun fetchSatelliteTile(x: Int, y: Int, z: Int): Bitmap {
        val url = "https://mt1.google.com/vt/lyrs=s&x=$x&y=$y&z=$z"
        val req = Request.Builder()
            .url(url)
            .header("User-Agent", "Mozilla/5.0")
            .build()
        httpClient.newCall(req).execute().use { resp ->
            if (!resp.isSuccessful) {
                throw IllegalStateException("HTTP ${resp.code}")
            }
            val bytes = resp.body?.bytes() ?: throw IllegalStateException("Empty tile body")
            return BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                ?: throw IllegalStateException("Failed to decode tile bitmap")
        }
    }

    private fun findWikipediaLandmark(lat: Double, lon: Double): Triple<String, Double, Double>? {
        for (lang in listOf("ko", "en")) {
            val url =
                "https://$lang.wikipedia.org/w/api.php?action=query&list=geosearch" +
                    "&gscoord=$lat|$lon&gsradius=10000&gslimit=5&format=json"
            val req = Request.Builder()
                .url(url)
                .header("User-Agent", "GeminiEarthWidgetAndroid/1.0")
                .build()
            val pick = runCatching {
                httpClient.newCall(req).execute().use { resp ->
                    if (!resp.isSuccessful) return@use null
                    val body = resp.body?.string().orEmpty()
                    val items = JSONObject(body).optJSONObject("query")?.optJSONArray("geosearch")
                        ?: return@use null
                    if (items.length() == 0) return@use null
                    val chosen = items.getJSONObject(Random.nextInt(items.length()))
                    Triple(
                        chosen.optString("title", ""),
                        chosen.optDouble("lat", lat),
                        chosen.optDouble("lon", lon),
                    )
                }
            }.getOrNull()
            if (pick != null && pick.first.isNotEmpty()) return pick
        }
        return null
    }

    private data class ReverseGeo(val place: String, val country: String, val countryCode: String)

    private suspend fun reverseGeocodeInfo(lat: Double, lon: Double): ReverseGeo {
        return nominatimMutex.withLock {
            val elapsed = System.currentTimeMillis() - lastNominatimMs
            if (elapsed < 1100L) {
                delay(1100L - elapsed)
            }
            val url =
                "https://nominatim.openstreetmap.org/reverse?format=json&lat=$lat&lon=$lon" +
                    "&zoom=10&accept-language=ko,en"
            val req = Request.Builder()
                .url(url)
                .header("User-Agent", "GeminiEarthWidgetAndroid/1.0")
                .build()
            val result = runCatching {
                httpClient.newCall(req).execute().use { resp ->
                    lastNominatimMs = System.currentTimeMillis()
                    if (!resp.isSuccessful) return@use ReverseGeo("", "", "")
                    val addr = JSONObject(resp.body?.string().orEmpty()).optJSONObject("address")
                        ?: return@use ReverseGeo("", "", "")
                    val place = listOf("city", "town", "state", "region")
                        .firstNotNullOfOrNull { key -> addr.optString(key, "").takeIf { it.isNotEmpty() } }
                        .orEmpty()
                    val country = addr.optString("country", "")
                    val cc = addr.optString("country_code", "").uppercase()
                    ReverseGeo(place, country, cc)
                }
            }.getOrElse {
                lastNominatimMs = System.currentTimeMillis()
                ReverseGeo("", "", "")
            }
            result
        }
    }

    private fun fetchTemperature(lat: Double, lon: Double): Double? {
        val url = "https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon&current_weather=true"
        val req = Request.Builder().url(url).build()
        return runCatching {
            httpClient.newCall(req).execute().use { resp ->
                if (!resp.isSuccessful) return@use null
                val cw = JSONObject(resp.body?.string().orEmpty()).optJSONObject("current_weather")
                    ?: return@use null
                if (cw.has("temperature")) cw.getDouble("temperature") else null
            }
        }.getOrNull()
    }

    companion object {
        /** Satellite pixels per widget pixel. */
        const val SAT_SCALE = 2f
        private const val CURATED_PROBABILITY = 0.20
        private const val RANDOM_PICK_ATTEMPTS = 3

        fun defaultHttpClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(8, TimeUnit.SECONDS)
            .readTimeout(10, TimeUnit.SECONDS)
            .callTimeout(12, TimeUnit.SECONDS)
            .build()
    }
}
