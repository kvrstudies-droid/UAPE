# UAPE Deterministic Programmatic Typesetting & Layout Engine (`uape-layout-engine`)

> **STATUS: RELEASE-READY (MVP 01, 2026-12-25).** The engine is complete and machine-gated: release gate **43 checks, OVERALL PASS** (INV-001..010 + INV-017..042-studio), full suite **688 passed / 3 skipped**, CI six-stage gate + Studio smoke green on `main`. The repository uses a hybrid `src/` package, root-level Stage 4–6 modules, and a separate `tests/` directory. The ten-tab **Operator Studio** (MVP 01) ships on top of this engine — see Section 15. External-tool and platform limitations are listed in Section 13.

---

## 1. Project Purpose

Figure-specific implementation details, the FIG-CANOV-01 incident explanation, policy matrix, and the CI/agent-triggering harness are documented in [Figure rendering safeguards](docs/rendering-safeguards.md).

The markdown ingestion contract decision (FICS partial adoption: raw-HTML and `:::`-fence fail-fast lints, math/currency conformance vectors, rejected clauses, and non-claims) is recorded in [ADR-0001](docs/ingestion-contract-decision.md).

The **automatic colour engine CE-1.0.0** (ADR-0015, `contracts/color-engine-1.0.0.md`, `src/uape_layout/color_engine.py`) is the single colour source for STEM presets, figure literals, the Tier-1 clash audit, LCC text-colour choice, card colours and optional `master.typ` theme tokens: sRGB hex interchange, OKLCH generation, CIEDE2000/WCAG audit, simulated colour-vision-deficiency safety, frozen legacy presets, and a byte-identical default render (evidence: `docs/verification/color-engine-2026-12-26/`).

External LLM content authors deliver JSON envelopes under the **Content Wrapping Contract CWC v1.0.0**: decision [ADR-0002](docs/adr-0002-content-wrapping-contract.md) · normative contract [contracts/content-wrapping-1.0.0.md](contracts/content-wrapping-1.0.0.md) · schema `contracts/content-wrapping-1.0.0.schema.json` · authoring kit [contracts/content-wrapping-authoring-kit.md](contracts/content-wrapping-authoring-kit.md) · validator `python -m uape_layout.content_wrapping validate <file>` (exit 0 accept / 1 reject / 2 quarantine / 3 could-not-evaluate).

`uape-layout-engine` is a deterministic, multi-stage document composition and archival publishing pipeline built in Python and Typst (`v0.15+`).

- **Problem Solved:** Standard LLM-to-PDF pipelines suffer from Typst/LaTeX markup injection crashes, untrusted plotting code execution, rectangular-only figure wrapping around irregular charts, single-pass pagination limits (orphan headings, multi-line widows/orphans, underfull trailing pages), and visual layout defects (text-over-ink collisions, portraits gazing off the outer trim, discordant adjacent chart palettes).
- **Solution:** Converts structured and semi-structured inputs (Markdown, Word `.docx`, Excel `.xlsx`, `.csv`) into a validated Pydantic v2 Intermediate Representation (`DocumentManifest`), renders sandboxed deterministic Matplotlib vector figures and alpha masks, extracts typographic-point (`pt`) obstacle contours and cached visual telemetry, compiles via a zero-injection Typst v0.15 master template (or a standalone HarfBuzz + Cairo single-page card renderer), and optimizes pagination and visual balance through an externalized closed-loop controller before emitting archival `PDF/A-2u` output.
- **Intended Users:** Automated publishing pipelines, technical/academic book generators, competitive-exam study material engines, and non-technical or technical project owners requiring repeatable, auditable PDF production.

---

## 2. Scope and Non-Goals

