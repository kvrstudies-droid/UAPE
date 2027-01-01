# Algorithmic & Self-Checking Line Spacing (v2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace static `leading_em` constants in `TypographyProfile` with a deterministic OpenType (`hhea` + `OS/2` + `uharfbuzz` conjunct extent) and `ch`-measure-aware seed, paired with a risk-gated two-tier self-checking loop (`rawdict` baseline rhythm + `get_pixmap` ink projection) in `TypstMasterRenderer.render()`.

**Architecture:** Precompute hash-pinned `fonts/metrics.json` from vendored `.ttf` files (with `fontTools` + `uharfbuzz` runtime fallback), resolve `top_edge="ascender"` / `bottom_edge="descender"` + `seed` in `src/uape_layout/typography.py`, and run the bounded monotonic widening loop (`+0.05em`, max 3 passes) in `typst_renderer.py` only when risk-gated or `proof_mode=True`.

**Tech Stack:** Python 3.12, `typst==0.15.2` (compiler `0.15.1`), `pymupdf==1.28.2`, `fonttools==4.69.1`, `uharfbuzz==0.57.0`, `numpy==2.5.5`, `pydantic>=2.0`.

**Spec:** `docs/superpowers/specs/2026-12-30-algorithmic-line-spacing-design.md`

## Global Constraints

- Pinned toolchain: `typst==0.15.2`, `pymupdf==1.28.2`, `fonttools==4.69.1`, `uharfbuzz==0.57.0`, `numpy==2.5.5` (explicitly listed in `pyproject.toml` if missing).
- FA-1.0.0: Only read `.ttf` files registered in `fonts/manifest.json`; verify `source_hash` (SHA-256) against `fonts/metrics.json`.
- Byte-identity: `TypstMasterRenderer.render(..., typography_profile=None)` MUST remain 100% byte-identical to pre-change output.
- Explicit override: `leading_explicit: bool` (when `leading_em` is explicitly supplied) MUST never be mutated by seed or post-render loop.
- Determinism: Zero wall-clock fields or randomness; bounded loop max 3 passes, fixed `+0.05em` step, cap `1.45em` or `+0.20em` total widen.
- `LCC-1.0.0`: Do not alter `layout_composition.py` failure codes.

## Review Focus

1. **`Tiro Telugu` `hhea` under-coverage (`hhea_span = 1.000em` vs `te_cmap_span = 1.572em`):** Verify `collision_leading` raises `seed` above `0.672em` before compile #1 so conjuncts never collide.
2. **Multi-font / inline-span maxing:** When a document mixes `Tiro Telugu` with `Noto Sans Telugu` or inline Latin/sub/super spans, verify `resolve_document_metrics()` takes the max vertical envelope across active fonts.
3. **Mixed-size spans in `rawdict` baseline audit:** Headings, footnotes, or `sub`/`super` spans on the same line share `origin.y` or differ in font size (`±1.0pt` filter); verify baseline audit groups by `(page, block_no)`, `x`-overlap `> 50%`, same size `±1.0pt`, direction `(1, 0)`.
4. **Synthetic ink overlap in `get_pixmap(dpi=250)`:** Verify the pixmap ink-projection detector actually catches overlapping glyphs on a tight-leading synthetic PDF (`leading=0.10em`) and triggers widening, while passing clean renders.
5. **Low-risk fast path:** English-only or low-risk renders must skip Tier 2 post-render pixmap inspection (`passes == 1`) unless `proof_mode=True`.

---

### Task 1: OpenType + HarfBuzz Font Metrics Reader & `fonts/metrics.json`

**Files:**
- Create: `src/uape_layout/font_metrics.py`
- Create: `fonts/metrics.json`
- Test: `tests/test_font_metrics.py`

**Interfaces:**
- Produces: `FontVerticalMetrics` (Pydantic/dataclass with `upm`, `hhea_asc_em`, `hhea_desc_em`, `hhea_gap_em`, `hhea_span_em`, `typo_asc_em`, `typo_desc_em`, `typo_gap_em`, `use_typo`, `win_asc_em`, `win_desc_em`, `glyph_ymax_em`, `glyph_ymin_em`, `glyph_span_em`, `shaped_span_em`, `avg_advance_em`, `source_hash`), `compute_font_vertical_metrics(font_path: Path, family: str) -> FontVerticalMetrics`, `load_vendored_metrics() -> Dict[str, FontVerticalMetrics]`, `aggregate_document_metrics(families: Sequence[str]) -> FontVerticalMetrics`.

