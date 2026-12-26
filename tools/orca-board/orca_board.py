#!/usr/bin/env python3
"""
Orca's workspace board for the Googlebook widget (android/). Runs in the VM, where Orca runs.

    Android widget ── http://127.0.0.1:7010 ──> this ══ Orca's local socket (reading, opening) / `orca` command (changes)

The rules are those of widgets/orca_bridge.py and orca_link.py; look there for the reasons. What differs:
- Android reaches a port of the VM under its own 127.0.0.1, and so can every other app and web page there.
  Each request therefore needs the key of `orca_board.py pair`. Orca's own token never leaves the VM.
- Port 7000 (orca-web-bridge) is left alone: a request there starts Orca, or takes over its window.
- GET /board?seen=<rev> answers when the board differs from <rev>, or after WAIT_SEC. Orca is only asked
  while such a request is waiting, so nothing runs while nobody looks.
"""

import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

PORT = 7010
WAIT_SEC = 25
POLL_SEC = 2                    # while the open connection to Orca works,
SLOW_SEC = 60                   # otherwise each read starts the `orca` command
BROWSER_PORT = 7001             # where orca-web-bridge passes on the connections of Orca's browser window
FOLLOW_SEC = 10                 # how long a card that was opened may wait for a new browser window
CLOSED_SEC = 5                  # how often to look whether Orca was started: only reads a file
HOME = Path.home()
DATA = Path(os.environ.get("ORCA_BOARD_DATA") or HOME / ".local/share/orca-board")
RUNTIME_FILE = HOME / ".config/orca/orca-runtime.json"

TODO, FIRST_COLUMN, DONE = "todo", "in-progress", "completed"
COLUMNS = (TODO, FIRST_COLUMN, "in-review", DONE)
IN_USE = "card is in use"
WEB = re.compile(r"https?://[^/\s]", re.IGNORECASE)
APP = re.compile(r"android-app://[\w.]+", re.ASCII)
WHOLE_DISKS = ("/", "/mnt/shared")                     # Orca would have to watch all of it: keep only the address
CLOSED_CODES = {"runtime_unavailable", "runtime_timeout"}


class OrcaError(Exception):
    """Orca refused the request."""


class OrcaClosed(Exception):
    """Orca isn't running, or is still starting."""


class LinkError(Exception):
    """The board can't be read over the socket right now."""


# ------------------------------------------------------------------ reading and opening: Orca's socket
class Link:
    """One open connection, for `worktree.ps` and for what the `orca` command can't do."""

    def __init__(self, runtime_file=RUNTIME_FILE, timeout=5.0):
        self.runtime_file, self.timeout = Path(runtime_file), timeout
        self._socket = self._lines = None
        self._token = ""

    def runtime(self):
        """Connection details of the running Orca, or None."""
        try:
            runtime = json.loads(self.runtime_file.read_text("utf-8"))
            os.kill(runtime["pid"], 0)
            return runtime
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def close(self):
        for part in (self._lines, self._socket):
            if part:
                part.close()
        self._socket = self._lines = None
        self._token = ""

    def worktrees(self):
        reused = self._socket is not None
        try:
            return self._read()
        except (LinkError, OSError, ValueError) as e:
            self.close()
            if reused:                                    # Orca drops idle connections: connect again, once
                try:
                    return self._read()
                except (LinkError, OSError, ValueError) as again:
                    self.close()
                    e = again
            raise LinkError(type(e).__name__) from None   # never the text: it could hold the request

    def ask(self, method, **params):
        """Any other request. Never sent twice: it could start a second chat."""
        try:
            return self._ask(method, params)
        except (LinkError, OSError, ValueError) as e:
            self.close()
            raise LinkError(type(e).__name__) from None

    def projects(self):
        """The folders of all projects. `worktree.ps` has an option for more rows, so what it leaves out may still exist."""
        return {os.path.normpath(r["path"]) for r in self.ask("repo.list")["repos"]}

    def chats(self, worktree):
        """The chats that have a tab in a workspace. `worktree.ps` leaves out those in which nothing was said."""
        return [t["sessionId"] for t in self.ask("session.tabs.list", worktree=worktree).get("tabs") or []
                if t.get("type") == "agent-session" and t.get("sessionId")]

    def is_empty(self, chat):
        return self.ask("agent.read", id=chat, limit=1).get("entries") == []

    def start_chat(self, worktree):
        """Opens a chat that waits for its first message, and returns it."""
        started = self.ask("agent.launch", agent="claude", target={"kind": "existing", "worktree": worktree}, surface="chat")
        return (started.get("outcome") or {}).get("sessionId") or ""

    def end_chat(self, chat):
        self.ask("agentSession.close", sessionId=chat)

    def past_chats(self, worktree):
        """The chats of a workspace in which something was said, the latest first; also those whose tab was closed."""
        found = [(s.get("updatedAt") or "", (s.get("structuredSession") or {}).get("sessionId") or "")
                 for s in self.ask("aiVault.listSessions").get("sessions") or [] if s.get("messageCount") and not s.get("subagent")
                 and f"id:{(s.get('structuredSession') or {}).get('workspaceId')}" == worktree]
        return list(dict.fromkeys(chat for _, chat in sorted(found, reverse=True) if chat))

    def reveal(self, chat):
        """Gives a closed chat its tab back."""
        self.ask("agentSession.reveal", sessionId=chat)

    def show(self, worktree, chat=""):
        """
        Switches the browser window to a workspace and to one of its chats. `orca worktree activate` only reaches the
        window of the desktop app, which nobody sees here: Orca runs as a server for the browser.
        """
        self.ask("worktree.activate", worktree=worktree, navigation="clients")
        if chat:
            try:
                self.ask("session.tabs.activate", worktree=worktree, tabId=f"agent-session:{chat}", navigation="clients")
            except OrcaError as e:                        # closed in the meantime: the workspace is open all the same
                print(f"chat not shown: {e}", flush=True)

    def _read(self):
        try:
            rows = self._ask("worktree.ps", {"limit": 1000}).get("worktrees")
        except OrcaError:
            rows = None
        if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("worktreeId") for r in rows):
            raise LinkError("unexpected answer")
        return rows

    def _ask(self, method, params):
        if self._socket is None:
            self._connect()
        self._socket.sendall(json.dumps({"id": "board", "authToken": self._token, "method": method, "params": params}).encode() + b"\n")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            line = self._lines.readline()
            if not line:
                raise LinkError("closed")
            reply = json.loads(line)
            if "_keepalive" in reply:
                continue
            if reply.get("ok") is not True:
                raise OrcaError((reply.get("error") or {}).get("message") or "refused")
            return reply.get("result") or {}
        raise LinkError("no answer in time")

    def _connect(self):
        runtime = self.runtime()
        endpoint = next((t["endpoint"] for t in (runtime or {}).get("transports", []) if t.get("kind") == "unix"), None)
        if not endpoint:
            raise LinkError("no connection details")
        self._socket = socket.socket(socket.AF_UNIX)
        self._socket.settimeout(self.timeout)
        self._socket.connect(endpoint)
        # another program could be listening under this name: the token goes to Orca only
        pid = struct.unpack("3i", self._socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]
        if pid != runtime["pid"]:
            raise LinkError("the socket does not belong to Orca")
        self._lines = self._socket.makefile("rb")
        self._token = runtime["authToken"]