### Included Scope
- **Multi-Source Ingestion:** CommonMark + `$...$`/`$$...$$` math (`markdown-it-py`), OOXML headings, lists, merged tables (`rowspan`/`colspan`), and embedded images (`python-docx`), plus tabular `.csv` (`polars`) and `.xlsx` (`openpyxl`).
- **Sandboxed STEM Execution:** AST static allowlisting + OS containment (`bwrap` + `prlimit` on Linux, Job Objects on Windows, `ulimit` fallback on POSIX) with SHA-256 content-addressed caching and non-fatal `DiagnosticCalloutNode` degradation.
- **Contour & Visual Telemetry Extraction:** Alpha-channel contour union (`OpenCV` + `Shapely`), origin-normalized `[0, W_pad] x [0, H_pad]` hulls in typographic points (`pt`), `28x28` boolean occupancy grids, 1D X-shadow scanline interval subtraction, and cached `CIE L*a*b*` color centroids + horizontal portrait gaze (`gaze_x`).
- **Dual Composition Backends:**
  - **Stage 4A (Primary):** Zero-injection Typst v0.15 master template (`master.typ`) using `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, and `@preview/wrap-it:0.1.1`.
  - **Stage 4B (Standalone Card Engine):** Single-page fixed-canvas `uharfbuzz` + `pycairo` vector renderer (`vector_card.py`).
- **Closed-Loop Optimization & Prepress QA:** Externalized $K$-pass convergence loop (`typst.Compiler` + `query()`), `PyMuPDF` sub-paragraph line-split auditor, shortest-path Dynamic Programming (DP) chapter paginator, Tier-1 deterministic CV critics (`CIEDE2000`, recto/verso gaze parity, ink collision) + a source-aware visual critic (page-edge/container/collision/tofu/substitution/contrast audits, opaque-mask detection, source-vs-render figure fidelity, expected-caption verification) with explicit `pass`/`warn`/`fail` verdicts, fail-closed Typst warning and font-coverage preflight, dependency-free pixel/SSIM/pHash visual regression, optional schema-constrained Tier-2 VLM patch gate on full-resolution (300 DPI) source-aware packages, chapter-parallel book assembly, offline package vendoring, and `PDF/A-2u` QA gating.

### Explicit Non-Goals
- **Not a GUI / WYSIWYG Desktop Editor:** Headless batch/CLI/library execution only; no interactive visual canvas or browser UI.
- **Not a Multi-Page Pure-Python Typesetter:** Stage 4B (`vector_card.py`) is strictly scoped to single-page fixed-canvas cards; multi-page documents always route through Stage 4A (Typst).
- **No Unbounded VLM Template Editing:** Optional Tier-2 VLM critics can only emit closed-schema Pydantic patches (`ArtDirectionPatchSet`) validated by deterministic gates; they never write `.typ` code.
- **No Unattended Commercial CMYK Offset Conversion of PDF/A Files:** Stage 6 targets archival `PDF/A-2u` (`DeviceRGB` / `ICCBased` / `DeviceGray`); offset CMYK ICC conversion requires a separate print-target pass.

---

## 3. Stage Map (Stages 1–6)

All 6 architectural stages are complete in source form. There is no Stage 7.

| Stage | Deliverables | Core Responsibility | Upstream Dependency | Downstream Handoff |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 1** | `schema.py`, `markdown_parser.py`, `docx_parser.py`, `tabular_parser.py`, `test_stage1_ir.py` | Parse Markdown, `.docx`, `.csv`, and `.xlsx` into a validated closed-union Pydantic v2 `DocumentManifest`. | Raw source files (`.md`, `.docx`, `.csv`, `.xlsx`) | Emits `DocumentManifest` (`blocks: List[DocumentBlock]`). |
| **Stage 2** | `ast_guard.py`, `stem_runner.py`, `test_stage2_stem.py` | Validate `StemPlotNode.code` AST, execute Matplotlib in sandbox with SHA-256 caching, stage `.svg` + `300 DPI` `_alpha.png`, substitute `DiagnosticCalloutNode` on error. | Stage 1 `DocumentManifest` | Emits `Stage2BatchResult` (`manifest` with `svg_rel_path` + `artifacts` map with `alpha_png_path`). |
| **Stage 3** | `contour_engine.py`, `figure_telemetry.py`, `stage3_processor.py`, `test_stage3_geometry.py` | Extract origin-normalized `pt` polygons, `28x28` occupancy grids, 1D scanline intervals, tall-contour slices, and cached `CIELAB` + `gaze_x` telemetry. | Stage 2 `Stage2BatchResult` | Emits `Stage3BatchResult` (`manifest` with contour fields + `polygons_pt` + `figure_telemetry`). |
| **Stage 4** | `master.typ`, `typst_renderer.py`, `vector_card.py`, `test_stage4_render.py` | Render `Stage3BatchResult` via zero-injection Typst v0.15 (`4A`) with `<probe>` & `<p_bound>` markers, or render single-page HarfBuzz+Cairo cards (`4B`). | Stage 3 `Stage3BatchResult` | Emits `TypstCompileOutput` (`pdf_bytes`, `block_probes`, `paragraph_bounds`) and accepts `layout_state`. |
| **Stage 5** | `line_split_auditor.py`, `pagination_dp.py`, `vision_critic.py`, `convergence_engine.py`, `test_stage5_critics.py` | Run externalized $K$-pass fixed-point loop combining PyMuPDF split auditing, DP chapter pagination, contour backfill, Tier-1 CV critics, and optional Tier-2 VLM patches. | Stage 3 `Stage3BatchResult` + Stage 4 `TypstMasterRenderer` | Emits `ConvergenceResult` (`final_output`, `layout_state`, `palette_overrides`, `converged`). |
| **Stage 6** | `batch_orchestrator.py`, `qa_gate.py`, `test_stage6_batch.py` | Partition books into chapters, run parallel `TypstMasterRenderer` workers, assemble final `PDF/A-2u` book, vendor offline Typst packages, and run prepress QA checks. | Stages 1–5 | Produces final archival `.pdf` (`BookBuildResult`) and `QaGateReport`. |

---

## 4. Repository Structure

The repository root contains configuration, the Typst template, and Stage 4–6 modules. Stages 1–3 are packaged under `src/uape_layout/`; tests live under `tests/`:

```text
main-project-dir/
├── .github/workflows/ci.yml        # CI verifies all six stages, studio smoke, and the wheel install
├── .gitignore                       # Ignores environments, caches, build metadata and generated artifacts
├── pyproject.toml                   # Dependency ranges, package layout and pytest paths
├── studio_app.py                    # MVP 01 Operator Studio (NiceGUI launcher: 10 tabs)
├── scripts/bootstrap_studio.sh      # One-command offline Studio setup (venv, cairo, typst vendors, bwrap)
├── scripts/run_studio.sh            # One-command Studio launcher (opens the browser)
├── src/uape_layout/studio/          # MVP 01 state layer: state, adapter, registry, controls, i18n,
│                                     # validation, units, migration, render, metadata, checks, import
├── master.typ                       # Stage 4A Typst v0.15 template
├── typst_renderer.py                # Stage 4A compiler wrapper
├── vector_card.py                   # Stage 4B HarfBuzz + Cairo single-page renderer
├── line_split_auditor.py            # Stage 5 PyMuPDF paragraph auditor
├── pagination_dp.py                 # Stage 5 DP paginator and contour backfill
├── vision_critic.py                 # Stage 5 Tier-1 and patch-gate critics
├── convergence_engine.py            # Stage 5 closed-loop controller
├── batch_orchestrator.py            # Stage 6 chapter workers, package vendoring and book builder
├── qa_gate.py                       # Stage 6 prepress and archival QA
├── src/uape_layout/
│   ├── __init__.py
│   ├── schema.py                    # Stage 1 IR
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── markdown_parser.py       # Stage 1 Markdown
│   │   ├── docx_parser.py           # Stage 1 Word
│   │   └── tabular_parser.py        # Stage 1 CSV / Excel
│   ├── ast_guard.py                 # Stage 2 AST guard
│   ├── stem_runner.py               # Stage 2 sandbox and cache
│   ├── contour_engine.py            # Stage 3 geometry
│   ├── figure_telemetry.py          # Stage 3 telemetry
│   ├── stage3_processor.py          # Stage 3 enrichment
│   ├── typst_preflight.py           # Fail-closed Typst warnings, font coverage, package gate
│   └── visual_regression.py         # Pixel/SSIM/pHash baseline comparison
└── tests/
    ├── test_stage1_ir.py
    ├── test_stage2_stem.py
    ├── test_stage3_geometry.py
    ├── test_stage4_render.py
    ├── test_stage5_critics.py
    ├── test_stage6_batch.py
    ├── test_fig_canov_critic.py
    └── test_wheel_install.py
