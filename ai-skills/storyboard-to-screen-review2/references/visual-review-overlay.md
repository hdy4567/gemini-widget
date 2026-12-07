# VisualReviewOverlay — 웹 (v3.0.0)

클래스 원본은 `assets/dev-review-overlay.js` 한 파일이다(TypeScript 타입: `assets/dev-review-overlay.d.ts`). **다시 타이핑하지 말고 복사한다** — 프로젝트의 `dev/` 같은 개발 전용 폴더에 둔다. 공통 규칙(ID 문법·핀 형식·제거·핸드오프)은 `review-contract.md`.

목차: 빠른 시작 · 옵션·메서드 · 사용법 · ID 붙이기 · 소스 위치 · 설치 레시피(Vite·Webpack·Next.js·정적 HTML·유저스크립트·DevTools·WebView2·Electron) · 제거·검증 · 동작 원리 · 함정

---

## 빠른 시작

| 상황 | 방법 |
|---|---|
| 번들러 프로젝트(Vite·Webpack·Next.js) | 엔트리에서 DEV 가드 + 동적 `import()` — 아래 레시피 |
| 앱 코드를 건드리기 싫다 | Vite `apply: 'serve'` 플러그인, Tampermonkey 유저스크립트, DevTools 스니펫 |
| 정적 HTML | `<script src="dev/dev-review-overlay.js" data-dev-only data-auto-init></script>` + 배포 때 태그 삭제 |
| 데스크톱 안의 웹 화면(WebView2·Electron) | `#if DEBUG` / `!app.isPackaged`에서만 주입 |

로드되면 `window.VisualReviewOverlay`(클래스)와 `window.initVisualReview(options)`(싱글톤 팩토리)가 생긴다. 다음 중 하나면 **자동으로 초기화**된다:
- 로드 전에 `window.VISUAL_REVIEW_AUTO_INIT = { ...옵션 }`
- `<script data-auto-init>` (같은 태그의 `data-endpoint="/__review/pins"`, `data-states="default,loading,empty,error"`, `data-auto-enable`도 읽음)
- 주소에 `?review=1`
- `localStorage.ENABLE_AI_REVIEW === 'true'`

## 옵션

| 옵션 | 기본값 | 뜻 |
|---|---|---|
| `specAttributes` | `['data-spec-id','data-testid','data-test','data-cy']` | spec ID를 읽을 속성(앞에 있는 것 우선, 가장 가까운 조상까지) |
| `indexAttribute` | `'data-spec-index'` | 반복 항목 인덱스 속성 |
| `sourceAttributes` | `['data-insp-path','data-source']` | `파일:줄`을 담은 속성(빌드 플러그인이 심는 값) |
| `hotkey` | `{ctrl:true, alt:true, shift:true, meta:false, code:'KeyR'}` | 리뷰 모드 토글 키 |
| `storageKey` | `'visual-review-overlay:v2:pins'` | 핀을 저장할 `localStorage` 키(출처별로 따로 저장) |
| `endpoint` | `null` | 핀이 바뀔 때마다 전체를 POST할 주소(`{tool, version, pins, markdown}`, 250ms 묶음) |
| `states` | `null` | 툴바에 상태 선택 상자 표시(`['default','loading','empty','error']`) |
| `stateParam` | `'state'` | 상태를 담을 URL 파라미터 이름 |
| `reloadOnStateChange` | `false` | 상태를 바꾸면 페이지 새로고침(앱이 처음 로드 때만 `?state=`를 읽을 때) |
| `autoEnable` | `false` | 초기화하자마자 리뷰 모드 켜기 |
| `textLimit` | `80` | `textSnippet` 최대 글자 수 |
| `onPin` | `null` | 핀 저장 직후 호출되는 함수 `(pin) => {}` |
| ➕ v3 `specMap` | `null` | 설계서 정보 객체 `{ "SCR01-BTN-SUBMIT": { label, behavior, kind, screen } }`. 있으면 아래 URL보다 우선 |
| ➕ v3 `specMapUrl` | `null` | `build-spec-map.py`가 만든 TSV 주소. 없고 `endpoint`가 `…/pins`로 끝나면 같은 서버의 `…/spec-map`을 읽는다 |
| ➕ v3 `labelHotkey` | `{ctrl:true, alt:true, shift:true, meta:false, code:'KeyL'}` | 설계서 라벨 보기 토글 키 |
| ➕ v3 `showLabels` | `false` | 초기화하자마자 라벨 보기 켜기 |
| ➕ v3 `statusPollMs` | `5000` | `endpoint`가 `…/pins`로 끝나면 이 간격으로 `…/pins/status`를 읽어 `pin-status.py`가 바꾼 상태를 반영(더 새로운 `updatedAt`만). `0`이면 끔 |

