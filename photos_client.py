"""
Google Photos Picker API & Local Folder Client.
- Authenticates via OAuth 2.0 (credentials.json) with photospicker.mediaitems.readonly scope.
- Creates a Picker session, opens the browser for user photo selection, and caches selected photos locally.
- Also supports loading images directly from any local/synced folder.
"""

import os
import time
import webbrowser
from datetime import datetime
from typing import List, Optional, Callable
import requests
import logger

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    HAS_GOOGLE_AUTH = True
except ImportError:
    HAS_GOOGLE_AUTH = False

SCOPES = ["https://www.googleapis.com/auth/photospicker.mediaitems.readonly"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_FILE = os.path.join(BASE_DIR, "photo_token.json")
CACHE_DIR = os.path.join(BASE_DIR, "photo_cache")

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")


def list_local_images(folder_path: str) -> List[str]:
    """Returns sorted list of image file paths in a local folder."""
    if not folder_path or not os.path.isdir(folder_path):
        return []
    files = []
    for name in sorted(os.listdir(folder_path)):
        if name.lower().endswith(IMAGE_EXTS):
            files.append(os.path.join(folder_path, name))
    return files


def parse_create_time(value: Optional[str]) -> Optional[float]:
    """Picker API createTime (RFC 3339, e.g. 2026-11-30T08:15:02.123Z) -> epoch seconds."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _stamp_capture_time(path: str, create_time: Optional[str]):
    """Downloaded Picker files carry no EXIF, so the capture time is stored as the
    file's modified time; frame captions read it via the mtime fallback."""
    ts = parse_create_time(create_time)
    if ts is None:
        return
    try:
        os.utime(path, (ts, ts))
    except OSError as e:
        logger.warn(f"Failed to set capture time on {path}: {e}")


def list_cached_images() -> List[str]:
    """Returns cached Google Photos images."""
    return list_local_images(CACHE_DIR)


class GooglePhotosPickerClient:
    def __init__(self):
        self.creds: Optional["Credentials"] = None

    def is_configured(self) -> bool:
        return HAS_GOOGLE_AUTH and os.path.exists(CREDENTIALS_FILE)

    def authenticate(self, force_select_account: bool = False) -> bool:
        """Runs OAuth 2.0 flow or refreshes existing token."""
        if not self.is_configured():
            logger.warn("credentials.json not found for Google Photos OAuth")
            return False

        if force_select_account and os.path.exists(TOKEN_FILE):
            try:
                os.remove(TOKEN_FILE)
            except Exception:
                pass
            self.creds = None

        if os.path.exists(TOKEN_FILE):
            try:
                self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
            except Exception:
                self.creds = None

        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                try:
                    self.creds.refresh(Request())
                except Exception:
                    self.creds = None

            if not self.creds:
                flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
                self.creds = flow.run_local_server(port=0, prompt="select_account")

            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                f.write(self.creds.to_json())

        return self.creds is not None and self.creds.valid

    def pick_and_download_photos(
        self,
        status_cb: Optional[Callable[[str], None]] = None,
        timeout_sec: int = 180
    ) -> List[str]:
        """
        Creates a Google Photos Picker session, opens pickerUri in browser,
        polls until user finishes selecting photos, and downloads them to photo_cache/.
        """
        def notify(msg: str):
            logger.info(f"[Photos] {msg}")
            if status_cb:
                status_cb(msg)

        if not self.authenticate():
            notify("credentials.json이 필요합니다")
            return []

        headers = {"Authorization": f"Bearer {self.creds.token}"}
        notify("Google Photos 피커 세션 생성 중...")

        resp = requests.post(
            "https://photospicker.googleapis.com/v1/sessions",
            headers=headers,
            json={},
            timeout=15
        )
        if resp.status_code != 200:
            logger.error(f"Picker session create failed: {resp.status_code} {resp.text}")
            notify(f"세션 생성 실패 ({resp.status_code})")
            return []

        session = resp.json()
        session_id = session["id"]
        picker_uri = session["pickerUri"]

        notify("브라우저에서 사진을 선택해주세요...")
        webbrowser.open_new_tab(picker_uri)

        # Poll until mediaItemsSet is True
        start = time.time()
        media_set = False
        while time.time() - start < timeout_sec:
            time.sleep(2.5)
            poll = requests.get(
                f"https://photospicker.googleapis.com/v1/sessions/{session_id}",
                headers=headers,
                timeout=10
            )
            if poll.status_code == 200 and poll.json().get("mediaItemsSet"):
                media_set = True
                break

        if not media_set:
            notify("사진 선택 시간 초과")
            return []

        # Fetch selected media items
        notify("선택한 사진 다운로드 중...")
        items_resp = requests.get(
            "https://photospicker.googleapis.com/v1/mediaItems",
            headers=headers,
            params={"sessionId": session_id, "pageSize": 100},
            timeout=15
        )
        if items_resp.status_code != 200:
            notify(f"목록 조회 실패 ({items_resp.status_code})")
            return []

        items = items_resp.json().get("mediaItems", [])
        os.makedirs(CACHE_DIR, exist_ok=True)
        for old_name in os.listdir(CACHE_DIR):
            old_path = os.path.join(CACHE_DIR, old_name)
            if os.path.isfile(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass
        saved_paths = []

        for idx, item in enumerate(items):
            base_url = item.get("mediaFile", {}).get("baseUrl")
            if not base_url:
                continue
            img_url = f"{base_url}=w640-h480"
            img_resp = requests.get(img_url, headers=headers, timeout=15)
            if img_resp.status_code == 200:
                out_path = os.path.join(CACHE_DIR, f"photo_{idx:03d}.jpg")
                with open(out_path, "wb") as f:
                    f.write(img_resp.content)
                _stamp_capture_time(out_path, item.get("createTime"))
                saved_paths.append(out_path)

        notify(f"{len(saved_paths)}장 로드 완료!")
        return saved_paths
