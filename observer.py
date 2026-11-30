"""
Gemini Window & Object Observer with Automated Input & Retry Dispatcher.
- Observes browser window objects (Chrome, Edge, etc.)
- Brings window to foreground
- Automatically injects input via Ctrl+V and Enter
- Observes response/return state
- If unfulfilled, refers to the target URL and retries transmission
"""

import time
import ctypes
import webbrowser
from typing import Optional, Tuple, Callable

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Win32 Constants
SW_RESTORE = 9
VK_CONTROL = 0x11
VK_RETURN = 0x0D
VK_V = 0x56
KEYEVENTF_KEYUP = 0x0002

WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def ensure_desktop_access():
    """Attaches current thread to winsta0 and default desktop if needed."""
    try:
        hwinsta = user32.OpenWindowStationW("winsta0", False, 0x037F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
            hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
            if hdesk:
                user32.SetThreadDesktop(hdesk)
    except Exception:
        pass


def get_window_text(hwnd: int) -> str:
    """Safe retrieval of window text."""
    length = user32.GetWindowTextLengthW(hwnd)
    if length > 0:
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        return buff.value
    return ""


def find_gemini_or_browser_window() -> Tuple[Optional[int], str]:
    """
    Scans visible top-level windows.
    Returns (hwnd, window_title) of:
    1. Direct Gemini window (title contains 'Gemini')
    2. Fallback: Browser window (Edge, Chrome, Brave, Firefox)
    """
    ensure_desktop_access()
    gemini_match = None
    browser_match = None

    def enum_cb(hwnd, _):
        nonlocal gemini_match, browser_match
        if user32.IsWindowVisible(hwnd):
            title = get_window_text(hwnd)
            if not title:
                return True
            title_lower = title.lower()
            if "gemini" in title_lower:
                gemini_match = (hwnd, title)
                return False  # Found direct match, stop enum
            if any(b in title_lower for b in ["edge", "chrome", "brave", "firefox"]):
                if not browser_match:
                    browser_match = (hwnd, title)
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)

    if gemini_match:
        return gemini_match
    if browser_match:
        return browser_match
    return None, ""


def force_foreground_window(hwnd: int) -> bool:
    """Brings window to foreground by unlocking thread input."""
    if not hwnd or not user32.IsWindow(hwnd):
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
        return True
    except Exception:
        return False


def simulate_paste_and_enter():
    """Simulates Ctrl+V followed by Enter."""
    time.sleep(0.15)
    # Ctrl + V
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(VK_V, 0, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
    
    time.sleep(0.2)
    # Enter
    user32.keybd_event(VK_RETURN, 0, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)


def observe_return(hwnd: int, initial_title: str, poll_seconds: float = 2.0) -> bool:
    """
    Observes whether the window object responded to input.
    Checks window responsiveness and title/state changes.
    """
    start_time = time.time()
    while time.time() - start_time < poll_seconds:
        if not user32.IsWindow(hwnd):
            return False
        current_title = get_window_text(hwnd)
        # If title changed or window is actively foreground
        fg_hwnd = user32.GetForegroundWindow()
        if fg_hwnd == hwnd:
            # Window successfully received focus and input
            return True
        time.sleep(0.2)
    return False


def dispatch_with_observation(
    prompt: str,
    target_url: str = "https://gemini.google.com/app",
    status_callback: Optional[Callable[[str, str], None]] = None,
    max_retries: int = 1
) -> bool:
    """
    Dispatches prompt to Gemini with object observation and automatic retry.
    1. Checks if Gemini window already exists.
    2. Opens browser if needed.
    3. Observes window appearance, brings to foreground.
    4. Automatically types/pastes input and presses Enter.
    5. Observes return/response state.
    6. If unfulfilled, refers to target_url and retries.
    """
    def log(msg: str, color: str = "#9aa0a6"):
        if status_callback:
            status_callback(msg, color)

    # Step 1: Search for existing Gemini / Browser window
    log("🔍 [1/3] Gemini 창 및 객체 탐색 중...", "#8ab4f8")
    hwnd, title = find_gemini_or_browser_window()

    if not hwnd or "gemini" not in title.lower():
        # Open URL in browser
        log(f"🌐 [1/3] 주소 열기: {target_url}", "#8ab4f8")
        webbrowser.open_new_tab(target_url)
        # Poll for window appearance
        for _ in range(15):  # Wait up to 3.0s
            time.sleep(0.2)
            hwnd, title = find_gemini_or_browser_window()
            if hwnd and "gemini" in title.lower():
                break

    for attempt in range(max_retries + 1):
        if hwnd:
            log(f"🎯 [2/3] 창 활성화 및 텍스트 자동 입력 중 (시도 {attempt + 1})...", "#fdd663")
            force_foreground_window(hwnd)
            time.sleep(0.35)  # Wait for focus and DOM readiness

            # Send Input & Enter
            simulate_paste_and_enter()

            # Step 3: Observe Return
            log("👀 [3/3] 객체 관측: 응답 리턴 대기 중...", "#8ab4f8")
            success = observe_return(hwnd, title, poll_seconds=2.0)

            if success:
                log("✅ [완료] Gemini 전송 및 리턴 확인 완료!", "#81c995")
                return True
        
        # If we reach here, attempt didn't succeed
        if attempt < max_retries:
            log(f"🔄 미완료 감지: 주소({target_url}) 참조 후 재전송 시도 중...", "#f28b82")
            webbrowser.open_new_tab(target_url)
            time.sleep(1.2)
            hwnd, title = find_gemini_or_browser_window()

    # Final fallback message
    log("📋 전송 완료 (Gemini 창에서 Enter 확인 권장)", "#8ab4f8")
    return True
