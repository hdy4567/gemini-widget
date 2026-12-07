"""dev_review_overlay.py - Figma-style click-to-review for Tkinter apps. DEV ONLY.

Skill: storyboard-to-screen-review v3.1.0. Copy this file verbatim; do not retype it.

Install only when DEV_REVIEW=1, so the production app never imports this module:

    import os
    if os.environ.get("DEV_REVIEW") == "1":
        from dev_review_overlay import DevReviewOverlay
        DevReviewOverlay(root)

Use: Ctrl+Alt+Shift+R toggles review mode -> click a widget -> comment (Ctrl+Enter saves) -> Esc leaves.
Pins: clipboard (Markdown) + <project>/.review/pins.md and pins.jsonl.
Spec ID slot: the widget name, e.g. ttk.Button(frame, name="scr01_btn_submit", text="...").
Tk widget names cannot start with an upper-case letter, so use lower case + underscores.
Limitation: canvas item bindings (canvas.tag_bind) are not blocked while review mode is ON.
v3: Ctrl+Alt+Shift+T toggles the label view ("scr01_btn_submit" -> "SCR01-BTN-SUBMIT · 주문하기" over each named
widget, from <project>/.review/spec-map.tsv made by build-spec-map.py). Pins get specLabel / specBehavior.
Clicks on a label are passed to the widget under it. Rules: references/spec-labels-and-mentions.md.
Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
"""
import datetime
import inspect
import json
import os
import re
import sys
import tkinter as tk
from tkinter import messagebox, ttk

SENTINEL = "VISUAL_REVIEW_OVERLAY_SENTINEL"
VERSION = "3.1.0"
TAG = "DevReviewOverlay"
OWN_PREFIX = "devreview_"
ACCENT = "#ff3b6b"
_SPEC = re.compile(r"^(?:IDC_|IDD_)?((?:SCR\d{2,3}|CMN)(?:[-_][A-Z0-9]+){2,})$", re.IGNORECASE)
_INPUT_CLASSES = {"Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox"}
_SKIP_CLASSES = {"Menu"}
_KNOWN_KEYS = [
    "pinId", "status", "platform", "comment", "specId", "specIdAttr", "specIdFrom", "specIndex", "nativeId",
    "componentHint", "framework", "source", "selector", "window", "route", "url", "title", "tag", "role",
    "textSnippet", "boundingBox", "units", "screenRect", "dpiScale", "pagePosition", "viewport", "clickPoint",
    "uiState", "createdAt", "updatedAt", "overlayVersion",
]


LABEL_BG = "#1d4ed8"
LABEL_LINE = "#2563eb"
LABEL_MISSING = "#475569"
LABEL_MAX = 300
LABEL_TEXT_MAX = 24


def load_spec_map(path):
    """build-spec-map.py TSV -> {ID: {"kind", "label", "behavior", "screen"}} (first occurrence wins)."""
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            c = line.split("\t") + [""] * 5
            sid = to_spec_id(c[0]) or c[0].strip().upper().replace("_", "-")
            if sid and sid not in out:
                out[sid] = {"kind": c[1], "label": c[2], "behavior": c[3], "screen": c[4]}
    return out


def label_text(sid, entry):
    if entry is None:
        return f"{sid} ?"
    return f"{sid} · {_clip(entry['label'], LABEL_TEXT_MAX)}" if entry.get("label") else sid


def to_spec_id(native):
    """scr01_btn_submit / SCR01_BTN_SUBMIT / IDC_SCR01_BTN_SUBMIT / SCR01-BTN-SUBMIT -> SCR01-BTN-SUBMIT, else None."""
    if not native:
        return None
    m = _SPEC.match(str(native).strip())
    return m.group(1).upper().replace("_", "-") if m else None


def _clip(text, limit=80):
    if text is None:
        return None
    t = re.sub(r"\s+", " ", str(text)).strip()
    if not t:
        return None
    return t[: limit - 1] + "…" if len(t) > limit else t


def _code(s):
    return f"`{s}`" if "`" not in s else f"`` {s} ``"


