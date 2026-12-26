# ADR-0015: Automatic colour engine (CE-1.0.0)

- **Status:** Accepted (decision gate — committed with the implementation it governs)
- **Date:** 2026-12-26
- **Precedes:** `contracts/color-engine-1.0.0.md` (CE-1.0.0) ·
  `contracts/color-engine-1.0.0.schema.json` · `skills/color-engine/SKILL.md`
- **Does not reopen:** ADR-0002 (CWC), ADR-0003/0004 (FA), ADR-0005 (LCC),
  ADR-0006 (VCC) — this ADR consumes their outputs (telemetry centroids,
  palette patches, WCAG audit thresholds) and changes no verdict semantics.
- **Branch:** `arena/111f123c-uape` (base `21ecaa1`)
- **Confidence:** High for the decision and the measured claims in §8;
  local-environment limits are stated in §8.3 rather than smoothed over.

## 1. Mission

Finalise — with evidence, not taste — **one** automatic colour engine
that fits the existing hood: Python (Stage 2 STEM sandbox, Stage 3
telemetry, Stage 5 critics, LCC), Typst 0.15.1 (`master.typ`, zero
injection), Matplotlib cyclers, the Cairo card renderer, the Operator
Studio, and the PDF/A-2u → PDF/X-3 print path.  "Automatic" means:
given a paper colour, an optional accent or a dominant-colour centroid,
the engine derives a complete, audited document theme and chart
palettes with no human colour-picking — deterministically, offline,
and fail-closed.

## 2. Current-state audit (base commit `21ecaa1`, grep-verified)

Colour existed in **seven places with three duplicated engines** and no
shared token between Python, Typst, Matplotlib, Cairo and Studio:

| # | Location | What was there | Defect |
|---|---|---|---|
| 1 | `stem_runner.PALETTE_PRESETS` | 3 inline presets injected as a Matplotlib cycler | Presets invisible to every other renderer |
| 2 | `vision_critic.ciede2000` + `contrast_ratio` | Exact CIEDE2000 (Sharma) + WCAG, local copies | Duplicated by #3 |
| 3 | `layout_composition.wcag_contrast/_wcag_luminance` | Second WCAG implementation | Two truths for one formula |
| 4 | `vision_critic.audit_spread_tier1` | Adjacent-figure clash rule with magic band `28 < ΔE00 < 62`, ≥2 pairs ⇒ `okabe_ito` override | Unnamed constants; no CVD, contrast, or grayscale check anywhere |
| 5 | `markdown_figures`, `plugin_pipeline` (Venn), `master.typ`, `vector_card.CardSpec`, Studio header/footer | Hard-coded hex/RGB literals (`#486982`, `#0072B2/#D55E00/#009E73`, `#FFF4F4/#C62828`, `luma(140)`, card default RGBs, `#333333/#666666`) | Change one, miss six; card defaults had never been contrast-checked |
| 6 | `figure_telemetry` | Dominant Lab centroids (k-means, chroma > 18) | Audit input existed; no engine consumed it for generation |
| 7 | `qa_gate` + `print_preflight` + BUILD.md §13.3 | PDF/A-2u allowlist `DeviceRGB/ICCBased/DeviceGray`; CMYK via Ghostscript PDF/X-3 only; probe-verified `cmyk()`+PDF/A failure on the pin | Correct constraints, but no colour module knew about them |

Measured legacy facts (recomputed by the new engine's audit, frozen
presets unchanged — see `docs/verification/color-engine-2026-12-26/report.md`):

- `okabe_ito` yellow `#F0E442` contrasts **1.32:1** on white — below the
  WCAG 3:1 non-text floor.  It survives in practice via outlines/labels;
  as a bare fill on white it is not legible.  (Frozen: changing it would
  silently invalidate stem cache keys and baselines.)
- Worst-case simulated-CVD separations were unmeasured: Okabe–Ito
  protan/deutan minima are ΔE00 ≈ 7.8 / 6.7 at n=8.
- Card defaults were in fact safe (text 16.07:1, accent 7.11:1 on
  background) — now measured, previously assumed.

## 3. Real-world user stories (the council's acceptance lens)

1. **Exam-book author (Telugu + English, photocopied).**  Charts must
   survive black-and-white reproduction: sequential encodings must be
   grayscale-monotonic and never colour-alone.  *(→ CE-GEN-2, measured.)*
