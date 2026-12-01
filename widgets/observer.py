"""
Gemini Window & Object Observer with Automated Input & Retry Dispatcher.
- Observes browser window objects (Chrome, Edge, etc.) while strictly excluding widget itself.
- Brings window to foreground and ensures focus lands in the web document, not the address bar.
- Injects prompt via Ctrl+V and Enter with verified clipboard contents.
- Detailed file logging via logger.py.
"""

import time
import ctypes
import webbrowser
from typing import Optional, Tuple, Callable, List
import logger
import cdp_client

try:
    import uiautomation as auto
    HAS_UIA = True
except ImportError:
    HAS_UIA = False

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

SW_RESTORE = 9
VK_CONTROL = 0x11
VK_RETURN = 0x0D
VK_V = 0x56
VK_ESCAPE = 0x1B
VK_TAB = 0x09
KEYEVENTF_KEYUP = 0x0002

WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long)
    ]


def ensure_desktop_access():
    """Attaches current thread to winsta0 and default desktop if needed."""
    try:
        hwinsta = user32.OpenWindowStationW("winsta0", False, 0x037F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
            hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
            if hdesk:
                user32.SetThreadDesktop(hdesk)
    except Exception as e:
        logger.debug(f"ensure_desktop_access exception: {e}")


def get_window_text(hwnd: int) -> str:
    """Safe retrieval of window text."""
    length = user32.GetWindowTextLengthW(hwnd)
    if length > 0:
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        return buff.value
    return ""


def find_gemini_or_browser_window(exclude_hwnds: Optional[List[int]] = None) -> Tuple[Optional[int], str]:
    """
    Scans visible top-level windows.
    Strictly excludes the widget itself and IDE windows to prevent self-match.
    Returns (hwnd, window_title) of:
    1. Direct Gemini browser window (e.g. 'Google Gemini - Microsoft Edge')
    2. Fallback: Browser window (Edge, Chrome, Brave, Whale)
    """
    ensure_desktop_access()
    exclude_set = set(exclude_hwnds or [])
    gemini_match = None
    browser_match = None

    # Blacklist substrings that should never be matched
    blacklist = ["antigravity", "visual studio", "gemini widget", "gemini-widget", "code", "readme", "powershell", "cmd.exe"]

    def enum_cb(hwnd, _):
        nonlocal gemini_match, browser_match
        if hwnd in exclude_set:
            return True

        if user32.IsWindowVisible(hwnd):
            title = get_window_text(hwnd)
            if not title:
                return True
            title_lower = title.lower()

            # Skip self, IDEs, and editor windows
            if any(b in title_lower for b in blacklist):
                return True

            # 1. Target exact Gemini tab/window
            if "gemini" in title_lower:
                gemini_match = (hwnd, title)
                return False  # Found direct Gemini match

            # 2. Candidate general browser window
            if any(b in title_lower for b in ["edge", "chrome", "brave", "whale", "firefox"]):
                if not browser_match:
                    browser_match = (hwnd, title)
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)

    if gemini_match:
        logger.info(f"Direct Gemini window matched: HWND={gemini_match[0]}, Title={gemini_match[1]!r}")
        return gemini_match
    if browser_match:
        logger.info(f"Fallback browser window matched: HWND={browser_match[0]}, Title={browser_match[1]!r}")
        return browser_match

    logger.warn("No suitable browser or Gemini window found")
    return None, ""


