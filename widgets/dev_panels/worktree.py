"""🌳 워크트리·PR 대시보드 — every worktree's branch, unsaved files, ahead/behind main, open PRs.
Click a worktree row to open its folder, a PR row to open the PR."""
import json
import os
import subprocess
import time
import webbrowser

from . import base
from .base import AMBER, DIM, GREEN, LINE, MUTED, PINK, RED, SKY, TEXT

FETCH_EVERY_SEC = 10 * 60


def parse_worktrees(porcelain: str):
    items, cur = [], {}
    for line in porcelain.splitlines() + [""]:
        if not line.strip():
            if cur:
                items.append(cur)
            cur = {}
            continue
        key, _, val = line.partition(" ")
        if key == "worktree":
            cur["path"] = val
        elif key == "branch":
            cur["branch"] = val.replace("refs/heads/", "")
        elif key == "detached":
            cur["branch"] = "(detached)"
    return items


class WorktreePanel(base.Panel):
    key = "worktree"
    label = "워크트리 · PR"
    interval_ms = 60_000

    def __init__(self):
        super().__init__()
        self._fetched_at = 0.0

    def collect(self):
        root = base.REPO_ROOT
        if time.time() - self._fetched_at > FETCH_EVERY_SEC:
            try:
                base.run(["git", "fetch", "-q", "origin"], cwd=root, timeout=30)
            except Exception:
                pass
            self._fetched_at = time.time()
        trees = parse_worktrees(base.run(["git", "worktree", "list", "--porcelain"], cwd=root))
        for i, t in enumerate(trees):
            t["main"] = i == 0                   # first entry = the main checkout (runtime folder)
            path = t["path"]
            try:
                st = base.run(["git", "status", "--porcelain"], cwd=path)
                t["dirty"] = len([ln for ln in st.splitlines() if ln.strip()])
                counts = base.run(["git", "rev-list", "--left-right", "--count", "origin/main...HEAD"], cwd=path)
                behind, ahead = (int(x) for x in counts.split())
                t["behind"], t["ahead"] = behind, ahead
            except Exception:
                t.setdefault("dirty", None)
                t.setdefault("behind", None)
                t.setdefault("ahead", None)
        try:
            prs = json.loads(base.run(["gh", "pr", "list", "--json", "number,title,headRefName,isDraft,url"],
                                      cwd=root, timeout=30))
        except Exception:
            prs = None
        return {"trees": trees, "prs": prs, "at": time.time()}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        trees, prs = data["trees"], data["prs"]
        base.title(d, w, self.label, f"워크트리 {len(trees)}개 · 갱신 {base.ago(data['at'])}", accent=GREEN)
        self.hits = []
        y = 34
        row_h = 38
        pr_min = 28 + 18 * 2                      # keep room for at least 2 PR rows
        tree_bottom = h - pr_min - 10
        start, end = base.list_window(self, "trees", len(trees), (tree_bottom - y) // row_h,
                                      (0, y, w, y + max(1, (tree_bottom - y) // row_h) * row_h))
        base.scrollbar(d, w - 7, y, y + (end - start) * row_h - 4, start, end - start, len(trees))
        for t in trees[start:end]:
            d.rounded_rectangle((12, y, w - 12, y + row_h - 4), radius=9, fill=(24, 30, 44), outline=LINE)
            name = os.path.basename(t["path"].rstrip("/\\"))
            tag = "실행" if t["main"] else "워크트리"
            tag_col = AMBER if t["main"] else SKY
            tw = d.textlength(tag, font=base.ko(8, True)) + 10
            d.rounded_rectangle((20, y + 6, 20 + tw, y + 19), radius=6, fill=tag_col + (45,))
            d.text((20 + tw / 2, y + 12.5), tag, font=base.ko(8, True), fill=tag_col, anchor="mm")
            d.text((26 + tw, y + 12), base.fit(d, name, base.ko(10, True), 110), font=base.ko(10, True),
                   fill=TEXT, anchor="lm")
            d.text((20, y + 27), base.fit(d, t.get("branch", "?"), base.mono(9), 150),
                   font=base.mono(9), fill=MUTED, anchor="lm")
            # badges on the right: ● unsaved files, ↓ behind main, ↑ ahead of main
            badges = []
            if t.get("dirty"):
                badges.append((f"수정 {t['dirty']}", RED))
            if t.get("behind"):
                badges.append((f"↓{t['behind']}", AMBER))
            if t.get("ahead"):
                badges.append((f"↑{t['ahead']}", GREEN))
            if not badges and t.get("dirty") == 0:
                badges.append(("최신", GREEN))
            bx = w - 22
            for text, col in reversed(badges):
                f = base.ko(9, True)
                bw = d.textlength(text, font=f) + 12
                d.rounded_rectangle((bx - bw, y + 10, bx, y + 26), radius=8, fill=col + (40,))
                d.text((bx - bw / 2, y + 18), text, font=f, fill=col, anchor="mm")
                bx -= bw + 4
            self.hits.append(((12, y, w - 12, y + row_h - 4), ("open", t["path"])))
            y += row_h

        # PRs
        y += 4
        d.line((14, y, w - 14, y), fill=LINE)
        d.text((14, y + 12), "열린 PR", font=base.ko(9, True), fill=PINK, anchor="lm")
        if prs is None:
            d.text((70, y + 12), "gh로 PR을 못 가져왔어요", font=base.ko(9), fill=DIM, anchor="lm")
        elif not prs:
            d.text((70, y + 12), "없음 — 깔끔해요", font=base.ko(9), fill=GREEN, anchor="lm")
        else:
            d.text((70, y + 12), f"{len(prs)}개", font=base.ko(9), fill=MUTED, anchor="lm")
            py = y + 28
            cap = max(1, (h - 8 - py + 9) // 18)
            ps, pe = base.list_window(self, "prs", len(prs), cap, (0, py - 9, w, h))
            base.scrollbar(d, w - 7, py - 8, py - 9 + (pe - ps) * 18, ps, pe - ps, len(prs))
            base.more_hint(d, w - 14, y + 12, ps, pe, len(prs))
            for pr in prs[ps:pe]:
                d.text((14, py), f"#{pr['number']}", font=base.num(10, "Bold"), fill=PINK, anchor="lm")
                d.text((50, py), base.fit(d, pr["title"], base.ko(9), w - 70), font=base.ko(9), fill=TEXT, anchor="lm")
                self.hits.append(((12, py - 9, w - 12, py + 9), ("url", pr["url"])))
                py += 18
        return base.finish(img)

    def on_click(self, x, y, data):
        target = self.hit(x, y)
        if not target:
            return False
        kind, val = target
        if kind == "url":
            webbrowser.open(val)
        elif kind == "open" and os.path.isdir(val):
            subprocess.Popen(["explorer", os.path.normpath(val)])
        return False
