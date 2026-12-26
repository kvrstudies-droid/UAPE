# Design: UAPE `stdin`/`stdout` Mobile PDF Pipeline & MVP 01 Windows Installer

**Date:** 2026-12-26  
**Status:** Draft (pending builder check and owner approval)  
**Scope:** Project (multi-component: CLI streaming + import/mobile PDF + Windows MVP 01 packaging)

---

## 1. Intent & Why

UAPE already has a deterministic 6-stage typesetting engine (`batch_orchestrator.py`, `typst_renderer.py`, `master.typ`), a Content Wrapping Contract validator (`uape_layout.content_wrapping`), an import batch script (`scripts/build_from_import.py`), and a 10-tab NiceGUI Operator Studio (`studio_app.py`, labeled **MVP 01**).

However, two gaps prevent end-to-end operator use:
1. **No `stdin` → `stdout` streaming PDF pipeline or mobile-optimized page preset:** Operators and upstream LLM/automation pipes cannot stream content per `docs/uape-universal-content-wrapping-protocol.md` (or CWC v1.0.0 JSON) into `stdin` and receive a mobile-friendly PDF/A-2u document on `stdout`, nor select a mobile-screen preset when importing `.md`, `.docx`, `.csv`, `.xlsx`, and `.json` files.
2. **No Windows installation app for MVP 01:** `studio_app.py` only has Linux launch scripts (`scripts/bootstrap_studio.sh`, `scripts/run_studio.sh`). Windows users have no standalone `.exe` installer.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Unified `uape-render` CLI** (`src/uape_layout/cli.py`, registered in `pyproject.toml` `[project.scripts]`):
  - Reads from `stdin` (auto-detecting CWC v1.0.0 JSON envelope vs. plain wrapping-protocol Markdown, or explicit `--format md|cwc`) and/or file/directory inputs (`.md`, `.docx`, `.csv`, `.xlsx`, `.json` — all supported import formats).
  - Writes **raw PDF bytes to `stdout`** when `--output -` (default when reading from `stdin`) or to a target file path, keeping all logs/diagnostics/QA summaries on `stderr`.
  - Enforces the wrapping protocol (`uape-universal-content-wrapping-protocol.md` / CWC v1.0.0 / `IngestionContractError`), returning non-zero exit codes on rejection or QA failure without emitting partial/corrupt PDF bytes to `stdout`.
- **Full Studio MVP 01 Import & Document Rendering:**
  - Extend `src/uape_layout/studio/import_pipeline.py` to support `.md`, `.docx`, `.csv`, `.xlsx`, and `.json` (validated as CWC v1.0.0 envelopes when wrapped, or structured JSON), while keeping existing `typst`/`html` validation compatibility.
  - Wire Studio's Preview (Tab 9) and Publish/Export (Tab 10) in `studio_app.py` to render the imported document blocks through the shared UAPE Stage 1–6 pipeline (`build_archival_book` / `master.typ`) when imported sources are present, falling back to the metadata preview when no content files are imported.
- **Mobile-device supported PDF output (`mobile` page preset):**
  - Add a `mobile` preset (narrow phone-friendly dimensions `108mm × 192mm` — 9:16 portrait aspect ratio — with compact margins `8mm` top/bottom, `7mm` left/right, `9.5pt` body scale) in `master.typ`, `schema.py` / `markdown_parser.py` (`page_preset: "mobile"`), `uape-render --preset mobile`, and Studio's `page.media` / preset selector.
  - Keep existing `a4` default byte-identical when `page_preset` is unset (`None`) or `"a4"`.
  - Output remains ISO 19005-2 **PDF/A-2u** with embedded vendored fonts (`ignore_system_fonts=True`), ensuring crisp rendering on iOS/Android/desktop PDF viewers.
