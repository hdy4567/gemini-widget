# MFC / Win32 어댑터 (v3.0.0)

파일: `assets/mfc/DevReviewOverlay.h` + `assets/mfc/DevReviewOverlay.cpp` — 그대로 복사한다(ASCII 전용 파일: 한국어 UI 문자열은 `\u` 이스케이프라 코드 페이지와 상관없이 컴파일된다). 공통 규칙은 `review-contract.md`.
지원: Visual Studio 2017+ (C++11 이상), MFC(공유 DLL·정적) 또는 순수 Win32, 유니코드·MBCS 빌드 모두, x86·x64.

## ID 슬롯
- resource.h 심볼: `#define IDC_SCR01_BTN_SUBMIT 1012` → `SCR01-BTN-SUBMIT`. 대화상자는 `IDD_SCR01_ORDER`.
  - 단, `IDD_` 이름은 **화면(창) 이름**이다: SCREEN-SPEC의 Route/Entry 칸에 적고, 핀에서는 `window`(제목)·`className`(`COrderDlg`)으로 식별된다. 런타임에는 대화상자 템플릿 ID를 알 수 없어 `specId`로 잡히지 않으며, `IDD_SCR01_ORDER`는 조각이 2개라 spec ID 문법(`SCR01-<종류>-<이름>`)에도 맞지 않는다. 이름 없는 컨트롤을 눌렀을 때 `specId`가 비는 것은 정상이다 → 리뷰할 컨트롤에 `IDC_SCR..` 이름을 준다.
- 리소스 편집기에서 컨트롤 ID를 바꾸면 resource.h·.rc가 같이 바뀐다. 기존 `IDC_BUTTON1`은 의미가 없으니 리뷰할 화면은 SCREEN-SPEC ID로 바꿔 둔다.
- 반복 항목: ListBox(`LB_ITEMFROMPOINT`)·ListView(`LVM_HITTEST`) 항목은 어댑터가 `specIndex`(0부터)를 채운다.
- 직접 그리는 영역(`CView::OnDraw`, 차트, 오너드로 목록)은 아래 **사용자 히트 테스트**로 항목별 ID를 줄 수 있다.

## 설치
1. 프로젝트에 `DevReview\` 폴더를 만들고 `.h`·`.cpp`를 넣는다.
2. vcxproj — `.cpp`는 미리 컴파일된 헤더를 쓰지 않고, Release에서는 빌드에서 뺀다:
```xml
<ItemGroup>
  <ClCompile Include="DevReview\DevReviewOverlay.cpp">
    <PrecompiledHeader>NotUsing</PrecompiledHeader>
    <ExcludedFromBuild Condition="'$(Configuration)'=='Release'">true</ExcludedFromBuild>
  </ClCompile>
  <ClInclude Include="DevReview\DevReviewOverlay.h" />
</ItemGroup>
```
   (IDE에서는 파일 속성 → C/C++ → 미리 컴파일된 헤더: 사용 안 함, Release 구성에서 "빌드에서 제외: 예")
3. 시작 코드 — 메인 창(또는 대화상자)을 띄우기 전, UI 스레드에서 한 번:
```cpp
// MyApp.cpp
#include "pch.h"            // 또는 stdafx.h — 항상 맨 위
#ifdef _DEBUG
#include "DevReview/DevReviewOverlay.h"
#endif

BOOL CMyApp::InitInstance()
{
    // ...
#ifdef _DEBUG
    DevReview::Install();   // 대화상자 기반 앱: dlg.DoModal() 전에 호출
#endif
    // ...
}
```
   순수 Win32는 메시지 루프 시작 전에 `DevReview::Install();`.
4. **정적 MFC**(MFC를 정적 라이브러리로 사용)면 전처리기 정의에 `DEVREVIEW_MFC`를 추가해야 대화상자·뷰의 MFC 클래스 이름(`COrderDlg`)이 핀에 들어간다(공유 DLL은 `_AFXDLL`로 자동).

C++은 `DEBUG`가 아니라 **`_DEBUG`**다. `#if DEBUG`로 쓰면 항상 거짓이 되어 아무것도 안 뜬다.

## resource.h 찾기
런타임에는 숫자 ID만 있으므로 resource.h를 읽어 이름을 되찾는다. 순서:
1. `DevReview::Install(L"C:\\src\\MyApp\\resource.h;C:\\src\\Common\\resource.h")`
2. 환경변수 `DEV_REVIEW_RESOURCE_H`(같은 `;` 목록)
3. exe 폴더에서 위로 6단계까지, 각 단계와 그 바로 아래 하위 폴더의 `resource.h`(`.git`·`x64`·`Debug`·`Release` 등은 건너뜀)

찾으면 `nativeId`(`IDC_SCR01_BTN_SUBMIT`), `controlId`(숫자), `resourceHeader`, `source`(같은 폴더 `.rc`에서 그 심볼이 처음 나오는 줄)가 채워진다. 표준 ID(`IDOK`·`IDCANCEL`…)는 resource.h에 없어도 이름이 나온다.

## 사용
- `Ctrl+Alt+Shift+R` → 리뷰 모드(켜질 때 안내 토스트). 컨트롤 위에 마우스 → 테두리 + ID 라벨.
- 클릭 → 코멘트 창(`Ctrl+Enter` 저장, `Esc` 취소) → `.review/pins.md`·`pins.jsonl` + 클립보드.
- `Esc` → 종료. 코드로는 `DevReview::Toggle()` / `IsActive()` / `Uninstall()`.
- `platform`은 MFC면 `mfc`, 아니면 `win32`. 추가 필드: `boundingBoxDlu`(대화상자 단위 — .rc 파일의 숫자와 바로 비교 가능), `className`(MFC 클래스), `controlId`, `resourceHeader`, `dpiScale`.
- 텍스트 입력칸은 값 대신 바로 앞 Static 라벨(`[Edit] 고객명`), 비밀번호 칸은 `[Edit:password]`.

