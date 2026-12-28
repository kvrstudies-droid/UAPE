# UAPE Studio — desktop shell (Track B)

React 19 + TypeScript + `shadcn/ui` (Radix) + Tailwind v4 + PDF.js preview +
CodeMirror Tier-2 editor, wrapped by **Tauri v2**, against a thin Python
sidecar (`src/uape_layout/sidecar_server.py`) that wraps the EXISTING engine
(`OperatorStateAdapter`, `run_import`, `emit_typst_source`, `compile_typst_pdf`).
No business logic is re-implemented in TS or Rust.

```
src/
├── components/ui/    shadcn/ui primitives (Radix + Tailwind v4)
├── components/       Sidebar · PreviewPane (PDF.js, zoom 50–200 %, thumbnails) · CodeMirrorEditor
├── features/         6 workspace views: PageSetup · ImportAndFix · LinksNavigation ·
│                     HeaderFooter · SeoMetadata · ExportQa
├── lib/api.ts        typed sidecar client (bearer token injected per launch — never bundled)
└── App.tsx           shell: 6-section sidebar + persistent PDF.js preview split-pane
src-tauri/
├── tauri.conf.json   externalBin: binaries/uape-sidecar · strict CSP · capabilities
├── capabilities/     least-privilege (dialog:open, shell sidecar spawn/stdin/kill)
└── src/main.rs       sidecar lifecycle: spawn → parse `ready` stdout line → emit
                      `sidecar-ready` IPC → stdin `shutdown` heartbeat on window close
```

## Verify (gates)

```bash
# 1. Frontend typecheck & production bundle  (pnpm may be substituted with npm)
npm run typecheck && npm run build
# 2. Rust/Tauri check                        (needs a Rust toolchain + WebKit/GTK dev headers)
cd src-tauri && cargo check
# 3. Python sidecar + existing UAPE studio gates
PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_sidecar_server.py \
  tests/test_studio_app.py tests/test_studio_import_pipeline.py -q
```

## Run (dev)

```bash
PYTHONPATH=src:. .venv/bin/python -m uape_layout.sidecar_server   # sidecar (loopback only)
npm run dev                                                       # Vite dev server
# full desktop: npm install -g @tauri-apps/cli && npm run tauri dev
```

The webview receives `{"event":"ready","port":...,"token":...}` from the Rust
core via the `sidecar-ready` event and stores it in `window.__UAPE_SIDECAR__`;
every HTTP call carries `Authorization: Bearer <token>` (INV-017/020 stay the
single write gate through `POST /control`).