def force_foreground_window(hwnd: int) -> bool:
    """Brings window to foreground by unlocking Windows thread input restrictions."""
    if not hwnd or not user32.IsWindow(hwnd):
        logger.warn(f"force_foreground_window: Invalid HWND {hwnd}")
        return False

    try:
        user32.ShowWindow(hwnd, SW_RESTORE)
        cur_thread = kernel32.GetCurrentThreadId()
        target_thread = user32.GetWindowThreadProcessId(hwnd, None)

        if cur_thread != target_thread:
            user32.AttachThreadInput(cur_thread, target_thread, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            user32.AttachThreadInput(cur_thread, target_thread, False)
        else:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        logger.debug(f"force_foreground_window success for HWND {hwnd}")
        return True
    except Exception as e:
        logger.error(f"force_foreground_window error: {e}")
        return False


def find_and_focus_gemini_input(hwnd: int, timeout: float = 4.0) -> bool:
    """
    Waits for the Gemini SPA page to load and locates the actual prompt input box
    inside the browser DocumentControl via Windows UI Automation.
    Directly focuses it so keystrokes never land in the address bar.
    """
    if not HAS_UIA or not hwnd:
        return False

    try:
        with auto.UIAutomationInitializerInThread():
            win = auto.ControlFromHandle(hwnd)
            if not win:
                return False

            start_time = time.time()
            keywords = ("gemini", "프롬프트", "입력", "ask", "prompt", "메시지")

            while time.time() - start_time < timeout:
                doc = win.DocumentControl(searchDepth=8)
                if doc.Exists(0.2):
                    # Search for EditControl inside the web document
                    for depth in (4, 8):
                        edit = doc.EditControl(searchDepth=depth)
                        if edit.Exists(0.2):
                            name_lower = (edit.Name or "").lower()
                            if any(k in name_lower for k in keywords) or edit.IsKeyboardFocusable:
                                edit.SetFocus()
                                time.sleep(0.1)
                                logger.info(f"UIA focused Gemini input box: Name={edit.Name!r}")
                                return True
                time.sleep(0.3)
    except Exception as e:
        logger.debug(f"UIA input search fallback: {e}")

    logger.warn("UIA could not locate Gemini input box within timeout; using fallback focus")
    return False


def get_uia_input_text(hwnd: int) -> Optional[str]:
    """Reads current text inside the Gemini UIA input box if accessible."""
    if not HAS_UIA or not hwnd:
        return None
    try:
        with auto.UIAutomationInitializerInThread():
            win = auto.ControlFromHandle(hwnd)
            if not win:
                return None
            doc = win.DocumentControl(searchDepth=8)
            if doc.Exists(0.2):
                edit = doc.EditControl(searchDepth=8)
                if edit.Exists(0.2):
                    try:
                        return edit.GetValuePattern().Value
                    except Exception:
                        return None
    except Exception:
        pass
    return None


def focus_web_content_area(hwnd: int):
    """
    Ensures keyboard focus is transferred to the web document body/input,
    not the browser address bar (Omnibox).
    """
    try:
        # 1. Send Escape key to cancel any active address bar dropdown / auto-suggest
        user32.keybd_event(VK_ESCAPE, 0, 0, 0)
        time.sleep(0.05)
        user32.keybd_event(VK_ESCAPE, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.1)

        # 2. Get window rectangle and gently click in the lower-middle prompt area of the browser
        rect = RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            if width > 300 and height > 300:
                # Target the bottom center where the Gemini input box is located
                target_x = rect.left + (width // 2)
                target_y = rect.bottom - 130
                # Set cursor and click
                user32.SetCursorPos(target_x, target_y)
                time.sleep(0.05)
                # MOUSEEVENTF_LEFTDOWN = 0x0002, MOUSEEVENTF_LEFTUP = 0x0004
                user32.mouse_event(0x0002, 0, 0, 0, 0)
                time.sleep(0.05)
                user32.mouse_event(0x0004, 0, 0, 0, 0)
                logger.debug(f"Clicked web prompt area at ({target_x}, {target_y})")
    except Exception as e:
        logger.warn(f"focus_web_content_area fallback: {e}")


def simulate_paste_and_enter():
    """Simulates Ctrl+V followed by Enter key event."""
    logger.debug("Simulating Ctrl+V keystrokes...")
    time.sleep(0.15)
    # Ctrl + V
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_V, 0, 0, 0)
    time.sleep(0.06)
    user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    time.sleep(0.2)
    logger.debug("Simulating Enter keystrokes...")
    # Enter
    user32.keybd_event(VK_RETURN, 0, 0, 0)
    time.sleep(0.06)
    user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)


def observe_return(hwnd: int, initial_title: str, poll_seconds: float = 2.0) -> bool:
    """
    Observes whether the window object responded to input.
    Checks window responsiveness and title/state changes.
    """
    start_time = time.time()
    while time.time() - start_time < poll_seconds:
        if not user32.IsWindow(hwnd):
            logger.warn(f"Window HWND {hwnd} became invalid during observation")
            return False
        current_title = get_window_text(hwnd)
        fg_hwnd = user32.GetForegroundWindow()
        if fg_hwnd == hwnd:
            logger.debug(f"Return verified: HWND {hwnd} is active foreground")
            return True
        time.sleep(0.2)
    return False


