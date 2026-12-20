"""
What the Orca Bridge widget does, without any window.

- read_drop / read_link   turn a dropped folder, shortcut or link into an Item (name + address)
- Orca                    the few `orca` CLI calls that read and change Orca's workspace board
- Bridge                  puts items into the board's to-do column; items wait in a file while Orca is closed

An Orca card always stands on a folder. A dropped folder is used as it is. For a web page, an app or a file
the bridge makes a small "address card" folder that holds only the address (see make_card_folder).
"""

import ctypes
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, replace
from typing import Callable, Iterable, List, Optional, Set, Tuple, Union

import app_paths
import logger
import win_shell
from orca_link import BoardLink, BoardReader

TODO, DONE = "todo", "completed"            # column ids of the workspace board
FIRST_COLUMN = "in-progress"                # where Orca puts a card it makes by itself
COLUMNS = {TODO: "할 일", FIRST_COLUMN: "진행 중", "in-review": "검토 중", DONE: "완료"}
IN_USE = "card is in use"                   # reason a card isn't removed


# ------------------------------------------------------------------ reading what was dropped
@dataclass(frozen=True)
class Item:
    """Something to put on the board."""
    name: str
    address: str
    folder: bool = False        # the address is a folder that Orca can open itself
    source: str = ""            # the dropped file or folder; "" for a link from a browser


class Unsupported(Exception):
    """The dropped thing has no usable address. Holds the message for the user and the item's path."""

    def __init__(self, message: str, detail: str):
        super().__init__(message)
        self.message, self.detail = message, detail


SHORTCUT_SUFFIX = re.compile(r"( - 바로 ?가기| - Shortcut)( \(\d+\))?$", re.IGNORECASE)
APPS_FOLDER = "::{4234D49B-0245-4DF3-B780-3893943456E1}\\"      # how Windows names Store apps internally
WEB_SCHEME = re.compile(r"^https?://(www\.)?", re.IGNORECASE)
ADDRESS = re.compile(r"(?!javascript|data|about|blob)[a-z][a-z0-9+.-]+:(//)?[^/\s]", re.IGNORECASE)
WEB_ADDRESS = re.compile(r"""https?://[^\s"']+""", re.IGNORECASE)


def title_of(path: str) -> str:
    """Name shown for a dropped path; shortcuts lose their extension and "바로 가기"."""
    name = os.path.basename(path.rstrip("\\/")) or path
    stem, ext = os.path.splitext(name)
    return SHORTCUT_SUFFIX.sub("", stem) if ext.lower() in (".lnk", ".url") else name


def read_drop(path: str) -> Item:
    path = os.path.normpath(path)
    ext = os.path.splitext(path)[1].lower()
    if os.path.isdir(path):
        return _folder(title_of(path), path, path)
    if not os.path.exists(path):
        raise Unsupported("항목을 찾을 수 없어요", path)
    if ext == ".lnk":
        return _read_lnk(path)
    if ext == ".url":
        return _read_url_file(path)
    return Item(title_of(path), path, source=path)


def read_link(url: str, title: str = "", source: str = "") -> Item:
    """A web address, from a browser or a .url file."""
    if url.lower().startswith("file:"):
        path = _path_of_file_url(url)
        return replace(read_drop(path), name=title or title_of(path), source=source or path)
    if not ADDRESS.match(url):
        raise Unsupported("주소가 없는 항목이에요", title or url[:80])
    return Item(title or WEB_SCHEME.sub("", url).rstrip("/"), url, source=source)


def _path_of_file_url(url: str) -> str:
    buf = ctypes.create_unicode_buffer(32768)
    size = ctypes.c_ulong(len(buf))
    if ctypes.windll.shlwapi.PathCreateFromUrlW(url, buf, ctypes.byref(size), 0) < 0:
        raise Unsupported("주소가 없는 항목이에요", url)
    return buf.value


def _folder(name: str, path: str, source: str) -> Item:
    drive, rest = os.path.splitdrive(path)
    whole_drive = rest in ("", "\\", "/")                 # Orca would have to watch all of it: keep only the address
    return Item(name, path, folder=not whole_drive, source=source)