2. **STEM lecturer.**  Two charts on one spread must not visually
   clash; when they do, the existing convergence patch swaps in a
   colourblind-safe palette automatically.  *(→ CE-CL-1, unchanged
   semantics, named constants.)*
3. **Colourblind reader (protan/deutan).**  Categorical series stay
   separable under simulated CVD, with text labels as the primary
   channel.  *(→ CE-CVD-1, Machado simulation in the objective.)*
4. **Non-technical operator (Studio).**  Defaults are always safe;
   a bad hex value is rejected with a named error, never rendered
   silently.  *(→ CE-ERR-1 today; Studio control wiring is a recorded
   follow-up, §10.)*
5. **Print vendor.**  The archival file is PDF/A-2u in DeviceRGB; real
   CMYK happens only in the external PDF/X-3 step.  The engine must
   never emit `cmyk()` into the archival path on this pin.  *(→ CE-PRN-1.)*
6. **Maintainer.**  One formula, one home.  A colour change is a new
   preset name + parity test, exactly like a font or calibration change
   — never a silent edit that invalidates caches.  *(→ CE-PRE-1.)*

## 4. Council positions (MoE convergence)

| Seat | Position that survived into the decision |
|---|---|
| Colour scientist | OKLCH for *generation* (uniform lightness, predictable ramps), CIE L\*a\*b\*/CIEDE2000 for *audit* (matches the shipped critic + telemetry). HSL rejected: non-perceptual. |
| Accessibility engineer | WCAG 2.2 is the normative gate (already repo law, R-VCC-2.7); APCA stays advisory literature until WCAG 3 is normative. CVD via Machado matrices in linear sRGB; tritan reported, not optimised (prevalence ~0.001% vs ~8% red–green). |
| Typography / publication designer | Exam reality is B/W-first: grayscale monotonicity is a hard invariant for sequential scales, not a nicety. |
| Typst engineer | Tokens travel as `sys.inputs` JSON (the `layout_state` pattern); `master.typ` stays static and zero-injection; absent tokens ⇒ frozen legacy literals ⇒ byte-identical default. |
| Python-ecosystem engineer | Zero new dependencies. The `colour` package was rejected on determinism/weight grounds (§5), not capability. The engine module imports only the standard library (AST-controlled), so it is sandbox-, CI- and bare-interpreter-safe. |
| Prepress engineer | sRGB hex is the only interchange every consumer already speaks and the only family the PDF/A-2u QA allowlist accepts. CMYK is a proofing/external-conversion concern on this pin (BUILD.md §13.3 probe), never an emitted token. |
| SRE / determinism | Frozen preset literals, sorted JSON, no wall clock, no unseeded randomness; generated-preset parity tests; report regeneration with `--check` drift detection. |
| Forward-deployed engineer | Ship seams, not a big-bang rewrite: STEM presets, critic/LCC delegation, figure literals, card factory, convergence + batch forwarding, `master.typ` tokens — each byte-compatible by default, each with a negative control. |

## 5. Weighted decision gate

Weights (sum 100): determinism/offline 18 · hood integration 18 ·
accessibility guarantees 16 · dependency/license weight 14 ·
print/PDF-A compatibility 12 · generation quality 12 · reversibility 10.
Scores 1–5 (5 best), weighted total /500.

| Option | det | hood | a11y | dep | print | gen | rev | Total |
|---|---|---|---|---|---|---|---|---|
| A. Status quo scatter | 3 | 2 | 2 | 5 | 3 | 1 | 5 | 290 |
| B. Adopt `colour` package | 2 | 2 | 5 | 1 | 3 | 5 | 2 | 282 |
| C. Typst-native only (`oklch()` in `master.typ`) | 3 | 2 | 2 | 5 | 2 | 3 | 3 | 282 |
| D. Matplotlib colormaps only | 2 | 3 | 2 | 4 | 3 | 3 | 3 | 280 |
| **E. New stdlib engine in the hood (chosen)** | **5** | **5** | **5** | **5** | **4** | **4** | **5** | **476** |
| F. External service / VLM picks colours | 1 | 1 | 2 | 1 | 1 | 3 | 1 | 140 |

Why the runners-up lose at their strongest point:

- **B (`colour`)** is the most capable library — and still wrong here:
  its upgrade cadence would change computed hexes under our feet
  (byte-determinism is the product), it drags a heavy numerical stack
  into a scrubbed-sandbox world, and we need ~6 transforms, all
  closed-form.  Capability we cannot freeze is capability we cannot ship.
- **C (Typst-only)** leaves Matplotlib, Cairo, Studio and the critics
  still scattered, and makes Python-side audit (ΔE00, CVD, contrast)
  impossible against the actual emitted values.
- **F** violates the repo's founding invariant (deterministic,
  offline, auditable).  The existing Tier-2 VLM may *propose* palette
  presets from the closed registry — it may never invent colours.

## 6. Decision (CE-1.0.0)

1. **Canonical interchange is sRGB `#RRGGBB`.**  OKLCH exists only
   inside generation; documents, JSON, Typst `rgb("…")`, Matplotlib
   cyclers and Cairo tuples all carry hex-derived values.  No consumer
   can disagree about gamma or profile because none interprets one.
2. **Generation space: OKLCH**, gamut-mapped by chroma reduction at
   constant L/H (never naive channel clipping).
3. **Audit spaces: CIE L\*a\*b\* + exact CIEDE2000** (Sharma et al.)
   and **WCAG 2.2** contrast — single implementations in
   `uape_layout.color_engine`; `vision_critic` and
   `layout_composition` delegate (parity-proven, §8).
4. **CVD safety:** Machado et al. (2009) severity-1.0 matrices in
   linear sRGB.  The categorical objective maximises the worst
   pairwise ΔE00 over normal + protan + deutan vision; tritan is
   measured and reported.
5. **Generated palettes carry role floors:** categorical fills clear
   WCAG non-text 3:1 on the actual paper (lightness repair is part of
   generation); sequential scales are strictly increasing in luminance
   (grayscale-proof).  Legacy frozen presets are exempt and their
   measured shortfalls are documented, not hidden.
6. **Presets are frozen by name.**  `okabe_ito`, `viridis_discrete`,
   `brand_harmonized` keep their exact legacy hexes (stem cache keys
   unaffected).  New generated presets (`uape_categorical`,
   `uape_sequential`, `uape_diverging`) are additive; changing any
   preset's colours requires a new name.
7. **Document theme is opt-in data.**  `resolve_theme()` →
   `ThemeTokens` → `sys.inputs.color_tokens` (renderer, convergence
   config, batch builder all forward it; the fallback re-render
   forwards it too).  Absent tokens ⇒ legacy `master.typ` literals ⇒
   **byte-identical default render** (probe in §8).  Body-text fill
   tokens are deferred pending a pinned-compiler probe (§10).
8. **No CMYK emission into PDF/A.**  CMYK remains the external
   Ghostscript PDF/X-3 conversion (`print_preflight`); the engine
   emits only DeviceRGB-family values the QA gate already allows.
9. **Zero new dependencies; stdlib-only module**, lazily exported from
   `uape_layout` under the existing INV-001 PEP-562 pattern.

## 7. Architecture (hood seams, all default-compatible)

```
figure_telemetry (Lab centroids) ──► resolve_theme(dominant_lab) ──► ThemeTokens
ColorEngineConfig (preset/paper/accent/ink) ──┘        │
        ┌──────────────────┬──────────────────┬────────┴───────────┐
   TypstMasterRenderer  ConvergenceConfig   build_archival_book   tests/CLI
   color_tokens=…       color_tokens=…      color_tokens=…        `check`
        │ sys.inputs.color_tokens (only when supplied)
   master.typ tok(key, legacy-fallback)  ← header rule, diagnostic box

stem_runner.PALETTE_PRESETS = color_engine.PRESET_PALETTES (legacy frozen)
vision_critic.ciede2000 / contrast_ratio / clash band ──► delegates
layout_composition.wcag_contrast / _wcag_luminance ──► delegates
markdown_figures literals ──► LEGACY_FIGURE_TOKENS (identical hexes)
plugin_pipeline Venn ──► VENN_COLOURS (identical)
vector_card ──► CardSpec.from_engine_theme() + card_contrast_report() (advisory)
```

`PaletteOverridePatch.palette_preset` gains `uape_categorical` /
`uape_sequential` (additive Literal); the Tier-1 clash rule, its
28/62 band, and its `okabe_ito` remediation are unchanged.

