# Unified `TypographyProfile` (`auto`), `a6` Preset, Inline `sub`/`super`/`underline`, & Telugu Proof Matrix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an opt-in `TypographyProfile` (`auto` + Word/Docs paragraph & table controls) and `a6` preset, extend `TextSpan` + `markdown_parser.py` + `master.typ` for `~sub~`, `^super^`, and `++underline++`, and add an automated Telugu Proof Matrix & PyMuPDF copy/search test suite.

**Architecture:** `uape_layout.typography` resolves a deterministic JSON dict for `sys.inputs.typography_profile` (omitted by default so existing `a4` renders stay byte-identical), forwarded through `batch_orchestrator`, `convergence_engine`, `typst_renderer`, and `cli`. `TextSpan` gains `sub`, `super`, `underline` flags wired from `markdown_parser.py` (`sub_plugin`, `sup_plugin`, `++underline++`) into `master.typ` `render-spans`.

**Tech Stack:** Python 3.12, Pydantic v2, `markdown-it-py` + `mdit-py-plugins` (`subscript`, `superscript`), Typst `0.15.2` binding (compiler `0.15.1`), PyMuPDF (`fitz`).

**Spec:** [2026-12-30-telugu-typography-inline-spans-design.md](file:///home/antigravity/kvrstudies-droid/UAPE/docs/superpowers/specs/2026-12-30-telugu-typography-inline-spans-design.md)

## Global Constraints
- **FA-1.0.0:** `ignore_system_fonts=True` at every compile point; no `covers:` descriptors, no `script:` override, only vendored/Typst-embedded/matplotlib-DejaVu fonts.
- **LCC-1.0.0 / VCC-1.0.0:** Default `a4` render (no `typography_profile`) and `tests/baselines/*` must remain byte-identical.
- **CWC v1.0.0:** Update `docs/uape-universal-content-wrapping-protocol.md` + `contracts/content-wrapping-1.0.0.md` and run `contracts/generate_traceability.py`.

---

### Task 1: `uape_layout.typography` Module (`TypographyProfile` + `auto` Resolution)
**Files:**
- Create: `src/uape_layout/typography.py`
- Test: `tests/test_typography_profile.py`

- [ ] **Step 1:** Write failing tests in `tests/test_typography_profile.py` for `TypographyProfile`, `resolve_typography_profile` (`auto` Telugu + `a4` vs `auto` Telugu + `mobile`/`a6` vs `auto` English + `a4` vs `Tiro Telugu` emph italic), and deterministic JSON output.
- [ ] **Step 2:** Run `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_typography_profile.py -v` (confirm RED).
- [ ] **Step 3:** Implement `src/uape_layout/typography.py` (`TypographyProfile`, `resolve_typography_profile`, `manifest_has_telugu`).
- [ ] **Step 4:** Run pytest (confirm GREEN) and commit.

### Task 2: Wire `typography_profile` & `a6` Preset Through `master.typ`, Renderers, & CLI
**Files:**
- Modify: `master.typ`, `typst_renderer.py`, `convergence_engine.py`, `batch_orchestrator.py`, `src/uape_layout/pipeline.py`, `src/uape_layout/cli.py`
- Test: `tests/test_typography_profile.py` (append integration + byte-identity tests)

- [ ] **Step 1:** Add failing tests verifying `a6` PDF dimensions, `typography_profile=None` byte-identical `a4` render, `typography_profile="auto"` Telugu compilation, and `uape-render --typography auto --preset a6`.
- [ ] **Step 2:** Run pytest (confirm RED).
- [ ] **Step 3:** Update `master.typ` (`a6` preset + `sys.inputs.typography_profile` rules), `typst_renderer.py`, `convergence_engine.py`, `batch_orchestrator.py`, `pipeline.py`, and `cli.py`.
- [ ] **Step 4:** Run `tests/test_typography_profile.py`, `tests/test_layout_composition.py`, `tests/test_cli_stream.py` (confirm GREEN) and commit.

### Task 3: Extend `TextSpan`, `markdown_parser.py`, `master.typ`, & Protocol for `sub` / `super` / `underline`
**Files:**
- Modify: `src/uape_layout/schema.py`, `src/uape_layout/parsers/markdown_parser.py`, `master.typ`, `docs/uape-universal-content-wrapping-protocol.md`, `contracts/content-wrapping-1.0.0.md`
- Regenerate: `contracts/content-wrapping-1.0.0.traceability.csv`
- Test: `tests/test_inline_spans.py`

- [ ] **Step 1:** Write failing tests in `tests/test_inline_spans.py` verifying `~sub~`, `^super^`, `++underline++` in English and Telugu prose + CWC `validate_text()` acceptance + PDF compilation.
- [ ] **Step 2:** Run pytest (confirm RED).
- [ ] **Step 3:** Add `sub`, `super`, `underline` (`bool = False`) to `TextSpan`; enable `sub_plugin`, `sup_plugin`, and `++underline++` rule in `markdown_parser.py`; render `#sub[...]`, `#super[...]`, `#underline(evade: true)[...]` in `master.typ`; update protocol + contract + run `contracts/generate_traceability.py`.
- [ ] **Step 4:** Run `tests/test_inline_spans.py`, `tests/test_content_wrapping.py`, `tests/test_content_wrapping_fuzz.py` (confirm GREEN) and commit.

### Task 4: Automated Telugu Proof Matrix & PyMuPDF Copy/Search Gate
**Files:**
- Create: `tests/test_telugu_proof_matrix.py`

- [ ] **Step 1:** Write `tests/test_telugu_proof_matrix.py` compiling worst-case Telugu conjuncts (`క్ష`, `త్ర`, `జ్ఞ`, `శ్రీ`, `U+0C5D`, `U+0C34`), mixed Telugu+English+digits, `~sub~`, `^super^`, `++underline++`, and tabular table numbers across `("Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu")` × `("a4", "a5", "a6", "mobile", "letter")` with `typography_profile="auto"`, asserting zero warnings, valid PDF, font embedding, and PyMuPDF Unicode text extraction/search.
- [ ] **Step 2:** Run `tests/test_telugu_proof_matrix.py` + full acceptance gates (`font_assurance check`, `layout_composition check`, `pytest -q`).
- [ ] **Step 3:** Commit `tests/test_telugu_proof_matrix.py`.