def _scalar(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    return str(v)


def _box(b):
    if not isinstance(b, dict):
        return None
    return f"x {_scalar(b.get('x'))}, y {_scalar(b.get('y'))}, w {_scalar(b.get('width'))}, h {_scalar(b.get('height'))}"


def markdown_header(platform):
    return (
        "# Visual UI Review Feedback\n\n"
        f"> DevReviewOverlay v{VERSION} · platform: {platform} · newest pin at the bottom"
        " · status: open / resolved / wontfix / needs-info\n"
        "> How to resolve: grep the `specId` (also its native form, review-contract §2) → open `source` → "
        "fall back to `selector` / `textSnippet`. Record each pinId in QA-REVIEW.md.\n"
    )


def markdown_section(p):
    out = [f"\n## {p.get('pinId') or 'R-???'} · {p.get('specId') or p.get('tag') or 'element'} · {p.get('status') or 'open'}"]
    comment = str(p.get("comment") or "").replace("\r\n", "\n")
    if "\n" not in comment:
        out.append(f"- **comment**: {comment}")
    else:
        out.append("- **comment**:")
        out.extend(f"  > {line}" for line in comment.split("\n"))
    info = [str(x) for x in (p.get("specIdAttr"), p.get("specIdFrom")) if x]
    if p.get("specIndex") is not None:
        info.append(f"index {p['specIndex']}")
    spec = p.get("specId")
    out.append(f"- **specId**: {_code(spec) + (' (' + ', '.join(info) + ')' if info else '') if spec else '(none)'}")
    if p.get("nativeId"):
        out.append(f"- **nativeId**: {_code(p['nativeId'])}")
    hint = p.get("componentHint")
    out.append(f"- **componentHint**: {_code(hint) if hint else '(none)'}" + (f" ({p['platform']})" if p.get("platform") else ""))
    if p.get("source"):
        out.append(f"- **source**: {_code(p['source'])}")
    out.append(f"- **selector**: {_code(p['selector']) if p.get('selector') else '(none)'}")
    if p.get("window"):
        out.append(f"- **window**: {p['window']}")
    snippet = p.get("textSnippet")
    out.append(f"- **textSnippet**: {json.dumps(snippet, ensure_ascii=False) if snippet else '(none)'}")
    box = _box(p.get("boundingBox"))
    if box:
        out.append(f"- **boundingBox**: {box} ({p.get('units') or 'px'}, relative to the window client area)")
    screen = _box(p.get("screenRect"))
    if screen:
        dpi = f", dpiScale {_scalar(p['dpiScale'])}" if p.get("dpiScale") is not None else ""
        out.append(f"- **screenRect**: {screen} (physical px{dpi})")
    cp = p.get("clickPoint")
    if isinstance(cp, dict):
        out.append(f"- **clickPoint**: {_scalar(cp.get('xPct'))}% / {_scalar(cp.get('yPct'))}% of the element")
    state = p.get("uiState")
    if isinstance(state, dict) and state:
        out.append("- **uiState**: " + ", ".join(f"{k}={_scalar(v)}" for k, v in state.items()))
    for k, v in p.items():
        if v is None or k in _KNOWN_KEYS:
            continue
        if isinstance(v, str):
            out.append(f"- **{k}**: {v.replace(chr(13), ' ').replace(chr(10), ' ')}")
        elif isinstance(v, (list, tuple)):
            out.append(f"- **{k}**: " + "; ".join(str(x) for x in v))
        else:
            out.append(f"- **{k}**: {json.dumps(v, ensure_ascii=False)}")
    return "\n".join(out) + "\n"


class DevReviewOverlay:
    """Click-to-review for a Tk app. One instance per Tk root."""

    def __init__(self, root, project_root=None, ask_comment=None):
        """ask_comment(pin_dict) -> str | None replaces the comment dialog (tests, automation)."""
        self.root = root
        self.active = False
        self._suspended = False
        self._project_root = project_root
        self._ask_comment = ask_comment
        self._hl = {}
        self._toasts = {}
        self._hover = None
        self._retag_job = None
        self._watch_job = None
        self.labels_on = False
        self._labels = {}  # toplevel -> list of label parts
        self._label_job = None
        self._label_fwd = None
        self._more_label = None
        self._spec = {}
        self._spec_stamp = None
        root.bind_class(TAG, "<ButtonPress>", self._on_press)
        root.bind_class(TAG, "<ButtonRelease>", self._block)
        root.bind_class(TAG, "<B1-Motion>", self._block)
        root.bind_class(TAG, "<Motion>", self._on_motion)
        root.bind_class(TAG, "<KeyPress-Escape>", self._on_escape)
        for seq in ("<Control-Alt-Shift-KeyPress-R>", "<Control-Alt-Shift-KeyPress-r>"):
            root.bind_class(TAG, seq, self._on_hotkey)  # while ON: handled before the app sees it
            root.bind_all(seq, self._on_hotkey, add="+")  # while OFF: reaches the "all" tag
        for seq in ("<Control-Alt-Shift-KeyPress-T>", "<Control-Alt-Shift-KeyPress-t>"):
            root.bind_class(TAG, seq, self._on_label_hotkey)
            root.bind_all(seq, self._on_label_hotkey, add="+")
        print(f"[{SENTINEL}] Tk review overlay v{VERSION} installed. Ctrl+Alt+Shift+R toggles review mode. "
              f"Pins: {os.path.join(self.project_root(), '.review')}")

    # ---------- public ----------
    def enable(self):
        if self.active:
            return
        self.active = True
        self._retag()
        self._schedule_retag()
        self._schedule_watch()
        self._toast(self.root, "리뷰 모드 ON — 위젯을 클릭하세요 (Esc: 끄기)")

    def disable(self):
        self.active = False
        if self._retag_job is not None:
            try:
                self.root.after_cancel(self._retag_job)
            except tk.TclError:
                pass
            self._retag_job = None
        if self._watch_job is not None:
            try:
                self.root.after_cancel(self._watch_job)
            except tk.TclError:
                pass
            self._watch_job = None
        self._untag()
        self._hover = None
        self._hide_highlight()

    def toggle(self):
        if self.active:
            self.disable()
        else:
            self.enable()

    # ---------- v3: spec map + label view ----------
    def spec_map_path(self):
        env = os.environ.get("DEV_REVIEW_SPEC_MAP")
        return env if env and os.path.isfile(env) else os.path.join(self.project_root(), ".review", "spec-map.tsv")

    def spec_map(self):
        """The spec map, re-read when the file changed. Missing file -> {} (labels show the ID only)."""
        path = self.spec_map_path()
        try:
            stamp = os.path.getmtime(path)
        except OSError:
            self._spec, self._spec_stamp = {}, None
            return self._spec
        if stamp != self._spec_stamp:
            try:
                self._spec = load_spec_map(path)
            except (OSError, UnicodeDecodeError):
                self._spec = {}
            self._spec_stamp = stamp
        return self._spec

    def show_labels(self, on=True):
        self.labels_on = bool(on)
        if self.labels_on:
            self.spec_map()
            self._render_labels()
        else:
            if self._label_job is not None:
                try:
                    self.root.after_cancel(self._label_job)
                except tk.TclError:
                    pass
                self._label_job = None
            for parts in list(self._labels.values()) + [[self._more_label] if self._more_label else []]:
                for p in parts:
                    try:
                        p.destroy()
                    except tk.TclError:
                        pass
            self._labels = {}
            self._more_label = None

    def toggle_labels(self):
        self.show_labels(not self.labels_on)

    def _on_label_hotkey(self, event=None):
        if self._suspended:
            return None
        self.toggle_labels()
        return "break"

    def _label_targets(self):
        """[(toplevel, widget, spec_id)] for visible widgets that own a spec ID, plus the total count."""
        found, total = [], 0
        for w in self._widgets():
            try:
                if self._is_own(w):
                    continue
                sid = to_spec_id(w.winfo_name())
                if not sid or not w.winfo_viewable() or w.winfo_width() <= 1 or w.winfo_height() <= 1:
                    continue
                top = w.winfo_toplevel()
                x, y = w.winfo_rootx() - top.winfo_rootx(), w.winfo_rooty() - top.winfo_rooty()
                if x + w.winfo_width() < 0 or y + w.winfo_height() < 0 or x > top.winfo_width() or y > top.winfo_height():
                    continue
            except tk.TclError:
                continue
            total += 1
            if len(found) < LABEL_MAX:
                found.append((top, w, sid))
        return found, total

    def _label_parts(self, top, n):
        parts = self._labels.setdefault(top, [])
        while len(parts) < n * 5:
            i = len(parts) // 5
            new = [tk.Frame(top, name=f"{OWN_PREFIX}lbl{i}_{k}", bg=LABEL_LINE, bd=0, highlightthickness=0) for k in range(4)]
            new.append(tk.Label(top, name=f"{OWN_PREFIX}lbl{i}_t", bg=LABEL_BG, fg="white", bd=0, padx=3, pady=0,
                                font=("Segoe UI", 8, "bold")))
            for p in new:
                for seq in ("<ButtonPress>", "<ButtonRelease>"):
                    p.bind(seq, self._forward_click)
            parts.extend(new)
        return parts

    def _forward_click(self, event):
        """Labels sit on top of the app: hand the click to the widget under the pointer."""
        tag = event.widget
        if str(event.type) in ("ButtonPress", "4"):
            try:
                self._label_fwd = self._widget_at(tag.winfo_toplevel(), event.x_root, event.y_root)
            except tk.TclError:
                self._label_fwd = None
        target = self._label_fwd
        if target is not None:
            try:
                x, y = event.x_root - target.winfo_rootx(), event.y_root - target.winfo_rooty()
                kind = "ButtonPress" if str(event.type) in ("ButtonPress", "4") else "ButtonRelease"
                target.event_generate(f"<{kind}-{event.num}>", x=x, y=y)
            except tk.TclError:
                pass
        if str(event.type) not in ("ButtonPress", "4"):
            self._label_fwd = None
        return "break"

    def _widget_at(self, top, x_root, y_root):
        """Innermost app widget (not ours) under a screen point, found from widget geometry."""
        cur, found = top, None
        while cur is not None:
            nxt = None
            try:
                kids = cur.winfo_children()
            except tk.TclError:
                break
            for c in reversed(kids):  # later children are usually on top
                try:
                    if self._is_own(c) or isinstance(c, (tk.Toplevel, tk.Menu)) or not c.winfo_viewable():
                        continue
                    x, y = c.winfo_rootx(), c.winfo_rooty()
                    if x <= x_root < x + c.winfo_width() and y <= y_root < y + c.winfo_height():
                        nxt = c
                        break
                except tk.TclError:
                    continue
            if nxt is None:
                break
            found = cur = nxt
        return found if found is not None else top

    def _render_labels(self):
        self._label_job = None
        if not self.labels_on:
            return
        spec = self.spec_map()
        found, total = self._label_targets()
        per_top = {}
        for top, w, sid in found:
            per_top.setdefault(top, []).append((w, sid))
        for top in list(self._labels.keys()):
            if top not in per_top:
                per_top[top] = []
        for top, items in per_top.items():
            try:
                parts = self._label_parts(top, len(items))
            except tk.TclError:
                continue
            for i in range(len(parts) // 5):
                north, west, east, south, tag = parts[i * 5:(i + 1) * 5]
                if i >= len(items):
                    for p in (north, west, east, south, tag):
                        p.place_forget()
                    continue
                w, sid = items[i]
                entry = spec.get(sid) if spec else {}  # no spec-map file: plain ID, no "?" (contract section 1)
                color = LABEL_LINE if entry is not None else LABEL_MISSING
                try:
                    x, y = w.winfo_rootx() - top.winfo_rootx(), w.winfo_rooty() - top.winfo_rooty()
                    wd, ht = w.winfo_width(), w.winfo_height()
                    for p in (north, west, east, south):
                        p.configure(bg=color)
                    north.place(x=x, y=y, width=wd, height=1)
                    south.place(x=x, y=y + ht - 1, width=wd, height=1)
                    west.place(x=x, y=y, width=1, height=ht)
                    east.place(x=x + wd - 1, y=y, width=1, height=ht)
                    tag.configure(text=label_text(sid, entry), bg=LABEL_BG if entry is not None else LABEL_MISSING)
                    th = tag.winfo_reqheight()
                    tag.place(x=x, y=y - th if y - th >= 0 else y)
                    for p in (north, west, east, south, tag):
                        p.lift()
                except tk.TclError:
                    pass
        more = total - len(found)
        try:
            extra = self._more_label
            if more > 0:
                if extra is None or not extra.winfo_exists():
                    extra = tk.Label(self.root, name=f"{OWN_PREFIX}lblmore", bg=LABEL_BG, fg="white", padx=4)
                    self._more_label = extra
                extra.configure(text=f"+{more}")
                extra.place(x=4, rely=1.0, y=-4, anchor="sw")
                extra.lift()
            elif extra is not None:
                extra.place_forget()
        except tk.TclError:
            pass
        self._label_job = self.root.after(500, self._render_labels)

    # ---------- bindtags ----------
    def _widgets(self):
        stack = [self.root]
        while stack:
            w = stack.pop()
            yield w
            try:
                stack.extend(w.winfo_children())
            except tk.TclError:
                pass

    @staticmethod
    def _is_own(w):
        return any(part.startswith(OWN_PREFIX) for part in str(w).split("."))

    def _retag(self):
        for w in self._widgets():
            try:
                if self._is_own(w) or w.winfo_class() in _SKIP_CLASSES:
                    continue
                tags = w.bindtags()
                if not tags or tags[0] != TAG:
                    w.bindtags((TAG,) + tuple(t for t in tags if t != TAG))
            except tk.TclError:
                pass

    def _untag(self):
        for w in self._widgets():
            try:
                tags = w.bindtags()
                if TAG in tags:
                    w.bindtags(tuple(t for t in tags if t != TAG))
            except tk.TclError:
                pass

    def _schedule_retag(self):
        def tick():
            self._retag_job = None
            if not self.active:
                return
            if not self._suspended:
                self._retag()  # widgets created after review mode was turned ON
            self._schedule_retag()

        self._retag_job = self.root.after(1000, tick)

    def _schedule_watch(self):
        """Every 200 ms: hide the border when the hovered widget (or its window) is hidden, destroyed or navigated away."""
        def tick():
            self._watch_job = None
            if not self.active:
                return
            w = self._hover
            if w is not None and not self._suspended:
                try:
                    gone = not w.winfo_exists() or not w.winfo_ismapped() or not w.winfo_viewable()
                except tk.TclError:
                    gone = True
                if gone:
                    self._hover = None
                    self._hide_highlight()
            self._schedule_watch()

        self._watch_job = self.root.after(200, tick)

    # ---------- events ----------
    def _widget_of(self, event):
        w = event.widget
        if isinstance(w, str):  # widget created on the Tcl side
            try:
                w = self.root.nametowidget(w)
            except (KeyError, tk.TclError):
                return None
        return w

    def _block(self, event):
        if self._suspended or not self.active:
            return None
        return "break"

    def _on_press(self, event):
        if self._suspended or not self.active:
            return None
        w = self._widget_of(event)
        if w is not None and getattr(event, "num", 1) == 1:
            x, y = event.x, event.y
            self.root.after_idle(lambda: self._pick(w, x, y))
        return "break"  # the widget never sees the press: no command, focus change or drag

    def _on_motion(self, event):
        if self._suspended or not self.active:
            return None
        w = self._widget_of(event)
        if w is not None and w is not self._hover:
            self._hover = w
            self._show_highlight(w)
        return None

    def _on_escape(self, event):
        if self._suspended or not self.active:
            return None
        self.disable()
        return "break"

    def _on_hotkey(self, event=None):
        if self._suspended:
            return None
        self.toggle()
        return "break"

    # ---------- pin ----------
    def build_pin(self, w, x=None, y=None):
        pin = {"pinId": None, "status": "open", "platform": "tkinter", "comment": None}
        chain = []
        cur = w
        while cur is not None:
            chain.append(cur)
            cur = getattr(cur, "master", None)
        spec = native = None
        owner_at = -1
        for i, c in enumerate(chain):
            s = to_spec_id(c.winfo_name())
            if s:
                spec, native, owner_at = s, c.winfo_name(), i
                break
        pin["specId"] = spec
        if spec:
            pin["specIdAttr"] = "name"
            pin["specIdFrom"] = "self" if owner_at == 0 else "ancestor"
        cls = w.winfo_class()
        item = None
        if cls == "Listbox" and y is not None and w.size() > 0:
            idx = w.nearest(y)
            if 0 <= idx < w.size():
                pin["specIndex"] = str(idx)
        elif cls == "Treeview" and y is not None:
            item = w.identify_row(y) or None
            if item:
                pin["specIndex"] = str(w.index(item))
        own_name = w.winfo_name()
        pin["nativeId"] = native or (own_name if not own_name.startswith("!") else None)
        names = [cls if type(w).__module__.startswith("tkinter") else f"{type(w).__name__}({cls})"]
        for c in chain[1:]:
            if len(names) >= 3:
                break
            if not type(c).__module__.startswith("tkinter"):
                names.append(type(c).__name__)
        pin["componentHint"] = " < ".join(names)
        pin["source"] = self._source_of(chain)
        pin["selector"] = str(w)
        top = w.winfo_toplevel()
        try:
            title = top.title()
        except tk.TclError:
            title = ""
        pin["window"] = f'"{title}" ({type(top).__name__})'
        pin["textSnippet"] = self._text_of(w, cls, pin.get("specIndex"), item)
        width, height = w.winfo_width(), w.winfo_height()
        pin["boundingBox"] = {"x": w.winfo_rootx() - top.winfo_rootx(), "y": w.winfo_rooty() - top.winfo_rooty(),
                              "width": width, "height": height}
        pin["units"] = "px"
        pin["screenRect"] = {"x": w.winfo_rootx(), "y": w.winfo_rooty(), "width": width, "height": height}
        try:
            pin["dpiScale"] = round(w.winfo_fpixels("1i") / 96.0, 2)
        except tk.TclError:
            pass
        if x is not None and y is not None and width > 0 and height > 0:
            pin["clickPoint"] = {"xPct": round(min(1.0, max(0.0, x / width)) * 100, 1),
                                 "yPct": round(min(1.0, max(0.0, y / height)) * 100, 1)}
        pin["uiState"] = self._state_of(w, cls)
        entry = self.spec_map().get(spec) if spec else None
        if entry:
            if entry.get("label"):
                pin["specLabel"] = entry["label"]
            if entry.get("behavior"):
                pin["specBehavior"] = entry["behavior"]
        return pin

    def _source_of(self, chain):
        for c in chain:
            klass = type(c)
            if klass.__module__.split(".")[0] in ("tkinter", "_tkinter"):
                continue
            try:
                path = inspect.getsourcefile(klass)
                line = inspect.getsourcelines(klass)[1]
            except (TypeError, OSError):
                continue
            if path:
                return f"{self._relative(path)}:{line} ({klass.__name__})"
        return None

    @staticmethod
    def _text_of(w, cls, index, item):
        if cls in _INPUT_CLASSES:
            try:
                show = str(w.cget("show"))
            except tk.TclError:
                show = ""
            return f"[{cls}{':password' if show else ''}]"  # never read typed values
        try:
            if cls == "Listbox" and index is not None:
                return _clip(w.get(int(index)))
            if cls == "Treeview" and item:
                return _clip(w.item(item, "text"))
        except tk.TclError:
            return None
        text = ""
        try:
            var = str(w.cget("textvariable"))
            text = w.getvar(var) if var else w.cget("text")
        except tk.TclError:
            try:
                text = w.cget("text")
            except tk.TclError:
                text = ""
        if isinstance(text, (tuple, list)):
            text = " ".join(str(t) for t in text)
        result = _clip(text)
        if result is None and cls in ("Tk", "Toplevel"):
            try:
                result = _clip(w.title())
            except tk.TclError:
                pass
        return result

    @staticmethod
    def _state_of(w, cls):
        s = {}
        try:
            if isinstance(w, ttk.Widget):
                flags = [str(f) for f in w.state()]
                s["enabled"] = "disabled" not in flags
                if "selected" in flags:
                    s["checked"] = True
                if "readonly" in flags:
                    s["readOnly"] = True
            else:
                state = str(w.cget("state"))
                s["enabled"] = state != "disabled"
                if state == "readonly":
                    s["readOnly"] = True
        except (tk.TclError, AttributeError):
            pass
        if cls in ("Checkbutton", "Radiobutton"):
            try:
                var = str(w.cget("variable"))
                on = w.cget("onvalue") if cls == "Checkbutton" else w.cget("value")
                if var:
                    s["checked"] = str(w.getvar(var)) == str(on)
            except tk.TclError:
                pass
        try:
            if w.focus_get() is w:
                s["focused"] = True
        except (KeyError, tk.TclError):
            pass
        return s

    # ---------- files ----------
    def project_root(self):
        if self._project_root:
            return os.path.abspath(self._project_root)
        env = os.environ.get("DEV_REVIEW_ROOT")
        if env and os.path.isdir(env):
            return os.path.abspath(env)
        main = sys.modules.get("__main__")
        main_file = getattr(main, "__file__", None)
        start = os.path.dirname(os.path.abspath(main_file)) if main_file else os.getcwd()
        d = start
        for _ in range(10):
            try:
                if os.path.exists(os.path.join(d, ".git")) or any(n.endswith((".sln", ".slnx")) for n in os.listdir(d)):
                    return d
            except OSError:
                pass
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
        return start

    def _relative(self, path):
        root = self.project_root()
        try:
            rel = os.path.relpath(os.path.abspath(path), root)
        except ValueError:  # other drive
            return path.replace("\\", "/")
        return (path if rel.startswith("..") else rel).replace("\\", "/")

    @staticmethod
    def _next_pin_id(md_path):
        biggest = 0
        if os.path.exists(md_path):
            with open(md_path, encoding="utf-8", errors="replace") as f:
                for m in re.finditer(r"^## R-(\d+)", f.read(), re.MULTILINE):
                    biggest = max(biggest, int(m.group(1)))
        return f"R-{biggest + 1:03d}"

    def save(self, pin):
        """Append the pin to .review/pins.md and pins.jsonl; return a complete Markdown document."""
        review = os.path.join(self.project_root(), ".review")
        os.makedirs(review, exist_ok=True)
        ignore = os.path.join(review, ".gitignore")
        if not os.path.exists(ignore):
            with open(ignore, "w", encoding="utf-8", newline="\n") as f:
                f.write("*\n")
        md_path = os.path.join(review, "pins.md")
        if not pin.get("pinId"):
            pin["pinId"] = self._next_pin_id(md_path)
        if not pin.get("status"):
            pin["status"] = "open"
        pin.setdefault("createdAt", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z")
        pin["overlayVersion"] = VERSION
        header = markdown_header(pin.get("platform") or "tkinter")
        section = markdown_section(pin)
        new_file = not os.path.exists(md_path) or os.path.getsize(md_path) == 0
        with open(md_path, "a", encoding="utf-8", newline="\n") as f:
            if new_file:
                f.write(header)
            f.write(section)
        with open(os.path.join(review, "pins.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(pin, ensure_ascii=False) + "\n")
        return header + section

    # ---------- UI ----------
    def _label_of(self, w):
        chain = []
        cur = w
        while cur is not None:
            chain.append(cur)
            cur = getattr(cur, "master", None)
        for i, c in enumerate(chain):
            s = to_spec_id(c.winfo_name())
            if s:
                entry = self.spec_map().get(s)
                named = f"{s} · {_clip(entry['label'], LABEL_TEXT_MAX)}" if entry and entry.get("label") else s
                return named if i == 0 else f"{w.winfo_class()} ⊂ {named}"
        return w.winfo_class()

    def _show_highlight(self, w):
        try:
            top = w.winfo_toplevel()
            parts = self._hl.get(top)
            if parts is None or not parts[0].winfo_exists():
                parts = [tk.Frame(top, name=f"{OWN_PREFIX}hl{i}", bg=ACCENT, bd=0, highlightthickness=0) for i in range(4)]
                parts.append(tk.Label(top, name=f"{OWN_PREFIX}hllabel", bg=ACCENT, fg="white", bd=0, padx=4, pady=1))
                self._hl[top] = parts
            for other, ps in self._hl.items():
                if other is not top:
                    for p in ps:
                        p.place_forget()
            x = w.winfo_rootx() - top.winfo_rootx()
            y = w.winfo_rooty() - top.winfo_rooty()
            wd, ht, th = w.winfo_width(), w.winfo_height(), 2
            north, west, east, south, label = parts
            north.place(x=x - th, y=y - th, width=wd + 2 * th, height=th)
            south.place(x=x - th, y=y + ht, width=wd + 2 * th, height=th)
            west.place(x=x - th, y=y, width=th, height=ht)
            east.place(x=x + wd, y=y, width=th, height=ht)
            label.configure(text=self._label_of(w))
            label_y = y - th - label.winfo_reqheight()
            label.place(x=x - th, y=label_y if label_y >= 0 else y + ht + th)
            for p in parts:
                p.lift()
        except tk.TclError:
            pass

    def _hide_highlight(self):
        for parts in self._hl.values():
            for p in parts:
                try:
                    p.place_forget()
                except tk.TclError:
                    pass

    def _toast(self, anchor, text):
        try:
            top = anchor.winfo_toplevel()
            label = self._toasts.get(top)
            if label is None or not label.winfo_exists():
                label = tk.Label(top, name=f"{OWN_PREFIX}toast", bg="#1d1f23", fg="white", padx=12, pady=8)
                self._toasts[top] = label
            label.configure(text=text)
            label.place(relx=0.5, rely=1.0, y=-24, anchor="s")
            label.lift()
            job = getattr(label, "_devreview_job", None)
            if job:
                label.after_cancel(job)
            label._devreview_job = label.after(2400, label.place_forget)
        except tk.TclError:
            pass

    def _ask_comment_dialog(self, pin, parent):
        dlg = tk.Toplevel(parent, name=f"{OWN_PREFIX}comment")
        dlg.title("리뷰 코멘트 — " + (pin.get("specId") or pin.get("componentHint") or "위젯"))
        dlg.transient(parent)
        details = pin.get("specId") or "(spec ID 없음)"
        if pin.get("specLabel"):
            details += f"  ·  {pin['specLabel']}"
        if pin.get("specBehavior"):
            details += f"\n설계: {pin['specBehavior']}"
        if pin.get("componentHint"):
            details += "  ·  " + pin["componentHint"]
        if pin.get("source"):
            details += "\n" + pin["source"]
        if pin.get("textSnippet"):
            details += f'\n"{pin["textSnippet"]}"'
        tk.Label(dlg, text=details, justify="left", anchor="w", fg="#5f6670", wraplength=440).pack(fill="x", padx=12, pady=(12, 6))
        text = tk.Text(dlg, height=6, width=56, wrap="word")
        text.pack(fill="both", expand=True, padx=12)
        bar = tk.Frame(dlg)
        bar.pack(fill="x", padx=12, pady=12)
        result = {"value": None}

        def save(_event=None):
            value = text.get("1.0", "end").strip()
            if not value:
                text.focus_set()
                return "break"
            result["value"] = value
            dlg.destroy()
            return "break"

        def cancel(_event=None):
            dlg.destroy()
            return "break"

        ttk.Button(bar, text="취소 (Esc)", command=cancel).pack(side="right")
        ttk.Button(bar, text="저장 (Ctrl+Enter)", command=save).pack(side="right", padx=(0, 8))
        text.bind("<Control-Return>", save)
        dlg.bind("<Escape>", cancel)
        dlg.protocol("WM_DELETE_WINDOW", cancel)
        dlg.update_idletasks()
        try:
            px = parent.winfo_rootx() + (parent.winfo_width() - dlg.winfo_reqwidth()) // 2
            py = parent.winfo_rooty() + (parent.winfo_height() - dlg.winfo_reqheight()) // 2
            dlg.geometry(f"+{max(px, 0)}+{max(py, 0)}")
        except tk.TclError:
            pass
        text.focus_set()
        try:
            dlg.grab_set()
        except tk.TclError:
            pass
        dlg.wait_window()
        return result["value"]

    def _pick(self, w, x, y):
        if not self.active or self._suspended:
            return
        try:
            if not w.winfo_exists():
                return
        except tk.TclError:
            return
        pin = self.build_pin(w, x, y)
        top = w.winfo_toplevel()
        self._suspended = True
        self._show_highlight(w)
        try:
            comment = self._ask_comment(pin) if self._ask_comment else self._ask_comment_dialog(pin, top)
            if not comment or not str(comment).strip():
                return
            pin["comment"] = str(comment).strip()
            markdown = self.save(pin)
            self.root.clipboard_clear()
            self.root.clipboard_append(markdown)
            self._toast(top, f"{pin['pinId']} 저장됨 · 클립보드에 복사됨 → AI 채팅에 붙여넣기")
        except Exception as exc:  # a review tool must never crash the app
            messagebox.showwarning("DevReviewOverlay", f"리뷰 핀을 저장하지 못했어요: {exc}", parent=top)
        finally:
            self._suspended = False
            self._hover = None
            self._hide_highlight()
