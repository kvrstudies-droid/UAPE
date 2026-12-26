# CE-1.0.0 — Automatic Colour Engine Contract

- Version: `1.0.0` (fail-closed)
- Status: **normative** for all colour production/audit in UAPE
- Authority: `docs/adr-0015-automatic-color-engine.md` (decision gate)
- Machine schema: `contracts/color-engine-1.0.0.schema.json` (drift-controlled)
- Related: FA-1.0.0 (fonts — untouched) · LCC-1.0.0 (image `text_color`
  now via CE) · VCC-1.0.0 (CIED2000/WCAG now via CE; clash semantics kept)

## 1. Scope

**In scope:** the single colour engine `src/uape_layout/color_engine.py` —
sRGB↔Lab↔OKLCH conversion, CIEDE2000, WCAG contrast, CVD simulation,
gamut mapping, palette generation, preset registry, clash audit,
automatic document theme, and every hood seam that consumes them
(STEM presets, `master.typ` tokens, figure literals, card factory,
convergence/batch forwarding, critic/LCC delegation).

**Out of scope:** CMYK emission and PDF/X conformance (external
Ghostscript path only, §9); APCA verdicts; Studio UI controls
(engine-side validation exists; UI wiring is a follow-up trigger in
ADR-0015 §10); OCR/VLM colour judgements (the VLM may only select
registry presets through the closed patch schema).

## 2. Interchange representation

1. The only colour notation that crosses a module boundary is
   **six-digit hex `#RRGGBB`** (case-insensitive on input, uppercase
   canonical).  Anything else MUST fail closed (CE-ERR-1).
2. OKLCH is a generation-internal space and MUST NOT be serialised
   into documents, patches, caches, or Typst input.  (**R-CE-INT-1**)
3. Lab values exist only as audit quantities (telemetry centroids,
   ΔE00 computation) and as `ColorEngineConfig.dominant_lab` input.
   (**R-CE-INT-2**)

## 3. Conversions (known-answer controlled)

1. sRGB↔linear, linear↔XYZ (D65, IEC 61966-2-1), XYZ↔Lab, and
   OKLab/OKLCH (Ottosson matrices) MUST reproduce the reference values
   in `tests/test_color_engine.py` (sRGB red Lab/OKLCH, white point).
   (**R-CE-CONV-1**)
2. Gamut mapping to sRGB MUST reduce chroma at constant OKLCH L/H
   (deterministic binary search).  Hard channel clipping is permitted
   only on the Lab→hex audit path, never in generation.  (**R-CE-GAM-1**)

## 4. Audit mathematics (single implementation)

1. CIEDE2000 MUST implement Sharma et al. (2005) exactly; the former
   `vision_critic` transcription and this implementation were
   parity-checked at max-diff 0.0 before delegation.  No second
   ΔE implementation may exist in the repository.  (**R-CE-AUD-1**)
2. Contrast MUST be the WCAG 2.2 relative-luminance ratio.  Gates:
   body text 4.5:1, large text 3:1, non-text 3:1 (R-VCC-2.7 kept).
   Inputs are hex or strict 0…1 triples; 0…255 triples MUST use the
   explicit `contrast_ratio_rgb255` / `relative_luminance_rgb255`
   APIs.  Scale-guessing coercion is prohibited (PR #73 fix #1:
   it misread dark 0…255 triples such as (1,1,1) as white).
   (**R-CE-AUD-2**)
3. `vision_critic.contrast_ratio`, `layout_composition.wcag_contrast`
   and `_wcag_*` helpers MUST delegate here; keeping the local names
   is compatibility, keeping local formulas is a violation.

## 5. Generation

1. **Categorical** palettes (n ∈ [1,12]) MUST be produced by the
   CE-GEN-1 algorithm (OKLCH hue wheel, multi-start deterministic
   descent maximising worst-case ΔE00 over normal/protan/deutan,
   then per-colour lightness repair) and MUST clear 3:1 contrast on
   the target paper.  (**R-CE-GEN-1**)
