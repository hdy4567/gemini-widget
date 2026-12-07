---
name: storyboard-to-screen-review
description: >-
  Convert storyboards, wireframes, or feature specs into structured screen specification Markdown, interactive prototypes, and QA review checklists, and inject a detachable Figma-style visual component review overlay (class/function) so users can click UI elements to leave AI-readable feedback and cleanly strip it before production deployment. Use when the user asks to turn a storyboard or wireframe into screens, build a prototype from specs, add visual click-to-review annotations for AI, or run UI/UX QA review in Antigravity or Claude.
  한국어 요청 예: 스토리보드·기획안·와이어프레임을 화면설계서(화면 명세)·프로토타입으로 만들기, 피그마처럼 화면 요소를 클릭해 리뷰(코멘트 핀) 남기기, 리뷰 핀 목록으로 컴포넌트 수정, QA 검수 리포트, 배포 시 리뷰 도구 제거. 웹뿐 아니라 WPF·WinForms·MFC·Tkinter 데스크톱 앱에도 적용.
  v3.1: 실행 중인 앱 위에 설계서 라벨(ID · 이름 · 동작)을 겹쳐 보여주고, "@R-003 고쳐줘"처럼 핀 번호를 지목한 오더는 그 핀만 고친 뒤 상태를 resolved로 바꾸고 PR 표로 남긴다. 사용자가 라벨 보기, spec-map, @R-번호 지목 수정(예: "@R-003 고쳐줘"), 핀 resolved 처리, PR 표를 말할 때도 이 스킬을 쓴다.
---

# Storyboard to Screen & Visual AI Review

Convert storyboards, wireframes, or rough UI specs into a 3-stage deliverable pipeline (Screen Spec MD -> Interactive Prototype -> QA Review Report), paired with a framework-agnostic, detachable click-to-review overlay class that captures exact DOM/component context for AI agents and removes cleanly at build/deploy time.

> **➕ v2 업그레이드 안내** — 원문(영문)은 한 글자도 지우거나 바꾸지 않았고, `➕ v2` 표시가 붙은 블록만 추가했다.
> 추가분 핵심: ① 웹 밖(WPF·WinForms·MFC/Win32·Tkinter)까지 쓰는 **공통 리뷰 계약 + 플랫폼 어댑터**, ② "숨김"과 "제거"를 구분한 **배포 제거 규칙 + 검증 스크립트**, ③ AI 위치 인식을 위한 **리뷰 데이터 확장**(pinId·url·source·clickPoint·uiState 등), ④ 다시 타이핑하지 않고 **복사해 쓰는 실제 코드 파일**(`assets/`).
> 출발점: 피큐브(@figma_tutor) 쇼츠 "Q. 미감은 좋은데 손이 느린 신입 디자이너가 온다면?"의 기획→디자인 자동화 아이디어를, 코드 산출물(명세 MD → 프로토타입 → QA) 흐름으로 옮김.

> **➕ v3 업그레이드 안내 (3.1.0)** — v2 내용을 그대로 두고 **추가만** 했다(v2 문장·코드 기능 삭제 없음, `➕ v3` 블록이 새로 생긴 부분). 비교용으로 따로 있던 `storyboard-to-screen-review2`는 이 스킬로 합쳐지고 삭제됐다. 3.1.0: 라벨 단축키 `Ctrl+Alt+Shift+L` → `Ctrl+Alt+Shift+T`, 가리킨 컨트롤의 창이 숨겨지거나 닫히거나 다른 화면으로 넘어가면 빨간 테두리도 사라진다.
> 추가분 핵심: ① **설계서 라벨 보기** — `Ctrl+Alt+Shift+T`로 실행 중인 앱 위에 `SCR01-BTN-SUBMIT · 주문하기`를 겹쳐 보여줌(클릭은 통과), ② **spec-map** — `SCREEN-SPEC.md` 표를 앱이 읽는 `.review/spec-map.tsv`로 변환, 핀에 `specLabel`·`specBehavior` 추가, ③ **`@핀` 지목 수정** — 오더의 `@R-003`만 고치고 `pin-status.py`로 resolved 처리, 웹 오버레이 핀 색도 자동 변경, ④ **PR 표** — 핀 | 요소 | 요청 | 고친 곳 | 확인 방법 | 상태. 공통 규칙: `references/spec-labels-and-mentions.md`.

