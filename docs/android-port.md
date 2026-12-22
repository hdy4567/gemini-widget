# Googlebook 앱 (창 + 홈 화면 위젯)

Windows 데스크톱 위젯(`widgets/`)의 Gemini·Photo·Earth를 Googlebook용으로 옮긴 앱 하나입니다. 평소에는 원본처럼 떠 있는 창으로 쓰고, 🖥를 누르면 홈 화면 위젯이 이어받습니다. Orca 연동은 임시 보류입니다.

## 창과 위젯

| | 창 (Compose) | 홈 화면 위젯 (Glance) |
|---|---|---|
| 전환 | 앱이 직접: Photo 5초~5분, Earth 30초 | 홈 화면 앱이 `ViewFlipper`로 넘김 (같은 간격) |
| 새 내용 | 계속 | 15분마다 다음 묶음 (Photo 최대 8장, Earth 5곳) |
| 앱 | 켜져 있음 | 갱신할 때만 잠깐 |
| 입력 | 창에 직접 | 누르면 일반 창이 열림 |

**규칙은 하나입니다. 창이 열려 있으면 위젯은 쉬고, 창이 닫히면 위젯이 이어받습니다** (`widget/Widgets.kt`). 상태를 저장하지 않으므로 앱이 강제로 꺼져도 어긋나지 않습니다.

- 🖥: 위젯이 없으면 추가를 요청하고, 추가된 뒤에 창을 닫는다. 이미 있으면 바로 닫는다.
- 위젯의 🖥(카드를 누르면 나옴): 창이 열리고, 위젯은 "창으로 보는 중"으로 바뀐다.
- 홈 화면 앱은 지금 보이는 카드를 알려 주지 않는다. 넘겨준 시각으로 계산해 이어 가므로 한두 장 어긋날 수 있다(`core/settings/Rotation.kt`).
- 떠 있는 창이 없으면 서비스도 꺼진다. 숨긴 경우 알림은 남아 다시 열 수 있다.

## 원본과 다른 점

- 🖥 바탕화면 뒤에 고정 → 홈 화면 위젯. 위치 잠금은 오른쪽 클릭 메뉴에 있다.
- 📌 항상 위는 '다른 앱 위에 표시' 권한이 필요하다. 끄면 제목 표시줄이 있는 일반 창이 된다.
- API 키가 없으면 질문을 복사하고 웹을 연다. 붙여넣기는 직접 한다.
- 사진은 Android 사진 선택기로 고른다. 화면이 꺼지면 전환도 멈춘다.
- 렌더러의 수치는 `widgets/`의 픽셀 값 그대로다(1px = 1dp). 원본을 고치면 같은 값을 함께 고친다.
- Windows 글꼴은 비슷한 공개 글꼴로 대체했다(`core/src/main/assets/fonts/LICENSE.txt`).

## 구성

- `core/`: 카드 그리기, Gemini API, 위성 사진, 저장소. `EarthShelf`(준비된 장소)와 `Rotation`(위젯의 현재 카드)이 창과 위젯을 잇는다.
- `app/window/`: 창. `Windows.kt` 열기·닫기, `FloatingWindow.kt` 테두리 없는 창, `PanelActivity.kt` 일반 창, `WindowService.kt` 알림
- `app/widget/`: 홈 화면 위젯. `Widgets.kt` 창과 교대, `Cards.kt` 카드 묶음과 용량 제한
- `app/work/`: 15분 갱신. 홈 화면에 있고 창이 닫힌 것만 돌린다.

## 빌드 및 서명

```bash
cd android
GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon
```

`.github/workflows/android-apk.yml`이 PR과 main에서 빌드·테스트하고, main 빌드의 APK를 Releases의 `android-latest`에 올립니다.

서명 키가 다르면 기존 앱 위에 업데이트할 수 없습니다. 저장소 Secret `ANDROID_DEBUG_KEYSTORE`에 `~/.android/debug.keystore`를 base64로 넣으면 자동 빌드도 같은 키로 서명합니다.
