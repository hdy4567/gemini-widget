"""
Automated unit tests for Gemini Web REST API client.
"""

import _test_env  # noqa: F401  -- must come first: isolates settings in a temp dir
import unittest
from unittest.mock import patch, MagicMock
import os
import json
import api_client


class TestGeminiWebApiClient(unittest.TestCase):
    def setUp(self):
        self.client = api_client.GeminiWebApiClient(api_key="test_dummy_key_12345")

    def test_missing_api_key(self):
        """Client without key should return API_KEY_REQUIRED."""
        client = api_client.GeminiWebApiClient(api_key="")
        res = client.generate_content("테스트 질문")
        self.assertFalse(res["success"])
        self.assertEqual(res["error"], "API_KEY_REQUIRED")

    @patch("requests.post")
    def test_generate_content_success_200(self, mock_post):
        """Successful HTTP 200 response should parse genuine text and tokens."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.elapsed.total_seconds.return_value = 0.85
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "오늘 날씨는 맑고 쾌청합니다."}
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
        mock_post.return_value = mock_resp

        status_logs = []
        res = self.client.generate_content(
            "오늘 날씨 어때?",
            status_cb=lambda msg, col: status_logs.append(msg)
        )

        self.assertTrue(res["success"])
        self.assertEqual(res["status_code"], 200)
        self.assertEqual(res["text"], "오늘 날씨는 맑고 쾌청합니다.")
        self.assertEqual(res["usage"]["totalTokenCount"], 21)
        self.assertTrue(any("수신 완료" in log for log in status_logs))

    @patch("requests.post")
    def test_generate_content_auth_error_403(self, mock_post):
        """HTTP 403 should be caught and identified as auth error."""
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        mock_resp.elapsed.total_seconds.return_value = 0.2
        mock_post.return_value = mock_resp

        res = self.client.generate_content("테스트")
        self.assertFalse(res["success"])
        self.assertEqual(res["error"], "AUTH_ERROR")

    @patch("requests.post")
    def test_generate_content_rate_limit_429(self, mock_post):
        """HTTP 429 should return RATE_LIMIT."""
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_resp.elapsed.total_seconds.return_value = 0.1
        mock_post.return_value = mock_resp

        res = self.client.generate_content("테스트")
        self.assertFalse(res["success"])
        self.assertEqual(res["error"], "RATE_LIMIT")


if __name__ == "__main__":
    unittest.main()
