/*!
 * VisualReviewOverlay v3.1.0 - Figma-style click-to-review overlay for AI agents (DEV ONLY)
 * Skill: storyboard-to-screen-review. Copy this file verbatim; do not retype it.
 * Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
 *
 * Loads as a classic <script>, via dynamic import(), as a userscript, or as a WebView2/Electron
 * injected script. Exposes window.VisualReviewOverlay (class) and window.initVisualReview(options)
 * (singleton factory). Auto-init when: <script data-auto-init>, ?review=1,
 * localStorage ENABLE_AI_REVIEW === 'true', or window.VISUAL_REVIEW_AUTO_INIT = {...} set beforehand.
 * Pages served with a non-UTF-8 charset must load it with <script charset="utf-8">.
 *
 * v3: label view (Ctrl+Alt+Shift+T or the "라벨" button) draws "SCR01-BTN-SUBMIT · 주문하기" over every
 * element that owns a spec ID, using the spec map (options.specMap / specMapUrl / <endpoint>/../spec-map).
 * Pins get specLabel / specBehavior. With an endpoint, pin statuses set by pin-status.py (@R-003 orders)
 * are picked up from <endpoint>/status. Rules: references/spec-labels-and-mentions.md.
 */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (window.VisualReviewOverlay && window.initVisualReview) return; // already loaded (HMR, double include)

  const VERSION = '3.1.0';
  const SENTINEL = 'VISUAL_REVIEW_OVERLAY_SENTINEL';
  const CURRENT_SCRIPT = document.currentScript;
  const STATUSES = ['open', 'resolved', 'wontfix', 'needs-info'];
  const TARGET_ICON = '\u{1F3AF}';

  const DEFAULTS = {
    specAttributes: ['data-spec-id', 'data-testid', 'data-test', 'data-cy'],
    indexAttribute: 'data-spec-index',
    sourceAttributes: ['data-insp-path', 'data-source'],
    hotkey: { ctrl: true, alt: true, shift: true, meta: false, code: 'KeyR' },
    storageKey: 'visual-review-overlay:v2:pins',
    endpoint: null,
    states: null,
    stateParam: 'state',
    reloadOnStateChange: false,
    autoEnable: false,
    textLimit: 80,
    onPin: null,
    // v3
    specMap: null,          // { 'SCR01-BTN-SUBMIT': { label, behavior, kind, screen } }
    specMapUrl: null,       // TSV from build-spec-map.py; default: <endpoint without /pins>/spec-map
    labelHotkey: { ctrl: true, alt: true, shift: true, meta: false, code: 'KeyT' },
    showLabels: false,      // start with the label view on
    statusPollMs: 5000,     // with an endpoint: read <endpoint>/status for statuses set by pin-status.py (0 = off)
  };
  const LABEL_MAX = 300;
  const LABEL_TEXT_MAX = 24;
  const SPEC_ID_RE = /^(?:SCR\d{2,3}|CMN)(?:-[A-Z0-9]+){2,}$/;

  // Everything pointer-ish is taken at window capture phase while review mode is ON.
  const POINTER_EVENTS = ['pointerdown', 'pointerup', 'pointermove', 'pointerover', 'pointerout',
    'mousedown', 'mouseup', 'mousemove', 'mouseover', 'mouseout',
    'click', 'dblclick', 'auxclick', 'contextmenu', 'touchstart', 'touchmove', 'touchend'];
  const KEY_EVENTS = ['keydown', 'keyup', 'keypress', 'beforeinput', 'input'];
  const FOCUS_EVENTS = ['focusin', 'focusout'];
  const LANDMARKS = ['BUTTON', 'A', 'INPUT', 'SELECT', 'TEXTAREA', 'LABEL', 'FORM', 'SECTION', 'ARTICLE', 'NAV',
    'HEADER', 'FOOTER', 'MAIN', 'ASIDE', 'LI', 'UL', 'OL', 'TABLE', 'TR', 'TD', 'DIALOG', 'FIGURE', 'IMG'];
  const KNOWN_FIELDS = ['pinId', 'status', 'platform', 'comment', 'specId', 'specIdAttr', 'specIdFrom', 'specIndex',
    'componentHint', 'framework', 'source', 'selector', 'tag', 'role', 'textSnippet', 'route', 'url', 'title',
    'boundingBox', 'pagePosition', 'viewport', 'clickPoint', 'uiState', 'units', 'createdAt', 'updatedAt', 'overlayVersion'];

  const CSS = `
:host { all: initial; }
*, *::before, *::after { box-sizing: border-box; }
.root { font: 12px/1.4 system-ui, -apple-system, "Segoe UI", "Malgun Gothic", "Apple SD Gothic Neo", sans-serif; color: #1d1f23; }
.glass { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; display: none; pointer-events: auto; cursor: crosshair; background: transparent; }
.on .glass { display: block; }
.hl { position: fixed; display: none; pointer-events: none; border: 2px solid #ff3b6b; background: rgba(255, 59, 107, .08); border-radius: 3px; }
.hl-label { position: absolute; left: -2px; bottom: 100%; margin-bottom: 2px; max-width: 360px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; background: #ff3b6b; color: #fff; font-size: 11px; font-weight: 600; padding: 2px 6px; border-radius: 3px; }
.hl.below .hl-label { bottom: auto; top: 100%; margin: 2px 0 0; }
.pin { position: fixed; width: 22px; height: 22px; margin: -11px 0 0 -11px; border-radius: 50%; border: 2px solid #fff; background: #ff3b6b; color: #fff; font: 700 10px/18px system-ui, sans-serif; text-align: center; cursor: pointer; pointer-events: auto; box-shadow: 0 1px 4px rgba(0, 0, 0, .35); }
.pin.resolved { background: #1f9d55; } .pin.wontfix { background: #8a8f98; } .pin.needs-info { background: #d98e04; }
.bar { position: fixed; right: 16px; bottom: 16px; display: flex; gap: 4px; align-items: center; padding: 6px; border-radius: 10px; background: #1d1f23; color: #fff; pointer-events: auto; box-shadow: 0 6px 20px rgba(0, 0, 0, .3); }
.bar button, .bar select { font: inherit; color: #fff; background: #2d3036; border: 1px solid #3d4148; border-radius: 6px; padding: 4px 8px; cursor: pointer; }
.bar button:hover { background: #3d4148; }
.bar .toggle.active { background: #ff3b6b; border-color: #ff3b6b; }
.bar .count { min-width: 28px; text-align: center; font-weight: 700; opacity: .85; }
.bar.min > :not(.toggle):not([data-act="min"]) { display: none !important; }
.pop { position: fixed; width: 320px; padding: 10px; border-radius: 10px; background: #fff; color: #1d1f23; pointer-events: auto; box-shadow: 0 10px 30px rgba(0, 0, 0, .28); border: 1px solid #e3e5e8; }
[hidden] { display: none !important; }
.pop-title { font-weight: 700; font-size: 13px; word-break: break-all; }
.pop-sub { color: #5f6670; font-size: 11px; margin-top: 2px; word-break: break-all; }
.crumbs { display: flex; flex-wrap: wrap; gap: 4px; margin: 8px 0 6px; }
.crumbs button { font: inherit; font-size: 11px; border: 1px solid #d5d8dc; background: #f4f5f7; color: #1d1f23; border-radius: 999px; padding: 2px 8px; cursor: pointer; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.crumbs button.sel { border-color: #ff3b6b; background: #ffe8ee; }
.pop textarea { width: 100%; min-height: 76px; resize: vertical; font: inherit; font-size: 13px; padding: 6px 8px; border: 1px solid #c9cdd2; border-radius: 6px; color: #1d1f23; background: #fff; }
.pop-actions { display: flex; gap: 6px; align-items: center; margin-top: 8px; }
.pop-actions .spacer { flex: 1; }
.pop-actions button, .pop-actions select { font: inherit; border: 1px solid #c9cdd2; background: #fff; color: #1d1f23; border-radius: 6px; padding: 4px 10px; cursor: pointer; }
.pop-actions button.primary { background: #ff3b6b; border-color: #ff3b6b; color: #fff; }
.pop-actions button.danger { color: #c62828; }
.toast { position: fixed; left: 50%; bottom: 72px; transform: translateX(-50%); max-width: 80vw; background: #1d1f23; color: #fff; padding: 8px 12px; border-radius: 8px; pointer-events: none; box-shadow: 0 6px 20px rgba(0, 0, 0, .3); }
.modal { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; display: flex; align-items: center; justify-content: center; background: rgba(0, 0, 0, .45); pointer-events: auto; }
.modal-box { width: min(720px, 92vw); background: #fff; color: #1d1f23; border-radius: 10px; padding: 12px; }
.modal-title { font-weight: 700; margin-bottom: 6px; }
.modal-box textarea { width: 100%; height: 50vh; font: 12px/1.45 ui-monospace, Consolas, monospace; }
.modal-box .row { display: flex; gap: 6px; justify-content: flex-end; margin-top: 8px; }
.modal-box button { font: inherit; border: 1px solid #c9cdd2; background: #fff; border-radius: 6px; padding: 4px 10px; cursor: pointer; }
.labels { position: fixed; top: 0; left: 0; width: 0; height: 0; pointer-events: none; }
.slabel { position: fixed; pointer-events: none; border: 1px dashed #2563eb; border-radius: 2px; }
.slabel-tag { position: absolute; left: -1px; bottom: 100%; margin-bottom: 1px; max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; background: #1d4ed8; color: #fff; font: 600 11px/15px system-ui, "Segoe UI", "Malgun Gothic", sans-serif; padding: 0 4px; border-radius: 2px; }
.slabel.inside .slabel-tag { bottom: auto; top: 0; margin: 0; }
.slabel.missing { border-color: #94a3b8; } .slabel.missing .slabel-tag { background: #475569; }
.labels-more { position: fixed; left: 8px; bottom: 8px; background: #1d4ed8; color: #fff; font: 600 11px/15px system-ui, sans-serif; padding: 2px 6px; border-radius: 4px; }
.bar .labels-toggle.active { background: #1d4ed8; border-color: #1d4ed8; }
`;

  const HTML = `
<div class="root">
  <div class="labels"></div>
  <div class="glass"></div>
  <div class="hl"><span class="hl-label"></span></div>
  <div class="pins"></div>
  <div class="pop" hidden>
    <div class="pop-title"></div>
    <div class="pop-sub"></div>
    <div class="crumbs"></div>
    <textarea placeholder="무엇을 바꿔야 하나요? (Ctrl+Enter 저장 · Esc 취소)"></textarea>
    <div class="pop-actions">
      <select class="pop-status" title="상태"></select>
      <button data-act="delete" class="danger" type="button">삭제</button>
      <span class="spacer"></span>
      <button data-act="cancel" type="button">취소</button>
      <button data-act="save" class="primary" type="button">저장</button>
    </div>
  </div>
  <div class="bar">
    <button data-act="toggle" class="toggle" type="button" title="리뷰 모드 켜기/끄기 (Ctrl+Alt+Shift+R)"></button>
    <span class="count" title="이 화면의 열린 핀 / 전체 열린 핀">0/0</span>
    <button data-act="labels" class="labels-toggle" type="button" title="설계서 라벨 보기 켜기/끄기 (Ctrl+Alt+Shift+T)">라벨</button>
    <select class="state" title="상태 전환 (?state=)" hidden></select>
    <button data-act="copy" type="button" title="열린 핀 전체를 AI용 Markdown으로 복사">복사</button>
    <button data-act="export" type="button" title="JSON 내보내기">JSON</button>
    <button data-act="import" type="button" title="JSON 불러오기 (상태 반영)">불러오기</button>
    <button data-act="clear" type="button" title="모든 핀 삭제">비우기</button>
    <button data-act="min" type="button" title="접기/펼치기">–</button>
    <input class="file" type="file" accept="application/json,.json" hidden>
  </div>
  <div class="toast" hidden></div>
  <div class="modal" hidden><div class="modal-box">
    <div class="modal-title">클립보드를 쓸 수 없어요. 아래 내용을 직접 복사하세요 (Ctrl+A → Ctrl+C)</div>
    <textarea readonly></textarea>
    <div class="row"><button data-act="modal-select" type="button">전체 선택</button><button data-act="modal-close" type="button">닫기</button></div>
  </div></div>
</div>`;

  class VisualReviewOverlay {
    constructor(options) {
      this.options = Object.assign({}, DEFAULTS, options || {});
      this.active = false;
      this.pins = this._load();
      this.host = null;
      this.el = null;
      this._pop = null;
      this._hoverEl = null;
      this._lastPoint = null;
      this._raf = 0;
      this._hoverRaf = 0;
      this._dots = new Map();
      this._endpointTimer = 0;
      this._endpointWarned = false;
      this._destroyed = false;
      this.labelsOn = false;
      this._spec = {};
      this._labelPool = [];
      this._labelTimer = 0;
      this._labelLast = 0;
      this._statusTimer = 0;
      this._onCapture = this._onCapture.bind(this);
      this._onKeyCapture = this._onKeyCapture.bind(this);
      this._onFocusCapture = this._onFocusCapture.bind(this);
      this._onWheelCapture = this._onWheelCapture.bind(this);
      this._scheduleRender = this._scheduleRender.bind(this);
      if (document.documentElement) this._mount();
      else document.addEventListener('DOMContentLoaded', () => this._mount(), { once: true });
    }

    // ---------- public API ----------
    enable() {
      if (!this.el) { this.options.autoEnable = true; return; }
      this.active = true;
      this.el.root.classList.add('on');
      this._renderPins();
      this._renderCount();
    }
    disable() {
      this.active = false;
      if (!this.el) return;
      this.el.root.classList.remove('on');
      this._closePopover();
      this.el.hl.style.display = 'none';
      this._renderPins();
      this._renderCount();
    }
    toggle() { if (this.active) this.disable(); else this.enable(); }

    // ---------- v3: label view + spec map ----------
    showLabels(on) {
      this.labelsOn = !!on;
      if (!this.el) { this.options.showLabels = this.labelsOn; return; }
      this.el.labelsToggle.classList.toggle('active', this.labelsOn);
      if (this.labelsOn) { this.reloadSpecMap(); this._renderLabels(); } else this._clearLabels();
    }
    toggleLabels() { this.showLabels(!this.labelsOn); }
    /** Spec entry { label, behavior, kind, screen } for an ID in any native form, or null. */
    getSpec(id) { return this._spec[normSpecId(id)] || null; }
    /** Re-reads the spec map (options.specMap, else specMapUrl / <endpoint>/../spec-map). Resolves to the entry count. */
    reloadSpecMap() {
      const o = this.options;
      if (o.specMap && typeof o.specMap === 'object') {
        const m = {};
        Object.keys(o.specMap).forEach((k) => { m[normSpecId(k)] = Object.assign({ label: '', behavior: '', kind: '', screen: '' }, o.specMap[k]); });
        this._spec = m;
        if (this.labelsOn) this._renderLabels();
        return Promise.resolve(Object.keys(m).length);
      }
      const url = o.specMapUrl || (typeof o.endpoint === 'string' && /\/pins\/?$/.test(o.endpoint) ? o.endpoint.replace(/\/pins\/?$/, '/spec-map') : null);
      if (!url || typeof fetch !== 'function') return Promise.resolve(Object.keys(this._spec).length);
      return fetch(url, { cache: 'no-store' })
        .then((r) => (r.ok ? r.text() : ''))
        .then((text) => {
          if (text) this._spec = parseSpecMap(text);
          if (this.labelsOn) this._renderLabels();
          return Object.keys(this._spec).length;
        })
        .catch(() => Object.keys(this._spec).length);
    }
    getPins() { return JSON.parse(JSON.stringify(this.pins)); }
    setPinStatus(pinId, status) {
      const pin = this.pins.find((p) => p.pinId === pinId);
      if (!pin || STATUSES.indexOf(status) === -1) return false;
      pin.status = status;
      pin.updatedAt = new Date().toISOString();
      this._persist();
      return true;
    }
    clearPins() { this.pins = []; this._persist(); }
    exportMarkdown(opts) {
      const status = (opts && opts.status) || 'open';
      const list = status === 'all' ? this.pins : this.pins.filter((p) => (p.status || 'open') === status);
      return toMarkdown(list, status);
    }
    exportJSON() {
      return JSON.stringify({ tool: 'VisualReviewOverlay', version: VERSION, exportedAt: new Date().toISOString(), pins: this.pins }, null, 2);
    }
    importJSON(input) {
      const data = typeof input === 'string' ? JSON.parse(input) : input;
      const list = Array.isArray(data) ? data : (data && Array.isArray(data.pins) ? data.pins : []);
      let updated = 0;
      let added = 0;
      list.forEach((inc) => {
        if (!inc || !inc.pinId) return;
        const i = this.pins.findIndex((p) => p.pinId === inc.pinId);
        if (i >= 0) { this.pins[i] = Object.assign({}, this.pins[i], inc); updated += 1; } else { this.pins.push(inc); added += 1; }
      });
      this._persist();
      return { updated, added };
    }
    async copyMarkdown() {
      const open = this.pins.filter((p) => (p.status || 'open') === 'open');
      if (!open.length) { this._toast('열린 핀이 없어요'); return false; }
      const md = this.exportMarkdown({ status: 'open' });
      const ok = await copyText(md, this.el && this.el.root);
      if (ok) this._toast('열린 핀 ' + open.length + '개 복사됨 — AI 채팅에 붙여넣기');
      else this._showModal(md);
      return ok;
    }
    getState() {
      try { return new URLSearchParams(location.search).get(this.options.stateParam); } catch (e) { return null; }
    }
    setState(state) {
      try {
        const u = new URL(location.href);
        if (state && state !== 'default') u.searchParams.set(this.options.stateParam, state);
        else u.searchParams.delete(this.options.stateParam);
        history.replaceState(history.state, '', u.toString());
      } catch (e) { /* ignore */ }
      window.dispatchEvent(new CustomEvent('visual-review:state', { detail: { state: state || 'default' } }));
      if (this.options.reloadOnStateChange) location.reload();
    }
    destroy() {
      if (this._destroyed) return;
      this._destroyed = true;
      POINTER_EVENTS.forEach((t) => window.removeEventListener(t, this._onCapture, { capture: true }));
      KEY_EVENTS.forEach((t) => window.removeEventListener(t, this._onKeyCapture, { capture: true }));
      FOCUS_EVENTS.forEach((t) => window.removeEventListener(t, this._onFocusCapture, { capture: true }));
      window.removeEventListener('wheel', this._onWheelCapture, { capture: true });
      window.removeEventListener('scroll', this._scheduleRender, { capture: true });
      window.removeEventListener('resize', this._scheduleRender);
      clearInterval(this._interval);
      clearInterval(this._statusTimer);
      clearTimeout(this._labelTimer);
      this._labelPool = [];
      this.labelsOn = false;
      clearTimeout(this._endpointTimer);
      clearTimeout(this._toastTimer);
      cancelAnimationFrame(this._raf);
      cancelAnimationFrame(this._hoverRaf);
      if (this.host) this.host.remove();
      this.host = null;
      this.el = null;
      this.active = false;
      if (window.__visualReviewOverlay === this) window.__visualReviewOverlay = null;
    }

    // ---------- mount ----------
    _mount() {
      if (this.host || this._destroyed) return;
      const host = document.createElement('div');
      host.id = 'visual-review-overlay-host';
      host.setAttribute('data-visual-review-overlay', VERSION);
      host.style.cssText = 'all:initial;position:fixed;top:0;left:0;width:0;height:0;z-index:2147483647;pointer-events:none;';
      const shadow = host.attachShadow({ mode: 'open' });
      // Constructable stylesheets are not blocked by a strict CSP (style-src without 'unsafe-inline'); <style> is the fallback.
      let adopted = false;
      try {
        if ('adoptedStyleSheets' in shadow && typeof CSSStyleSheet === 'function' && 'replaceSync' in CSSStyleSheet.prototype) {
          const sheet = new CSSStyleSheet();
          sheet.replaceSync(CSS);
          shadow.adoptedStyleSheets = [sheet];
          adopted = true;
        }
      } catch (e) { adopted = false; }
      shadow.innerHTML = (adopted ? '' : '<style>' + CSS + '</style>') + HTML;
      document.documentElement.appendChild(host);
      this.host = host;
      const $ = (s) => shadow.querySelector(s);
      this.el = {
        root: $('.root'), glass: $('.glass'), hl: $('.hl'), hlLabel: $('.hl-label'), pins: $('.pins'),
        pop: $('.pop'), popTitle: $('.pop-title'), popSub: $('.pop-sub'), crumbs: $('.crumbs'),
        text: $('.pop textarea'), status: $('.pop-status'), del: $('[data-act="delete"]'),
        bar: $('.bar'), toggle: $('.toggle'), count: $('.count'), state: $('.state'), file: $('.file'),
        toast: $('.toast'), modal: $('.modal'), modalText: $('.modal textarea'),
        labels: $('.labels'), labelsToggle: $('.labels-toggle'),
      };
      STATUSES.forEach((s) => {
        const o = document.createElement('option');
        o.value = s;
        o.textContent = s;
        this.el.status.appendChild(o);
      });
      this._setupStates();
      this.el.state.addEventListener('change', () => this.setState(this.el.state.value));
      this.el.file.addEventListener('change', () => this._importFile());
      try { if (localStorage.getItem(this.options.storageKey + ':min') === '1') this.el.bar.classList.add('min'); } catch (e) { /* ignore */ }
      POINTER_EVENTS.forEach((t) => window.addEventListener(t, this._onCapture, { capture: true, passive: false }));
      KEY_EVENTS.forEach((t) => window.addEventListener(t, this._onKeyCapture, { capture: true }));
      FOCUS_EVENTS.forEach((t) => window.addEventListener(t, this._onFocusCapture, { capture: true }));
      window.addEventListener('wheel', this._onWheelCapture, { capture: true, passive: false });
      window.addEventListener('scroll', this._scheduleRender, { capture: true, passive: true });
      window.addEventListener('resize', this._scheduleRender, { passive: true });
      this._interval = setInterval(this._scheduleRender, 800);
      this._renderCount();
      this.reloadSpecMap();
      this._startStatusPoll();
      if (this.options.autoEnable) this.enable();
      if (this.options.showLabels) this.showLabels(true);
    }

    // ---------- v3: statuses set on disk by pin-status.py ----------
    _startStatusPoll() {
      clearInterval(this._statusTimer);
      const ep = this.options.endpoint;
      const ms = this.options.statusPollMs;
      if (!ep || !ms || typeof fetch !== 'function' || !/\/pins\/?$/.test(ep)) return;
      const url = ep.replace(/\/?$/, '') + '/status';
      const poll = () => {
        if (!this.el) return;
        fetch(url, { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).then((data) => {
          if (data && typeof data === 'object') this._applyStatuses(data);
        }).catch(() => { /* receiver not running: ignore */ });
      };
      this._statusTimer = setInterval(poll, ms);
      poll();
    }
    /** Applies { pinId: { status, updatedAt } } when newer than the local copy. Returns how many changed. */
    _applyStatuses(data) {
      let changed = 0;
      this.pins.forEach((p) => {
        const s = data[p.pinId];
        if (!s || STATUSES.indexOf(s.status) === -1 || !s.updatedAt) return;
        const local = p.updatedAt || p.createdAt || '';
        if (s.updatedAt > local && s.status !== (p.status || 'open')) {
          p.status = s.status;
          p.updatedAt = s.updatedAt;
          changed += 1;
        }
      });
      if (changed) this._persist();
      return changed;
    }

    // ---------- v3: label rendering ----------
    _labelTargets() {
      const attrs = this.options.specAttributes;
      const sel = attrs.map((a) => '[' + a + ']').join(',');
      let list = [];
      try { list = document.querySelectorAll(sel); } catch (e) { return { items: [], total: 0 }; }
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const out = [];
      let total = 0;
      for (let i = 0; i < list.length; i += 1) {
        const el = list[i];
        if (this.host && this.host.contains(el)) continue;
        let id = null;
        for (let k = 0; k < attrs.length; k += 1) {
          const v = el.getAttribute(attrs[k]);
          if (!v) continue;
          const n = normSpecId(v);
          if (attrs[k] === 'data-spec-id' || SPEC_ID_RE.test(n)) { id = n; break; }
        }
        if (!id) continue;
        const r = el.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0 || r.bottom < 0 || r.right < 0 || r.top > vh || r.left > vw) continue;
        if (typeof el.checkVisibility === 'function' && !el.checkVisibility({ visibilityProperty: true })) continue;
        total += 1;
        if (out.length < LABEL_MAX) out.push({ el, id, r });
      }
      return { items: out, total };
    }
    _renderLabels() {
      if (!this.el || !this.labelsOn) return;
      const now = Date.now();
      const wait = 500 - (now - this._labelLast);
      if (wait > 0) {
        if (!this._labelTimer) this._labelTimer = setTimeout(() => { this._labelTimer = 0; this._renderLabels(); }, wait);
        return;
      }
      this._labelLast = now;
      const res = this._labelTargets();
      const items = res.items || [];
      const box = this.el.labels;
      while (this._labelPool.length < items.length) {
        const d = document.createElement('div');
        d.className = 'slabel';
        const tag = document.createElement('span');
        tag.className = 'slabel-tag';
        d.appendChild(tag);
        box.appendChild(d);
        this._labelPool.push(d);
      }
      const hasMap = Object.keys(this._spec).length > 0; // no spec map at all: plain ID, no "?"
      this._labelPool.forEach((d, i) => {
        const it = items[i];
        if (!it) { d.hidden = true; return; }
        const spec = hasMap ? this._spec[it.id] : {};
        d.hidden = false;
        d.className = 'slabel' + (spec ? '' : ' missing') + (it.r.top < 17 ? ' inside' : '');
        d.style.left = it.r.left + 'px';
        d.style.top = it.r.top + 'px';
        d.style.width = it.r.width + 'px';
        d.style.height = it.r.height + 'px';
        d.firstChild.textContent = labelText(it.id, spec);
      });
      let more = box.querySelector('.labels-more');
      const extra = res.total - items.length;
      if (extra > 0) {
        if (!more) { more = document.createElement('div'); more.className = 'labels-more'; box.appendChild(more); }
        more.textContent = '+' + extra;
      } else if (more) more.remove();
    }
    _clearLabels() {
      clearTimeout(this._labelTimer);
      this._labelTimer = 0;
      this._labelPool = [];
      if (this.el) this.el.labels.textContent = '';
    }
    _setupStates() {
      if (!this.el) return;
      const states = this.options.states;
      const sel = this.el.state;
      sel.textContent = '';
      if (!Array.isArray(states) || !states.length) { sel.hidden = true; return; }
      states.forEach((s) => {
        const o = document.createElement('option');
        o.value = s;
        o.textContent = 'state: ' + s;
        sel.appendChild(o);
      });
      sel.value = this.getState() || states[0];
      sel.hidden = false;
    }

    // ---------- event routing ----------
    _inHost(path) { return !!this.host && path.indexOf(this.host) !== -1; }

    _onCapture(e) {
      if (!this.host) return;
      const path = e.composedPath ? e.composedPath() : [e.target];
      if (this._inHost(path)) {
        // Our own UI: the page never sees these events (outside-click handlers, focus traps, ...).
        e.stopImmediatePropagation();
        if (path[0] === this.el.glass) { this._onSurface(e, path); return; }
        if (e.type === 'click') {
          const actEl = path.find((n) => n && n.nodeType === 1 && n.hasAttribute('data-act'));
          if (actEl) { e.preventDefault(); this._act(actEl.getAttribute('data-act'), actEl); }
        }
        return;
      }
      if (!this.active) return;
      // A page element got the event although review mode is ON: it sits in the top layer
      // (<dialog>.showModal(), popover) above our glass. Block it and treat it as picking.
      e.stopImmediatePropagation();
      if (e.cancelable && e.type.indexOf('touch') !== 0) e.preventDefault();
      this._onSurface(e, path);
    }

    _onSurface(e, path) {
      const t = e.type;
      if (t === 'pointerdown' || t === 'mousedown' || t === 'contextmenu' || t === 'dblclick' || t === 'auxclick') {
        if (e.cancelable) e.preventDefault();
        return;
      }
      if (t === 'pointermove') {
        this._lastPoint = { x: e.clientX, y: e.clientY };
        this._queueHover();
        return;
      }
      if (t !== 'click' || e.button !== 0) return;
      if (e.cancelable) e.preventDefault();
      if (!this.el.pop.hidden) {
        if (this.el.text.value.trim()) { this._toast('작성 중인 코멘트가 있어요 — 저장하거나 취소하세요'); return; }
        this._closePopover();
        return;
      }
      const target = path[0] === this.el.glass ? this._elementAt(e.clientX, e.clientY) : firstElement(path);
      if (target) this._pick(target, e.clientX, e.clientY);
    }

    _onKeyCapture(e) {
      if (!this.host) return;
      if (e.type === 'keydown' && this._isHotkey(e)) {
        e.preventDefault();
        e.stopImmediatePropagation();
        this.toggle();
        return;
      }
      if (e.type === 'keydown' && this._isHotkey(e, this.options.labelHotkey)) {
        e.preventDefault();
        e.stopImmediatePropagation();
        if (!e.repeat) this.toggleLabels();
        return;
      }
      const path = e.composedPath ? e.composedPath() : [];
      if (this._inHost(path)) {
        // Typing in our popover must not trigger page shortcuts or modal Escape handlers.
        e.stopImmediatePropagation();
        if (e.type !== 'keydown' || e.isComposing) return;
        if (e.key === 'Escape') {
          e.preventDefault();
          if (!this.el.modal.hidden) this.el.modal.hidden = true; else this._closePopover();
        } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !this.el.pop.hidden) {
          e.preventDefault();
          this._save();
        }
        return;
      }
      if (e.type === 'keydown' && e.key === 'Escape' && this.active) {
        e.preventDefault();
        e.stopImmediatePropagation();
        if (!this.el.pop.hidden) this._closePopover(); else this.disable();
      }
    }

    _onFocusCapture(e) {
      if (!this.host) return;
      const path = e.composedPath ? e.composedPath() : [];
      // Keep page focus traps (modal libraries) from pulling focus out of our textarea.
      if (this._inHost(path) || e.relatedTarget === this.host) e.stopImmediatePropagation();
    }

    _onWheelCapture(e) {
      if (!this.host || !this.active) return;
      const path = e.composedPath ? e.composedPath() : [];
      if (this._inHost(path) && path[0] !== this.el.glass) return; // scrolling inside our own UI
      e.stopImmediatePropagation();
      const el = this._elementAt(e.clientX, e.clientY);
      const sc = el && scrollableAncestor(el, e.deltaX, e.deltaY);
      if (sc) {
        e.preventDefault();
        const k = e.deltaMode === 1 ? 16 : (e.deltaMode === 2 ? window.innerHeight : 1);
        sc.scrollBy(e.deltaX * k, e.deltaY * k);
      }
      // otherwise the default action scrolls the document
    }

    _isHotkey(e, hotkey) {
      const h = hotkey === undefined ? this.options.hotkey : hotkey;
      if (!h) return false;
      return e.code === h.code && !!e.ctrlKey === !!h.ctrl && !!e.altKey === !!h.alt &&
        !!e.shiftKey === !!h.shift && !!e.metaKey === !!h.meta;
    }

    _act(act, node) {
      const st = this._pop;
      switch (act) {
        case 'toggle': this.toggle(); break;
        case 'labels': this.toggleLabels(); break;
        case 'copy': this.copyMarkdown(); break;
        case 'export': this._download(); break;
        case 'import': this.el.file.value = ''; this.el.file.click(); break;
        case 'clear':
          if (this.pins.length && window.confirm('핀 ' + this.pins.length + '개를 모두 지울까요?')) this.clearPins();
          break;
        case 'min': {
          const min = this.el.bar.classList.toggle('min');
          try { localStorage.setItem(this.options.storageKey + ':min', min ? '1' : '0'); } catch (e) { /* ignore */ }
          break;
        }
        case 'save': this._save(); break;
        case 'cancel': this._closePopover(); break;
        case 'delete':
          if (st && st.pin && window.confirm(st.pin.pinId + ' 핀을 지울까요?')) {
            this.pins = this.pins.filter((p) => p !== st.pin);
            this._persist();
            this._closePopover();
          }
          break;
        case 'crumb': {
          const i = parseInt(node.getAttribute('data-index'), 10);
          if (st && st.chain && st.chain[i]) {
            st.el = st.chain[i];
            this._renderCrumbs();
            this._renderPopHead();
            this._drawHighlight(st.el);
          }
          break;
        }
        case 'open-pin': {
          const pin = this.pins.find((p) => p.pinId === node.getAttribute('data-pin'));
          if (pin) {
            const r = node.getBoundingClientRect();
            this._openPopover({ mode: 'edit', pin, el: this._resolvePinElement(pin), x: r.left, y: r.top });
          }
          break;
        }
        case 'modal-close': this.el.modal.hidden = true; break;
        case 'modal-select': this.el.modalText.focus(); this.el.modalText.select(); break;
        default: break;
      }
    }

    // ---------- picking ----------
    _elementAt(x, y) {
      let list = [];
      try { list = document.elementsFromPoint(x, y); } catch (e) { return null; }
      for (let i = 0; i < list.length; i += 1) {
        if (list[i] === this.host) continue;
        return deepElementAt(list[i], x, y);
      }
      return null;
    }
    _queueHover() {
      if (this._hoverRaf) return;
      this._hoverRaf = requestAnimationFrame(() => {
        this._hoverRaf = 0;
        if (!this.el || !this.active || !this._lastPoint || !this.el.pop.hidden) return;
        this._hoverEl = this._elementAt(this._lastPoint.x, this._lastPoint.y);
        this._drawHighlight(this._hoverEl);
      });
    }
    _drawHighlight(el) {
      if (!this.el) return;
      const hl = this.el.hl;
      // hidden (display:none / visibility:hidden) or detached elements get no border
      if (!el || !el.getBoundingClientRect || el === document.documentElement || el === document.body ||
          !el.isConnected || !el.getClientRects().length ||
          (typeof getComputedStyle === 'function' && getComputedStyle(el).visibility === 'hidden')) {
        hl.style.display = 'none';
        return;
      }
      const r = el.getBoundingClientRect();
      hl.style.display = 'block';
      hl.style.left = r.left + 'px';
      hl.style.top = r.top + 'px';
      hl.style.width = r.width + 'px';
      hl.style.height = r.height + 'px';
      hl.classList.toggle('below', r.top < 24);
      this.el.hlLabel.textContent = this._label(el);
    }
    _label(el) {
      const spec = this._specOf(el);
      const entry = spec.id ? this._spec[normSpecId(spec.id)] : null;
      const named = spec.id ? spec.id + (entry && entry.label ? ' · ' + clip(entry.label, LABEL_TEXT_MAX) : '') : null;
      if (spec.id && spec.owner === el) return named + (spec.index != null ? ' [' + spec.index + ']' : '');
      const base = summarize(el) || 'element';
      return spec.id ? base + ' ⊂ ' + named : base;
    }
    _pick(el, x, y) {
      if (el === document.documentElement) el = document.body || el;
      if (isModalOpen()) {
        // Our popover would sit under the top-layer modal; prompt() always works.
        const text = window.prompt('리뷰 코멘트 — ' + this._label(el));
        if (text && text.trim()) this._addPin(el, x, y, text.trim());
        return;
      }
      this._openPopover({ mode: 'new', el, origin: el, x, y });
    }

    // ---------- popover ----------
    _openPopover(st) {
      this._pop = st;
      const isNew = st.mode === 'new';
      this.el.text.value = isNew ? '' : (st.pin.comment || '');
      this.el.status.hidden = isNew;
      this.el.del.hidden = isNew;
      if (!isNew) this.el.status.value = st.pin.status || 'open';
      this._renderCrumbs();
      this._renderPopHead();
      const pop = this.el.pop;
      pop.hidden = false;
      const pw = pop.offsetWidth || 320;
      const ph = pop.offsetHeight || 200;
      pop.style.left = clamp(st.x + 14, 8, window.innerWidth - pw - 8) + 'px';
      pop.style.top = clamp(st.y + 14, 8, window.innerHeight - ph - 8) + 'px';
      if (st.el && st.el.isConnected) this._drawHighlight(st.el);
      setTimeout(() => { try { if (this.el) this.el.text.focus(); } catch (e) { /* ignore */ } }, 0);
    }
    _renderPopHead() {
      const st = this._pop;
      if (!st || !this.el) return;
      if (st.mode === 'new') {
        const p = this._payload(st.el, st.x, st.y);
        this.el.popTitle.textContent = '새 핀 · ' + (p.specId || p.tag || 'element') + (p.specLabel ? ' · ' + p.specLabel : '');
        this.el.popSub.textContent = [p.specBehavior ? '설계: ' + p.specBehavior : null, p.componentHint, p.source, p.selector].filter(Boolean).join(' · ');
      } else {
        const p = st.pin;
        this.el.popTitle.textContent = p.pinId + ' · ' + (p.specId || p.tag || 'element') + ' · ' + (p.status || 'open');
        this.el.popSub.textContent = [p.componentHint, p.source, p.route].filter(Boolean).join(' · ');
      }
    }
    _renderCrumbs() {
      const box = this.el.crumbs;
      box.textContent = '';
      const st = this._pop;
      if (!st || st.mode !== 'new') { box.hidden = true; return; }
      box.hidden = false;
      if (!st.chain) st.chain = this._crumbChain(st.origin || st.el);
      st.chain.forEach((node, i) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('data-act', 'crumb');
        b.setAttribute('data-index', String(i));
        b.textContent = this._label(node);
        if (node === st.el) b.classList.add('sel');
        box.appendChild(b);
      });
    }
    _crumbChain(el) {
      const out = [el];
      let n = parentComposed(el);
      let guard = 0;
      while (n && n !== document.body && n !== document.documentElement && out.length < 6 && guard < 80) {
        guard += 1;
        if (this._specOf(n).owner === n || LANDMARKS.indexOf(n.tagName) !== -1 || (n.hasAttribute && n.hasAttribute('role'))) out.push(n);
        n = parentComposed(n);
      }
      return out;
    }
    _closePopover() {
      if (!this.el) return;
      this.el.pop.hidden = true;
      this._pop = null;
      if (this.active && this._lastPoint) this._queueHover(); else this.el.hl.style.display = 'none';
    }
    _save() {
      const st = this._pop;
      if (!st) return;
      const text = this.el.text.value.trim();
      if (st.mode === 'new') {
        if (!text) { this._toast('코멘트를 입력하세요'); return; }
        this._addPin(st.el, st.x, st.y, text);
      } else {
        if (text) st.pin.comment = text;
        st.pin.status = this.el.status.value;
        st.pin.updatedAt = new Date().toISOString();
        this._persist();
      }
      this._closePopover();
    }

    // ---------- pins ----------
    _addPin(el, x, y, comment) {
      const pin = Object.assign(
        { pinId: this._nextId(), status: 'open', platform: 'web', comment },
        this._payload(el, x, y),
        { createdAt: new Date().toISOString(), overlayVersion: VERSION }
      );
      this.pins.push(pin);
      this._persist();
      this._toast(pin.pinId + ' 저장됨 — 툴바 "복사"로 AI에 전달');
      if (typeof this.options.onPin === 'function') { try { this.options.onPin(pin); } catch (e) { /* ignore */ } }
      return pin;
    }
    _nextId() {
      const max = this.pins.reduce((m, p) => Math.max(m, parseInt(String(p.pinId || '').replace(/\D/g, ''), 10) || 0), 0);
      return 'R-' + String(max + 1).padStart(3, '0');
    }
    _payload(el, x, y) {
      const r = el.getBoundingClientRect();
      const spec = this._specOf(el);
      const comp = detectComponent(el);
      const p = {
        specId: spec.id,
        specIdAttr: spec.attr,
        specIdFrom: spec.from,
        specIndex: spec.index,
        componentHint: comp.hint || summarize(el),
        framework: comp.framework,
        source: this._sourceOf(el) || comp.source || null,
        selector: uniqueSelector(el),
        tag: el.tagName ? el.tagName.toLowerCase() : null,
        role: (el.getAttribute && el.getAttribute('role')) || null,
        textSnippet: textSnippet(el, this.options.textLimit),
        route: currentRoute(),
        url: location.href,
        title: document.title || null,
        boundingBox: { x: round(r.left), y: round(r.top), width: round(r.width), height: round(r.height) },
        pagePosition: { x: round(r.left + window.scrollX), y: round(r.top + window.scrollY) },
        viewport: {
          width: window.innerWidth, height: window.innerHeight, devicePixelRatio: window.devicePixelRatio || 1,
          scrollX: round(window.scrollX), scrollY: round(window.scrollY),
        },
        clickPoint: r.width > 0 && r.height > 0 ? { xPct: pct((x - r.left) / r.width), yPct: pct((y - r.top) / r.height) } : null,
        uiState: uiState(el, this.getState()),
        units: 'css-px',
      };
      const entry = spec.id ? this._spec[normSpecId(spec.id)] : null;
      if (entry) {
        if (entry.label) p.specLabel = entry.label;
        if (entry.behavior) p.specBehavior = entry.behavior;
      }
      // keep the original six fields even when empty; drop other empty values
      Object.keys(p).forEach((k) => {
        if ((p[k] === null || p[k] === undefined) && ['specId', 'componentHint', 'selector', 'boundingBox', 'textSnippet'].indexOf(k) === -1) delete p[k];
      });
      return p;
    }
    _specOf(el) {
      const attrs = this.options.specAttributes;
      const idxAttr = this.options.indexAttribute;
      let n = el;
      let depth = 0;
      while (n && depth < 200) {
        depth += 1;
        if (n.nodeType === 1) {
          for (let i = 0; i < attrs.length; i += 1) {
            const v = n.getAttribute(attrs[i]);
            if (v) {
              let index = n.getAttribute(idxAttr);
              if (index == null) {
                for (let m = el; m && m !== n; m = parentComposed(m)) {
                  if (m.nodeType === 1 && m.hasAttribute(idxAttr)) { index = m.getAttribute(idxAttr); break; }
                }
              }
              return { id: v, attr: attrs[i], from: n === el ? 'self' : 'ancestor', owner: n, index: index == null ? null : index };
            }
          }
        }
        n = parentComposed(n);
      }
      return { id: null, attr: null, from: null, owner: null, index: null };
    }
    _sourceOf(el) {
      let n = el;
      let depth = 0;
      while (n && depth < 30) {
        depth += 1;
        if (n.nodeType === 1) {
          const suffix = n === el ? '' : ' (ancestor)';
          for (let i = 0; i < this.options.sourceAttributes.length; i += 1) {
            const v = n.getAttribute(this.options.sourceAttributes[i]);
            if (v) return v + suffix;
          }
          const rp = n.getAttribute('data-inspector-relative-path');
          if (rp) return rp + ':' + (n.getAttribute('data-inspector-line') || '?') + ':' + (n.getAttribute('data-inspector-column') || '?') + suffix;
        }
        n = parentComposed(n);
      }
      return null;
    }
    _resolvePinElement(pin) {
      let bySelector = null;
      if (pin.selector && pin.selector.indexOf('>>>') === -1) {
        try { bySelector = document.querySelector(pin.selector); } catch (e) { /* ignore */ }
      }
      if (pin.specId && pin.specIdAttr) {
        if (bySelector && this._specOf(bySelector).id === pin.specId) return bySelector;
        let owners = [];
        try { owners = Array.from(document.querySelectorAll('[' + pin.specIdAttr + '="' + cssString(pin.specId) + '"]')); } catch (e) { /* ignore */ }
        if (pin.specIndex != null) {
          const same = owners.filter((o) => o.getAttribute(this.options.indexAttribute) === String(pin.specIndex));
          if (same.length) owners = same;
        }
        if (owners.length) return owners[0];
      }
      return bySelector;
    }
    _scheduleRender() {
      if (this._raf || !this.el) return;
      this._raf = requestAnimationFrame(() => {
        this._raf = 0;
        if (!this.el) return;
        this._renderPins();
        if (this.labelsOn) this._renderLabels();
        if (this._pop && this._pop.el && this._pop.el.isConnected) this._drawHighlight(this._pop.el);
        else if (this.active && this._hoverEl && this._hoverEl.isConnected) this._drawHighlight(this._hoverEl);
        else if (this._hoverEl || !this._pop) { this._hoverEl = null; this._drawHighlight(null); } // hovered element removed/navigated away
      });
    }
    _renderPins() {
      if (!this.el) return;
      const seen = new Set();
      if (this.active) {
        const route = currentRoute();
        this.pins.forEach((pin) => {
          if (pin.route !== route) return;
          const el = this._resolvePinElement(pin);
          if (!el) return;
          const r = el.getBoundingClientRect();
          if (!(r.width || r.height)) return;
          const cp = pin.clickPoint || { xPct: 50, yPct: 50 };
          let dot = this._dots.get(pin.pinId);
          if (!dot) {
            dot = document.createElement('div');
            dot.setAttribute('data-act', 'open-pin');
            dot.setAttribute('data-pin', pin.pinId);
            this.el.pins.appendChild(dot);
            this._dots.set(pin.pinId, dot);
          }
          dot.className = 'pin ' + (pin.status || 'open');
          dot.textContent = String(parseInt(String(pin.pinId).replace(/\D/g, ''), 10) || '?');
          dot.title = pin.pinId + ' · ' + (pin.status || 'open') + ' · ' + (pin.comment || '');
          dot.style.left = (r.left + r.width * cp.xPct / 100) + 'px';
          dot.style.top = (r.top + r.height * cp.yPct / 100) + 'px';
          seen.add(pin.pinId);
        });
      }
      this._dots.forEach((dot, id) => {
        if (!seen.has(id)) { dot.remove(); this._dots.delete(id); }
      });
    }
    _renderCount() {
      if (!this.el) return;
      const route = currentRoute();
      const open = this.pins.filter((p) => (p.status || 'open') === 'open');
      const here = open.filter((p) => p.route === route).length;
      this.el.count.textContent = here + '/' + open.length;
      this.el.toggle.classList.toggle('active', this.active);
      this.el.toggle.textContent = TARGET_ICON + (this.active ? ' 리뷰 ON' : ' 리뷰');
    }

    // ---------- storage / output ----------
    _load() {
      try {
        const raw = localStorage.getItem(this.options.storageKey);
        const v = raw ? JSON.parse(raw) : [];
        return Array.isArray(v) ? v : [];
      } catch (e) { return []; }
    }
    _persist() {
      try { localStorage.setItem(this.options.storageKey, JSON.stringify(this.pins)); } catch (e) { /* ignore */ }
      this._renderPins();
      this._renderCount();
      this._postEndpoint();
    }
    _postEndpoint() {
      const url = this.options.endpoint;
      if (!url || typeof fetch !== 'function') return;
      clearTimeout(this._endpointTimer);
      this._endpointTimer = setTimeout(() => {
        const body = JSON.stringify({ tool: 'VisualReviewOverlay', version: VERSION, pins: this.pins, markdown: this.exportMarkdown({ status: 'open' }) });
        fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body })
          .then((res) => { if (!res.ok) throw new Error(String(res.status)); })
          .catch(() => {
            if (this._endpointWarned) return;
            this._endpointWarned = true;
            this._toast('리뷰 수신기(' + url + ')에 연결하지 못했어요 — "복사" 버튼을 쓰세요');
          });
      }, 250);
    }
    _download() {
      const blob = new Blob([this.exportJSON()], { type: 'application/json' });
      const d = new Date();
      const pad = (n) => String(n).padStart(2, '0');
      const a = document.createElement('a');
      a.download = 'visual-review-pins-' + d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + '-' + pad(d.getHours()) + pad(d.getMinutes()) + '.json';
      a.href = URL.createObjectURL(blob);
      this.el.root.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }
    _importFile() {
      const f = this.el.file.files && this.el.file.files[0];
      if (!f) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const r = this.importJSON(String(reader.result));
          this._toast('불러오기: ' + r.updated + '개 갱신, ' + r.added + '개 추가');
        } catch (e) { this._toast('JSON을 읽지 못했어요: ' + e.message); }
      };
      reader.readAsText(f);
    }
    _toast(msg) {
      if (!this.el) return;
      const t = this.el.toast;
      t.textContent = msg;
      t.hidden = false;
      clearTimeout(this._toastTimer);
      this._toastTimer = setTimeout(() => { if (this.el) t.hidden = true; }, 2600);
    }
    _showModal(text) {
      if (!this.el) return;
      this.el.modalText.value = text;
      this.el.modal.hidden = false;
      setTimeout(() => { if (this.el) { this.el.modalText.focus(); this.el.modalText.select(); } }, 0);
    }
  }

  // ---------- helpers ----------
  function normSpecId(v) {
    return String(v == null ? '' : v).trim().toUpperCase().replace(/_/g, '-').replace(/^(IDC|IDD)-/, '');
  }
  /** build-spec-map.py TSV -> { ID: { kind, label, behavior, screen } } (first occurrence wins). */
  function parseSpecMap(text) {
    const out = {};
    String(text).split(/\r?\n/).forEach((line) => {
      if (!line || line.charAt(0) === '#') return;
      const c = line.split('\t');
      const id = normSpecId(c[0]);
      // only real spec IDs: a dev server answering an unknown URL with index.html must not become a "map"
      if (!SPEC_ID_RE.test(id) || out[id]) return;
      out[id] = { kind: c[1] || '', label: c[2] || '', behavior: c[3] || '', screen: c[4] || '' };
    });
    return out;
  }
  function labelText(id, spec) {
    return spec ? (spec.label ? id + ' · ' + clip(spec.label, LABEL_TEXT_MAX) : id) : id + ' ?';
  }
  function parentComposed(n) {
    if (!n) return null;
    if (n.parentElement) return n.parentElement;
    const root = n.getRootNode ? n.getRootNode() : null;
    return root && root.host ? root.host : null;
  }
  function firstElement(path) {
    for (let i = 0; i < path.length; i += 1) if (path[i] && path[i].nodeType === 1) return path[i];
    return null;
  }
  function deepElementAt(el, x, y) {
    let cur = el;
    for (let guard = 0; cur && cur.shadowRoot && guard < 10; guard += 1) {
      let inner = null;
      try { inner = cur.shadowRoot.elementFromPoint(x, y); } catch (e) { /* ignore */ }
      if (!inner || inner === cur) break;
      cur = inner;
    }
    return cur;
  }
  function isModalOpen() {
    try { return !!document.querySelector(':modal'); } catch (e) { return !!document.querySelector('dialog[open]'); }
  }
  function scrollableAncestor(el, dx, dy) {
    let n = el;
    for (let guard = 0; n && n !== document.body && n !== document.documentElement && guard < 100; guard += 1) {
      if (n.nodeType === 1) {
        const cs = getComputedStyle(n);
        const canY = /(auto|scroll|overlay)/.test(cs.overflowY) && n.scrollHeight > n.clientHeight;
        const canX = /(auto|scroll|overlay)/.test(cs.overflowX) && n.scrollWidth > n.clientWidth;
        if ((dy && canY) || (dx && canX)) return n;
      }
      n = parentComposed(n);
    }
    return null;
  }
  function currentRoute() { return location.pathname + (location.hash || ''); }
  function round(v) { return Math.round(v * 10) / 10; }
  function pct(v) { return Math.round(Math.max(0, Math.min(1, v)) * 1000) / 10; }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function clip(s, n) {
    const t = String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
    return t.length > n ? t.slice(0, n - 1) + '…' : t;
  }
  function isStableId(id) {
    return !!id && !/[:]/.test(id) && !/\d{3,}/.test(id) && !/^(radix|headlessui|mui|react-aria|rc-|ember)/i.test(id);
  }
  function cssEscape(s) {
    return (window.CSS && window.CSS.escape) ? window.CSS.escape(s) : String(s).replace(/[^a-zA-Z0-9_-]/g, '\\$&');
  }
  function cssString(s) { return String(s).replace(/["\\]/g, '\\$&'); }
  function countMatches(scope, sel) {
    try { return scope.querySelectorAll(sel).length; } catch (e) { return -1; }
  }
  function summarize(el) {
    if (!el || !el.tagName) return null;
    let s = el.tagName.toLowerCase();
    if (el.id && isStableId(el.id)) s += '#' + el.id;
    const cls = el.classList ? Array.from(el.classList).filter((c) => !/^(css|sc|jsx|svelte|emotion)-|\d{3,}/.test(c)).slice(0, 3) : [];
    if (cls.length) s += '.' + cls.join('.');
    return s.length > 80 ? s.slice(0, 77) + '...' : s;
  }
  function uniqueSelector(el) {
    if (!el || el.nodeType !== 1) return null;
    const root = el.getRootNode ? el.getRootNode() : document;
    const scope = root && root.querySelectorAll ? root : document;
    const parts = [];
    const finish = () => {
      const sel = parts.join(' > ');
      if (root && root.host) return (uniqueSelector(root.host) || root.host.tagName.toLowerCase()) + ' >>> ' + sel;
      return sel;
    };
    let node = el;
    for (let guard = 0; node && node.nodeType === 1 && guard < 40; guard += 1) {
      if (node === document.documentElement) { parts.unshift('html'); break; }
      if (node.id && isStableId(node.id)) {
        const idSel = '#' + cssEscape(node.id);
        if (countMatches(scope, idSel) === 1) { parts.unshift(idSel); return finish(); }
      }
      let part = node.tagName.toLowerCase();
      const spec = node.getAttribute('data-spec-id');
      if (spec) part += '[data-spec-id="' + cssString(spec) + '"]';
      const parent = node.parentElement;
      if (parent) {
        const sameTag = Array.prototype.filter.call(parent.children, (c) => c.tagName === node.tagName);
        const clash = spec ? sameTag.filter((c) => c.getAttribute('data-spec-id') === spec).length > 1 : sameTag.length > 1;
        if (clash) part += ':nth-of-type(' + (sameTag.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      if (countMatches(scope, parts.join(' > ')) === 1) return finish();
      node = parent;
    }
    return finish();
  }
  function textSnippet(el, limit) {
    if (!el || !el.tagName) return null;
    const tag = el.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
      // Never capture typed values (privacy): describe the field instead.
      const label = el.getAttribute('aria-label') || el.getAttribute('placeholder') ||
        (el.labels && el.labels[0] ? el.labels[0].innerText : '') || el.getAttribute('name') || '';
      return '[' + tag.toLowerCase() + (el.type ? ':' + el.type : '') + ']' + (label ? ' ' + clip(label, limit) : '');
    }
    const t = clip(el.innerText || el.textContent || '', limit);
    return t || el.getAttribute('aria-label') || el.getAttribute('alt') || el.getAttribute('title') || null;
  }
  function uiState(el, state) {
    const s = {};
    if (state) s.state = state;
    if (!el || !el.getAttribute) return s;
    if (el.disabled === true || el.getAttribute('aria-disabled') === 'true') s.disabled = true;
    if (el.tagName === 'INPUT' && (el.type === 'checkbox' || el.type === 'radio')) s.checked = !!el.checked;
    const map = { 'aria-expanded': 'expanded', 'aria-selected': 'selected', 'aria-checked': 'ariaChecked', 'aria-pressed': 'pressed', 'aria-current': 'current', 'data-state': 'dataState' };
    Object.keys(map).forEach((k) => { const v = el.getAttribute(k); if (v != null) s[map[k]] = v; });
    if (document.activeElement === el) s.focused = true;
    try {
      const cs = getComputedStyle(el);
      if (cs.visibility === 'hidden' || cs.display === 'none') s.hidden = true;
    } catch (e) { /* ignore */ }
    return s;
  }
  function fmtReactSource(s) {
    return s && s.fileName ? s.fileName + ':' + s.lineNumber + (s.columnNumber ? ':' + s.columnNumber : '') : null;
  }
  function findUp(el, test) {
    let n = el;
    for (let guard = 0; n && guard < 60; guard += 1) {
      if (test(n)) return n;
      n = parentComposed(n);
    }
    return null;
  }
  function detectComponent(el) {
    const none = { framework: null, hint: null, source: null };
    if (!el) return none;
    try {
      // React (16-19): fiber keys on the DOM node; _debugSource exists only up to React 18 dev builds.
      const fiberKey = Object.keys(el).find((k) => k.indexOf('__reactFiber$') === 0 || k.indexOf('__reactInternalInstance$') === 0);
      if (fiberKey) {
        let f = el[fiberKey];
        const names = [];
        let source = f && f._debugSource ? fmtReactSource(f._debugSource) : null;
        for (let guard = 0; f && names.length < 3 && guard < 300; guard += 1) {
          const t = f.type;
          if (typeof t === 'function') names.push(t.displayName || t.name || 'Anonymous');
          else if (t && typeof t === 'object') {
            const inner = t.render || t.type;
            if (typeof inner === 'function') names.push(t.displayName || inner.displayName || inner.name || 'Anonymous');
          }
          if (!source && f._debugSource) source = fmtReactSource(f._debugSource);
          f = f.return;
        }
        return { framework: 'react', hint: names.length ? names.join(' < ') : null, source };
      }
      // Vue 3 (dev): __vueParentComponent, type.__file
      const v3 = findUp(el, (n) => !!n.__vueParentComponent);
      if (v3) {
        let inst = v3.__vueParentComponent;
        const names = [];
        let source = null;
        for (let guard = 0; inst && names.length < 3 && guard < 50; guard += 1) {
          const t = inst.type || {};
          names.push(t.__name || t.name || 'Anonymous');
          if (!source && t.__file) source = t.__file;
          inst = inst.parent;
        }
        return { framework: 'vue', hint: names.join(' < '), source };
      }
      // Vue 2: __vue__
      const v2 = findUp(el, (n) => !!n.__vue__);
      if (v2) {
        let vm = v2.__vue__;
        const names = [];
        let source = null;
        for (let guard = 0; vm && names.length < 3 && guard < 50; guard += 1) {
          const o = vm.$options || {};
          names.push(o.name || o._componentTag || 'Anonymous');
          if (!source && o.__file) source = o.__file;
          vm = vm.$parent;
        }
        return { framework: 'vue', hint: names.join(' < '), source };
      }
      // Svelte (dev): __svelte_meta.loc (0-based line/column)
      const sv = findUp(el, (n) => !!(n.__svelte_meta && n.__svelte_meta.loc));
      if (sv) {
        const l = sv.__svelte_meta.loc;
        return { framework: 'svelte', hint: null, source: l.file + ':' + (l.line + 1) + ':' + (l.column + 1) };
      }
      // Angular (dev mode exposes window.ng)
      const ng = window.ng;
      if (ng && typeof ng.getOwningComponent === 'function') {
        const c = ng.getComponent(el) || ng.getOwningComponent(el);
        if (c && c.constructor) return { framework: 'angular', hint: c.constructor.name, source: null };
      }
    } catch (e) { /* framework internals are best-effort */ }
    return none;
  }
  async function copyText(text, container) {
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
    } catch (e) { /* fall through */ }
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0;';
      (container || document.body).appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      return !!ok;
    } catch (e) { return false; }
  }
  function code(s) {
    const t = String(s);
    return t.indexOf('`') === -1 ? '`' + t + '`' : '`` ' + t + ' ``';
  }
  function toMarkdown(pins, status) {
    const out = ['# Visual UI Review Feedback', ''];
    out.push('> ' + pins.length + ' pin(s) · status: ' + status + ' · exported ' + new Date().toISOString() + ' · VisualReviewOverlay v' + VERSION + ' · platform: web');
    out.push('> How to resolve: grep the `specId` literal → open `source` (file:line) → fall back to `selector` / `textSnippet`. Record each pinId as resolved / wontfix / needs-info in QA-REVIEW.md.');
    pins.forEach((p) => {
      out.push('', '## ' + p.pinId + ' · ' + (p.specId || p.tag || 'element') + ' · ' + (p.status || 'open'));
      const comment = String(p.comment == null ? '' : p.comment);
      if (comment.indexOf('\n') === -1) out.push('- **comment**: ' + comment);
      else { out.push('- **comment**:'); comment.split(/\r?\n/).forEach((line) => out.push('  > ' + line)); }
      out.push('- **specId**: ' + (p.specId ? code(p.specId) + ' (' + [p.specIdAttr, p.specIdFrom, p.specIndex != null ? 'index ' + p.specIndex : null].filter(Boolean).join(', ') + ')' : '(none)'));
      out.push('- **componentHint**: ' + (p.componentHint ? code(p.componentHint) : '(none)') + (p.framework ? ' (' + p.framework + ')' : ''));
      if (p.source) out.push('- **source**: ' + code(p.source));
      out.push('- **selector**: ' + (p.selector ? code(p.selector) : '(none)'));
      if (p.route || p.url) out.push('- **route**: ' + code(p.route || '') + (p.url ? ' — ' + p.url : ''));
      out.push('- **textSnippet**: ' + (p.textSnippet ? JSON.stringify(p.textSnippet) : '(none)'));
      const b = p.boundingBox;
      const v = p.viewport;
      if (b) {
        out.push('- **boundingBox**: x ' + b.x + ', y ' + b.y + ', w ' + b.width + ', h ' + b.height + ' (' + (p.units || 'css-px') +
          (v ? ', viewport ' + v.width + '×' + v.height + ' @' + v.devicePixelRatio + 'x, scroll ' + v.scrollX + '/' + v.scrollY : '') + ')');
      }
      if (p.clickPoint) out.push('- **clickPoint**: ' + p.clickPoint.xPct + '% / ' + p.clickPoint.yPct + '% of the element');
      if (p.uiState && Object.keys(p.uiState).length) out.push('- **uiState**: ' + Object.keys(p.uiState).map((k) => k + '=' + p.uiState[k]).join(', '));
      Object.keys(p).forEach((k) => {
        if (KNOWN_FIELDS.indexOf(k) !== -1 || p[k] == null) return;
        out.push('- **' + k + '**: ' + (typeof p[k] === 'string' ? p[k].replace(/\r?\n/g, ' ') : JSON.stringify(p[k])));
      });
    });
    return out.join('\n') + '\n';
  }

  function initVisualReview(options) {
    const existing = window.__visualReviewOverlay;
    if (existing && !existing._destroyed) {
      if (options) {
        Object.keys(options).forEach((k) => { if (k !== 'storageKey') existing.options[k] = options[k]; });
        existing._setupStates();
        if ('endpoint' in options || 'statusPollMs' in options) existing._startStatusPoll();
        if ('specMap' in options || 'specMapUrl' in options || 'endpoint' in options) existing.reloadSpecMap();
        if (options.autoEnable) existing.enable();
        if (options.showLabels) existing.showLabels(true);
      }
      return existing;
    }
    const inst = new VisualReviewOverlay(options);
    window.__visualReviewOverlay = inst;
    return inst;
  }

  VisualReviewOverlay.VERSION = VERSION;
  VisualReviewOverlay.SENTINEL = SENTINEL;
  window.VisualReviewOverlay = VisualReviewOverlay;
  window.initVisualReview = initVisualReview;

  (function autoInit() {
    let opts = null;
    if (window.VISUAL_REVIEW_AUTO_INIT && typeof window.VISUAL_REVIEW_AUTO_INIT === 'object') opts = Object.assign({}, window.VISUAL_REVIEW_AUTO_INIT);
    const s = CURRENT_SCRIPT;
    if (!opts && s && s.hasAttribute && s.hasAttribute('data-auto-init')) opts = {};
    if (!opts) { try { if (new URLSearchParams(location.search).get('review') === '1') opts = {}; } catch (e) { /* ignore */ } }
    if (!opts) { try { if (localStorage.getItem('ENABLE_AI_REVIEW') === 'true') opts = {}; } catch (e) { /* ignore */ } }
    if (!opts) return;
    if (s && s.getAttribute) {
      const ep = s.getAttribute('data-endpoint');
      if (ep && opts.endpoint == null) opts.endpoint = ep;
      const st = s.getAttribute('data-states');
      if (st && !opts.states) opts.states = st.split(',').map((x) => x.trim()).filter(Boolean);
      if (s.hasAttribute('data-auto-enable')) opts.autoEnable = true;
    }
    const start = () => initVisualReview(opts);
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
    else start();
  })();
})();
