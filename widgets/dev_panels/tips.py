"""⌨ 오늘의 단축키 — one git / PowerShell / VS Code tip per day; click for the next one."""
import datetime

from . import base
from .base import AMBER, DIM, GREEN, LINE, SKY, TEXT

TIPS = [
    ("git", "git switch -c <브랜치>", "새 브랜치를 만들고 바로 그 브랜치로 이동"),
    ("git", "git status -sb", "지금 브랜치와 바뀐 파일을 한 줄씩 짧게 보기"),
    ("git", "git log --oneline -10", "최근 커밋 10개를 한 줄씩 보기"),
    ("git", "git diff --stat", "파일별로 몇 줄 바뀌었는지만 요약"),
    ("git", "git restore <파일>", "저장 안 한 수정을 마지막 커밋 상태로 되돌리기"),
    ("git", "git commit --amend", "방금 한 커밋 메시지·내용 고치기 (push 전에만)"),
    ("git", "git worktree list", "이 저장소의 작업 폴더(워크트리)를 모두 보기"),
    ("git", "git fetch --prune", "원격 최신 정보 가져오고, 지워진 브랜치 정리"),
    ("git", "git branch --merged main", "main에 이미 합쳐진 브랜치 목록"),
    ("git", "git log -p -- <파일>", "한 파일이 어떻게 바뀌어 왔는지 내용까지 보기"),
    ("gh", "gh pr list", "열려 있는 PR 목록"),
    ("gh", "gh pr view --web", "지금 브랜치의 PR을 브라우저로 열기"),
    ("gh", "gh pr checkout <번호>", "남의 PR 브랜치를 내 PC로 가져와 확인"),
    ("PowerShell", "Get-Command <이름>", "명령이 어디 있는지 찾기 (bash의 which)"),
    ("PowerShell", "ls -r -filter *.py", "하위 폴더까지 .py 파일 찾기"),
    ("PowerShell", "Get-Content f -Tail 20 -Wait", "로그 파일 끝을 실시간으로 지켜보기 (tail -f)"),
    ("PowerShell", "Select-String 'TODO' *.py", "파일 안에서 글자 찾기 (grep)"),
    ("PowerShell", "$env:PATH -split ';'", "PATH를 한 줄에 하나씩 보기"),
    ("PowerShell", "Get-NetTCPConnection -State Listen", "지금 열려 있는 포트 보기"),
    ("PowerShell", "ii .", "현재 폴더를 탐색기로 열기"),
    ("VS Code", "Ctrl + P", "파일 이름으로 빠르게 열기"),
    ("VS Code", "Ctrl + Shift + P", "명령 팔레트 — 모든 기능을 이름으로 실행"),
    ("VS Code", "Alt + ↑ / ↓", "현재 줄을 위·아래로 옮기기"),
    ("VS Code", "Ctrl + D", "같은 단어를 하나씩 더 선택 (여러 곳 동시 수정)"),
    ("VS Code", "F12", "함수·변수가 정의된 곳으로 이동"),
    ("VS Code", "Shift + F12", "함수·변수를 쓰는 곳 모두 보기"),
    ("VS Code", "Ctrl + `", "터미널 열기·닫기"),
    ("VS Code", "F2", "이름 한 번에 바꾸기 (쓰는 곳까지 전부)"),
    ("Python", "python -m venv .venv", "프로젝트 전용 가상환경 만들기"),
    ("Python", "python -m unittest", "이 폴더의 test_*.py 전부 실행"),
    ("Python", "breakpoint()", "코드 중간에 멈춰서 변수 들여다보기"),
]

TAG_COLORS = {"git": (240, 128, 80), "gh": (167, 139, 250), "PowerShell": SKY, "VS Code": (96, 165, 250),
              "Python": AMBER}


class TipsPanel(base.Panel):
    key = "tips"
    label = "오늘의 단축키"
    interval_ms = 60_000

    def __init__(self):
        super().__init__()
        self.offset = 0

    def collect(self):
        idx = (datetime.date.today().toordinal() + self.offset) % len(TIPS)
        return {"idx": idx, "tip": TIPS[idx]}

    def render(self, w, h, data):
        img, d = base.card(w, h)
        tag, cmd, desc = data["tip"]
        base.title(d, w, self.label, f"{data['idx'] + 1} / {len(TIPS)}", accent=GREEN)
        color = TAG_COLORS.get(tag, SKY)
        tw = d.textlength(tag, font=base.ko(9, True)) + 16
        d.rounded_rectangle((14, 34, 14 + tw, 52), radius=9, fill=color + (50,), outline=color)
        d.text((14 + tw / 2, 43), tag, font=base.ko(9, True), fill=color, anchor="mm")

        # terminal block
        d.rounded_rectangle((14, 62, w - 14, 150), radius=10, fill=(10, 13, 20), outline=LINE)
        for i, c in enumerate(((248, 113, 113), AMBER, GREEN)):
            d.ellipse((24 + i * 12, 70, 31 + i * 12, 77), fill=c)
        prompt = "PS>" if tag == "PowerShell" else ("" if tag == "VS Code" else "$")
        f = base.mono(15, True)
        line = base.fit(d, cmd, f, w - 70 - d.textlength(prompt, font=f))
        x = 26
        if prompt:
            d.text((x, 114), prompt, font=f, fill=GREEN, anchor="lm")
            x += d.textlength(prompt + " ", font=f)
        d.text((x, 114), line, font=f, fill=base.TEXT, anchor="lm")
        cx = x + d.textlength(line, font=f) + 3
        d.rectangle((cx, 106, cx + 7, 122), fill=GREEN)

        # description (wraps to two lines)
        fd = base.ko(12)
        words, lines, cur = desc.split(" "), [], ""
        for wd in words:
            trial = (cur + " " + wd).strip()
            if d.textlength(trial, font=fd) > w - 28 and cur:
                lines.append(cur)
                cur = wd
            else:
                cur = trial
        lines.append(cur)
        for i, ln in enumerate(lines[:2]):
            d.text((14, 172 + i * 20), ln, font=fd, fill=TEXT, anchor="lm")

        d.text((w - 14, h - 18), "클릭하면 다음 팁 →", font=base.ko(9), fill=DIM, anchor="rm")
        self.hits = [((0, 0, w, h), "next")]
        return base.finish(img)

    def on_click(self, x, y, data):
        self.offset += 1
        return True
