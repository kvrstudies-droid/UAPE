# ADR-0005: Layout composition architecture (LCC-1.0.0)

- **Status:** Accepted (decision gate — committed BEFORE any implementation)
- **Date:** 2026-12-17
- **Precedes:** `contracts/layout-composition-1.0.0.md` (LCC-1.0.0)
- **Branch:** `arena/0ef20f2a-uape` (no deviation)
- **Confidence:** High

## 1. Context and mission

Build an automatic, font-aware, text-aware, image-aware, content-aware
layout composition engine that composes a machine-readable **layout plan**,
renders through Typst, **measures what actually landed**, and verifies
visually — under the same ADR + contract + negative-control discipline as
CWC-1.0.0 and FA-1.0.0. The reference idea supplied for this phase is a
candidate input; §6 records every correction enforced against it.

## 2. Phase 0 — current-state layout audit (file:line)

| Surface | Finding |
| --- | --- |
| `master.typ:43-58` | `#set paper: "a4"`, margins 2.5/2.8 cm, `header: context { … grid … }` (running header = doc-title + page counter; **no** hydra) |
| `master.typ:6-8` | `json(bytes(sys.inputs.ir_json))` + optional `layout_state` JSON — the JSON-model architecture already exists |
| `master.typ:59-87` | FA-1.0.0 `te-fonts` font list, `lang`/`region`, `costs: (hyphenation/widow/orphan/runt: 100%)` — widow/orphan policy exists via optimized linebreak costs |
| `master.typ:124-204` | `render-simple-block`: `leading_mult`, `width_scale` overrides, `std.block`, `context` measurement |
| `master.typ:206-224` | `emit-probed-block`: `pagebreak(weak: true)` + **`layout(avail => … measure(width: avail.width, …))`** figure-height probing — `measure`/`layout` already load-bearing |
| `master.typ:168-185, 265-354` | figures: `image(…, alt: block.alt_text)` (alt text ✓), `figure(…)`, `meander.reflow` contour wrap (`:295-311`), `wrap-it` imported (`:4`), `width_scale`-driven sizing |
| `typst_renderer.py:113-125` | `sys_inputs = {ir_json, doc_title, layout_state}` + `timestamp=EPOCH_ZERO` (determinism) |
| `convergence_engine.py:155-200` | **existing feedback loop**: K-pass Probe→Optimize→Verify, `max_outer_passes=8`, SHA-256 cycle detection, shortest-path DP pagination, PyMuPDF line-split audit, Tier-1/2 visual critics, `layout_state.overrides` + `palette_overrides` — the substrate LCC MUST reuse, not fork |
| `vision_critic.py:250-631` | ink-collision audits, spread audits, pymupdf span bboxes, page-margin checks — Python-side "what landed where" today |
| `qa_gate.py:60-124` | font audit + veraPDF + pdffonts — accessibility/PDF evidence channel |
| `src/uape_layout/visual_regression.py:190-230` | full SSIM/pHash/tile comparison API **exists but has no wired consumer** — baseline mechanism = module-only (must be wired by this work) |
| `src/uape_layout/markdown_figures.py:167-176` | figure-label fit via `#context measure` probes |
| `typst-py` | dependency `typst>=0.15.2,<0.16` (`pyproject.toml:33`); used by renderer/preflight/figures |
| Offline/deterministic | EPOCH_ZERO timestamps, FA font inventory (`ignore_system_fonts=True`), no network in build (FA `test_no_network_font_fetch`), stable `block_order` |

Absent today: `typst.query`/`eval` usage, `locate`-based position read-back,
any layout-plan artifact/schema, a wired visual-regression baseline, and a
content-role classifier.

## 3. Phase 1 — capability verification table

