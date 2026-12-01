"""
Windows Auto-Start Registration Helper.
Registers or unregisters Gemini Widget, Photo Widget, and Earth Widget in
HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run.
"""

import os
import sys
import winreg

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _pythonw_exe() -> str:
    exe_dir = os.path.dirname(sys.executable)
    pw = os.path.join(exe_dir, "pythonw.exe")
    return pw if os.path.exists(pw) else sys.executable


WIDGET_ENTRIES = {
    "GeminiQuickWidget": "widget.py",
    "GeminiPhotoWidget": "photo_widget.py",
    "GeminiEarthWidget": "earth_widget.py",
}


def enable_autostart() -> list[str]:
    pw = _pythonw_exe()
    added = []
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
    ) as key:
        for name, script in WIDGET_ENTRIES.items():
            try:
                winreg.QueryValueEx(key, name)
                continue  # 이미 등록된 항목은 건드리지 않음
            except FileNotFoundError:
                winreg.SetValueEx(
                    key, name, 0, winreg.REG_SZ,
                    f'"{pw}" "{os.path.join(BASE_DIR, script)}"'
                )
                added.append(name)
    return added


def disable_autostart() -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        for name in WIDGET_ENTRIES:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    added = enable_autostart()
    if added:
        print(f"Auto-start added: {', '.join(added)}")
    else:
        print("All widgets are already registered in auto-start.")
