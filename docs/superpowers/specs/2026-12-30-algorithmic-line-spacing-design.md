# Algorithmic & Self-Checking Line Spacing Design (v2)

**Date:** 2026-12-30  
**Status:** Proposed v2 (updated after MoE + FDE Deep Research Verdict)  
**Branch:** `feat/telugu-typography-inline-spans`

---

## 1. Intent & Why

Currently, `resolve_typography_profile()` in `src/uape_layout/typography.py` uses static constants (`0.90em` for Telugu, `0.72em` for English, `0.85em` for `compact_mobile`) with `top-edge: "bounds"` and `bottom-edge: "bounds"` for Telugu.

Two problems remain with static constants:
1. **Uneven baseline-to-baseline rhythm:** Per Typst's `par` documentation, `leading` is the gap between `bottom-edge` of line $i$ and `top-edge` of line $i+1$, **not** baseline-to-baseline distance. Using `"bounds"` causes lines with tall Telugu vowel signs or deep stacked conjuncts to expand while plain lines shrink, producing jittery vertical rhythm.
2. **No font-metric collision floor, measure awareness, or post-render verification:** Wide (`a4`, `letter`) and narrow (`a6`, `mobile`) pages need measure-aware leading, and fonts whose Telugu glyph/conjunct extent exceeds `hhea` ascender/descender (e.g., `Tiro Telugu` where `hhea_span = 1.000em` while `te_cmap_span = 1.572em` and `uharfbuzz` shaped conjuncts reach `1.357em`) require a collision-aware floor plus a real ink/baseline verification loop.

---

## 2. Verified Environment, Official Docs & Empirical Font Dump

Pinned `.venv` versions (verified 2026-12-30):
- `typst==0.15.2` (wrapping Typst compiler `0.15.1`), `pymupdf==1.28.2`, `fonttools==4.69.1`, `uharfbuzz==0.57.0`, `pillow==13.0.0`, `numpy==2.5.5`.

Official sources & verified behaviors:
- **Typst `par` & `text` docs** (`https://typst.app/docs/reference/model/par/`, `https://typst.app/docs/reference/text/text/`): `baseline_to_baseline = top_edge + |bottom_edge| + leading`. Empirical probe on `typst==0.15.2` with `Tiro Telugu` (`10.5pt`, `top-edge: "ascender"`, `bottom-edge: "descender"`, `leading: 0.78em`) yielded `rawdict` `origin.y` diffs of `18.691pt` / `18.689pt` vs expected `10.5 * (1.000 + 0.78) = 18.690pt` — confirming Typst `ascender`/`descender` uses **`hhea`** metrics.
- **OpenType 1.9.1 `hhea` & `OS/2` specs** (`https://learn.microsoft.com/en-us/typography/opentype/spec/hhea`, `.../spec/os2`): `hhea` is primary for Typst edge prediction; `OS/2.sTypo*` + `fsSelection & 0x0080` (`USE_TYPO_METRICS`) is recorded secondary; `usWinAscent/Descent` are clipping bounds, not line-height.
- **PyMuPDF `Page.get_text("dict")` / `rawdict` & `Page.get_pixmap()`** (`https://pymupdf.readthedocs.io/en/latest/app1.html`): `dict`/`rawdict` `bbox` is font-metric extent (not tight ink), while `span["origin"]` is the exact baseline point; `get_pixmap(dpi=250)` provides true rasterized ink projection for collision detection.
- **Bringhurst (*Elements of Typographic Style*, 4th ed., p. 17) & Tinker (*Legibility of Print*, 1963):** Comfortable measure is 45–75 chars (66 ideal), and wider measures require more leading; measured in true `ch` (`usable_w_pt / (avg_advance_em * body_size_pt)`), never `usable_w / body_size`.

Empirical dump from vendored `.ttf` files (`fonts/manifest.json`):
| Family | `hhea` span (`asc / desc`) | `te_cmap` span (`ymax / ymin`) | `uharfbuzz` shaped span | `te_avg_adv` (`అ,క,గ`) |
| --- | --- | --- | --- | --- |
| `Noto Sans Telugu` | `1.352em` (`+0.869 / -0.483`) | `1.336em` (`+0.869 / -0.467`) | `1.240em` | `0.6350em` |
| `Noto Serif Telugu` | `1.352em` (`+0.869 / -0.483`) | `1.312em` (`+0.869 / -0.443`) | `1.223em` | `0.6043em` |
| `Tiro Telugu` (Reg/It) | `1.000em` (`+0.755 / -0.245`) | `1.572em` (`+1.012 / -0.560`) | `1.357em` | `0.7067em` |

---

## 3. Goals, Non-Goals, and Anti-Goals