2. **Sequential** palettes MUST be strictly monotonic in relative
   luminance (grayscale-proof): increasing on light paper; on dark
   paper the paper-adapted ramp is strictly decreasing starting from
   the light end (PR #73 fix #6).  The encoding order is list order.
   (**R-CE-GEN-2**)
3. **Diverging** palettes MUST have odd n, a neutral near-paper centre,
   and arms darkening outward.  (**R-CE-GEN-3**)
4. Generation MUST be deterministic: no wall clock, no unseeded
   randomness, no platform-dependent ordering.  Same inputs ⇒ same
   hexes, bit-for-bit.  (**R-CE-GEN-4**)

## 6. CVD

1. Simulation MUST use the Machado et al. (2009) severity-1.0 matrices
   in linear sRGB (`protan`/`deutan`/`tritan`); severity 0 is identity;
   white is invariant.  (**R-CE-CVD-1**)
2. Audits MUST report worst-case pairwise ΔE00 for normal + all three
   simulated visions.  Optimisation targets normal+protan+deutan;
   tritan is reported, not optimised (ADR-0015 §4).  (**R-CE-CVD-2**)
3. Colour MUST never be the sole encoding channel in generated
   figures (labels/patterns are the renderer’s existing duty; the
   engine’s guarantee is separability, not identification).

## 7. Clash audit

1. The adjacent-figure discordance rule is inherited unchanged:
   pairs with **28 < ΔE00 < 62**; ≥2 such pairs ⇒ clash.  The band
   lives in the named constants `CLASH_DE_MIN/MAX` — magic numbers
   elsewhere are a violation.  (**R-CE-CL-1**)
2. Near-duplicate pairs (ΔE00 < 8) MUST be reported advisorially and
   MUST NOT trigger a patch.  (**R-CE-CL-2**)

## 8. Presets and theme tokens

1. Legacy presets `okabe_ito`, `viridis_discrete`, `brand_harmonized`
   are **frozen byte-for-byte** (stem cache compatibility).  Changing
   any preset’s colours REQUIRES a new preset name.  (**R-CE-PRE-1**)
2. `PaletteOverridePatch` may emit only `PATCHABLE_PRESETS`; the VLM
   inherits this closed set (no invented colours).  (**R-CE-PRE-2**)
3. `resolve_theme()` MUST produce tokens satisfying `audit_theme`
   with zero errors: ink ≥ 4.5:1 (design target 7:1), accent ≥ 3:1 on
   paper, `accent_ink` on accent ≥ 4.5:1, muted ≥ 4.5:1, and ink on
   both `tint` and `danger_tint` ≥ 4.5:1 (tints follow paper polarity
   and are repaired against the ink — PR #73 fix #2).  Unreachable
   repairs MUST raise, never ship silently.  (**R-CE-TOK-1**)
4. Accent derivation from `dominant_lab`: chromatic centroids only
   (C ≥ 0.02 in OKLCH), L clamped [0.42, 0.55], C clamped
   [0.09, 0.20]; otherwise the preset’s frozen default accent.
   (**R-CE-TOK-2**)
5. Tokens reach Typst only via `sys.inputs.color_tokens`, only when
   supplied; `master.typ` MUST fall back to the frozen legacy defaults
   (`luma(140)`, `#FFF4F4`, `#C62828`, default black ink, no page fill)
   so the default render is byte-identical (probe-verified, PR #73).
   When supplied, `master.typ` consumes `paper` (page fill), `ink`
   (body text), `line`, `danger`, `danger_tint`; the remaining tokens
   are consumed by Python-side renderers (STEM/card/Studio roles).
   Renderer-side validation MUST fail closed before compile, including
   the full `audit_theme` gate for structured `ThemeTokens` objects.
   (**R-CE-TOK-3**)

## 9. Print / PDF constraints

1. The engine MUST NOT emit CMYK (or any non-DeviceRGB-family colour)
   into a PDF/A-2u document on the pinned Typst 0.15.1 (probe-verified
   limitation, BUILD.md §13.3).  CMYK conversion remains the external
   Ghostscript PDF/X-3 path.  (**R-CE-PRN-1**)
2. Emitted colours MUST stay within the `qa_gate` allowlist
   (`DeviceRGB`/`ICCBased`/`DeviceGray`) by construction (sRGB hex).
   (**R-CE-PRN-2**)
3. `audit_palette` SHOULD flag highly saturated swatches in the
   non-gating `cmyk_gamut_risk_advisory` field (chroma heuristic;
   PR #73 fix #6).  This is not CMYK gamut proofing — the repo ships
   no CMYK ICC profile; proofing requires an operator-supplied
   profile through `print_preflight`.  The flag MUST never block or
   alter emitted hex values.  (**R-CE-PRN-3**)

## 10. Errors, CLI, evidence

1. Invalid hex, preset, palette size, direction, CVD kind/severity,
   or unreachable contrast MUST raise `ColorEngineError` (renderer
   surfaces wrap it as `FigureOutputError`).  No silent defaults for
   malformed colour input.  (**R-CE-ERR-1**)
2. `python -m uape_layout.color_engine check|theme|palette …` MUST
   exist with exit codes 0/1/2 (ok / colour failure / usage), mirroring
   the FA/LCC CLI convention.  (**R-CE-CLI-1**)
3. The verification bundle
   (`docs/verification/color-engine-2026-12-26/`) MUST regenerate
   byte-identically via `scripts/color_engine_report.py`; `--check`
   drift is a failure.  Measured floors in tests MUST carry margin
   below introduction-commit measurements (libm wobble), while frozen
   preset hexes MUST match exactly.  (**R-CE-EVD-1**)

## 11. Non-claims

CE-1.0.0 does not claim: PDF/X conformance · CMYK accuracy · APCA
compliance · colourblind-safety beyond the measured ΔE00 floors ·
Studio UI integration · body-text token consumption in `master.typ`
(deferred per ADR-0015 §10) · that frozen legacy presets meet the
generated-palette floors (their shortfalls are measured and printed).