```

---

## 5. Entry Points

1. **Full Multi-Chapter Book / Production Pipeline (`batch_orchestrator.py`):**
   - `build_archival_book(...) -> BookBuildResult`: Primary end-to-end entry point. Partitions a `DocumentManifest` at headings (`partition_manifest_into_chapters`), executes Stages 2–5 per chapter in parallel workers, merges converged `layout_state` and `palette_overrides`, and compiles the final `PDF/A-2u` book.
   - `vendor_typst_packages(...) -> Dict[str, Path]`: Copies `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, `@preview/wrap-it:0.1.1`, and the transitive `@preview/hy-dro-gen:0.1.1` from the host Typst cache into a local folder for offline air-gapped builds. It does not download packages itself.
2. **Prepress & Archival Verification Gate (`qa_gate.py`):**
   - `run_prepress_qa_gate(pdf_path, ...) -> QaGateReport`: Audits font embedding (`emb`), `ToUnicode` CMAPs, raster colorspaces, external `veraPDF --flavour 2u` compliance, and optional pixel-level MAE against golden PNG references.
3. **Single-Chapter Closed-Loop Optimizer (`convergence_engine.py`):**
   - `run_convergent_layout(renderer, stage3_result, config, ...) -> ConvergenceResult`: Runs the externalized $K$-pass optimization loop on a single `Stage3BatchResult`.
4. **Stage-by-Stage Library Entry Points:**
   - Ingestion: `parse_markdown_to_ir`, `parse_docx_to_ir`, `parse_csv_to_ir` / `parse_xlsx_to_ir` from `uape_layout.parsers`.
   - STEM Rendering: `render_stem_blocks` (`uape_layout.stem_runner`).
   - Geometry & Telemetry: `enrich_manifest_geometry` (`uape_layout.stage3_processor`).
   - Direct Typst Compilation: `TypstMasterRenderer.render` (`typst_renderer.py` + `master.typ`).
   - Standalone Single-Page Cards: `HarfBuzzCairoCardRenderer.render_contoured_card` (`vector_card.py`).
   - Agent-triggering figure harness: `uape-figure-harness` (`uape_layout.rendering_harness`); see [Figure rendering safeguards](docs/rendering-safeguards.md).

---

## 6. Dependencies and Environment

### Language & Runtime
- **Python:** `>= 3.11` (declared in `pyproject.toml`).
- **Typst Engine:** Embedded via `typst` Python wheel (`>=0.15.2,<0.16.0`), plus Typst Universe packages `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, `@preview/wrap-it:0.1.1`, and the transitive `@preview/hy-dro-gen:0.1.1`.

### Declared Python Dependency Ranges (`pyproject.toml`)
- `pydantic>=2.9.0,<3.0.0` (IR schema validation & canonical JSON serialization)
- `markdown-it-py>=4.0.0,<5.0.0` and `mdit-py-plugins>=0.4.2,<1.0.0` (CommonMark + `dollarmath`)
- `PyYAML>=6.0.2,<7.0.0` (safe front matter and Fletcher fence parsing)
- `python-docx>=1.2.0,<2.0.0` (`.docx` parsing)
- `polars>=1.9.0,<3.0.0` and `openpyxl>=3.1.5,<4.0.0` (`.csv` and `.xlsx` parsing)
- `matplotlib>=3.9.0,<4.0.0` and `numpy>=1.26.0,<3.0.0` (deterministic SVG + 300 DPI RGBA PNG rendering)
- `opencv-python-headless>=4.10.0.84,<5.0.0` and `shapely>=2.0.5,<3.0.0` (contour extraction, buffering, scanline math)
- `typst>=0.15.2,<0.16.0` (in-memory PDF compilation & metadata querying)
- `uharfbuzz>=0.45.0,<1.0.0` and `pycairo>=1.27.0,<2.0.0` (Stage 4B vector glyph shaping & drawing)
- `pymupdf>=1.24.10,<2.0.0` (PDF line/word bounding boxes, font/image inspection, selective page rasterization)
- Dev extra: `pytest>=8.3.0,<9.0.0`

### Optional / Platform-Specific System Binaries
- **Linux Cairo Build Requirements:** `pycairo` may build from source; install Cairo development headers and `pkg-config`, plus matching Python development headers (for example `libcairo2-dev`, `pkg-config`, and `python3-dev` on Debian/Ubuntu).
- **Linux Sandbox Containment (Required if `SandboxPolicy.mode == "strict_bwrap"`):** `bwrap` (Bubblewrap) and `prlimit` (`util-linux`). On Windows/macOS or hosts without `bwrap`, use `SandboxPolicy(mode="auto")` or `sandbox_mode="auto"`.
- **Optional External Prepress CLI Tools (`qa_gate.py`):** `verapdf` (ISO 19005-2 PDF/A-2u validator) and Poppler `pdffonts` (used automatically when present on `PATH`; required only when `strict_external_tools=True`).
- **Optional Portrait Gaze Model (`figure_telemetry.py`):** `mediapipe` + local `.task` model file via `MEDIAPIPE_FACE_LANDMARKER_MODEL` (falls back offline to OpenCV's bundled Haar face/eye cascades when unset).

---

## 7. Install and Run Instructions

Repository setup and test commands assume the **working directory is the repository root** containing `pyproject.toml` and `master.typ`. The installed-wheel API can run from outside the checkout; no external template path is needed.

### 1. Create Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1

pip install --upgrade pip setuptools wheel
python -m pip install -e ".[dev]"
```
The editable install exposes `uape_layout` and the root-level Stage 4–6 modules without moving files. The dependency ranges are declared in `pyproject.toml`. The wheel bundles `master.typ` at `share/uape_layout/master.typ` and resolves it automatically; an explicit `template_path` remains an optional override. `build_archival_book` and `TypstMasterRenderer` use the bundled resource when `template_path` is omitted. The test `tests/test_wheel_install.py` builds the wheel, installs it in a clean venv, imports outside the checkout in isolated Python mode, and renders a PDF without an external template path.