## 메서드와 이벤트

| 메서드 | 설명 |
|---|---|
| `enable()` · `disable()` · `toggle()` | 리뷰 모드 켜기·끄기 |
| `getPins()` | 핀 배열 복사본 |
| `setPinStatus(pinId, status)` | `open`·`resolved`·`wontfix`·`needs-info` |
| `clearPins()` | 모두 삭제 |
| `exportMarkdown({status})` | `# Visual UI Review Feedback` Markdown. `status`: `open`(기본)·`resolved`·`wontfix`·`needs-info`·`all` |
| `exportJSON()` | `{tool, version, exportedAt, pins}` |
| `importJSON(jsonOrObject)` | `pinId` 기준 병합(있으면 덮어쓰기, 없으면 추가). `{updated, added}` 반환 |
| `copyMarkdown()` | 열린 핀을 클립보드로(실패하면 직접 복사할 창을 띄움). `Promise<boolean>` |
| `getState()` · `setState(name)` | `?state=` 읽기·바꾸기 |
| `destroy()` | 모든 리스너와 DOM 제거(싱글톤 해제) |
| ➕ v3 `showLabels(on)` · `toggleLabels()` · `labelsOn` | 설계서 라벨 보기 켜기·끄기·현재 상태 |
| ➕ v3 `getSpec(id)` | spec-map 항목 `{label, behavior, kind, screen}` 또는 `null`(`scr01_btn_submit`처럼 다른 표기도 정규화해서 찾음) |
| ➕ v3 `reloadSpecMap()` | spec-map 다시 읽기. `Promise<항목 수>` |

이벤트: 상태를 바꾸면 `window`에 `visual-review:state`(`event.detail.state`)가 발생한다. 프로토타입은 이것만 들으면 새로고침 없이 상태 화면을 바꿀 수 있다:

```ts
const [demo, setDemo] = useState(() => new URLSearchParams(location.search).get('state') ?? 'default');
useEffect(() => {
  const on = (e: Event) => setDemo((e as CustomEvent<{ state: string }>).detail.state);
  window.addEventListener('visual-review:state', on);
  return () => window.removeEventListener('visual-review:state', on);
}, []);
```

## 사용법 (리뷰하는 사람용)

