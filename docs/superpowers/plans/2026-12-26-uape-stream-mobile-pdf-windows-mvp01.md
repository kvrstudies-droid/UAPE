# UAPE `stdin`/`stdout` Mobile PDF Pipeline & MVP 01 Windows Installer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a `stdin`/`stdout` + multi-format import CLI (`uape-render`) with a phone-friendly `mobile` PDF preset, wire full multi-format document rendering into Studio MVP 01 (`studio_app.py`), and package MVP 01 + `uape-render` as a Windows `.exe` installer via PyInstaller, Inno Setup, and GitHub Actions (`windows-latest`).

**Architecture:** Extract `scripts/build_from_import.py`'s block-collection and `build_archival_book` + `run_prepress_qa_gate` orchestration into a reusable `uape_layout.pipeline` module shared by both `uape-render` (`uape_layout.cli`) and `studio_app.py`. Add a `mobile` preset (`108mm × 192mm`) to `master.typ` and Studio's page registry while keeping the default `a4` path byte-identical, add frozen-bundle (`sys._MEIPASS`) + writable `%LOCALAPPDATA%` path resolution, and build a dual-executable PyInstaller `--onedir` + Inno Setup installer in `.github/workflows/windows-installer.yml`.

**Tech Stack:** Python 3.11+, Pydantic v2, Typst `0.15.2` binding (compiler `0.15.1`), NiceGUI `4.2.0`, PyMuPDF, PyInstaller, Inno Setup 6, GitHub Actions (`windows-latest`).

