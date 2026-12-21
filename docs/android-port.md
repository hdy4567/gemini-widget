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

## VM 빌드 및 테스트

Gradle 캐시는 VM `$HOME/.cache/gradle`을 사용합니다.

```bash
cd android
GRADLE_USER_HOME="$HOME/.cache/gradle" ./gradlew assembleDebug testDebugUnitTest --no-daemon
```

생성되는 디버그 APK 경로:
`android/app/build/outputs/apk/debug/app-debug.apk`
