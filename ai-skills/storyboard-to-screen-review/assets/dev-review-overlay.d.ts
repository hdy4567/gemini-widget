// Type declarations for dev-review-overlay.js (VisualReviewOverlay v2.0.0, DEV ONLY).
// Copy this file next to dev-review-overlay.js. The script runs for its side effects and sets
// window.VisualReviewOverlay / window.initVisualReview, so in TypeScript:
//
//   if (import.meta.env.DEV) {
//     import('./dev-review-overlay.js').then(() => window.initVisualReview?.({ states: ['default', 'loading'] }));
//   }

export {};

declare global {
  type VisualReviewStatus = 'open' | 'resolved' | 'wontfix' | 'needs-info';

  interface VisualReviewHotkey {
    ctrl?: boolean;
    alt?: boolean;
    shift?: boolean;
    meta?: boolean;
    /** KeyboardEvent.code, e.g. 'KeyR' */
    code: string;
  }

  interface VisualReviewOptions {
    /** Attributes searched (element first, then ancestors) for the spec ID. Default: data-spec-id, data-testid, data-test, data-cy */
    specAttributes?: string[];
    /** Attribute for repeated items (list rows). Default: data-spec-index */
    indexAttribute?: string;
    /** Attributes holding "file:line" set by dev plugins. Default: data-insp-path, data-source */
    sourceAttributes?: string[];
    /** Toggle hotkey. Default Ctrl+Alt+Shift+R. null disables it. */
    hotkey?: VisualReviewHotkey | null;
    /** localStorage key for pins. Default: visual-review-overlay:v2:pins */
    storageKey?: string;
    /** POST target for pins (e.g. http://127.0.0.1:5179/pins or /__review/pins). */
    endpoint?: string | null;
    /** UI states the prototype can show via ?state=<name> (adds a switcher to the toolbar). */
    states?: string[] | null;
    /** Query parameter used for states. Default: state */
    stateParam?: string;
    /** Reload the page after switching state (for apps that read ?state only at startup). */
    reloadOnStateChange?: boolean;
    /** Turn review mode ON right after init. */
    autoEnable?: boolean;
    /** Max characters of textSnippet. Default 80. */
    textLimit?: number;
    /** Called after each new pin is saved. */
    onPin?: ((pin: VisualReviewPin) => void) | null;
  }

  interface VisualReviewBox {
    x: number;
    y: number;
    width: number;
    height: number;
  }

  /** One review pin. The first six fields of the original contract are always present. */
  interface VisualReviewPin {
    pinId: string;
    status: VisualReviewStatus;
    platform: 'web' | string;
    comment: string;
    specId: string | null;
    specIdAttr?: string;
    specIdFrom?: 'self' | 'ancestor';
    specIndex?: string;
    componentHint: string | null;
    framework?: 'react' | 'vue' | 'svelte' | 'angular';
    /** "file:line[:col]" when a framework or dev plugin exposes it */
    source?: string;
    selector: string | null;
    tag?: string;
    role?: string;
    textSnippet: string | null;
    route?: string;
    url?: string;
    title?: string;
    /** viewport coordinates in CSS px at capture time */
    boundingBox: VisualReviewBox;
    pagePosition?: { x: number; y: number };
    viewport?: { width: number; height: number; devicePixelRatio: number; scrollX: number; scrollY: number };
    /** where inside the element the user clicked, in percent */
    clickPoint?: { xPct: number; yPct: number } | null;
    uiState?: Record<string, string | boolean>;
    units?: 'css-px';
    createdAt: string;
    updatedAt?: string;
    overlayVersion: string;
    [extra: string]: unknown;
  }

  interface VisualReviewOverlayInstance {
    readonly options: VisualReviewOptions;
    readonly active: boolean;
    enable(): void;
    disable(): void;
    toggle(): void;
    getPins(): VisualReviewPin[];
    setPinStatus(pinId: string, status: VisualReviewStatus): boolean;
    clearPins(): void;
    exportMarkdown(opts?: { status?: VisualReviewStatus | 'all' }): string;
    exportJSON(): string;
    /** Merge by pinId (status round-trip). Accepts the exportJSON() string, { pins }, or an array. */
    importJSON(input: string | VisualReviewPin[] | { pins: VisualReviewPin[] }): { updated: number; added: number };
    copyMarkdown(): Promise<boolean>;
    getState(): string | null;
    setState(state: string | null): void;
    destroy(): void;
  }

  interface VisualReviewOverlayConstructor {
    new (options?: VisualReviewOptions): VisualReviewOverlayInstance;
    readonly VERSION: string;
    readonly SENTINEL: string;
  }

  interface Window {
    VisualReviewOverlay?: VisualReviewOverlayConstructor;
    /** Singleton factory: calling it again merges options into the existing instance. */
    initVisualReview?: (options?: VisualReviewOptions) => VisualReviewOverlayInstance;
    /** Set before the script loads to auto-init with these options. */
    VISUAL_REVIEW_AUTO_INIT?: VisualReviewOptions;
    __visualReviewOverlay?: VisualReviewOverlayInstance | null;
  }

  interface WindowEventMap {
    'visual-review:state': CustomEvent<{ state: string }>;
  }
}
