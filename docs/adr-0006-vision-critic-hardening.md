# ADR-0006: Vision critic hardening (VCC-1.0.0)

- **Status:** Accepted (decision gate — committed BEFORE implementation)
- **Date:** 2026-12-17
- **Precedes:** `contracts/vision-critic-1.0.0.md` (VCC-1.0.0)
- **Does not reopen:** ADR-0002 (CWC), ADR-0003 (FA), ADR-0004 (font set),
  ADR-0005 (LCC) — their gates stand; this ADR only consumes their outputs.
- **Branch:** `arena/0ef20f2a-uape` (no deviation)
- **Confidence:** High

## 1. Mission

Answer, with evidence: **why did `vision_critic` fail to catch the
FIG-CANOV-01 rendering errors, and what upgrades does it need?** Then
close the remaining gaps under the established ADR + contract +
negative-control discipline, consuming CWC-1.0.0, FA-1.0.0, LCC-1.0.0,
the query/pymupdf dual channel, and `visual_regression`.

## 2. Phase 0 — current-state audit of `vision_critic`

| Question | Finding (file:line where load-bearing) |
| --- | --- |
| Inputs | Rendered PDF bytes + **compiler figure probes** (geometry/intent) + **source-derived** `expected_labels` + editable SVG `source_by_figure` + figure intents (`audit_pdf_text_geometry` :581; `build_spread_audit_package` :1196). VLM package = 300 dpi page PNGs + native-resolution figure crops + 1024 px overlapping tiles + ≤1024 overview + sources/labels/intents. The critic never sees source *code* as prose — it sees source-derived expectations and editable SVG. |
| Defect classes with code paths | Closed taxonomy `DefectKind` = **15 kinds** (:114-139). **Raised by actual code (11):** `page_edge_overflow` (:636), `text_collision` (:673), `missing_glyph` (:698), `font_substitution` (:710), `low_contrast` (:728), `illegible_downscale` (:743), `text_outside_container` (:781), `blank_figure` (:804), `missing_label` (:840), `opaque_mask` (:1026), `broken_image` (:1109/1130/1146). **Never constructed (4):** `clipped_text`, `arrow_detached`, `connector_crossing`, `label_overlap` — grep-verified: zero constructors outside the `Literal` declaration. |
| Resolution | Deterministic audits operate on **vector geometry in points at full PDF resolution** (no raster step); the illegibility check rasterizes conceptually via `size * dpi/72 < min_text_px` at dpi=300. VLM evidence: 300 dpi (incident era: **108 dpi whole-page overviews only**). |
| Structured verdicts? | **Yes:** `VisualDefect` (kind, severity, source, figure_id, page_num, message, **bbox_pt**, evidence, confidence) + `CriticVerdict` (status pass/warn/fail, defects, patches, audit_trail) — pydantic closed schema (:145-165); `verdict_from_defects` (:1291) fail-closed on any error severity. |
| Retry/repair loop? | **Yes:** `run_convergent_layout` K-pass (≤ `max_outer_passes=8`), error defects folded into badness, patches (width_scale/palette/swap/align-flip) applied, SHA-256 cycle detection, `stop_reason="visual_defects_remain"`/`converged=False` while errors persist (:241-260, :333+); plus renderer figure-policy repair (strict/auto/diagnostic replacement). |
| What FIG-CANOV-01 emitted | **Nothing.** Every gate at the time passed: Typst exited 0 (warnings not fatal), fonts were embedded, and the Tier-1 ink-collision audit only compared body words against figure rectangles — it could not see *inside* a figure; evidence was 108 dpi whole-page PNGs with no source/intent/verdict. Recorded in `tests/test_fig_canov_critic.py` docstring and `docs/rendering-safeguards.md`. No machine log of the original run survives (`.cache/` holds only corrected-build artifacts) — the emission record is the incident document + regression suite, marked as such. |
| Consumers today | `convergence_engine` (:241/:333), `qa_gate.run_prepress_qa_gate` (:313-360, incl. `visual_baseline_pdf` → `compare_pdfs`), `batch_orchestrator`; tests: `test_fig_canov_critic` (30), `test_stage5_critics`, `test_markdown_figures`, `test_layout_composition` (boundary). |

