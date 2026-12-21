package com.hdy4567.geminiwidget.core.gemini

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.SocketTimeoutException
import java.util.concurrent.TimeUnit

enum class GeminiStatusTone {
    INFO,
    PROGRESS,
    SUCCESS,
    WARNING,
    ERROR,
}

enum class GeminiErrorCode {
    API_KEY_REQUIRED,
    EMPTY_RESPONSE,
    BAD_REQUEST,
    AUTH_ERROR,
    RATE_LIMIT,
    HTTP_ERROR,
    TIMEOUT,
    NETWORK_ERROR,
}

data class GeminiUsageMetadata(
    val promptTokenCount: Int = 0,
    val candidatesTokenCount: Int = 0,
    val totalTokenCount: Int = 0,
)

sealed interface GeminiResult {
    val success: Boolean

    data class Success(
        val text: String,
        val finishReason: String,
        val usage: GeminiUsageMetadata?,
        val statusCode: Int = 200,
    ) : GeminiResult {
        override val success: Boolean = true
    }

    data class Error(
        val error: GeminiErrorCode,
        val message: String,
        val statusCode: Int? = null,
    ) : GeminiResult {
        override val success: Boolean = false
    }
}

/**
 * Kotlin port of widgets/api_client.py (GeminiWebApiClient).
 * Communicates directly with Google Gemini Web REST API via HTTPS.
 */