### 2. Pre-Cache Typst Universe Packages (Requires One-Time Internet Access)
```bash
python -m pytest tests/test_stage4_render.py -v
python -c "from pathlib import Path; from batch_orchestrator import vendor_typst_packages; print(vendor_typst_packages(Path('./vendored_packages')))"
```
The first compilation populates the host Typst cache when the Universe endpoint is reachable. `vendor_typst_packages` then copies the three direct packages and `hy-dro-gen:0.1.1`; it returns only packages already present in the cache.

### 3. Run the Test Suite Stage-by-Stage
```bash
python -m pytest tests/test_stage1_ir.py -v
python -m pytest tests/test_stage2_stem.py -v
python -m pytest tests/test_stage3_geometry.py -v
python -m pytest tests/test_stage4_render.py -v
python -m pytest tests/test_stage5_critics.py -v
python -m pytest tests/test_stage6_batch.py -v
# Or run all stages:
python -m pytest -v
```

### 4. Example End-to-End Python Invocation
```bash
python - <<'PY'
from pathlib import Path
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import DocumentManifest
from batch_orchestrator import build_archival_book
from qa_gate import run_prepress_qa_gate

md = '# Chapter 1\n\nInline math $E = mc^2$ and body prose.\n'
manifest = DocumentManifest(doc_title='Sample Book', blocks=parse_markdown_to_ir(md))
res = build_archival_book(
    manifest=manifest,
    typst_root_dir=Path('./output/typst_root'),
    cache_dir=Path('./.cache/uape'),
    output_pdf_path=Path('./output/final_book.pdf'),
    sandbox_mode='auto',
    max_workers=1,
    archival_pdfa=True,
)
qa = run_prepress_qa_gate(res.output_pdf_path)
print('Pages:', qa.page_count, 'QA Passed:', qa.passed, 'Issues:', qa.issues)
print('veraPDF provenance:', qa.verapdf_provenance)
PY
```

---

## 8. Configuration

### Environment Variables
| Variable | Purpose | Default / Behavior |
| :--- | :--- | :--- |
| `MEDIAPIPE_FACE_LANDMARKER_MODEL` | Optional path to a local MediaPipe `face_landmarker.task` binary for `figure_telemetry.py`. | Unset -> falls back offline to OpenCV bundled Haar cascades. |
| `UAPE_REQUIRE_STRICT_TOOLS` | Set to `1` in CI to fail if Bubblewrap, `prlimit`, Poppler `pdffonts`, or veraPDF is unavailable. | Unset -> local tests may skip the real sandbox or strict QA when tools are unavailable; explicit strict QA still reports missing tools. |
| `UAPE_VERAPDF_PROVENANCE` | Overrides the provenance printed in `QaGateReport`; CI identifies its official installer and third-party hash records. | `third-party mirror, upstream checksum unverified` (the conservative local default). |
| `MPLBACKEND` / `MPLCONFIGDIR` | Set automatically inside `stem_runner.py` worker environments (`Agg` and isolated temp dir). | Managed internally by `stem_runner.py`. |
| `PYTHONHASHSEED` | Pinned to `"0"` inside `stem_runner.py` worker environments for deterministic SVG/PNG output. | Managed internally by `stem_runner.py`. |
| `OPENBLAS_NUM_THREADS` / `OMP_NUM_THREADS` / `MKL_NUM_THREADS` / `NUMEXPR_NUM_THREADS` | Pinned to `"1"` inside `stem_runner.py` so BLAS/OpenMP thread pools do not exhaust the `1 GiB` `RLIMIT_AS` virtual memory ceiling. | Managed internally by `stem_runner.py`. |

### Key Configuration Dataclasses
- `SandboxPolicy` (`stem_runner.py`): `mode` (`"strict_bwrap"` | `"auto"` | `"restricted_subprocess"`; default `"strict_bwrap"`), `cpu_seconds=5`, `wall_timeout_seconds=10`, `memory_limit_bytes=1073741824` (`1 GiB`), `max_file_bytes=26214400` (`25 MiB`), `fail_closed_to_diagnostic=True`.
- `PageGeometrySpec` (`pagination_dp.py`): Defaults match `master.typ` A4 (`595.28 x 841.89 pt`, `margin_top_pt=70.87`, `margin_bottom_pt=70.87`, `margin_left_pt=79.37`, `margin_right_pt=79.37`, printable body `436.54 x 700.15 pt`).
- `ConvergenceConfig` (`convergence_engine.py`): `max_outer_passes=8` (`4` in `batch_orchestrator.py`), `min_lines_per_side=2`, `min_last_line_ratio=0.22`, `vlm_render_dpi=300` (full-resolution VLM evidence; the old 108 DPI downscale hid 8pt labels).

---

## 9. Data Flow / Architecture

