"""
Single per-user data folder for all widgets' settings and PID files.

Settings used to live next to the scripts, so every checkout (e.g. the desktop
folder used by Windows auto-start and a development worktree started via
run_*.bat) kept its own position/size/design and each restart "moved" the
widget. Everything now lives in %APPDATA%\\GeminiWidget regardless of which
folder the widget is started from.

GEMINI_WIDGET_DATA_DIR overrides the location (tests point it at a temp dir so
they never touch the real settings).
"""

import os
import shutil

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def data_dir() -> str:
    override = os.environ.get("GEMINI_WIDGET_DATA_DIR")
    if override:
        path = override
    else:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(base, "GeminiWidget")
    os.makedirs(path, exist_ok=True)
    return path


def data_file(name: str, migrate: bool = True) -> str:
    """Path of `name` in the shared data folder. On first use, an existing legacy
    copy next to the scripts is copied over so saved state isn't lost."""
    path = os.path.join(data_dir(), name)
    if migrate and not os.path.exists(path):
        legacy = os.path.join(APP_DIR, name)
        if os.path.isfile(legacy):
            try:
                shutil.copy2(legacy, path)
            except OSError:
                pass
    return path
