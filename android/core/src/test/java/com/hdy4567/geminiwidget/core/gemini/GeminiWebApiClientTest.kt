package com.hdy4567.geminiwidget.core.gemini

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.concurrent.TimeUnit

class GeminiWebApiClientTest {
    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun templateUrl(): String =
        "http://${server.hostName}:${server.port}/v1beta/models/{model}:generateContent"

    @Test
    fun missingApiKeyReturnsApiKeyRequired() = runTest {
        val client = GeminiWebApiClient(apiKey = "   ", baseUrlTemplate = templateUrl())
        val statuses = mutableListOf<String>()
        val result = client.generateContent("테스트 질문", onStatus = { msg, _ -> statuses += msg })

        assertFalse(result.success)
        val err = result as GeminiResult.Error
        assertEquals(GeminiErrorCode.API_KEY_REQUIRED, err.error)
        assertTrue(statuses.any { it.contains("API 키 필요") })
    }

    @Test
    fun success200ParsesTextFinishReasonAndUsage() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "candidates": [
                        {
                          "content": {
                            "parts": [
                              {"text": "오늘 날씨는 "},
                              {"text": "맑고 쾌청합니다."}
                            ]
                          },
                          "finishReason": "STOP"
                        }
                      ],
                      "usageMetadata": {
                        "promptTokenCount": 6,
                        "candidatesTokenCount": 15,
                        "totalTokenCount": 21
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val client = GeminiWebApiClient(apiKey = "dummy_key_123", baseUrlTemplate = templateUrl())
        val statuses = mutableListOf<String>()
        val result = client.generateContent("오늘 날씨 어때?", onStatus = { msg, _ -> statuses += msg })

        assertTrue(result.success)
        val ok = result as GeminiResult.Success
        assertEquals(200, ok.statusCode)
        assertEquals("오늘 날씨는 맑고 쾌청합니다.", ok.text)
        assertEquals("STOP", ok.finishReason)
        assertEquals(21, ok.usage?.totalTokenCount)
        assertTrue(statuses.any { it.contains("수신 완료") })

        val req = server.takeRequest()
        assertTrue(req.path!!.contains("gemini-2.5-flash:generateContent?key=dummy_key_123"))
        assertTrue(req.body.readUtf8().contains("오늘 날씨 어때?"))
    }

    @Test
    fun emptyCandidatesReturnsEmptyResponse() = runTest {
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"candidates": []}"""))
        val client = GeminiWebApiClient(apiKey = "dummy_key", baseUrlTemplate = templateUrl())
        val result = client.generateContent("테스트") as GeminiResult.Error
        assertEquals(GeminiErrorCode.EMPTY_RESPONSE, result.error)
        assertEquals(200, result.statusCode)
    }

    @Test
    fun badRequest400ExtractsErrorMessage() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(400)
                .setBody("""{"error": {"message": "Invalid model name"}}"""),
        )
        val client = GeminiWebApiClient(apiKey = "dummy_key", baseUrlTemplate = templateUrl())
        val result = client.generateContent("테스트") as GeminiResult.Error
        assertEquals(GeminiErrorCode.BAD_REQUEST, result.error)
        assertEquals(400, result.statusCode)
        assertEquals("Invalid model name", result.message)
    }

    @Test
    fun authError403ReturnsAuthError() = runTest {
        server.enqueue(MockResponse().setResponseCode(403).setBody("""{"error": {"message": "Forbidden"}}"""))
        val client = GeminiWebApiClient(apiKey = "bad_key", baseUrlTemplate = templateUrl())
        val result = client.generateContent("테스트") as GeminiResult.Error
        assertEquals(GeminiErrorCode.AUTH_ERROR, result.error)
        assertEquals(403, result.statusCode)
    }

    @Test
    fun rateLimit429ReturnsRateLimit() = runTest {
        server.enqueue(MockResponse().setResponseCode(429).setBody("""{"error": {"message": "Quota exceeded"}}"""))
        val client = GeminiWebApiClient(apiKey = "dummy_key", baseUrlTemplate = templateUrl())
        val result = client.generateContent("테스트") as GeminiResult.Error
        assertEquals(GeminiErrorCode.RATE_LIMIT, result.error)
        assertEquals(429, result.statusCode)
    }

    @Test
    fun timeoutReturnsTimeoutError() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"candidates": []}""")
                .setBodyDelay(3, TimeUnit.SECONDS),
        )
        val client = GeminiWebApiClient(apiKey = "dummy_key", baseUrlTemplate = templateUrl())
        val result = client.generateContent("테스트", timeoutSec = 1L) as GeminiResult.Error
        assertEquals(GeminiErrorCode.TIMEOUT, result.error)
    }
}