## When to Use
- Converting a storyboard (PDF, image, text) into structured screen specification Markdown (`SCREEN-SPEC.md`).
- Building an interactive prototype or component implementation from screen specs.
- Adding Figma-like click-to-comment visual review overlays to any web/UI project so an AI agent (Antigravity, Claude, etc.) can pinpoint exact components, selectors, and coordinates from user feedback.
- Generating QA inspection checklists against original specs and stripping review tooling prior to production deployment.

#### ➕ v2 추가: 이런 경우에도 사용
- 스토리보드 없이 **기존 프로젝트에 리뷰 도구만** 붙일 때 (모드 B).
- **데스크톱 앱**(WPF·WinForms·MFC/Win32·Tkinter) 화면을 클릭해 리뷰를 남길 때.
- 사용자가 리뷰 핀 목록(Markdown/JSON, `.review/pins.md`)을 주며 수정을 요청할 때 (모드 C).

#### ➕ v2 추가: 요청 예시
- "이 기획안으로 SCREEN-SPEC.md랑 프로토타입 만들고, 클릭해서 리뷰 남길 수 있는 오버레이 클래스도 붙여줘."
- "현재 웹 프로젝트에 VisualReviewOverlay 적용해서 개발 모드에서만 뜨게 세팅해 줘."
- "방금 복사한 Visual UI Review Feedback 핀 목록 보고 해당 컴포넌트들 수정해 줘."
- "이 WPF(또는 MFC) 앱에 클릭 리뷰 붙여줘. Release 빌드엔 절대 안 들어가게."

#### ➕ v3 추가: 요청 예시
- "앱 띄운 상태에서 설계서 ID랑 이름이 화면에 보이게 해줘." → 라벨 보기 + spec-map.
- "@R-003 @R-005 고쳐줘." → 그 두 핀만 고치고 resolved, PR 표.
- "R-007은 무슨 색인지 모르겠으면 물어봐." → `needs-info` + `note`.

## Workflow

### ➕ v2 추가: Stage 0 — 플랫폼 판별 & 모드 선택
1. **플랫폼 판별** — 프로젝트 파일로 확인하고, 해당 참조 파일만 읽는다.

   | 신호 | 플랫폼 | 읽을 파일 |
   |---|---|---|
   | `package.json`, `.html` | 웹 | `references/visual-review-overlay.md` |
   | `.csproj`에 `<UseWPF>true</UseWPF>` (옛 프로젝트: `PresentationFramework` 참조) | WPF | `references/adapter-wpf.md` |
   | `.csproj`에 `<UseWindowsForms>true</UseWindowsForms>` (옛: `System.Windows.Forms` 참조) | WinForms | `references/adapter-winforms.md` |
   | `.vcxproj`에 `<UseOfMfc>` | MFC/Win32 | `references/adapter-mfc.md` |
   | `import tkinter` | Tkinter | `references/adapter-tkinter.md` |
   | 그 밖의 Windows 데스크톱 앱, 또는 코드를 못 고치는 앱 | 외부 도구 | `references/adapter-desktop-uia.md` |

   플랫폼과 상관없는 공통 규칙(ID 문법·리뷰 데이터 형식·배포 제거·핸드오프)은 `references/review-contract.md`.
2. **모드 선택** — A: 전체 파이프라인(Stage 1→2→3) · B: 기존 프로젝트에 리뷰 도구만 장착(선택: 주요 요소에 ID 역부여, SCREEN-SPEC 역작성) · C: 리뷰 핀 반영만(Stage 3).
3. **장착 방식 선택** — **외부 주입**(앱 코드 0줄: 웹은 유저스크립트·Vite `apply: 'serve'` 플러그인, 데스크톱은 UI Automation 피커) 또는 **내장**(개발/디버그 빌드에서만 컴파일되는 클래스). 배포물에 흔적이 남을 수 없는 외부 주입을 먼저 고려한다.

