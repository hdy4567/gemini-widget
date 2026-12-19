"""
Staggered OS-Priority Widget Launcher.

tkinter(Tcl/Tk)는 단일 프로세스 내 멀티스레드 GUI를 지원하지 않으므로,
각 위젯을 독립 OS 프로세스로 분리하되:
1) 비동기 스레드 타이머(threading.Event 기반 지연)로 순차 기동해 부팅 스파이크를 분산하고,
2) Windows OS 스케줄러 우선순위(BELOW_NORMAL_PRIORITY_CLASS)를 부여해 포그라운드 앱 과부하를 방지합니다.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
from dataclasses import dataclass
from typing import Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Windows Process Creation Flags (Win32 API)
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
DEFAULT_STAGGER_SEC = 1.5


@dataclass(frozen=True)
class WidgetSpec:
    """위젯 실행 대상과 OS 스케줄링 정책."""

    widgetKey: str
    scriptName: str
    priorityFlag: int = BELOW_NORMAL_PRIORITY_CLASS


@dataclass(frozen=True)
class LaunchResult:
    """개별 위젯 기동 결과."""

    widgetKey: str
    scriptName: str
    delaySec: float
    pid: Optional[int]
    status: str
    errorMessage: str = ""


WIDGET_SPECS: List[WidgetSpec] = [
    WidgetSpec(widgetKey="gemini", scriptName="widget.py"),
    WidgetSpec(widgetKey="earth", scriptName="earth_widget.py"),
    WidgetSpec(widgetKey="dev", scriptName="dev_widget.py"),
    WidgetSpec(widgetKey="photo", scriptName="photo_widget.py"),
    WidgetSpec(widgetKey="orca", scriptName="orca_widget.py"),
]


def resolvePythonwPath() -> str:
    """콘솔 창 없이 실행하기 위해 pythonw.exe를 우선 선택한다."""
    exeDir = os.path.dirname(sys.executable)
    pythonwPath = os.path.join(exeDir, "pythonw.exe")
    return pythonwPath if os.path.exists(pythonwPath) else sys.executable


def computeCreationFlags(priorityFlag: int) -> int:
    """Windows 환경에서만 OS 우선순위 및 분리 실행 플래그를 결합한다."""
    if sys.platform != "win32":
        return 0
    return priorityFlag | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def launchSingleWidget(
    spec: WidgetSpec,
    delaySec: float,
    dryRun: bool = False,
) -> LaunchResult:
    """단일 위젯을 독립 프로세스로 OS 우선순위를 낮춰 기동한다."""
    scriptPath = os.path.join(BASE_DIR, spec.scriptName)
    if not os.path.exists(scriptPath):
        return LaunchResult(
            widgetKey=spec.widgetKey,
            scriptName=spec.scriptName,
            delaySec=delaySec,
            pid=None,
            status="missing",
            errorMessage=f"Script not found: {scriptPath}",
        )

    if dryRun:
        return LaunchResult(
            widgetKey=spec.widgetKey,
            scriptName=spec.scriptName,
            delaySec=delaySec,
            pid=None,
            status="dry-run",
        )

    pythonExe = resolvePythonwPath()
    creationFlags = computeCreationFlags(spec.priorityFlag)

    try:
        proc = subprocess.Popen(
            [pythonExe, scriptPath],
            cwd=BASE_DIR,
            creationflags=creationFlags,
            close_fds=True,
        )
        return LaunchResult(
            widgetKey=spec.widgetKey,
            scriptName=spec.scriptName,
            delaySec=delaySec,
            pid=proc.pid,
            status="started",
        )
    except OSError as exc:
        return LaunchResult(
            widgetKey=spec.widgetKey,
            scriptName=spec.scriptName,
            delaySec=delaySec,
            pid=None,
            status="failed",
            errorMessage=str(exc),
        )


def scheduleStaggeredLaunches(
    specs: List[WidgetSpec],
    staggerSec: float = DEFAULT_STAGGER_SEC,
    dryRun: bool = False,
) -> List[LaunchResult]:
    """비동기 스레드로 지연 시간을 분산해 각 위젯을 병렬 스케줄링한다."""
    results: Dict[int, LaunchResult] = {}
    lock = threading.Lock()
    threads: List[threading.Thread] = []

    def worker(index: int, spec: WidgetSpec, delaySec: float) -> None:
        stopEvent = threading.Event()
        if delaySec > 0 and not dryRun:
            stopEvent.wait(delaySec)
        outcome = launchSingleWidget(spec=spec, delaySec=delaySec, dryRun=dryRun)
        with lock:
            results[index] = outcome

    for index, spec in enumerate(specs):
        delaySec = round(index * staggerSec, 2)
        thread = threading.Thread(
            target=worker,
            args=(index, spec, delaySec),
            name=f"widget-sched-{spec.widgetKey}",
            daemon=False,
        )
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    return [results[i] for i in range(len(specs))]


def parseArgs(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """CLI 인자 파싱."""
    parser = argparse.ArgumentParser(description="Staggered OS-priority widget launcher")
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_STAGGER_SEC,
        help="Delay in seconds between each widget launch (default: 1.5)",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        choices=[s.widgetKey for s in WIDGET_SPECS],
        help="Launch only selected widget keys",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate launch plan without starting processes",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """엔트리포인트."""
    args = parseArgs(argv)
    selectedSpecs = (
        [s for s in WIDGET_SPECS if s.widgetKey in args.only]
        if args.only
        else WIDGET_SPECS
    )
    outcomes = scheduleStaggeredLaunches(
        specs=selectedSpecs,
        staggerSec=max(0.0, args.delay),
        dryRun=args.dry_run,
    )
    for item in outcomes:
        pidLabel = f"PID={item.pid}" if item.pid is not None else "PID=-"
        print(f"[{item.status}] {item.widgetKey} ({item.scriptName}) delay={item.delaySec}s {pidLabel}")
        if item.errorMessage:
            print(f"  error: {item.errorMessage}", file=sys.stderr)
    failed = [o for o in outcomes if o.status in ("failed", "missing")]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
