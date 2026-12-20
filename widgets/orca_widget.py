"""
Orca Bridge widget (run_orca.bat)
- Drop a folder, shortcut or browser link on it. The original stays where it was; its address becomes a card
  in the 할 일 column of Orca's workspace board. Drops made while Orca is closed are added once it runs.
- A browser tab or window can be dropped too: its page is added and the tab or window goes back (page_drag.py).
- Below the waterline is the board, one section per column: click a row to open it in Orca, its circle when it is
  done, a heading to fold its section. The right-click menu moves a card to any column.
- A row also tells when an AI agent in its workspace is at work, waits for the user, failed or has a new answer.
- Orca's bots have their place in the sky, which is as much taller as they need. Their work is in the list.
- The sky follows the clock: every hour has its own (orca_sky.py).
- Same window behaviour as the other widgets: hover buttons, desktop pin, always-on-top, drag, resize.

orca_bridge.py holds the logic, orca_render.py the drawing, drop_target.py the Windows drag and drop.
"""

import ctypes
import json
import math
import os
import queue
import sys
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageTk

import app_paths
import desktop_pin
import fly_home
import layout
import logger
import orca_bridge as ob
import orca_render as art
import single_instance
import win_shell
from drop_target import Dragged, DropEvent, DropTarget
from orca_sky import next_scene
from page_drag import PageDrag

SETTINGS_FILE = app_paths.data_file("orca_settings.json", migrate=False)
PID_FILE = app_paths.data_file("orca_widget.pid", migrate=False)

FRAME_MS = 33
NOTICE_SEC = 8              # how long a message with its "undo" stays
WATCH_MS = 15_000           # how often to look whether Orca was started or closed (no CLI call)
LIVE_MS = 2_000             # how often the board is read while that is cheap (Orca.live)
REFRESH_SEC = 60            # otherwise it is read again with the CLI after this long,
STALE_SEC = 20              # or after this long when the pointer enters the widget
MAX_PICTURES = 5            # icons that fly home when many items are dropped together
IN_FRONT_MS = 3_000         # how long the widget stays in front after a browser window was dropped on it

PROGRESS = {ob.TODO: 0.0, "in-progress": 0.5, "in-review": 0.75, ob.DONE: 1.0}         # how full the circles are
# what a row says about the AI agents of its workspace: label, look of the label, and the whole sentence
AI = {ob.ASKING: ("답 기다림", "call", "AI가 답이나 허락을 기다려요"), ob.FAILED: ("멈춤", "bad", "AI가 오류로 멈췄어요"),
      ob.WORKING: ("작업 중", "busy", "AI가 일하고 있어요"), ob.ANSWERED: ("새 답", "new", "아직 안 본 AI 답이 있어요")}
TO = {ob.TODO: "할 일로", "in-progress": "진행 중으로", "in-review": "검토 중으로", ob.DONE: "완료로"}
MENU_STYLE = {"tearoff": 0, "font": ("Malgun Gothic", 9),      # without a font Windows draws the menu in a jagged one
              "bg": "#0e2230", "fg": "#f0f4f5", "activebackground": "#264c63", "activeforeground": "#ffffff"}


@dataclass
class Notice:
    """A message that replaces the idle text for a while."""
    title: str
    detail: str = ""
    action: str = ""
    run: Optional[Callable[[], None]] = None
    alert: bool = False
    quote: bool = False         # the detail is what a bot said


class Worker:
    """Runs jobs one after another on its own thread; done(result or exception) is called on the Tk thread."""

    def __init__(self, root: tk.Tk, name: str):
        self._root = root
        self._jobs: "queue.Queue" = queue.Queue()
        threading.Thread(target=self._loop, name=name, daemon=True).start()

    def submit(self, job: Callable, done: Optional[Callable] = None):
        self._jobs.put((job, done))

    def _loop(self):
        win_shell.com_init()
        while True:
            job, done = self._jobs.get()
            try:
                result = job()
            except Exception as e:
                result = e
                if not isinstance(e, (ob.OrcaClosed, ob.OrcaError, ob.Unsupported)):
                    logger.error(f"Orca widget job failed: {e!r}")
            if done:
                call_on_tk(self._root, done, result)


def call_on_tk(root: tk.Tk, function: Callable, *args):
    """Hands a call to the Tk thread from any other thread."""
    try:
        root.after(0, function, *args)
    except (RuntimeError, tk.TclError):
        pass                                              # the widget is closing


def load_icon(path: str, size: int) -> Optional[Image.Image]:
    """Icon of a folder or file. An address card has the icon of its shortcut, or the copy made of it."""
    if ob.is_card_folder(path):
        source, saved = ob.read_card_folder(path)[1], os.path.join(path, ob.ICON)
        if source and os.path.exists(source):
            return win_shell.icon(source, size)
        if os.path.exists(saved):
            with Image.open(saved) as image:
                return image.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    return win_shell.icon(path, size)


