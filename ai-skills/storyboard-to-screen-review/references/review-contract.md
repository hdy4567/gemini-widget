# 리뷰 계약 (모든 플랫폼 공통) — v3.1.0

웹·WPF·WinForms·MFC/Win32·Tkinter·외부 피커(UI Automation)가 **같은 ID 규칙, 같은 핀 데이터, 같은 Markdown**을 쓰기 위한 약속이다. 새 플랫폼 어댑터도 이 문서만 지키면 AI가 똑같이 읽고 찾아간다.

목차: 1 ID 문법 · 2 플랫폼별 ID 표기 · 3 핀 데이터와 Markdown · 4 장착 방식 · 5 숨김 vs 제거 · 6 핸드오프 · 7 개인정보 · 8 새 어댑터 체크리스트

---

## 1. Spec ID 문법

정규식: `^(SCR\d{2,3}|CMN)-[A-Z0-9]+(-[A-Z0-9]+)+$`

- 형태: `<화면>-<종류>-<이름>[-<이름>…]` — 예: `SCR01-BTN-SUBMIT`, `SCR03-INP-START-DATE`, `CMN-HDR-MAIN`
- 화면: `SCR` + 숫자 2–3자리 (SCREEN-SPEC의 Screen ID와 같은 값). 여러 화면이 같이 쓰는 컴포넌트는 `CMN`.
- 종류 약어:

| 약어 | 뜻 | 약어 | 뜻 |
|---|---|---|---|
| `BTN` | 버튼 | `NAV` | 내비게이션·메뉴 |
| `INP` | 입력칸(텍스트·숫자·날짜) | `HDR` | 헤더 |
| `SEL` | 선택(드롭다운·콤보) | `FTR` | 푸터 |
| `CHK` | 체크박스·토글 | `FRM` | 폼 |
| `RAD` | 라디오 | `SEC` | 섹션·영역·패널 |
| `TXT` | 텍스트·라벨 | `LNK` | 링크 |
| `IMG` | 이미지·아이콘 | `MSG` | 메시지·토스트·빈 상태 |
| `LST` | 목록·표·그리드 | `CHT` | 차트 |
| `CARD` | 카드 | `VID` | 영상·미디어 |
| `MDL` | 모달·대화상자 | `TAB` | 탭 |

  새 약어가 필요하면 대문자 3–4자로 만들고 SCREEN-SPEC 용어표에 추가한다.

규칙
1. **의미 있는 이름**: `SCR01-BTN-1`, `SCR01-SEC-DIV3` 대신 `SCR01-BTN-SUBMIT`, `SCR01-SEC-SUMMARY`.
2. **구분자는 `-`만**: 이름 조각 안에 `_`를 쓰지 않는다(데스크톱 표기에서 `-`가 `_`로 바뀌므로 되돌릴 수 없게 된다).
3. **소스에 글자 그대로 한 번**: `'SCR01-BTN-' + kind`처럼 조립하지 않는다. grep 한 번에 파일:줄이 나와야 한다.
4. **반복 항목**(목록 행·카드): 템플릿에 ID 하나 + 인덱스. 웹은 `data-spec-index="{i}"`, 데스크톱 어댑터는 목록 안 위치를 자동으로 계산한다. 인덱스는 0부터.
5. **재사용 금지**: 지운 ID는 다시 쓰지 않는다(예전 핀이 엉뚱한 요소를 가리킨다). 이름을 바꾸면 SCREEN-SPEC에 `(구 SCR01-BTN-OK)`라고 남긴다.
6. 한 화면에 같은 ID 두 번 금지(4번 반복 항목 제외).

## 2. 플랫폼별 ID 표기와 변환

| 플랫폼 | ID를 넣는 곳 | 표기 예 |
|---|---|---|
| 웹 (React·Vue·Svelte·Angular·HTML) | `data-spec-id` 속성 (없으면 `data-testid`·`data-test`·`data-cy`도 읽음) | `data-spec-id="SCR01-BTN-SUBMIT"` |
| WPF | `AutomationProperties.AutomationId` (권장) · 대체로 `x:Name` | `AutomationProperties.AutomationId="SCR01-BTN-SUBMIT"` · `x:Name="SCR01_BTN_SUBMIT"` |
| WinForms | 컨트롤 `Name`(디자이너 필드 이름) · ToolStrip 항목 `Name` | `SCR01_BTN_SUBMIT` |
| MFC / Win32 | resource.h 심볼 | `IDC_SCR01_BTN_SUBMIT` (대화상자 `IDD_SCR01_ORDER` — 이건 화면(창) 이름이라 SCREEN-SPEC Route/Entry에 적는다. spec ID가 아니고 런타임에 템플릿 ID를 알 수 없어 핀에서는 `window`·`className`으로 식별) |
| Tkinter | 위젯 `name=` (Tk 이름은 대문자로 시작할 수 없어 소문자) | `name="scr01_btn_submit"` |
| 외부 피커 (UIA) | 앱이 내보내는 AutomationId (WPF·WinForms는 위와 같음, Win32는 컨트롤 ID 숫자 → resource.h로 이름 복원) | — |
| 참고: Flutter · Qt · Android · iOS | `Key`/`Semantics(identifier:)` · `objectName` · `@+id/scr01_btn_submit` · `accessibilityIdentifier` | 이 스킬에 어댑터 없음. 같은 ID 규칙만 따른다 |