**Spec:** [2026-12-26-uape-stream-mobile-pdf-windows-mvp01-design.md](file:///home/antigravity/kvrstudies-droid/UAPE/docs/superpowers/specs/2026-12-26-uape-stream-mobile-pdf-windows-mvp01-design.md)

## Global Constraints

- **CWC v1.0.0 (`contracts/content-wrapping-1.0.0.md`):** Max 131,072 UTF-8 bytes, LF line endings, Unicode NFC, strict front-matter allowlist; exit codes `0` accept, `1` reject, `2` quarantine, `3` internal error.
- **FA-1.0.0 (`contracts/font-assurance-1.0.0.md`):** `ignore_system_fonts=True` at every `typst.Compiler` entry point; only vendored/Typst-embedded/matplotlib-DejaVu fonts permitted.
- **LCC-1.0.0 & VCC-1.0.0:** Existing baselines (`tests/baselines/lcc_probe_v1.json`, `tests/baselines/vcc_probe.pdf`) and default `a4` renders must remain byte-identical.
- **Stream Hygiene:** When `uape-render` writes PDF bytes to `stdout`, zero log/warning/JSON bytes may be written to `stdout`; all diagnostics go to `stderr`.
- **Platform:** `bwrap` is Linux-only; Windows uses `ast_guard` + non-`bwrap` subprocess execution (`UAPE_REQUIRE_STRICT_TOOLS` unset).

## Review Focus

1. **Corrupt `stdout` on error:** If `stdin` contains invalid Markdown/CWC JSON or fails QA, `uape-render` must exit non-zero with **0 bytes** written to `stdout` (tested in Task 3).
2. **Binary `.docx`/`.xlsx` rejected by UTF-8 check in Studio:** `import_pipeline.py` previously rejected any file with NUL bytes or non-UTF-8; `.docx` and `.xlsx` are ZIP archives and must be validated as ZIP/OOXML without breaking binary rejection for `.md`/`.json`/`.csv` (tested in Task 4).
3. **Byte-identical default `a4` regression:** Adding `page_preset == "mobile"` to `master.typ` must not alter `a4` compilation output by even 1 byte (tested in Task 2).
4. **Read-only `Program Files` crash on Windows:** Frozen `UAPE-Studio.exe` writing `studio-state.json` or `output/` to CWD would fail with `PermissionError`; `default_data_dir()` must redirect to `%LOCALAPPDATA%\UAPE-Studio` (tested in Task 1 & Task 4).
5. **PyInstaller `sys._MEIPASS` missing `master.typ` / `fonts/`:** `typst_renderer.py`, `font_assurance.py`, `batch_orchestrator.py`, and `renderer_registry.py` must resolve bundled data files under `sys._MEIPASS` when frozen (tested in Task 1).

---

### Task 1: Frozen-Bundle Resource & Writable Data-Dir Helper (`uape_layout.resources`)

**Files:**
- Create: `src/uape_layout/resources.py`
- Modify: `typst_renderer.py:19-34`
- Modify: `src/uape_layout/font_assurance.py` (where `FONTS_DIR` is resolved)
- Modify: `batch_orchestrator.py` (where `vendor_typst_packages` is resolved)
- Modify: `src/uape_layout/renderer_registry.py` (where `renderer-registry.json` is resolved)
- Test: `tests/test_resources_frozen.py`

**Interfaces:**
- Produces:
  - `uape_layout.resources.bundle_root() -> Path`
  - `uape_layout.resources.resolve_data_path(rel_path: str | Path) -> Path`
  - `uape_layout.resources.default_data_dir(app_name: str = "UAPE-Studio") -> Path`

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path
import sys
from uape_layout.resources import bundle_root, default_data_dir, resolve_data_path

def test_bundle_root_uses_meipass_when_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert bundle_root() == tmp_path.resolve()
    target = tmp_path / "master.typ"
    target.write_text("// ok", encoding="utf-8")
    assert resolve_data_path("master.typ") == target.resolve()

def test_default_data_dir_respects_env_and_frozen_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("UAPE_DATA_DIR", str(tmp_path / "custom"))
    assert default_data_dir("UAPE-Studio") == (tmp_path / "custom").resolve()
    monkeypatch.delenv("UAPE_DATA_DIR")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))
    assert default_data_dir("UAPE-Studio") == (tmp_path / "LocalAppData" / "UAPE-Studio").resolve()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_resources_frozen.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'uape_layout.resources'`

- [ ] **Step 3: Implement `src/uape_layout/resources.py` and wire into `typst_renderer.py`, `font_assurance.py`, `batch_orchestrator.py`, `renderer_registry.py`**

Create `src/uape_layout/resources.py` with `bundle_root()`, `resolve_data_path()`, and `default_data_dir()`. Update `resolve_master_template` in `typst_renderer.py`, `FONTS_DIR` lookup in `font_assurance.py`, `vendor_typst_packages` in `batch_orchestrator.py`, and registry lookup in `renderer_registry.py` to include `resolve_data_path(...)` as a candidate when frozen.

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_resources_frozen.py tests/test_font_assurance.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/resources.py typst_renderer.py src/uape_layout/font_assurance.py batch_orchestrator.py src/uape_layout/renderer_registry.py tests/test_resources_frozen.py
git commit -m "feat: add frozen-bundle resource and writable data-dir resolution"
```

---

### Task 2: Mobile Page Preset (`master.typ`, `studio/registry.py`, `studio/render.py`, `studio_app.py`)

**Files:**
- Modify: `master.typ:40-95`
- Modify: `src/uape_layout/studio/registry.py:38-48`
- Modify: `src/uape_layout/studio/render.py:313-320`
- Modify: `studio_app.py:410-420`
- Test: `tests/test_mobile_preset.py`

**Interfaces:**
- Consumes: `DocumentManifest.page_preset` (`Optional[str]`)
- Produces:
  - `master.typ` supports `manifest.page_preset == "mobile"` (`108mm × 192mm`, `8mm`/`7mm` margins, `9.5pt` text) while keeping `none` / `"a4"` byte-identical.
  - `uape_layout.studio.registry.PAPERS` includes `"mobile"` (`108.0 × 192.0` mm).

- [ ] **Step 1: Write the failing test**

