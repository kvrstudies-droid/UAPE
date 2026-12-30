# Algorithmic & Self-Checking Line Spacing Design

**Date:** 2026-12-30  
**Status:** Proposed (awaiting owner approval)  
**Branch:** `feat/telugu-typography-inline-spans`

---

## 1. Intent & Why

Currently, `resolve_typography_profile()` in `src/uape_layout/typography.py` uses static hardcoded constants (`0.90em` for Telugu, `0.72em` for English, `0.85em` for `compact_mobile`) with `top-edge: "bounds"` and `bottom-edge: "bounds"` for Telugu.

Two problems remain with static constants:
1. **Uneven baseline-to-baseline rhythm:** Per Typst's official `par` documentation, `leading` is the gap between the `bottom-edge` of line $i$ and the `top-edge` of line $i+1$, **not** baseline-to-baseline distance. Using `"bounds"` causes lines with tall Telugu vowel signs or deep stacked conjuncts to expand while plain lines shrink, producing jittery vertical rhythm down a paragraph.
2. **No measure awareness or collision feedback:** Wide measures (`a4`, `letter`) and narrow measures (`a6`, `mobile`) use the same Telugu leading (`0.90em` vs `0.85em`), and nothing verifies after rendering whether dense Telugu conjuncts (`ప్స`, `ర్త్స్న్య`, stacked *ottulu*) actually came too close or overlapped.

This design replaces the static constants with:
- an **OpenType font-metric + page-measure seed**, and
- a **bounded PyMuPDF self-checking loop** that measures rendered lines and widens `leading_em` automatically if any consecutive lines come too close.

---

## 2. Official Documentation & Algorithmic Grounding

| Source | Exact Rule / Contract Used |
| --- | --- |
| **Typst v0.15.1 `par` & `text` docs** (`typst.app/docs/reference/model/par/`, `.../text/text/`) | `baseline_to_baseline = top_edge + \|bottom_edge\| + leading`. Explicit `top-edge` / `bottom-edge` + `leading` locks every line to a consistent baseline-to-baseline distance. |
| **OpenType 1.9.1 `OS/2` & `hhea` spec** (`learn.microsoft.com/en-us/typography/opentype/spec/os2`) | Default font line-height ratio is `(sTypoAscender - sTypoDescender + sTypoLineGap) / unitsPerEm` (read from vendored `.ttf` files via `fontTools 4.69.1`). |
| **Bringhurst (*Elements of Typographic Style*) & Tinker-Paterson** | Comfortable reading measure is `45–75 ch` (~`25–42 em`). Wider measures require additional leading so the eye tracks back cleanly; narrow columns (`a6`, `mobile`) require tighter leading. |
| **PyMuPDF `Page.get_text("dict")`** (`pymupdf.readthedocs.io/en/latest/app1.html`) | Returns `blocks → lines → bbox` `(x0, y0, x1, y1)` in PDF points for every rendered line, reflecting actual shaped glyph ink bounds. |

---

## 3. Goals, Non-Goals, and Anti-Goals

### Goals
- Compute deterministic initial `top_edge`, `bottom_edge`, and `leading_em` from the active vendored font's OpenType metrics and `PageGeometry.usable_w_pt`.
- Lock lines to a uniform baseline-to-baseline rhythm (replacing `"bounds"` with `"ascender"`/`"descender"` or calibrated em edges where appropriate, while guaranteeing collision-free clearance).
- Run a bounded self-checking loop (max 3 passes) after rendering when `typography_profile` is enabled and `leading_em` was not explicitly pinned by the caller: measure consecutive line gaps via `page.get_text("dict")` and widen `leading_em` if any line pair is below safe clearance.
- Keep `TypstMasterRenderer.render(..., typography_profile=None)` **100% byte-identical** to the legacy path.

### Non-Goals
- Changing `LCC-1.0.0` (`layout_composition.py`) failure codes or forcing LCC on every render.
- Per-paragraph variable leading inside a single document (body rhythm should stay uniform across the document).
- Introducing wall-clock timestamps, randomness, or non-deterministic heuristics.

### Anti-Goals
- Unbounded re-compile loops (must be strictly capped at 3 passes and monotonically non-decreasing in `leading_em`).
- Guessing font metrics from font family names instead of reading the actual `.ttf` tables.

---

## 4. Constraints

- **FA-1.0.0:** Only read `.ttf` files registered in `fonts/manifest.json` (`Noto Sans Telugu`, `Noto Serif Telugu`, `Tiro Telugu`, or Typst-embedded fallback constants when no `.ttf` path applies).
- **Determinism:** Identical inputs produce byte-identical `typography_profile` JSON and PDF bytes.
- **Explicit Caller Override:** If the caller explicitly sets `TypographyProfile(leading_em=...)`, respect that exact value and skip automatic widening.

---

## 5. Approaches Considered

- **Approach A (Selected): Font-Metric + Measure-Aware Seed in `typography.py` + Bounded PyMuPDF Line-Gap Loop in `typst_renderer.py`.** Works automatically for every `--typography auto` render (`cli.py`, `pipeline.py`, Studio), leaves `LCC-1.0.0` untouched, and only re-compiles when a tight/colliding line pair is actually detected.
- **Approach B (Rejected): Put the loop inside `layout_composition.py` (`LCC-1.0.0`).** Only runs when callers opt into `build_plan()` + `plan_to_layout_state()`, leaving standard `--typography auto` renders unprotected.
- **Approach C (Rejected): Typst-only `context` + `measure()`.** Typst `measure()` reports conceptual text frames rather than shaped ink bounds, and Typst docs warn against layout-mutating `context`/`state` loops failing to converge.

---

## 6. Architecture & Data Flow (Approach A)