| # | Capability | Status | Evidence | Decision |
| --- | --- | --- | --- | --- |
| 1 | `measure` contextual + `width: auto` = infinite | **Verified** | probe: sized `w50=48.44/h50=45.82` vs infinite `winf=167.65/hinf=6.58` pt | source of truth for fit |
| 2 | `layout` container = page − margins | **Verified** | 200×300 page, margins 15/20 → `170×260` pt | available-space truth |
| 3 | `context`/`locate` → page/x/y | **Verified** | metadata probe: `page 1, x 10.0, y 28.183` pt | position read-back channel |
| 4 | `query` heading/figure (+`alt`,`placement` keys) | **Verified** | `fig_keys` includes `alt`, `placement`, `label` | structural channel |
| 5 | `typst.eval` | **Verified** | `eval(b"", "1 + 2") → 3`; `(a: 42).a → 42` | expression channel |
| 6 | `place` + `float` + figure `placement` | **Verified** (acceptance) | compiles; placement field present in query | used by template figures |
| 7 | `text.costs` + `pagebreak(to:)` | **Partial** | compiles with costs set; effect asserted only by convergence audits | rely on existing audits |
| 8 | variable `variations:` param | **Verified** | compiles with FA fonts (`wght: 700`) | font contract |
| 9 | SVG export single/multi-page | **Verified** | `<svg viewBox…>`; multi-page → **list of per-page SVGs** (not zip) | SVG in scope per page |
| 10 | `typst.query`/`Compiler` surface | **Verified** | full signature incl. `root/font_paths/ignore_system_fonts/sys_inputs/package_path`; methods `compile/query/eval/watch` | probe channel |
| 11 | Compile determinism | **Verified** | `timestamp=None` and `EPOCH_ZERO` both byte-identical across runs | determinism |
| 12 | `measure(block(height: 1fr))` | **Partial** | returns `0.0` — `1fr` resolves against container, not the measure box; use `layout` for remaining height | recorded semantics |
| 13 | cv2 saliency (`StaticSaliency*`) | **Unavailable** | `cv2.saliency` absent in opencv-headless 4.14.0 | substitute: numpy spectral residual (§5) |
| 14 | `kiwisolver` 1.5.1 | **Verified** | import OK (matplotlib transitive dep) | adopt for continuous geometry |
| 15 | OR-Tools CP-SAT | **Missing** | not installed (heavy wheel) | defer-with-trigger |
| 16 | `colorthief` / `freetype-py` / `sklearn` | **Missing** | not installed | reject (equivalents available) |
| 17 | `cv2.kmeans` | **Verified** | present | deterministic palette (fixed seed) |
| 18 | Universe packages | **Verified** | typst/packages: cetz 0.5.3 (**LGPL-3.0**), gridlock 0.4.0 (public domain), hydra 0.6.3 (MIT), framefit 0.1.0 (MIT); vendored today: mitex 0.2.8, meander 0.4.6, wrap-it 0.1.1, hy-dro-gen 0.1.1 | dispositions §5 |
| 19 | Tagged PDF + alt text | **Verified** (prior) | FA-1.0.0 a-2u probe; `master.typ` `alt:` on images; PDF/UA-1 deferred-with-trigger (ADR-0003) | unchanged |
| 20 | `typst fonts --variants` | **Partial** | CLI absent locally; binding enumeration test exists (FA R-FA-3.3) | unchanged |

## 4. Weighted decision gate

Dimensions (weights sum 100): determinism/offline (16) · verification
strength incl. vision-in-loop (16) · integration cost with
convergence/FA/CWC (14) · evidence status of the capability (12) ·
dependency weight/risk (12) · bounded runtime/memory (10) · reversibility
(10) · upstream health (10). Scores 1–5. Rule: adopt the challenger only
if it beats the incumbent by ≥ 5 points and no stop condition fires.

| Option | Scores (det, ver, int, ev, dep, bnd, rev, up) | Weighted /100 |
| --- | --- | --- |
| **B. Hybrid: Python brain + JSON layout plan + Typst introspection (`measure`/`query`/`locate`) over the existing convergence loop** | 5,5,5,5,5,4,5,5 | **96.0** |
| A. Python-only: generate full Typst source, no introspection (one-shot) | 5,1,3,3,5,5,3,5 | 68.0 |
| C. Universe-package-heavy (add cetz/gridlock/hydra/framefit) | 4,3,2,3,2,4,3,3 | 66.0 |
| D. External renderer/engine (WeasyPrint, ReportLab, Pango, …) | 2,1,1,4,2,3,1,3 | 44.0 |

**Decision: Option B.** Margin over next-best (A) = +28. Stop conditions:
all clear — pipeline entry points known (§2), Typst/typst-py pinned
(0.15.2), FA inventory enforced, PDF standard = a-2u (+ deferred ua-1),
scripts Telugu/Latin/math with recorded fallback, visual-regression module
exists and will be wired, every adopted package has version+license+
maintenance evidence (§3.18), every solver bounded (§5).

## 5. Per-candidate dispositions

**Typst Universe packages**