### Stage 1: Storyboard to Screen Specification (`SCREEN-SPEC.md`)
Analyze the input storyboard, wireframe, or requirement notes and generate a structured Markdown specification before writing UI code.

1. **Screen Inventory Table**: List Screen ID, Screen Name, Route/Entry, Primary Goal, and Component Count.
2. **Component & Interaction Breakdown (Per Screen)**:
   - Assign deterministic `data-spec-id` identifiers (e.g., `SCR01-BTN-SUBMIT`, `SCR01-INP-DATE`) to every interactive or layout element.
   - Define UI state variants (default, hover, disabled, loading, error, empty).
   - Document user actions, validation rules, and navigation transitions.
3. **Design Token & Layout Rules**: Extract spacing, typography, color roles, and responsive breakpoints.

#### ➕ v2 추가: 명세 규칙
- 템플릿 `assets/SCREEN-SPEC.template.md`를 복사해 채운다.
- ID 문법·종류 약어표·공통 컴포넌트(`CMN-`)·반복 항목(`data-spec-index`)·플랫폼별 표기는 `references/review-contract.md` §1–2를 따른다. ID는 소스에 **글자 그대로 한 번만** 적는다(문자열 조립 금지) → AI가 grep 한 번으로 파일에 도달한다.
- 데스크톱은 Route/Entry 칸에 창·대화상자를 적는다(예: `OrderWindow`, `IDD_SCR01_ORDER` / `COrderDlg`).
- 화면·요소마다 **스토리보드 출처**(몇 쪽, 몇 번째 컷)를 적는다. 불명확한 부분은 지어내지 말고 **가정(Assumptions)·질문(Open Questions)** 섹션에 적는다.
- **확인 지점**: Stage 1이 끝나면 화면 목록과 가정·질문을 사용자에게 보여주고, 승인받은 뒤 Stage 2로 간다. 사용자가 "끝까지 진행"을 명시했을 때만 생략.
- (선택) 피그마 결과물도 만들 경우: 프레임 이름 = Screen ID, 레이어 이름 = spec ID로 맞춰 코드와 1:1 대응시킨다.

### Stage 2: Prototype & Detachable Visual Review Overlay
Build the clickable HTML/JS or framework prototype, and attach the `VisualReviewOverlay` class so the user can click any element directly in the browser to leave structured review notes for AI.

#### Architecture & Universal Removal Strategy
To apply the review overlay across any project and guarantee zero footprint in production builds, follow these rules:

1. **Encapsulated Single-File Module (`dev-review-overlay.js` / `.ts`)**: Keep all UI (floating toggle button, hover bounding-box highlighter, pin markers, comment popover, and JSON/Markdown export) inside a standalone `VisualReviewOverlay` class or `initVisualReview()` factory function using Shadow DOM so styles never collide with the host app.
2. **Environment-Gated Initialization (Zero Production Bundle Impact)**:
   - **Bundlers (Vite / Webpack / Next.js)**: Guard initialization behind `import.meta.env.DEV` or `process.env.NODE_ENV === 'development'` with dynamic `import('./dev-review-overlay')` so tree-shaking completely excludes the file from production bundles.
   - **Static HTML / Vanilla JS**: Load via a query parameter (`?review=1`) or `localStorage.getItem('ENABLE_AI_REVIEW') === 'true'`, or strip `<script data-dev-only>` tags in the deploy script.
   - **Desktop / C# WebView2 / Embedded Web UI**: Toggle injection only when `#if DEBUG` is active.
