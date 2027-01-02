/**
 * Typed IPC / sidecar HTTP client (Track B §B2).
 *
 * The Tauri core spawns the Python sidecar, reads its first stdout line
 * (`{"event":"ready","port":...,"token":...}`) and injects the config into
 * the webview via the `sidecar-ready` IPC event + `window.__UAPE_SIDECAR__`.
 * The bearer token NEVER lives in the JS bundle — it arrives per-launch.
 *
 * Every endpoint maps 1:1 onto an existing engine module
 * (uape_layout.sidecar_server) — no business logic here.
 */

export interface SidecarConfig {
  baseUrl: string;
  token: string;
}

declare global {
  interface Window {
    __UAPE_SIDECAR__?: SidecarConfig;
  }
}

/** Dev fallback: the sidecar writes a dev-config file when started manually. */
const DEV_FALLBACK: SidecarConfig = {
  baseUrl: "http://127.0.0.1:8770",
  token: "",
};

let inMemorySidecarConfig: SidecarConfig | null = null;

export function getSidecarConfig(): SidecarConfig {
  if (inMemorySidecarConfig) return inMemorySidecarConfig;
  if (window.__UAPE_SIDECAR__) {
    inMemorySidecarConfig = window.__UAPE_SIDECAR__;
    return inMemorySidecarConfig;
  }
  return DEV_FALLBACK;
}

export function setSidecarConfig(config: SidecarConfig): void {
  inMemorySidecarConfig = config;
  window.__UAPE_SIDECAR__ = config;
}

export function clearSidecarConfig(): void {
  inMemorySidecarConfig = null;
  delete window.__UAPE_SIDECAR__;
}

class SidecarError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "SidecarError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const { baseUrl, token } = getSidecarConfig();
  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${token}`);
  if (init?.body) headers.set("Content-Type", "application/json");
  const resp = await fetch(`${baseUrl}${path}`, { ...init, headers });
  if (!resp.ok) {
    let detail = `${resp.status}`;
    try {
      const body = (await resp.json()) as { detail?: string };
      if (body?.detail) detail = body.detail;
    } catch {
      /* keep status text */
    }
    throw new SidecarError(resp.status, detail);
  }
  return (await resp.json()) as T;
}

// ---------------------------------------------------------------------------
// Engine-shaped types (mirror uape_layout/studio/state.py — subset the UI uses)
// ---------------------------------------------------------------------------

export interface Length {
  value: number;
  unit: string;
}

export interface PageState {
  media: string;
  trim: { width: Length; height: Length };
  orientation: string;
  margin: {
    top: Length;
    bottom: Length;
    inside: Length;
    outside: Length;
    gutter: Length;
    sides_locked: boolean;
  };
  bleed: { top: Length; bottom: Length; inside: Length; outside: Length };
  bleed_preset: string;
  columns: number;
  facing: boolean;
  numbering: { format: string; start: number };
  unit_display: string;
}

export interface CandidateRow {
  id: string;
  source: string;
  anchor_text: string;
  href: string;
  state: "candidate" | "accepted" | "rejected";
  order: number;
  funnel_stage?: string;
  platform?: string;
  classification?: Record<string, unknown>;
  utm?: Record<string, string | null>;
  icon?: string;
  label?: string;
}

export interface ValidationEntry {
  file: string;
  reason: string;
  block?: string | null;
}

export interface ImportReport {
  status: "clean" | "degraded";
  files_processed: number;
  links_extracted: number;
  figures_detected: number;
  checks_run: Record<string, number>;
  files: Array<Record<string, unknown>>;
  errors: ValidationEntry[];
  warnings: ValidationEntry[];
  rejections: ValidationEntry[];
}

export interface SeoSection {
  enabled: boolean;
  title?: string | null;
  description?: string | null;
  keywords: string[];
  canonical_url?: string | null;
  lang: string;
  author?: string | null;
  publisher?: string | null;
  robots: { index: boolean; follow: boolean };
}

export interface HeaderFooterSegmentState {
  id: string;
  text: string;
  align: "left" | "center" | "right";
  link?: { href?: string; target?: string };
}

export interface HeaderFooterBandState {
  enabled: boolean;
  segments: HeaderFooterSegmentState[];
}

export interface StudioState {
  schema_version: string;
  doc_meta: { title: string; subtitle?: string | null; author?: string | null };
  page: PageState;
  typography?: {
    font: { family: string; size: Length; weight?: string; style?: string };
    line_spacing: number;
    lang: string;
    font_stack?: string[];
  };
  arrange?: {
    toc: { depth: number; placement: string; label: string; visible: boolean };
    nav: { enabled: boolean; placement: string };
  };
  header?: HeaderFooterBandState;
  footer?: HeaderFooterBandState;
  seo: SeoSection;
  marketing: { candidates: CandidateRow[] };
  community: { candidates: CandidateRow[] };
  import: {
    kind: string;
    sources: Array<Record<string, unknown>>;
    validation: { status: string; errors: ValidationEntry[]; warnings: ValidationEntry[] };
  };
  publish: { export_format: string; targets: Array<Record<string, unknown>> };
  audit: { sequence: number };
}

export interface ControlResponse {
  audit_sequence: number;
  last_change: Record<string, unknown> | null;
}

export interface RenderedPreview {
  media_type: string;
  pdf_base64: string;
  sha256: string;
}

export interface ExportReceipt {
  export_format: string;
  artifact: string;
  artifact_sha256: string;
  idempotency_key: string;
  boxes: {
    mediabox_mm: [number, number];
    trimbox_mm: [number, number];
    bleedbox_mm: [number, number];
  };
  state: string;
}

// ---------------------------------------------------------------------------
// Endpoints (one method per sidecar route)
// ---------------------------------------------------------------------------

export const api = {
  health: () => request<{ status: string }>("/health"),

  getState: () => request<StudioState>("/state"),

  /** INV-017/020: the ONLY write gate — every mutation funnels through here. */
  setControl: (tab: string, control: string, path: string, value: unknown) =>
    request<ControlResponse>("/control", {
      method: "POST",
      body: JSON.stringify({ tab, control, path, value }),
    }),

  /** INV-021: section reset with audited reason. */
  resetSection: (tab: string, section: string, reason = "operator_reset") =>
    request<ControlResponse>("/reset", {
      method: "POST",
      body: JSON.stringify({ tab, section, reason }),
    }),

  sanitize: (name: string, text: string) =>
    request<{ file: string; entries: ValidationEntry[] }>("/import/sanitize", {
      method: "POST",
      body: JSON.stringify({ name, text }),
    }),

  stageFolder: (directory: string) =>
    request<{ staged: number; sources: Array<Record<string, unknown>> }>("/import/stage-folder", {
      method: "POST",
      body: JSON.stringify({ directory }),
    }),

  runImport: () => request<ImportReport>("/import/run", { method: "POST" }),

  renderPreview: (pdfa = false) =>
    request<RenderedPreview>("/render/preview", {
      method: "POST",
      body: JSON.stringify({ pdfa }),
    }),

  exportPdf: (filename: string, pdfa = false) =>
    request<ExportReceipt>("/export/pdf", {
      method: "POST",
      body: JSON.stringify({ filename, pdfa }),
    }),
};

/** Decode a base64 sidecar PDF into bytes for PDF.js. */
export function base64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}