```text
[Markdown / .docx / .csv / .xlsx]
               │
               ▼
┌────────────────────────────────────────────────────────────────┐
│ STAGE 1: Canonical Typed IR (schema.py + *_parser.py)          │
│ • Validates closed-union DocumentManifest (Pydantic v2)        │
│ • Preserves raw LaTeX in MathSpan; extracts python-stem fences │
└──────────────────────────────┬─────────────────────────────────┘
                               │ DocumentManifest
                               ▼
┌────────────────────────────────────────────────────────────────┐
│ STAGE 2: Sandboxed Deterministic STEM Engine (stem_runner.py)  │
│ • AST allowlist check (ast_guard.py) + SHA-256 cache lookup    │
│ • Isolated Matplotlib render -> .svg + 300 DPI _alpha.png      │
│ • Non-fatal errors -> DiagnosticCalloutNode                    │
└──────────────────────────────┬─────────────────────────────────┘
                               │ Stage2BatchResult
                               ▼
┌────────────────────────────────────────────────────────────────┐
│ STAGE 3: Contour Geometry & Telemetry (stage3_processor.py)    │
│ • Alpha threshold (128) -> morph close -> shapely.unary_union  │
│ • Scale px->pt, DP simplify (<=64 verts), round buffer, shift  │
│ • Populates 28x28 occupancy_grid + caches CIELAB & gaze_x      │
└──────────────────────────────┬─────────────────────────────────┘
                               │ Stage3BatchResult
              ┌────────────────┴────────────────┐
              ▼                                 ▼
┌───────────────────────────┐     ┌──────────────────────────────┐
│ STAGE 4A: Typst v0.15     │     │ STAGE 4B: HarfBuzz + Cairo   │
│ (master.typ +             │     │ (vector_card.py)             │
│  typst_renderer.py)       │     │ • Single-page fixed-canvas   │
│ • sys.inputs.ir_json      │     │ • DrawFuncs glyph outlines   │
│ • mitex / meander / wrap  │     │ • 1D X-shadow scanline wrap  │
│ • <probe> & <p_bound>     │     └──────────────────────────────┘
└─────────────┬─────────────┘
              │ TypstCompileOutput (pdf_bytes, probes, p_bounds)
              ▼
┌────────────────────────────────────────────────────────────────┐
│ STAGE 5: Closed-Loop Critics & DP Solver (convergence_engine.py)│
│ • PyMuPDF character-level line-split & widow/orphan auditor    │
│ • Shortest-path DP chapter paginator + contour backfill        │
│ • Tier-1 CIEDE2000 / recto-verso gaze / ink-collision critics   │
│ • Optional schema-constrained Tier-2 VLM ArtDirectionPatchSet  │
│ • Repeats up to max_outer_passes until SHA-256 state fixed-point│
└──────────────────────────────┬─────────────────────────────────┘
                               │ ConvergenceResult
                               ▼
┌────────────────────────────────────────────────────────────────┐
│ STAGE 6: Parallel Book Assembly & QA Gate                      │
│ (batch_orchestrator.py + qa_gate.py)                           │
│ • Chapter-level ProcessPoolExecutor + merged layout_state      │
│ • Final single-pass PDF/A-2u compile (timestamp = epoch 0)     │
│ • veraPDF / font subset + ToUnicode / colorspace / MAE QA gate │
└────────────────────────────────────────────────────────────────┘
```

---

## 10. Expected Behavior and Outputs

- **Byte-Identical Reproducibility:** Two runs on identical inputs with warm/cold caches should produce byte-identical PDFs (`out_pdf_1.read_bytes() == out_pdf_2.read_bytes()`) because Matplotlib font paths, SVG hash salts, RNG seeds, and Typst `EPOCH_ZERO` timestamps are pinned.
- **Injection Safety:** Characters such as `#`, `$`, `@`, `[`, and `]` in prose, headings, or table cells are ingested via `json(bytes(sys.inputs.ir_json))` and rendered as literal text rather than Typst code.
- **Non-Halting Fault Tolerance:** Forbidden imports, syntax errors, timeouts, empty figures, or blank alpha masks inside a `StemPlotNode` are replaced in-place by a styled `DiagnosticCalloutNode` callout box without aborting document compilation.
- **Archival PDF Compliance:** Output PDFs compiled with `archival_pdfa=True` target `PDF/A-2u` (`pdf_standards=["a-2u"]`) with subsetted embedded fonts and `ToUnicode` character maps.

---

## 11. Acceptance Criteria per Stage

- **Stage 1 (`test_stage1_ir.py`):** Round-trip JSON serialization of `DocumentManifest` is byte-identical; `python-stem` fences map to `StemPlotNode`; Word merged cells deduplicate into accurate `colspan`/`rowspan` counts; Excel/CSV columns produce normalized `fr` weights.
- **Stage 2 (`test_stage2_stem.py`):** Cold renders of identical STEM code produce identical `.svg` and `_alpha.png` bytes; repeat calls hit cache (`from_cache=True`); `plt.show()` and `plt.close("all")` inside user snippets do not blank the output; disallowed imports (`import os`) and empty figures degrade to `DiagnosticCalloutNode`; `strict_bwrap` raises `SandboxEnvironmentError` when `bwrap`/`prlimit` are absent and `fail_closed_to_diagnostic=False`.
- **Stage 3 (`test_stage3_geometry.py`):** Multi-component alpha masks (plot + disconnected legend) retain both components in the occupancy grid; `polygon_points` represents the largest component, not a hull around all disconnected parts. Normalized polygon vertices lie within `[0, padded_width_pt] x [0, padded_height_pt]`; 1D X-shadow scanline math blocks the full intrusion width of sloped edges across `line_height`; `slice_contour_vertically` partitions oversized figures cleanly; `extract_and_cache_telemetry` hits cache on repeat calls.
- **Stage 4 (`test_stage4_render.py`):** `TypstMasterRenderer.render` compiles Markdown, LaTeX math (`mitex`), merged tables, and `meander` contoured plots to `%PDF-` bytes with non-empty `block_probes` and paired `start`/`end` `paragraph_bounds`; `layout_state` overrides (`block_order`, `page_break_before`) reorder and paginate blocks; `HarfBuzzCairoCardRenderer` emits valid `.svg` and `.pdf` contoured cards.
- **Stage 5 (`test_stage5_critics.py`):** `ciede2000` returns `0.0` for identical colors and flags discordant adjacent charts; `audit_spread_tier1` flips recto right-column portraits with `gaze_x > 0.15` to `left`; `solve_global_pagination` never ends an interior page on a `heading`; `audit_paragraph_splits` extracts exact per-page line counts; `run_convergent_layout` reaches a SHA-256 fixed point (`converged=True`).
- **Stage 6 (`test_stage6_batch.py`):** `partition_manifest_into_chapters` splits cleanly at Level-1 headings; `build_archival_book` converges all chapters and produces byte-identical `PDF/A-2u` files across runs; `run_prepress_qa_gate` passes with `fonts_all_embedded=True`, `fonts_all_unicode_mapped=True`, and zero unauthorized colorspaces.