def browser_links(table="/proc/net/tcp"):
    """The open connections of Orca's browser window. A window that was loaded again has none of the old ones."""
    rows = (line.split() for line in Path(table).read_text().splitlines()[1:])
    return {r[1] for r in rows if int(r[2].split(":")[1], 16) == BROWSER_PORT and r[3] == "01"}


# ------------------------------------------------------------------ changes: the `orca` command
def run_cli(*args):
    """Runs `orca <args> --json` and returns its result."""
    exe = next((p for p in (HOME / ".local/bin/orca", HOME / ".config/orca/linux-orca-cli-shim/orca") if p.exists()),
               None) or shutil.which("orca")
    if not exe:
        raise OrcaError("orca command not found")
    # variables of an Orca terminal would point the command at that terminal
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ORCA_", "CLAUDE"))}
    try:
        done = subprocess.run([str(exe), *args, "--environment", "local", "--json"], capture_output=True, timeout=45,
                              stdin=subprocess.DEVNULL, env=env, cwd=HOME)
        reply = json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        raise OrcaClosed("no answer") from None
    except ValueError:
        raise OrcaError("unreadable answer") from None
    if reply.get("ok"):
        return reply.get("result") or {}
    error = reply.get("error") or {}
    raise (OrcaClosed if error.get("code") in CLOSED_CODES else OrcaError)(error.get("message") or str(error))


# ------------------------------------------------------------------ what a row of the board says
def ai_of(row):
    """(what the agents of a workspace are up to, how many are at work)"""
    agents = [a for a in row.get("agents") or [] if isinstance(a, dict)]
    summary = row.get("sidebarStatus") or row.get("status")
    working = sum(a.get("state") == "working" and not a.get("parentPaneKey") for a in agents)
    if summary in ("working", "monitoring"):
        return "working", max(1, working)
    if summary in ("permission", "failed"):
        return ("asking" if summary == "permission" else "failed"), working
    if row.get("unread") and any(a.get("state") == "done" for a in agents):
        return "answered", 0
    return "", 0