## 8. Evidence probes (truth mode: measured, with limits stated)

### 8.1 Formula parity (before delegation)

The engine's CIEDE2000 and WCAG implementations were compared against
the *former* `vision_critic` / `layout_composition` code, extracted
verbatim and executed against the engine:

- CIEDE2000: **max difference 0.0** over 3,000 seeded Lab pairs.
- WCAG contrast: exact on vision_critic-style 0…1 triples and
  layout-style 0…255 triples.

### 8.2 Known answers & invariants (in `tests/test_color_engine.py`)

- sRGB red → Lab (53.2371, 80.0882, 67.1996); → OKLCH
  (0.627955, 0.257683, 29.233885°) — Ottosson's reference values.
- CIEDE2000 achromatic 50-vs-60 = **9.4706**, hand-derived in the test
  (SL term only).  (An initially mis-remembered Sharma-table value was
  caught by hand-derivation during development and is *not* asserted;
  the close-pair value 0.8893 is hand-derived in-test.)
- WCAG: black/white 21.0; `#767676` 4.5422; `#777777` 4.4781.
- Generated categorical (floors in tests, measured in report):
  n=8 worst-case ΔE00 normal/protan/deutan = 20.45 / 10.87 / 10.85,
  min contrast on white 3.045:1 — beating frozen Okabe–Ito on both
  CVD axes (7.80 / 6.71) while clearing the floor its yellow misses.
- Sequential n=3…12 strictly luminance-increasing; diverging arms
  darken outward from a neutral centre.

### 8.3 Render & suite probes (sandbox-local, 2026-12-26)

Run with pip-target dependencies and registry-by-git-seeded Typst
packages (BUILD.md §6 method), because this sandbox has no venv,
no libcairo, and no `packages.typst.org` route:

- **Byte-identity probe:** 7-page probe document rendered with base
  `master.typ` (git `HEAD`) vs modified `master.typ` with no tokens —
  **identical SHA-256**; repeat render deterministic.  With tokens:
  bytes differ and the header-rule stroke in the PDF equals the token
  `line` colour (present only in the themed render).
- Passing locally: `test_color_engine` (26 tests incl. delegation
  parity), `test_stage5_critics` reference test, `test_vision_critic_vcc`
  + `test_fig_canov_critic` (56), `test_markdown_figures` +
  `test_layout_composition` + `test_stage5_critics` + `test_stage6_batch`
  (61 passed; 1 spawn failure below), `test_invariant_no_backend_imports`.
- Environmental, pre-existing in this sandbox (base code fails
  identically — verified by swapping base `stem_runner.py` back):
  scrubbed STEM/plugin workers cannot see `/tmp` pip targets
  (`ModuleNotFoundError: numpy/matplotlib` inside the sandbox);
  no libcairo for `pycairo` (vector-card runtime test therefore
  **UNVERIFIED locally** — syntax/import checked, CI must confirm).
  The full CI gate remains authoritative; nothing here is claimed
  beyond what was run.

## 9. Non-claims

- No CMYK/PDF/X conformance claim: PDF/X-3 semantics via Ghostscript
  only, exactly as `print_preflight` already states.
- No claim that frozen legacy presets meet the new generated-palette
  floors — their measured shortfalls are printed in the report.
- No APCA verdicts; no “colourblind-proof” claim for n > 8 (floors
  degrade honestly with n; labels remain the primary channel).
- Token consumption in `master.typ` currently covers the header rule
  and diagnostic box — the two pre-existing explicit colour sites.
  Body-ink/table-header tokenisation awaits the §10 probe.

## 10. Follow-up triggers (recorded, not silently dropped)

| Trigger | Action |
|---|---|
| Studio colour controls next touch (`studio/controls.py` kind=`color`) | Validate via `color_engine.normalize_hex` in the state layer; offer `resolve_theme()` presets in the Page Setup tab. |
| Pinned-compiler probe of conditional `set text(fill:)` in `master.typ` | Then consume `ink`/`paper` tokens for body text/page fill; re-run byte-identity + baseline regeneration as a layout-affecting change. |
| Typst/krilla pin gains a CMYK profile path with a passing PDF/A probe (BUILD.md §13.3 watch) | Add advisory CMYK proof values to `audit_palette`; still no `cmyk()` emission without a QA-gate change. |
| WCAG 3 becomes normative | Revisit APCA as a second, advisory contrast channel (never silently replacing 2.2). |
| `vision_critic` span contrast audit | It still assumes a white background per span; generalise to the resolved paper token when dark-paper documents ship. |

