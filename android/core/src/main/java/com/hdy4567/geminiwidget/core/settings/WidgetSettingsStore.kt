package com.hdy4567.geminiwidget.core.settings

import android.content.Context
import android.content.SharedPreferences
import com.hdy4567.geminiwidget.core.gemini.GeminiWebApiClient
import org.json.JSONArray

class WidgetSettingsStore(context: Context) {
    private val prefs: SharedPreferences =
        context.applicationContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    // --- Gemini Widget ---
    var apiKey: String
        get() = prefs.getString(KEY_API_KEY, "").orEmpty()
        set(value) = prefs.edit().putString(KEY_API_KEY, value.trim()).apply()

    var geminiModel: String
        get() = prefs.getString(KEY_GEMINI_MODEL, GeminiWebApiClient.DEFAULT_MODEL)
            ?: GeminiWebApiClient.DEFAULT_MODEL
        set(value) = prefs.edit().putString(
            KEY_GEMINI_MODEL,
            value.trim().ifEmpty { GeminiWebApiClient.DEFAULT_MODEL },
        ).apply()

    var targetUrl: String
        get() = prefs.getString(KEY_TARGET_URL, GeminiWebApiClient.GEMINI_WEB_URL)
            ?: GeminiWebApiClient.GEMINI_WEB_URL
        set(value) = prefs.edit().putString(
            KEY_TARGET_URL,
            value.trim().ifEmpty { GeminiWebApiClient.GEMINI_WEB_URL },
        ).apply()

    var lastPrompt: String
        get() = prefs.getString(KEY_LAST_PROMPT, "").orEmpty()
        set(value) = prefs.edit().putString(KEY_LAST_PROMPT, value).apply()

    var lastResponse: String
        get() = prefs.getString(KEY_LAST_RESPONSE, "").orEmpty()
        set(value) = prefs.edit().putString(KEY_LAST_RESPONSE, value).apply()

    var lastStatus: String
        get() = prefs.getString(KEY_LAST_STATUS, "질문을 작성하고 Enter를 누르세요").orEmpty()
        set(value) = prefs.edit().putString(KEY_LAST_STATUS, value).apply()

    var taskMemos: List<String>
        get() {
            val raw = prefs.getString(KEY_TASK_MEMOS, null) ?: return emptyList()
            return try {
                val arr = JSONArray(raw)
                buildList {
                    for (i in 0 until arr.length()) {
                        val item = arr.optString(i, "").trim()
                        if (item.isNotEmpty()) add(item)
                    }
                }
            } catch (_: Exception) {
                emptyList()
            }
        }
        set(value) {
            val arr = JSONArray()
            value.map { it.trim() }.filter { it.isNotEmpty() }.forEach { arr.put(it) }
            prefs.edit().putString(KEY_TASK_MEMOS, arr.toString()).apply()
        }

    fun addTaskMemo(memo: String) {
        val clean = memo.trim()
        if (clean.isEmpty()) return
        val updated = (listOf(clean) + taskMemos.filterNot { it == clean }).take(30)
        taskMemos = updated
    }

    fun removeTaskMemo(memo: String) {
        taskMemos = taskMemos.filterNot { it == memo }
    }

    // --- Earth Widget ---
    var earthHomeCode: String
        get() = prefs.getString(KEY_EARTH_HOME_CODE, "SEL") ?: "SEL"
        set(value) = prefs.edit().putString(KEY_EARTH_HOME_CODE, value.trim().uppercase().ifEmpty { "SEL" }).apply()

    var earthHomeLat: Double
        get() = java.lang.Double.longBitsToDouble(
            prefs.getLong(KEY_EARTH_HOME_LAT, java.lang.Double.doubleToRawLongBits(37.5665)),
        )
        set(value) = prefs.edit().putLong(KEY_EARTH_HOME_LAT, java.lang.Double.doubleToRawLongBits(value)).apply()

    var earthHomeLon: Double
        get() = java.lang.Double.longBitsToDouble(
            prefs.getLong(KEY_EARTH_HOME_LON, java.lang.Double.doubleToRawLongBits(126.9780)),
        )
        set(value) = prefs.edit().putLong(KEY_EARTH_HOME_LON, java.lang.Double.doubleToRawLongBits(value)).apply()

    var earthStubStyle: String
        get() = prefs.getString(KEY_EARTH_STUB_STYLE, "default") ?: "default"
        set(value) = prefs.edit().putString(KEY_EARTH_STUB_STYLE, value).apply()

    /** First place on the widget, counted on the shelf. See [Rotation]. */
    var earthIndex: Int
        get() = prefs.getInt("earth_index", 0)
        set(value) = prefs.edit().putInt("earth_index", value).apply()

    val earthRotation = Rotation(prefs, "earth", { earthIndex }, { earthIndex = it }, { EARTH_INTERVAL_SEC })

    // --- Photo Widget ---
    var photoFrameStyle: String
        get() = prefs.getString(KEY_PHOTO_FRAME_STYLE, "rounded") ?: "rounded"
        set(value) = prefs.edit().putString(KEY_PHOTO_FRAME_STYLE, value).apply()

    var photoCurrentIndex: Int
        get() = prefs.getInt(KEY_PHOTO_CURRENT_INDEX, 0).coerceAtLeast(0)
        set(value) = prefs.edit().putInt(KEY_PHOTO_CURRENT_INDEX, value.coerceAtLeast(0)).apply()

    var photoPaused: Boolean
        get() = prefs.getBoolean(KEY_PHOTO_PAUSED, false)
        set(value) = prefs.edit().putBoolean(KEY_PHOTO_PAUSED, value).apply()

    var photoIntervalSec: Int
        get() = prefs.getInt("photo_interval_sec", 10)
        set(value) = prefs.edit().putInt("photo_interval_sec", value).apply()

    val photoRotation = Rotation(prefs, "photo", { photoCurrentIndex }, { photoCurrentIndex = it }, { photoIntervalSec })

    companion object {
        const val EARTH_INTERVAL_SEC = 30
        private const val PREFS_NAME = "gemini_widget_prefs"
        private const val KEY_API_KEY = "gemini_api_key"
        private const val KEY_GEMINI_MODEL = "gemini_model"
        private const val KEY_TARGET_URL = "target_url"
        private const val KEY_LAST_PROMPT = "gemini_last_prompt"
        private const val KEY_LAST_RESPONSE = "gemini_last_response"
        private const val KEY_LAST_STATUS = "gemini_last_status"
        private const val KEY_TASK_MEMOS = "gemini_task_memos"

        private const val KEY_EARTH_HOME_CODE = "earth_home_code"
        private const val KEY_EARTH_HOME_LAT = "earth_home_lat"
        private const val KEY_EARTH_HOME_LON = "earth_home_lon"
        private const val KEY_EARTH_STUB_STYLE = "earth_stub_style"

        private const val KEY_PHOTO_FRAME_STYLE = "photo_frame_style"
        private const val KEY_PHOTO_CURRENT_INDEX = "photo_current_index"
        private const val KEY_PHOTO_PAUSED = "photo_paused"
    }
}
