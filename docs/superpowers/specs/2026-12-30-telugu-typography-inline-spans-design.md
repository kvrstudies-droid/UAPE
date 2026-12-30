# Design: Unified `TypographyProfile` (`auto`), `a6` Preset, Inline `sub`/`super`/`underline`, & Telugu Proof Matrix

**Date:** 2026-12-30  
**Status:** Approved (Approach 1 + Approach X + Telugu Proof Matrix)  
**Branch:** `feat/telugu-typography-inline-spans` (base `origin/main` `8f5ac55`)

---

## 1. Intent & Why

UAPE already ships vendored OFL-1.1 Telugu fonts (`Noto Sans Telugu`, `Noto Serif Telugu`, `Tiro Telugu` — `FA-1.0.0`), `TypstMasterRenderer` (`typst==0.15.2` / compiler `0.15.1`, `ignore_system_fonts=True`, `pdf_standards="a-2u"`), and ADE (`50dbe38`) leading/justification tuning in `master.typ`. However, three gaps remain for Word/Google Docs parity and Telugu robustness:

1. **No unified opt-in `TypographyProfile` (`auto` + Word/Docs paragraph & table controls):** `master.typ` has no `sys.inputs.typography_profile` for `auto` Telugu/narrow-page tuning (`top-edge: "bounds"`/`"ascender"`, `hyphenate: false` for Telugu, `justification-limits` tracking, `first-line-indent`, `hanging-indent`, `align`, `number-width: "tabular"` in tables, and `emph` fallback for non-italic Telugu families) or an `a6` page preset.
2. **No prose `sub` / `super` / `underline` inline spans:** `TextSpan` (`src/uape_layout/schema.py`) only supports `bold`, `italic`, `code`, and `link`. Authors cannot use `~sub~`, `^super^`, or `++underline++` in Markdown prose.
3. **No automated Telugu Proof Matrix & PDF copy/search gate:** No test suite compiles all 3 vendored Telugu families across `a4`, `a5`, `a6`, `mobile`, and `letter` to verify zero errors, font embedding, and PyMuPDF Unicode text extraction/search (guarding against Typst issue `#4225`).

---

## 2. Official Documentation & Repo Constraints (Pre-Code Gate)

- **Typst v0.15.1 (`typst==0.15.2` binding):** Verified against `typst.app/docs/reference/text/text/`, `.../model/par/`, `.../text/sub/`, `.../text/super/`, `.../text/underline/`, and live `typst.compile()` probe in `.venv`.
- **Forbidden by `AGENTS.md` / `FA-1.0.0` / `ADR-0004`:** No `covers:` font descriptors, no `script:` override, no `--no-pdf-tags`, no network font fetch, no non-admitted fonts (`Mandali`, `Ramabhadra`, `Suranna`, `Anek Telugu`, `Lohit Telugu`).
- **Byte-identical default:** When `typography_profile` is `None` (not supplied), `master.typ` falls back to its existing rules so default `a4` renders and `tests/baselines/*` remain byte-identical.

---

## 3. Architecture & Component Design

### 3.1 `uape_layout.typography` (`src/uape_layout/typography.py`)
- **`TypographyProfile` (frozen Pydantic/dataclass model):**
  - `preset: Literal["auto", "telugu_book", "english_default", "compact_mobile"] = "auto"`
  - `align: Optional[Literal["left", "center", "right", "justify"]] = None`
  - `justify: Optional[bool] = None`
  - `leading_em: Optional[float] = None`
  - `spacing_em: Optional[float] = None`
  - `first_line_indent_em: float = 0.0`
  - `hanging_indent_em: float = 0.0`
  - `top_edge: Optional[Literal["ascender", "cap-height", "x-height", "baseline", "bounds"]] = None`
  - `bottom_edge: Optional[Literal["baseline", "descender", "bounds"]] = None`
  - `tracking_min_em: float = 0.0`
  - `tracking_max_em: float = 0.0`
  - `hyphenate: Optional[bool] = None`
  - `tabular_tables: bool = False`
  - `telugu_emph_mode: Literal["auto", "italic", "bold", "accent"] = "auto"`