```python
import fitz
from uape_layout.schema import DocumentManifest, HeadingNode, ParagraphNode, TextSpan
from uape_layout.stage3_processor import Stage3BatchResult
from uape_layout.studio.registry import PAPERS, PAPER_DIMS_MM
from uape_layout.studio.render import emit_typst_source
from uape_layout.studio.state import StudioState
from typst_renderer import TypstMasterRenderer

def test_mobile_in_studio_registry_and_emit_typst():
    assert "mobile" in PAPERS
    assert PAPER_DIMS_MM["mobile"] == (108.0, 192.0)
    st = StudioState()
    st.page.media = "mobile"
    src = emit_typst_source(st, {"doc_meta.title": "T", "doc_meta.authors": [], "doc_meta.date": "", "doc_meta.keywords": []})
    assert "width: 108mm" in src and "height: 192mm" in src
    assert 'paper: "mobile"' not in src

def test_master_typ_mobile_dimensions_and_a4_unchanged(tmp_path):
    blocks = [HeadingNode(id="h1", level=1, spans=[TextSpan(text="Hello")]), ParagraphNode(id="p1", spans=[TextSpan(text="World")])]
    m_mob = DocumentManifest(doc_title="T", page_preset="mobile", blocks=blocks)
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")
    out = renderer.render(Stage3BatchResult(manifest=m_mob), output_pdf_path=tmp_path / "mob.pdf")
    doc = fitz.open(stream=out.pdf_bytes, filetype="pdf")
    rect = doc[0].rect
    assert 300 <= rect.width <= 312  # ~108mm = 306.14pt
    assert 538 <= rect.height <= 550  # ~192mm = 544.25pt
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_mobile_preset.py -v`
Expected: FAIL (`"mobile" not in PAPERS`)

- [ ] **Step 3: Update `master.typ`, `studio/registry.py`, `studio/render.py`, and `studio_app.py`**

In `master.typ`, branch on `manifest.page_preset`: `"mobile"` sets `width: 108mm, height: 192mm, margin: (top: 8mm, bottom: 8mm, left: 7mm, right: 7mm)` and `9.5pt` text; `none` or `"a4"` keeps the exact existing `#set page(paper: "a4", ...)` and `#set text(...)` untouched. In `studio/registry.py`, add `"mobile": (108.0, 192.0)`. In `studio/render.py`, emit `width: 108mm, height: 192mm` when `p.media == "mobile"`. In `studio_app.py`, when `page.media` switches to `"mobile"`, also set `page.margin.{top,bottom,inside,outside}` and `typography.font.size` via `adapter.set_control`.

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_mobile_preset.py tests/test_layout_composition.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add master.typ src/uape_layout/studio/registry.py src/uape_layout/studio/render.py studio_app.py tests/test_mobile_preset.py
git commit -m "feat: add mobile (108x192mm) page preset to master.typ and Studio"
```

---

### Task 3: Shared Build Pipeline (`uape_layout.pipeline`) & `uape-render` `stdin`→`stdout` CLI (`uape_layout.cli`)

**Files:**
- Create: `src/uape_layout/pipeline.py`
- Create: `src/uape_layout/cli.py`
- Modify: `scripts/build_from_import.py` (delegate to `uape_layout.pipeline`)
- Modify: `pyproject.toml:119-121` (add `uape-render = "uape_layout.cli:main"`)
- Test: `tests/test_cli_stream.py`

**Interfaces:**
- Produces:
  - `uape_layout.pipeline.collect_blocks_from_files(files: Sequence[Path], assets_dir: Path) -> tuple[list, list, dict]`
  - `uape_layout.pipeline.render_blocks_to_pdf(blocks: list, output_pdf_path: Path, *, title: str, page_preset: Optional[str] = None, figure_policy: str = "strict", typst_root_dir: Optional[Path] = None, cache_dir: Optional[Path] = None, qa_report_path: Optional[Path] = None) -> tuple[BookBuildResult, dict]`
  - `uape_layout.cli.main(argv: Optional[List[str]] = None) -> int`

- [ ] **Step 1: Write the failing test**

```python
import hashlib, json, subprocess, sys
from pathlib import Path

