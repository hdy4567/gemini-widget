# ADB 포트 위젯

무선 디버깅 포트 5자리를 보여주는 1×1 홈 화면 위젯(Googlebook). 누르면 무선 디버깅을 껐다 켜고 새 포트를 표시한다. Gemini Widgets와는 별개의 앱이다.

- 빌드: `cd android && ./gradlew :adbport:assembleDebug` → `adbport/build/outputs/apk/debug/adbport-debug.apk`
- 설치 후 한 번: `adb shell pm grant --user <사용자 번호> com.hdy4567.adbport android.permission.WRITE_SECURE_SETTINGS`
  (번호는 `adb shell am get-current-user`. 앱을 지우면 다시 해야 한다.)
- 누르면 ADB 연결이 끊긴다. 위젯의 새 번호로 `adb connect <IP>:<번호>`.
- 포트는 기기가 mDNS로 알리는 값에서 읽는다(`PortFinder.kt`).
- 애니메이션은 홈 화면 앱이 재생한다. 앱은 단계마다 레이아웃을 한 번만 보낸다(`Ui.kt`의 `Phase`).
- 문제가 생기면: `adb logcat -s adbport`