## 3. Phase 1 — defect-class inventory (caught? how? tested?)

| # | Defect class | Caught? | Mechanism | Tested today? |
| --- | --- | --- | --- | --- |
| 1 | Clipped text | **Partially — no raise site** | `text_outside_container` covers >40 % escapes; fidelity SSIM covers embed-time clipping; ≤40 % straddle unflagged (deliberate ascender tolerance, :764-770) | No direct control → **gap** |
| 2 | Text past page edge / safety margin | **Yes** | `page_edge_overflow` (6 pt safety margin) | **Yes** (`test_page_edge_overflow_detected`) |
| 3 | Text outside its container | **Yes** | `text_outside_container` (center inside, >40 % outside) | **No direct control → gap** |
| 4 | Colliding text runs | **Yes** | `text_collision` (both-axes ≥2 pt, Telugu-padding tolerant) | **Yes** (`test_colliding_text_runs_detected`) |
| 5 | Missing glyphs / tofu | **Yes** | U+FFFD scan per span | **No direct control → gap** (codepoint-coverage gate tested instead) |
| 6 | Silent font substitution | **Yes** | `is_font_substitution` + FA coverage gate + preflight unknown-font warnings | **Yes** (unit + gates; no rendered-PDF case → gap for a *real* PDF) |
| 7 | Low contrast (WCAG) | **Yes** | `contrast_ratio` 4.5:1 / 3:1 large | **No direct control → gap** (verdict plumbing uses it only) |
| 8 | Broken images / missing figures | **Yes** | `blank_figure` + `broken_image`×3 (fidelity) | **Yes** (blank + fidelity divergence) |
| 9 | Illegible at downscale | **Yes** | `illegible_downscale` (dpi 300, floor 12 px) | **No direct control → gap** |
| 10 | Misplaced figures (LCC plan intent vs landed) | **No** | Critic does not consume `LayoutPlan` | **No → gap** |
| 11 | Declaration mismatch (query vs PDF) | **No in critic** | LCC `verify_render`/`LCC-REC-001` exists but is not surfaced as a critic verdict | LCC-side only → **integration gap** |
| 12 | Overflow from margins | **Yes** (×2 channels) | critic `page_edge_overflow` + LCC word-level `LCC-OVF-001` | **Yes** both |
| 13 | Opaque masks (incident signature) | **Yes** | `audit_svg_masks` | **Yes** (incident + full-canvas controls) |
| 14 | Missing labels | **Yes** | `missing_label` + renderer label lanes | **Yes** |
| 15 | Visual baseline regression | **Wired, unowned** | `qa_gate(visual_baseline_pdf=…)` → `compare_pdfs` exists; **no committed baseline PDF, no caller passes it**; `compare_page_images` consumed only by LCC probe tests | **Gap → wire + commit** |
| — | `arrow_detached` / `connector_crossing` / `label_overlap` | **Caught upstream as render rejections** | native Fletcher raises `FigureLayoutError` (`markdown_figures.py:394-524`); never emitted as `VisualDefect` | Renderer-side controls exist (harness/figure suites) → taxonomy over-declares |

## 4. Phase 2 — root cause of the FIG-CANOV-01 miss

