# Googlebook 앱 (창 + 홈 화면 위젯)

Windows 데스크톱 위젯(`widgets/`)의 Gemini·Photo·Earth·Orca를 Googlebook용으로 옮긴 앱 하나입니다. 평소에는 원본처럼 떠 있는 창으로 쓰고, 🖥를 누르면 홈 화면 위젯이 이어받습니다.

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
- Android는 "설정" 창이 보이는 동안 다른 앱의 떠 있는 창을 모두 숨긴다. 📌를 끈 일반 창은 숨기지 않는다.
- 📌 항상 위는 '다른 앱 위에 표시' 권한이 필요하다. 끄면 제목 표시줄이 있는 일반 창이 된다.
- API 키가 없으면 질문을 복사하고 웹을 연다. 붙여넣기는 직접 한다.
- 사진은 Android 사진 선택기로 고른다. 화면이 꺼지면 전환도 멈춘다.
- 렌더러의 수치는 `widgets/`의 픽셀 값 그대로다(1px = 1dp). 원본을 고치면 같은 값을 함께 고친다.
- Windows 글꼴은 비슷한 공개 글꼴로 대체했다(`core/src/main/assets/fonts/LICENSE.txt`).

## Orca 브릿지

`widgets/orca_*.py`를 옮긴 것입니다. 보드는 Linux VM의 [`tools/orca-board`](../tools/orca-board/README.md)가 전하므로, 처음 한 번 설치하고 연결해야 합니다. 평소에는 위젯을 쓰다가, 링크나 폴더를 끌어다 놓고 싶을 때 위젯의 고래를 눌러 창을 엽니다.

| 원본 | 창 | 홈 화면 위젯 |
|---|---|---|
| 링크 끌어다 놓기 | 같음 | 공유 메뉴 → "Orca 할 일", 또는 복사한 뒤 ＋ |
| 브라우저 탭·창 끌어다 놓기 | 없음: Chrome이 밖으로 주소를 주지 않음 | 공유 메뉴 |
| 폴더·파일 끌어다 놓기 | 파일 앱에서 같음. VM 안의 것과 VM에 공유한 폴더만 | 없음 |
| 앱 끌어다 놓기 | 없음 | 없음 |
| 마우스를 올리면 설명 | 같음 | 없음 |
| 카드 오른쪽 클릭 | 같음 (손가락은 길게 누르기) | 카드 왼쪽의 아이콘 누르기 |
| 고래·물결의 움직임 | 링크를 끌어올 때와 놓은 직후, 옮긴 카드가 빛날 때 | 멈춘 그림 |
| 카드 누르기, 동그라미, 접기, ⏩ 하늘 | 같음 | 같음 |

- Orca 창은 처음부터 📌가 꺼져 있다. Android는 파일 앱이 보이는 동안에도 떠 있는 창을 숨겨서, 📌를 켜면 폴더를 놓을 수 없다.
- 폴더는 그 폴더가 Orca 작업 공간이 되고, 파일은 주소만 든 카드가 된다. 카드를 빼도 원본은 그대로다.
- 창과 위젯은 연결 하나(`Orca.follow`)를 같이 쓴다. 요청 하나를 열어 두고 기다리며, 화면이 꺼지면 멈춘다.
- 위젯이 놓여 있는 동안 알림 하나가 남는다(`orca/OrcaService.kt`).
- 원본과 달리 마우스를 올려도 물결이 치지 않는다. Googlebook에서 한 번에 CPU 0.7초가 들었다.

### 잰 값 (Googlebook, 코어 하나 기준)

| 무엇 | CPU |
|---|---|
| 창을 켜 두기 | 60초에 0.04초 (0.07%) |
| 마우스를 올려 버튼이 나옴 | 한 번에 0.04~0.11초 |
| 고래·물결이 움직이는 동안 | 1초에 약 0.25초 |

## 구성

- `core/`: 카드 그리기, Gemini API, 위성 사진, 저장소. `EarthShelf`(준비된 장소)와 `Rotation`(위젯의 현재 카드)이 창과 위젯을 잇는다.
- `app/window/`: 창. `Windows.kt` 열기·닫기, `FloatingWindow.kt` 테두리 없는 창, `PanelActivity.kt` 일반 창, `WindowService.kt` 알림
- `app/widget/`: 홈 화면 위젯. `Widgets.kt` 창과 교대, `Cards.kt` 카드 묶음과 용량 제한
- `core/orca/`, `app/orca/`, `app/window/Orca.kt`, `app/widget/orca/`: Orca 브릿지의 그림·목록·통신, 상태와 서비스, 창, 위젯
- `app/work/`: 15분 갱신. 홈 화면에 있고 창이 닫힌 것만 돌린다.

## 빌드 및 서명

```bash
cd android
GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon
```

`.github/workflows/android-apk.yml`이 PR과 main에서 빌드·테스트하고, main 빌드의 APK를 Releases의 `android-latest`에 올립니다.

서명 키가 다르면 기존 앱 위에 업데이트할 수 없습니다. 저장소 Secret `ANDROID_DEBUG_KEYSTORE`에 `~/.android/debug.keystore`를 base64로 넣으면 자동 빌드도 같은 키로 서명합니다.