---

## 12. Testing Checklist

The testing agent should execute these concrete checks in order:

1. **Import & Module Resolution Check:** Verify that every root `.py` module and `src/uape_layout/` module imports cleanly without `ModuleNotFoundError` (see Section 13 item 1).
2. **File Integrity Check:** Confirm `qa_gate.py` contains only the complete implementation (and no partial draft header) and `master.typ` sits in the main directory alongside `typst_renderer.py`.
3. **Unit Tests (Stages 1–5):** Run `python -m pytest tests/test_stage1_ir.py tests/test_stage2_stem.py tests/test_stage3_geometry.py tests/test_stage4_render.py tests/test_stage5_critics.py -v` and log any failures by stage.
4. **End-to-End Integration Test (Stage 6):** Run `python -m pytest tests/test_stage6_batch.py -v` and inspect the generated PDF page count, text extractability, and QA report.
5. **Typst Universe Package Resolution:** Verify `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, `@preview/wrap-it:0.1.1`, and transitive `@preview/hy-dro-gen:0.1.1` download and compile without Typst API/signature mismatches (especially `meander.reflow` and `contour.grid`).
6. **Sandbox Mode Verification:** Test `SandboxPolicy(mode="auto")` on the host OS and verify `SandboxPolicy(mode="strict_bwrap")` behavior on Linux vs. non-Linux hosts.
7. **Parallel Worker Picklability (`max_workers=2`):** Run `build_archival_book` with `max_workers=2` (covered by `tests/test_stage6_batch.py`) to verify `ProcessPoolExecutor` initialization and cross-process serialization on the host OS. Workers use `spawn` to avoid inheriting native locks. Optional VLM callbacks must be picklable (for example, a module-level function or `functools.partial`); use `max_workers=1` for a closure or non-picklable callback.

---

## 13. Known Assumptions, Limitations, and Open Issues

1. **Hybrid Layout and Imports:** Stages 1–3 import from `uape_layout.*` under `src/`; Stages 4–6 are root modules and import their root siblings by name. `pyproject.toml` explicitly packages the root modules and maps `uape_layout` to `src/uape_layout`. Install with `python -m pip install -e ".[dev]"` for checkout development or install the wheel for outside-checkout use; the wheel includes `master.typ`.
2. **Runtime and Optional Tools:** The tests exercise live Typst, Meander, MiTeX, wrap-it, HarfBuzz, Cairo and PyMuPDF. The Python `typst` wheel reports `0.15.2`; its generated PDF metadata reports `Typst 0.15.1`. External `veraPDF` and Poppler `pdffonts` are optional; when absent, the QA gate reports `verapdf_status="tool_unavailable"` and uses PyMuPDF font checks. `strict_external_tools=True` requires both binaries.
3. **Network Access Required Once for Typst Universe Packages:** First-time Typst compilation needs access to the Universe endpoint to populate the host cache. The three direct packages and the transitive `hy-dro-gen:0.1.1` must be present before `vendor_typst_packages` can mirror them for offline builds. The verification host could not reach `packages.typst.org` directly; package sources were pre-cached from the allowed GitHub mirror for the tests.
4. **Heuristic Portrait Gaze Fallback:** When `MEDIAPIPE_FACE_LANDMARKER_MODEL` is unset, `figure_telemetry.py` falls back to OpenCV Haar cascades (`haarcascade_frontalface_default.xml` + `haarcascade_eye.xml`), which only detect near-frontal faces and return `None` for profile views or illustrations.
5. **No Automated CMYK Offset Prepress Pass:** `master.typ` and Matplotlib emit `DeviceRGB` / `ICCBased` sRGB colors suitable for `PDF/A-2u` archival and digital print; commercial CMYK offset runs require an external ICC profile conversion pass.

### Follow-up Certification and Platform Notes

- **Sandbox modes are not equivalent.** `strict_bwrap` requires `bwrap` and `prlimit`; if unavailable, it raises `SandboxEnvironmentError` when `fail_closed_to_diagnostic=False`, or substitutes a diagnostic when that flag is true. `auto` uses Bubblewrap when both tools are present. Otherwise it intentionally executes allowed snippets in a restricted subprocess: `/bin/sh` plus `ulimit` on POSIX, or Windows Job Objects on Windows. This fallback is **not filesystem/network namespace isolation**. Forbidden AST and worker errors still degrade to diagnostics; the fallback is not a replacement for strict Bubblewrap certification.
- **Platform coverage:** The IR, geometry, rendering, critics, and process-pool tests are designed to be portable, but were executed only on Debian 12/Linux. Bubblewrap and `prlimit` are Linux-only; `/bin/sh` plus `ulimit` is POSIX-only; Windows Job Objects and Windows/macOS Typst-cache discovery are untested. The `spawn` process-pool path was tested on Linux only.
- **VLM and portraits:** The VLM test forwards a picklable callback to a spawned worker and verifies PNG/probe delivery and rejection of a local closure. It calls no model and does not certify service behavior, latency, credentials, patch quality, or privacy. A real integration needs an approved endpoint/model, credentials supplied outside Git, a picklable adapter returning `ArtDirectionPatchSet`, and representative spreads with expected patch/timeout behavior. MediaPipe is optional and was not installed; the bundled OpenCV Haar cascades are a heuristic fallback, not a portrait-accuracy certification.

### Reproducible Strict QA (Linux)

The minimal host needs Python 3.11, `bwrap` plus `prlimit`, Poppler `pdffonts`, Java 21 for this verification, and a veraPDF CLI on `PATH`. A normal Debian/Ubuntu host can install the OS tools with `sudo apt-get update && sudo apt-get install -y bubblewrap util-linux poppler-utils`. The exact upstream installer for CI is `https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.3-installer.zip` (the upstream tag also documents the unversioned `https://software.verapdf.org/rel/verapdf-installer.zip`). The sandbox had empty apt indexes and the release host was outside its allowlist, so the tools below were provisioned locally instead; no system packages were installed.

