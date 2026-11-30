"""
Chrome DevTools Protocol (CDP) Client for Gemini Widget.
- Connects to Edge/Chrome on --remote-debugging-port=9222 (launches with dedicated profile if not running).
- Observes real DOM elements (rich-textarea / contenteditable textbox).
- Directly injects prompt text, clicks Send / dispatches Enter, and verifies DOM submission.
"""

import json
import os
import subprocess
import time
from typing import Optional, Callable
import requests
import websocket
import logger

CDP_PORT = 9222
CDP_PROFILE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cdp_profile")

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def _find_browser_exe() -> Optional[str]:
    for path in BROWSER_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def is_cdp_available(port: int = CDP_PORT) -> bool:
    try:
        r = requests.get(f"http://127.0.0.1:{port}/json/version", timeout=0.8)
        return r.status_code == 200
    except Exception:
        return False


def ensure_cdp_browser(target_url: str = "https://gemini.google.com/app", port: int = CDP_PORT) -> bool:
    """Ensures a browser with remote debugging port is running."""
    if is_cdp_available(port):
        return True

    exe = _find_browser_exe()
    if not exe:
        logger.error("No Edge or Chrome executable found for CDP launch")
        return False

    os.makedirs(CDP_PROFILE_DIR, exist_ok=True)
    cmd = [
        exe,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={CDP_PROFILE_DIR}",
        "--no-first-run",
        target_url,
    ]
    logger.info(f"Launching CDP browser: {exe} on port {port}")
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for _ in range(20):
        time.sleep(0.3)
        if is_cdp_available(port):
            logger.info("CDP browser is ready")
            return True

    logger.error("Timed out waiting for CDP browser to start")
    return False


def find_or_open_gemini_tab(target_url: str = "https://gemini.google.com/app", port: int = CDP_PORT) -> Optional[str]:
    """Returns webSocketDebuggerUrl for a matching tab, or opens a new one."""
    try:
        tabs = requests.get(f"http://127.0.0.1:{port}/json", timeout=2.0).json()
        for tab in tabs:
            if tab.get("type") == "page" and "gemini.google.com" in tab.get("url", ""):
                return tab.get("webSocketDebuggerUrl")

        # Open new tab if not found
        new_tab = requests.put(f"http://127.0.0.1:{port}/json/new?{target_url}", timeout=3.0).json()
        return new_tab.get("webSocketDebuggerUrl")
    except Exception as e:
        logger.error(f"CDP tab lookup/open failed: {e}")
        return None


def _cdp_eval(ws, msg_id: int, expression: str):
    payload = {
        "id": msg_id,
        "method": "Runtime.evaluate",
        "params": {
            "expression": expression,
            "returnByValue": True,
        },
    }
    ws.send(json.dumps(payload))
    while True:
        raw = ws.recv()
        data = json.loads(raw)
        if data.get("id") == msg_id:
            return data.get("result", {}).get("result", {}).get("value")


def dispatch_via_cdp(
    prompt: str,
    target_url: str = "https://gemini.google.com/app",
    status_cb: Optional[Callable[[str, str], None]] = None,
    port: int = CDP_PORT,
) -> bool:
    """
    Connects via CDP, waits for Gemini DOM input box, injects prompt,
    clicks Send (or dispatches Enter), and verifies DOM cleared/submitted.
    """
    def notify(msg: str, color: str = "#8ab4f8"):
        logger.info(f"[CDP] {msg}")
        if status_cb:
            status_cb(msg, color)

    notify("🌐 [1/3] CDP 브라우저 연결 중...", "#8ab4f8")
    if not ensure_cdp_browser(target_url, port):
        return False

    ws_url = find_or_open_gemini_tab(target_url, port)
    if not ws_url:
        return False

    ws = None
    try:
        ws = websocket.create_connection(ws_url, timeout=10)
        msg_id = 1

        # 1. Wait for Gemini prompt input DOM element
        notify("⏳ [2/3] Gemini 입력창 DOM 대기 중...", "#fdd663")
        find_js = """
        (() => {
            const el = document.querySelector('rich-textarea div[contenteditable="true"], div[contenteditable="true"][role="textbox"], textarea');
            return Boolean(el);
        })()
        """
        found = False
        for _ in range(25):  # up to ~7.5s
            if _cdp_eval(ws, msg_id, find_js):
                found = True
                break
            msg_id += 1
            time.sleep(0.3)

        if not found:
            logger.warn("CDP could not find Gemini input DOM element")
            return False

        # 2. Focus and inject text into DOM
        notify("✍️ [2/3] DOM 입력창에 텍스트 주입 중...", "#8ab4f8")
        escaped_prompt = json.dumps(prompt)
        inject_js = f"""
        (() => {{
            const el = document.querySelector('rich-textarea div[contenteditable="true"], div[contenteditable="true"][role="textbox"], textarea');
            if (!el) return false;
            el.focus();
            if (el.tagName === 'TEXTAREA') {{
                el.value = {escaped_prompt};
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            }} else {{
                el.innerText = {escaped_prompt};
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            }}
            return el.innerText.trim().length > 0 || (el.value && el.value.trim().length > 0);
        }})()
        """
        msg_id += 1
        if not _cdp_eval(ws, msg_id, inject_js):
            logger.warn("CDP text injection returned False")
            return False

        time.sleep(0.2)

        # 3. Click Send button or dispatch Enter
        notify("👀 [3/3] 전송 및 DOM 리턴 관측 중...", "#8ab4f8")
        send_js = """
        (() => {
            const btn = document.querySelector('button[aria-label*="보내기"], button[aria-label*="Send"], button.send-button');
            if (btn && !btn.disabled) {
                btn.click();
                return 'CLICKED';
            }
            const el = document.querySelector('rich-textarea div[contenteditable="true"], div[contenteditable="true"][role="textbox"], textarea');
            if (el) {
                el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }));
                return 'ENTER';
            }
            return 'NONE';
        })()
        """
        msg_id += 1
        send_res = _cdp_eval(ws, msg_id, send_js)
        logger.debug(f"CDP send action: {send_res}")

        # 4. Verify input cleared (real DOM submission check)
        verify_js = """
        (() => {
            const el = document.querySelector('rich-textarea div[contenteditable="true"], div[contenteditable="true"][role="textbox"], textarea');
            if (!el) return true;
            const txt = (el.tagName === 'TEXTAREA' ? el.value : el.innerText) || '';
            return txt.trim().length === 0;
        })()
        """
        for _ in range(10):
            time.sleep(0.3)
            msg_id += 1
            if _cdp_eval(ws, msg_id, verify_js):
                notify("✅ [완료] CDP DOM 전송 및 입력창 비움 확인!", "#81c995")
                return True

        logger.warn("CDP input did not clear after send")
        return False
    except Exception as e:
        logger.error(f"CDP dispatch error: {e}")
        return False
    finally:
        if ws:
            try:
                ws.close()
            except Exception:
                pass