3. **AI-Optimized Review Payload Format**: When the user clicks a component and submits a comment, capture and copy/export a structured payload that an AI coding agent can resolve immediately without guessing:
   - `specId`: Nearest `data-spec-id` or `data-testid` attribute.
   - `componentHint`: React/Vue/Svelte component name (via framework fiber/props if available) or semantic tag + class summary.
   - `selector`: Unique CSS selector path.
   - `boundingBox`: `{ x, y, width, height }` and viewport dimensions.
   - `textSnippet`: Trimmed `innerText` (first 80 chars).
   - `comment`: User's visual review note and requested change.

See `references/visual-review-overlay.md` for the ready-to-use `VisualReviewOverlay` class template and bundler/deploy stripping snippets.

#### ➕ v2 추가: 구현 규칙
- **코드는 다시 타이핑하지 말고 파일을 복사한다**: 웹 `assets/dev-review-overlay.js`(TypeScript면 `assets/dev-review-overlay.d.ts`도), .NET `assets/dotnet/` + `assets/wpf/` 또는 `assets/winforms/`, MFC `assets/mfc/`, Tkinter `assets/tkinter/`. 파일 머리의 버전(`v3.1.0`)을 그대로 둬서 프로젝트별 버전을 추적한다.
- **숨김 ≠ 제거**: `?review=1`·`localStorage` 같은 런타임 스위치는 파일이 배포본에 남는 "숨김"이다. 이 방식은 반드시 빌드·배포 단계 제거(동적 import 가드, `data-dev-only` 스트립, 배포 목록에서 파일 제외, `#if DEBUG`/`#ifdef _DEBUG` + 빌드 제외)와 **같이** 쓴다.
- **리뷰 데이터 확장**(위 6개 필드는 이름 그대로 유지): `pinId`, `status`, `platform`, `route`/`url`, `source`(파일:줄), `clickPoint`, `uiState`, `specIndex` 등. 전체 스키마와 플랫폼별 의미는 `references/review-contract.md` §3. 내보내는 Markdown 제목은 항상 `# Visual UI Review Feedback`.
- **상태 스위치**: Stage 1에서 정의한 상태(loading·error·empty 등)를 프로토타입이 `?state=<이름>`으로 바로 보여주게 만들고, 오버레이 `states` 옵션으로 툴바에서 전환한다 → 모든 상태 화면에 핀을 찍을 수 있다.
- **핸드오프**: 기본은 클립보드 복사. 개발 서버가 있으면 `.review/pins.md`·`pins.jsonl`로도 저장(`scripts/review-receiver.py` 또는 Vite 미들웨어)해서 "리뷰 반영해" 한마디로 AI가 읽게 한다. `.review/`에는 `*` 한 줄짜리 `.gitignore`를 둔다(커밋 금지).
- **데스크톱**: 같은 계약을 따르는 어댑터를 쓴다. WPF(`InputManager` 가로채기 + Adorner), WinForms(`IMessageFilter`), MFC/Win32(스레드 마우스 훅 `WH_MOUSE`), Tkinter(bindtags), 앱 코드 0줄 외부 도구(UI Automation 피커). 자세한 내용은 각 `references/adapter-*.md`.

#### ➕ v3 추가: 설계서 라벨 보기 (spec-map)
1. Stage 1 명세가 있으면 `python scripts/build-spec-map.py --spec <SCREEN-SPEC.md> --root <프로젝트>` → `.review/spec-map.tsv`(커밋 안 됨). 명세가 바뀔 때마다 다시 실행. 명세가 없으면(모드 B) 건너뛰어도 된다 — 라벨은 ID만 보인다.
2. 앱을 개발 모드로 띄우고 `Ctrl+Alt+Shift+T`(웹은 툴바 `라벨` 버튼도) → spec ID를 가진 요소마다 파란 점선 + `ID · 라벨`. 명세에 없는 ID는 회색 `ID ?` → 명세와 코드가 어긋난 곳이 바로 보인다.
3. 라벨은 리뷰 모드와 따로 켜고 끈다. 라벨이 켜져 있어도 앱 클릭·입력은 그대로 된다. 리뷰 모드에서 찍은 핀에는 `specLabel`·`specBehavior`가 붙어 AI가 설계 의도를 같이 읽는다.
4. 파일 위치: 웹은 `endpoint`가 `…/pins`면 같은 수신기의 `/spec-map`을 자동으로 읽는다(`specMap`·`specMapUrl` 옵션으로 직접 지정 가능). 데스크톱은 `DEV_REVIEW_SPEC_MAP` → `<프로젝트>/.review/spec-map.tsv`.
5. 제거: 라벨 코드는 각 어댑터 파일 안에 있어 v2 제거 규칙으로 같이 빠진다(추가 철거 작업 없음). 자세한 규칙: `references/spec-labels-and-mentions.md` §1–3, §6.