| Candidate | Version/license | Disposition | Why |
| --- | --- | --- | --- |
| meander | 0.4.6 (vendored, in use `master.typ:295`) | **Adopt (existing)** | figure-contour threading already load-bearing |
| wrap-it | 0.1.1 (vendored, in use `master.typ:4`) | **Adopt (existing)** | text wrap-around already load-bearing |
| hydra | 0.6.3 / MIT | **Defer-with-trigger** | running header exists (`master.typ:46-57`); trigger = section-aware running headers required by content |
| gridlock | 0.4.0 / public domain | **Defer-with-trigger** | trigger = cross-block baseline-grid requirement in LCC scope |
| cetz | 0.5.3 / **LGPL-3.0** | **Reject** | LGPL-3.0 is a distribution obligation we do not take on (same posture as ADR-0004 GPL deferral), and no procedural-graphics requirement exists in repo content |
| framefit | 0.1.0 / MIT | **Reject** | fit-to-frame is implementable in 3 lines with `measure`/`query` (verified probes); a single-version young package adds risk without capability |

**Solvers / search**

| Candidate | Disposition | Why |
| --- | --- | --- |
| kiwisolver 1.5.1 (Cassowary) | **Adopt** — continuous geometry (image box sizing, focal crop rects, alignment ties) | already installed, deterministic, bounded; strengths weak→required map to soft/hard constraints |
| Existing shortest-path DP pagination (`convergence_engine`) | **Adopt** — discrete pagination/slot ordering | already in pipeline, bounded O(n²) |
| OR-Tools CP-SAT | **Defer-with-trigger** | heavy new dependency; current constraint set (non-overlap, margins, min/max, order) is solvable by DP + kiwi; trigger = disjunctive cross-page float constraints appear |
| Simulated annealing / genetic search | **Reject** | stochastic search conflicts with byte-determinism; fixed-seed variants stay opaque and unverifiable |
| Grammar / RvNN recursive page splitting | **Reject (research)** | no training data, no requirement; `block_order` DP already expresses splits |
| DesignScape / LayoutShop / LayoutRectifier (research) | **Influence only** | LayoutShop's mandatory criteria → LCC hard constraints; LayoutRectifier's differentiable post-pass → not needed without gradients; no dependency |

**Image analysis**

| Candidate | Disposition | Why |
| --- | --- | --- |
| Spectral-residual saliency (Hou & Zhang 2007) | **Adopt — numpy implementation** (module `cv2.saliency` unavailable) | ~15-line log-spectrum residual, fully specified, controllable with positive/negative probes. **Why not wait for `cv2.saliency`:** the module lives in opencv-*contrib*; adopting it means a new heavy dependency (`opencv-contrib-python-headless`) for one primitive, while the numpy substitute is ~15 lines, fully specified by the paper, and *calibrated* against committed fixtures (`tests/baselines/lcc_calibration/`: blob-TL 11.107, blob-BR 23.639, uniform 1.002, framed quiet zones = margins). **Switch trigger:** re-evaluate only if (a) contrib becomes a dependency for other justified features AND (b) `cv2.saliency` beats the calibrated substitute on a documented benchmark with the same controls — adoption would then follow the same calibration-fixture discipline (values re-recorded with a reason) |
| Entropy / variance quiet-zone maps | **Adopt** | plain `cv2`/numpy, deterministic |
| Shi-Tomasi corners (`cv2.goodFeaturesToTrack`) | **Adopt** — focal-point tiebreak | installed, deterministic |
| `cv2.kmeans` palette (fixed seed, fixed attempts) | **Adopt** | replaces colorthief with a deterministic, already-installed equivalent |
| WCAG 2.1 contrast (relative luminance) | **Adopt** — direct implementation | formula, no dependency |
| Face detection | **Defer-with-trigger** | trigger = portrait-dominant figure class appears in content |
| Seam carving (Avidan & Shamir 2007) | **Defer as *preprocessing only*** | image retargeting, NOT layout composition (reference corrected); trigger = retargeting requirement |
| colorthief | **Reject** | missing dep; cv2.kmeans equivalent with determinism guarantees |

**Python text/typography**

| Candidate | Disposition | Why |
| --- | --- | --- |
| fontTools + uharfbuzz (already FA deps) | **Adopt** for hints: metrics, axes, shaping | FA-1.0.0 verified |
| freetype-py | **Reject** | not installed; glyph outlines not required by LCC v1 (Shapely already available if needed) |
| sklearn | **Reject** | not installed; no clustering need beyond cv2.kmeans |
| Reimplementing Knuth–Plass | **Reject** | Typst's optimized line breaker is the source of truth (reference corrected) |

**What-landed-where channels**

| Candidate | Disposition | Why |
| --- | --- | --- |
| pymupdf span/word/figure bbox extraction from the rendered PDF | **Adopt — authoritative for positions** (points on page) | existing `vision_critic`/`qa_gate` channel; vector truth at rasterization-free fidelity |
| `typst.query`/`eval` on source + `locate`/`metadata` | **Adopt — authoritative for structure/intent** (labels, alt, placement, counts) | verified probes §3.3-5 |
| Python-only measurement loop without Typst | **Reject** | violates "Typst as source of truth" |