- [ ] **Step 1: Write the failing test in `tests/test_font_metrics.py`**

```python
from pathlib import Path
from uape_layout.font_metrics import (
    aggregate_document_metrics,
    compute_font_vertical_metrics,
    load_vendored_metrics,
)

def test_vendored_metrics_json_matches_ttf_hashes():
    metrics = load_vendored_metrics()
    assert set(metrics) >= {"Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu"}
    tiro = metrics["Tiro Telugu"]
    assert tiro.hhea_span_em == 1.0
    assert tiro.glyph_span_em > tiro.hhea_span_em
    assert tiro.shaped_span_em > tiro.hhea_span_em
    assert tiro.use_typo is True

def test_aggregate_document_metrics_takes_max_across_fonts():
    agg = aggregate_document_metrics(["Noto Serif Telugu", "Tiro Telugu"])
    metrics = load_vendored_metrics()
    assert agg.glyph_span_em == max(
        metrics["Noto Serif Telugu"].glyph_span_em,
        metrics["Tiro Telugu"].glyph_span_em,
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_font_metrics.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'uape_layout.font_metrics'`)

- [ ] **Step 3: Implement `src/uape_layout/font_metrics.py` and generate `fonts/metrics.json`**

Implement `compute_font_vertical_metrics` using `fontTools.ttLib.TTFont` (`head.unitsPerEm`, `hhea`, `OS/2`, `fsSelection & 0x0080`, Telugu cmap `U+0C00..U+0C7F`, `hmtx` `అ, క, గ` + `0`) and `uharfbuzz` (`ర్త్స్న్య`, `క్ఖ`, `జ్జ్వ`, `క్కిం`, `ప్ప`, `తెలుగు` via `BoundsPen`), plus `load_vendored_metrics()` reading `fonts/metrics.json` (hash-verified against `fonts/manifest.json` with runtime fallback) and `aggregate_document_metrics()`. Generate `fonts/metrics.json`.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_font_metrics.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/font_metrics.py fonts/metrics.json tests/test_font_metrics.py
git commit -m "feat: add OpenType and uharfbuzz font vertical metrics reader and pinned metrics.json"
```

---

### Task 2: Principled `hhea` + `ch`-Measure-Aware Seed in `typography.py`

**Files:**
- Modify: `src/uape_layout/typography.py`
- Modify: `pyproject.toml` (pin `fonttools>=4.69.1`, `uharfbuzz>=0.57.0` if absent)
- Test: `tests/test_typography_profile.py`

**Interfaces:**
- Consumes: `aggregate_document_metrics` from `uape_layout.font_metrics`; `resolve_page_geometry` from `uape_layout.design_engine_geometry`.
- Produces: `TypographyProfile` (adds `leading_explicit` semantics), `count_dense_telugu_conjuncts(manifest: Any) -> int`, updated `resolve_typography_profile(...)` returning `leading_explicit: bool`, `top_edge="ascender"`, `bottom_edge="descender"`, and `metrics_audit: Dict[str, Any]`.

- [ ] **Step 1: Write failing tests in `tests/test_typography_profile.py`**

Add tests asserting:
1. `resolve_typography_profile("auto", default_lang="te", page_preset="a4", has_telugu=True)` returns `top_edge == "ascender"`, `bottom_edge == "descender"`, `leading_explicit is False`, and `metrics_audit` containing `hhea_span_em`, `glyph_span_em`, `shaped_span_em`, `collision_leading_em`, `measure_ch`, `delta_measure_em`, `seed_em`.
2. Measure monotonicity in `ch`: `a4` (`leading_em`) > `a6` (`leading_em`) for both Telugu and English, and Telugu `seed` never drops below `collision_leading_em` (especially for `font_primary_te="Tiro Telugu"`).
3. Explicit `TypographyProfile(leading_em=0.80)` sets `leading_explicit is True` and preserves `leading_em == 0.80`.

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_typography_profile.py -v`
Expected: FAIL (`KeyError: 'leading_explicit'` / `metrics_audit`)

- [ ] **Step 3: Update `src/uape_layout/typography.py`**