The sandbox used Bubblewrap 0.13.1 built from `containers/bubblewrap` v0.13.1 with local libcap 2.25; `prlimit` was already present. Poppler `pdffonts` 24.08.0 came from npm `pdf-poppler-binaries-linux@0.1.0-beta` and required its bundled `lib/` on `LD_LIBRARY_PATH`. **Local strict-QA provenance: `third-party mirror, upstream checksum unverified`.** veraPDF 1.30.3 was run as the Maven CLI JAR (`Main-Class: org.verapdf.apps.GreenfieldCliWrapper`) mirrored in `pdfix/action-validate-pdf-verapdf-docker` at commit `da1b68fc69a48013fe5074daafc91c4fa0365f6c`; that revision predates its later WCAG-modified fat JAR, and the embedded release metadata identifies veraPDF 1.30.3. The upstream release host and checksum were unavailable in this sandbox. Java was Temurin 21.0.13.1 from PyPI `jdk4py==21.0.13.1`. The wrapper and symlinks are ignored workspace-local tools, not repository dependencies; no mirror artifact is committed or used in CI.

**veraPDF artifact provenance (three distinct artifacts):**

| Artifact | SHA-256 |
| :--- | :--- |
| Workflow ZIP pin — official 1.30.3 installer ZIP | `b512bf24945503a33fc10738ecffc1f2dccaaf8593a448e94ee9ac86a9559a59` |
| Workflow CLI pin — `cli-1.30.3.jar` from that installer | `19f6edd5c92841a38d9b3b018a555b7ba173b13e4e0d29edecc232e5ba6c1d70` |
| Active local mirror CLI JAR — `pdfix/action-validate-pdf-verapdf-docker` commit `da1b68fc69a48013fe5074daafc91c4fa0365f6c` | `4195dfb6a31907bcf06f554c445936c16434c9dd1a86f6cec9e247f4dac99038` |

Local strict QA ran against the active local mirror CLI JAR, not the CI-pinned CLI JAR; their hashes differ. CI ran against the CLI installed from the official installer downloaded from `software.verapdf.org`; it checked the downloaded ZIP and installed CLI against the pins above. Both pins came from third-party records; **neither pin has been verified against an upstream-published veraPDF checksum or signature**. The official-host download and matching pins do not establish upstream authenticity, and the local mirror QA result is not evidence for the CI artifact.

Pins accepted as unverified third-party records on 2026-12-14. Upstream signature not verified; see TODO.

```bash
export PATH="$PWD/.venv/bin:$PATH"
bwrap --version
prlimit --version
pdffonts -v
verapdf --version
verapdf --flavour 2u --format text output/final_book.pdf
python -m pytest -v
```

The tested README PDF returned `PASS ... 2u`; strict QA also reported embedded/Unicode fonts and no issues. The Stage 6 E2E test invokes strict QA when both tools are available, and fails if either is missing when `UAPE_REQUIRE_STRICT_TOOLS=1` (set in GitHub Actions). The real Bubblewrap test similarly fails in that mode if `bwrap` or `prlimit` is unavailable. The QA report exposes `verapdf_provenance`; its default is `third-party mirror, upstream checksum unverified`. A download, hash mismatch or version mismatch fails CI; it never substitutes the local mirror or skips strict tests. This is machine validation of the tested PDFs, not an independently certified PDF/A-2u claim or a blanket compliance claim for arbitrary inputs. The optional VLM and portrait paths are not certified by this QA result.

- **CI follow-up (non-blocking):** GitHub Actions warned that Node 20 actions are deprecated (`actions/checkout@v4`, `actions/setup-python@v5`, `actions/setup-java@v4`) and that `actions/setup-java@v4` is deprecated; update them in a separate pass.

**TODO for a certified upstream veraPDF run (out of scope):** independently obtain and verify upstream-published checksum/signature material before running; do not use the local mirror or infer upstream integrity from third-party records. The exact official installer URL is `https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.3-installer.zip`. The upstream installation guide is `https://docs.verapdf.org/install/`; the upstream key endpoint is `https://software.verapdf.org/keys/KEY`. The expected detached-signature URL to confirm at upstream is `https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.3-installer.zip.asc`. Steps (on an authorized host):

```bash
curl -fL -o verapdf-greenfield-1.30.3-installer.zip https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.3-installer.zip
curl -fL -o verapdf-greenfield-1.30.3-installer.zip.asc https://software.verapdf.org/releases/1.30/verapdf-greenfield-1.30.3-installer.zip.asc
curl -fL -o verapdf-KEY https://software.verapdf.org/keys/KEY
sha256sum verapdf-greenfield-1.30.3-installer.zip
# Compare to a checksum independently retrieved from upstream-published release material.
# Confirm the key fingerprint against the upstream guide before trusting it.
gpg --show-keys --with-fingerprint verapdf-KEY
gpg --import verapdf-KEY
gpg --verify verapdf-greenfield-1.30.3-installer.zip.asc verapdf-greenfield-1.30.3-installer.zip
# Only after successful upstream verification, run strict QA and record the provenance.
```

