# Agent guide

개인 도구 모음 저장소입니다. 지금은 Windows 데스크톱 위젯(Python/Tkinter)과 AI 에이전트용 도구 세팅이 들어 있습니다.

## 구성
- 위젯: `widget.py`(Gemini 위젯), `photo_widget.py`(사진 액자), `earth_widget.py`(Earth). 실행은 `run.bat`, `run_photo.bat`, `run_earth.bat`.
- 테스트: `python -m unittest` (`test_*.py`)
- AI 도구: `tools/` 아래

## AI 도구 세팅
- **NotebookLM (MCP + CLI)**: `tools/notebooklm/README.md`를 따른다. clone 후 `tools\notebooklm\setup.ps1` 실행, 사람이 `nlm login` 1회.
- 노트북 정리(라벨·목차 노트): 스킬 `.claude/skills/notebooklm-organize/SKILL.md`

## 공통 규칙
- NotebookLM의 소스·노트·라벨은 사용자가 지정해 요청하지 않는 한 삭제하지 않는다.
- 로그인 정보(`%USERPROFILE%\.notebooklm-mcp-cli\profiles`), `credentials.json`, `photo_token.json`은 커밋하지 않는다.