### Stage 3: Spec-Based QA Review & Sync
1. **AI Review Ingestion**: When the user pastes exported review pins (Markdown or JSON) from the overlay, locate each target file using `specId` or `selector`, apply the requested UI fixes, and mark each pin resolved.
2. **QA Verification Report (`QA-REVIEW.md`)**: Audit the implemented screens against Stage 1 `SCREEN-SPEC.md`:
   - Verify all `data-spec-id` elements exist and match functional states.
   - Flag missing edge states (empty, error, loading) or layout regressions.
   - Confirm production build hygiene (no dev review scripts or `data-review-*` runtime artifacts bundled).

#### ➕ v2 추가: 검수 규칙
- **핀 찾는 순서**: `specId` 리터럴 grep(데스크톱은 플랫폼 표기로 변환, `references/review-contract.md` §2) → `source`(파일:줄) → `selector`(데스크톱은 창→요소 경로) → `textSnippet`. 그래도 못 찾으면 추측하지 말고 `needs-info`로 남긴다.
- **결과 기록**: `assets/QA-REVIEW.template.md`의 핀 표(핀 ID · specId · 요청 · 수정한 파일:줄 · 상태 · 확인 방법)에 핀마다 `resolved` / `wontfix` / `needs-info`를 적는다. 웹 오버레이는 같은 `pinId`에 `status`를 담은 JSON을 **불러오기**하면 핀 색이 바뀐다.
- **자동 검사**:
  - ID 대조: `scripts/check-spec-ids.ps1 -Spec SCREEN-SPEC.md -Source <소스 폴더>` → 빠진 ID는 실패, 명세에 없는 ID는 경고.
  - 배포본 검사: `scripts/check-release-clean.ps1 -Path <빌드 출력 폴더>` → 표식 `VISUAL_REVIEW_OVERLAY_SENTINEL`과 클래스명이 0건이어야 통과(UTF-8·UTF-16 모두, exe/dll 포함).
- **눈으로 확인**: 에이전트 브라우저(Antigravity 내장 브라우저, Claude Code는 Playwright MCP·Claude in Chrome)로 핀의 `url`·`viewport`를 재현해 수정 전후 스크린샷을 남긴다. 데스크톱은 같은 창 크기·DPI에서 캡처한다.
- `data-spec-id` 속성 자체는 배포본에 남는다(테스트용 `data-testid`처럼 유지가 기본). 지워야 하면 빌드에서 제거한다(예: Next.js `compiler.reactRemoveProperties`). 어느 쪽인지 QA-REVIEW에 적는다.

#### ➕ v3 추가: `@핀` 지목 수정 → 상태 → PR
1. **대상 고정**: 오더에 `@R-003` 같은 핀 번호가 있으면 그 핀만 고친다(`python scripts/pin-status.py --mentions "<오더 문장>"`으로 번호 추출). 다른 열린 핀은 건드리지 않는다. `@`가 없으면 v2처럼 열린 핀 전체.
2. **찾기**: `.review/pins.jsonl`에서 pinId로 찾고 위 v2 순서(specId grep → source → selector → textSnippet)로 위치를 잡는다. 없는 번호는 고치지 않고 "없는 핀"이라고 답한다.
3. **상태**: 고친 핀은 `python scripts/pin-status.py --root <프로젝트> --status resolved R-003`, 물어볼 게 있으면 `--status needs-info R-007 --note "질문"`. 핀은 지우지 않는다(기록). 웹은 수신기가 켜져 있으면 5초 안에 핀 색이 바뀐다.
4. **PR**: 오더 1개 = PR 1개. 본문에 `| 핀 | 요소 | 요청 | 고친 곳 | 확인 방법 | 상태 |` 표(같은 표를 `QA-REVIEW.md`에도). 형식: `references/spec-labels-and-mentions.md` §4–5.