| Hypothesis | Verdict | Evidence |
| --- | --- | --- |
| Downscaled overview only (108 dpi) | **Confirmed (incident-time); rejected (today)** | `test_build_spread_audit_package_full_resolution` pins 300 dpi + native crops + tiles; docstring of `test_fig_canov_critic` records the 108 dpi blind spot |
| Code-only / shallow verification | **Confirmed (incident-time); rejected (today)** | "the critic had no source/intent/verdict" (test docstring); today: probes + expected_labels + editable SVG + fidelity |
| No deterministic preflight upstream | **Confirmed (incident-time); rejected (today)** | Typst exited 0 on warnings then; now `compile_with_warnings` raises, font-coverage gate, package check (`typst_preflight`) |
| No baseline | **Confirmed (incident-time); partially fixed today** | `compare_pdfs` wired into `qa_gate` — but no committed baseline PDF and no passing caller: **still a residual gap (closed by this ADR)** |
| No structured verdict | **Confirmed (incident-time); rejected (today)** | `VisualDefect`/`CriticVerdict` closed schema with coordinates |
| No retry loop | **Confirmed (incident-time); rejected (today)** | K-pass convergence folds error defects; figure-policy repair |
| Perceptual slip on structured images | **Unverifiable** | VLM packages are built, but `vlm_critic_fn` is an optional external callback; no VLM run logs exist in the repository. The deterministic audits now catch the incident signature without any VLM. |
| No OCR cross-check | **Confirmed as absent; rejected as a fix** | No OCR anywhere — by design: SVG-internal labels are **pathified** on embed (not extractable text), Telugu extraction is heuristic (`rendering-safeguards.md`); the cross-check that works is source-vs-render **fidelity SSIM** + renderer label lanes + captions-as-PDF-text. OCR would read pixels of pathified glyphs it cannot align to `expected_labels`. |
| Single-pass critique | **Confirmed (incident-time); rejected (today)** | K-pass loop pre-existed but had no visual inputs; now defects feed badness each pass |

**Root cause (composite, evidence-backed):** the incident-era critic had
**no access to intent** (no source labels, no figure geometry probes, no
editable source), **no defect taxonomy or structured verdict** (nothing
to emit), **no deterministic preflight** (warnings were not fatal), and
**only 108 dpi whole-page pixels** — so wrong geometry, opaque masks, and
overlapping labels were invisible to every gate. Each of these is now
individually confirmed-fixed *except* baseline ownership, the LCC channel
integration, and the untested/uncatchable classes in §3.

## 5. Weighted decision gate

Dimensions (weights sum 100): taxonomy coverage (16) · determinism/offline
(16) · integration cost with convergence/qa_gate/LCC (14) · evidence
strength of each control (12) · dependency weight (12) · bounded runtime
(10) · reversibility (10) · upstream health (10). Scores 1–5. Adopt the
challenger only if it beats the incumbent by ≥ 5 and no stop condition
fires.

| Option | Scores | Weighted |
| --- | --- | --- |
| **B. VCC-1.0.0: contract + gap-fill over the existing critic** (per-class clauses/controls, `clipped_text` raise site, taxonomy retirement of 3 renderer-sourced kinds, LCC-REC channel entry, misplaced-figure vs plan, committed baseline PDF wired through `qa_gate`, gates) | 5,5,5,5,5,4,5,5 | **96.0** |
| A. Status quo + documentation only | 2,5,5,2,5,5,5,5 | 71.0 |
| C. External VLM-only critic (replace deterministic layer) | 3,1,2,2,2,3,2,3 | 49.0 |
| D. OCR-first verification | 2,3,2,2,2,3,3,3 | 47.0 |

**Decision: Option B.** Margin +25 over next-best. Stop conditions: all
clear — pipeline entry points known (§2), Typst/typst-py pinned, FA
inventory enforced, baseline artifacts creatable in-repo, no new package
required, every solver/check bounded (per-span O(n), fidelity O(figures)).

## 6. Per-candidate dispositions

