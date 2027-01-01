# Agent guide

개인 도구 모음 저장소입니다. 지금은 Windows 데스크톱 위젯(Python/Tkinter)과 AI 에이전트용 도구 세팅이 들어 있습니다.

## 구성
```
android/            Googlebook 앱: 떠 있는 창(Compose) + 홈 화면 위젯(Glance) — 자세한 설명은 docs/android-port.md
android/adbport/    Googlebook용 별도 앱: 무선 디버깅 포트 위젯 — 자세한 설명은 android/adbport/README.md, PortFinder는 app과 함께 씀
widgets/            Windows 데스크톱 위젯 (Python/Tkinter) — 자세한 설명은 widgets/README.md
tools/notebooklm/   NotebookLM MCP/CLI 세팅
tools/orca-board/   Orca 홈 화면 위젯에 보드를 전하는 Linux VM 서비스 — 자세한 설명은 tools/orca-board/README.md
tools/orca-governor/ AI가 명령을 실행하기 직전에 VM·기기 상태를 확인하는 훅 (시험 중) — 자세한 설명은 tools/orca-governor/README.md
ai-skills/          개인 AI 에이전트 스킬 모음 (등록: ai-skills\skillsetup.ps1)
```

### android/
- Gemini·Photo·Earth·Orca를 창으로 쓰다가 🖥로 홈 화면 위젯에 넘기는 앱 하나.
- Orca 창과 위젯은 연결 하나(`Orca.follow`)를 같이 쓰고, VM의 `tools/orca-board`(127.0.0.1:7010)하고만 통신한다. orca-web-bridge(7000·7001)에 요청을 보내면 Orca 창이 넘어가 작업이 끊길 수 있으니 테스트로도 접속하지 않는다.
- **창이 열려 있으면 위젯은 쉬고, 창이 닫히면 위젯이 이어받는다.** 둘을 동시에 돌리는 코드를 넣지 않는다 (`widget/Widgets.kt`).
- 리소스 기준(코어 하나): 창 평균 CPU 1% 이하, 모두 고정하거나 숨기면 앱 0%·서비스 꺼짐.
- 빌드·테스트 (Gradle 캐시는 VM `$HOME/.cache/gradle` 사용):
  `cd android && GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon`

### widgets/
- `widget.py`(Gemini 위젯), `photo_widget.py`(사진 액자), `earth_widget.py`(Earth), `orca_widget.py`(Orca 브릿지: 놓은 폴더·바로가기·웹 페이지의 주소를 Orca 할 일에 추가하고, Orca 프로젝트를 상태별로 표시)
- 실행: `widgets\run.bat`, `widgets\run_photo.bat`, `widgets\run_earth.bat`, `widgets\run_orca.bat`
- 부팅 자동 실행 등록: `python widgets\setup_autostart.py`
- 테스트: `cd widgets; python -m unittest` (`test_*.py`)
- 설정·PID는 `%APPDATA%\GeminiWidget`. 구글 포토 로그인(`credentials.json`, `photo_token.json`), `photo_cache/`, `cdp_profile/`은 스크립트 옆, 즉 `widgets/` 안에 있어야 한다.

## AI 도구 세팅
- **NotebookLM (MCP + CLI)**: `tools/notebooklm/README.md`를 따른다. clone 후 `tools\notebooklm\setup.ps1` 실행, 사람이 `nlm login` 1회.
- 노트북 정리(라벨·목차 노트): 스킬 `ai-skills/notebooklm-organize/SKILL.md`

## 공통 규칙
- NotebookLM의 소스·노트·라벨은 사용자가 지정해 요청하지 않는 한 삭제하지 않는다.
- 로그인 정보(`%USERPROFILE%\.notebooklm-mcp-cli\profiles`), `credentials.json`, `photo_token.json`은 커밋하지 않는다.

## 사용자 로컬 환경 (Googlebook)
- 사용자의 로컬 기기는 **Googlebook**(Android 기반 노트북)이다. Chromebook/ChromeOS가 아니므로 `adb connect arc`나 Crostini 안내를 하지 않는다.
- Windows/macOS 전용 명령(`.bat`, `.ps1`, `%APPDATA%`)도 로컬 안내에 쓰지 않는다.
  - **APK 받기**: main에 병합되면 GitHub Actions가 빌드해 Releases의 `android-latest`에 APK를 올린다.
  - **APK 설치**: 내려받은 파일을 열어 설치하거나, 무선 디버깅으로 `adb pair <IP>:<페어링포트>` → `adb connect <IP>:<연결포트>` → `adb install -r app-debug.apk`.
  - **원격 VM과의 파일 교환**: 원격 VM은 로컬 폴더에 접근할 수 없으므로 main 병합 또는 GitHub Release로 전달한다.

## 답변 방식
- 결론과 기본(표준) 방법 **하나**를 먼저 알려준다. "해야 하는 것"과 "안 해도 되는 것"을 분명히 구분한다.
- 대응법을 여러 개 늘어놓지 않는다. 지금 생긴 문제나 꼭 알아야 할 위험에만 붙인다.
- 대응법을 적을 때는 `상황 → 할 일` 한 쌍으로 매핑해서, 상황마다 할 일 하나만 적는다.