### 사용자 히트 테스트 (직접 그리는 화면)
```cpp
#ifdef _DEBUG
static bool ChartHitTest(HWND hwnd, POINT pt, wchar_t* id, int idChars, RECT* rcItem)
{
    if (GetDlgCtrlID(hwnd) != IDC_SCR03_CHT_SALES) return false;
    int bar = HitBar(hwnd, pt, rcItem);                // 앱의 기존 계산 로직
    if (bar < 0) return false;
    wcscpy_s(id, idChars, L"SCR03-CHT-SALES-BAR");     // 문자열 그대로(조립 금지)
    return true;
}
// Install() 다음에:
DevReview::SetCustomHitTest(ChartHitTest);
#endif
```

## 라벨 보기 · spec-map
공통 규칙은 `spec-labels-and-mentions.md` §1~3. MFC/Win32에서 다른 점만 적는다.
- `Ctrl+Alt+Shift+L` → 라벨 켜기/끄기(리뷰 모드와 따로, 자동 반복 무시). 코드로는 `DevReview::ToggleLabels()` / `LabelsVisible()`.
- spec-map 찾기: 환경변수 `DEV_REVIEW_SPEC_MAP`(그 파일이 있을 때) → `<프로젝트 루트>\.review\spec-map.tsv`(루트는 핀 저장 위치와 같음). 파일 시각이 바뀌면 다시 읽는다. 파일이 없으면 라벨은 ID만(`?` 없음).
- 대상: 그 UI 스레드의 보이는 최상위 창 안에서, **자기 컨트롤 ID**의 resource.h 이름이 spec ID인 보이는 컨트롤만(부모 창 클리핑 반영). 직접 그리는 항목(사용자 히트 테스트)은 라벨 대상이 아니다.
- 모양: 최상위 창마다 그 창이 소유한 클릭 통과 레이어드 창 1개(`WS_EX_TRANSPARENT`·`WS_EX_LAYERED`·`WS_EX_NOACTIVATE`·`WS_EX_TOOLWINDOW`, 항상 위 아님 → 다른 프로그램 창을 가리지 않음). 점선 `#2563eb`, 라벨 `#1d4ed8` 흰 글씨 11px(DPI 비례, 오버레이와 같은 글꼴).
- 300개를 넘으면 넘친 창의 오른쪽 아래에 `+N`. 갱신은 켜져 있을 때 0.5초 타이머(`SetTimer`)로만, 바뀐 게 없으면 다시 그리지 않는다. 끄거나 `Uninstall()`하면 타이머·레이어 창·글꼴을 모두 정리.
- 핀: spec-map에 ID가 있으면 `specLabel`·`specBehavior`가 JSON·Markdown에 붙고, 하이라이트 라벨은 `ID · label`, 코멘트 창 머리에 label · screen + behavior가 나온다.

## 제거·검증
```powershell
msbuild MyApp.sln /p:Configuration=Release /p:Platform=x64
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path x64\Release   # Result: CLEAN
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path x64\Debug     # 잡혀야 정상
```
Debug exe에는 표식이 UTF-16 문자열로 들어 있어 검사 스크립트가 잡는다(UTF-16도 검사함).

## 동작 원리
- **스레드 마우스 훅**(`WH_MOUSE`, 그 UI 스레드 전용 — 다른 프로그램에 영향 없음): 리뷰 모드에서 클라이언트 영역 마우스 버튼 메시지를 삼키고, 왼쪽 누름이면 핀을 만든다. 테두리·제목 표시줄·휠은 통과. 메뉴(`#32768`)와 오버레이 자신의 창은 건너뛴다.
- **스레드 키보드 훅**: `Ctrl+Alt+Shift+R`(자동 반복 무시)과 `Esc`.
- **대상**: 최상위 창의 모든 자식 창 중 클릭 지점을 포함하는 **가장 작은** 보이는 창 → 비활성 컨트롤·그룹 박스 안 컨트롤도 정확히 잡힌다. 그 뒤 사용자 히트 테스트, 목록 항목.
- **spec ID**: 대상부터 부모 방향으로 `GetDlgCtrlID` → resource.h 이름 → 변환(contract §2).
- 하이라이트는 클릭이 통과하는 레이어드 창(`HTTRANSPARENT`), 코멘트 창은 자체 모달 루프(소유 창 비활성화, `IsDialogMessage`).

## 함정
- **미리 컴파일된 헤더**: `.cpp`를 "사용 안 함"으로 두지 않으면 C1010(pch.h 없음) 오류. `.h`는 항상 pch 다음에 include.
- **UI 스레드가 여러 개**: 훅은 스레드마다 → 각 UI 스레드에서 `Install()`.
- **DLU vs 픽셀**: .rc 좌표는 대화상자 단위다. 크기 요청을 반영할 때는 `boundingBoxDlu`를 보고 .rc를 고친다.
- **DPI 인식 안 함(unaware) 앱**: Windows가 확대해 그리므로 `boundingBox`는 앱 좌표(96 DPI 기준), `screenRect`·`dpiScale`도 같이 본다.
- **ActiveX·브라우저 컨트롤 내부**: 다른 기술이라 호스트 창까지만 잡힌다 → 외부 피커(`adapter-desktop-uia.md`).
- **소스 파일 인코딩**: 어댑터 파일은 ASCII라 C4819 경고가 없다. 프로젝트 쪽 한국어 문자열은 `/utf-8` 또는 BOM 있는 UTF-8로 저장한다.
