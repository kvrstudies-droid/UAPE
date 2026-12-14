# UAPE Deterministic Programmatic Typesetting & Layout Engine (`uape-layout-engine`)

> **STATUS: UNTESTED / UNVERIFIED.** All modules and test suites across Stages 1–6 have been authored in a flat main-directory layout, and **zero tests or commands have been executed yet**. Every command in this document is marked `[UNVERIFIED]`.

---

## 1. Project Purpose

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
- **Closed-Loop Optimization & Prepress QA:** Externalized $K$-pass convergence loop (`typst.Compiler` + `query()`), `PyMuPDF` sub-paragraph line-split auditor, shortest-path Dynamic Programming (DP) chapter paginator, Tier-1 deterministic CV critics (`CIEDE2000`, recto/verso gaze parity, ink collision) + optional schema-constrained Tier-2 VLM patch gate, chapter-parallel book assembly, offline package vendoring, and `PDF/A-2u` QA gating.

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

All files were created directly in the **main project directory** (flat layout; no `src/` or `tests/` subdirectories):

```text
main-project-dir/
├── .gitignore                 # Ignores .env*, .venv/, caches, build artifacts, and generated .pdf/.svg/.png
├── pyproject.toml             # Project metadata and pinned Python dependencies (Stages 1–5)
├── schema.py                  # Stage 1: Pydantic v2 closed-union IR models (DocumentManifest, nodes, spans)
├── markdown_parser.py         # Stage 1: CommonMark + dollarmath + python-stem fence parser
├── docx_parser.py             # Stage 1: Word (.docx) heading, list, merged-table, and embedded image parser
├── tabular_parser.py          # Stage 1: Polars (.csv) and OpenPyXL (.xlsx) table parser with fractional widths
├── ast_guard.py               # Stage 2: Static AST import/builtin/dunder security validator for STEM code
├── stem_runner.py             # Stage 2: Sandboxed deterministic Matplotlib runner with SHA-256 cache
├── contour_engine.py          # Stage 3: Alpha contour union, px->pt scaling, 28x28 grid, scanline & slicer
├── figure_telemetry.py        # Stage 3: Cached CIE L*a*b* dominant color centroids & portrait gaze_x detector
├── stage3_processor.py        # Stage 3: Enriches Stage2BatchResult with contour geometry and figure telemetry
├── master.typ                 # Stage 4A: Zero-injection Typst v0.15 master template (mitex, meander, wrap-it)
├── typst_renderer.py          # Stage 4A: Python wrapper around typst.Compiler for PDF/A-2u and probe queries
├── vector_card.py             # Stage 4B: Standalone single-page uharfbuzz + pycairo contoured card renderer
├── line_split_auditor.py      # Stage 5: PyMuPDF rawdict character-offset split & widow/orphan/runt auditor
├── pagination_dp.py           # Stage 5: Shortest-path DP chapter paginator & cross-page contour backfill
├── vision_critic.py           # Stage 5: Tier-1 CIEDE2000/gaze-parity/ink-collision critics & VLM patch gate
├── convergence_engine.py      # Stage 5: Externalized K-pass Probe -> Optimize -> Verify fixed-point loop
├── batch_orchestrator.py      # Stage 6: Chapter splitter, parallel worker pool, package vendorer & book builder
├── qa_gate.py                 # Stage 6: PDF/A-2u (veraPDF), font embedding/ToUnicode, colorspace & MAE QA gate
├── test_stage1_ir.py          # Stage 1 unit tests [UNVERIFIED]
├── test_stage2_stem.py        # Stage 2 unit tests [UNVERIFIED]
├── test_stage3_geometry.py    # Stage 3 unit tests [UNVERIFIED]
├── test_stage4_render.py      # Stage 4 unit tests [UNVERIFIED]
├── test_stage5_critics.py     # Stage 5 unit tests [UNVERIFIED]
└── test_stage6_batch.py       # Stage 6 end-to-end integration tests [UNVERIFIED]
```

---

## 5. Entry Points