**Rejected per reference corrections (recorded, not silently dropped)**

| Rejected candidate | Reason |
| --- | --- |
| OpenType.js | JavaScript — not a Python/Typst helper |
| Pango | competing text-layout library; would bypass Typst's line breaker |
| WeasyPrint | HTML/CSS→PDF renderer — a Typst *alternative*, not a component |
| ReportLab | Python PDF generator — a Typst alternative |
| Yoga | UI Flexbox engine (React Native/iOS/Android/Qt) — wrong domain |
| kiwi.js | JavaScript port; use `kiwisolver` (Python) |
| Pang et al. TOG 2016 | web-design attention flow — **not** generalized to print layout energy (re-scope) |
| "exact pixel bounding box" | wrong unit for a vector pipeline: Typst `measure` returns **points**; HarfBuzz advances are **font units**; pixels appear only at rasterization (visual regression renders at fixed DPI) |
| "optical kerning" | not used: LCC relies on **font kerning** (GPOS applied by HarfBuzz/Typst). Optical (shape-based) auto-kerning is out of scope |
| PaperFit (influence) | adopted as *principle*: vision-in-the-loop verification with a defect taxonomy — implemented via visual_regression + vision_critic, not as a dependency |

## 6. Architecture decisions (the design)

1. **Division of labour.** Python: classification, hints, image analysis,
   plan generation, solver, verification driver, visual regression.
   Typst: line breaking, pagination, `measure`/`layout` fit truth,
   `query`/`locate` structure truth. Universe: only the two already-vendored
   packages.
2. **Layout plan = JSON** (JSON Schema 2020-12, generated from pydantic +
   drift test, CWC pattern), computed by Python, **applied through the
   existing `layout_state` overrides channel** (`width_scale`,
   `leading_mult`, `gap_after_pt`, `block_order`, `palette_overrides`) —
   `master.typ` is NOT forked; provenance (input hashes, engine version)
   travels inside the plan.
3. **What landed where** = dual channel: pymupdf bboxes (positions,
   authoritative, points) + `typst.query`/`eval` (structure, authoritative).
   Neither is assumed; both are asserted in controls.
4. **Feedback loop** = the existing `run_convergent_layout` K-pass loop
   (bounded `max_outer_passes=8`, SHA-256 cycle detection) + new LCC
   verification checks that fail closed with `LCC-*` codes. No blind
   one-shot path is permitted for in-scope documents.
5. **Determinism**: EPOCH_ZERO, FA fonts, fixed-seed kmeans, stable sorts,
   kiwisolver/DP determinism, no network — same inputs + same engine
   version → same bytes (asserted).
6. **Integration, not forking**: CWC still owns content fields (roles read
   from IR/CWC-allowed metadata only); FA still owns fonts (LCC reads the
   FA manifest, MUST NOT invent families, MUST NOT touch system fonts).

## 7. Affected surfaces, migration risk, reversibility

- **Affected:** new `src/uape_layout/layout_composition.py`,
  `contracts/layout-composition-1.0.0.md` + `.schema.json`,
  `tests/test_layout_composition.py`, a wired visual-regression baseline
  under `tests/baselines/`, AGENTS.md, `skills/layout-composition/SKILL.md`,
  CI/pre-commit gate step. No changes to CWC, FA, `master.typ`, or the
  renderer defaults.
- **Migration risk: low** — additive; existing suites untouched
  (baseline 224 + 1 must hold).
- **Reversibility: high** — delete the module/contract/tests/gate; no
  template or renderer behaviour changes.
- **What would change this decision:** disjunctive cross-page float
  constraints (CP-SAT trigger); section-aware headers (hydra trigger);
  baseline-grid requirements (gridlock trigger); portrait-figure content
  class (face-detection trigger); any need for procedural graphics with an
  LGPL-acceptable distribution answer (cetz re-score).

## 8. Non-claims

No aesthetic-quality guarantee (scoring terms are heuristics, not taste) ·
no PDF/UA-1 certification (still deferred per ADR-0003) · no legal
clearance beyond OFL-only fonts (ADR-0004 posture) · no claim that
saliency equals human attention (Hou–Zhang is a computational proxy) ·
no gradient-based global optimization (LayoutRectifier-style) · no
cross-document style learning · Pang et al. results are not claimed to
transfer to print · LCC v1 does not reflow math layout (mitex unchanged)
· **cross-environment byte-reproducibility of plans/renders is not
verified** (pinned to cv2 4.14.0 / numpy ≥ 2.4 / kiwisolver 1.5.1 —
contract §11) · **`text.costs` widow/orphan effect is owned by the
existing convergence audits, not asserted by LCC directly** (grep guard
only, contract §8.7) · cross-dpi visual-regression thresholds untested ·
no CI cross-version matrix (deliberate; trigger = first reported
cross-env plan-byte divergence).