| Candidate | Disposition | Why / trigger |
| --- | --- | --- |
| Existing deterministic audits + verdict schema | **Adopt as base** | already fail-closed, tested, integrated |
| `clipped_text` raise site (center inside, partial escape on left/right/bottom beyond ascender tolerance) | **Adopt** | closes taxonomy hole without false-positiving benign top-edge ascender straddle (:764-770) |
| Taxonomy retirement: `arrow_detached`, `connector_crossing`, `label_overlap` | **Adopt (retire)** | grep-verified zero constructors; conditions are **render rejections** (`FigureLayoutError`, `markdown_figures.py:394-524`), not critic defects — keeping them over-declares coverage. Reopen trigger: if a defect (not an exception) path needs them |
| `LCC-REC` consumption (`declaration_mismatch`) + `LayoutPlan` consumption (`misplaced_figure`) | **Adopt** | mission requirement; reuses LCC-1.0.0 verbatim (no fork) |
| Committed baseline PDF + `qa_gate(visual_baseline_pdf=…)` consumer | **Adopt** | closes "wired but unowned"; `compare_pdfs` thresholds unchanged |
| OCR cross-check | **Reject** | pathified labels + Telugu extraction caveats; fidelity SSIM is the working cross-check (evidence §4) |
| Auto-invoking an external VLM in CI | **Defer-with-trigger** | offline/determinism posture; `vlm_critic_fn` stays an external callback. Trigger: an offline, version-pinned VLM artifact exists |
| New packages/deps | **Reject** | none needed (pymupdf/typst/PIL only) |
| Ink-raster partial-clip detector | **Defer-with-trigger** | bbox heuristics cover left/right/bottom straddles; trigger: a real clipped-text escape ≤40 % on the top edge ships |

## 7. Affected surfaces, migration risk, reversibility

- **Affected:** `vision_critic.py` (taxonomy +2/−3, `clipped_text`,
  `audit_document_channels`), `contracts/vision-critic-1.0.0.md`,
  `tests/test_vision_critic_vcc.py`, `tests/baselines/vcc_probe.pdf`,
  CI step + pre-commit hook, AGENTS.md/skill notes, this ADR.
- **Not touched:** CWC/FA/LCC contracts and gates, `master.typ`,
  renderer behaviour, ADR-0002/0003/0004/0005 decisions.
- **Migration risk: low** — additive kinds; retirement verified
  constructor-free; baseline is a new opt-in artifact.
- **Reversibility: high** — delete contract/tests/baseline/hook; critic
  code changes are additive except the 3-kind retirement (restore from
  git).
- **What would change this decision:** need for defect-level (not
  exception) reporting of renderer geometry errors; an offline VLM
  artifact; a real top-edge clipped-text escape.

### Process record — VCC-1.0.0 hardening closure (2026-12-17)

Post-implementation audit surfaced eight residual gaps. ADR-0006 is
**not** reopened: no architectural decision changes (§5/§6 stand); this
record disposes each gap as fixed / accepted / deferred-with-trigger.
`contracts/vision-critic-1.0.0.md` is untouched (stays 1.0.0 per its
§11 — no version bump). VCC controls: 20 -> 26.