def _read_lnk(path: str) -> Item:
    name, link = title_of(path), win_shell.read_shortcut(path)
    folder = link.target if os.path.isdir(link.target) else _explorer_folder(link)
    if folder:
        return _folder(name, os.path.normpath(folder), path)
    url = WEB_ADDRESS.search(link.arguments)
    if url:                                               # a web page saved as a Chrome/Edge shortcut
        return Item(name, url.group(), source=path)
    if link.target:
        drive = os.path.splitdrive(link.target)[0]
        if not os.path.exists(link.target) and os.path.exists(drive + "\\"):      # else its drive isn't connected now
            raise Unsupported("원본을 찾을 수 없어요", link.target)
        # An installed web app or a launcher's game differs only in its arguments: the shortcut itself is the address.
        return Item(name, path if link.arguments.strip() else link.target, source=path)
    if link.shell_name.startswith(APPS_FOLDER):
        return Item(name, "shell:AppsFolder\\" + link.shell_name[len(APPS_FOLDER):], source=path)
    if link.shell_name:
        return Item(name, "shell:" + link.shell_name, source=path)
    raise Unsupported("원본을 찾을 수 없어요", path)


def _explorer_folder(link: win_shell.Shortcut) -> str:
    """Folder of a shortcut such as `explorer.exe "D:\\work"`."""
    if os.path.basename(link.target).lower() != "explorer.exe":
        return ""
    path = re.sub(r"^(/\w+,\s*)+", "", link.arguments.strip()).strip('" ')
    return path if os.path.isdir(path) else ""


def _read_url_file(path: str) -> Item:
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("mbcs", "replace")
    found = re.search(r"^\s*URL\s*=\s*(\S.*?)\s*$", text, re.IGNORECASE | re.MULTILINE)
    if not found:
        raise Unsupported("주소가 없는 항목이에요", path)
    return read_link(found.group(1), title_of(path), path)


# ------------------------------------------------------------------ address cards
NOTE, ICON, LINK = "주소.md", "icon.png", "열기.url"


def cards_dir() -> str:
    return os.path.join(app_paths.data_dir(), "orca_cards")


def is_card_folder(path: str) -> bool:
    return os.path.normcase(path).startswith(os.path.normcase(cards_dir()) + os.sep)


def _safe_name(name: str) -> str:
    """`name` as a folder name."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name)
    name = re.sub(r"\s+", " ", name)[:60].strip(" .")
    return f"_{name}" if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?|", name) else name


def make_card_folder(item: Item) -> str:
    """Folder that stands for an address. The same address always gets the same folder."""
    parent = os.path.join(cards_dir(), hashlib.sha1(item.address.lower().encode("utf-8")).hexdigest()[:8])
    existing = next((path for path in glob.glob(os.path.join(parent, "*")) if os.path.isdir(path)), None)
    if existing:
        return existing
    folder = os.path.join(parent, _safe_name(item.name))
    os.makedirs(folder)
    origin = f"바로가기: {item.source}\n" if item.source and item.source != item.address else ""
    with open(os.path.join(folder, NOTE), "w", encoding="utf-8") as f:
        f.write(f"# {item.name}\n\n주소: {item.address}\n{origin}\n"
                "Orca 브릿지 위젯이 만든 할 일입니다. 이 폴더에는 주소만 있고, 원본은 위 주소에 그대로 있습니다.\n")
    icon_of = item.source
    if WEB_ADDRESS.match(item.address):
        link = os.path.join(folder, LINK)
        with open(link, "w", encoding="utf-8") as f:
            f.write(f"[InternetShortcut]\nURL={item.address}\n")
        icon_of = icon_of or link
    icon = win_shell.icon(icon_of, 64) if icon_of else None
    if icon:
        icon.save(os.path.join(folder, ICON))
    return folder


def read_card_folder(path: str) -> Tuple[str, str]:
    """(address, shortcut it came from) held by an address card; ("", "") for any other folder."""
    if not is_card_folder(path):
        return "", ""
    try:
        with open(os.path.join(path, NOTE), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return "", ""
    address, source = (re.search(rf"^{label}: (.+)$", text, re.MULTILINE) for label in ("주소", "바로가기"))
    return address.group(1) if address else "", source.group(1) if source else ""


def delete_card_folder(path: str) -> None:
    """Deletes the files made by make_card_folder. A folder with anything else in it stays."""
    if not is_card_folder(path):
        return
    for name in (NOTE, ICON, LINK):
        try:
            os.remove(os.path.join(path, name))
        except OSError:
            pass
    for folder in (path, os.path.dirname(path)):
        try:
            os.rmdir(folder)
        except OSError:
            return


# ------------------------------------------------------------------ Orca
class OrcaError(Exception):
    """Orca refused the request."""


class OrcaClosed(Exception):
    """Orca isn't running, or is still starting."""


