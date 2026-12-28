# Builder Instructions — UAPE Studio MVP 01 Hardening & React + Tauri v2 Desktop (z.ai · GLM 5.3 Flash - Max)

**Role:** Autonomous Implementation Builder (`z.ai` / `GLM 5.3 Flash - Max`)  
**Source of Truth:**
- Audit: [`docs/audits/2026-12-26-studio-mvp01-ui-architecture-audit.md`](2026-12-26-studio-mvp01-ui-architecture-audit.md)
- Repo Governance & Gates: [`AGENTS.md`](../../AGENTS.md)
- Wrapping Protocol: [`docs/uape-universal-content-wrapping-protocol.md`](../uape-universal-content-wrapping-protocol.md)

---

## 0. Non-Negotiable Rules (Read Before Editing)

1. **Truth over assumption:** Read every target file before editing. Never guess function signatures, state paths, or CLI flags.
2. **Branch safety:** Never commit or push directly to `main`. Work on a dedicated feature branch.
3. **Preserve core engine invariants:**
   - **CWC v1.0.0:** Do not relax `ALLOWED_FRONT_MATTER_KEYS`, `131,072`-byte cap, LF-only, or Unicode NFC checks.
   - **FA-1.0.0:** Keep `ignore_system_fonts=True` at every `typst.Compiler` entry point.
   - **LCC-1.0.0 / VCC-1.0.0:** Keep default `a4` renders and `tests/baselines/*` byte-identical.
   - **Studio State Gate (`INV-017`/`INV-020`):** Every UI mutation MUST go through `OperatorStateAdapter.set_control` (`StudioUI.write`). Never mutate `StudioState` in place.
   - **Link Governance (`INV-007`/`INV-025`):** Never auto-accept extracted links; only operator-accepted links may populate navigation tabs or header/footer pickers.
4. **Keep changes scoped:** Execute **Track A** completely and pass all tests before starting **Track B**. Do not rewrite `src/uape_layout/` core parsers, `master.typ` A4 defaults, or `vision_critic.py`.

---

## Track A: Harden NiceGUI MVP 01 (`studio_app.py`)

Fix every verified defect from the audit in small, tested commits:

### A1. Tab 1 (`tab_page_setup`) — Preset Atomicity & Full-Doc Geometry
- **File:** `studio_app.py` (`apply_media_preset`, lines `402-418`)
- **Action:**
  1. Batch or add an atomic preset helper in `OperatorStateAdapter` (or `StudioUI`) so switching `page.media` does not trigger 8 redundant UI rebuilds, and switching away from `"mobile"` back to `"a4"` restores standard A4 margins (`2.5cm` / `2.0cm`) and `11pt` font size.
  2. Respect `page.orientation == "landscape"` when writing `page.trim.{width,height}`.
  3. In `render_studio_document_pdf` (`studio_app.py:1687`), pass custom margins/trim when `state.page.media == "custom"` (or clearly badge Tab 1 controls that apply to `master.typ` vs. metadata preview).

### A2. Tab 2 (`tab_import`) — Cache Busting, Cleanup & Asset Staging
- **Files:** `studio_app.py` (`sources_key` at `1124-1127`, `delete_source` at `655`, `stage_uploaded_source` at `1442`)
- **Action:**
  1. Include file `st_mtime_ns` and `st_size` (or SHA-256) for `path`-backed sources in `sources_key` (`studio_app.py:1124-1127`) so Tier 1/Tier 2 edits always bust the Tab 9 `preview.pdf` cache.
  2. On `delete_source`, clean up the staged file (and `.orig` backup if present) inside `IMPORT_DIR` when no other source references it.
  3. Allow queuing image assets (`.svg`, `.png`, `.jpg`) into `assets/` alongside `.md` files so relative paths like `assets/bench_setup.svg` resolve in `Typst` root during `render_studio_document_pdf`.

### A3. Tabs 3, 6, 7 — Remove Duplicate Candidate Triage & Add Manual Link Entry
- **File:** `studio_app.py` (`tab_arrange` at `780-790`, `tab_link_candidates` at `942-1002`)
- **Action:**
  1. In Tab 3 (`tab_arrange`), replace the duplicate Accept/Reject/Up/Down candidate rows with a read-only summary + jump buttons to Tab 6 (`6 Marketing`) and Tab 7 (`7 Community`), keeping `Add from accepted links` and navigation button editing in Tab 3.
  2. In Tabs 6 & 7, add a bounded `"Add link manually"` form (`href`, `label`, `funnel_stage`/`platform`) validated by `ALLOWED_SCHEMES` (`http`, `https`, `mailto`, `tel`) and saved as a `candidate` (never auto-accepted).

### A4. Tab 8 (`tab_seo`) — Responsive Grid, Keyword Delete & Scope Badges
- **File:** `studio_app.py` (`tab_seo` at `1007-1097`)
- **Action:**
  1. Replace the fixed `4 × w-96` horizontal `ui.row()` (`studio_app.py:1008`) with a responsive CSS grid (`grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6 w-full`) to eliminate horizontal overflow on 1366px/1440px screens.
  2. Add a `"Remove"` button next to each `seo.keywords.{i}` input (`studio_app.py:1025-1028`).
  3. Label Sections A–C as **HTML Export** and Section D (`doc_meta.*`) as **PDF + HTML**.