1. **Full Multi-Chapter Book / Production Pipeline (`batch_orchestrator.py`):**
   - `build_archival_book(...) -> BookBuildResult`: Primary end-to-end entry point. Partitions a `DocumentManifest` at headings (`partition_manifest_into_chapters`), executes Stages 2–5 per chapter in parallel workers, merges converged `layout_state` and `palette_overrides`, and compiles the final `PDF/A-2u` book.
   - `vendor_typst_packages(...) -> Dict[str, Path]`: Copies `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, and `@preview/wrap-it:0.1.1` from the host Typst cache into a local folder for offline air-gapped builds.
2. **Prepress & Archival Verification Gate (`qa_gate.py`):**
   - `run_prepress_qa_gate(pdf_path, ...) -> QaGateReport`: Audits font embedding (`emb`), `ToUnicode` CMAPs, raster colorspaces, external `veraPDF --flavour 2u` compliance, and optional pixel-level MAE against golden PNG references.
3. **Single-Chapter Closed-Loop Optimizer (`convergence_engine.py`):**
   - `run_convergent_layout(renderer, stage3_result, config, ...) -> ConvergenceResult`: Runs the externalized $K$-pass optimization loop on a single `Stage3BatchResult`.
4. **Stage-by-Stage Library Entry Points:**
   - Ingestion: `parse_markdown_to_ir` (`markdown_parser.py`), `parse_docx_to_ir` (`docx_parser.py`), `parse_csv_to_ir` / `parse_xlsx_to_ir` (`tabular_parser.py`).
   - STEM Rendering: `render_stem_blocks` (`stem_runner.py`).
   - Geometry & Telemetry: `enrich_manifest_geometry` (`stage3_processor.py`).
   - Direct Typst Compilation: `TypstMasterRenderer.render` (`typst_renderer.py` + `master.typ`).
   - Standalone Single-Page Cards: `HarfBuzzCairoCardRenderer.render_contoured_card` (`vector_card.py`).

---

## 6. Dependencies and Environment

### Language & Runtime
- **Python:** `>= 3.11` (declared in `pyproject.toml`).
- **Typst Engine:** Embedded via `typst` Python wheel (`>=0.15.2,<0.16.0`), plus Typst Universe packages `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, and `@preview/wrap-it:0.1.1`.

### Pinned Python Packages (`pyproject.toml`)
- `pydantic>=2.9.0,<3.0.0` (IR schema validation & canonical JSON serialization)
- `markdown-it-py>=4.0.0,<5.0.0` and `mdit-py-plugins>=0.4.2,<1.0.0` (CommonMark + `dollarmath`)
- `python-docx>=1.2.0,<2.0.0` (`.docx` parsing)
- `polars>=1.9.0,<3.0.0` and `openpyxl>=3.1.5,<4.0.0` (`.csv` and `.xlsx` parsing)
- `matplotlib>=3.9.0,<4.0.0` and `numpy>=1.26.0,<3.0.0` (deterministic SVG + 300 DPI RGBA PNG rendering)
- `opencv-python-headless>=4.10.0.84,<5.0.0` and `shapely>=2.0.5,<3.0.0` (contour extraction, buffering, scanline math)
- `typst>=0.15.2,<0.16.0` (in-memory PDF compilation & metadata querying)
- `uharfbuzz>=0.45.0,<1.0.0` and `pycairo>=1.27.0,<2.0.0` (Stage 4B vector glyph shaping & drawing)
- `pymupdf>=1.24.10,<2.0.0` (PDF line/word bounding boxes, font/image inspection, selective page rasterization)
- Dev extra: `pytest>=8.3.0,<9.0.0`