def words_of(text):
    """What somebody said, for a place with room for one sentence."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    plain = " ".join(re.sub(r"(?m)^\s*(?:#+|>|[-*]|\d+\.)\s+|\*\*|`", "", text).split())
    if plain.endswith("?"):
        plain = re.split(r"(?<=[.!?])\s+", plain)[-1]
    return plain[:200]


def key_of(row):
    worktree_id = row.get("worktreeId") or row["id"]
    return worktree_id if worktree_id.startswith("folder:") else f"id:{worktree_id}"


def speaker_of(row):
    """The agent to look at first: one that asks, else one at work, else the latest."""
    agents = [a for a in row.get("agents") or [] if isinstance(a, dict) and not a.get("parentPaneKey")]
    return max(agents, default={}, key=lambda a: (
        a.get("state") in ("waiting", "blocked"), a.get("state") == "working", a.get("stateStartedAt") or 0))


def bot_of(row):
    (ai, working), speaks = ai_of(row), speaker_of(row)
    return {"key": key_of(row), "name": row.get("bot") or row.get("displayName") or "", "ai": ai, "working": working,
            "words": words_of(speaks.get("lastAssistantMessage") or ""), "chat": speaks.get("orcaSessionId") or ""}


# ------------------------------------------------------------------ address cards
NOTE = "주소.md"


class Missing(ValueError):
    """A dropped path that the VM doesn't see, such as one in a folder that isn't shared with it."""


def read_item(address, name=""):
    """What to queue for a web address, an Android app or the full path of a folder or file."""
    name = " ".join(name.split())[:200]
    if WEB.match(address.strip()):
        address = " ".join(address.split())
        name = name or re.sub(r"^https?://(www\.)?", "", address, flags=re.IGNORECASE).rstrip("/")[:200]
        return {"name": name, "address": address, "folder": False}
    if APP.fullmatch(address):
        return {"name": name or address, "address": address, "folder": False}
    if not address.startswith("/") or re.search(r"[\x00-\x1f]", address):
        raise ValueError("no address")
    path = "/" + os.path.normpath(address).lstrip("/")
    if not os.path.exists(path):
        raise Missing(path)
    title = os.path.basename(path) or path
    if path.lower().endswith(".url") and os.path.isfile(path):
        with open(path, "rb") as f:
            text = f.read(20_000).decode("utf-8-sig", "replace")
        found = re.search(r"^\s*URL\s*=\s*(https?://\S.*?)\s*$", text, re.IGNORECASE | re.MULTILINE)
        if not found:
            raise ValueError("no address")
        return read_item(found.group(1), title[:-4])
    return {"name": title[:200], "address": path, "folder": os.path.isdir(path) and path not in WHOLE_DISKS}


def is_file(held):
    """Whether the address that a card or waiting item holds, instead of being that folder, is a file's."""
    return held.startswith("/") and held not in WHOLE_DISKS


def same(a, b):
    """Paths differ by case, web addresses don't."""
    return a == b or a.lower() == b.lower() and bool(WEB.match(a))