| # | Gap | Disposition | Evidence (control / artefact) |
| --- | --- | --- | --- |
| 1 | Tiling/resolution for small-text detection | **FIXED** — strategy pinned: deterministic path is vector-point full-res (no raster in the decision path); perceptual path is 300 dpi native crops + 1024 px tiles with 128 px overlap | `test_tile_windows_cover_crop_without_blind_gaps` (numpy grid proves zero blind gaps for 5 crop shapes incl. sub-tile and non-divisible; consecutive starts <=896 px ⇒ >=128 px context overlap; package `tile_count` equals `_tile_windows` over real crop pixels; wide crop splits >=2 tiles); plus `test_build_spread_audit_package_full_resolution`, `test_illegible_downscale_control` |
| 2 | VLM critic status | **ACCEPTED — OPTIONAL external callback**, never auto-invoked; deterministic audits remain the gate (§6 defer-with-trigger stands, not reopened) | `test_default_path_no_vlm_and_audit_trail_captured` (`vlm_critic_fn=None` ⇒ zero `vlm_package_fingerprint` entries, clean converge); invoked-path fingerprint capture pinned by `tests/test_fig_canov_critic.py::test_convergence_carries_defects_and_intent` |
| 3 | Pathified-label SSIM cross-check, direct test | **FIXED** | `test_pathified_label_ssim_cross_check`: PDF extraction yields no alphabetic characters (label is paths only ⇒ extraction cannot verify it), source-vs-render fidelity flags a moved label (`broken_image`, SSIM evidence), verdict != pass; matching source stays clean |
| 4 | `FigureLayoutError` retirement safety | **FIXED** — retired kinds must be *rejected upstream*, not dropped | `test_retired_conditions_rejected_upstream`: three real geometry constructions raise `FigureLayoutError` ("is detached" = `arrow_detached`; "overlaps a connector"; "edge labels overlap each other" = `label_overlap`); absence from the critic taxonomy remains pinned by `test_taxonomy_retired_kinds_absent` |
| 5 | Typst warnings preflight ownership | **ACCEPTED — owned by `uape_layout.typst_preflight` (render stack), coverage gate owned by FA; VCC consumes both** (contract R-VCC-7.1 cites, does not own) | `compile_typst_source(fail_on_warnings=True)` + `audit_typst_warnings`; controls `test_compile_typst_source_fails_on_unknown_font`, `test_renderer_coverage_gate_fails_with_no_fonts`; the strengthened `test_vcc_clause_control_matrix` now asserts every §10 citation actually exists |
| 6 | Top-edge clip <=40% non-claim | **ACCEPTED — miss demonstrated and pinned** (reopen/trigger unchanged: ink-raster detector, contract §9) | `test_top_edge_clip_band_miss_demonstrated`: center-in top straddle measured at 38.2% outside ⇒ **silent today** (the miss); same text at 41.8% ⇒ `text_outside_container` (threshold pinned); center-out span at 56% never container-checked (center-in scope, contract §9) |
| 7 | VLM log capture going forward | **capture machinery FIXED; disk persistence DEFERRED-WITH-TRIGGER** | pinned by `test_default_path_no_vlm_and_audit_trail_captured`: every pass appends a structured entry (`pass`, `defects` full `VisualDefect` dumps) and the trail JSON-round-trips (loggable). **Trigger: the first non-test invocation of `vlm_critic_fn` MUST persist `ConvergenceResult.audit_trail` as JSONL (`<output>.vlm-audit.jsonl`) in the same run** — in-repo there is no external VLM, so persistence has no consumer yet (§6 defer-with-trigger) |
| 8 | `misplaced_figure` end-to-end wiring | **DEFERRED-WITH-TRIGGER — assessment: wiring is an LCC change, not a VCC change** | `test_misplaced_figure_wiring_trigger_pin`: plan intent (`box_width_pt=120`) is recorded but `plan_to_layout_state` keeps `width_scale=1.0` — the unrealized delta is exactly what `test_misplaced_figure_plan` detects at the critic boundary. Realising boxes means changing `plan_to_layout_state` (ADR-0005 §3.6/§6.3 semantics, byte-reproducibility risk) → would reopen **ADR-0005**, out of this ADR's scope. **Trigger: the first pipeline run consuming an image `LayoutPlan` end-to-end ⇒ LCC amendment for box realisation + upgrade this control from synthetic to pipeline** |

Citation note: `test_figure_collision_real_case` (real figure-collision
negative control, complementary with LCC) is cited here as the companion
control for contract R-VCC-2.4 — it lives outside §10's clause rows.

Suite impact: full suite 292 + 1 -> 298 + 1 expected (6 new controls;
272 + 1 pre-VCC baseline chain unchanged).

## 8. Non-claims

No OCR / universal accessibility certification · no VLM judgement is
claimed or required in v1 (packages are built; invocation is external) ·
no claim that bbox heuristics detect ink-level clipping on the top edge ·
container checks apply only to spans whose center lies inside the figure
probe (center-outside spans are body flow, by design) · fidelity SSIM
thresholds (0.90/0.97) are calibrated starting points · PDF/UA-1 remains
deferred (ADR-0003) · cross-environment raster equivalence for
`compare_pdfs` inherits LCC's pinned-environment non-claim · the original
FIG-CANOV-01 run left no machine log (recorded above as unverifiable).