Implement `count_dense_telugu_conjuncts(manifest)` (counts syllables with `U+0C4D` virama stacking or vowel-sign combinations), `measure_ch = usable_w_pt / (avg_advance_em * body_size_pt)`, `delta_measure_ch`, `collision_leading = max(0.0, max(glyph_span_em, shaped_span_em) - hhea_span_em + 0.10)`, `seed = round(clamp(max(collision_leading, readability), 0.62, 1.20), 4)`, and emit `leading_explicit` + `metrics_audit`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_typography_profile.py tests/test_import_integrity.py tests/test_invariant_no_backend_imports.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/typography.py tests/test_typography_profile.py pyproject.toml
git commit -m "feat: replace static leading with hhea+conjunct collision floor and ch-measure seed"
```

---

### Task 3: Risk-Gated Two-Tier Self-Checking Loop (`rawdict` + `get_pixmap`)

**Files:**
- Create: `src/uape_layout/line_spacing_audit.py`
- Modify: `typst_renderer.py:109-210`
- Test: `tests/test_line_spacing_convergence.py`

**Interfaces:**
- Consumes: `resolve_typography_profile`, `count_dense_telugu_conjuncts` from `uape_layout.typography`; `uharfbuzz` proof extent from `uape_layout.font_metrics`.
- Produces: `LineSpacingAudit(baseline_variance_pt: float, mean_baseline_step_pt: float, ink_overlap_count: int, min_ink_gap_px: float, tight_pairs: int)`, `audit_rendered_line_spacing(pdf_bytes: bytes, *, expected_step_pt: Optional[float] = None, dpi: int = 250) -> LineSpacingAudit`, and `TypstMasterRenderer.render(..., proof_mode: bool = False)` risk-gated loop.

- [ ] **Step 1: Write failing tests in `tests/test_line_spacing_convergence.py`**

Add tests for:
1. `audit_rendered_line_spacing` on a synthetic tight-leading (`0.10em`) Telugu conjunct PDF detects `ink_overlap_count > 0`.
2. `audit_rendered_line_spacing` on a clean PDF with mixed-size headings + `sub`/`super` inline spans returns `baseline_variance_pt < 0.5` and `ink_overlap_count == 0`.
3. `TypstMasterRenderer.render(..., typography_profile="auto")` on an English-only doc runs 1 compile (fast path), while `proof_mode=True` or dense Telugu doc runs Tier 2 audit and converges in `<= 3` passes with `+0.05em` steps, never mutating `leading_explicit=True` and keeping `typography_profile=None` byte-identical.

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_line_spacing_convergence.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'uape_layout.line_spacing_audit'`)

- [ ] **Step 3: Implement `src/uape_layout/line_spacing_audit.py` and wire into `typst_renderer.py`**

Implement `rawdict` `origin[1]` grouping by `(page, block_no)` (`dir == (1, 0)`, `x`-overlap `> 50%`, font size `±1.0pt`) and `get_pixmap(dpi=250)` numpy horizontal ink-band overlap check (`gray < 235`, min clear gap `>= 2px`). Wire into `TypstMasterRenderer.render()` with risk gate and bounded loop (`range(3)`, `+0.05em`, cap `1.45em` / `+0.20em` total widen).

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_line_spacing_convergence.py tests/test_typography_profile.py tests/test_inline_spans.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/uape_layout/line_spacing_audit.py typst_renderer.py tests/test_line_spacing_convergence.py
git commit -m "feat: add risk-gated rawdict baseline and pixmap ink-projection self-check loop"
```

---

### Task 4: Proof Matrix Upgrade & Repository Gate Verification

**Files:**
- Modify: `tests/test_telugu_proof_matrix.py`

- [ ] **Step 1: Upgrade `tests/test_telugu_proof_matrix.py` assertions**

Require for all 3 vendored fonts × 5 page presets (`a4`, `a5`, `a6`, `mobile`, `letter`):
- `baseline_variance_pt < 0.5`
- `ink_overlap_count == 0`
- Unicode text extraction/search preserved
- `compile_passes <= 3`

- [ ] **Step 2: Run Proof Matrix + all repository gates**

Run:
```bash
PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_telugu_proof_matrix.py tests/test_font_metrics.py tests/test_typography_profile.py tests/test_line_spacing_convergence.py tests/test_golden_baseline_default_path.py tests/test_inline_spans.py tests/test_content_wrapping.py tests/test_layout_composition.py -q
PYTHONPATH=src:. .venv/bin/python -m uape_layout.font_assurance check
PYTHONPATH=src:. .venv/bin/python -m uape_layout.layout_composition check
PYTHONPATH=src:. .venv/bin/python -m uape_layout.color_engine check
```
Expected: All PASS, exit 0.

- [ ] **Step 3: Commit**

```bash
git add tests/test_telugu_proof_matrix.py
git commit -m "test: enforce baseline rhythm and pixmap ink-overlap gates across Telugu proof matrix"
```