1. **켜기**: 오른쪽 아래 툴바의 🎯 버튼 또는 `Ctrl+Alt+Shift+R`.
2. 요소 위에 마우스를 올리면 빨간 테두리와 ID 라벨이 뜬다. 리뷰 모드에서는 클릭·드래그·입력이 앱에 전달되지 않는다.
3. **클릭** → 코멘트 창. 위쪽 동그란 버튼 줄(조상 요소들)에서 대상을 더 큰 영역으로 바꿀 수 있다.
4. `Ctrl+Enter` 저장 · `Esc` 취소. 요소 위에 번호 핀(R-001)이 붙고, 스크롤·리사이즈해도 요소를 따라간다.
5. **핀 클릭** → 코멘트 수정, 상태 변경, 삭제.
6. 툴바: `열린 핀 수(이 화면/전체)` · 상태 선택(`states` 옵션) · **복사**(열린 핀 → AI용 Markdown) · **JSON** 내보내기 · **불러오기**(AI가 만든 상태 JSON 반영) · **비우기** · 접기.
7. `Esc`로 리뷰 모드를 끈다. 핀은 브라우저(`localStorage`)에 남는다.
8. ➕ v3 **라벨 보기**: 툴바 `라벨` 버튼 또는 `Ctrl+Alt+Shift+L`. spec ID를 가진 요소마다 파란 점선과 `SCR01-BTN-SUBMIT · 주문하기` 라벨이 뜬다(명세에 없는 ID는 회색 `ID ?`). 라벨이 켜져 있어도 앱은 평소처럼 클릭·입력된다. 리뷰 모드와 따로 켜고 끈다.
9. ➕ v3 AI가 `@R-003`을 고치고 `pin-status.py`로 resolved 처리하면, 수신기가 켜져 있는 동안 5초 안에 핀 색이 바뀐다(새로고침 불필요).

## ID 붙이기

```tsx
// React / JSX
<button data-spec-id="SCR01-BTN-SUBMIT" onClick={submit}>주문하기</button>
{orders.map((o, i) => (
  <li key={o.id} data-spec-id="SCR01-CARD-ORDER" data-spec-index={i}>…</li>
))}
```
```vue
<!-- Vue -->
<button data-spec-id="SCR01-BTN-SUBMIT" @click="submit">주문하기</button>
<li v-for="(o, i) in orders" :key="o.id" data-spec-id="SCR01-CARD-ORDER" :data-spec-index="i">…</li>
```
```svelte
<!-- Svelte -->
<button data-spec-id="SCR01-BTN-SUBMIT" on:click={submit}>주문하기</button>
```
```html
<!-- Angular / 정적 HTML -->
<button data-spec-id="SCR01-BTN-SUBMIT">주문하기</button>
```

자식 컴포넌트에 속성이 내려가지 않는 라이브러리 컴포넌트는 감싸는 요소에 붙이거나 컴포넌트가 `...rest`를 DOM으로 넘기게 한다. ID는 문자열 그대로 쓴다(조립 금지, contract §1).

## 소스 위치(`source`) 자동 감지

| 프레임워크 | 개발 모드에서 얻는 것 |
|---|---|
| React 16–18 | fiber의 `_debugSource` → `파일:줄:열`, 컴포넌트 이름 체인 |
| React 19 | 컴포넌트 이름만(`_debugSource` 없음). 소스 줄이 필요하면 개발 빌드에서 요소에 경로를 심는 플러그인(예: `code-inspector-plugin`의 `data-insp-path`)을 쓴다 |
| Vue 3 / Vue 2 | 컴포넌트 이름 체인 + `__file`(파일 경로) |
| Svelte | `__svelte_meta.loc` → `파일:줄:열` |
| Angular | `ng.getComponent` → 컴포넌트 이름 |
| 그 외 | `data-insp-path`·`data-source` 속성이 있으면 그 값 |

## 설치 레시피

`<skill>`은 이 스킬 폴더다. 먼저 `assets/dev-review-overlay.js`(+ TypeScript면 `.d.ts`)를 프로젝트의 `dev/` 폴더로 복사한다.

### Vite — A. 엔트리에서 동적 import (가장 간단)
```ts
// src/main.ts (main.tsx)
if (import.meta.env.DEV) {
  import('../dev/dev-review-overlay.js').then(() => {
    window.initVisualReview?.({ states: ['default', 'loading', 'empty', 'error'] });
  });
}
```
`vite build`에서 `import.meta.env.DEV`는 `false`로 바뀌고 블록 전체가 사라진다 → 청크도 만들어지지 않는다.