**변환 규칙** — 어느 표기든 같은 ID로 본다: ① 대문자로 ② `_` → `-` ③ 앞의 `IDC-`·`IDD-` 제거.
`IDC_SCR01_BTN_SUBMIT` · `SCR01_BTN_SUBMIT` · `scr01_btn_submit` → 모두 `SCR01-BTN-SUBMIT`.

**AI가 찾을 때**: `rg -i "SCR01[-_]BTN[-_]SUBMIT"` 한 번이면 모든 표기가 잡힌다. `scripts/check-spec-ids.ps1`도 이 규칙으로 명세와 소스를 대조한다.

## 3. 핀 데이터와 Markdown

### 3.1 필드
원문 6개 필드 — 이름 그대로, 항상 들어간다(값이 없으면 `null`):

| 필드 | 뜻 |
|---|---|
| `specId` | 가장 가까운 spec ID (자기 자신 또는 조상) |
| `componentHint` | 웹: 컴포넌트 이름 체인(`OrderForm < CheckoutPage`) 또는 태그+클래스 요약 · 데스크톱: 컨트롤 타입 체인(`Button < OrderView`) |
| `selector` | 웹: 고유 CSS 선택자 · 데스크톱: 창→요소 경로(`Dialog "주문" > Button#IDC_SCR01_BTN_SUBMIT`) |
| `boundingBox` | `{x, y, width, height}` — 웹: 뷰포트 기준 CSS px(+`viewport`) · 데스크톱: 창 클라이언트 영역 기준(`units` 참고) |
| `textSnippet` | 보이는 텍스트 앞 80자. 입력칸은 값 대신 `[Edit] 라벨` |
| `comment` | 사용자의 요청 |

공통 확장:

| 필드 | 뜻 |
|---|---|
| `pinId` | `R-001`부터. 저장소(브라우저 저장소 또는 `.review/pins.md`) 안에서 1씩 증가 |
| `status` | `open` · `resolved` · `wontfix` · `needs-info` |
| `platform` | `web` · `wpf` · `winforms` · `mfc` · `win32` · `tkinter` · `uia` |
| `specIdAttr` | ID를 읽은 곳: `data-spec-id`, `AutomationId`, `x:Name`, `Name`, `ToolStripItem.Name`, `resource.h`, `customHitTest`, `name` |
| `specIdFrom` | `self`(클릭한 요소) 또는 `ancestor`(조상) |
| `specIndex` | 반복 항목 인덱스(문자열, 0부터) |
| `nativeId` | 플랫폼 표기 그대로(`IDC_SCR01_BTN_SUBMIT`, `SCR01_BTN_SUBMIT`). ID가 없을 때는 요소의 원래 이름(`button7`) |
| `source` | `파일:줄` — 웹: 프레임워크 개발 정보·`data-insp-path` · WPF: XAML 소스 정보(없으면 XAML 파일) · MFC/UIA: `.rc` 줄 · Tk: 위젯이 속한 사용자 클래스(`class OrderFrame(ttk.Frame)`)의 정의 줄 |
| `window` | 데스크톱: `"창 제목" (클래스 또는 프로세스)` |
| `units` | `css-px`(웹) · `dip`(WPF, 1/96인치) · `px`(WinForms·MFC·Tk·UIA) |
| `screenRect` | 데스크톱: 화면 기준 물리 픽셀 |
| `dpiScale` | 1 = 96 DPI(100%), 1.5 = 150% |
| `clickPoint` | `{xPct, yPct}` 요소 안 클릭 위치(%) — 핀은 페이지 좌표가 아니라 요소에 붙는다 |
| `uiState` | 클릭 순간 상태. 웹: `state`(`?state=`), `disabled`, `checked`, `expanded`, `selected`, `pressed`, `focused`, `hidden` … · 데스크톱: `enabled`, `focused`, `checked`, `selected`, `expanded`, `readOnly` … |
| `createdAt` · `updatedAt` | ISO 8601 UTC |
| `overlayVersion` | `3.1.0` |