class OrcaWidget:
    def __init__(self, root: tk.Tk, bridge: Optional[ob.Bridge] = None):
        self.root = root
        self.scale = win_shell.screen_scale()             # this process is DPI aware; saved values are logical
        self.screen = (round(root.winfo_screenwidth() / self.scale), round(root.winfo_screenheight() / self.scale))
        self.settings = self.load_settings()
        self.desktop_pinned = bool(self.settings["desktop_pinned"])
        self.always_on_top = bool(self.settings["always_on_top"]) and not self.desktop_pinned
        self.sky_ahead = self.settings["sky_ahead"]       # pictures ahead of the clock, 0..23
        self.folded = set(self.settings["folded"])        # columns of which only the heading is shown
        self.refreshed_at = -math.inf
        self.x, self.y = 0, 0
        self.motion_allowed = win_shell.animations_enabled()

        self.bridge = bridge or ob.Bridge()
        self.online = ob.is_running()
        self.view = art.View(label="Orca 브릿지")
        self.view.width, self.height = self._clamp(self.settings["width"], self.settings["height"])
        self.view.height = self.height                    # _make_room adds the bots; saved is the height without them
        self.view.bots = self._bots()
        self.painter = art.Painter()
        self.hits: list = []
        self.photo: Optional[ImageTk.PhotoImage] = None

        self.drop_target: Optional[DropTarget] = None
        self.page_drag: Optional[PageDrag] = None
        self._lower: Optional[Callable[[], None]] = None  # set while the widget is in front of a held window
        self._lower_job: Optional[str] = None
        self.dragged: Optional[Dragged] = None            # what is held over the widget right now
        self.reading: Optional[Dragged] = None            # what was just dropped, until its address is known
        self.notice: Optional[Notice] = None
        self.refused: List[ob.Unsupported] = []
        self.icons: Dict[str, Optional[Image.Image]] = {}
        self.luggage: dict = {}                           # icons and homes prepared while an item hovers
        self.entered_at = (0, 0)
        self.leaving: Dict[str, float] = {}               # row key -> when it started to fade out
        self.glow: Dict[str, float] = {}                  # row key -> when it was added
        self.ripple_until = 0.0
        self.dropped_at = self.splash_at = self.nod_at = self.shake_at = -99.0
        self.gaze = 0.0
        self.starting_until = -math.inf                   # Orca was started from here and is coming up
        self._refreshing = self._ticking = False
        self._deliveries = 0                              # jobs under way that add waiting items
        self._last_tick = 0.0
        self._press = None                                # (hit key, x_root, y_root, start values)
        self._moved = False
        self._grasp = 0.0                                 # where on its handle the scrollbar is held

        self._setup_window()
        self.orca = Worker(root, "orca-cli")              # slow: one call takes about a second
        self.shell = Worker(root, "orca-shell")           # icons, shortcuts, desktop positions
        self._events: "queue.Queue[DropEvent]" = queue.Queue()
        self._accept_drops()
        threading.Thread(target=self._relay, name="orca-drops", daemon=True).start()
        self._wake()
        self._watch()
        self.root.after(LIVE_MS, self._follow)

    # ------------------------------------------------------------------ settings
    def load_settings(self) -> dict:
        width, height = layout.default_size("orca", (art.WIDTH, art.HEIGHT))
        settings = {"x": None, "y": None, "width": width, "height": height, "always_on_top": False,
                    "desktop_pinned": False, "sky_ahead": 0, "folded": [ob.DONE]}
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                settings.update(json.load(f))
        except (OSError, ValueError):
            pass
        return settings

    def save_settings(self):
        self.settings.update(x=self.x, y=self.y, width=self.view.width, height=self.height,
                             always_on_top=self.always_on_top, desktop_pinned=self.desktop_pinned,
                             sky_ahead=self.sky_ahead, folded=sorted(self.folded))
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except OSError as e:
            logger.warn(f"Failed to save the Orca widget settings: {e}")
        layout.sync(*self.screen)

    # ------------------------------------------------------------------ window
    @staticmethod
    def _clamp(width, height):
        return max(art.MIN_W, min(art.MAX_W, round(width))), max(art.MIN_H, min(art.MAX_H, round(height)))

    def _setup_window(self):
        root, (sw, sh) = self.root, self.screen
        root.title("Orca Bridge")
        root.overrideredirect(True)
        root.configure(bg="#%02x%02x%02x" % art.KEY)
        root.attributes("-transparentcolor", "#%02x%02x%02x" % art.KEY)
        root.attributes("-topmost", self.always_on_top)
        x, y = self.settings["x"], self.settings["y"]
        if x is None or y is None:
            x, y = layout.default_position("orca", sw, sh, (max(40, sw - 1060), max(40, sh - 680)))
        self._place(max(0, min(x, sw - self.view.width)), max(0, min(y, sh - self.view.height)))
        self._make_room()
        self.label = tk.Label(root, bd=0, highlightthickness=0, bg="#%02x%02x%02x" % art.KEY)
        self.label.place(x=0, y=0)
        self.label.bind("<Motion>", self._on_motion)
        self.label.bind("<Button-1>", self._on_press)
        self.label.bind("<B1-Motion>", self._on_pull)
        self.label.bind("<ButtonRelease-1>", self._on_release)
        self.label.bind("<Button-3>", self._on_right_click)
        self.label.bind("<MouseWheel>", self._on_wheel)
        self.menu = tk.Menu(root, **MENU_STYLE)
        root.bind("<Enter>", self._on_enter)
        root.bind("<Leave>", self._on_leave)
        root.bind("<FocusIn>", self._on_focus)
        if self.desktop_pinned:
            root.after(100, self._pin)

    def _place(self, x: int, y: int):
        self.x, self.y = round(x), round(y)
        s = self.scale
        self.root.geometry(f"{round(self.view.width * s)}x{round(self.view.height * s)}"
                           f"+{round(self.x * s)}+{round(self.y * s)}")

    def _make_room(self):
        """Lets the card grow or shrink with the number of bots, so the list keeps its size. It doesn't grow behind
        the taskbar or off the screen, but upwards, unless it reached that far before."""
        height = self.height + self.view.lift
        if height != self.view.height:
            edges = math.floor(win_shell.work_bottom() / self.scale), self.screen[1]
            edge = next((edge for edge in edges if self.y + self.view.height <= edge), math.inf)
            self.view.height = height
            self._place(self.x, max(min(self.y, 0), min(self.y, edge - height)))

    def _on_screen(self, point):
        """Logical point on the card -> screen pixels."""
        return (self.x + point[0]) * self.scale, (self.y + point[1]) * self.scale

    # ------------------------------------------------------------------ drag and drop
    def _accept_drops(self):
        """Registers the window for drops, again if Tk replaced the native window (it may when attributes change)."""
        self.root.update_idletasks()
        hwnd = win_shell.top_window(self.root.winfo_id())
        if self.drop_target and self.drop_target.hwnd == hwnd:
            return
        if self.drop_target:
            self.drop_target.revoke()
        self.drop_target = DropTarget(hwnd, self._events.put, "Orca 할 일", "%1에 추가")
        self.drop_target.register()
        if self.page_drag:
            self.page_drag.hwnd = hwnd
        else:
            self.page_drag = PageDrag(hwnd, self._events.put)
            self.page_drag.start()

    def _relay(self):
        """Windows reports a drag in the middle of Tk's event handling, where no Tk call is allowed. This
        thread passes the events on as ordinary Tk events."""
        while True:
            call_on_tk(self.root, self.on_drag, self._events.get())

    def on_drag(self, event: DropEvent):
        if event.window:
            self._step_forward(event.kind)
        if event.kind == "enter":
            self.dragged, self.entered_at = event.dragged, event.point
            self.splash_at = time.perf_counter()
            if event.dragged.paths:
                self._pack(event.dragged.paths)
        else:
            self.dragged = None
            if event.kind == "drop":
                self._take(event)
        self._wake()

    def _step_forward(self, kind: str):
        """A browser window covers the widget while it is held over it, and often again once it is back. So the
        widget comes to the front meanwhile, and stays a moment to show what happened."""
        if self._lower_job:
            self.root.after_cancel(self._lower_job)
            self._lower_job = None
        if kind != "leave" and not self._lower:
            self._lower = win_shell.lift(self.drop_target.hwnd)
        if kind != "enter":
            self._lower_job = self.root.after(IN_FRONT_MS if kind == "drop" else 0, self._step_back)

    def _step_back(self):
        busy = self.reading or self._deliveries           # what happened isn't known yet
        if busy or self.view.controls and self.notice:    # or the pointer is here, maybe on its way to "undo"
            self._lower_job = self.root.after(IN_FRONT_MS if busy else 500, self._step_back)
            return
        lower, self._lower, self._lower_job = self._lower, None, None
        if lower and not self.always_on_top:              # it may have been switched on in the meantime
            lower()

    def _pack(self, paths):
        """Looks up, while the item is still held, what its flight home will need."""
        first = paths[:MAX_PICTURES]
        size = round(48 * self.scale)

        def job():
            icons = {path: load_icon(path, size) for path in first}
            try:
                return icons, win_shell.desktop_icon_centers(first)
            except OSError:                               # no desktop window, e.g. while Explorer restarts
                return icons, {}

        def done(result):
            if not isinstance(result, Exception):
                self.luggage = {path: (icon, result[1].get(path)) for path, icon in result[0].items()}

        self.shell.submit(job, done)

    def _take(self, event: DropEvent):
        self.dropped_at = time.perf_counter()
        self.notice, self.reading = None, event.dragged
        # Both wait for _pack in the same queue. Reading comes last: a drive that is gone can take seconds.
        self.shell.submit(lambda: None, lambda _: self._fly_home(event))
        self.shell.submit(lambda: self._read(event.dragged), self._accept)

    @staticmethod
    def _read(dragged: Dragged):
        items, refused = [], []
        if not dragged:                                   # a browser tab that was let go very quickly
            return items, [ob.Unsupported("페이지 주소를 못 읽었어요", "한 번 더 놓아 주세요")]
        readers = [lambda p=p: ob.read_drop(p) for p in dragged.paths] or [lambda: ob.read_link(dragged.url, dragged.title)]
        for read in readers:
            try:
                items.append(read())
            except ob.Unsupported as e:
                refused.append(e)
            except OSError as e:
                logger.warn(f"Orca widget could not read a dropped item: {e}")
                refused.append(ob.Unsupported("읽을 수 없는 항목이에요", ""))
        return items, refused

    def _accept(self, result):
        self.reading = None
        if isinstance(result, Exception):
            return self._wake()
        items, self.refused = result
        if items:
            self.bridge.enqueue(items)
            self._show_first_row()
            self.deliver()
        else:
            self._refuse()
        self._wake()

    def _fly_home(self, event: DropEvent):
        nose = self._on_screen(art.nose_position(self.view))
        passengers = []
        for path in event.dragged.paths[:MAX_PICTURES]:
            icon, home = self.luggage.get(path, (None, None))
            if icon:
                passengers.append(fly_home.Passenger(icon, event.point, nose, home or self._way_out()))
        self.luggage = {}
        if passengers and self.motion_allowed:
            self.gaze = math.copysign(0.9, passengers[0].home[0] - nose[0])
            fly_home.fly(passengers)
            self.root.after(round(fly_home.TO_NOSE * 1000), self._on_contact)
        else:
            self._on_contact()

    def _way_out(self):
        """Where an item whose place isn't on the desktop flies to: back out the side it came in."""
        cx, cy = self._on_screen((self.view.width / 2, self.view.height / 2))
        dx, dy = self.entered_at[0] - cx, self.entered_at[1] - cy
        length = math.hypot(dx, dy) or 1
        reach = 170 * self.scale
        return self.entered_at[0] + dx / length * reach, self.entered_at[1] + dy / length * reach

    def _on_contact(self):
        self.nod_at = self.splash_at = time.perf_counter()
        self._wake()

    # ------------------------------------------------------------------ board
    def deliver(self):
        """Adds the waiting items to the board. While Orca is closed they just keep waiting."""
        self.online = ob.is_running()
        if not self.online:
            return self._wake()
        self._deliveries += 1
        outcomes = []

        def report(outcome):
            outcomes.append(outcome)
            call_on_tk(self.root, self._on_outcome, outcome)

        self.orca.submit(lambda: self.bridge.deliver(report), lambda error: self._delivered(error, outcomes))

    def _on_outcome(self, outcome):
        if isinstance(outcome, ob.Change) and outcome.card.status == ob.TODO:
            self.glow[outcome.card.key] = time.perf_counter()
        self._wake()

    def _delivered(self, error, outcomes):
        self._deliveries -= 1
        self._note_state(error)
        if outcomes:
            self._announce(outcomes)
        elif isinstance(error, ob.OrcaError):
            self._fail("할 일에 넣지 못했어요", error, "다시 시도", self.deliver)
        self._wake()

    def sync_board(self):
        """Reads the board again, or adds what is waiting, which reads it too."""
        if self.bridge.pending:
            if not self._deliveries:
                self.deliver()
        elif ob.is_running() and not self._refreshing:
            self._refreshing = True
            self.orca.submit(self.bridge.refresh, self._refreshed)

    def _refreshed(self, result):
        self._refreshing = False
        was_online = self.online
        self._note_state(result)
        if isinstance(result, ob.OrcaError):
            logger.warn(f"Orca board could not be read: {result}")
        if result is not False or self.online != was_online:      # False: the board is as it was
            self._wake()

    def _note_state(self, error):
        """Every answer, or missing answer, from Orca tells whether it is running."""
        self.online = not isinstance(error, ob.OrcaClosed)
        self.refreshed_at = time.monotonic()

    def _watch(self):
        running = ob.is_running()
        if not running and self.online:
            self.online = False
            self._wake()
        elif running and (not self.online or self.bridge.pending
                          or time.monotonic() - self.refreshed_at > REFRESH_SEC):
            self.sync_board()
        if self._hour() != self.view.hour:                # a new sky
            self._wake()
        self.root.after(WATCH_MS, self._watch)

    def _hour(self) -> int:
        """The hour whose sky is shown: that of the clock, plus the pictures skipped with the "next" button."""
        return (time.localtime().tm_hour + self.sky_ahead) % 24

    def _follow(self):
        """Shows changes made in Orca within seconds. Without the open connection _watch does it, less often."""
        if self.online and self.bridge.orca.live and not self.bridge.pending:
            self.sync_board()
        self.root.after(LIVE_MS, self._follow)

    def start_orca(self):
        self.starting_until = time.monotonic() + 90
        self.show(Notice("Orca를 켜고 있어요", "켜지면 이어서 할게요"))
        self.orca.submit(ob.show_app)
        self.root.after(3000, self._watch_start)

    def _watch_start(self):
        """Looks more often than _watch while Orca is coming up."""
        if not self.online and time.monotonic() < self.starting_until:
            if ob.is_running():
                self.sync_board()
            self.root.after(3000, self._watch_start)

    def _change(self, job: Callable, done: Callable, failed: str, *keys: str):
        """Runs a change of the board; the rows `keys` fade out at once and return if it fails."""
        if not self.online:
            self.show(Notice("Orca가 꺼져 있어요", "켜진 뒤에 다시 눌러 주세요", "Orca 켜기", self.start_orca))
            return
        self.leaving.update(dict.fromkeys(keys, time.perf_counter()))

        def finish(result):
            for key in keys:
                self.leaving.pop(key, None)
            if isinstance(result, Exception):
                self._note_state(result)
                self._fail(failed, result)
            else:
                done(result)
            self._wake()

        self.orca.submit(job, finish)
        self._wake()

    def move(self, card: ob.Card, column: str):
        def done(change):
            self._light_up(change.card)
            self.show(Notice(f"{TO[column]} 옮겼어요", card.name, "되돌리기", lambda: self.undo([change])))
        self._change(lambda: self.bridge.move(card, column), done, f"{TO[column]} 옮기지 못했어요", card.key)

    def remove(self, card: ob.Card):
        self._change(lambda: self.bridge.remove(card),
                     lambda _: self.show(Notice("Orca에서 뺐어요", "원본은 그대로 있어요")),
                     "Orca에서 빼지 못했어요", card.key)

    def undo(self, changes: List[ob.Change]):
        def done(_):
            for card in filter(None, (self._card(c.card.key) for c in changes)):      # new ones are gone again
                self._light_up(card)
            self.show(Notice("되돌렸어요", self._names([c.card.name for c in changes])))
        self._change(lambda: [self.bridge.undo(change) for change in changes], done, "되돌리지 못했어요",
                     *(c.card.key for c in changes))

    def open_card(self, card: ob.Card):
        if self.online:
            ob.show_app()                                 # at once: Windows allows it only right after the click
        self._change(lambda: self.bridge.open(card), lambda _: None, "열지 못했어요")

    def open_bot(self, bot: ob.Bot):
        if self.online:
            ob.show_app()
        self._change(lambda: self.bridge.open_bot(bot), lambda _: None, "열지 못했어요")

    def open_address(self, card: ob.Card):
        """The folder in Explorer, a page in the browser; a shortcut is started itself, so it keeps its options."""
        source = ob.read_card_folder(card.path)[1]
        target = source if source and os.path.exists(source) else card.address
        try:
            win_shell.start(target)
        except OSError:
            self.show(Notice("열 수 없는 주소예요", card.address, alert=True))

    def copy_address(self, card: ob.Card):
        self.root.clipboard_clear()
        self.root.clipboard_append(card.address)
        self.show(Notice("주소를 복사했어요", art.short_address(card.address)))

    # ------------------------------------------------------------------ messages
    @staticmethod
    def _names(names: List[str]) -> str:
        return names[0] + (f" 외 {len(names) - 1}개" if len(names) > 1 else "") if names else ""

    @staticmethod
    def _titles(dragged: Dragged) -> List[str]:
        return [ob.title_of(path) for path in dragged.paths] or [dragged.title or dragged.url]

    def show(self, notice: Notice):
        self.notice = notice
        self.root.after(NOTICE_SEC * 1000, self._expire, notice)
        self._wake()

    def _expire(self, notice: Notice):
        if self.notice is notice:
            if self.view.controls and notice.action:      # the pointer is here: don't pull the button away
                self.root.after(2000, self._expire, notice)
            else:
                self.notice = None
                self._wake()

    def _fail(self, title: str, error: Exception, action: str = "", run: Optional[Callable] = None):
        if isinstance(error, ob.OrcaClosed):
            self.show(Notice("Orca가 꺼져 있어요", "켜진 뒤에 다시 눌러 주세요", "Orca 켜기", self.start_orca))
            return
        logger.error(f"{title}: {error}")
        detail = "지금 쓰고 있는 카드예요" if str(error) == ob.IN_USE else "Orca가 요청을 받지 않았어요"
        self.shake_at = time.perf_counter()
        self.show(Notice(title, detail, action, run, alert=True))

    def _refuse(self):
        first = self.refused[0]
        self.shake_at = time.perf_counter()
        self.show(Notice(first.message, first.detail if len(self.refused) == 1 else f"{len(self.refused)}개 항목", alert=True))

    def _announce(self, outcomes):
        """One message for everything that was dropped together."""
        failed = [o for o in outcomes if isinstance(o, ob.Failure)]
        changes = [o for o in outcomes if isinstance(o, ob.Change)]
        added = [c for c in changes if c.before != c.card.status]
        known = [c for c in changes if c.before == c.card.status]
        refused, self.refused = len(self.refused), []
        logger.info(f"Orca to-do: {len(added)} added, {len(known)} already there, {len(failed)} failed, {refused} refused")
        if failed:
            self.shake_at = time.perf_counter()
            items = [f.item for f in failed]

            def retry():
                self.bridge.enqueue(items)
                self.deliver()

            self.show(Notice("할 일에 넣지 못했어요", self._names([i.name for i in items]), "다시 시도", retry, alert=True))
        elif added:
            names = self._names([c.card.name for c in added])
            extra = [f"{len(known)}개는 이미 있어요"] if known else []
            extra += [f"{refused}개는 못 넣었어요"] if refused else []
            title = "할 일에 넣었어요" if len(added) == 1 else f"{len(added)}개를 할 일에 넣었어요"
            self.show(Notice(title, " · ".join(extra) or names, "되돌리기", lambda: self.undo(added)))
        else:
            for change in reversed(known):                # the first one last, so it is certainly in view
                self._light_up(change.card)
            card = known[0].card
            if len(known) == 1 and card.column != ob.TODO:
                self.show(Notice(f"이미 {ob.COLUMNS[card.column]}이에요", card.name, "할 일로 옮기기",
                                 lambda: self.move(card, ob.TODO)))
            else:
                title = "이미 할 일에 있어요" if all(c.before == ob.TODO for c in known) else "이미 Orca에 있어요"
                self.show(Notice(title, self._names([c.card.name for c in known])))

    def _message(self) -> Notice:
        """What the top of the card says right now."""
        if self.dragged is not None:
            if not self.dragged:
                return Notice("주소가 없는 항목이에요", "폴더, 바로가기, 링크를 놓으세요", alert=True)
            return Notice("놓으면 할 일에 추가", self._names(self._titles(self.dragged)))
        if self.view.hot == "pin":
            return (Notice("바탕화면에 고정됨", "누르면 옮기고 키울 수 있어요") if self.desktop_pinned
                    else Notice("바탕화면에 고정하기", "다른 창 뒤에 두고 잠가요"))
        if self.view.hot == "top":
            return Notice("항상 위에 표시" + (" 중" if self.always_on_top else ""), "다른 창에 가려지지 않아요")
        if self.reading:
            return Notice("할 일에 넣는 중이에요", self._names(self._titles(self.reading)))
        if self.notice:
            return self.notice
        if self.bridge.pending:
            names = self._names([p.item.name for p in self.bridge.pending])
            if self.online:
                return Notice("할 일에 넣는 중이에요", names)
            return Notice("Orca가 꺼져 있어요", "켜지면 자동으로 넣을게요", "Orca 켜기", self.start_orca)
        if not self.online:
            return Notice("폴더나 바로가기를 놓으세요", "Orca가 꺼져 있어도 담아 둘게요", "Orca 켜기", self.start_orca)
        kind, _, key = self.view.hot.partition(":")
        bot = self._bot(key) if kind == "bot" else None
        if bot:
            return Notice(bot.name, bot.words or self._ai(bot)[2] or "누르면 Orca에서 열려요", quote=bool(bot.words))
        card = self._card(key) if kind in ("row", "done") else None
        if card and card.column not in self.folded:
            if kind == "row":                             # the list may have no room for the address
                return Notice(card.name, self._ai(card)[2] or art.short_address(card.address))
            return Notice(f"{TO[ob.TODO if card.column == ob.DONE else ob.DONE]} 옮기기", card.name)
        return Notice("폴더나 바로가기를 놓으세요", "원본은 그대로, 주소만 할 일로 가요")

    # ------------------------------------------------------------------ rows
    def _icon(self, path: str) -> Optional[Image.Image]:
        """Cached icon; loads it in the background the first time."""
        if path and path not in self.icons:
            self.icons[path] = None

            def done(image):
                self.icons[path] = image if isinstance(image, Image.Image) else None
                self._wake()

            self.shell.submit(lambda: load_icon(path, round(22 * self.scale)), done)
        return self.icons.get(path)

    def _ai(self, card: Union[ob.Card, ob.Bot]) -> Tuple[str, str, str]:
        """Label, look and sentence for the agents of a card or bot; empty if there is nothing to tell or Orca is
        closed."""
        if not self.online or not card.ai:
            return "", "", ""
        label, tone, sentence = AI[card.ai]
        if card.ai == ob.WORKING and card.working > 1:
            return f"{label} {card.working}", tone, f"AI {card.working}개가 일하고 있어요"
        return label, tone, sentence

    def _bots(self) -> List[art.Bot]:
        """The bots that fit, the most urgent first. With more of them the last line only counts the rest."""
        known = self.online and self.refreshed_at > -math.inf                 # else only their names are
        numbers = {bot.key: i for i, bot in enumerate(self.bridge.bots)}
        bots = sorted(self.bridge.bots, key=lambda bot: ob.AI_STATES.index(bot.ai) if bot.ai else len(ob.AI_STATES))
        shown = bots if len(bots) <= art.MAX_BOTS else bots[:art.MAX_BOTS - 1]
        lines = []
        for bot in shown:
            label, tone, _ = self._ai(bot)
            lines.append(art.Bot(bot.key, bot.name, label or ("쉬는 중" if known else ""), tone, numbers[bot.key]))
        if len(bots) > len(shown):
            lines.append(art.Bot("more", f"외 {len(bots) - len(shown)}개"))
        return lines

    def _waiting(self) -> List[art.Row]:
        note = "넣는 중이에요" if self.online else "Orca가 켜지면 넣을게요"
        return [art.Row("wait:" + p.item.address, p.item.name, p.item.address, self._icon(p.item.source), note)
                for p in reversed(self.bridge.pending)]

    def _sections(self, now: float) -> List[art.Section]:
        """The board from top to bottom. Little ever is in review, so that heading is only there when needed."""
        sections, robots = [], {bot.name: i for i, bot in enumerate(self.bridge.bots)}
        for column, name in ob.COLUMNS.items():
            section = art.Section(column, name, self._waiting() if column == ob.TODO else [], column in self.folded)
            for card in self.bridge.column(column):
                fading = (now - self.leaving[card.key]) / 0.3 if card.key in self.leaving else 0.0
                if fading < 1:
                    icon = None if section.folded else self._icon(card.path)
                    glow = max(0.0, 1 - (now - self.glow.get(card.key, -9)) / 2.5)
                    section.rows.append(art.Row(card.key, card.name, card.address, icon, "", glow, fading,
                                                PROGRESS[column], *self._ai(card)[:2], robots.get(card.bot, -1)))
            if section.rows or column != "in-review":
                sections.append(section)
        return sections

    def _bot(self, key: str) -> Optional[ob.Bot]:
        return next((b for b in self.bridge.bots if b.key == key), None)

    def _card(self, key: str) -> Optional[ob.Card]:
        return next((c for c in self.bridge.cards if c.key == key), None)

    def _scroll_to(self, start: int):
        self.view.scroll = max(0, min(start, art.last_scroll(self.view)))

    def _show_first_row(self):
        self.view.scroll = 0

    def _reveal(self, *keys: str):
        """Scrolls until these rows or headings are visible; the last one wins if there isn't room for all."""
        self.view.sections = self._sections(time.perf_counter())
        for key in keys:
            self.view.scroll = art.scroll_to(self.view, key)

    def _light_up(self, card: ob.Card):
        """Shows where a card is now. After ticking one off the list stays where it is, ready for the next."""
        self.glow[card.key] = time.perf_counter()
        if card.column != ob.DONE:
            self._reveal(card.key)

    def toggle_fold(self, column: str):
        self.folded ^= {column}
        self.save_settings()
        cards = self.bridge.column(column)
        self._reveal(*([cards[-1].key] if cards else []), column)
        self._wake()

    # ------------------------------------------------------------------ drawing
    def _wake(self):
        """Draws a frame soon; the loop then runs only as long as something moves."""
        if not self._ticking:
            self._ticking = True
            self._last_tick = time.perf_counter()
            ctypes.windll.winmm.timeBeginPeriod(1)        # timers are only exact to 16 ms otherwise
            self.root.after_idle(self._tick)

    def _tick(self):
        now = time.perf_counter()
        moving = self._animate(min(0.1, now - self._last_tick), now)
        self._last_tick = now
        self.draw(now)
        if moving:
            spent = round((time.perf_counter() - now) * 1000)
            self.root.after(max(5, FRAME_MS - spent), self._tick)
        else:
            self._ticking = False
            ctypes.windll.winmm.timeEndPeriod(1)

    def _animate(self, dt: float, now: float) -> bool:
        """Advances the scene; False once everything is at rest."""
        v = self.view
        # The orca looks at what is held above it, then keeps an eye on it until it is in the list below.
        on_its_way = self.online and (self.reading or self.bridge.pending) and now - self.dropped_at < 12
        watching = bool(self.dragged is not None or on_its_way or now - self.dropped_at < 1.2)
        spy = 1.0 if watching and self.online else 0.0
        fading = any(now - t < 0.35 for t in self.leaving.values())
        self.glow = {key: t for key, t in self.glow.items() if now - t < 2.5}
        if not self.motion_allowed:
            v.spy, v.swell, v.lean, v.nod, v.splash = spy, 0.0, 0.0, 0.0, -1.0
            return watching and self.dragged is None or fading or bool(self.glow)
        splashing, rippling = now - self.splash_at < 0.9, now < self.ripple_until
        swell = 1.0 if watching or splashing else 0.3 if rippling else 0.0
        if self.dragged is not None:
            pointer = self.root.winfo_pointerx() / self.scale - self.x
            self.gaze = max(-1.0, min(1.0, (pointer - v.orca_x) / 130))
        shaking = (now - self.shake_at) / 0.6
        lean = math.sin(shaking * 19) * (1 - shaking) * 0.8 if shaking < 1 else self.gaze if watching else 0.0
        v.spy += (spy - v.spy) * (1 - math.exp(-dt * 9))
        v.swell += (swell - v.swell) * (1 - math.exp(-dt * 3))
        v.lean += (lean - v.lean) * (1 - math.exp(-dt * (30 if shaking < 1 else 8)))
        v.phase = (v.phase + dt * (1.0 + 2.6 * v.swell)) % (math.tau * 10)      # whole periods of both waves
        nod = (now - self.nod_at) / 0.3
        v.nod = 7 * math.sin(math.pi * nod) if nod < 1 else 0.0
        v.splash = (now - self.splash_at) / 0.9 if splashing and self.online else -1.0
        if abs(spy - v.spy) < 0.01:
            v.spy = spy
        at_rest = v.spy == spy and v.swell < 0.04 and abs(v.lean) < 0.02
        return bool(watching or splashing or rippling or fading or self.glow or nod < 1 or shaking < 1 or not at_rest)

    def draw(self, now: Optional[float] = None):
        v, message = self.view, self._message()
        v.bots = self._bots()
        self._make_room()
        v.sections = self._sections(time.perf_counter() if now is None else now)
        self._scroll_to(v.scroll)
        v.title, v.detail, v.action, v.alert = message.title, message.detail, message.action, message.alert
        v.quote = message.quote
        v.online, v.pinned, v.on_top = self.online, self.desktop_pinned, self.always_on_top
        v.hour = self._hour()
        image, self.hits = self.painter.update(v, self.scale)
        size = round(v.width * self.scale), round(v.height * self.scale)
        if self.photo is None or (self.photo.width(), self.photo.height()) != size:
            self.photo = ImageTk.PhotoImage(image, master=self.root)
            self.label.config(image=self.photo)
        else:
            self.photo.paste(image)                       # from the top left corner, whatever the image's size

    # ------------------------------------------------------------------ pointer
    def _hit(self, event) -> str:
        return art.hit(self.hits, event.x / self.scale, event.y / self.scale)

    def _set_hot(self, key: str):
        if key != self.view.hot:
            self.view.hot = key
            self.label.config(cursor="size_nw_se" if key == "grip" else "hand2" if key and not key.startswith("row:wait:")
                              else "arrow")
            self._wake()

    def _on_enter(self, event=None):
        if not self.view.controls:
            self.view.controls = True
            self.ripple_until = time.perf_counter() + 2.5
            if self.online and time.monotonic() - self.refreshed_at > STALE_SEC:
                self.sync_board()
            self._wake()

    def _on_leave(self, event=None):
        px, py = self.root.winfo_pointerxy()
        x, y = self._on_screen((0, 0))
        inside = 0 <= px - x < self.view.width * self.scale and 0 <= py - y < self.view.height * self.scale
        if self._press is None and not inside:
            self.view.controls = False
            self._set_hot("")
            self._wake()

    def _on_focus(self, event=None):
        """Tk makes even a passive window the active one when it is clicked."""
        if self.desktop_pinned:
            win_shell.yield_focus(self.drop_target.hwnd)

    def _on_motion(self, event):
        self._set_hot(self._hit(event))

    def _on_press(self, event):
        self._moved = False
        start = (self.view.width, self.height) if self._hit(event) == "grip" else (self.x, self.y)
        self._press = (self._hit(event), event.x_root, event.y_root, start)
        if self._press[0] == "bar":
            self._hold_bar(event.y / self.scale)

    def _on_pull(self, event):
        if self._press is None:
            return
        key, x0, y0, (a, b) = self._press
        if key == "bar":
            return self._pull_bar(event.y / self.scale)
        dx, dy = event.x_root - x0, event.y_root - y0
        if not self._moved and max(abs(dx), abs(dy)) <= 4 * self.scale:
            return
        self._moved = True
        if self.desktop_pinned:
            return
        if key == "grip":
            self.view.width, self.height = self._clamp(a + dx / self.scale, b + dy / self.scale)
            self.view.height = self.height + self.view.lift
            self._place(self.x, self.y)
            self._wake()
        else:
            self._place(a + dx / self.scale, b + dy / self.scale)

    def _hold_bar(self, y: float):
        """Takes the scrollbar's handle where it was touched; beside it, the handle comes to the pointer first."""
        top, length, _ = art.bar_span(self.view)
        self._grasp = y - top if top <= y < top + length else length / 2
        self._pull_bar(y)

    def _pull_bar(self, y: float):
        span = art.bar_span(self.view)
        if span is None:                                  # the list became shorter meanwhile
            return
        self.view.held = max(0.0, min(1.0, (y - self._grasp - self.view.list_top) / span[2]))
        self._scroll_to(round(self.view.held * art.last_scroll(self.view)))
        self._wake()

    def _on_release(self, event):
        if self._press is None:
            return
        key, self._press = self._press[0], None
        if key == "bar":
            self.view.held = None                         # the handle settles where its line is
            self._set_hot(self._hit(event))
            self._wake()
        elif self._moved:
            if self.desktop_pinned:
                self.show(Notice("바탕화면에 고정돼 있어요", "모니터 단추로 풀면 옮길 수 있어요"))
            else:
                self.save_settings()
        elif key and key == self._hit(event):
            self._click(key)
        self._on_leave()

    def _click(self, key: str):
        if key == "action":
            run, self.notice = self._message().run, None
            if run:
                run()
            self._wake()
        elif key == "pin":
            self.toggle_desktop_pin()
        elif key == "next":
            self.show_sky(next_scene(self._hour()) - time.localtime().tm_hour)
        elif key == "top":
            self.toggle_always_on_top()
        elif key == "close":
            self.quit_app()
        elif key.startswith(("row:", "done:")):
            kind, key = key.split(":", 1)
            card = self._card(key)
            if card and card.key not in self.leaving:
                if kind == "row":
                    self.open_card(card)
                else:
                    self.move(card, ob.TODO if card.column == ob.DONE else ob.DONE)
        elif key.startswith("head:"):
            self.toggle_fold(key[5:])
        elif key == "bot:more":
            ob.show_app()
        elif key.startswith("bot:"):
            bot = self._bot(key[4:])
            if bot:
                self.open_bot(bot)

    def _on_wheel(self, event):
        self._scroll_to(self.view.scroll + (-2 if event.delta > 0 else 2))
        self._wake()
        self.root.after_idle(lambda: self._set_hot(self._hit(event)))

    def _on_right_click(self, event):
        kind, _, key = self._hit(event).partition(":")
        menu = self.menu
        menu.delete(0, "end")
        card, bot = self._card(key) if kind in ("row", "done") else None, self._bot(key) if kind == "bot" else None
        waiting = next((p.item for p in self.bridge.pending if key == "wait:" + p.item.address), None)
        if card:
            menu.add_command(label="Orca에서 열기", command=lambda: self.open_card(card))
            menu.add_command(label="주소 열기", command=lambda: self.open_address(card))
            menu.add_command(label="주소 복사", command=lambda: self.copy_address(card))
            menu.add_separator()
            for column in ob.COLUMNS:
                if column != card.column:
                    menu.add_command(label=f"{TO[column]} 옮기기", command=lambda c=column: self.move(card, c))
            if self.bridge.can_remove(card):
                menu.add_command(label="Orca에서 빼기", command=lambda: self.remove(card))
            menu.add_separator()
        elif bot:
            menu.add_command(label="Orca에서 열기", command=lambda: self.open_bot(bot))
            menu.add_separator()
        elif waiting:
            menu.add_command(label="넣지 않기", command=lambda: (self.bridge.cancel(waiting), self._wake()))
            menu.add_separator()
        if self.online:
            menu.add_command(label="Orca 앞으로 가져오기", command=ob.show_app)
        else:
            menu.add_command(label="Orca 켜기", command=self.start_orca)
        if self.sky_ahead:
            menu.add_command(label="지금 시각 하늘로", command=lambda: self.show_sky(0))
        menu.add_command(label="새로 고침", command=self.sync_board)
        menu.add_command(label="위젯 종료", command=self.quit_app)
        with win_shell.borrowed_focus():
            menu.tk_popup(event.x_root, event.y_root)     # returns when the menu is closed
        self.root.after(200, self._on_leave)

    # ------------------------------------------------------------------ toggles
    def _pin(self):
        desktop_pin.set_desktop_pin(self.root, self.desktop_pinned)
        self._accept_drops()
        win_shell.set_passive(self.drop_target.hwnd, self.desktop_pinned)
        self._on_focus()

    def toggle_desktop_pin(self):
        self.desktop_pinned = not self.desktop_pinned
        if self.desktop_pinned:
            self.always_on_top = False
        self._pin()
        self.save_settings()
        self._wake()

    def toggle_always_on_top(self):
        self.always_on_top = not self.always_on_top
        if self.always_on_top and self.desktop_pinned:
            self.desktop_pinned = False
            self._pin()
        self.root.attributes("-topmost", self.always_on_top)
        self._accept_drops()
        self.save_settings()
        self._wake()

    def show_sky(self, ahead: int):
        """Shows the picture `ahead` hours after the clock's; it still moves on with every hour."""
        self.sky_ahead = ahead % 24
        self.save_settings()
        self._wake()

    def quit_app(self):
        self.save_settings()
        self.page_drag.stop()
        self.drop_target.revoke()
        self.root.destroy()
        sys.exit(0)


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(1)        # draw at the screen's real resolution
    ob.leave_agent_session()
    single_instance.ensure(PID_FILE)
    root = tk.Tk()
    OrcaWidget(root)
    root.mainloop()


if __name__ == "__main__":
    main()