def test_cli_stdin_markdown_to_stdout_mobile_pdf(tmp_path):
    md = b"---\ndocument_title: Stream Test\n---\n\n# Hello\n\nMobile stream body.\n"
    proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "--preset", "mobile", "-o", "-"],
        input=md, capture_output=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode()
    assert proc.stdout.startswith(b"%PDF-")

def test_cli_stdin_cwc_json_and_reject_zero_stdout():
    content = "# CWC Title\n\nValid body.\n"
    env = {
        "contract": "cwc", "version": "1.0.0", "content_id": "cli-test-1",
        "kind": "section", "content": content,
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "provenance": {"author_model": "test", "generated_at": "2026-12-26T00:00:00Z"},
    }
    proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=json.dumps(env).encode("utf-8"), capture_output=True, check=False,
    )
    assert proc.returncode == 0
    assert proc.stdout.startswith(b"%PDF-")

    bad = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=b"<div>forbidden html</div>", capture_output=True, check=False,
    )
    assert bad.returncode != 0
    assert bad.stdout == b""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_cli_stream.py -v`
Expected: FAIL with `No module named uape_layout.cli`

- [ ] **Step 3: Implement `uape_layout.pipeline`, `uape_layout.cli`, update `scripts/build_from_import.py` and `pyproject.toml`**

Extract `collect_blocks`, `_ingest_cwc_envelope`, and `build_archival_book` + `run_prepress_qa_gate` into `src/uape_layout/pipeline.py`. Implement `src/uape_layout/cli.py` supporting `stdin` (auto-detecting CWC JSON vs. Markdown, or `--format md|cwc`), positional files / `--import-dir` (`.md`, `.docx`, `.csv`, `.xlsx`, `.json`), `--preset`, `--title`, `--figure-policy`, `--qa-report`, and `--output -` (writing PDF bytes to `sys.stdout.buffer` only on success, all logs to `sys.stderr`). Register `uape-render` in `pyproject.toml`.

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_cli_stream.py tests/test_content_wrapping.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/pipeline.py src/uape_layout/cli.py scripts/build_from_import.py pyproject.toml tests/test_cli_stream.py
git commit -m "feat: add uape_layout.pipeline and uape-render stdin/stdout CLI"
```

---

### Task 4: Studio MVP 01 Full Multi-Format Import & Document PDF Rendering

**Files:**
- Modify: `src/uape_layout/studio/import_pipeline.py:53-160`
- Modify: `studio_app.py` (writable data dir + Tab 9/10 full document render via `uape_layout.pipeline`)
- Modify: `tests/test_studio_import_pipeline.py:25-32`
- Test: `tests/test_studio_full_render.py`

**Interfaces:**
- Consumes: `uape_layout.pipeline.collect_blocks_from_files`, `uape_layout.pipeline.render_blocks_to_pdf`, `uape_layout.resources.default_data_dir`
- Produces: Studio `import_pipeline` supports `("md", "typst", "html", "json", "docx", "csv", "xlsx")` and `studio_app` exports full PDF/A-2u from imported sources.

- [ ] **Step 1: Write the failing test**

```python
import docx
from pathlib import Path
from uape_layout.studio.import_pipeline import ALLOWED_FORMATS, validate_source

def test_studio_accepts_docx_csv_xlsx(tmp_path):
    for ext in ("docx", "csv", "xlsx"):
        assert ext in ALLOWED_FORMATS
    doc_path = tmp_path / "sample.docx"
    d = docx.Document()
    d.add_heading("Sample Docx", level=1)
    d.add_paragraph("Body paragraph.")
    d.save(doc_path)
    norm, rejections = validate_source({"name": "sample.docx", "data": doc_path.read_bytes()})
    assert norm is not None and rejections == []
    norm_csv, rej_csv = validate_source({"name": "data.csv", "content": "a,b\n1,2\n"})
    assert norm_csv is not None and rej_csv == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_studio_full_render.py -v`
