# Android 위젯 리팩토링 (Jetpack Glance + Kotlin)

Windows 데스크톱 위젯(`widgets/`, Python/Tkinter)을 Android 호스트 환경에서 사용할 수 있도록 Kotlin + Jetpack Glance 기반으로 포팅·구현한 프로젝트입니다.

## 진행 현황

| 단계 | 내용 | 상태 |
|---|---|---|
| **1단계** | 공통 코어(`:core`) + `GeminiWebApiClient` Kotlin 포팅 + Gemini Glance 위젯 + 팝업 입력창(`GeminiPromptActivity`) + APK 빌드·테스트 | ✅ 완료 |
| **2단계** | Earth 위젯(위성 모자이크·보딩패스 스텁 7종) + Photo 위젯(Android Photo Picker·프레임 20종) + 디스크 캐시 + `WorkManager` 스케줄러 | ✅ 완료 |
| **3단계** | Orca 연동: PC Orca 상태 JSON(`docs/orca-bridge-sync.md` 카드 스키마 재활용) 읽기 전용 상태 위젯 | ⏸ **임시 보류** |

## 모듈 구성

- `android/core/`:
  - `gemini/GeminiWebApiClient.kt`: `widgets/api_client.py` 포팅 (`OkHttp` + Coroutines, 200/400/401/403/429/Timeout/Network 오류 처리)
  - `earth/`: `EarthGeo.kt`, `EarthRepository.kt`, `EarthCardRenderer.kt` (위성 타일 모자이크, 7종 보딩패스 스텁, 미니맵, 현지 시각, Open-Meteo 기온)
  - `photo/`: `PhotoStorageManager.kt`, `PhotoFrameRenderer.kt` (Android Photo Picker 연동, EXIF 회전·촬영일 보존, 20종 액자 프레임)
  - `cache/WidgetCacheManager.kt`, `settings/WidgetSettingsStore.kt`
- `android/app/`:
  - `widget/gemini/GeminiGlanceWidget.kt`: Material You 다크 퍼플 테마 Glance 위젯
  - `ui/GeminiPromptActivity.kt`: 반투명 팝업 입력창, 스크롤 답변 카드, 원클릭 복사, Task 메모, API 키 설정
  - `widget/earth/EarthGlanceWidget.kt`, `ui/EarthConfigActivity.kt`: Earth 위성 보딩패스 위젯 및 설정
  - `widget/photo/PhotoGlanceWidget.kt`, `ui/PhotoConfigActivity.kt`: Photo 액자 위젯 및 설정
  - `work/`: `EarthUpdateWorker.kt`, `PhotoUpdateWorker.kt`, `WidgetWorkScheduler.kt`

## 원본 디자인과의 관계

- 렌더러의 수치는 `widgets/`의 픽셀 값 그대로다(1px = 1dp, Earth 320×284, Photo 320×240). `scale`은 해상도만 높인다. 원본을 고치면 같은 값을 함께 고친다.
- 카드는 저장된 원본(위성 사진, 고른 사진)에서 위젯 크기에 맞춰 그때그때 그린다. 완성된 카드는 저장하지 않는다.
- Windows 글꼴은 비슷한 공개 글꼴로 대체했다(`core/src/main/assets/fonts/LICENSE.txt`).
- 마우스를 올리면 나오던 버튼은 위젯을 누르면 6초쯤 나온다. 보딩패스 부분을 누르면 항공권 검색이 열린다.
- Android 위젯의 한계로 다른 점: 입력은 팝업에서 하고, 자동 전환은 최소 15분이며, 전환 페이드가 없다.
- `RenderSamplesTest`가 모든 액자와 스텁을 `core/build/render-samples`에 그려 원본과 비교할 수 있다.

## VM 빌드 및 테스트

Gradle 캐시는 VM `$HOME/.cache/gradle`을 사용합니다.

```bash
cd android
GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon
```

생성되는 디버그 APK 경로:
`android/app/build/outputs/apk/debug/app-debug.apk`

## 자동 빌드

`.github/workflows/android-apk.yml`이 PR과 main에서 빌드·테스트하고, main 빌드의 APK를 Releases의 `android-latest`에 올립니다.
