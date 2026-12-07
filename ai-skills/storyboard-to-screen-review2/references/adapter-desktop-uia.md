# 외부 피커 — UI Automation (v3.0.0)

파일: `scripts/uia-review-picker.ps1` (+ 같은 스킬의 `assets/dotnet/DevReviewCore.cs`를 읽어 씀). 공통 규칙은 `review-contract.md`.
**앱 코드 0줄**: 실행 중인 아무 Windows 데스크톱 앱(WPF·WinForms·MFC/Win32·Qt·Electron·Java …)을 밖에서 가리켜 핀을 만든다. 앱에 아무것도 들어가지 않으므로 배포 제거 작업이 없다.

## 언제 쓰나
| 상황 | 추천 |
|---|---|
| 코드를 고칠 수 없는 앱, 빌드 설정을 건드리기 싫을 때, 빨리 한번 리뷰 | **이 피커** |
| 소스 줄·바인딩·ViewModel·정확한 목록 인덱스가 필요 | 내장 어댑터(`adapter-wpf.md` 등) |
| 웹 화면(Electron·WebView2 안 포함) | 웹 오버레이가 더 자세함 |

## 실행
```powershell
powershell -ExecutionPolicy Bypass -File <skill>\scripts\uia-review-picker.ps1 -ProjectRoot C:\src\MyApp
# MFC/Win32: resource.h를 직접 지정(여러 개는 ;로)
powershell -ExecutionPolicy Bypass -File <skill>\scripts\uia-review-picker.ps1 -ProjectRoot C:\src\MyApp -ResourceHeader "MyApp\resource.h;Common\resource.h"
```
- 오른쪽 아래에 작은 안내 창이 뜬다(항상 위). 이 창을 닫으면 끝.
- Windows PowerShell 5.1에서 동작한다. PowerShell 7에서 실행하면 자동으로 `powershell.exe`로 다시 띄운다.
- 핀 저장 위치: `-ProjectRoot` → `DEV_REVIEW_ROOT` → 현재 폴더에서 위로 `.git`·`.sln`이 있는 폴더 → 현재 폴더. `.review/` 아래에 쌓인다.

## 사용
1. 리뷰할 요소 위에 마우스를 올리고 **`Ctrl+Shift+Alt+P`**.
2. 요소에 테두리 + ID 라벨이 뜨고 코멘트 창이 열린다(`Ctrl+Enter` 저장, `Esc` 취소).
3. 저장하면 `.review/pins.md`·`pins.jsonl`에 추가되고 Markdown이 클립보드로 복사된다 → AI 채팅에 붙여넣기 또는 "리뷰 반영해".

리뷰 모드가 따로 없다 — 단축키를 누른 순간 마우스 아래 요소를 집는다. 그래서 앱의 클릭을 막을 필요가 없고, 드롭다운을 연 상태에서도(단축키에 반응해 닫히지 않는 한) 항목을 집을 수 있다.

## 무엇을 읽나
| 필드 | 출처 |
|---|---|
| `specId` | AutomationId: WPF는 `AutomationProperties.AutomationId`(없으면 `x:Name`), WinForms는 컨트롤 `Name`. Win32/MFC는 컨트롤 ID 숫자 → resource.h에서 `IDC_…` 이름 복원 |
| `specIdFrom` · `specIndex` | 가까운 조상까지 올라가며 찾음 · 목록·트리·그리드 항목 위치(`PositionInSet`, 그리드는 행) |
| `source` | Win32/MFC에서 resource.h를 찾았으면 같은 폴더 `.rc`의 줄. 그 외는 없음 |
| `componentHint` | `ControlType:클래스 (프레임워크) < 최상위 창` 예: `Button:Button (WPF) < Window:Window "주문"` |
| `selector` | 창 → 요소 경로, 각 단계 `타입#AutomationId "이름"` |
| `textSnippet` | 요소 이름(앞 80자). 입력칸은 `[Edit] 라벨`, 비밀번호는 `[Edit:password]` |
| `boundingBox` · `screenRect` · `dpiScale` | 최상위 창 클라이언트 기준 / 화면 기준 물리 픽셀 / 모니터 배율 |
| `uiState` | enabled · focused · checked · selected · expanded · readOnly · offscreen |
| 추가 | `frameworkId`(WPF·WinForm·Win32·Chrome …), `className`, `controlId`, `resourceHeader`, `cell`, `process` |

## 라벨 보기 / spec-map
- spec-map(`DEV_REVIEW_SPEC_MAP` → `<ProjectRoot>/.review/spec-map.tsv`, `spec-labels-and-mentions.md` §1)에 ID가 있으면 핀에 `specLabel`·`specBehavior`가 붙고, 집을 때 하이라이트 라벨이 `ID · label`로 나온다. 파일이 없으면 지금처럼 ID만.
- 피커에는 라벨 보기(`Ctrl+Alt+Shift+L`)가 없다. 화면 전체 라벨은 앱 안 어댑터(WPF·WinForms 등)에서 켠다.

## 자가 진단 (UI 없이)
```powershell
powershell -ExecutionPolicy Bypass -File <skill>\scripts\uia-review-picker.ps1 -SelfTest -X 800 -Y 600
```
그 화면 좌표(물리 픽셀)의 요소를 핀 JSON으로 출력한다(한글은 `\uXXXX`). `-Comment "내용"`을 붙이면 `.review`에 저장까지 한다. `-X`/`-Y`를 빼면 현재 마우스 위치.

## 함정
- **관리자 권한 앱**: 일반 권한 피커는 관리자 권한으로 실행된 앱을 읽지 못한다(UIPI) → 피커도 관리자 PowerShell에서 실행.
- **입력값이 이름으로 새는 프레임워크**: WinForms 등은 라벨이 없으면 입력된 글자를 접근성 이름으로 내보낸다. 피커는 입력칸의 이름을 `LabeledBy` 라벨 또는 "값과 다르다고 확인된 이름"만 쓰고, 비밀번호 칸은 이름도 쓰지 않는다. 그래도 공유 전에 `pins.md`를 한 번 훑는다.
- **접근성 정보가 빈약한 앱**(직접 그리는 컨트롤, 게임 엔진, 일부 Java·Qt 위젯): 큰 영역 하나로만 잡힌다 → `clickPoint`와 코멘트로 위치를 설명하거나 내장 어댑터를 쓴다.
- **Chromium 기반 앱**(Electron·브라우저): 처음 조회 때 접근성 트리가 아직 없을 수 있다 → 한 번 더 누른다. 웹 내용은 웹 오버레이가 훨씬 자세하다.
- **단축키 충돌**: 다른 프로그램이 `Ctrl+Shift+Alt+P`를 쓰면 시작할 때 경고하고 종료한다. 열린 메뉴는 Alt 키 입력으로 닫힐 수 있다.
- **응답 없는 앱**: 8초 안에 답이 없으면 "요소를 찾지 못했어요"로 끝낸다(피커가 멈추지 않음).
- 피커 자신의 창(안내 창·코멘트 창)은 리뷰할 수 없다.
