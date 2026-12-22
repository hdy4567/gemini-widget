# Agent guide

개인 도구 모음 저장소입니다. 지금은 Windows 데스크톱 위젯(Python/Tkinter)과 AI 에이전트용 도구 세팅이 들어 있습니다.

## 구성
```
android/            Android 위젯 앱 (Kotlin + Jetpack Glance + WorkManager) — 자세한 설명은 docs/android-port.md
android-googlebook/ Googlebook 창 앱 (Kotlin + Compose) — 자세한 설명은 android-googlebook/README.md
widgets/            Windows 데스크톱 위젯 (Python/Tkinter) — 자세한 설명은 widgets/README.md
tools/notebooklm/   NotebookLM MCP/CLI 세팅
ai-skills/          개인 AI 에이전트 스킬 모음 (등록: ai-skills\skillsetup.ps1)
```

### android/
- 1·2단계(공통 코어, Gemini, Earth, Photo Glance 위젯) 구현, 3단계(Orca 연동)는 임시 보류.
- 빌드·테스트 (Gradle 캐시는 VM `$HOME/.cache/gradle` 사용):
  `cd android && GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon`

### android-googlebook/
- `widgets/`의 Gemini·Photo·Earth를 창으로 옮긴 앱. 직접 입력, 초 단위 전환, 마우스 올리기, 항상 위를 지원한다. 홈 화면 위젯은 `android/`.
- 렌더러와 API 클라이언트는 `android/core`를 함께 쓴다. `android/core`를 고치면 두 앱을 모두 빌드해 확인한다.
- 빌드·테스트: `cd android-googlebook && ./gradlew :app:assembleDebug :app:testDebugUnitTest`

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
  - **APK 받기**: main에 병합되면 GitHub Actions가 빌드해 Releases의 `googlebook-latest`(창 앱)와 `android-latest`(홈 화면 위젯)에 APK를 올린다.
  - **APK 설치**: 내려받은 파일을 열어 설치하거나, 무선 디버깅으로 `adb pair <IP>:<페어링포트>` → `adb connect <IP>:<연결포트>` → `adb install -r app-debug.apk`.
  - **원격 VM과의 파일 교환**: 원격 VM은 로컬 폴더에 접근할 수 없으므로 main 병합 또는 GitHub Release로 전달한다.
