"""
Keeps one process per widget: a newly started widget ends its previous instance.

Uses the Win32 API directly. Running taskkill through os.system opened a console
window for a moment on every start, since pythonw has no console of its own.
"""

import ctypes
import os
from ctypes import wintypes

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
EPOCH_DIFF_SEC = 11644473600  # FILETIME counts from 1601, Unix time from 1970

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4


def _created_at(handle) -> float:
    created, *rest = (wintypes.FILETIME() for _ in range(4))
    if not kernel32.GetProcessTimes(handle, created, *rest):
        raise ctypes.WinError(ctypes.get_last_error())
    return ((created.dwHighDateTime << 32) | created.dwLowDateTime) / 1e7 - EPOCH_DIFF_SEC


def _end_previous(pid: int, recorded_at: float) -> None:
    handle = kernel32.OpenProcess(
        PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, pid)
    if not handle:
        return  # already gone
    try:
        # Windows reuses PIDs (e.g. after a reboot). The widget existed before it wrote
        # its PID file; a process created later is an unrelated program.
        if _created_at(handle) <= recorded_at:
            kernel32.TerminateProcess(handle, 0)
            kernel32.WaitForSingleObject(handle, 2000)
    finally:
        kernel32.CloseHandle(handle)


def ensure(pid_file: str) -> None:
    try:
        with open(pid_file, "r", encoding="utf-8") as f:
            old_pid = int(f.read().strip())
        if old_pid and old_pid != os.getpid():
            _end_previous(old_pid, os.path.getmtime(pid_file))
    except (OSError, ValueError):
        pass
    try:
        with open(pid_file, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except OSError:
        pass