플랫폼 전용 필드:
- 웹: `framework`(react·vue·svelte·angular), `route`, `url`, `title`, `tag`, `role`, `viewport` `{width, height, devicePixelRatio, scrollX, scrollY}`, `pagePosition`(스크롤 포함 문서 좌표)
- WPF: `viewModel`(DataContext 타입), `bindings`(`Text <- Order.Name`)
- WinForms: `cell`(DataGridView 행·열), `container`(사용자 Form/UserControl)
- MFC/Win32: `boundingBoxDlu`(대화상자 단위), `className`(MFC 클래스), `controlId`, `resourceHeader`
- UIA: `frameworkId`(WPF·WinForm·Win32·Chrome …), `className`, `controlId`, `resourceHeader`, `cell`, `process`

규칙: 모르는 필드는 무시한다. 새 필드는 **추가만** 하고 기존 이름은 바꾸지 않는다. 입력값은 어떤 필드에도 넣지 않는다(§7).

### 3.2 Markdown (AI에게 붙여넣는 형식)
제목은 항상 `# Visual UI Review Feedback`. 핀마다 `## <pinId> · <specId 또는 tag> · <status>` 섹션.

웹(툴바 "복사"):
```markdown
# Visual UI Review Feedback

> 2 pin(s) · status: open · exported 2026-12-04T07:22:10.929Z · VisualReviewOverlay v3.1.0 · platform: web
> How to resolve: grep the `specId` literal → open `source` (file:line) → fall back to `selector` / `textSnippet`. Record each pinId as resolved / wontfix / needs-info in QA-REVIEW.md.

## R-001 · SCR01-BTN-SUBMIT · open
- **comment**: 버튼을 오른쪽 정렬하고 로딩 중엔 비활성화
- **specId**: `SCR01-BTN-SUBMIT` (data-spec-id, self)
- **componentHint**: `SubmitButton < OrderForm < CheckoutPage` (react)
- **source**: `src/pages/checkout/OrderForm.tsx:42:9`
- **selector**: `main > form.order-form > button[data-spec-id="SCR01-BTN-SUBMIT"]`
- **route**: `/checkout?state=loading` — http://localhost:5173/checkout?state=loading
- **textSnippet**: "주문하기"
- **boundingBox**: x 912, y 640, w 160, h 44 (css-px, viewport 1280×800 @1x, scroll 0/320)
- **clickPoint**: 48.1% / 50% of the element
- **uiState**: state=loading, disabled=true
```

데스크톱(어댑터·UIA 피커, `.review/pins.md`):
```markdown
# Visual UI Review Feedback

> DevReviewOverlay v3.1.0 · platform: mfc · newest pin at the bottom · status: open / resolved / wontfix / needs-info
> How to resolve: grep the `specId` (also its native form, review-contract §2) → open `source` → fall back to `selector` / `textSnippet`. Record each pinId in QA-REVIEW.md.

## R-003 · SCR02-BTN-SAVE · open
- **comment**: 저장 버튼이 너무 작아요. 확인 버튼과 같은 크기로
- **specId**: `SCR02-BTN-SAVE` (resource.h, self)
- **nativeId**: `IDC_SCR02_BTN_SAVE`
- **componentHint**: `Button < COrderDlg` (mfc)
- **source**: `OrderApp/OrderApp.rc:88`
- **selector**: `Dialog(COrderDlg) "주문 입력" > Button#IDC_SCR02_BTN_SAVE`
- **window**: "주문 입력" (Dialog, COrderDlg)
- **textSnippet**: "저장"
- **boundingBox**: x 315, y 240, w 90, h 33 (px, relative to the window client area)
- **screenRect**: x 1130, y 540, w 90, h 33 (physical px, dpiScale 1.5)
- **boundingBoxDlu**: x 140, y 98, w 40, h 14 (dialog units, as in the .rc file)
- **clickPoint**: 50% / 50% of the element
- **uiState**: enabled=true
- **className**: `COrderDlg`
- **controlId**: 1012
- **resourceHeader**: `OrderApp/resource.h`
```

## 4. 장착 방식

| 방식 | 앱 코드 | 쓰는 곳 | 파일 |
|---|---|---|---|
| **외부 주입 — 웹** | 0줄 | 유저스크립트(Tampermonkey), Vite `apply: 'serve'` 플러그인, DevTools 스니펫 | `assets/dev-review-overlay.js` · `references/visual-review-overlay.md` |
| **외부 주입 — 데스크톱** | 0줄 | 실행 중인 아무 Windows 앱 | `scripts/uia-review-picker.ps1` · `references/adapter-desktop-uia.md` |
| **내장 — 웹** | 엔트리 1곳 | DEV 가드 + 동적 `import()` | `references/visual-review-overlay.md` |
| **내장 — 데스크톱** | 시작 코드 1곳 + 프로젝트 파일 | `#if DEBUG` / `#ifdef _DEBUG` / `DEV_REVIEW=1` | `references/adapter-*.md` |