### Vite — B. 앱 코드 0줄 플러그인 (+ `.review` 파일 저장)
```ts
// vite.config.ts
import { defineConfig, type Plugin } from 'vite';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

function visualReview(): Plugin {
  const overlay = fileURLToPath(new URL('./dev/dev-review-overlay.js', import.meta.url));
  const reviewDir = fileURLToPath(new URL('./.review/', import.meta.url));
  const local = (host?: string) => /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(host ?? '');
  return {
    name: 'visual-review-overlay',
    apply: 'serve', // dev server only — never part of `vite build`
    configureServer(server) {
      server.middlewares.use('/__review/overlay.js', (req, res) => {
        res.setHeader('Content-Type', 'text/javascript; charset=utf-8');
        res.end(fs.readFileSync(overlay, 'utf8'));
      });
      server.middlewares.use('/__review/pins', (req, res) => {
        if (req.method !== 'POST' || !local(req.headers.host)) { res.statusCode = 403; res.end(); return; }
        let body = '';
        req.setEncoding('utf8');
        req.on('data', (chunk) => { body += chunk; if (body.length > 2_000_000) req.destroy(); });
        req.on('end', () => {
          try {
            const data = JSON.parse(body);
            fs.mkdirSync(reviewDir, { recursive: true });
            if (!fs.existsSync(reviewDir + '.gitignore')) fs.writeFileSync(reviewDir + '.gitignore', '*\n');
            fs.writeFileSync(reviewDir + 'pins.md', String(data.markdown ?? ''));
            fs.writeFileSync(reviewDir + 'pins.jsonl', (data.pins ?? []).map((p: unknown) => JSON.stringify(p) + '\n').join(''));
            res.statusCode = 204;
          } catch {
            res.statusCode = 400;
          }
          res.end();
        });
      });
    },
    transformIndexHtml() {
      return [{
        tag: 'script',
        attrs: { src: '/__review/overlay.js', 'data-auto-init': true, 'data-endpoint': '/__review/pins' },
        injectTo: 'body',
      }];
    },
  };
}

export default defineConfig({ plugins: [visualReview()] });
```
핀이 바뀔 때마다 `.review/pins.md`(열린 핀)와 `pins.jsonl`(전체)이 갱신된다 → AI에게 "리뷰 반영해"라고만 하면 된다. 서버를 `--host`로 LAN에 열어도 파일 저장은 localhost 요청만 받는다.

