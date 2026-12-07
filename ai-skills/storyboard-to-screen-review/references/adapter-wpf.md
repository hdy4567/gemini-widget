# WPF 어댑터 (v3.1.0)

파일: `assets/dotnet/DevReviewCore.cs` + `assets/wpf/DevReviewOverlay.Wpf.cs` — 둘 다 그대로 복사한다. 공통 규칙은 `review-contract.md`.
지원: .NET Framework 4.6.2+ · .NET Core 3.1+ · .NET 5+ (`UseWPF`), C# 7.3 이상. WinForms와 섞인 프로젝트에서도 이름 충돌 없음.

## ID 슬롯
```xml
<Button AutomationProperties.AutomationId="SCR01-BTN-SUBMIT" Content="주문하기" />
<TextBox x:Name="SCR01_INP_MEMO" />   <!-- AutomationId가 없으면 x:Name을 읽는다 (- 대신 _) -->
```
- 권장은 `AutomationProperties.AutomationId`(UI 테스트 도구·외부 피커도 같은 값을 읽음). `x:Name`은 대체 슬롯.
- 반복 항목: `ItemTemplate` 안 요소에 ID 하나 → 어댑터가 `ItemsControl` 안 위치로 `specIndex`(0부터)를 채운다.
- `UserControl` 하나가 화면 하나라면 루트에 `SCR03-SEC-ROOT`처럼 영역 ID를 주면 내부 요소의 `ancestor` 기준점이 된다.

## 설치
1. 프로젝트에 `DevReview\` 폴더를 만들고 두 `.cs` 파일을 넣는다.
2. 시작 코드(UI 스레드 한 번):
```csharp
// App.xaml.cs
protected override void OnStartup(StartupEventArgs e)
{
    base.OnStartup(e);
#if DEBUG
    DevTools.Review.WpfReviewOverlay.Install();
#endif
}
```
3. Release 빌드에서 파일 자체를 뺀다(**숨김 ≠ 제거**):
```xml
<!-- SDK 스타일 .csproj -->
<ItemGroup Condition="'$(Configuration)' != 'Debug'">
  <Compile Remove="DevReview\**" />
</ItemGroup>
```
```xml
<!-- 옛 .csproj (packages.config 시절): 기존 Compile 항목에 조건을 붙인다 -->
<Compile Include="DevReview\DevReviewCore.cs" Condition="'$(Configuration)' == 'Debug'" />
<Compile Include="DevReview\DevReviewOverlay.Wpf.cs" Condition="'$(Configuration)' == 'Debug'" />
```
파일 내용도 전부 `#if DEBUG` 안에 있어 두 겹으로 막힌다.

## 사용
- `Ctrl+Alt+Shift+R` → 리뷰 모드(커서가 십자로 바뀜). 요소 위에 마우스 → 테두리 + ID 라벨.
- 클릭 → 코멘트 창(`Ctrl+Enter` 저장, `Esc` 취소). 저장하면 `.review/pins.md`·`pins.jsonl`에 추가되고 Markdown이 클립보드로 복사된다.
- `Esc` → 리뷰 모드 종료. 코드로는 `WpfReviewOverlay.Toggle()` / `Enable()` / `Disable()` / `IsActive`.
- 핀 저장 위치: `DEV_REVIEW_ROOT` → exe에서 위로 `.git`·`.sln`이 있는 폴더 → exe 폴더.

**소스 줄 번호(`source`)**: XAML 소스 정보가 켜져 있으면 `Views/OrderView.xaml:42`처럼 줄까지 나온다. Visual Studio에서 F5로 디버깅하면 자동으로 켜지고, 그냥 실행할 때는 앱 시작 **전에** 환경변수 `ENABLE_XAML_DIAGNOSTICS_SOURCE_INFO=1`을 설정한다. 꺼져 있으면 `views/orderview.xaml (MyApp)`처럼 파일까지만.

추가 필드: `units: "dip"`(1/96인치), `dpiScale`, `viewModel`(DataContext 타입), `bindings`(`Text <- Order.Name`), `uiState`(enabled·focused·checked·selected·expanded·readOnly …).

