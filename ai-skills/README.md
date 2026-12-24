# ai-skills

개인 AI 에이전트(Antigravity, Claude Code, Codex/Orca) 공용 스킬 모음입니다.

## 포함된 스킬
- `googlebook-windows-app` — Googlebook VM에서 WinForms·WPF·MFC 앱을 빌드하고 Wine으로 실행 (Googlebook에서 윈도우 앱이 필요할 때만)
- `context-cashing` — 현재 요점 문맥 정리
- `pr-deep-review` — 호출부·UI 바인딩·예외 시나리오까지 추적하는 심층 PR 리뷰
- `train-grill-me` — 1:1 라인별 기술 주석화 및 인터랙티브 코딩 훈련
- `notebooklm-organize` — NotebookLM 노트북 라벨·목차 정리
- `canva-pptx-workflow` — Canva CLI(`canva.cmd`) + `python-pptx` 포트폴리오/PPTX 편집 및 PNG 시각 검수 워크플로우 (`tools/canva/README.md` 참고)
- `storyboard-to-screen-review` — 스토리보드 → 화면설계서(SCREEN-SPEC) → 프로토타입 → QA 리뷰, 피그마처럼 화면 요소를 클릭해 AI용 리뷰 핀 남기기(웹·WPF·WinForms·MFC·Tkinter·외부 UIA 피커, 배포 시 제거·검증). v3.1: 실행 중인 앱 위에 설계서 라벨(ID · 이름 · 동작) 표시(`Ctrl+Alt+Shift+T`), spec-map, `@R-003` 지목 수정 → 핀 resolved 처리 → PR 표

## 새 PC에서 등록 방법
저장소를 클론한 뒤 아래 PowerShell 스크립트를 한 번 실행하면 Antigravity(`~/.gemini/config/skills.json`)에 경로가 등록되고, Orca/Codex(`~/.agents/skills`) 및 Claude Code(`~/.claude/skills`)에는 Junction(폴더 바로가기)으로 일괄 연결됩니다.

```powershell
powershell -ExecutionPolicy Bypass -File ai-skills\skillsetup.ps1
```

> AI 에이전트에게 *"ai-skills에 있는 스킬들 등록해줘"*라고 요청해도 위 스크립트를 실행해 등록합니다.
