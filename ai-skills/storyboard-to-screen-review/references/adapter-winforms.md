# WinForms 어댑터 (v3.1.0)

파일: `assets/dotnet/DevReviewCore.cs` + `assets/winforms/DevReviewOverlay.WinForms.cs` — 둘 다 그대로 복사한다. 공통 규칙은 `review-contract.md`.
지원: .NET Framework 4.6.2+ · .NET Core 3.1+ · .NET 5+ (`UseWindowsForms`), C# 7.3 이상. WPF와 섞인 프로젝트에서도 이름 충돌 없음.

## ID 슬롯
- 컨트롤 `Name`(디자이너 속성 창의 (Name) = 필드 이름): `SCR01_BTN_SUBMIT` → `SCR01-BTN-SUBMIT`.
- 메뉴·툴바 항목(`ToolStripItem`)도 `Name`을 읽는다: `SCR01_NAV_FILE_OPEN`.
- 반복 항목: ListBox·ListView 항목과 DataGridView 행은 어댑터가 위치로 `specIndex`(0부터)를 채운다. DataGridView는 `cell`(행·열)도 남긴다.
- 사용자 `UserControl` 루트에 `SCR03_SEC_ROOT`처럼 영역 이름을 주면 내부 컨트롤의 `ancestor` 기준점이 된다.

## 설치
1. `DevReview\` 폴더에 두 `.cs` 파일을 넣는다.
2. `Program.Main`에서 `Application.Run` **전에**:
```csharp
[STAThread]
static void Main()
{
    ApplicationConfiguration.Initialize();   // .NET 6+ (옛 프로젝트는 EnableVisualStyles 등)
#if DEBUG
    DevTools.Review.WinFormsReviewOverlay.Install();
#endif
    Application.Run(new MainForm());
}
```
3. Release 빌드에서 파일 자체를 뺀다:
```xml
<!-- SDK 스타일 .csproj -->
<ItemGroup Condition="'$(Configuration)' != 'Debug'">
  <Compile Remove="DevReview\**" />
</ItemGroup>
```
옛 .csproj는 각 `<Compile Include="DevReview\…" />`에 `Condition="'$(Configuration)' == 'Debug'"`를 붙인다.

## 사용
- `Ctrl+Alt+Shift+R` → 리뷰 모드. 컨트롤 위에 마우스 → 테두리 + ID 라벨.
- 클릭 → 코멘트 창(`Ctrl+Enter` 저장, `Esc` 취소) → `.review/pins.md`·`pins.jsonl` + 클립보드.
- `Esc` → 종료. 코드로는 `WinFormsReviewOverlay.Toggle()` / `IsActive`.
- 추가 필드: `units: "px"`, `dpiScale`, `cell`, `container`(사용자 Form·UserControl 전체 이름), `uiState`(enabled·focused·checked·selected·readOnly).
- `source`는 없다(디자이너 코드 줄을 런타임에 알 수 없음) → AI는 `nativeId`(필드 이름)로 `*.Designer.cs`를 grep한다.

## 라벨 보기 / spec-map
규칙 전체는 `spec-labels-and-mentions.md` §1–3.
- `Ctrl+Alt+Shift+T` → 라벨 보기 켜기/끄기(리뷰 모드와 따로). 코드로는 `WinFormsReviewOverlay.ToggleLabels()` / `ShowLabels()` / `HideLabels()` / `LabelsVisible`.
- 라벨 대상: **자기 자신의** `Name`이 spec ID인 컨트롤·ToolStrip 항목 중 폼 안에 실제로 보이는 것(부모 영역 밖으로 스크롤된 것 제외). 최대 300개, 넘으면 오른쪽 아래에 `+N`.
- 라벨 글자: `SCR01-BTN-SUBMIT · 주문하기`(24자 넘으면 `…`), spec-map에 없는 ID는 `SCR01-BTN-X ?`. spec-map 파일이 없으면 ID만.
- 모양: 파란 점선(`#2563eb`) + 파란 바탕(`#1d4ed8`) 흰 글씨 11px. 열린 폼마다 그 폼 클라이언트 영역을 덮는 투명 창 하나(하이라이트와 같은 `WS_EX_TRANSPARENT | WS_EX_LAYERED`, 폼이 Owner) → 클릭은 앱으로 그대로 간다. 다른 앱 위로는 올라가지 않는다.
- 켜져 있을 때만 0.5초마다 다시 계산한다(폼 이동·크기 변경·스크롤·새 폼 반영). 끄면 타이머와 창을 모두 닫는다.
- spec-map 위치: 환경변수 `DEV_REVIEW_SPEC_MAP` → `<프로젝트 루트>/.review/spec-map.tsv`. 파일 시각이 바뀌면 다시 읽는다.
- 리뷰 모드 하이라이트 라벨도 `ID · label`, 코멘트 창 머리에 `설계서: label · behavior · [screen]`. 핀에는 `specLabel`·`specBehavior`가 붙는다.
- 열린 드롭다운 메뉴 항목은 라벨 대상이 아니다(리뷰 모드로는 고를 수 있음).

## 제거·검증
```powershell
dotnet build -c Release
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path bin\Release   # Result: CLEAN
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path bin\Debug     # 잡혀야 정상
```

## 동작 원리
- `IMessageFilter`(`Application.AddMessageFilter`)로 스레드의 메시지 루프에서 마우스 버튼 메시지(누름·뗌·더블클릭, 0x0201–0x020D)를 삼킨다. 휠(0x020A)과 창 테두리(비클라이언트) 메시지는 통과 → 리뷰 중에도 스크롤·창 이동 가능.
- 대상: 클릭 좌표에서 `GetChildAtPoint(Skip.Invisible)`로 가장 안쪽 컨트롤(비활성 컨트롤 포함 — 비활성 컨트롤의 클릭은 부모로 가기 때문). ToolStrip은 `GetItemAt`, 목록·그리드는 행 위치까지.
- 하이라이트는 클릭이 통과하는 투명 레이어드 창(`WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE`), 코멘트 창은 일반 모달 Form.

## 함정
- **UI 스레드가 여러 개**: 메시지 필터는 스레드마다 → 각 UI 스레드에서 `Install()`.
- **네이티브 자식 창**(WebBrowser·ActiveX·WebView2): 안쪽은 WinForms 컨트롤이 아니라 호스트 컨트롤까지만 잡힌다. 웹 영역은 웹 오버레이, 나머지는 외부 피커.
- **직접 그리는 컨트롤**(차트·OwnerDraw): 컨트롤 하나로만 잡힌다 → 컨트롤 이름에 영역 ID를 주고, 세부 위치는 `clickPoint`로 전달된다.
- **입력값 금지**: TextBox·ComboBox·NumericUpDown·DateTimePicker는 `[TextBox] 접근성 이름`만. (WinForms는 라벨이 없으면 접근성 이름에 입력값을 내보내는데, 어댑터는 `AccessibleName` 속성만 읽으므로 안전하다.)
- 디자이너가 만든 이름(`button7`)은 의미가 없다 → 리뷰할 화면은 SCREEN-SPEC ID로 이름을 바꿔 둔다(디자이너에서 (Name) 변경 = 필드 이름 변경).