### A5. Tabs 9 & 10 (`tab_preview`, `tab_publish`) — Remove/Wire Dead Controls & Fix `qa_report` Leak
- **File:** `studio_app.py` (`tab_preview` at `1161-1163`, `tab_publish` at `1283,1361,1403`)
- **Action:**
  1. Either wire `zoom` to `#zoom=<pct>` on the PDF `<iframe>` and remove the dead `view` selector, OR remove both unwired controls until PDF.js lands in Track B.
  2. In `tab_publish` (`studio_app.py:1361`), change the receipt check to `if qa_report is not None and qa_report_file is not None and qa_report_file.is_file():` so metadata-only exports never attach a stale `qa_report.json` from a prior run.
  3. Hide or clearly mark `retry_btn` until backend publication targets exist, and add an `"Open export folder"` / download action on export completion.

### Track A Verification Gate
Run and require **0 failures** before touching Track B:
```bash
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m uape_layout.font_assurance check
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m uape_layout.layout_composition check
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest \
  tests/test_studio_app.py tests/test_studio_import_pipeline.py \
  tests/test_studio_full_render.py tests/test_mobile_preset.py \
  tests/test_cli_stream.py tests/test_resources_frozen.py -q
```

---

## Track B: React + `shadcn/ui` + Tauri v2 Desktop Shell

Build the next-generation desktop UI under `apps/desktop/` without breaking `studio_app.py` or `uape_layout.cli`.

### B1. Project Structure
```text
apps/desktop/
├── package.json              # React 19 + TypeScript + Vite + Tailwind v4 + pdfjs-dist + @uiw/react-codemirror
├── components.json           # shadcn/ui config (Radix/Base UI + Tailwind v4 + Lucide icons)
├── src/
│   ├── components/ui/        # Generated via `npx shadcn@latest add ...` (do not hand-roll primitives)
│   ├── lib/api.ts            # Typed IPC / sidecar HTTP client
│   ├── features/             # 1-to-1 workspace views (PageSetup, ImportAndFix, Links, SeoMetadata, Preview, Export)
│   └── App.tsx               # Shell layout (sidebar nav + persistent PDF.js preview split-pane)
└── src-tauri/
    ├── tauri.conf.json       # externalBin: ["binaries/uape-sidecar"], strict CSP, capabilities
    ├── capabilities/         # Least-privilege permissions (dialog:open, shell:sidecar only)
    └── src/main.rs           # Sidecar lifecycle (spawn + stdin shutdown heartbeat), path canonicalization
```

### B2. Python Sidecar Contract (Do Not Re-Implement Business Logic in TS or Rust)
- Expose a thin local FastAPI/uvicorn sidecar entry point (`src/uape_layout/sidecar_server.py`, bound strictly to `127.0.0.1:<ephemeral_port>` with a per-launch bearer token passed via `stdin` to Rust Core and injected into Tauri IPC, never hardcoded in JS).
- Sidecar endpoints wrap **existing** Python modules:
  - `GET /state`, `POST /control` → `OperatorStateAdapter.set_control`
  - `POST /import/sanitize` → `apply_tier1_repairs`
  - `POST /import/run` → `OperatorStateAdapter.run_import`
  - `POST /render/preview`, `POST /export/pdf` → `uape_layout.pipeline` + `render_studio_document_pdf`
- **Process cleanup:** Sidecar reads a `stdin` EOF/shutdown command from Rust Core so closing the Tauri window cleanly terminates the PyInstaller child process tree on Windows (never rely solely on `process.kill()` on a bootloader PID).

### B3. Frontend Requirements (`shadcn/ui`)
1. **Navigation:** Replace 10 flat tabs with a 6-section sidebar (`Page & Typography`, `Import & Tier-1/2 Fix`, `Links & Navigation`, `Header & Footer`, `SEO & Metadata`, `Export & QA`) + a **persistent right-hand PDF.js preview pane** with working zoom (`50%–200%`), page navigation, and thumbnail strip.
2. **Tier 2 Editor:** Use CodeMirror with Markdown syntax + inline line/column diagnostic markers mapped from `run_import()` and `CWC` errors.
3. **Asset Folder Import:** Use Tauri's native directory/multi-file dialog so `.md` files and their `assets/` subfolder are staged together.
4. **Accessibility:** Use `shadcn/ui` (`Dialog`, `Tabs`, `Select`, `Switch`, `Alert`, `Badge`, `Button`, `Card`, `ResizablePanel`) with keyboard navigation and `aria-live` validation regions.

### Track B Verification Gate
```bash
# 1. Frontend typecheck & production bundle
cd apps/desktop && pnpm tsc --noEmit && pnpm build
# 2. Rust/Tauri check
cd apps/desktop/src-tauri && cargo check
# 3. Python sidecar + existing UAPE gates
PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_cli_stream.py tests/test_studio_full_render.py -q
```

---

## Output & Reporting Contract (Required on Every Turn)
- Open every status report with one word: `READY`, `UNVERIFIED`, `BLOCKED`, or `HOTFIX`.
- Cite exact `file:line` paths and exact commands/counts observed (never summarize unrun checks as passed).
- Close every report with:  
  `Skipped / not checked: <items or none> · Residual risk: <known remaining risk or none>`