### ➕ v3 추가: Vite — C. B + 설계서 라벨 · 핀 상태 동기화
B 플러그인의 `configureServer` 안을 아래로 바꾼다(`overlay.js` 미들웨어와 `transformIndexHtml`은 B 그대로). 오버레이는 `endpoint: '/__review/pins'`에서 `/__review/spec-map`과 `/__review/pins/status`를 알아서 찾는다.
```ts
type Pin = { pinId: string; status?: string; updatedAt?: string; createdAt?: string; note?: string };
const readPins = (): Pin[] => {
  try { return fs.readFileSync(reviewDir + 'pins.jsonl', 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)); }
  catch { return []; }
};
// connect는 경로 앞부분으로 고른다 → '/__review/pins/status'를 '/__review/pins'보다 먼저 등록
server.middlewares.use('/__review/spec-map', (req, res) => {
  const file = process.env.DEV_REVIEW_SPEC_MAP || reviewDir + 'spec-map.tsv';
  if (!local(req.headers.host)) { res.statusCode = 403; res.end(); return; }
  if (!fs.existsSync(file)) { res.statusCode = 404; res.end('run build-spec-map.py'); return; }
  res.setHeader('Content-Type', 'text/tab-separated-values; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(fs.readFileSync(file, 'utf8'));
});
server.middlewares.use('/__review/pins/status', (req, res) => {
  if (!local(req.headers.host)) { res.statusCode = 403; res.end(); return; }
  const out: Record<string, { status: string; updatedAt?: string }> = {};
  for (const p of readPins()) out[p.pinId] = { status: p.status ?? 'open', updatedAt: p.updatedAt ?? p.createdAt };
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(JSON.stringify(out));
});
server.middlewares.use('/__review/pins', (req, res) => {
  if (req.method !== 'POST' || !local(req.headers.host)) { res.statusCode = 403; res.end(); return; }
  let body = '';
  req.setEncoding('utf8');
  req.on('data', (chunk) => { body += chunk; if (body.length > 2_000_000) req.destroy(); });
  req.on('end', () => {
    try {
      const data = JSON.parse(body);
      // pin-status.py가 디스크에 쓴 상태가 더 새로우면 유지(브라우저의 예전 사본이 덮어쓰지 않게)
      const disk = new Map(readPins().map((p) => [p.pinId, p] as const));
      const pins: Pin[] = (data.pins ?? []).map((p: Pin) => {
        const d = disk.get(p.pinId);
        return d?.updatedAt && d.updatedAt > (p.updatedAt ?? p.createdAt ?? '')
          ? { ...p, status: d.status, updatedAt: d.updatedAt, ...(d.note ? { note: d.note } : {}) } : p;
      });
      const closed = new Set(pins.filter((p) => (p.status ?? 'open') !== 'open').map((p) => p.pinId));
      const md = String(data.markdown ?? '').split(/^(?=## )/m).filter((s) => !closed.has(s.slice(3).split(' ')[0])).join('');
      fs.mkdirSync(reviewDir, { recursive: true });
      if (!fs.existsSync(reviewDir + '.gitignore')) fs.writeFileSync(reviewDir + '.gitignore', '*\n');
      fs.writeFileSync(reviewDir + 'pins.md', md);
      fs.writeFileSync(reviewDir + 'pins.jsonl', pins.map((p) => JSON.stringify(p) + '\n').join(''));
      res.statusCode = 204;
    } catch {
      res.statusCode = 400;
    }
    res.end();
  });
});
```
Vite를 안 쓰면 `python <skill>/scripts/review-receiver.py --root .`(같은 세 경로를 내줌) + `endpoint: 'http://127.0.0.1:5179/pins'`.

### Webpack (CRA 포함)
```js
if (process.env.NODE_ENV === 'development') {
  import(/* webpackChunkName: "dev-review" */ './dev/dev-review-overlay.js')
    .then(() => window.initVisualReview && window.initVisualReview({}));
}
```
production 빌드에서 조건이 `false`가 되어 청크가 생기지 않는다.

### Next.js (App Router)
```tsx
// app/dev-review.tsx
'use client';
import { useEffect } from 'react';

export default function DevReview() {
  useEffect(() => {
    if (process.env.NODE_ENV === 'development') {
      import('../dev/dev-review-overlay.js').then(() => window.initVisualReview?.({}));
    }
  }, []);
  return null;
}
```
```tsx
// app/layout.tsx
import DevReview from './dev-review';
// …
<body>
  {children}
  {process.env.NODE_ENV === 'development' ? <DevReview /> : null}
</body>
```
`import()`는 반드시 `if` **블록 안**에 둔다. `if (… !== 'development') return;` 뒤에 두면 번들러가 청크를 그대로 만들어 `.next/static`에 남는다. Pages Router는 `_app.tsx`에서 같은 `useEffect`를 쓴다.

### 정적 HTML
```html
<script src="dev/dev-review-overlay.js" data-dev-only data-auto-init></script>
```
배포 스크립트(PowerShell)에서 태그와 파일을 뺀다:
```powershell
Get-ChildItem dist -Recurse -Include *.html | ForEach-Object {
    $t = [IO.File]::ReadAllText($_.FullName)
    $t2 = [regex]::Replace($t, '(?is)<script\b[^>]*\bdata-dev-only\b[^>]*>.*?</script>\s*', '')
    if ($t2 -ne $t) { [IO.File]::WriteAllText($_.FullName, $t2, (New-Object Text.UTF8Encoding($false))) }
}
Remove-Item dist\dev -Recurse -Force -ErrorAction SilentlyContinue
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path dist
```
태그를 지우지 않고 `?review=1`·`localStorage`로만 끄는 것은 **숨김**이다(파일이 배포본에 남음). 반드시 위 삭제와 같이 쓴다.

