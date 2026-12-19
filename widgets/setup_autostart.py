"""
Windows Auto-Start Registration Helper.
Registers or unregisters the staggered widget launcher (launch_widgets.py) in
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


LAUNCHER_ENTRY_NAME = "GeminiWidgetLauncher"
LAUNCHER_SCRIPT = "launch_widgets.py"
LEGACY_WIDGET_ENTRIES = (
    "GeminiQuickWidget",
    "GeminiPhotoWidget",
    "GeminiEarthWidget",
)


def enable_autostart() -> list[str]:
    pw = _pythonw_exe()
    launcher_path = os.path.join(BASE_DIR, LAUNCHER_SCRIPT)
    command = f'"{pw}" "{launcher_path}"'
    added = []
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE
    ) as key:
        try:
            existing, _ = winreg.QueryValueEx(key, LAUNCHER_ENTRY_NAME)
            if existing != command:
                winreg.SetValueEx(key, LAUNCHER_ENTRY_NAME, 0, winreg.REG_SZ, command)
                added.append(LAUNCHER_ENTRY_NAME)
        except FileNotFoundError:
            winreg.SetValueEx(key, LAUNCHER_ENTRY_NAME, 0, winreg.REG_SZ, command)
            added.append(LAUNCHER_ENTRY_NAME)
        for legacy_name in LEGACY_WIDGET_ENTRIES:
            try:
                winreg.DeleteValue(key, legacy_name)
            except FileNotFoundError:
                pass
    return added


def disable_autostart() -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
        for name in (LAUNCHER_ENTRY_NAME, *LEGACY_WIDGET_ENTRIES):
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    added = enable_autostart()
    if added:
        print(f"Auto-start added: {', '.join(added)}")
    else:
        print("Widget launcher is already registered in auto-start.")