## Gotchas
- **CSS Pollution**: Always mount the review overlay toolbar, highlight box, and comment popover inside a `ShadowRoot` (`mode: 'open'`); injecting global CSS breaks the target layout being reviewed.
- **Dynamic Elements & Modals**: Attach the click interceptor in the capture phase (`document.addEventListener('click', handler, true)`) when Review Mode is toggled ON so clicks on buttons, links, or modal backdrops place a pin instead of triggering navigation.
- **Production Leakage**: Never import `VisualReviewOverlay` statically at the top level of production entry files. Always use dynamic `import()` inside a DEV / DEBUG guard so bundlers dead-code-eliminate the entire module.

#### ➕ v2 추가: 함정
- **click만 막으면 부족**: 드롭다운·드래그·포커스는 `pointerdown`/`mousedown`에서 반응한다. 리뷰 모드에서는 화면 전체를 덮는 투명 유리막을 깔고, `window` 캡처 단계에서 pointer·mouse·touch·click 계열을 모두 먼저 받아 막는다(`assets/dev-review-overlay.js`가 이렇게 동작).
- **Shadow DOM도 상속 스타일은 스며든다**: 글꼴·색·줄간격은 경계를 넘어 상속된다 → `:host { all: initial }`.
- **최상위 레이어**: `<dialog>.showModal()`·popover는 z-index와 상관없이 오버레이 위에 뜬다 → 캡처 단계에서 막고 핀은 만들되, 코멘트 입력은 `prompt()`로 대신 받는다.
- **포커스 트랩·페이지 단축키**: 모달 라이브러리의 포커스 트랩이나 페이지 단축키가 코멘트 입력을 가로챈다 → 오버레이 안에서 나온 focus·key 이벤트는 `window` 캡처 단계에서 전파를 끊는다.
- **React StrictMode**: 개발 모드에서 effect가 두 번 실행돼 오버레이가 2개 뜰 수 있다 → `initVisualReview()`는 싱글톤이고 `destroy()`를 제공한다. 초기화는 가능하면 React 트리 밖(엔트리)에서 한다.
- **입력값 수집 금지**: input·textarea·select·비밀번호 칸의 값은 가져가지 않는다(라벨·placeholder만). 데스크톱도 TextBox·PasswordBox·Edit 값은 제외한다.
- **핀은 요소에 붙인다**: 페이지 좌표가 아니라 요소 + 요소 안 비율(`clickPoint`)로 저장해야 스크롤·리사이즈·리렌더 뒤에도 따라간다.
- **클립보드가 막히는 환경**: `http://192.168.x.x`처럼 보안 컨텍스트가 아니면 `navigator.clipboard`가 없다 → `execCommand('copy')` → 그래도 안 되면 텍스트 창을 띄운다.
- **React 19**: fiber에서 소스 위치(`_debugSource`)를 못 읽는다 → 개발 빌드에서 요소에 파일 경로를 심는 플러그인(예: `code-inspector-plugin`의 `data-insp-path`)을 쓰면 `source`가 채워진다. Vue(`__file`)·Svelte(`__svelte_meta`)는 개발 모드에서 기본 제공.
- **데스크톱 단골 함정**: C++은 `DEBUG`가 아니라 `_DEBUG` · MFC `.rc` 좌표는 DLU 단위(픽셀과 함께 기록) · 비활성 컨트롤은 클릭이 부모로 간다 · WPF 팝업/드롭다운은 별도 창 · 디버거가 붙은 앱에서 F12는 디버그 브레이크 키라 단축키로 쓰지 않는다(그래서 `Ctrl+Alt+Shift+R`).

