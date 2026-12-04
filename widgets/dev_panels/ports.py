"""📡 포트 레이더 — local listening ports and who owns them; click a row to open localhost:<port>."""
import time
import webbrowser

import psutil

from . import base
from .base import AMBER, DIM, GREEN, LINE, MUTED, SKY, TEXT

# Windows services that always listen; hidden so dev servers stand out.
SYSTEM_PROCS = {
    "system", "svchost.exe", "lsass.exe", "wininit.exe", "services.exe", "spoolsv.exe", "smss.exe",
    "csrss.exe", "searchindexer.exe", "jhi_service.exe", "msmpeng.exe", "ipf_uf.exe", "nissrv.exe",
}
DEV_HINTS = {"python", "node", "java", "dotnet", "ruby", "php", "deno", "bun", "go", "nginx", "docker",
             "postgres", "mysqld", "redis", "code", "chrome", "msedge"}


def classify(name: str) -> str:
    low = name.lower()
    return "dev" if any(h in low for h in DEV_HINTS) else "app"


class PortsPanel(base.Panel):
    key = "ports"
    label = "포트 레이더"
    interval_ms = 10_000

    def __init__(self):
        super().__init__()
        self.first_seen = {}

    def collect(self):
        names = {}
        rows = {}
        for c in psutil.net_connections(kind="inet"):
            if c.status != psutil.CONN_LISTEN or not c.laddr:
                continue
            port = c.laddr.port
            if c.pid not in names:
                try:
                    names[c.pid] = psutil.Process(c.pid).name() if c.pid else "?"
                except Exception:
                    names[c.pid] = "?"
            name = names[c.pid]
            if name.lower() in SYSTEM_PROCS or port in rows:
                continue
            local = c.laddr.ip in ("127.0.0.1", "::1")
            rows[port] = {"port": port, "name": name, "pid": c.pid, "local": local, "kind": classify(name)}
        now = time.time()
        for p in rows:
            self.first_seen.setdefault(p, now)
        ordered = sorted(rows.values(), key=lambda r: (r["kind"] != "dev", r["port"]))
        for r in ordered:
            r["since"] = self.first_seen[r["port"]]
        return {"rows": ordered, "at": now}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        rows = data["rows"]
        base.title(d, w, self.label, f"열린 포트 {len(rows)}개", accent=AMBER)
        # radar ornament
        cx, cy, r = w - 40, 56, 22
        for rr in (r, r * 0.66, r * 0.33):
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(40, 70, 60))
        sweep = (time.time() * 60) % 360
        d.pieslice((cx - r, cy - r, cx + r, cy + r), sweep - 40, sweep, fill=(74, 222, 128, 60))
        dev = [x for x in rows if x["kind"] == "dev"]
        d.text((14, 46), f"{len(dev)}", font=base.num(30, "Bold"), fill=GREEN, anchor="lm")
        d.text((14 + d.textlength(str(len(dev)), font=base.num(30, "Bold")) + 6, 52), "개발 서버로 보이는 포트",
               font=base.ko(9), fill=MUTED, anchor="lm")

        self.hits = []
        y = 86
        d.text((14, y), "PORT", font=base.num(9), fill=DIM, anchor="lm")
        d.text((70, y), "프로세스", font=base.ko(8), fill=DIM, anchor="lm")
        d.text((w - 14, y), "처음 본 지", font=base.ko(8), fill=DIM, anchor="rm")
        y += 14
        list_top, list_bottom = y, h - 18
        start, end = base.list_window(self, "ports", len(rows), (list_bottom - list_top) // 22,
                                      (0, list_top, w, list_bottom))
        base.scrollbar(d, w - 8, list_top, list_bottom - 4, start, end - start, len(rows))
        base.more_hint(d, w - 14, h - 9, start, end, len(rows))
        for row in rows[start:end]:
            col = GREEN if row["kind"] == "dev" else SKY
            d.rounded_rectangle((12, y, w - 12, y + 19), radius=6, fill=(24, 30, 44), outline=LINE)
            d.text((20, y + 10), str(row["port"]), font=base.num(11, "Bold"), fill=col, anchor="lm")
            d.text((70, y + 10), base.fit(d, row["name"], base.mono(10), 140), font=base.mono(10), fill=TEXT,
                   anchor="lm")
            if not row["local"]:
                d.text((214, y + 10), "외부", font=base.ko(8, True), fill=AMBER, anchor="lm")
            d.text((w - 20, y + 10), base.ago(row["since"]), font=base.ko(8), fill=MUTED, anchor="rm")
            self.hits.append(((12, y, w - 12, y + 19), row["port"]))
            y += 22
        if not rows:
            d.text((w / 2, 160), "열려 있는 개발 포트가 없어요", font=base.ko(11), fill=MUTED, anchor="mm")
        return base.finish(img)

    def on_click(self, x, y, data):
        port = self.hit(x, y)
        if port:
            webbrowser.open(f"http://localhost:{port}")
        return False