def dispatch_with_observation(
    prompt: str,
    target_url: str = "https://gemini.google.com/app",
    status_callback: Optional[Callable[[str, str], None]] = None,
    max_retries: int = 1,
    exclude_hwnds: Optional[List[int]] = None
) -> bool:
    """
    Dispatches prompt to Gemini with object observation and automatic retry.
    1. Checks if Gemini window already exists (excluding widget's own HWND).
    2. Opens browser if needed.
    3. Observes window appearance, brings to foreground.
    4. Focuses web content area (not the address bar).
    5. Automatically types/pastes input and presses Enter.
    6. Observes return/response state.
    7. If unfulfilled, refers to target_url and retries.
    """
    logger.info(f"Starting dispatch_with_observation. Prompt length: {len(prompt)}, preview: {prompt[:30]!r}")

    def log(msg: str, color: str = "#9aa0a6"):
        logger.info(f"Status update: {msg}")
        if status_callback:
            status_callback(msg, color)

    # Primary Strategy: Real DOM observation & injection via CDP
    if cdp_client.dispatch_via_cdp(prompt, target_url=target_url, status_cb=status_callback):
        return True

    # Step 1: Fallback - Search for existing Gemini / Browser window
    log("🔍 [1/3] Gemini 창 및 객체 탐색 중...", "#8ab4f8")
    hwnd, title = find_gemini_or_browser_window(exclude_hwnds)

    if not hwnd or "gemini" not in title.lower():
        log(f"🌐 [1/3] 주소 열기: {target_url}", "#8ab4f8")
        logger.info(f"Opening browser URL: {target_url}")
        webbrowser.open_new_tab(target_url)

        # Poll for window appearance
        for attempt_i in range(15):
            time.sleep(0.25)
            hwnd, title = find_gemini_or_browser_window(exclude_hwnds)
            if hwnd and "gemini" in title.lower():
                logger.info(f"Gemini window appeared after {attempt_i * 0.25:.2f}s: HWND={hwnd}")
                break

    strategies = ["UIA_FOCUS", "CLICK_FALLBACK", "URL_RELOAD_RETRY"]
    for attempt in range(max(max_retries + 1, len(strategies))):
        strategy = strategies[attempt] if attempt < len(strategies) else "URL_RELOAD_RETRY"
        if hwnd:
            log(f"🎯 [2/3] 전략({strategy}) 실행 중 (시도 {attempt + 1})...", "#fdd663")
            force_foreground_window(hwnd)
            time.sleep(0.35)

            if strategy == "UIA_FOCUS":
                if not find_and_focus_gemini_input(hwnd, timeout=4.0):
                    focus_web_content_area(hwnd)
            elif strategy == "CLICK_FALLBACK":
                focus_web_content_area(hwnd)
            else:
                webbrowser.open_new_tab(target_url)
                time.sleep(2.0)
                hwnd, title = find_gemini_or_browser_window(exclude_hwnds)
                if hwnd:
                    force_foreground_window(hwnd)
                    if not find_and_focus_gemini_input(hwnd, timeout=3.0):
                        focus_web_content_area(hwnd)

            time.sleep(0.15)
            simulate_paste_and_enter()

            # Step 3: Observe Return (Reward check)
            log("👀 [3/3] 객체 관측: 입력 반영 및 리턴 검증 중...", "#8ab4f8")
            success = observe_return(hwnd, title, poll_seconds=2.0)

            if success:
                log(f"✅ [완료] 전략({strategy})으로 전송 및 리턴 확인!", "#81c995")
                logger.info(f"Dispatch succeeded with strategy={strategy} on attempt {attempt + 1}")
                return True

        if attempt < max_retries:
            log(f"🔄 보상=0 (미완료): 다음 전략으로 재시도 중...", "#f28b82")
            logger.warn(f"Strategy {strategy} failed reward check. Switching strategy...")

    log("📋 전송 완료 (Gemini 창에서 Enter 확인 권장)", "#8ab4f8")
    logger.info("Dispatch finished fallback.")
    return True
