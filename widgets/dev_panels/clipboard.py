"""📋 클립보드 히스토리 — last 10 copied texts (memory only, never written to disk); click to copy again."""
import re
import time

import pyperclip

from . import base
from .base import AMBER, DIM, LINE, MUTED, PINK, SKY, TEXT

MAX_ITEMS = 30
CODE_HINT = re.compile(r"[{};=()<>\[\]]|^\s*(def|class|import|from|const|let|var|function|git|cd|python)\b", re.M)
URL_HINT = re.compile(r"^https?://", re.I)


SECRET_PREFIX = re.compile(r"^(sk-|ghp_|gho_|github_pat_|xox[bp]-|AKIA|AIza|ya29\.|eyJ|AQ\.)")


def looks_secret(text: str) -> bool:
    """Long single token mixing letters and digits (API keys, OAuth tokens, passwords)."""
    t = text.strip()
    if SECRET_PREFIX.match(t):
        return True
    if len(t) < 20 or any(c.isspace() for c in t) or URL_HINT.match(t):
        return False
    return any(c.isdigit() for c in t) and any(c.isalpha() for c in t) and not t.isdigit()


def kind_of(text: str) -> str:
    t = text.strip()
    if looks_secret(t):
        return "secret"
    if URL_HINT.match(t):
        return "url"
    if CODE_HINT.search(t):
        return "code"
    return "text"


KIND_STYLE = {"code": ("코드", PINK), "url": ("링크", SKY), "text": ("글", AMBER), "secret": ("비밀", DIM)}


class ClipboardPanel(base.Panel):
    key = "clipboard"
    label = "클립보드"
    interval_ms = 1_000

    def __init__(self):
        super().__init__()
        self.items = []          # [(text, ts)] newest first — kept in memory only
        self._last = None

    def collect(self):
        try:
            cur = pyperclip.paste()
        except Exception:
            cur = None
        if cur and cur != self._last and cur.strip():
            self.items = [(t, ts) for t, ts in self.items if t != cur]
            self.items.insert(0, (cur, time.time()))
            del self.items[MAX_ITEMS:]
        self._last = cur
        return {"items": list(self.items)}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        items = data["items"]
        base.title(d, w, self.label, "메모리에만 보관 · 저장 안 함", accent=PINK)
        self.hits = []
        if not items:
            d.text((w / 2, h / 2 - 6), "아직 복사한 게 없어요", font=base.ko(12, True), fill=TEXT, anchor="mm")
            d.text((w / 2, h / 2 + 16), "Ctrl+C 하면 여기 쌓여요", font=base.ko(9), fill=MUTED, anchor="mm")
            return base.finish(img)
        y = 34
        row_h = 24
        list_bottom = h - 18
        start, end = base.list_window(self, "clips", len(items), (list_bottom - y) // row_h, (0, y, w, list_bottom))
        base.scrollbar(d, w - 8, y, list_bottom - 4, start, end - start, len(items))
        for i in range(start, end):
            text, ts = items[i]
            k = kind_of(text)
            tag, col = KIND_STYLE[k]
            top = i == 0
            d.rounded_rectangle((12, y, w - 12, y + row_h - 3), radius=7,
                                fill=col + (36,) if top else (24, 30, 44), outline=col if top else LINE)
            d.text((20, y + 10), tag, font=base.ko(8, True), fill=col, anchor="lm")
            first = text.strip().splitlines()[0] if text.strip() else ""
            lines = len(text.strip().splitlines())
            f = base.mono(10) if k in ("code", "url") else base.ko(9)
            if k == "secret":            # never paint tokens/passwords on the desktop
                first = f"{first[:3]}•••••••• ({len(text.strip())}자, 가림)"
            preview = base.fit(d, first, f, w - 120)
            d.text((48, y + 10), preview, font=f, fill=TEXT, anchor="lm")
            meta = f"+{lines - 1}줄" if lines > 1 else base.ago(ts)
            d.text((w - 20, y + 10), meta, font=base.ko(8), fill=MUTED, anchor="rm")
            self.hits.append(((12, y, w - 12, y + row_h - 3), i))
            y += row_h
        d.text((14, h - 9), "클릭하면 다시 복사", font=base.ko(8), fill=DIM, anchor="lm")
        base.more_hint(d, w - 14, h - 9, start, end, len(items))
        return base.finish(img)

    def on_click(self, x, y, data):
        idx = self.hit(x, y)
        if idx is None or idx >= len(self.items):
            return False
        text, _ = self.items.pop(idx)
        self.items.insert(0, (text, time.time()))
        self._last = text
        try:
            pyperclip.copy(text)
        except Exception:
            pass
        return True