### 6.1 OpenType Vertical Metrics Reader (`src/uape_layout/typography.py`)
Add `read_font_vertical_metrics(font_family: Optional[str]) -> FontVerticalMetrics`:
- Looks up the regular face `.ttf` in `fonts/manifest.json` for `font_primary_te` (defaulting to `Noto Serif Telugu` for Telugu, or standard Latin ratios when English-only).
- Uses `fontTools.ttLib.TTFont(..., lazy=True)` to read:
  - `upm = head.unitsPerEm`
  - `ascender_em = OS/2.sTypoAscender / upm`
  - `descender_em = OS/2.sTypoDescender / upm` (negative)
  - `line_gap_em = OS/2.sTypoLineGap / upm`
  - `win_ascent_em = OS/2.usWinAscent / upm`
  - `win_descent_em = OS/2.usWinDescent / upm` (positive)
- Results are cached in-process (`@lru_cache`) by resolved font path.

### 6.2 Measure-Aware Leading Seed (`src/uape_layout/typography.py`)
Extend `resolve_typography_profile(...)`:
- Resolve `usable_w_pt` via `resolve_page_geometry(page_preset or "a4").usable_w_pt` and body size (`10.5pt` default, `10.0pt` for `a6`/`mobile`).
- Compute `measure_em = usable_w_pt / body_size_pt`.
- **Measure adjustment (`delta_measure_em`):**
  - Clamp `measure_em` to `[22.0, 50.0]`.
  - Normalized around `34.0 em` (`~66 ch` Bringhurst optimum): `delta_measure_em = clamp((measure_em - 34.0) * 0.008, -0.06, +0.10)`.
  - Wide pages (`a4`: `~41.6 em`) gain `+0.06 em`; narrow pages (`a6`/`mobile`: `~24.7–26.6 em`) tighten by `-0.06 em`.
- **Metric-derived base leading:**
  - `typo_span_em = ascender_em - descender_em + line_gap_em`
  - `win_span_em = win_ascent_em + win_descent_em`
  - For Telugu (`is_telugu=True`): use `top_edge="ascender"`, `bottom_edge="descender"` for uniform baseline-to-baseline rhythm, and set `base_leading_em = round(max(0.75, (win_span_em - (ascender_em - descender_em)) + 0.35 + delta_measure_em), 3)` (clamped to `[0.72, 1.15]`).
  - For English (`is_telugu=False`): `top_edge="ascender"`, `bottom_edge="descender"`, `base_leading_em = round(clamp(0.68 + delta_measure_em, 0.62, 0.82), 3)`.
- Track `"auto_leading": model.leading_em is None and model.preset in ("auto", "compact_mobile", "telugu_book")` in the resolved dict (or pass a flag to the renderer) so the self-checking loop knows whether it is allowed to widen `leading_em`.

### 6.3 Bounded Self-Checking Line-Gap Loop (`typst_renderer.py` + `src/uape_layout/typography.py`)
Add `inspect_rendered_line_gaps(pdf_bytes: bytes, *, min_gap_pt: float = 1.2) -> LineGapAudit`:
- Opens `pdf_bytes` with `pymupdf.open(stream=pdf_bytes, filetype="pdf")`.
- Iterates `page.get_text("dict")["blocks"]` (`type == 0`, text blocks):
  - Filters lines with horizontal direction `(1, 0)` and non-empty spans.
  - Sorts lines top-to-bottom by `bbox[1]`.
  - For consecutive lines in the same block that do **not** share the same baseline (`abs(line_b.bbox[1] - line_a.bbox[1]) > 2.0`), computes `gap_pt = line_b.bbox[1] - line_a.bbox[3]`.
  - Tracks `min_gap_pt_observed` and counts pairs where `gap_pt < min_gap_pt` (default `1.2pt`, i.e., ~`0.11em` minimum clear air between descender ink and next-line ascender ink).
- In `TypstMasterRenderer.render(...)`:
  - After compiling pass 1, if `resolved_typography is not None` and `leading_em` was not explicitly pinned by the caller:
    - Run `inspect_rendered_line_gaps(pdf_bytes)`.
    - While `audit.tight_pairs > 0` and `attempt < 3` and `leading_em < 1.45`:
      - Compute `step_em = max(0.06, round((min_gap_pt - audit.min_gap_pt_observed) / body_size_pt + 0.04, 3))`
      - Set `leading_em = min(1.45, round(leading_em + step_em, 3))`
      - Re-serialize `sys_inputs["typography_profile"]` and re-compile.

---

## 7. Verification Plan

1. **Unit tests (`tests/test_typography_profile.py`):**
   - `read_font_vertical_metrics` returns valid `OS/2` & `hhea` metrics for all 3 vendored Telugu fonts.
   - Measure-aware seed produces wider `leading_em` on `a4` than `a6`/`mobile`.
   - Explicit `leading_em` override is never mutated.
   - `inspect_rendered_line_gaps` detects synthetic tight/overlapping line bboxes and passes clean ones.
2. **Integration & Proof Matrix (`tests/test_telugu_proof_matrix.py`):**
   - Dense stacked Telugu conjuncts (`ర్త్స్న్య`, `క్ఖ`, `జ్జ్వ`, ` క్కిం`) across all 3 vendored fonts × 5 presets (`a4`, `a5`, `a6`, `mobile`, `letter`) converge within `<= 3` passes with `audit.tight_pairs == 0` and preserved Unicode copy/search.
3. **Byte-identity & Contract Gates:**
   - Default render (`typography_profile=None`) remains byte-identical.
   - `font_assurance check`, `layout_composition check`, `color_engine check`, `test_golden_baseline_default_path.py` all pass.
