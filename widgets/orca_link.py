"""
Reads Orca's workspace board over one connection that stays open.

`orca worktree ps` starts a whole program for every read (about a second of CPU). This asks the running app
directly, the way that program does: one JSON line per request over Orca's local named pipe. That protocol is
internal to Orca and may change with an update, so it is used for reading only, and BoardReader falls back to
the `orca` command whenever it fails.

Not thread-safe: use a reader from one thread. The access token stays in memory and is never logged.
"""

import ctypes
import json
import msvcrt
import os
import time
import uuid
from ctypes import wintypes
from typing import Callable, List, Optional

import logger

RUNTIME_FILE = os.path.expandvars(r"%APPDATA%\orca\orca-runtime.json")
TIMEOUT_SEC = 5.0

kernel32 = ctypes.WinDLL("kernel32")
kernel32.PeekNamedPipe.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                   ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
kernel32.GetNamedPipeServerProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]


class LinkError(Exception):
    """The board could not be read this way."""


class LinkLost(LinkError):
    """The connection is gone, e.g. Orca closed it after a minute without requests, or was restarted."""


class LinkUnusable(LinkError):
    """Orca answers differently than expected, so trying again is pointless."""


def _selector(worktree_id: str) -> str:
    """The name the `orca` command uses for a card."""
    return worktree_id if worktree_id.startswith("folder:") else f"id:{worktree_id}"


class BoardLink:
    def __init__(self, runtime_file: str = RUNTIME_FILE, timeout: float = TIMEOUT_SEC):
        self._runtime_file, self._timeout = runtime_file, timeout
        self._pipe = None
        self._handle = 0
        self._token = ""
        self._unread = b""

    def worktrees(self) -> List[dict]:
        """Rows of the board, as `orca worktree ps` lists them. Connects when needed."""
        reused = self._pipe is not None
        try:
            try:
                return self._read_board()
            except LinkLost:
                if not reused:
                    raise
                self.close()                              # closed while it was idle: connect again, once
                return self._read_board()
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        pipe, self._pipe, self._token, self._unread = self._pipe, None, "", b""
        if pipe:
            try:
                pipe.close()
            except OSError:
                pass

    def _read_board(self) -> List[dict]:
        if self._pipe is None:
            self._connect()
        result = self._call("worktree.ps", {"limit": 1000})
        rows = result.get("worktrees") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("worktreeId") for r in rows):
            raise LinkUnusable("unexpected board format")
        # The command adds each card's address itself; without it the same card would get two different keys.
        return [{**row, "address": {"worktree": _selector(row["worktreeId"])}} for row in rows]

    def _connect(self) -> None:
        try:
            with open(self._runtime_file, encoding="utf-8") as f:
                runtime = json.load(f)
            endpoint = next(t["endpoint"] for t in runtime["transports"] if t["kind"] == "named-pipe")
            token, pid = runtime["authToken"], runtime["pid"]
        except (OSError, ValueError, KeyError, TypeError, StopIteration) as e:
            raise LinkError(f"no connection details ({type(e).__name__})") from None
        try:
            self._pipe = open(endpoint, "r+b", buffering=0)
        except OSError as e:
            raise LinkError(f"cannot connect: {e.strerror}") from None
        self._handle = msvcrt.get_osfhandle(self._pipe.fileno())
        owner = wintypes.ULONG()
        # another program could be listening under this name: the token goes to Orca only
        if not kernel32.GetNamedPipeServerProcessId(self._handle, ctypes.byref(owner)) or owner.value != pid:
            raise LinkError("the pipe does not belong to Orca")
        self._token = token

    def _call(self, method: str, params: dict):
        request_id = str(uuid.uuid4())
        message = json.dumps({"id": request_id, "authToken": self._token, "method": method, "params": params})
        try:
            self._pipe.write(message.encode("utf-8") + b"\n")
        except OSError:
            raise LinkLost("connection lost") from None
        deadline = time.monotonic() + self._timeout
        while True:
            try:
                reply = json.loads(self._line(deadline))
            except ValueError:
                raise LinkUnusable("unreadable answer") from None
            if not isinstance(reply, dict):
                raise LinkUnusable("unreadable answer")
            if "_keepalive" in reply:
                continue
            if reply.get("id") != request_id:
                raise LinkUnusable("answer to another request")
            if reply.get("ok") is not True:
                error = reply.get("error")
                raise LinkError(f"refused: {error.get('code') if isinstance(error, dict) else 'unknown'}")
            return reply.get("result")

    def _line(self, deadline: float) -> bytes:
        """Next line, without ever blocking longer than the deadline (a plain read has no time limit)."""
        while b"\n" not in self._unread:
            waiting = wintypes.DWORD()
            if not kernel32.PeekNamedPipe(self._handle, None, 0, None, ctypes.byref(waiting), None):
                raise LinkLost("connection lost")
            if waiting.value:
                try:
                    self._unread += self._pipe.read(waiting.value)
                except OSError:
                    raise LinkLost("connection lost") from None
            elif time.monotonic() > deadline:
                raise LinkError("no answer in time")
            else:
                time.sleep(0.005)
        line, self._unread = self._unread.split(b"\n", 1)
        return line


class BoardReader:
    """Reads the board over `link`, or with `command` when that doesn't work or there is no link."""

    def __init__(self, command: Callable[[], List[dict]], link: Optional[BoardLink] = None):
        self._command, self._link = command, link
        self._usable = link is not None
        self.live = False           # the last read used the connection: reading again soon costs next to nothing

    def rows(self) -> List[dict]:
        if self._usable:
            try:
                rows = self._link.worktrees()
                self.live = True
                return rows
            except LinkError as e:
                if self.live or isinstance(e, LinkUnusable):
                    logger.warn(f"Orca board connection failed, using the orca command: {e}")
                self.live = False
                self._usable = not isinstance(e, LinkUnusable)
        return self._command()
