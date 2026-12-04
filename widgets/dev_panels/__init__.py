"""Candidate dev widgets for the 🎨 menu of dev_widget.py (menu order = list order)."""
from .worktree import WorktreePanel
from .grass import GrassPanel
from .sysmon import SysmonPanel
from .ports import PortsPanel
from .pomodoro import PomodoroPanel
from .ai_meter import AiMeterPanel
from .tips import TipsPanel
from .clipboard import ClipboardPanel

PANELS = [
    ("worktree", "🌳 워크트리 · PR 대시보드", WorktreePanel),
    ("grass", "🌱 GitHub 잔디", GrassPanel),
    ("sysmon", "📈 시스템 모니터", SysmonPanel),
    ("ports", "📡 포트 레이더", PortsPanel),
    ("pomodoro", "🍅 포모도로 + 커밋 수", PomodoroPanel),
    ("ai_meter", "⛽ AI 사용량 미터", AiMeterPanel),
    ("tips", "⌨ 오늘의 단축키", TipsPanel),
    ("clipboard", "📋 클립보드 히스토리", ClipboardPanel),
]
PANEL_KEYS = [k for k, _, _ in PANELS]
DEFAULT_PANEL = "worktree"