CLOSED_CODES = {"runtime_unavailable", "runtime_timeout"}
INSTALL_DIR = os.path.expandvars(r"%LOCALAPPDATA%\Programs\orca")


def leave_agent_session() -> None:
    """Forgets the variables of an Orca terminal or agent, in case this process was started from one. They would
    point the CLI at that terminal, and Orca and every program opened from here would inherit them."""
    for name in list(os.environ):
        if name.upper().startswith(("ORCA_", "CLAUDE")):
            del os.environ[name]


def run_cli(*args: str) -> dict:
    """Runs `orca <args> --json` and returns its result."""
    exe = os.path.join(INSTALL_DIR, r"resources\bin\orca.exe")
    exe = exe if os.path.exists(exe) else shutil.which("orca")
    if not exe:
        raise OrcaError("Orca를 찾을 수 없어요")
    try:
        done = subprocess.run([exe, *args, "--environment", "local", "--json"], capture_output=True, timeout=45,
                              stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        reply = json.loads(done.stdout.decode("utf-8"))
    except subprocess.TimeoutExpired:
        raise OrcaClosed("no answer") from None
    except ValueError:
        raise OrcaError(f"unreadable answer: {done.stdout[:200]!r} {done.stderr[:200]!r}") from None
    if reply.get("ok"):
        return reply.get("result") or {}
    error = reply.get("error") or {}
    if error.get("code") in CLOSED_CODES:
        raise OrcaClosed(error.get("message", ""))
    raise OrcaError(error.get("message") or str(error))


@dataclass(frozen=True)
class Card:
    """One card of the workspace board."""
    key: str                    # selector the CLI understands
    name: str
    path: str                   # folder it stands on
    address: str                # what it stands for: that folder, or the address an address card holds
    status: str
    repo_id: str = ""
    comment: str = ""
    order: float = 0
    busy: bool = False          # an agent, terminal, linked issue or child workspace depends on it
    ai: str = ""                # what its agents are up to: one of AI_STATES, or nothing to tell
    working: int = 0            # how many of them are at work
    bot: str = ""               # name of the bot that made the workspace

    @property
    def column(self) -> str:
        """The column it is shown in. Like Orca, a status that isn't one of them counts as in progress."""
        return self.status if self.status in COLUMNS else FIRST_COLUMN


@dataclass(frozen=True)
class Bot:
    """A bot of Orca. Workspaces it makes for its work are cards of their own."""
    key: str
    name: str
    ai: str = ""                # as for a card
    working: int = 0
    words: str = ""             # what it said last
    chat: str = ""              # the conversation in which it did


def same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _card_name(row: dict, path: str) -> str:
    """Orca names a workspace after its branch, so "master" needs the name of its project. A card made by the
    bridge, which has its address as the comment, keeps the name of what was dropped."""
    name, project = row.get("displayName") or os.path.basename(path), row.get("repo") or ""
    if project in ("", name) or is_card_folder(path) or same_path(row.get("comment") or "", path):
        return name
    if row.get("defaultBranch") and (row.get("branch") or "").endswith("/" + name):
        return project
    return f"{project} · {name}"


def _card_key(row: dict) -> str:
    """Always made from the id: the address that the command suggests is missing in what orca_link reads, so the
    same card would have two keys."""
    worktree_id = row.get("worktreeId") or row["id"]
    return worktree_id if worktree_id.startswith("folder:") else f"id:{worktree_id}"


AI_STATES = ASKING, FAILED, WORKING, ANSWERED = "asking", "failed", "working", "answered"


def _ai(row: dict) -> Tuple[str, int]:
    """What the agents of a workspace are up to, and how many are at work. Orca sums them up itself, the most urgent
    first, and leaves out those it has lost track of. An answer counts until the workspace is opened in Orca."""
    agents = [a for a in row.get("agents") or [] if isinstance(a, dict)]
    summary = row.get("sidebarStatus") or row.get("status")
    working = sum(a.get("state") == "working" and not a.get("parentPaneKey") for a in agents)
    if summary in ("working", "monitoring"):              # monitoring: waits for something it started
        return WORKING, max(1, working)
    if summary in ("permission", "failed"):
        return (ASKING if summary == "permission" else FAILED), working
    if row.get("unread") and any(a.get("state") == "done" for a in agents):
        return ANSWERED, 0
    return "", 0


def _words(text: str) -> str:
    """What somebody said, for a place with room for one sentence: the question it ends with, or else its beginning."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)                      # links, headings, lists and bold text
    plain = " ".join(re.sub(r"(?m)^\s*(?:#+|>|[-*]|\d+\.)\s+|\*\*|`", "", text).split())
    if plain.endswith("?"):
        plain = re.split(r"(?<=[.!?])\s+", plain)[-1]
    return plain[:200]


def _bot(row: dict) -> Bot:
    ai, working = _ai(row)
    agents = [a for a in row.get("agents") or [] if isinstance(a, dict)]
    speaks = max(agents, default={}, key=lambda agent: (
        agent.get("state") in ("waiting", "blocked"), agent.get("state") == "working", agent.get("stateStartedAt") or 0))
    return Bot(_card_key(row), row.get("bot") or row.get("displayName") or "", ai, working,
               _words(speaks.get("lastAssistantMessage") or ""), speaks.get("orcaSessionId") or "")


def _card(row: dict) -> Card:
    path = os.path.normpath(row["path"])
    ai, working = _ai(row)
    return Card(
        key=_card_key(row),
        name=_card_name(row, path), path=path,
        address=read_card_folder(path)[0] or path, status=row.get("workspaceStatus") or "",
        repo_id=row.get("repoId") or "", comment=row.get("comment") or "", order=row.get("sortOrder") or 0,
        busy=any(row.get(k) for k in ("agents", "liveTerminalCount", "hasAttachedPty", "linkedItems",
                                      "childWorktreeIds")),
        ai=ai, working=working, bot=row.get("bot") or "")


class Orca:
    """
    The board. It is read over an open connection (orca_link.py) when there is one; everything else, and reading
    when that fails, goes through the CLI. A CLI call takes about a second; none may run on the Tk thread.
    """

    def __init__(self, run: Callable[..., dict] = run_cli, link: Optional[BoardLink] = None):
        self._run = run
        self._reader = BoardReader(lambda: run("worktree", "ps", "--limit", "1000")["worktrees"], link)

    @property
    def live(self) -> bool:
        """Reading the board is cheap right now."""
        return self._reader.live

    def board(self) -> Tuple[List[Card], List[Bot]]:
        """The cards, and the bots from the oldest to the newest. A bot's home is a workspace too, but no card."""
        rows = [row for row in self._reader.rows() if row.get("path") and not row.get("isArchived")]
        homes = sorted((row for row in rows if row.get("botHome")), key=lambda row: row.get("createdAt") or 0)
        return [_card(row) for row in rows if not row.get("botHome")], [_bot(row) for row in homes]

    def register(self, folder: str) -> Tuple[str, bool]:
        """Makes `folder` known to Orca; (project id, whether it is new). Doing it twice changes nothing."""
        started = time.time()
        # .git is a file in a linked worktree; Orca would register the main checkout instead of this folder
        is_git = os.path.isdir(os.path.join(folder, ".git"))
        repo = self._run("repo", "add", "--path", folder, *(() if is_git else ("--kind", "folder")))["repo"]
        return repo["id"], (repo.get("addedAt") or 0) / 1000 >= started - 2

    def place(self, folder: str, name: str, address: str) -> Card:
        """Puts a newly registered folder into the to-do column, with its address as the card's comment."""
        return self._set(f"path:{folder}", TODO, f"--comment={address}", f"--display-name={name}")

    def move(self, card: Card, status: str) -> Card:
        moved = self._set(card.key, status)
        return replace(card, status=moved.status)

    def _set(self, selector: str, status: str, *more: str) -> Card:
        card = _card(self._run("worktree", "set", "--worktree", selector, "--workspace-status", status, *more)["worktree"])
        if card.status != status:                         # Orca takes unknown columns without complaining
            raise OrcaError(f"column {status!r} is missing")
        return card

    def unregister(self, repo_id: str) -> None:
        """Orca forgets the project. Nothing on disk is touched."""
        self._run("project", "setup-delete", "--setup", repo_id, "--host", "local", "--force")

    def activate(self, card: Card) -> None:
        self._run("worktree", "activate", "--worktree", card.key)

    def open_chat(self, bot: Bot) -> None:
        self._run("bot", "chats", "open", bot.chat, "--bot", bot.name, "--focus")


def is_running() -> bool:
    """Quick check without the CLI: does the app have a window?"""
    return bool(win_shell.app_window("orca.exe"))


def show_app() -> None:
    """Brings Orca to the front, or starts it."""
    window = win_shell.app_window("orca.exe", visible=True)
    if window:
        win_shell.raise_window(window)
    else:                                                 # a second start shows the window of a hidden Orca
        win_shell.start(os.path.join(INSTALL_DIR, "Orca.exe"))


# ------------------------------------------------------------------ the bridge
@dataclass(frozen=True)
class Pending:
    """An item on its way to the board."""
    item: Item
    repo_id: str = ""           # set once Orca knows the folder, so only the column is still missing
    is_new: bool = False


@dataclass(frozen=True)
class Change:
    """A card that was added or moved. `before` is the column it came from, None for a new card."""
    card: Card
    before: Optional[str]


@dataclass(frozen=True)
class Failure:
    item: Item
    reason: str


def _lasting(card: Card) -> dict:
    """What is saved of a card. Its agents will have moved on by the next start, and versions of the widget that
    don't know these fields would reject the whole file."""
    return {name: value for name, value in asdict(card).items() if name not in ("ai", "working", "bot")}


def _replace_file(new: str, old: str) -> None:
    """os.replace, with a little patience for a virus scanner or backup that is just reading the old file."""
    for _ in range(5):
        try:
            return os.replace(new, old)
        except PermissionError:
            time.sleep(0.03)
    os.replace(new, old)


class Bridge:
    """
    Owns the waiting items and the last known board, both kept in orca_state.json.

    cards, bots and pending are tuples that get replaced, never changed, so the Tk thread can read them at any
    time. enqueue and cancel are quick; everything else calls Orca and belongs on one worker thread.
    """

    def __init__(self, orca: Optional[Orca] = None):
        self.orca = orca or Orca(link=BoardLink())
        self.cards: Tuple[Card, ...] = ()
        self.bots: Tuple[Bot, ...] = ()
        self.pending: Tuple[Pending, ...] = ()
        self.created: Set[str] = set()                    # projects that exist only because of this widget
        self._lock = threading.RLock()
        self._file = app_paths.data_file("orca_state.json", migrate=False)
        self._saved = ""
        self._load()

    # -------------------------------------------------------------- state file
    def _load(self) -> None:
        try:
            with open(self._file, encoding="utf-8") as f:
                state = json.load(f)
            self.pending = tuple(Pending(Item(**p["item"]), p["repo_id"], p["is_new"]) for p in state["pending"])
            self.cards = tuple(Card(**c) for c in state["cards"])
            self.created = set(state["created"])
            self.bots = tuple(Bot(b["key"], b["name"]) for b in state.get("bots", []))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as e:
            logger.warn(f"Orca widget state is unreadable, starting fresh: {e!r}")

    def _save(self) -> None:
        with self._lock:
            text = json.dumps({"pending": [asdict(p) for p in self.pending], "created": sorted(self.created),
                               "cards": [_lasting(c) for c in self.cards],
                               "bots": [{"key": b.key, "name": b.name} for b in self.bots]},
                              ensure_ascii=False, indent=1)
            if text == self._saved:
                return
            try:
                with open(self._file + ".tmp", "w", encoding="utf-8") as f:
                    f.write(text)
                _replace_file(self._file + ".tmp", self._file)
                self._saved = text
            except OSError as e:
                logger.error(f"Failed to save the Orca widget state: {e}")

    # -------------------------------------------------------------- queue
    def enqueue(self, items: Iterable[Item]) -> None:
        with self._lock:
            waiting = {p.item.address.lower() for p in self.pending}
            for item in items:
                if item.address.lower() not in waiting:
                    waiting.add(item.address.lower())
                    self.pending += (Pending(item),)
            self._save()

    def cancel(self, item: Item) -> None:
        with self._lock:
            self.pending = tuple(p for p in self.pending if p.item != item)
            self._save()

    def _is_waiting(self, item: Item) -> bool:
        return any(p.item == item for p in self.pending)

    # -------------------------------------------------------------- board
    def column(self, name: str) -> List[Card]:
        """Cards of one column, newest first."""
        return sorted((c for c in self.cards if c.column == name), key=lambda c: -c.order)

    def refresh(self) -> bool:
        """Reads the board; whether anything changed."""
        before = self.cards, self.bots
        self.cards, self.bots = map(tuple, self.orca.board())
        self._save()
        return (self.cards, self.bots) != before

    def _find(self, path: str) -> Optional[Card]:
        return next((c for c in self.cards if same_path(c.path, path)), None)

    def _store(self, card: Card) -> Card:
        self.cards = (card,) + tuple(c for c in self.cards if c.key != card.key)
        self._save()
        return card

    def deliver(self, report: Callable[[Union[Change, Failure]], None]) -> None:
        """Puts every waiting item on the board. When Orca is closed the items keep waiting (OrcaClosed)."""
        if not self.pending:
            return
        self.refresh()
        for waiting in self.pending:
            if not self._is_waiting(waiting.item):        # cancelled meanwhile
                continue
            try:
                outcome = self._deliver_one(waiting)
            except (OrcaError, OSError) as e:
                logger.error(f"Orca widget could not add an item: {e}")
                outcome = Failure(waiting.item, str(e))
            self.cancel(waiting.item)
            report(outcome)

    def _deliver_one(self, waiting: Pending) -> Change:
        item = waiting.item
        folder = item.address if item.folder else make_card_folder(item)
        card = None if waiting.repo_id else self._find(folder)
        if card:
            if card.status != DONE:
                return Change(card, card.status)          # already there, or being worked on: leave it alone
            return self.move(card, TODO)
        if not waiting.repo_id:
            repo_id, is_new = self.orca.register(folder)
            waiting = Pending(item, repo_id, is_new)
            with self._lock:                              # from here on a restart only has to set the column
                self.pending = tuple(waiting if p.item == item else p for p in self.pending)
                if is_new:
                    self.created.add(repo_id)
                self._save()
        card = self._store(replace(self.orca.place(folder, item.name, item.address), order=time.time() * 1000))
        return Change(card, None if waiting.is_new else FIRST_COLUMN)

    def move(self, card: Card, status: str) -> Change:
        return Change(self._store(self.orca.move(card, status)), card.status)

    def can_remove(self, card: Card) -> bool:
        """Only cards this widget made, and only while nothing depends on them."""
        return (card.repo_id in self.created and not card.busy
                and sum(c.repo_id == card.repo_id for c in self.cards) <= 1)

    def remove(self, card: Card) -> None:
        """Takes a card the widget made off the board. The folder or shortcut it points at stays."""
        self.refresh()
        card = self._find(card.path)
        if card is None:
            return
        if not self.can_remove(card):
            raise OrcaError(IN_USE)
        self.orca.unregister(card.repo_id)
        delete_card_folder(card.path)
        with self._lock:
            self.created.discard(card.repo_id)
            self.cards = tuple(c for c in self.cards if c.key != card.key)
            self._save()

    def undo(self, change: Change) -> None:
        if change.before is None:
            self.remove(change.card)
        elif change.before != change.card.status:
            self.move(change.card, change.before)

    def open(self, card: Card) -> None:
        """Switches Orca to the card's workspace."""
        if not card.key.startswith("folder:"):            # the CLI can't do it for Orca's own folder workspaces
            self.orca.activate(card)

    def open_bot(self, bot: Bot) -> None:
        """Switches Orca to the conversation in which the bot spoke last."""
        if bot.chat:
            self.orca.open_chat(bot)
