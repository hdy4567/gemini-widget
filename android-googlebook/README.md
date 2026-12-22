# Gemini Widgets — Googlebook 버전

Windows 데스크톱 위젯(`widgets/`)의 Gemini·Photo·Earth를 Googlebook용 창 앱으로 옮긴 것입니다. 홈 화면에 붙이는 위젯은 [`android/`](../docs/android-port.md)입니다. 두 앱은 따로 설치되고 설정도 따로 저장합니다.

## 원본과 같은 점

- **Photo**: 기본 10초 전환(5초·10초·30초·1분·5분), 210ms 페이드, ◀ ⏸ ▶, 액자 20종, 크기 4종
- **Earth**: 30초 전환, 다음 장소 5곳 미리 받기, 1분마다 시계 갱신, 보딩패스 7종과 마우스를 올렸을 때의 모양, 크기 4종
- **Gemini**: 창에 직접 입력, Enter 전송·Shift+Enter 줄바꿈·Esc 숨김, 주소 변경, 메모, API 키, 답변 카드
- **창**: 끌어서 이동, ↘ 크기 조절, 오른쪽 클릭 메뉴, 마우스를 올리면 나오는 버튼, 위치·크기 기억, 원본과 같은 초기 배치

## 다른 점

| 원본 | 여기 |
|---|---|
| 🖥 바탕화면 뒤에 고정 | 위치와 크기만 잠근다. Android 앱은 창을 바탕화면 뒤에 둘 수 없다 |
| 📌 항상 위 | '다른 앱 위에 표시' 권한이 필요하다. 끄면 제목 표시줄이 있는 일반 창이 된다 |
| 트레이 아이콘 | 알림(모두 열기 · 숨기기 · 완전 종료) |
| API 키가 없으면 브라우저에 자동으로 붙여넣기 | 질문을 복사하고 웹을 연다. 붙여넣기는 직접 한다 |
| Google 포토 Picker API | Android 사진 선택기. 계정은 선택기의 설정에서 바꾼다 |
| 화면이 꺼져도 전환 | 화면이 꺼지면 멈춘다 |
| Orca, Dev 위젯 | 없음 |

## 구조

- `Windows.kt` 창 열기·숨기기·📌 전환, `FloatingWindow.kt` 테두리 없는 창, `PanelActivity.kt` 일반 창, `WindowService.kt` 알림
- `Gemini.kt`, `Photo.kt`, `Earth.kt` 각 창의 내용과 동작, `Controls.kt` 버튼·메뉴·끌기
- 그림은 `android/core`의 렌더러가 그린다