## 라벨 보기 / spec-map
규칙 전체는 `spec-labels-and-mentions.md` §1–3.
- `Ctrl+Alt+Shift+T` → 라벨 보기 켜기/끄기(리뷰 모드와 따로). 코드로는 `WpfReviewOverlay.ToggleLabels()` / `ShowLabels()` / `HideLabels()` / `LabelsVisible`.
- 라벨 대상: **자기 자신에** `AutomationId`(없으면 `x:Name`) spec ID가 있는 요소 중 창 안에 실제로 보이는 것(스크롤로 가려진 것 제외). 최대 300개, 넘으면 창 오른쪽 아래에 `+N`.
- 라벨 글자: `SCR01-BTN-SUBMIT · 주문하기`(24자 넘으면 `…`), spec-map에 없는 ID는 `SCR01-BTN-X ?`. spec-map 파일이 없으면 ID만.
- 모양: 파란 점선(`#2563eb`) + 파란 바탕(`#1d4ed8`) 흰 글씨 11px. 창마다 `AdornerLayer`에 어도너 하나(`IsHitTestVisible = false`) → 클릭은 앱으로 그대로 간다.
- 켜져 있을 때만 0.5초마다 다시 그린다(창 추가·닫힘·스크롤·크기 변경 반영). 끄면 타이머와 어도너를 모두 지운다.
- spec-map 위치: 환경변수 `DEV_REVIEW_SPEC_MAP` → `<프로젝트 루트>/.review/spec-map.tsv`. 파일 시각이 바뀌면 다시 읽는다.
- 리뷰 모드 하이라이트 라벨도 `ID · label`, 코멘트 창 머리에 `설계서: label · behavior · [screen]`. 핀에는 `specLabel`·`specBehavior`가 붙는다.
- `Window`가 아닌 루트(ElementHost 안 WPF, 팝업)는 어도너 층이 없어 라벨이 안 나온다.

## 제거·검증
```powershell
dotnet build -c Release
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path bin\Release   # Result: CLEAN
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path bin\Debug     # 잡혀야 정상
```
게시(`dotnet publish -c Release`)했다면 publish 폴더도 검사한다. 단일 파일 + 압축(`EnableCompressionInSingleFile`)이면 압축 전 `obj\Release` 폴더를 검사한다.

## 동작 원리
- `InputManager.Current.PreProcessInput`에서 마우스 누름·뗌을 취소(`Handled`)하고, 왼쪽 누름이면 그 자리 요소로 핀을 만든다. 이동은 하이라이트에만 쓴다. 휠은 그대로 통과.
- 대상: `VisualTreeHelper.HitTest`(비활성 컨트롤도 맞음) → 템플릿 내부 조각(TemplatedParent가 있는 Border·ContentPresenter 등)과 WPF 내부 타입을 건너뛰고 사용자가 아는 컨트롤로 올라간다. 팝업·드롭다운·ContextMenu는 별도 창이라 `PlacementTarget`과 논리 트리로 원래 화면에 다시 연결한다.
- 하이라이트는 `AdornerLayer`, 코멘트 창은 코드로 만든 작은 `Window`.
- 단축키는 `Key.System`(Alt 조합)까지 확인한다.

## 함정
- **UI 스레드가 여러 개**: `InputManager`는 스레드마다 따로다 → 창을 띄우는 스레드마다 `Install()`.
- **WindowsFormsHost / WebView2 영역**: WPF 요소가 아니라 HWND라서 이 어댑터로는 안쪽을 못 고른다 → WinForms 어댑터를 같이 설치하거나 외부 피커(`adapter-desktop-uia.md`), 웹 영역은 웹 오버레이.
- **입력값 금지**: TextBox·PasswordBox·ComboBox·DatePicker는 `[TextBox] 라벨`처럼 종류와 라벨만(`AutomationProperties.Name`·`HelpText`·`LabeledBy`).
- **x:Name 중복**: 템플릿 안 `x:Name`은 범위가 템플릿이라 같은 이름이 여러 번 나온다 → 반복 항목은 `specIndex`로 구분된다.
- **DPI**: 좌표는 DIP(`units: "dip"`)와 물리 픽셀(`screenRect`)을 같이 남긴다. 150%에서 DIP 100 = 물리 150.
- 디버거가 붙은 앱에서 F12는 브레이크 키라 단축키로 쓰지 않는다.