- **MVP 01 Windows Installation App (`UAPE-Studio-MVP01-Setup.exe`):**
  - Bundle `studio_app.py` (`UAPE-Studio.exe`, GUI `console=False`) and `uape-render` (`uape-render.exe`, console `console=True` for `stdin`/`stdout` piping) sharing a single PyInstaller `--onedir` distribution with `master.typ`, `fonts/`, `vendor_typst_packages/`, and `renderer-registry.json`.
  - Wrap the bundle in an **Inno Setup** installer (`.iss`) creating Start Menu/Desktop shortcuts, optional `PATH` registration for `uape-render.exe`, uninstaller, and a writable per-user data directory (`%LOCALAPPDATA%\UAPE-Studio`).
  - Provide a **GitHub Actions workflow** (`.github/workflows/windows-installer.yml` on `windows-latest`) that builds, smoke-tests, and uploads `UAPE-Studio-MVP01-Setup.exe` as a workflow artifact.

### Non-Goals
- Redesigning Studio's 10-tab layout or removing existing metadata/link-governance workflows.
- Compiling or executing `.exe` binaries on the Linux devbox (handled by `windows-latest` CI).
- Supporting Linux `bwrap` sandboxing on Windows (Windows uses the existing non-`bwrap` subprocess policy when `UAPE_REQUIRE_STRICT_TOOLS` is unset).
- Changing CWC v1.0.0 envelope schema or front-matter allowlist (`page_preset` is already in `ALLOWED_FRONT_MATTER_KEYS`).

### Anti-Goals
- Never emit logs, warnings, or JSON diagnostics onto `stdout` when `stdout` is carrying PDF bytes.
- Never break the existing byte-identical default `a4` render path (`tests/baselines/lcc_probe_v1.json`, `tests/baselines/vcc_probe.pdf`).
- Never silently drop or bypass CWC/ingestion/font-assurance gates.

---

## 3. Approaches Considered

### Pipeline (`stdin`/`stdout` + Import + Mobile PDF)
- **Approach A (Selected): Unified `uape-render` CLI + `mobile` preset in `master.typ` & Studio**
  - *Pros:* Single entry point for both Unix pipes (`cat doc.md | uape-render --preset mobile > out.pdf`) and folder/multi-file imports (`uape-render --import-dir import --preset mobile -o book.pdf`); exposes `mobile` preset in both CLI and Studio.
  - *Cons:* Touches `master.typ`, `pyproject.toml`, and Studio's paper/preset list (must keep default `a4` path byte-identical).
- **Approach B (Rejected): Separate `stdin`→`stdout` wrapper script only, rely on `a5`**
  - *Why rejected:* `a5` (148mm × 210mm) with 2.8cm margins is still too wide/padded for phone screens, and Studio/CLI remain fragmented.

### Windows Packaging (MVP 01)
- **Approach 1 (Selected): PyInstaller `--onedir` + Inno Setup `.exe` + `windows-latest` CI**
  - *Pros:* Self-contained one-click Windows installer; no Python installation required on user PCs; reproducible via GitHub Actions.
  - *Cons:* Requires `sys._MEIPASS` resource path resolution in `typst_renderer.py`, `font_assurance.py`, and `batch_orchestrator.py`, plus writable `%LOCALAPPDATA%` state paths in `studio_app.py`.
- **Approach 2 (Rejected): PowerShell/batch venv installer**
  - *Why rejected:* Requires Python 3.11+, C build tools (for native wheels if not prebuilt), and internet access on the end user's machine.

---

## 4. Architecture & Component Design

### 4.1 `uape-render` CLI (`src/uape_layout/cli.py`)
- **Entry point:** `uape-render = "uape_layout.cli:main"` in `pyproject.toml`.
- **Input modes:**
  1. **Stream mode (`stdin`):** Default when no `--import-dir` or positional `INPUT` files are given (or when `-` is passed). Reads UTF-8 bytes from `sys.stdin.buffer.read()`.
     - `--format auto|md|cwc` (default `auto`): if stripped text starts with `{`, validate via `uape_layout.content_wrapping.validate_text()` (exit `1` on reject, `2` on quarantine, `3` on internal error) and extract `payload["content"]`; otherwise parse directly via `parse_markdown_to_ir()`.
  2. **File / Import-dir mode:** Accepts one or more positional file paths (`.md`, `.docx`, `.csv`, `.xlsx`, `.json`) and/or `--import-dir <dir>` (processed in sorted filename order, matching `scripts/build_from_import.py`).