class Board:
    """The board, the items waiting for it, and the projects that exist only because of the widget."""

    def __init__(self, data=DATA, link=None, run=run_cli, browser=browser_links):
        self.data, self.link, self.run, self.browser = Path(data), link or Link(), run, browser
        self._tidied = None                               # paths on the board when the notes were last compared with it
        self.opened = 0                                   # counts, so that only the last card is followed
        self.busy = threading.RLock()                     # reads and changes take turns
        self.online, self.live = False, False
        self.cards, self.bots = [], []
        self._file = self.data / "state.json"
        try:
            state = json.loads(self._file.read_text("utf-8"))
        except (OSError, ValueError):
            state = {}
        self.pending, self.created = state.get("pending", []), set(state.get("created", []))

    def _save(self):
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        new = self._file.with_suffix(".tmp")
        new.write_text(json.dumps({"pending": self.pending, "created": sorted(self.created)}, ensure_ascii=False), "utf-8")
        new.replace(self._file)

    # -------------------------------------------------------------- reading
    def refresh(self):
        with self.busy:
            if not self.link.runtime():
                self.link.close()
                self.online = self.live = False
                return
            try:
                rows, self.live = self.link.worktrees(), True
            except LinkError as e:
                if self.live:
                    print(f"socket failed ({e}), using the orca command", flush=True)
                self.live = False
                try:
                    rows = self.run("worktree", "ps", "--limit", "1000")["worktrees"]
                except OrcaClosed:
                    self.online = False
                    return
                except (OrcaError, KeyError) as again:
                    print(f"board could not be read: {again}", flush=True)
                    return
            self.online = True
            rows = [r for r in rows if r.get("path") and not r.get("isArchived")]
            homes = sorted((r for r in rows if r.get("botHome")), key=lambda r: r.get("createdAt") or 0)
            self.bots = [bot_of(r) for r in homes]
            self.cards = sorted((self._card(r) for r in rows if not r.get("botHome")), key=lambda c: -c["order"])
            paths = {c["path"] for c in self.cards}
            if self.live and paths != self._tidied and self._tidy(paths):
                self._tidied = paths

    def _tidy(self, paths):
        """
        Deletes the notes of cards that were removed in Orca, which leaves all files alone and doesn't say what is gone.
        Only runs when the board has changed. True once that is done.
        """
        stray = [f for f in self._folders.glob("*/*") if str(f) not in paths and f.is_dir() and os.listdir(f) == [NOTE]]
        if not stray:
            return True
        try:
            known = self.link.projects()
        except (LinkError, OrcaError, KeyError, TypeError) as e:
            print(f"notes not tidied: {type(e).__name__}", flush=True)
            return False
        for folder in stray if known else []:             # none at all: Orca can't have read its projects yet
            if str(folder) not in known:
                self._delete_folder(str(folder))
        return bool(known)

    def _card(self, row):
        path, (ai, working) = os.path.normpath(row["path"]), ai_of(row)
        held = self._address(path)                        # "" for a folder that stands for itself
        status = row.get("workspaceStatus") or ""
        return {"key": key_of(row), "name": self._name(row, path), "path": path, "address": held or path,
                "file": is_file(held),
                "status": status, "column": status if status in COLUMNS else FIRST_COLUMN,
                "repo": row.get("repoId") or "", "order": row.get("sortOrder") or 0, "ai": ai, "working": working,
                "bot": row.get("bot") or "", "chat": speaker_of(row).get("orcaSessionId") or "",
                "busy": any(row.get(k) for k in ("agents", "liveTerminalCount", "hasAttachedPty", "linkedItems",
                                                 "childWorktreeIds"))}

    def _name(self, row, path):
        name, project = row.get("displayName") or os.path.basename(path), row.get("repo") or ""
        if project in ("", name) or self._is_ours(path):
            return name
        if row.get("defaultBranch") and (row.get("branch") or "").endswith("/" + name):
            return project
        return f"{project} · {name}"

    def view(self):
        """What the widget gets to see."""
        with self.busy:
            seen = {"online": self.online, "bots": self.bots,
                    "cards": [{k: c[k] for k in ("key", "name", "address", "column", "ai", "working", "bot", "file")}
                              | {"removable": self._removable(c)} for c in self.cards],
                    "pending": [{"name": p["name"], "address": p["address"],
                                 "file": not p.get("folder") and is_file(p["address"])} for p in self.pending]}
        text = json.dumps(seen, ensure_ascii=False, sort_keys=True)
        return seen | {"rev": hashlib.sha1(text.encode()).hexdigest()[:16]}

    # -------------------------------------------------------------- address cards
    @property
    def _folders(self):
        return self.data / "cards"

    def _is_ours(self, path):
        return Path(path).is_relative_to(self._folders)

    def _address(self, path):
        if not self._is_ours(path):
            return ""
        try:
            found = re.search(r"^주소: (.+)$", (Path(path) / NOTE).read_text("utf-8"), re.MULTILINE)
        except OSError:
            return ""
        return found.group(1) if found else ""

    def _folder_for(self, item):
        """Folder that stands for an address. The same address always gets the same folder."""
        parent = self._folders / hashlib.sha1((item["address"].lower() if WEB.match(item["address"]) else item["address"]).encode()).hexdigest()[:8]
        existing = next((p for p in parent.glob("*") if p.is_dir()), None)
        if existing:
            return existing
        name = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", item["name"]))[:60].strip(" .") or "_"
        folder = parent / name
        folder.mkdir(parents=True)
        (folder / NOTE).write_text(f"# {item['name']}\n\n주소: {item['address']}\n\nOrca 위젯이 만든 할 일입니다. "
                                   "이 폴더에는 주소만 있고, 원본은 위 주소에 그대로 있습니다.\n", "utf-8")
        return folder

    def _delete_folder(self, path):
        """Deletes what _folder_for made. A folder with anything else in it stays."""
        if self._is_ours(path):
            try:
                (Path(path) / NOTE).unlink(missing_ok=True)
                Path(path).rmdir()
                Path(path).parent.rmdir()
            except OSError:
                pass

    # -------------------------------------------------------------- changes
    def _find(self, key):
        card = next((c for c in self.cards if c["key"] == key), None)
        if card is None:
            raise OrcaError("card is gone")
        return card

    def _set(self, selector, status, *more):
        row = self.run("worktree", "set", "--worktree", selector, "--workspace-status", status, *more)["worktree"]
        if row.get("workspaceStatus") != status:          # Orca takes unknown columns without complaining
            raise OrcaError(f"column {status!r} is missing")
        return row

    def add(self, address, name=""):
        """Queues a web address, app, folder or file and puts it on the board if Orca is running."""
        try:
            item = read_item(address, name)
        except Missing as e:
            return {"error": "missing", "name": os.path.basename(str(e)), "address": address}
        address = item["address"]
        with self.busy:
            if not any(same(p["address"], address) for p in self.pending):
                self.pending.append(item)
                self._save()
            changes = self.deliver()
        mine = next((c for c in changes if same(c["address"], address)), None)
        return mine or {"waiting": True, "name": item["name"]}

    def cancel(self, address):
        with self.busy:
            self.pending = [p for p in self.pending if p["address"] != address]
            self._save()

    def deliver(self):
        """Puts every waiting item on the board. While Orca is closed they keep waiting."""
        with self.busy:
            if not self.pending:
                return []
            self.refresh()
            changes = []
            for item in list(self.pending) if self.online else []:
                try:
                    changes.append(self._deliver(item) | {"address": item["address"]})
                except OrcaClosed:
                    self.online = False
                    break
                except (OrcaError, OSError, KeyError) as e:
                    print(f"could not add an item: {e}", flush=True)
                    changes.append({"error": "failed", "name": item["name"], "address": item["address"]})
                self.cancel(item["address"])
            if changes:
                self.refresh()
            return changes

    def _deliver(self, item):
        folder = item["address"] if item.get("folder") else str(self._folder_for(item))
        card = next((c for c in self.cards if c["path"] == folder), None)
        if card:
            before = card["column"]
            if before == DONE:
                self._set(card["key"], TODO)
            return {"key": card["key"], "name": card["name"], "before": before, "column": TODO if before == DONE else before}
        started = time.time()
        # .git is a file in a linked worktree; Orca would register the main checkout instead of this folder
        kind = () if os.path.isdir(os.path.join(folder, ".git")) else ("--kind", "folder")
        repo = self.run("repo", "add", "--path", folder, *kind)["repo"]
        is_new = (repo.get("addedAt") or 0) / 1000 >= started - 2
        if is_new:
            self.created.add(repo["id"])
            self._save()
        row = self._set(f"path:{folder}", TODO, f"--comment={item['address']}", f"--display-name={item['name']}")
        return {"key": key_of(row), "name": item["name"], "before": None if is_new else FIRST_COLUMN, "column": TODO}

    def move(self, key, column):
        if column not in COLUMNS:
            raise ValueError("unknown column")
        with self.busy:
            self.refresh()
            card = self._find(key)
            self._set(key, column)
            self.refresh()
            return {"key": key, "name": card["name"], "before": card["column"], "column": column}

    def _removable(self, card):
        """Only cards the widget made, and only while nothing depends on them."""
        return (card["repo"] in self.created and not card["busy"]
                and sum(c["repo"] == card["repo"] for c in self.cards) <= 1)

    def _end_empty_chats(self, key):
        """Refuses if anything was said in one of them."""
        try:
            chats = self.link.chats(key)
            if not all(map(self.link.is_empty, chats)):
                raise OrcaError(IN_USE)
            for chat in chats:
                self.link.end_chat(chat)
        except LinkError:
            raise OrcaClosed("no connection") from None

    def remove(self, key):
        with self.busy:
            self.refresh()
            card = self._find(key)
            if not self._removable(card):
                raise OrcaError(IN_USE)
            self._end_empty_chats(card["key"])
            # --force: without it Orca refuses every card, also an untouched one, because it has "saved details". With it
            # Orca would also drop work, so it is only used here, behind both checks, when the user takes a card back.
            self.run("project", "setup-delete", "--setup", card["repo"], "--host", "local", "--force")
            self._delete_folder(card["path"])
            self.created.discard(card["repo"])
            self._save()
            self.refresh()
            return {"name": card["name"]}

    def _chat_of(self, card):
        """
        The chat to show for a card: where an agent is, else an open one in which something was said, else the latest that
        was closed. Only a workspace in which nothing was ever said shows an empty chat, and gets one if it has none.
        """
        try:
            tabs = self.link.chats(card["key"])
            chat = card["chat"] or next((c for c in tabs if not self.link.is_empty(c)), "") \
                or next(iter(self.link.past_chats(card["key"])), "")
            if chat and chat not in tabs:
                try:
                    self.link.reveal(chat)
                except OrcaError as e:
                    print(f"chat stays closed: {e}", flush=True)
                    chat = ""
            return chat or next(iter(tabs), "") or self.link.start_chat(card["key"])
        except OrcaError as e:                            # the workspace can be shown all the same
            print(f"no chat: {e}", flush=True)
            return ""

    def open(self, key):
        """Switches Orca to a card's workspace and its chat, or to the conversation in which a bot spoke last."""
        bot = next((b for b in self.bots if b["key"] == key), None)
        if bot:
            if bot["chat"]:
                self.run("bot", "chats", "open", bot["chat"], "--bot", bot["name"], "--focus")
        elif not key.startswith("folder:"):               # Orca can't do it for its own folder workspaces
            with self.busy:                               # the connection takes one question at a time
                self.refresh()
                card = self._find(key)
                before = self.browser()
                try:
                    chat = self._chat_of(card)
                    self.link.show(card["key"], chat)
                except LinkError:
                    raise OrcaClosed("no connection") from None
                self.opened += 1
                threading.Thread(target=self._follow, args=(self.opened, before, card["key"], chat), daemon=True).start()
        return {}

    def _follow(self, turn, before, key, chat, pause=0.5):
        """
        Shows the card once more if the browser window is loaded again. Chrome does that when the widget brings Orca to
        the front, and the first request then went to the window that is gone. Nothing tells when the new one listens,
        so it is asked until its connections have stopped changing.
        """
        end, seen, calm = time.monotonic() + FOLLOW_SEC, before, 0
        while time.monotonic() < end and calm < 3:
            time.sleep(pause)
            now = self.browser()
            if not now or now & before:                   # still the old window, or none
                continue
            calm, seen = calm + 1 if now == seen else 0, now
            with self.busy:
                if turn != self.opened:
                    return
                try:
                    self.link.show(key, chat)
                except (LinkError, OrcaError) as e:
                    print(f"card not shown again: {e}", flush=True)
                    return


