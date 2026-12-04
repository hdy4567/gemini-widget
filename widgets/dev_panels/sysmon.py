"""📈 시스템 모니터 — CPU / memory / network sparklines in a green terminal look."""
import time
from collections import deque

import psutil

from . import base

HISTORY = 60
G = (70, 255, 130)
G_DIM = (40, 150, 80)
G_FAINT = (16, 40, 24)


def human_rate(bps: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if bps < 1024 or unit == "GB":
            return f"{bps:.0f}{unit}/s" if unit == "B" else f"{bps:.1f}{unit}/s"
        bps /= 1024
    return f"{bps:.1f}GB/s"


class SysmonPanel(base.Panel):
    key = "sysmon"
    label = "시스템 모니터"
    interval_ms = 2_000

    def __init__(self):
        super().__init__()
        self.cpu = deque([0.0] * HISTORY, maxlen=HISTORY)
        self.mem = deque([0.0] * HISTORY, maxlen=HISTORY)
        self.down = deque([0.0] * HISTORY, maxlen=HISTORY)
        self.up = deque([0.0] * HISTORY, maxlen=HISTORY)
        self._net = None
        psutil.cpu_percent(interval=None)       # prime the counter

    def collect(self):
        now = time.time()
        net = psutil.net_io_counters()
        if self._net:
            t0, prev = self._net
            dt = max(0.1, now - t0)
            self.down.append((net.bytes_recv - prev.bytes_recv) / dt)
            self.up.append((net.bytes_sent - prev.bytes_sent) / dt)
        self._net = (now, net)
        self.cpu.append(psutil.cpu_percent(interval=None))
        vm = psutil.virtual_memory()
        self.mem.append(vm.percent)
        return {
            "cpu": list(self.cpu), "mem": list(self.mem), "down": list(self.down), "up": list(self.up),
            "mem_used": vm.used, "mem_total": vm.total, "cores": psutil.cpu_count(),
            "uptime": now - psutil.boot_time(),
        }

    def render(self, w, h, data):
        img, d = base.card(w, h, bg=(6, 12, 8, 255))
        for y in range(0, h, 3):                                    # scanlines
            d.line((0, y, w, y), fill=(10, 20, 13))
        d.text((14, 16), "> sysmon", font=base.mono(12, True), fill=G, anchor="lm")
        up = int(data["uptime"])
        d.text((w - 14, 16), f"up {up // 86400}d {up % 86400 // 3600}h {up % 3600 // 60}m",
               font=base.mono(10), fill=G_DIM, anchor="rm")

        # three equal blocks that stretch with the widget height
        top, bottom = 34, h - 30
        slot = (bottom - top) / 3

        def block(i, name, value, series, vmax, color=G):
            y = top + i * slot + 6
            d.text((14, y), name, font=base.mono(10), fill=G_DIM, anchor="lm")
            d.text((w - 14, y), value, font=base.mono(12, True), fill=color, anchor="rm")
            box = (14, y + 9, w - 14, top + (i + 1) * slot - 4)
            d.rectangle(box, outline=G_FAINT)
            for gx in range(14, int(w - 14), 24):
                d.line((gx, box[1], gx, box[3]), fill=G_FAINT)
            base.spark(d, box, series, color + (255,), vmax=vmax, fill_alpha=50)
            return box

        block(0, f"CPU  x{data['cores']}", f"{data['cpu'][-1]:.0f}%", data["cpu"], 100)
        gb = 1024 ** 3
        block(1, "MEM", f"{data['mem_used'] / gb:.1f}/{data['mem_total'] / gb:.0f}GB  {data['mem'][-1]:.0f}%",
              data["mem"], 100, color=(120, 240, 200))
        peak = max(max(data["down"]), max(data["up"]), 1024)
        net_box = block(2, "NET", f"↓{human_rate(data['down'][-1])} ↑{human_rate(data['up'][-1])}", data["down"],
                        peak, color=(250, 220, 90))
        base.spark(d, net_box, data["up"], (240, 120, 200, 255), vmax=peak, fill_alpha=0)
        d.text((14, h - 18), "_", font=base.mono(12, True), fill=G, anchor="lm")
        d.text((w - 14, h - 18), "↓ 노랑  ↑ 분홍", font=base.ko(8), fill=G_DIM, anchor="rm")
        self.hits = []
        return base.finish(img)