No upstream checksum or signature was fetched or verified in this sandbox; `gpg` was unavailable locally. The above commands are a TODO, not a claim that certification was performed.

---

## 14. Handoff Notes

### What the Testing Agent Should Inspect First
1. **Inspect `pyproject.toml` and cross-file imports first**: `src/uape_layout/` contains Stages 1–3; root modules contain Stages 4–6; tests are under `tests/`.
2. **Inspect `qa_gate.py`** to confirm only the single complete module definition is present.
3. **Run tests incrementally from Stage 1 to Stage 6** (`tests/test_stage1_ir.py` -> `tests/test_stage6_batch.py`) rather than all at once, so any dependency or Typst template issue is isolated to its exact stage.

### What Not to Assume
- **Do NOT assume any stage has passed tests or syntax/type checks.** Re-run checks on each host and dependency combination.
- **Do NOT assume `bwrap` or `verapdf` / `pdffonts` are installed on the test machine.** Check host OS capabilities first (`shutil.which("bwrap")`, `shutil.which("verapdf")`, `shutil.which("pdffonts")`).
- **Do NOT assume Typst Universe packages are pre-cached offline** unless a prior online Typst run or `vendored_packages/` directory already exists on the host.

---

## 15. Operator Studio (MVP 01)

The engine in Sections 1–14 is the compilation core. **MVP 01 ships on top of it: the Operator
Studio** — a ten-tab, NiceGUI-based local operator interface for configuring, importing, arranging,
formatting, previewing, and publishing document metadata before anything is rendered. Every control
is bound 1:1 to a persisted state field; every change is audited with before/after values; reload
restores the exact operator configuration. No hidden defaults, no UI-state bypass, no unreviewed
links, no auto-merge, no auto-rename.

### Tabs (in dependency order)

| # | Tab | What it does |
|---|-----|--------------|
| 1 | **Page Setup** | paper/orientation/margins/bleed/columns/facing/numbering/template, typography; live read-only SVG page diagram |
| 2 | **Import** | file picker (HTML/Markdown/text), link-extraction policies, dedupe/collision handling, run report with recorded removals |
| 3 | **Arrange** | TOC + navigation, link-candidate accept/reject/reorder, duplicate resolutions (recorded, never silent) |
| 4 | **Header** | full formatting surface + segment editor + live SVG strip + accepted-only link picker |
| 5 | **Footer** | same surface for the footer (descent, per-segment typography) |
| 6 | **Marketing** | link funneling (stage, platform hint, UTM builder + final-URL preview) |
| 7 | **Community** | community destinations (platform, icon, label, accepted summary) |
| 8 | **SEO & Metadata** | Search / Social / Structured Data / Document Metadata panels, authoring-time validation, SERP + social-card previews of the *resolved* values |
| 9 | **Preview** | read-only: header/footer strips, page diagram, resolved previews, audit status + degraded banner, live compiled PDF |
| 10 | **Publish** | export (PDF / PDF/A-2u / HTML) + evidence panel (idempotency key, artifact hash, resolved metadata, fallback records); publication state is backend-owned (UI never advances it) |

### Quick start

```bash
scripts/bootstrap_studio.sh     # once per fresh checkout (idempotent)
scripts/run_studio.sh           # http://localhost:8080 (opens the browser)
```

`run_studio.sh` forwards flags to `studio_app.py` (`--host`, `--port`, `--show` / `--no-show`,
`--reload`, `--no-reload`). Hot-reload is **off by default** — stray `build/` and `dist-release/`
trees at the repo root used to trigger reload storms that took the preview down; opt in with
`--reload` if you want it (the excludes are always applied). The studio binds `127.0.0.1` by
default; there is no authentication layer — pass `--host 0.0.0.0` only on a trusted network
(the launcher logs an authn warning in that case).

### Release gate and evidence

```bash
. .cache/studio-env.sh          # venv, toolchain libs, paths
.venv/bin/python -m pytest -q                                # full suite
PYTHONPATH=src:.:. .venv/bin/python scripts/build_release_manifest.py --outdir dist-release
                                                        # -> 43 checks, OVERALL PASS
```

The gate machine-checks the release end to end: wheel + sdist build, required licensing/audit
files in the wheel, entry points, a clean install in a fresh venv, core fixtures, INV-001..010
(compiler isolation, degradation, arena default-off, import integrity, deterministic ids,
finalization), and INV-017..042-studio (reload round-trip, state/control/i18n/validation/
accessibility coverage, audit round-trips, import pipeline, injection fixtures, render-trace,
evidence recording, pickers, reset-to-template audit). It fails closed: any non-PASS blocks the
release.
Fresh numbers (2026-12-25, main `75abcae`): full suite 688 passed / 3 skipped (environment-gated:
veraPDF absent locally; two bwrap fail-closed paths with bwrap present); gate 43/43 PASS; CI green
(six-stage verification gate + Studio smoke, 10-tab render) on the merge commit.

The studio is a **local operator tool**, not a hosted service: no cloud URL, no login, no live
data (extraction and classification are fetch-free by INV-008/INV-023), no autonomous publication.
Its dated evidence and design rationale are recorded in
[`docs/fde-report-mvp01-operator-studio.md`](docs/fde-report-mvp01-operator-studio.md), the runbook
is [`docs/runbook-operator-studio.md`](docs/runbook-operator-studio.md), the authoritative spec is
[`docs/mvp01-operator-studio-spec.md`](docs/mvp01-operator-studio-spec.md), and the Page Setup
audit is [`docs/audit-page-setup-tab.md`](docs/audit-page-setup-tab.md).