### Goals
- Precompute and hash-pin `fonts/metrics.json` from vendored `.ttf` files (with `fontTools` + `uharfbuzz` runtime fallback) reading `hhea` primary, `OS/2` + `USE_TYPO_METRICS` secondary, Telugu cmap + `uharfbuzz`-shaped conjunct extent, and `hmtx` `avg_advance_em`, taking `max` over all active fonts in the document.
- Compute a principled, collision-safe, `ch`-measure-aware seed using `top_edge="ascender"`, `bottom_edge="descender"`.
- Run a **two-tier risk-gated self-check**:
  - *Tier 1 (pre-render, always):* `uharfbuzz` shaped proof-string check; raises `seed` before compile #1 if below `collision_leading`.
  - *Tier 2 (post-render, risk-gated or `proof_mode=True`):* PyMuPDF `rawdict` `origin.y` baseline-rhythm audit (variance `< 0.5pt`) + `get_pixmap(dpi=250)` horizontal ink-projection overlap check, widening `leading_em` by fixed `+0.05em` steps (max 3 passes, cap `1.45em` or `+0.20em` total widen).
- Track `leading_explicit: bool` on `TypographyProfile` so caller-pinned `leading_em` is never mutated.
- Keep `typography_profile=None` **100% byte-identical** to the legacy render path.

### Non-Goals / Anti-Goals
- Do not modify `LCC-1.0.0` failure codes or force LCC on non-LCC renders.
- Do not infer ink collisions from PyMuPDF `dict` `bbox` alone.
- Do not run 3x re-compiles on low-risk English or unflagged renders.

---

## 4. Architecture & Formulas

### 4.1 `FontVerticalMetrics` & `fonts/metrics.json`
Fields per font face: `upm`, `hhea_asc_em`, `hhea_desc_em`, `hhea_gap_em`, `hhea_span_em`, `typo_asc_em`, `typo_desc_em`, `typo_gap_em`, `use_typo: bool`, `win_asc_em`, `win_desc_em`, `glyph_ymax_em`, `glyph_ymin_em`, `glyph_span_em`, `shaped_span_em`, `avg_advance_em`, `source_hash`.
Document-level aggregation takes the **max** of `hhea_span_em`, `glyph_span_em`, and `shaped_span_em` across active document fonts (`font_primary_te`, `font_sans_te`, inline Latin fallback).

### 4.2 Principled Seed Formula
```text
effective_glyph_span = max(glyph_span_em, shaped_span_em)
collision_leading = max(0.0, effective_glyph_span - hhea_span_em + 0.10)
measure_ch = usable_w_pt / (avg_advance_em * body_size_pt)
delta_measure_ch = clamp((measure_ch - 60.0) * 0.0012, -0.03, +0.06)  # TE; Latin: clamp((ch - 66) * 0.0010, -0.03, +0.05)
readability = (0.78 if is_telugu else 0.65) + delta_measure_ch
seed = round(clamp(max(collision_leading, readability), 0.62, 1.20), 4)
```
Resolved JSON includes `leading_explicit: bool` and `metrics_audit` (`hhea_span_em`, `glyph_span_em`, `shaped_span_em`, `collision_leading_em`, `measure_ch`, `delta_measure_em`, `readability_em`, `seed_em`).

### 4.3 Two-Tier Risk-Gated Self-Check
- **Pre-render:** `uharfbuzz` shapes Telugu conjunct proof strings (`ర్త్స్న్య`, `క్ఖ`, `జ్జ్వ`, `క్కిం`, `ప్ప`) + any dense conjunct words extracted from the manifest; if `seed < collision_leading`, raises `seed` before first compile.
- **Risk Gate:** Post-render Tier 2 runs only when `not leading_explicit` AND (`proof_mode=True` OR (`is_telugu` AND (`dense_conjunct_count > 0` OR `seed - collision_leading < 0.18`))).
- **Post-render Tier 2:**
  1. **Baseline rhythm audit (`rawdict`):** Group spans by `(page, block_no)`, direction `(1, 0)`, font size within `±1.0pt`, horizontal overlap `> 50%`; extract `origin[1]`; verify inter-line baseline-to-baseline variance `< 0.5pt` and mean `≈ (hhea_span_em + leading_em) * body_size_pt`.
  2. **Ink overlap audit (`get_pixmap(dpi=250)`):** For each consecutive baseline pair `(y_a, y_b)` in a block, project dark pixels (`gray < 235`) horizontally in the band `[y_a, y_b]` and check if any row-band ink from line $a$'s lower zone (`> y_a + 0.35 * line_step`) overlaps line $b$'s upper zone (`< y_b - 0.35 * line_step`) or leaves `< 2px` (`~0.58pt`) clear whitespace.
  3. **Bounded Monotonic Loop:** Up to 3 iterations: `leading_em = round(leading_em + 0.05, 4)`; break with logged warning if `leading_em > 1.45` or `total_widen > 0.20`.
