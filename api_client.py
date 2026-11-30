"""
Gemini Web REST API Client.
- Communicates directly with Google Gemini Web REST API via HTTPS.
- Genuinely observes real HTTP status codes, JSON payload objects, and token returns.
- Completely eliminates fake OS window handle observation.
"""

import os
import json
import requests
from typing import Optional, Dict, Any, Callable
import logger

API_ENDPOINT_TEMPLATE = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")


def load_api_key_from_settings() -> Optional[str]:
    """Reads saved API key from settings.json or environment variables."""
    # 1. Environment variables
    env_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()

    # 2. settings.json
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                key = data.get("api_key")
                if key and key.strip():
                    return key.strip()
        except Exception as e:
            logger.warn(f"Failed to read settings.json for API key: {e}")

    return None


def save_api_key_to_settings(api_key: str):
    """Saves API key to settings.json."""
    data = {}
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass

    data["api_key"] = api_key.strip()
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Gemini API key saved to settings.json")
    except Exception as e:
        logger.error(f"Failed to save API key to settings.json: {e}")


class GeminiWebApiClient:
    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-2.5-flash"):
        self.api_key = api_key or load_api_key_from_settings()
        self.model = model

    def set_api_key(self, api_key: str):
        self.api_key = api_key.strip()
        save_api_key_to_settings(self.api_key)

    def generate_content(
        self,
        prompt: str,
        status_cb: Optional[Callable[[str, str], None]] = None,
        timeout: int = 30
    ) -> Dict[str, Any]:
        """
        Sends prompt directly to Gemini Web REST API.
        Genuinely observes HTTP response status and parsed JSON objects.
        """
        def notify(msg: str, color: str = "#9aa0a6"):
            logger.info(f"[Web API] {msg}")
            if status_cb:
                status_cb(msg, color)

        if not self.api_key:
            logger.warn("Web API call attempted without API key")
            notify("🔑 API 키 필요 (설정에서 키를 입력하세요)", "#f28b82")
            return {
                "success": False,
                "error": "API_KEY_REQUIRED",
                "message": "Gemini API 키가 필요합니다. Google AI Studio에서 무료로 발급받아 등록해주세요."
            }

        url = f"{API_ENDPOINT_TEMPLATE.format(model=self.model)}?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ]
        }

        notify("🌐 [1/2] Gemini Web API 요청 전송 중...", "#8ab4f8")
        logger.info(f"POST {API_ENDPOINT_TEMPLATE.format(model=self.model)} | prompt: {prompt!r}")

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=timeout)
            status_code = response.status_code
            logger.info(f"Received HTTP {status_code} in {response.elapsed.total_seconds():.2f}s")

            if status_code == 200:
                data = response.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts)
                    finish_reason = candidates[0].get("finishReason", "UNKNOWN")
                    usage = data.get("usageMetadata", {})

                    logger.info(f"Web API Success! FinishReason={finish_reason}, Response length={len(text)}, Tokens={usage}")
                    notify("✨ [2/2] Gemini 실제 응답 객체 수신 완료!", "#81c995")
                    return {
                        "success": True,
                        "text": text,
                        "finish_reason": finish_reason,
                        "usage": usage,
                        "status_code": 200
                    }
                else:
                    logger.warn("Response 200 but candidates list was empty")
                    notify("⚠️ 응답 후보가 비어있습니다", "#fdd663")
                    return {
                        "success": False,
                        "error": "EMPTY_RESPONSE",
                        "message": "Gemini가 빈 응답을 반환했습니다.",
                        "status_code": 200
                    }

            elif status_code == 400:
                err_data = response.json().get("error", {})
                msg = err_data.get("message", "잘못된 요청 형식입니다.")
                logger.error(f"HTTP 400 Bad Request: {msg}")
                notify(f"❌ 400 오류: {msg[:35]}", "#f28b82")
                return {"success": False, "error": "BAD_REQUEST", "message": msg, "status_code": 400}

            elif status_code == 403 or status_code == 401:
                logger.error(f"HTTP {status_code} Auth Error. Invalid API Key.")
                notify("❌ API 키가 유효하지 않습니다", "#f28b82")
                return {"success": False, "error": "AUTH_ERROR", "message": "API 키 인증에 실패했습니다.", "status_code": status_code}

            elif status_code == 429:
                logger.warn("HTTP 429 Rate Limit Exceeded")
                notify("⏳ 요청 한도 초과 (잠시 후 다시 시도)", "#fdd663")
                return {"success": False, "error": "RATE_LIMIT", "message": "요청 한도를 초과했습니다. 잠시 후 다시 시도하세요.", "status_code": 429}

            else:
                msg = f"HTTP {status_code} 오류가 발생했습니다."
                logger.error(f"{msg}: {response.text[:200]}")
                notify(f"❌ {msg}", "#f28b82")
                return {"success": False, "error": f"HTTP_{status_code}", "message": msg, "status_code": status_code}

        except requests.exceptions.Timeout:
            logger.error("Web API request timed out")
            notify("⏱️ 요청 시간 초과 (30초)", "#f28b82")
            return {"success": False, "error": "TIMEOUT", "message": "서버 응답 시간이 초과되었습니다."}
        except requests.exceptions.RequestException as e:
            logger.error(f"Web API network exception: {e}")
            notify("📡 네트워크 연결 오류 발생", "#f28b82")
            return {"success": False, "error": "NETWORK_ERROR", "message": f"네트워크 통신 오류: {e}"}
