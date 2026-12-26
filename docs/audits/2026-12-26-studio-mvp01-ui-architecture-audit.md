# UAPE Operator Studio (MVP 01) Frontend Audit and Desktop Architecture Guide

This document audits all 10 frontend tabs of UAPE Operator Studio (MVP 01) in [`studio_app.py`](../../studio_app.py), evaluates whether the interface meets industry design standards, and compares pairing [`shadcn/ui`](https://github.com/shadcn-ui/ui) with NiceGUI against migrating to a React + Tauri desktop architecture.

Every finding in this audit is grounded in direct inspection of [`studio_app.py`](../../studio_app.py) and `src/uape_layout/studio/*` as of commit `b43cba7`.

---

## Executive summary

UAPE Operator Studio (MVP 01) implements strong backend-grade state discipline—a single audited write gate (`OperatorStateAdapter.set_control`), draft/commit rollback, fail-closed field validation, atomic file writes, and `/health` and `/ready` probes. However, the **frontend user experience does not yet meet commercial SaaS or desktop publishing standards** due to dead UI controls, duplicated candidate workflows across tabs, horizontal overflow on wide forms, and a disconnect between Page Setup geometry and full-document PDF rendering.

- **Pairing `shadcn/ui` with NiceGUI:** Not natively possible. `shadcn/ui` distributes React TSX components built on Radix UI / Base UI and Tailwind CSS, whereas NiceGUI 4.2.0 renders Vue 3 + Quasar components from Python.
- **Recommended path forward:** Keep NiceGUI for internal operator MVP 01 workflows (with targeted fixes for the gaps listed below), and target **React + TypeScript + `shadcn/ui` + Tauri v2** (with Python `uape-render` / FastAPI as a Tauri sidecar) for the commercial desktop product.

---

## Part 1: Tab-by-tab frontend audit (MVP 01)

### Summary matrix

| Tab | Primary responsibility | Status | Key gaps, leaks, or contradictions |
| :--- | :--- | :--- | :--- |
| **1 Page Setup** | Trim, margins, bleed, fonts, template | **Needs refinement** | 8-write `mobile` burst; `custom` geometry ignored by full-doc render (`studio_app.py:409,1687`) |
| **2 Import** | File staging, Tier 1/2 fixes, AST/CWC checks | **Needs refinement** | Stale `preview.pdf` cache on disk edit; `.orig` / deleted-file disk leak; no asset folder staging (`studio_app.py:636,1124`) |
| **3 Arrange** | TOC, nav buttons, duplicate/link triage | **Contradicts Tabs 6/7** | Duplicates Accept/Reject/Reorder controls owned by Tabs 6 & 7 (`studio_app.py:780-790`) |
| **4 Header** | Header segments and SVG strip preview | **Needs refinement** | Styling not applied to full-doc `master.typ`; dense horizontal rows (`studio_app.py:894-911`) |
| **5 Footer** | Footer segments and SVG strip preview | **Needs refinement** | Same as Tab 4 (shared builder `tab_header_footer`) (`studio_app.py:853`) |
| **6 Marketing** | Funnel stage, UTM builder, link approval | **Needs refinement** | Overlaps Tab 3; no manual "Add link" action when no files are imported (`studio_app.py:942-1002`) |
| **7 Community** | Platform tags, icons, link approval | **Needs refinement** | Overlaps Tab 3; no manual "Add link" action (`studio_app.py:942-1002`) |
| **8 SEO & Metadata** | Search, OG/Twitter, JSON-LD, doc meta | **Layout & UX defects** | 4-column overflow (`4 × w-96`); keywords cannot be deleted; HTML-only fields mixed with PDF meta (`studio_app.py:1008,1025`) |
| **9 Preview** | Read-only live PDF & diagram preview | **Broken controls** | `view` and `zoom` controls are dead/unwired; `sources_key` misses file mtime/hash (`studio_app.py:1124,1161-1163`) |
| **10 Publish** | Local export, QA receipt, target toggles | **Incomplete UI** | No "Add target" UI; `retry_btn` permanently disabled; stale `qa_report.json` leak on metadata fallback (`studio_app.py:1283,1361,1403`) |

---

### Detailed tab findings

#### Tab 1: Page Setup (`tab_page_setup`, `studio_app.py:423-550`)

- **What works well:** Enforces 1:1 `OperatorStateAdapter.set_control` writes, WCAG 2.4.7 `FOCUS_CSS` (`studio_app.py:1923-1933`), `role="alert" aria-live="assertive"` validation feedback (`studio_app.py:266`), live SVG trim/bleed/margin diagram (`page_diagram_svg`), and template layer SHA-256 tracking (`_sync_template_version`).
- **Gaps and contradictions:**
  - **Audit & refresh storm on `mobile` preset (`studio_app.py:409-418`):** `apply_media_preset("mobile")` executes 8 sequential `self.write(...)` calls, triggering 8 state saves and 8 full `refresh_hooks` passes. Switching back to `"a4"` resets `trim` but leaves `mobile` margins (`8mm`/`7mm`) and `9.5pt` font size active.
  - **Landscape trim mismatch:** `apply_media_preset` writes portrait dimensions even when `page.orientation == "landscape"`.
  - **Geometry disconnect on full-document export (`studio_app.py:1687`):** `render_studio_document_pdf` passes only `page_preset` (`a4`, `a5`, `letter`, `legal`, `mobile`) to `master.typ`. Custom trim, margins, columns, bleed, and typography settings in Tab 1 affect only the metadata-only fallback (`emit_typst_source`), not imported `.md`/`.docx`/`.csv`/`.xlsx` books.
  - **Scroll fatigue:** 18+ stacked fields sit above the diagram without collapsible sections or a split-pane layout.

#### Tab 2: Import (`tab_import`, `studio_app.py:554-756`)

- **What works well:** Bounded upload streaming (`read_upload_bounded`, `studio_app.py:1431`), atomic temp-file staging (`stage_uploaded_source`, `studio_app.py:1442`), Tier 1 lossless sanitization (`sanitize_source_text`), Tier 2 in-place `"Fix"` dialog (`studio_app.py:599-653`), and collision/duplicate/AST-guard reporting.
- **Gaps and leaks:**
  - **Relative image asset gap:** Uploading a Markdown file referencing `![alt](assets/bench_setup.svg)` stages only the `.md` file. There is no asset-folder or multi-file relative-path staging, so Typst compilation fails the image check (`Image asset does not exist in the Typst root`).
  - **Cache staleness leak (`studio_app.py:1124-1127`):** When Tier 1 or Tier 2 writes updated text to an existing `path` on disk (`studio_app.py:636`), `sources_key` in Tab 9 still sees the same `(name, path, content, data_b64)` tuple and can serve a stale `preview.pdf`.
  - **Orphaned disk files:** Deleting a source (`delete_source`, `studio_app.py:655`) removes the entry from `state.import_.sources` but leaves the staged file and any `.orig` backup in `.cache/studio-imports/` permanently.

#### Tab 3: Arrange (`tab_arrange`, `studio_app.py:760-848`)

- **What works well:** Enforces `INV-007` (only operator-accepted links can populate navigation buttons) and logs duplicate resolutions.
- **Contradictions and unwanteds:**
  - **Cross-tab duplication:** Tab 3 renders `Accept`, `Reject`, `Up`, and `Down` buttons for all `marketing.candidates` and `community.candidates` (`studio_app.py:780-790`), duplicating the exact controls in Tabs 6 and 7. Operators have two competing places to triage the same state list.

#### Tabs 4 and 5: Header and Footer (`tab_header_footer`, `studio_app.py:853-933`)

- **What works well:** Live SVG strip preview (`preview_strip_svg`), `INV-025` accepted-link picker (`studio_app.py:914`), and boundary-safe segment reordering.
- **Gaps:**
  - **Full-document disconnect:** Header/footer segment styling (`background.color`, `border`, `ascent`/`descent`, `segments`) is rendered in `emit_typst_source` (metadata stub) and the SVG strip, not in `master.typ` when building imported `.md`/`.docx` books.
  - **Dense form rows:** Each segment card packs 12+ controls into horizontal `ui.row()` blocks that wrap awkwardly on standard laptop viewports.

#### Tabs 6 and 7: Marketing and Community (`tab_link_candidates`, `studio_app.py:942-1002`)

- **What works well:** Editorial warning when more than one `lead` link is accepted (`studio_app.py:955-957`), live UTM URL builder (`build_utm_url`), and zero auto-publish guarantee.
- **Gaps:**
  - **No manual link entry:** If an operator has not imported a file containing links, Tabs 6 and 7 offer only a `"Go to 2 Import"` button with no way to add a campaign or community link manually.

#### Tab 8: SEO and Metadata (`tab_seo`, `studio_app.py:1007-1097`)

- **What works well:** Live SERP and Social Card previews, JSON-LD and Document Metadata previews, and `validate(self.state)` authoring-time checks.
- **Gaps and defects:**
  - **Horizontal overflow (`studio_app.py:1008`):** Renders four `w-96` (`384px`) columns side by side (`> 1536px` plus gaps), forcing horizontal scrolling on 1366px and 1440px screens.
  - **Unremovable keywords (`studio_app.py:1025-1028`):** `"Add keyword"` appends items to `seo.keywords`, but no button or control exists to remove a keyword.
  - **HTML vs. PDF scope ambiguity:** Search, OG, Twitter, and JSON-LD fields apply only to HTML export (`build_html_export`), whereas `doc_meta.*` applies to PDF export, but Tab 8 presents them without a clear output-target indicator.

#### Tab 9: Preview (`tab_preview`, `studio_app.py:1102-1265`)

- **What works well:** Honest `COMPILING` / `DEGRADED` / `READY` banner (`preview_status_banner`), atomic PDF writes (`_write_pdf_atomic`), generation counter (`compile_state["gen"]`) preventing out-of-order overwrites, and `compile_error` mapping.
- **Broken and unwired controls:**
  - **Dead `view` and `zoom` widgets (`studio_app.py:1161-1163`):** `view` (`thumbnails`, `single`, `continuous`) and `zoom` (`0.5`–`2.0`) are rendered in the UI with `(preview-only)` labels, but neither variable is read or wired to any callback or `<iframe>` URL parameter.
  - **Browser-dependent `<iframe>` PDF rendering (`studio_app.py:1233`):** Relies on the host browser's built-in PDF plugin; embedded WebViews without a PDF viewer prompt a file download instead of rendering inline.

#### Tab 10: Publish (`tab_publish`, `studio_app.py:1269-1405`)

- **What works well:** Path-traversal-safe `resolve_export_target`, SHA-256 + idempotency-key evidence receipts (`evidence-*.json`), and `qa_report.json` integration with degraded QA notifications.
- **Gaps and leaks:**
  - **Dead UI surfaces (`studio_app.py:1286-1290, 1400-1404`):** `Targets` renders existing targets but provides no `"Add target"` action, and `retry_btn` is permanently disabled.
  - **Stale `qa_report.json` leak (`studio_app.py:1361`):** `if qa_report_file is not None and qa_report_file.is_file():` checks disk presence without verifying `qa_report is not None`. If an earlier imported-content export wrote `qa_report.json` to `EXPORT_DIR`, a subsequent metadata-only export in the same directory attaches the old `qa_report.json` path alongside `qa_passed: null`.
  - **No download or open-folder action:** Desktop and browser operators must manually browse to `EXPORT_DIR` on disk to open the exported PDF.

---

## Part 2: Industry-standard design and qualifying assessment

### Overall verdict

UAPE Operator Studio (MVP 01) qualifies as an **internal engineering and operations workbench (MVP-grade)**, not yet a **commercial publishing desktop application**.

| Dimension | Assessment | Evidence |
| :--- | :--- | :--- |
| **Data & state integrity** | **Meets industry bar** | Single write gate (`INV-017`/`INV-020`), draft/commit rollback, audit sequence, idempotency keys, atomic file writes |
| **Accessibility baseline** | **Partial** | Custom `FOCUS_CSS` (`studio_app.py:1923`) and `aria-live="assertive"` errors (`studio_app.py:266`), but raw HTML `<pre>`/`<iframe>` and 4-column overflow break responsive ergonomics |
| **Information architecture** | **Below bar** | 10 flat tabs with duplicated link controls (Tabs 3, 6, 7) and mixed HTML/PDF metadata (Tab 8) |
| **Interactive polish** | **Below bar** | Dead controls (`view`, `zoom`, `retry_btn`), full-panel `.clear()` redraws on state writes, no drag-and-drop asset tree, no inline PDF.js viewer |
| **Observability & ops** | **Meets industry bar** | `/health`, `/ready`, structured JSON logs (`log_event`), `AUTHN_NOTICE` on non-loopback binds (`studio_app.py:1744-1821`) |

---

## Part 3: Pairing `shadcn/ui` with NiceGUI

### Architectural reality

You **cannot natively pair [`shadcn/ui`](https://github.com/shadcn-ui/ui) components with NiceGUI**:

- **`shadcn/ui` is not a CSS theme or component package.** It is a CLI-driven source-code distribution system of **React TSX** components built on **React 19**, **Tailwind CSS v4**, and headless **Radix UI / Base UI / React Aria** accessibility primitives.
- **NiceGUI 4.2.0 is a Python-driven Vue 3 + Quasar framework.** Every `ui.*` widget in `studio_app.py` compiles down to a Quasar/Vue component over a Socket.IO/FastAPI bridge (`FOCUS_CSS` in `studio_app.py:1924` explicitly targets `.q-field--focused`, which is Quasar's DOM class).

### Options if you stay on NiceGUI

| Approach | How it works | Tradeoffs |
| :--- | :--- | :--- |
| **1. Design-token alignment (Pragmatic)** | Apply `shadcn/ui`'s OKLCH/neutral color palette, border radii, and Tailwind spacing tokens to Quasar overrides (`ui.add_css`) | Zero React build chain; improves visual polish, but still bound by Quasar DOM, accessibility quirks, and Python `.clear()` redraws |
| **2. Embedded React islands (Not recommended)** | Compile `shadcn/ui` widgets into Web Components or `<iframe>` islands mounted inside NiceGUI | Splits state between Python/Vue and React, doubles asset bundle size, and complicates keyboard focus and dialog stacking |

---

## Part 4: React + `shadcn/ui` frontend with Tauri v2

For a commercial-grade Windows/macOS/Linux desktop application, migrating the frontend to **React + TypeScript + `shadcn/ui`** inside **Tauri v2** aligns cleanly with UAPE's existing Python engine.

### Recommended target architecture

```text
+---------------------------------------------------------------+
|  Tauri v2 Native Shell (Rust Core)                            |
|  - Window lifecycle, native file/folder dialogs, CSP          |
|  - Sidecar manager (spawns/stops Python UAPE engine)          |
|  - Typed IPC commands + streaming progress Channel            |
+-------------------------------+-------------------------------+
                                | IPC / Localhost HTTP
          +---------------------+---------------------+
          v                                           v
+-----------------------------+   +-----------------------------+
| React + TypeScript Frontend |   | Python UAPE Sidecar         |
| - OS WebView (WebView2)     |   | - PyInstaller bundle        |
| - shadcn/ui (Radix/Base UI) |   | - uape_layout.pipeline      |
| - PDF.js inline canvas      |   | - content_wrapping / QA     |
| - CodeMirror Tier-2 editor  |   | - Typst 0.15 compiler       |
+-----------------------------+   +-----------------------------+
```

### Why React + `shadcn/ui` + Tauri v2 solves MVP 01's bottlenecks

1. **Eliminates dead controls and redraw flicker:** React local state + virtualized lists replace NiceGUI's server-side `container.clear()` rebuilds, enabling responsive `view`/`zoom` PDF.js rendering and a real CodeMirror/Monaco Tier-2 Markdown editor with inline line/column error markers.
2. **True `shadcn/ui` accessibility and design quality:** Radix UI / Base UI primitives provide WAI-ARIA dialogs, tabs, comboboxes, focus trapping, and keyboard navigation out of the box, paired with Tailwind CSS v4.
3. **Native OS integration via Rust Core:** Tauri v2's `dialog` plugin lets operators select an entire **content + `assets/` folder** cleanly (solving the relative-image gap in Tab 2) and open exported PDFs directly in the OS viewer or Explorer.
4. **Smaller desktop footprint than Electron:** Tauri v2 uses the OS WebView (Microsoft Edge WebView2 on Windows) rather than bundling Chromium, keeping the installer size dominated only by the Python/Typst sidecar.

### Migration risks and mitigations

| Risk | Mitigation |
| :--- | :--- |
| **Sidecar zombie processes on Windows** | Use Tauri v2 `shell().sidecar()` with `stdin` shutdown heartbeats from Rust Core rather than `process.kill()` on a PyInstaller bootloader PID. |
| **State-machine parity (`INV-017`/`INV-020`)** | Keep `OperatorStateAdapter`, `StudioState`, and `uape_layout.pipeline` in the Python sidecar as the single authoritative state and validation gate; expose typed JSON endpoints to React. |
| **Polyglot CI complexity (Rust + Node + Python)** | Keep `uape-render` CLI (`uape_layout.cli`) and `uape_layout.pipeline` UI-agnostic so both NiceGUI MVP 01 and a future Tauri v2 frontend share the exact same rendering and QA core. |
