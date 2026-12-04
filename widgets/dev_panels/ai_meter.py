"""⛽ AI 사용량 미터 — gauges read from a hand-edited JSON (no official usage API).
Click the card to open the JSON in Notepad and type your own numbers."""
import json
import os
import subprocess

import app_paths

from . import base
from .base import AMBER, DIM, GREEN, LINE, MUTED, RED, SKY, TEXT

USAGE_FILE = app_paths.data_file("ai_usage.json", migrate=False)
SAMPLE = {
    "_안내": "숫자를 직접 고쳐 저장하면 1분 안에 위젯에 반영돼요. sample을 false로 바꾸면 '예시' 표시가 사라져요.",
    "sample": True,
    "meters": [
        {"name": "Claude", "used": 62, "limit": 100, "unit": "%", "reset": "5시간마다"},
        {"name": "Gemini", "used": 340, "limit": 1000, "unit": "회", "reset": "매일"},
        {"name": "Copilot", "used": 18, "limit": 50, "unit": "회", "reset": "매월"},
    ],
}


def load_usage(path=USAGE_FILE):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(SAMPLE, f, ensure_ascii=False, indent=2)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def level_color(frac):
    return GREEN if frac < 0.6 else (AMBER if frac < 0.85 else RED)


class AiMeterPanel(base.Panel):
    key = "ai_meter"
    label = "AI 사용량"
    interval_ms = 60_000

    def collect(self):
        return load_usage()

    def render(self, w, h, data):
        img, d = base.card(w, h)
        meters = data.get("meters", [])[:3]
        base.title(d, w, self.label, "예시 값" if data.get("sample") else "직접 입력", accent=SKY)
        n = max(1, len(meters))
        cw = (w - 28 - (n - 1) * 8) / n
        for i, m in enumerate(meters):
            used, limit = float(m.get("used", 0)), float(m.get("limit", 1)) or 1
            frac = max(0.0, min(1.0, used / limit))
            col = level_color(frac)
            x0 = 14 + i * (cw + 8)
            d.rounded_rectangle((x0, 34, x0 + cw, 196), radius=12, fill=(24, 30, 44), outline=LINE)
            cx, cy, r = x0 + cw / 2, 108, cw / 2 - 12
            box = (cx - r, cy - r, cx + r, cy + r)
            d.arc(box, 150, 390, fill=LINE, width=9)
            if frac > 0:
                d.arc(box, 150, 150 + 240 * frac, fill=col, width=9)
            d.text((cx, cy - 2), f"{frac * 100:.0f}%", font=base.num(18, "Bold"), fill=TEXT, anchor="mm")
            d.text((cx, cy + 18), f"{used:g}/{limit:g}{m.get('unit', '')}", font=base.ko(8), fill=MUTED, anchor="mm")
            d.text((cx, 160), base.fit(d, m.get("name", "?"), base.ko(11, True), cw - 10), font=base.ko(11, True),
                   fill=TEXT, anchor="mm")
            d.text((cx, 178), base.fit(d, m.get("reset", ""), base.ko(8), cw - 10), font=base.ko(8), fill=DIM,
                   anchor="mm")
        d.text((w / 2, 218), "공식 사용량 API가 없어서 직접 적는 방식이에요", font=base.ko(9), fill=MUTED, anchor="mm")
        d.rounded_rectangle((60, h - 44, w - 60, h - 16), radius=14, outline=SKY)
        d.text((w / 2, h - 30), "숫자 직접 고치기 (메모장)", font=base.ko(10, True), fill=SKY, anchor="mm")
        self.hits = [((0, 0, w, h), "edit")]
        return base.finish(img)

    def on_click(self, x, y, data):
        load_usage()
        subprocess.Popen(["notepad.exe", USAGE_FILE])
        return False
