"""
Windows Auto-Start Registration Helper.
Registers or unregisters Gemini Widget and Photo Widget in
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


def enable_autostart() -> None:
    pw = _pythonw_exe()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(
            key, "GeminiQuickWidget", 0, winreg.REG_SZ,
            f'"{pw}" "{os.path.join(BASE_DIR, "widget.py")}"'
        )
        winreg.SetValueEx(
            key, "GeminiPhotoWidget", 0, winreg.REG_SZ,
            f'"{pw}" "{os.path.join(BASE_DIR, "photo_widget.py")}"'
        )


def disable_autostart() -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        for name in ("GeminiQuickWidget", "GeminiPhotoWidget"):
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    enable_autostart()
    print("Auto-start enabled for GeminiQuickWidget and GeminiPhotoWidget.")