고르는 순서: 배포물에 흔적이 남을 수 없는 **외부 주입**을 먼저 검토한다. 내장은 정보가 더 풍부할 때(소스 줄·바인딩·ViewModel·리스트 인덱스) 쓴다. 외부 피커는 앱이 내보내는 접근성 정보만 보므로 `source`가 비거나 ID가 안 보일 수 있다.

## 5. 숨김 ≠ 제거 (배포)

런타임 스위치(`?review=1`, `localStorage`, 환경변수)는 **숨김**이다 — 파일은 배포본에 남는다. 반드시 빌드 단계 **제거**와 같이 쓴다.

| 플랫폼 | 런타임 가드 | 빌드에서 빼기 | 확인할 출력 |
|---|---|---|---|
| 웹 (번들러) | `import.meta.env.DEV` / `process.env.NODE_ENV === 'development'` 안에서만 `import()` | 가드 밖에 정적 import가 없으면 번들러가 파일을 빼 버림 | `dist/`, `.next/static/`, `build/` |
| 웹 (정적 HTML) | `<script data-dev-only>` | 배포 스크립트에서 `data-dev-only` 태그 삭제 + 오버레이 파일 미복사 | 배포 폴더 |
| .NET (WPF·WinForms) | `#if DEBUG` | csproj: Debug가 아니면 `<Compile Remove="DevReview\**" />` | `bin\Release\` (exe·dll) |
| C++ (MFC·Win32) | `#ifdef _DEBUG` (`DEBUG` 아님) | vcxproj: Release에서 `ExcludedFromBuild` | `Release\` (exe) |
| Python (Tk) | `DEV_REVIEW=1`일 때만 import | PyInstaller `--exclude-module dev_review_overlay` | `build\<이름>\` (`.toc`) — `dist`의 exe는 압축돼 검사 불가 |
| WebView2 · Electron | `#if DEBUG` / `!app.isPackaged` | 오버레이 파일을 Debug 출력에만 복사 / 패키지에서 `dev/` 제외 | 설치 폴더, `app.asar` |

**검증** (`scripts/check-release-clean.ps1 -Path <출력 폴더>`):
- 모든 어댑터는 표식 `VISUAL_REVIEW_OVERLAY_SENTINEL`을 품고 있다. 배포 출력에서 이 문자열과 클래스 이름이 **0건**이어야 통과다(UTF-8·UTF-16 모두, exe·dll 포함).
- Debug 출력에도 한 번 돌려서 **잡히는 것**을 확인한다 — 검사가 실제로 동작한다는 증거다.
- 압축 파일(`.zip`·`.gz`·`.br`·`.msi`·`.nupkg` …)은 안을 못 본다 → 압축 **전** 폴더를 검사한다.
- `data-spec-id`·AutomationId·컨트롤 이름 자체는 ID일 뿐 리뷰 도구가 아니다. 남겨도 되고(테스트 자동화에 유용), 지울 거면 빌드에서 지운다. 어느 쪽인지 QA-REVIEW에 적는다. `data-review-*` 속성은 남으면 안 된다.

## 6. 핸드오프 (핀 → AI)

1. **클립보드** (기본): 웹은 툴바 "복사"(열린 핀 전체), 데스크톱은 핀을 저장할 때마다 자동 복사. AI 채팅에 그대로 붙여넣는다.
2. **파일** `<루트>/.review/`:
   - `pins.md` — AI가 읽는 Markdown(§3.2), `pins.jsonl` — 핀 하나당 JSON 한 줄, `.gitignore` — `*` 한 줄(커밋 금지).
   - 루트 찾는 순서: 환경변수 `DEV_REVIEW_ROOT` → 실행 위치에서 위로 올라가며 `.git` 또는 `*.sln`/`*.slnx`가 있는 첫 폴더 → 시작 폴더.
   - 웹: 오버레이 `endpoint` 옵션이 핀이 바뀔 때마다 전체를 POST → `scripts/review-receiver.py` 또는 Vite 미들웨어가 **덮어쓴다**(`pins.md`에는 열린 핀만).
   - 데스크톱: 저장할 때마다 **뒤에 붙인다**. `pins.jsonl`에서 같은 `pinId`가 여러 줄이면 마지막 줄이 최신.