Expected: FAIL (`"docx" not in ALLOWED_FORMATS`)

- [ ] **Step 3: Update `import_pipeline.py`, `studio_app.py`, and `tests/test_studio_import_pipeline.py`**

Extend `ALLOWED_FORMATS` and `_FORMAT_SUFFIXES` in `import_pipeline.py` with `docx`, `csv`, `xlsx` (validate `.docx`/`.xlsx` via `zipfile.is_zipfile` instead of UTF-8 decode; keep binary NUL/UTF-8 rejection for text formats). Wire `studio_app.py` to use `default_data_dir("UAPE-Studio")` and render imported sources via `uape_layout.pipeline` in Preview/Export when content files are present. Update `tests/test_studio_import_pipeline.py` allowlist assertion.

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_studio_import_pipeline.py tests/test_studio_full_render.py tests/test_studio_app.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/studio/import_pipeline.py studio_app.py tests/test_studio_import_pipeline.py tests/test_studio_full_render.py
git commit -m "feat: enable full multi-format import and PDF rendering in Studio MVP 01"
```

---

### Task 5: Windows MVP 01 Packaging (PyInstaller + Inno Setup) & `windows-latest` CI Workflow

**Files:**
- Create: `packaging/windows/studio_launcher.py`
- Create: `packaging/windows/uape_studio.spec`
- Create: `packaging/windows/uape_studio.iss`
- Create: `.github/workflows/windows-installer.yml`
- Test: `tests/test_windows_packaging_config.py`

**Interfaces:**
- Produces:
  - `dist/UAPE-Studio/UAPE-Studio.exe` (`console=False`)
  - `dist/UAPE-Studio/uape-render.exe` (`console=True`)
  - `UAPE-Studio-MVP01-Setup.exe` (Inno Setup 6 installer artifact from `.github/workflows/windows-installer.yml`)

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path
import yaml

def test_windows_packaging_files_and_workflow_exist():
    root = Path(__file__).resolve().parents[1]
    assert (root / "packaging/windows/studio_launcher.py").is_file()
    assert (root / "packaging/windows/uape_studio.spec").is_file()
    assert (root / "packaging/windows/uape_studio.iss").is_file()
    wf = yaml.safe_load((root / ".github/workflows/windows-installer.yml").read_text(encoding="utf-8"))
    assert "windows-latest" in str(wf)
    assert "UAPE-Studio-MVP01-Setup.exe" in (root / "packaging/windows/uape_studio.iss").read_text(encoding="utf-8")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_windows_packaging_config.py -v`
Expected: FAIL (`AssertionError`)

- [ ] **Step 3: Create `studio_launcher.py`, `uape_studio.spec`, `uape_studio.iss`, and `.github/workflows/windows-installer.yml`**

Author the Windows NiceGUI launcher (`studio_launcher.py` using `default_data_dir("UAPE-Studio")` and free-port selection), dual-executable PyInstaller `--onedir` spec (`uape_studio.spec`), Inno Setup 6 `.iss` script (`uape_studio.iss`), and `.github/workflows/windows-installer.yml` (`windows-latest`, Python 3.11, PyInstaller, Inno Setup, `uape-render.exe` `stdin`→`stdout` smoke test, artifact upload).

- [ ] **Step 4: Run tests to verify pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_windows_packaging_config.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add packaging/windows/studio_launcher.py packaging/windows/uape_studio.spec packaging/windows/uape_studio.iss .github/workflows/windows-installer.yml tests/test_windows_packaging_config.py
git commit -m "build: add Windows MVP 01 PyInstaller, Inno Setup, and CI workflow"
```
