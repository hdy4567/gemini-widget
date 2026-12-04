"""🍅 포모도로 + 오늘 커밋 수 — split-flap timer; click to start/pause, ↺ to reset."""
import time

from . import base
from .base import AMBER, DIM, GREEN, LINE, MUTED, RED, TEXT

FOCUS_SEC = 25 * 60
BREAK_SEC = 5 * 60
GIT_REFRESH_SEC = 60


class PomodoroPanel(base.Panel):
    key = "pomodoro"
    label = "포모도로"
    interval_ms = 1_000

    def __init__(self):
        super().__init__()
        self.mode = "focus"
        self.length = FOCUS_SEC
        self.remaining = float(FOCUS_SEC)
        self.running = False
        self.last_tick = time.time()
        self.rounds = 0
        self._commits = None
        self._commits_at = 0.0

    def _tick(self):
        now = time.time()
        if self.running:
            self.remaining -= now - self.last_tick
            if self.remaining <= 0:
                if self.mode == "focus":
                    self.rounds += 1
                self.mode = "break" if self.mode == "focus" else "focus"
                self.length = BREAK_SEC if self.mode == "break" else FOCUS_SEC
                self.remaining = float(self.length)
        self.last_tick = now

    def collect(self):
        self._tick()
        if time.time() - self._commits_at > GIT_REFRESH_SEC:
            try:
                email = base.run(["git", "config", "user.email"], cwd=base.REPO_ROOT).strip()
                out = base.run(["git", "log", "--all", "--since=midnight", f"--author={email}", "--oneline"],
                               cwd=base.REPO_ROOT)
                self._commits = len([ln for ln in out.splitlines() if ln.strip()])
            except Exception:
                self._commits = None
            self._commits_at = time.time()
        return {"mode": self.mode, "remaining": max(0, self.remaining), "length": self.length,
                "running": self.running, "rounds": self.rounds, "commits": self._commits}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        focus = data["mode"] == "focus"
        accent = RED if focus else GREEN
        base.title(d, w, self.label, "집중 25분 · 휴식 5분", accent=accent)

        state = ("집중" if focus else "휴식") + (" 중" if data["running"] else " · 일시정지")
        d.text((w / 2, 46), state, font=base.ko(11, True), fill=accent, anchor="mm")

        # split-flap MM:SS
        sec = int(round(data["remaining"]))
        digits = f"{sec // 60:02d}{sec % 60:02d}"
        tw, th, gap = 50, 70, 6
        total = tw * 4 + gap * 3 + 18
        x = (w - total) / 2
        y0 = 62
        for i, ch in enumerate(digits):
            d.rounded_rectangle((x, y0, x + tw, y0 + th), radius=6, fill=(34, 38, 50))
            d.rectangle((x, y0 + th / 2, x + tw, y0 + th), fill=(28, 32, 44))
            d.text((x + tw / 2, y0 + th / 2 + 2), ch, font=base.num(46, "Bold"), fill=TEXT, anchor="mm")
            d.line((x, y0 + th / 2, x + tw, y0 + th / 2), fill=(12, 14, 20), width=2)
            x += tw + gap
            if i == 1:
                d.text((x + 3, y0 + th / 2), ":", font=base.num(36, "Bold"), fill=MUTED, anchor="mm")
                x += 18

        done = 1 - data["remaining"] / max(1, data["length"])
        base.bar(d, (24, 150, w - 24, 156), done, accent)

        # bottom stats
        commits = "—" if data["commits"] is None else str(data["commits"])
        stats = [("오늘 커밋", commits, AMBER), ("완료 세트", str(data["rounds"]), accent)]
        cw = (w - 28 - 8) / 2
        for i, (lbl, val, col) in enumerate(stats):
            x0 = 14 + i * (cw + 8)
            d.rounded_rectangle((x0, 172, x0 + cw, 226), radius=10, fill=(24, 30, 44), outline=LINE)
            d.text((x0 + 12, 188), lbl, font=base.ko(9), fill=MUTED, anchor="lm")
            d.text((x0 + 12, 210), val, font=base.num(22, "Bold"), fill=col, anchor="lm")

        # controls
        btn = "⏸ 일시정지" if data["running"] else "▶ 시작"
        d.rounded_rectangle((14, h - 42, w - 66, h - 14), radius=14, fill=accent + (40,), outline=accent)
        d.text(((14 + w - 66) / 2, h - 28), btn, font=base.ko(11, True), fill=accent, anchor="mm")
        d.rounded_rectangle((w - 58, h - 42, w - 14, h - 14), radius=14, outline=LINE)
        d.text((w - 36, h - 28), "↺", font=base.sym(14), fill=DIM, anchor="mm")
        self.hits = [((w - 58, h - 42, w - 14, h - 14), "reset"), ((0, 0, w, h), "toggle")]
        return base.finish(img)

    def on_click(self, x, y, data):
        self._tick()
        if self.hit(x, y) == "reset":
            self.running = False
            self.mode, self.length = "focus", FOCUS_SEC
            self.remaining = float(FOCUS_SEC)
        else:
            self.running = not self.running
        self.last_tick = time.time()
        return True
