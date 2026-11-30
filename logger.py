"""
Thread-safe File & Console Logger for Gemini Widget.
Writes formatted logs to gemini_widget.log.
"""

import os
import sys
import threading
from datetime import datetime

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemini_widget.log")
_log_lock = threading.Lock()


def _write_log(level: str, message: str):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    log_line = f"[{timestamp}] [{level.upper()}] {message}\n"

    with _log_lock:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(log_line)
        except Exception:
            pass

    if sys.stdout:
        try:
            sys.stdout.write(log_line)
            sys.stdout.flush()
        except Exception:
            pass


def debug(msg: str):
    _write_log("DEBUG", msg)


def info(msg: str):
    _write_log("INFO", msg)


def warn(msg: str):
    _write_log("WARN", msg)


def error(msg: str):
    _write_log("ERROR", msg)