#### ➕ v3 추가: 함정
- **라벨이 클릭을 먹으면 안 된다**: 웹은 `pointer-events: none`, 데스크톱 라벨 창은 클릭 통과(WPF `IsHitTestVisible=false`, Win32 `WS_EX_TRANSPARENT`/`HTTRANSPARENT`, Tk는 아래 위젯으로 클릭 전달).
- **라벨은 자기 ID가 있는 요소만**: 조상에게 물려받은 ID까지 그리면 같은 라벨이 수십 개 겹친다. 그리고 화면에 보이는 것만, 최대 300개(+N 표시), 초당 최대 2회 갱신.
- **브라우저가 예전 상태로 덮어쓰기**: 오버레이는 핀이 바뀔 때마다 전체 목록을 다시 보낸다 → 수신기는 디스크의 `updatedAt`이 더 새로우면 디스크 상태를 유지하고, `pins.md`에서는 닫힌 핀을 뺀다.
- **spec-map이 없을 때**: 오류가 아니다. 라벨은 ID만 보이고 `?`(명세에 없음) 표시는 spec-map이 있을 때만 쓴다.

## ➕ v2 추가: 파일 지도
| 경로 | 용도 |
|---|---|
| `references/review-contract.md` | 모든 플랫폼 공통: ID 문법·표기 변환·리뷰 데이터 스키마·Markdown 형식·배포 제거·핸드오프·새 플랫폼 어댑터 만드는 법 |
| `references/visual-review-overlay.md` | 웹: 클래스 API, 설치 레시피(Vite·Webpack·Next.js·정적 HTML·유저스크립트·WebView2·Electron), 제거·검증 |
| `references/adapter-wpf.md` · `adapter-winforms.md` · `adapter-mfc.md` · `adapter-tkinter.md` | 데스크톱 내장 어댑터: 설치·사용·제거·함정 |
| `references/adapter-desktop-uia.md` | 앱 코드 0줄 외부 피커(UI Automation) |
| `assets/dev-review-overlay.js` (+ `.d.ts`) | 웹 `VisualReviewOverlay` 클래스 / `initVisualReview()` |
| `assets/dotnet/DevReviewCore.cs` + `assets/wpf/DevReviewOverlay.Wpf.cs` 또는 `assets/winforms/DevReviewOverlay.WinForms.cs` | .NET 어댑터 |
| `assets/mfc/DevReviewOverlay.h` · `.cpp` | MFC/Win32 어댑터 |
| `assets/tkinter/dev_review_overlay.py` | Tkinter 어댑터 |
| `assets/SCREEN-SPEC.template.md` · `assets/QA-REVIEW.template.md` | 산출물 템플릿 |
| `scripts/check-spec-ids.ps1` · `check-release-clean.ps1` · `review-receiver.py` · `uia-review-picker.ps1` | ID 대조 · 배포본 검사 · 핀 파일 수신기 · 외부 피커 |

## ➕ v3 추가: 파일 지도
| 경로 | 용도 |
|---|---|
| `references/spec-labels-and-mentions.md` | v3 공통 규칙: spec-map 형식·라벨 보기·핀 설계서 필드·`@핀` 지목 수정·PR 표·제거 |
| `scripts/build-spec-map.py` | `SCREEN-SPEC.md` 표 → `.review/spec-map.tsv` |
| `scripts/pin-status.py` | 핀 상태 바꾸기(resolved·wontfix·needs-info·open), `--list`, `--mentions` |
| `scripts/review-receiver.py` (v3) | 기존 `/pins` 저장 + `GET /spec-map` · `GET /pins/status`, 새로운 상태 유지 |
| 모든 어댑터 (`assets/…`) | `Ctrl+Alt+Shift+T` 라벨 보기, spec-map 읽기, 핀에 `specLabel`·`specBehavior` |