## 9. Process record (hardening closure, amendment A1)

Events and decisions recorded during the adversarial-hardening pass
(2026-12-17) — each is fixed, accepted, or deferred-with-trigger, never
silent:

| Event | Disposition | Evidence |
| --- | --- | --- |
| **PR #6 (external event):** user-side merge of the font-triage state (`71f5e65`) into `main` mid-session (merged 2026-12-17T10:36Z, merge commit `94f0b77`) while LCC work continued on the session branch | **Accepted** — no action; LCC commits (`f40cdab`, `0e3e0cc`, `c5e7de2`) follow on `arena/0ef20f2a-uape` | `gh pr view 6` state MERGED; branch history |
| **`.gitignore` exception `!tests/baselines/*.png`** | **Fixed as a decision** — the repo ignores `*.png` globally; committed visual baselines are *required evidence* (R-LCC-11.1), so baselines are carved out explicitly with a comment rather than force-added (`git add -f` would hide the intent) | `.gitignore` lines 23-25; baseline tracked in `c5e7de2` |
| **`elapsed_ms` determinism bug** — wall-clock in `ConstraintReport` made plan bytes differ across runs; caught by the `test_plan_reproducible_bytes` control during development | **Fixed** — field removed from the artifact; contract §5.2 amended (wall-clock may be logged, never stored); `plan_reproducible_bytes` guard permanent | contract §5.2/§10.1; test `test_plan_reproducible_bytes` |
| **Branch pinning** — all LCC work on `arena/0ef20f2a-uape` (harness requirement; branched from `d32687b` of `main`) | **Accepted harness deviation** — recorded here; no other branch touched | session branch note |
| **Cross-channel disagreement had no policy** (gap 1) | **Fixed** — reconciliation policy + `LCC-REC-001` (contract §9.4, amendment A1); integration control uses `#hide(image(...))` (query sees 1, PDF lands 0) | `test_reconcile_disagreement_*` |
| **Default-path byte identity vs pre-LCC** (gap 2) | **Fixed** — SHA-256 `9976184c…b2fa6` (14,793 B) computed identically in a `71f5e65` worktree and post-LCC; pinned in `tests/baselines/lcc_probe_v1.json` + test | `test_default_path_byte_identity` |
| **Baseline provenance was presence-only** (gap 3) | **Fixed** — manifest with probe/image hashes, calibration constants, engine versions, mandatory `reason`; gate recomputes everything (`layout_composition check`) | contract §8.1b; `verify_baseline_manifest` |
| **Dependency pins** (gap 4) | **Fixed** — `kiwisolver>=1.5,<1.6` declared direct; `numpy>=2.4,<3` floor; cv2 range already pinned. Tested builds: cv2 4.14.0, numpy 2.4.6, kiwisolver 1.5.1. **No CI cross-version matrix — deliberate decision** (single pinned env; trigger = first reported cross-env plan-byte divergence) | `pyproject.toml`; `test_dependency_pins_declared` |
| **Cross-environment byte-reproducibility** | **Accepted non-claim** — FFT/kmeans/kiwisolver equivalence across platforms/BLAS builds not verified; calibration fixture detects in-environment drift | contract §11; ADR §8 |
| **`cv2.saliency` absence** (gap 8) | **Fixed as a recorded decision** — numpy substitute adopted now (rationale + switch trigger in §5); calibration fixture committed with tolerances | `tests/baselines/lcc_calibration/`; `test_calibration_fixture_no_drift` |
| **Figure-collision boundary** (gap 9) | **Fixed** — scope split documented (contract §8.5) and proven: `vision_critic` catches the figure case while LCC word-IoU stays silent on the same PDF | `test_figure_collision_boundary_vision_critic` |
| **`text.costs` was "partial"** (gap 11) | **Accepted non-claim with grep guard** — direct widow-orphan assertion belongs to convergence audits; LCC guards the policy line in `master.typ` only | contract §8.7/§11; `test_master_typ_costs_policy_untouched` |
| **Contract amendment without file rename** (gap-closure mechanism) | **Fixed** — amendment registry in contract §13 (A1): non-semantic hardening recorded in place; any semantic change (plan fields, bounds, thresholds, code meaning) MUST bump version + file names | contract §13 |