## 11. Rollout

This commit lands engine + contract + schema + skill + wiring +
evidence bundle together (repo pattern: ADR before/alongside code,
negative controls included).  Default behaviour is unchanged
(byte-identical probe, frozen presets, delegation parity), so the
release gate's existing 688-test baseline must stay green in CI;
any failure there is a regression in this change, by construction.

## Amendment — PR #73 review fixes (2026-12-26, same day)

An external MoE/FDE council review of PR #73 raised 7 findings. Each was
reproduced before fixing (truth mode); dispositions:

| # | Finding | Disposition |
|---|---|---|
| 1 | `_coerce_rgb01` scale-guessing misread dark 0…255 triples as white | **Fixed.** Strict 0…1 coercion + explicit `contrast_ratio_rgb255`/`relative_luminance_rgb255`; LCC delegates to the rgb255 APIs. Regression: `(1,1,1)` in 0…255 = 1.0061:1 vs black, not 21.0. Contract R-CE-AUD-2 amended. |
| 2 | `danger_tint` hardcoded light L=0.96 → 1.12:1 under light ink on dark paper; audit never checked ink-on-tint | **Fixed.** Tint polarity follows the paper; both tints are repaired against the ink at generation; `audit_theme` now gates `ink_on_tint`/`ink_on_danger_tint` ≥ 4.5 (dark: 13.6/13.8). Renderer additionally audits structured `ThemeTokens` before compile. |
| 3 | `contrast_repair` single-direction search fails on mid-grey paper | **Fixed.** Opposite-direction fallback scan; mid-grey regression test (`#7A7A7A` on `#777777` → `#060606`, 4.53:1). |
| 4 | `n_categorical=1` allowed by config/schema but crashed `auto` resolution | **Fixed.** `categorical_palette(1)` returns a single contrast-repaired swatch; `audit_palette` reports null minima for n=1 (no fabricated pairs). |
| 5 | `master.typ` consumed only 3/10 tokens | **Partially fixed, probe-backed.** Conditional-set probes (pinned compiler, seeded packages) proved body-`ink` consumption and conditional page-`fill` byte-identical when tokens are absent, and effective when present — both implemented. `paper/ink/line/danger/danger_tint` now consumed in `master.typ`; `accent/accent_ink/muted/tint/danger_ink` are consumed by Python-side roles (STEM/card/Studio). Propagating tokens into `markdown_figures` remains deferred: those figures are authoring-time IR, tokens are render-time — threading needs a parse-time theme contract (new trigger below). |
| 6 | Dark-paper sequential ramp starts near-black on near-black paper (~1.07:1) | **Fixed.** Paper-aware ramp (dark: L 0.88→0.38, strictly decreasing luminance, accepted by `audit_theme` as the dark form of CE-GEN-2). Light-paper output bit-identical (frozen parity holds). |
| 7 | `categorical_palette` full O(n²) recompute per trial (~0.97 s at n=12) | **Fixed.** Incremental Lab/pair-matrix/contrast maintenance (trial = pairs involving moved index only). Output bit-identical for n=1…12 (frozen parity green); n=12 now ~0.14 s. |
| — | APCA advisory / Brettel–Viénot CVD | **Declined, with reasons.** APCA is not normative (WCAG 3 unpublished); implementing remembered APCA coefficients would violate the known-answer discipline — revisit only on normativity (existing trigger). Machado severity is already a public parameter; Brettel matrices are not asserted from memory. |
| — | Out-of-CMYK-gamut advisory | **Implemented as labelled heuristic** (`cmyk_gamut_risk_advisory`, chroma ≥ 0.18): the repo ships no CMYK ICC profile, so real FOGRA/SWOP proofing cannot be claimed; operator profiles flow through `print_preflight` as before. Non-gating (R-CE-PRN-3). |
| — | CE-1.0.0 in AGENTS authority order | **Done** (item 5, build-inputs like FA). |

New follow-up trigger: if document themes should tint *authored* figures
(`markdown_figures` Fletcher/Vega), first design the parse-time vs
render-time theme contract (who owns tokens at Stage 1?) — do not thread
render tokens backwards ad hoc.