# ------------------------------------------------------------------ Android, over wireless debugging
APP_ID = "com.hdy4567.geminiwidget"
WIDGET = f"{APP_ID}/{APP_ID}.widget.orca.OrcaWidgetReceiver"
HOME_APP = "cmd package resolve-activity --user {} --brief -a android.intent.action.MAIN -c android.intent.category.HOME"

NEXT_DUMP = "=== next dump ==="


def run_adb(*args):
    return subprocess.run(["adb", *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20).stdout


def android_host(routes="/proc/net/route"):
    """Android's address as the VM sees it: the way out."""
    for line in Path(routes).read_text().splitlines()[1:]:
        _, target, gateway, *_ = line.split()
        if target == "00000000":
            return socket.inet_ntoa(struct.pack("<L", int(gateway, 16)))
    raise OSError("no gateway")


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=10)
        self._path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


class Phone:
    """
    The four things that only `adb` may do. It connects for each of them and leaves again.
    - tabs: titles and addresses of Chrome's open tabs. Asked for when the user opens the list or drops a tab, and kept
      nowhere. Chrome's debugging socket is forwarded to a file in a private folder, not to a port: Android passes ports
      of the VM on to all of its apps.
    - arm: starts the app's DragPermit, which borrows the shell's permission for a moment to mark one window of the app
      as one that is told about every drag. Without it Android keeps tabs and app icons to themselves.
    - home: where on the home screen the widget is. When something is held over that place, also what hides the
      widget, which an app isn't told about its own widget, and which app the icon belongs to: Android tells that an
      icon is dragged from some spot, but not which one.
    - task: the number of an app's window. With it the widget's app can bring Orca to the front as it is; starting Orca
      once more would make Chrome load the whole page again.
    """

    def __init__(self, data=DATA, adb=run_adb, host=android_host):
        self.data, self.adb, self.host, self.busy = Path(data), adb, host, threading.Lock()

    def _devices(self):
        lines = (line.split() for line in self.adb("devices").splitlines())
        return [f[0] for f in lines if len(f) == 2 and f[1] == "device"]

    def tabs(self, port=0):
        return self._do(port, self._tabs)

    def arm(self, port, user):
        def start(serial):
            said = self.adb("-s", serial, "shell", f"timeout 15 am instrument --user {user} --no-restart -w {APP_ID}/.orca.DragPermit")
            return {} if "INSTRUMENTATION_CODE: -1" in said else {"error": "refused"}
        return self._do(port, start)

    def home(self, port, user, spot=None, covers=False):
        def look(serial):
            ask = f"dumpsys activity $({HOME_APP.format(user)} | tail -1 | cut -d/ -f1)"
            if covers:                                    # in one go: something is held over the widget and waits
                ask += f"; echo {NEXT_DUMP}; dumpsys input"
            home, _, windows = self.adb("-s", serial, "shell", ask).partition(f"\n{NEXT_DUMP}\n")
            seen = {"place": place_of(home, WIDGET)}
            if spot:
                seen["app"] = app_at(home, *spot)
            if covers:
                seen["covers"] = covers_of(home, windows, WIDGET)
            return seen
        return self._do(port, look)

    def task(self, port, user, app):
        def look(serial):
            recent = self.adb("-s", serial, "shell", "dumpsys activity recents")
            return {"task": next((int(n) for n, uid, name in re.findall(r"Recent #\d+: Task\{\w+ #(\d+) .*? A=(\d+):([\w.]+)\}", recent)
                                  if name == app and int(uid) // 100_000 == user), 0)}
        return self._do(port, look)

    def _do(self, port, job):
        with self.busy:
            with socket.socket() as probe:
                served = probe.connect_ex(("127.0.0.1", 5037)) == 0
            try:
                return self._connected(port, job)
            except (OSError, subprocess.SubprocessError) as e:
                print(f"no adb: {type(e).__name__}", flush=True)
                return {"error": "adb"}
            finally:
                if not served:                            # don't leave a server behind that nobody else uses
                    self._quietly("kill-server")

    def _quietly(self, *args):
        try:
            self.adb(*args)
        except (OSError, subprocess.SubprocessError):
            pass

    def _connected(self, port, job):
        host = self.host()
        serial = f"{host}:{port}" if port else next((d for d in self._devices() if d.startswith(host + ":")), "")
        known = serial in self._devices()
        if serial and not known:
            self.adb("connect", serial)
        if not known and (not serial or serial not in self._devices()):
            return {"error": "adb"}
        try:
            return job(serial)
        finally:
            if not known:
                self._quietly("disconnect", serial)

    def _tabs(self, serial):
        self.data.mkdir(parents=True, exist_ok=True, mode=0o700)
        file = self.data / "chrome.sock"
        file.unlink(missing_ok=True)
        self.adb("-s", serial, "forward", f"localfilesystem:{file}", "localabstract:chrome_devtools_remote")
        chrome = UnixHTTP(file)
        try:
            chrome.request("GET", "/json/list")
            return {"tabs": tabs_of(json.loads(chrome.getresponse().read()))}
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
            return {"error": "chrome"}
        finally:
            chrome.close()
            self._quietly("-s", serial, "forward", "--remove", f"localfilesystem:{file}")
            file.unlink(missing_ok=True)


def home_items(dump):
    """
    ([(page, x, y, width, height, type, component)], number of pages) of the home screen, from a dump of the launcher. The
    places are those with the page in front. A view carries the launcher's number of its item; what the item is stands
    in a list further down, and in older versions of that list before it.
    """
    known = {int(n): (kind, component) for n, kind, component in re.findall(
        r"ItemInfo\(id=(\d+) type=(\w+)(?:(?!ItemInfo\(id=).)*?targetComponent=ComponentInfo\{([^}]+)\}", dump, re.S)}
    line = re.compile(r"( *)([\w.$]+)\{\w+ \S+ \S+ (-?\d+),(-?\d+)-(-?\d+),(-?\d+)(?: #([0-9a-f]+))?")
    above, pages, found = [], [], []                      # above: (indent, x, y, class) of the views around the current one
    for view in filter(None, map(line.match, dump.splitlines())):
        indent, name = len(view[1]), view[2]
        left, top, right, bottom = map(int, view.group(3, 4, 5, 6))
        while above and above[-1][0] >= indent:
            above.pop()
        x, y = (above[-1][1] + left, above[-1][2] + top) if above else (left, top)
        if above and above[-1][3].endswith(".Workspace"):
            pages.append(x)
        above.append((indent, x, y, name))
        item = known.get(int(view[7] or "0", 16))
        if item and any(a[3].endswith(".Workspace") for a in above) and name.endswith(("BubbleTextView", ".LauncherAppWidgetHostView")):
            found.append((len(pages) - 1, x - pages[-1] + pages[0], y, right - left, bottom - top, *item))
    return found, len(pages)


def place_of(dump, component):
    """[x, y, width, height] of a widget, as if its page were in front; or None."""
    return next((list(item[1:5]) for item in home_items(dump)[0] if item[6] == component), None)


def pages_in_front(dump, pages):
    """The page of the home screen that is in front; more than one if the arrows beside the dots can't tell."""
    can = {side: on == "E" for on, side in re.findall(r"PaginationArrow\{\w+ .F(.)\S* .*app:id/(left|right)_indicator_arrow", dump)}
    return {0} if not can.get("left") else {pages - 1} if not can.get("right") else set(range(1, pages - 1))


def covers_of(home, windows, component):
    """[left, top, right, bottom] of all that hides the widget: windows of apps, or all of it on a page that isn't in front."""
    items, pages = home_items(home)
    widget = next((i for i in items if i[6] == component), None)
    if not widget:
        return []
    left, top, right, bottom = widget[1], widget[2], widget[1] + widget[3], widget[2] + widget[4]
    if widget[0] not in pages_in_front(home, pages):
        return [[left, top, right, bottom]]
    launcher, found = re.search(r"ACTIVITY (\S+)/", home), []
    for name, state, area in re.findall(r"^ *\d+: name='?(.*?)'?, id=.*?inputConfig=(.*?), alpha=.*?touchableRegion=(\S*?),? ", windows, re.M):
        app = re.fullmatch(r"\w+ ([\w.]+)/[\w.$]+", name)    # the front one comes first; only apps have such names
        if not app or "NOT_VISIBLE" in state:
            continue
        if launcher and app[1] == launcher[1]:
            return found
        for l, t, r, b in re.findall(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", area):
            part = [max(left, int(l)), max(top, int(t)), min(right, int(r)), min(bottom, int(b))]
            if part[0] < part[2] and part[1] < part[3]:
                found.append(part)
    return []                                             # the home screen isn't among them: can't tell


def app_at(dump, x, y):
    """Package of the app whose icon is at x, y or right beside it; "" without one, or if it can't be told which page is in front."""
    items, pages = home_items(dump)
    front, near = pages_in_front(dump, pages), []
    for page, left, top, width, height, kind, component in items:
        away = max(left - x, x - left - width, top - y, y - top - height, 0)
        if page in front and kind == "APP" and away <= 40:
            near.append((away, component.split("/")[0]))
    best = {package for away, package in near if away == min(near)[0]}
    return best.pop() if len(best) == 1 else ""


def tabs_of(targets):
    """The web pages among Chrome's targets, without Orca itself."""
    found = {}
    for t in targets:
        if t["type"] == "page" and WEB.match(t["url"]) and not re.match(r"https?://(localhost|127\.0\.0\.1):700[01]\b", t["url"]):
            found.setdefault(t["url"], read_item(t["url"], t.get("title") or ""))
    return [{"name": i["name"], "address": i["address"]} for i in found.values()]


# ------------------------------------------------------------------ the port
class Follower:
    """Lets requests wait for a change. One of the waiting requests reads the board for all of them."""

    def __init__(self, board, wait=WAIT_SEC, poll=POLL_SEC, closed=CLOSED_SEC, slow=SLOW_SEC):
        self.board, self.wait, self.poll, self.closed, self.slow = board, wait, poll, closed, slow
        self._turn, self._read_at = threading.Lock(), 0.0

    def _every(self):
        return self.poll if self.board.live else self.slow if self.board.online else self.closed

    def _read(self, now=False):
        with self._turn:
            if now or time.monotonic() - self._read_at >= self._every():
                if self.board.pending:
                    self.board.deliver()
                self.board.refresh()
                self._read_at = time.monotonic()

    def get(self, seen):
        end = time.monotonic() + self.wait
        self._read(now=not seen)
        while True:
            view = self.board.view()
            if view["rev"] != seen or time.monotonic() >= end:
                return view
            time.sleep(min(self.poll, max(0.0, end - time.monotonic())))
            self._read()


def key(data=DATA):
    file = Path(data) / "key"
    if not file.exists():
        Path(data).mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(24))
    return file.read_text().strip()


def number(body, name, most):
    n = body.get(name, 0)
    if type(n) is not int or not 0 <= n <= most:
        raise ValueError(f"no {name}")
    return n


def handler(board, follower, secret, phone=None):
    changes = {"/add": lambda b: board.add(b["address"], b.get("name", "")), "/cancel": lambda b: board.cancel(b["address"]),
               "/move": lambda b: board.move(b["key"], b["column"]), "/remove": lambda b: board.remove(b["key"]),
               "/open": lambda b: board.open(b["key"]), "/tabs": lambda b: phone.tabs(number(b, "port", 65535)),
               "/arm": lambda b: phone.arm(number(b, "port", 65535), number(b, "user", 9999)),
               "/task": lambda b: phone.task(number(b, "port", 65535), number(b, "user", 9999), b["app"]),
               "/home": lambda b: phone.home(number(b, "port", 65535), number(b, "user", 9999),
                                             (number(b, "x", 99999), number(b, "y", 99999)) if "x" in b else None, b.get("covers") == 1)}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60

        def _reply(self, code, body):
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _allowed(self):
            """The app sends the key; a web page would also send an Origin."""
            given = self.headers.get("Authorization", "").encode("utf-8", "replace")
            if hmac.compare_digest(given, f"Bearer {secret}".encode()) and not self.headers.get("Origin"):
                return True
            self.close_connection = True
            self._reply(403, {"error": "forbidden"})
            return False

        def do_GET(self):
            url = urlsplit(self.path)
            if not self._allowed():
                return
            if url.path != "/board":
                return self._reply(404, {"error": "not found"})
            self._reply(200, follower.get(parse_qs(url.query).get("seen", [""])[0]))

        def do_POST(self):
            if not self._allowed():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if self.path not in changes or not 0 < size <= 20_000:
                self.close_connection = True
                return self._reply(404, {"error": "not found"})
            try:
                body = json.loads(self.rfile.read(size))
                self._reply(200, changes[self.path](body) or {})
            except OrcaClosed:
                board.online = False
                self._reply(503, {"error": "closed"})
            except (ValueError, KeyError, TypeError, AttributeError):
                self._reply(400, {"error": "bad request"})
            except (OrcaError, OSError) as e:
                print(f"{self.path} failed: {e}", flush=True)
                self._reply(409, {"error": "in use" if str(e) == IN_USE else "failed"})

        def log_message(self, *_):
            pass

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):     # the app went away while waiting
            super().handle_error(request, client_address)


def main():
    if sys.argv[1:] == ["pair"]:
        print(f"geminiwidget://orca?key={quote(key())}")
        return
    board = Board()
    Server(("127.0.0.1", PORT), handler(board, Follower(board), key(), Phone())).serve_forever()


if __name__ == "__main__":
    main()