- **`resolve_typography_profile(profile, *, default_lang, page_preset, has_telugu, font_primary_te) -> Dict[str, Any]`:**
  - When `preset == "auto"`:
    - Detects Telugu (`default_lang == "te"` or `has_telugu` or `font_primary_te` set) and narrow pages (`page_preset in ("mobile", "a6")`).
    - For Telugu: sets `leading_em = 0.90`, `spacing_em = 1.35`, `top_edge = "bounds"`, `bottom_edge = "bounds"`, `hyphenate = False`, `tracking_min_em = -0.01`, `tracking_max_em = 0.02`, `tabular_tables = True`, and `telugu_emph_mode = "bold"` unless `font_primary_te == "Tiro Telugu"` (which has an Italic face).
    - For narrow pages (`mobile`, `a6`): sets `justify = False` (`align = "left"`).
    - For English wide pages (`a4`, `letter`, `a5`): sets `leading_em = 0.72`, `spacing_em = 1.25`, `justify = True`, `tabular_tables = True`.
  - Produces a deterministic JSON-serializable dict for `sys.inputs.typography_profile`.

### 3.2 Renderer, CLI, and `master.typ` Wiring
- **`typst_renderer.py`, `convergence_engine.py`, `batch_orchestrator.py`:** Accept optional `typography_profile: Optional[Union[TypographyProfile, Dict[str, Any], str]] = None` (default `None` → omitted from `sys.inputs`, preserving byte-identical default renders).
- **`uape_layout.cli` (`uape-render`):** Add `--typography <auto|telugu_book|english_default|compact_mobile>` (optional; default `None`) and add `"a6"` to `--preset`.
- **`master.typ`:**
  - Add `else if page-preset == "a6" { set page(paper: "a6", margin: (top: 10mm, bottom: 10mm, left: 9mm, right: 9mm)); set text(size: 9.5pt); body }`.
  - Read `sys.inputs.typography_profile` if present and non-empty; apply `set text(...)`, `set par(...)`, `show table: set text(number-width: "tabular")`, and `show emph: ...` when `telugu_emph_mode == "bold"`.

### 3.3 Inline `sub` / `super` / `underline` (`schema.py`, `markdown_parser.py`, `master.typ`, CWC docs)
- **`src/uape_layout/schema.py`:** Extend `TextSpan` with `sub: bool = False`, `super: bool = False`, `underline: bool = False` (all default `False` for full backwards compatibility).
- **`src/uape_layout/parsers/markdown_parser.py`:**
  - Enable `mdit_py_plugins.subscript.sub_plugin` (`~sub~`) and `mdit_py_plugins.superscript.sup_plugin` (`^super^`), plus a small `++underline++` inline rule (`underline_open`/`underline_close`).
  - Map `sub_open`/`sub_close`, `sup_open`/`sup_close`, `underline_open`/`underline_close` in `_parse_inline_tokens`.
- **`master.typ` (`render-spans`):** Wrap `styled` with `#underline(evade: true)[...]` when `span.underline`, `#sub[...]` when `span.sub`, and `#super[...]` when `span.super`.
- **Docs & Contract:** Update `docs/uape-universal-content-wrapping-protocol.md` and `contracts/content-wrapping-1.0.0.md` (allowing `~sub~`, `^super^`, `++underline++`), then run `contracts/generate_traceability.py`.

### 3.4 Telugu Proof Matrix & PDF Copy/Search Gate (`tests/test_telugu_proof_matrix.py`)
- Compile a worst-case Telugu + English proof document (conjuncts `క్ష`, `త్ర`, `జ్ఞ`, `శ్రీ`, `U+0C5D`, `U+0C34`, mixed Telugu+English+digits, `~sub~`, `^super^`, `++underline++`, tabular numbers, `1/2`) across all 3 vendored fonts (`Noto Sans Telugu`, `Noto Serif Telugu`, `Tiro Telugu`) × page sizes (`a4`, `a5`, `a6`, `mobile`, `letter`) with `typography_profile="auto"`.
- Assert zero Typst warnings, valid PDF bytes, embedded vendored fonts, and PyMuPDF (`fitz`) text extraction containing key Telugu + English substrings (guarding against Typst `#4225`).