### Tampermonkey 유저스크립트 (앱 코드 0줄)
```js
// ==UserScript==
// @name         Visual Review Overlay (localhost only)
// @include      /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/.*$/
// @grant        none
// @run-at       document-idle
// ==/UserScript==
// ↓ assets/dev-review-overlay.js 내용을 통째로 붙여넣고, 맨 끝에:
window.initVisualReview({});
```
`@grant none`이라 페이지와 같은 `window`에서 돈다. 원격 스테이징을 리뷰하려면 `@include`에 그 주소만 추가한다.

### DevTools 스니펫 (아무 페이지, 설치 없음)
Chrome/Edge DevTools → Sources → Snippets → 새 스니펫에 `dev-review-overlay.js` 내용 + `initVisualReview({ autoEnable: true });` → `Ctrl+Enter`로 실행. 핀은 그 사이트의 `localStorage`에 남는다.

### WebView2 (C#, WPF·WinForms)
```csharp
#if DEBUG
// await webView.EnsureCoreWebView2Async(); 다음에 한 번
string path = System.IO.Path.Combine(AppContext.BaseDirectory, "DevReview", "dev-review-overlay.js");
if (System.IO.File.Exists(path))
{
    string js = "window.VISUAL_REVIEW_AUTO_INIT = {};\n" + System.IO.File.ReadAllText(path);
    await webView.CoreWebView2.AddScriptToExecuteOnDocumentCreatedAsync(js);
}
#endif
```
```xml
<!-- .csproj: Debug 출력에만 복사 -->
<ItemGroup>
  <None Update="DevReview\dev-review-overlay.js" CopyToOutputDirectory="PreserveNewest" Condition="'$(Configuration)' == 'Debug'" />
</ItemGroup>
```
C++ WebView2: `#ifdef _DEBUG` 안에서 같은 문자열(`window.VISUAL_REVIEW_AUTO_INIT = {};` + 파일 내용, UTF-8 → `std::wstring`)을 `AddScriptToExecuteOnDocumentCreated`에 넘긴다. 파일 복사는 Debug 빌드 후 이벤트에서만.

### Electron
```js
// main.js
const { app } = require('electron');
const fs = require('node:fs');
const path = require('node:path');

function attachReviewOverlay(win) {
  if (app.isPackaged) return; // 패키지된 앱에서는 아무것도 하지 않음
  const js = fs.readFileSync(path.join(__dirname, 'dev', 'dev-review-overlay.js'), 'utf8');
  win.webContents.on('dom-ready', () => {
    win.webContents.executeJavaScript(js + '\n;window.initVisualReview && window.initVisualReview({});').catch(() => {});
  });
}
```
패키지에서 `dev/`를 뺀다: electron-builder `"files": ["**/*", "!dev/**"]`, electron-forge `packagerConfig.ignore: [/^\/dev\//]`. 검사는 `dist\win-unpacked`(그 안의 `app.asar` 포함 — asar는 압축이 아니라 검사된다).

## 제거·검증

1. 빌드한다(`vite build`, `next build`, `npm run build` …).
2. `powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path dist` (Next.js는 `.next`, CRA는 `build`)
   → `Result: CLEAN`이어야 한다. 개발 서버 출력이나 Debug 빌드에서는 잡혀야 정상이다.
3. `data-spec-id` 유지/삭제 정책을 QA-REVIEW에 적는다. 기본은 유지(테스트 자동화의 `data-testid`처럼 무해). 지운다면 빌드 단계에서: Next.js `compiler.reactRemoveProperties: { properties: ['^data-spec-'] }`, Babel 프로젝트는 `babel-plugin-react-remove-properties`. 다른 프레임워크는 빌드 후 HTML/JS에서 지우는 대신 남겨 두는 편이 안전하다.