class GeminiWebApiClient(
    private val apiKeyProvider: () -> String?,
    private val model: String = DEFAULT_MODEL,
    private val baseUrlTemplate: String = DEFAULT_ENDPOINT_TEMPLATE,
    private val httpClient: OkHttpClient = defaultHttpClient(),
) {
    constructor(
        apiKey: String?,
        model: String = DEFAULT_MODEL,
        baseUrlTemplate: String = DEFAULT_ENDPOINT_TEMPLATE,
        httpClient: OkHttpClient = defaultHttpClient(),
    ) : this(
        apiKeyProvider = { apiKey },
        model = model,
        baseUrlTemplate = baseUrlTemplate,
        httpClient = httpClient,
    )

    suspend fun generateContent(
        prompt: String,
        onStatus: ((message: String, tone: GeminiStatusTone) -> Unit)? = null,
        timeoutSec: Long = 30L,
    ): GeminiResult = withContext(Dispatchers.IO) {
        val key = apiKeyProvider()?.trim().orEmpty()
        if (key.isEmpty()) {
            onStatus?.invoke("🔑 API 키 필요 (설정에서 키를 입력하세요)", GeminiStatusTone.ERROR)
            return@withContext GeminiResult.Error(
                error = GeminiErrorCode.API_KEY_REQUIRED,
                message = "Gemini API 키가 필요합니다. Google AI Studio에서 무료로 발급받아 등록해주세요.",
            )
        }

        val cleanPrompt = prompt.trim()
        if (cleanPrompt.isEmpty()) {
            return@withContext GeminiResult.Error(
                error = GeminiErrorCode.BAD_REQUEST,
                message = "질문을 먼저 입력해주세요.",
            )
        }

        val endpoint = baseUrlTemplate.replace("{model}", model)
        val url = "$endpoint?key=$key"
        val payload = JSONObject().apply {
            put(
                "contents",
                JSONArray().put(
                    JSONObject().apply {
                        put(
                            "parts",
                            JSONArray().put(
                                JSONObject().put("text", cleanPrompt),
                            ),
                        )
                    },
                ),
            )
        }

        onStatus?.invoke("🌐 [1/2] Gemini Web API 요청 전송 중...", GeminiStatusTone.PROGRESS)

        val client = if (timeoutSec == 30L) {
            httpClient
        } else {
            httpClient.newBuilder()
                .callTimeout(timeoutSec, TimeUnit.SECONDS)
                .readTimeout(timeoutSec, TimeUnit.SECONDS)
                .build()
        }

        val request = Request.Builder()
            .url(url)
            .post(payload.toString().toRequestBody(JSON_MEDIA_TYPE))
            .header("Content-Type", "application/json")
            .build()

        try {
            client.newCall(request).execute().use { response ->
                val statusCode = response.code
                val bodyText = response.body?.string().orEmpty()

                when (statusCode) {
                    200 -> parseSuccessResponse(bodyText, onStatus)
                    400 -> {
                        val msg = extractErrorMessage(bodyText) ?: "잘못된 요청 형식입니다."
                        onStatus?.invoke("❌ 400 오류: ${msg.take(35)}", GeminiStatusTone.ERROR)
                        GeminiResult.Error(
                            error = GeminiErrorCode.BAD_REQUEST,
                            message = msg,
                            statusCode = 400,
                        )
                    }
                    401, 403 -> {
                        onStatus?.invoke("❌ API 키가 유효하지 않습니다", GeminiStatusTone.ERROR)
                        GeminiResult.Error(
                            error = GeminiErrorCode.AUTH_ERROR,
                            message = "API 키 인증에 실패했습니다.",
                            statusCode = statusCode,
                        )
                    }
                    429 -> {
                        onStatus?.invoke("⏳ 요청 한도 초과 (잠시 후 다시 시도)", GeminiStatusTone.WARNING)
                        GeminiResult.Error(
                            error = GeminiErrorCode.RATE_LIMIT,
                            message = "요청 한도를 초과했습니다. 잠시 후 다시 시도하세요.",
                            statusCode = 429,
                        )
                    }
                    else -> {
                        val msg = "HTTP $statusCode 오류가 발생했습니다."
                        onStatus?.invoke("❌ $msg", GeminiStatusTone.ERROR)
                        GeminiResult.Error(
                            error = GeminiErrorCode.HTTP_ERROR,
                            message = msg,
                            statusCode = statusCode,
                        )
                    }
                }
            }
        } catch (_: SocketTimeoutException) {
            onStatus?.invoke("⏱️ 요청 시간 초과 (${timeoutSec}초)", GeminiStatusTone.ERROR)
            GeminiResult.Error(
                error = GeminiErrorCode.TIMEOUT,
                message = "서버 응답 시간이 초과되었습니다.",
            )
        } catch (e: java.io.InterruptedIOException) {
            if (e.message?.contains("timeout", ignoreCase = true) == true) {
                onStatus?.invoke("⏱️ 요청 시간 초과 (${timeoutSec}초)", GeminiStatusTone.ERROR)
                GeminiResult.Error(
                    error = GeminiErrorCode.TIMEOUT,
                    message = "서버 응답 시간이 초과되었습니다.",
                )
            } else {
                onStatus?.invoke("📡 네트워크 연결 오류 발생", GeminiStatusTone.ERROR)
                GeminiResult.Error(
                    error = GeminiErrorCode.NETWORK_ERROR,
                    message = "네트워크 통신 오류: ${e.message ?: e.javaClass.simpleName}",
                )
            }
        } catch (e: IOException) {
            onStatus?.invoke("📡 네트워크 연결 오류 발생", GeminiStatusTone.ERROR)
            GeminiResult.Error(
                error = GeminiErrorCode.NETWORK_ERROR,
                message = "네트워크 통신 오류: ${e.message ?: e.javaClass.simpleName}",
            )
        }
    }

    private fun parseSuccessResponse(
        bodyText: String,
        onStatus: ((String, GeminiStatusTone) -> Unit)?,
    ): GeminiResult {
        val json = try {
            JSONObject(bodyText)
        } catch (_: Exception) {
            onStatus?.invoke("⚠️ 응답 JSON 파싱 실패", GeminiStatusTone.WARNING)
            return GeminiResult.Error(
                error = GeminiErrorCode.EMPTY_RESPONSE,
                message = "Gemini 응답 형식을 해석할 수 없습니다.",
                statusCode = 200,
            )
        }

        val candidates = json.optJSONArray("candidates")
        if (candidates == null || candidates.length() == 0) {
            onStatus?.invoke("⚠️ 응답 후보가 비어있습니다", GeminiStatusTone.WARNING)
            return GeminiResult.Error(
                error = GeminiErrorCode.EMPTY_RESPONSE,
                message = "Gemini가 빈 응답을 반환했습니다.",
                statusCode = 200,
            )
        }

        val first = candidates.optJSONObject(0)
        val parts = first?.optJSONObject("content")?.optJSONArray("parts")
        val textBuilder = StringBuilder()
        if (parts != null) {
            for (i in 0 until parts.length()) {
                val partText = parts.optJSONObject(i)?.optString("text", "").orEmpty()
                textBuilder.append(partText)
            }
        }

        val finishReason = first?.optString("finishReason", "UNKNOWN") ?: "UNKNOWN"
        val usageJson = json.optJSONObject("usageMetadata")
        val usage = usageJson?.let {
            GeminiUsageMetadata(
                promptTokenCount = it.optInt("promptTokenCount", 0),
                candidatesTokenCount = it.optInt("candidatesTokenCount", 0),
                totalTokenCount = it.optInt("totalTokenCount", 0),
            )
        }

        onStatus?.invoke("✨ [2/2] Gemini 실제 응답 객체 수신 완료!", GeminiStatusTone.SUCCESS)
        return GeminiResult.Success(
            text = textBuilder.toString(),
            finishReason = finishReason,
            usage = usage,
            statusCode = 200,
        )
    }

    private fun extractErrorMessage(bodyText: String): String? {
        return try {
            val errObj = JSONObject(bodyText).optJSONObject("error")
            val msg = errObj?.optString("message", "").orEmpty().trim()
            msg.ifEmpty { null }
        } catch (_: Exception) {
            null
        }
    }

    companion object {
        const val DEFAULT_MODEL = "gemini-2.5-flash"
        const val DEFAULT_ENDPOINT_TEMPLATE =
            "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        const val GEMINI_WEB_URL = "https://gemini.google.com/app"
        const val AI_STUDIO_KEY_URL = "https://aistudio.google.com/app/apikey"
        private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

        fun defaultHttpClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .callTimeout(30, TimeUnit.SECONDS)
            .build()
    }
}