- **Options:**
  - `--output, -o <path|- >`: `-` writes raw PDF bytes to `sys.stdout.buffer` (default in `stdin` mode); a file path writes to disk (default `book.pdf` in `--import-dir` mode if omitted).
  - `--preset <a4|a5|letter|legal|mobile>`: overrides `page_preset` on the manifest (if not set, honors front-matter `page_preset`, falling back to `a4`).
  - `--title <str>`: document title override.
  - `--figure-policy <strict|degraded|diagnostic>`: default `strict` for `stdin` stream, configurable.
  - `--qa-report <path>`: optional path to write `qa_report.json` (when `-o -`, QA summary is logged to `stderr` only).
- **Stream hygiene:** All progress, Typst/QA warnings, and error messages go exclusively to `sys.stderr`. PDF bytes are written to `sys.stdout.buffer` only after compilation and QA/figure checks succeed.

### 4.2 Mobile Page Preset (`master.typ`, `schema.py`, `studio/registry.py`, `studio/render.py`)
- In `master.typ`:
  - Read `page_preset` from `manifest.page_preset` (default `"a4"`).
  - When `page_preset == "mobile"`: set `#set page(width: 108mm, height: 192mm, margin: (top: 8mm, bottom: 8mm, left: 7mm, right: 7mm), ...)` and `#set text(size: 9.5pt, ...)` with compact heading/table spacing so content fits comfortably on a smartphone screen.
  - When `page_preset` is `none` or `"a4"`: preserve the exact existing `#set page(paper: "a4", margin: (top: 2.5cm, bottom: 2.5cm, left: 2.8cm, right: 2.8cm), ...)` and default text size so existing `a4` outputs are **byte-identical**.
  - Support `"a5"`, `"letter"`, `"legal"` cleanly as Typst `paper` values if passed.
- In `src/uape_layout/studio/registry.py`: add `"mobile"` (`108.0 × 192.0` mm) to `PAPERS` and `PAPER_DIMS_MM`.
- **Builder-check call (Studio mobile margins & `emit_typst_source`):** In `studio_app.py`, when `page.media` is changed to `"mobile"`, update `page.trim` (`108mm × 192mm`) and also apply mobile-friendly margins (`8mm`/`7mm`) and `9.5pt` font size via `adapter.set_control` so `INV-020` audit-trail invariants remain intact; in `studio/render.py` (`emit_typst_source`), emit explicit `width:`/`height:` when `media == "mobile"` instead of `paper: "mobile"`.

### 4.3 Studio MVP 01 Full Import & Document PDF Rendering (`studio/import_pipeline.py`, `studio_app.py`)
- **Import format support:** Extend `import_pipeline.py` to accept `.docx`, `.csv`, and `.xlsx` alongside `.md`, `.typ`, `.html`, and `.json` (keeping `ALLOWED_FORMATS` backwards-compatible or updating `tests/test_studio_import_pipeline.py` accordingly). For `.json` files that look like CWC v1.0.0 envelopes (or in the document build step), validate via `uape_layout.content_wrapping.validate_file()`.
- **Shared document build path:** Extract the `collect_blocks` + `build_archival_book` + `run_prepress_qa_gate` logic from `scripts/build_from_import.py` into a reusable module (e.g. `uape_layout.pipeline`) called by both `uape-render` CLI and `studio_app.py` Tab 9 (Preview) / Tab 10 (Publish/Export).
- **Studio Preview & Export:** When `import.sources` contains content files (`.md`, `.docx`, `.csv`, `.xlsx`, `.json`), Tab 9/Tab 10 compiles the full imported document with the active Studio `page.media` / `page_preset` (including `"mobile"`) and writes the resulting PDF/A-2u + `qa_report.json` to `EXPORT_DIR`. When no content files are imported, Studio falls back to its existing metadata-only preview.