3. **"리뷰 반영해" 흐름** (AI 쪽):
   1. `.review/pins.md`(또는 붙여넣은 Markdown)를 읽는다.
   2. 핀마다: `specId`를 §2 규칙으로 grep → 없으면 `source` → `selector`·`textSnippet` 순으로 찾는다. 그래도 모르겠으면 추측해서 고치지 말고 `needs-info`.
   3. 고친 뒤 QA-REVIEW.md 핀 표에 `pinId · specId · 요청 · 수정한 파일:줄 · 상태 · 확인 방법`을 적는다.
4. **상태 되돌려 보내기**:
   - 웹: AI가 `.review/status.json`을 `{"pins":[{"pinId":"R-001","status":"resolved"}]}` 형태로 쓰고, 사용자가 툴바 **불러오기**로 선택 → 같은 `pinId`의 상태만 바뀌고 핀 색이 바뀐다(`importJSON`은 `pinId` 기준 병합).
   - 데스크톱: `pins.md`의 섹션 제목 끝 상태를 고친다(`## R-003 · SCR02-BTN-SAVE · resolved`). 새 핀 번호는 `pins.md`의 가장 큰 번호 + 1.

## 7. 개인정보

- 입력칸·비밀번호·선택 상자의 **값은 어떤 필드에도 넣지 않는다**. `[Edit] 라벨`처럼 종류와 라벨만.
  - 주의: 일부 프레임워크(WinForms 등)는 라벨이 없으면 **입력된 글자를 접근성 이름으로 내보낸다**. 이름을 쓰기 전에 값과 같지 않은지 확인하고, 비밀번호 칸은 이름도 쓰지 않는다(UIA 피커가 이렇게 동작).
- 일반 텍스트(라벨·버튼·표 셀)는 화면에 보이는 앞 80자만.
- 스크린샷은 자동으로 찍지 않는다. 필요하면 사용자가 직접 첨부한다.
- `.review/`는 `.gitignore`로 커밋을 막는다. 공유 전에 `pins.md`를 한 번 훑어본다.

## 8. 새 플랫폼 어댑터 체크리스트

1. **ID 슬롯**: 그 플랫폼에서 요소 이름을 넣는 곳을 정하고 §2 표에 추가한다(변환 규칙 ①–③을 그대로 적용할 수 있어야 함).
2. **켜기/끄기**: `Ctrl+Alt+Shift+R` 토글, `Esc` 종료. F12는 쓰지 않는다(디버거 브레이크 키).
3. **입력 가로채기**: 리뷰 모드에서는 클릭이 앱에 전달되면 안 된다 — 누름·뗌·드래그·더블클릭까지 막고, 휠·창 이동은 그대로 둔다.
4. **대상 찾기**: 비활성 컨트롤도 잡는다(보통 클릭이 부모로 간다). 템플릿 내부 조각 대신 사용자가 인식하는 컨트롤을 고른다. 팝업·드롭다운은 별도 창인 경우가 많다.
5. **핀 만들기**: §3.1의 원문 6개 필드 + 공통 확장. 모르는 값은 `null`. 입력값 금지(§7).
6. **코멘트 창**: 제목 `리뷰 코멘트 — <specId>`, `Ctrl+Enter` 저장, `Esc` 취소. 테스트용으로 코멘트 입력을 바꿔 끼울 수 있는 함수(`CommentProvider` 같은)를 둔다.
7. **저장**: §6의 루트 규칙으로 `.review/pins.md`·`pins.jsonl`·`.gitignore`, 그리고 클립보드. Markdown은 §3.2 형식(데스크톱 머리말 포함).
8. **제거**: 런타임 가드 + 빌드 제외 둘 다(§5). 표식 문자열 `VISUAL_REVIEW_OVERLAY_SENTINEL`을 코드에 넣는다.
9. **검증**: Release 출력 0건, Debug 출력은 잡힘(`check-release-clean.ps1`). 비활성·목록 항목·팝업·고DPI(150%)에서 핀이 맞는 요소를 가리키는지 확인.
10. **문서**: `references/adapter-<플랫폼>.md`를 ID 슬롯 / 설치 / 사용 / 제거·검증 / 동작 원리 / 함정 순서로 쓰고 SKILL.md 파일 지도에 추가한다.