## 동작 원리

- **Shadow DOM 호스트** `#visual-review-overlay-host`(최상위 z-index, `:host { all: initial }`) 안에 툴바·하이라이트·핀·코멘트 창을 둔다. 스타일은 constructable stylesheet로 붙여 CSP `style-src`에도 막히지 않는다(미지원 브라우저는 `<style>`).
- **유리막**: 리뷰 모드에서는 화면 전체를 덮는 투명 레이어를 깔고, `window` 캡처 단계에서 pointer·mouse·touch·click·contextmenu를 먼저 받아 막는다. 대상 요소는 `document.elementsFromPoint`로 찾되 오버레이 자신은 건너뛰고, 열린(open) Shadow DOM 안쪽까지 내려간다.
- **오버레이 안의 키·포커스 이벤트**는 캡처 단계에서 전파를 끊어 페이지 단축키·포커스 트랩이 가로채지 못하게 한다.
- **핀 위치**: 요소 + 요소 안 비율로 저장 → 스크롤·리사이즈·리렌더 뒤에 같은 요소(같은 spec ID·인덱스·선택자)를 다시 찾아 그린다.
- **저장**: `localStorage`(출처별). `endpoint`가 있으면 250ms 묶음으로 POST.
- ➕ v3 **라벨 레이어**: Shadow DOM 안 `.labels`(`pointer-events: none`). 켜져 있을 때만 자기 spec ID가 있고 화면에 보이는 요소를 최대 300개(+N) 그리고, 스크롤·리사이즈·0.8초 타이머 때 최대 초당 2회 다시 그린다. 라벨 div는 재사용(풀)한다.
- ➕ v3 **spec-map 읽기**: TSV 줄 중 ID가 spec ID 문법에 맞는 줄만 받는다 → 개발 서버가 모르는 주소에 index.html을 200으로 돌려줘도 "지도"로 오해하지 않는다.

## 함정

- **페이지 CSP**: 오버레이 파일 자체를 막는 `script-src`면 주입 방식(유저스크립트·DevTools)을 쓰거나 개발 서버에서만 CSP를 완화한다. Trusted Types를 강제하는 페이지에서는 `innerHTML` 대입이 막힌다 — 개발 서버에서만 정책을 끈다.
- **UTF-8이 아닌 페이지**: `<script charset="utf-8">`로 불러야 한국어 UI가 깨지지 않는다.
- **iframe**: 각 문서마다 따로 로드해야 한다(부모 문서의 오버레이는 iframe 안 요소를 고르지 못함).
- **`<dialog>.showModal()`·popover**: 최상위 레이어라 오버레이 위에 뜬다 → 클릭은 막고 핀은 만들되 코멘트는 `prompt()`로 받는다.
- **HMR·두 번 로드**: 이미 로드됐으면 다시 정의하지 않고, `initVisualReview()`는 싱글톤이다.
- **보안 컨텍스트가 아닌 주소**(`http://192.168.x.x`): `navigator.clipboard`가 없어 `execCommand('copy')` → 그래도 안 되면 직접 복사할 창을 띄운다.
- **입력값**: input·textarea·select·비밀번호의 값은 저장하지 않는다(라벨·placeholder만).
- ➕ v3 **CSP `connect-src`**: 수신기가 다른 포트면(`http://127.0.0.1:5179`) 개발용 CSP에 그 주소를 넣어야 spec-map·상태 읽기가 된다. 막히면 라벨은 ID만, 핀 상태는 수동 **불러오기**로 돌아간다(오류 없음).
- ➕ v3 **page CSS가 `[hidden]`을 덮는 경우**: `button { display: block }` 같은 규칙은 `hidden` 속성을 이긴다 → 실제로 보이는 요소라 라벨이 붙는다(정상 동작).