### 4.4 Frozen-App Resource & Data-Dir Resolution
- Add a helper (`uape_layout.resources.bundle_root()`) and update `resolve_master_template`, `font_assurance.FONTS_DIR`, `batch_orchestrator.vendor_typst_packages`, and `renderer_registry` to check `Path(sys._MEIPASS)` when `getattr(sys, "frozen", False)` is true.
- In `studio_app.py` (and `packaging/windows/studio_launcher.py`):
  - When running frozen or via `--data-dir` / `UAPE_DATA_DIR`, store `studio-state.json`, `.cache/studio-imports`, and `studio-exports` under a writable directory (on Windows: `%LOCALAPPDATA%\UAPE-Studio`, falling back to CWD in dev mode).
  - `studio_launcher.py` starts NiceGUI with `reload=False`, `show=True` (opens default Windows browser to the local Studio server) and clean shutdown.

### 4.5 Windows Packaging & CI (`packaging/windows/` + `.github/workflows/windows-installer.yml`)
- **Builder-check call (dual Windows executables):** Because a Windows GUI executable (`console=False`) detaches from `stdin`/`stdout`, the PyInstaller `--onedir` spec (`packaging/windows/uape_studio.spec`) builds **two executables** sharing one `--onedir` folder (`dist/UAPE-Studio/`):
  1. `UAPE-Studio.exe` (`console=False`) — launches `studio_launcher.py` (MVP 01 GUI).
  2. `uape-render.exe` (`console=True`) — launches `uape_layout.cli:main` for `stdin` → `stdout` PDF piping.
- Both share `master.typ`, `renderer-registry.json`, `fonts/`, `vendor_typst_packages/`, `licensing/`, `admission/`, `attribution/`, and hidden imports for `nicegui`, `typst`, `uharfbuzz`, `pymupdf`, `matplotlib`, `cv2`, `kiwisolver`, `shapely`, `openpyxl`, `polars`, `docx`.
- `packaging/windows/uape_studio.iss`: Inno Setup 6 script packaging `dist/UAPE-Studio/` into `UAPE-Studio-MVP01-Setup.exe` (x64, Start Menu + optional Desktop shortcut, optional "Add `uape-render` to PATH" task, uninstaller).
- `.github/workflows/windows-installer.yml`: Runs on `windows-latest` (Python 3.11), installs `.[studio]`, runs unit smoke tests + `uape-render` `stdin`→`stdout` PDF check, runs PyInstaller, runs Inno Setup (`iscc`), and uploads `UAPE-Studio-MVP01-Setup.exe` as an artifact.

---

## 5. Constraints & Invariants
- **CWC v1.0.0 & Font Assurance (FA-1.0.0):** `ignore_system_fonts=True` at every `typst.Compiler` entry point; vendored fonts in `fonts/manifest.json` must travel with the Windows bundle.
- **LCC-1.0.0 & VCC-1.0.0:** Existing baselines (`lcc_probe_v1`, `vcc_probe.pdf`) must remain byte-identical.
- **Platform:** `bwrap` is Linux-only; Windows builds rely on `ast_guard` + non-`bwrap` subprocess execution.

---

## 6. Left to the Builder
- Exact PyInstaller hidden-import list adjustments discovered during the `windows-latest` CI run.
- Exact font size / table padding tuning for the `108mm × 192mm` `mobile` preset (must pass `typst_preflight` and `qa_gate`).
- Exact port-binding fallback in `studio_launcher.py` if port `8080` is occupied on a user's Windows machine.