### Optional / Platform-Specific System Binaries
- **Linux Sandbox Containment (Required if `SandboxPolicy.mode == "strict_bwrap"`):** `bwrap` (Bubblewrap) and `prlimit` (`util-linux`). On Windows/macOS or hosts without `bwrap`, use `SandboxPolicy(mode="auto")` or `sandbox_mode="auto"`.
- **Optional External Prepress CLI Tools (`qa_gate.py`):** `verapdf` (ISO 19005-2 PDF/A-2u validator) and Poppler `pdffonts` (used automatically when present on `PATH`; required only when `strict_external_tools=True`).
- **Optional Portrait Gaze Model (`figure_telemetry.py`):** `mediapipe` + local `.task` model file via `MEDIAPIPE_FACE_LANDMARKER_MODEL` (falls back offline to OpenCV's bundled Haar face/eye cascades when unset).

---

## 7. Install and Run Instructions

All commands below assume the **working directory is the main project directory** containing `pyproject.toml` and all `.py`/`.typ` files.

### 1. Create Virtual Environment & Install Dependencies `[UNVERIFIED]`
```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .\.venv\Scripts\Activate.ps1

pip install --upgrade pip setuptools wheel
pip install pydantic markdown-it-py mdit-py-plugins python-docx polars openpyxl matplotlib numpy opencv-python-headless shapely typst uharfbuzz pycairo pymupdf pytest
```
*(Note: Before running `pip install -e ".[dev]"`, inspect `pyproject.toml`—see Section 13 regarding `where = ["src"]` vs. flat directory layout.)*

### 2. Pre-Cache Typst Universe Packages (Requires One-Time Internet Access) `[UNVERIFIED]`
```bash
python -c "from pathlib import Path; from batch_orchestrator import vendor_typst_packages; print(vendor_typst_packages(Path('./vendored_packages')))"
```
*(If the host Typst cache does not yet contain `mitex:0.2.8`, `meander:0.4.6`, and `wrap-it:0.1.1`, running `pytest test_stage4_render.py` once while online triggers Typst to download them automatically.)*

### 3. Run the Deferred Test Suite Stage-by-Stage `[UNVERIFIED]`
```bash
pytest test_stage1_ir.py -v
pytest test_stage2_stem.py -v
pytest test_stage3_geometry.py -v
pytest test_stage4_render.py -v
pytest test_stage5_critics.py -v
pytest test_stage6_batch.py -v
```

### 4. Example End-to-End Python Invocation `[UNVERIFIED]`
```bash
python -c "
from pathlib import Path
from markdown_parser import parse_markdown_to_ir
from schema import DocumentManifest
from batch_orchestrator import build_archival_book
from qa_gate import run_prepress_qa_gate

md = '# Chapter 1\n\nInline math $E = mc^2$ and body prose.\n'
manifest = DocumentManifest(doc_title='Sample Book', blocks=parse_markdown_to_ir(md))
res = build_archival_book(
    manifest=manifest,
    template_path=Path('master.typ'),
    typst_root_dir=Path('./output/typst_root'),
    cache_dir=Path('./.cache/uape'),
    output_pdf_path=Path('./output/final_book.pdf'),
    sandbox_mode='auto',
    max_workers=1,
    archival_pdfa=True,
)
qa = run_prepress_qa_gate(res.output_pdf_path)
print('Pages:', qa.page_count, 'QA Passed:', qa.passed, 'Issues:', qa.issues)
"
```

---

## 8. Configuration

### Environment Variables
| Variable | Purpose | Default / Behavior |
| :--- | :--- | :--- |
| `MEDIAPIPE_FACE_LANDMARKER_MODEL` | Optional path to a local MediaPipe `face_landmarker.task` binary for `figure_telemetry.py`. | Unset -> falls back offline to OpenCV bundled Haar cascades. |
| `MPLBACKEND` / `MPLCONFIGDIR` | Set automatically inside `stem_runner.py` worker environments (`Agg` and isolated temp dir). | Managed internally by `stem_runner.py`. |
| `PYTHONHASHSEED` | Pinned to `"0"` inside `stem_runner.py` worker environments for deterministic SVG/PNG output. | Managed internally by `stem_runner.py`. |
| `OPENBLAS_NUM_THREADS` / `OMP_NUM_THREADS` / `MKL_NUM_THREADS` / `NUMEXPR_NUM_THREADS` | Pinned to `"1"` inside `stem_runner.py` so BLAS/OpenMP thread pools do not exhaust the `512 MiB` `RLIMIT_AS` virtual memory ceiling. | Managed internally by `stem_runner.py`. |

### Key Configuration Dataclasses
- `SandboxPolicy` (`stem_runner.py`): `mode` (`"strict_bwrap"` | `"auto"` | `"restricted_subprocess"`), `cpu_seconds=5`, `wall_timeout_seconds=10`, `memory_limit_bytes=536870912` (`512 MiB`), `max_file_bytes=26214400` (`25 MiB`), `fail_closed_to_diagnostic=True`.
- `PageGeometrySpec` (`pagination_dp.py`): Defaults match `master.typ` A4 (`595.28 x 841.89 pt`, `margin_top_pt=70.87`, `margin_bottom_pt=70.87`, `margin_left_pt=79.37`, `margin_right_pt=79.37`, printable body `436.54 x 700.15 pt`).
- `ConvergenceConfig` (`convergence_engine.py`): `max_outer_passes=8` (`4` in `batch_orchestrator.py`), `min_lines_per_side=2`, `min_last_line_ratio=0.22`, `vlm_render_dpi=108`.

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
- **Stage 3 (`test_stage3_geometry.py`):** Multi-component alpha masks (plot + disconnected legend) union cleanly; normalized polygon vertices lie strictly within `[0, padded_width_pt] x [0, padded_height_pt]`; 1D X-shadow scanline math blocks the full intrusion width of sloped edges across `line_height`; `slice_contour_vertically` partitions oversized figures cleanly; `extract_and_cache_telemetry` hits cache on repeat calls.
- **Stage 4 (`test_stage4_render.py`):** `TypstMasterRenderer.render` compiles Markdown, LaTeX math (`mitex`), merged tables, and `meander` contoured plots to `%PDF-` bytes with non-empty `block_probes` and paired `start`/`end` `paragraph_bounds`; `layout_state` overrides (`block_order`, `page_break_before`) reorder and paginate blocks; `HarfBuzzCairoCardRenderer` emits valid `.svg` and `.pdf` contoured cards.
- **Stage 5 (`test_stage5_critics.py`):** `ciede2000` returns `0.0` for identical colors and flags discordant adjacent charts; `audit_spread_tier1` flips recto right-column portraits with `gaze_x > 0.15` to `left`; `solve_global_pagination` never ends an interior page on a `heading`; `audit_paragraph_splits` extracts exact per-page line counts; `run_convergent_layout` reaches a SHA-256 fixed point (`converged=True`).
- **Stage 6 (`test_stage6_batch.py`):** `partition_manifest_into_chapters` splits cleanly at Level-1 headings; `build_archival_book` converges all chapters and produces byte-identical `PDF/A-2u` files across runs; `run_prepress_qa_gate` passes with `fonts_all_embedded=True`, `fonts_all_unicode_mapped=True`, and zero unauthorized colorspaces.

---

## 12. Testing Checklist

The testing agent should execute these concrete checks in order:

1. **Import & Module Resolution Check:** Verify that every `.py` file in the main directory imports cleanly without `ModuleNotFoundError` (see Section 13 item 1).
2. **File Integrity Check:** Confirm `qa_gate.py` contains only the complete implementation (and no partial draft header) and `master.typ` sits in the main directory alongside `typst_renderer.py`.
3. **Unit Tests (Stages 1–5):** Run `pytest test_stage1_ir.py test_stage2_stem.py test_stage3_geometry.py test_stage4_render.py test_stage5_critics.py -v` and log any failures by stage.
4. **End-to-End Integration Test (Stage 6):** Run `pytest test_stage6_batch.py -v` and inspect the generated PDF page count, text extractability, and QA report.
5. **Typst Universe Package Resolution:** Verify `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, and `@preview/wrap-it:0.1.1` download and compile without Typst API/signature mismatches (especially `meander.reflow` and `contour.grid`).
6. **Sandbox Mode Verification:** Test `SandboxPolicy(mode="auto")` on the host OS and verify `SandboxPolicy(mode="strict_bwrap")` behavior on Linux vs. non-Linux hosts.
7. **Parallel Worker Picklability (`max_workers=2`):** Run `build_archival_book` with `max_workers=2` (in addition to `max_workers=1` in `test_stage6_batch.py`) to verify `ProcessPoolExecutor` initialization and cross-process serialization on the host OS.

---

## 13. Known Assumptions, Limitations, and Open Issues

1. **CRITICAL — Flat Directory Imports vs. `uape_layout.*` Package Imports (`UNVERIFIED`):**
   - Stage 1 (`markdown_parser.py`, `docx_parser.py`, `tabular_parser.py`), Stage 2 (`stem_runner.py`), and Stage 3 (`stage3_processor.py`) contain bare `from uape_layout.<module> import ...` statements (originally written for a `src/uape_layout/` package layout), whereas Stages 4–6 use `try: from uape_layout.<module> import ... except ImportError: from <module> import ...`.
   - Additionally, `test_stage4_render.py` and `test_stage5_critics.py` import `from parsers import parse_markdown_to_ir`, whereas in the flat main directory the file is named `markdown_parser.py` (no `parsers.py` wrapper exists in the root).
   - Finally, `pyproject.toml` still specifies `[tool.setuptools.packages.find] where = ["src"]`.
   - **Action for Testing Agent:** Either update those imports to match the flat main-directory layout (or expose a local package/shim) and update `pyproject.toml` before running `pytest`.
2. **All Runtime Behavior Is Unverified:** No code has been executed against live `typst` (`0.15.2`), `meander` (`0.4.6`), `mitex` (`0.2.8`), `wrap-it` (`0.1.1`), `uharfbuzz`, `pycairo`, or `pymupdf` binaries yet.
3. **Network Access Required Once for Typst Universe Packages:** First-time Typst compilation requires internet access to fetch `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, and `@preview/wrap-it:0.1.1` into the local Typst cache before `vendor_typst_packages` can mirror them for offline builds.
4. **Heuristic Portrait Gaze Fallback:** When `MEDIAPIPE_FACE_LANDMARKER_MODEL` is unset, `figure_telemetry.py` falls back to OpenCV Haar cascades (`haarcascade_frontalface_default.xml` + `haarcascade_eye.xml`), which only detect near-frontal faces and return `None` for profile views or illustrations.
5. **No Automated CMYK Offset Prepress Pass:** `master.typ` and Matplotlib emit `DeviceRGB` / `ICCBased` sRGB colors suitable for `PDF/A-2u` archival and digital print; commercial CMYK offset runs require an external ICC profile conversion pass.

---

## 14. Handoff Notes

### What the Testing Agent Should Inspect First
1. **Inspect `pyproject.toml` and cross-file imports first** (`markdown_parser.py`, `docx_parser.py`, `tabular_parser.py`, `stem_runner.py`, `stage3_processor.py`, `test_stage4_render.py`, `test_stage5_critics.py`) to resolve the flat main-directory import paths (`uape_layout.*` and `parsers`) before running `pytest`.
2. **Inspect `qa_gate.py`** to confirm only the single complete module definition is present.
3. **Run tests incrementally from Stage 1 to Stage 6** (`test_stage1_ir.py` -> `test_stage6_batch.py`) rather than all at once, so any dependency or Typst template issue is isolated to its exact stage.

### What Not to Assume
- **Do NOT assume any stage has passed tests or syntax/type checks.** Treat every file as freshly written, unexecuted source code.
- **Do NOT assume `bwrap` or `verapdf` / `pdffonts` are installed on the test machine.** Check host OS capabilities first (`shutil.which("bwrap")`, `shutil.which("verapdf")`, `shutil.which("pdffonts")`).
- **Do NOT assume Typst Universe packages are pre-cached offline** unless a prior online Typst run or `vendored_packages/` directory already exists on the host.
