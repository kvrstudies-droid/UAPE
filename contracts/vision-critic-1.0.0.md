# VCC-1.0.0 — Vision Critic Contract

- Version: `1.0.0` (fail-closed)
- Status: **normative** for the UAPE visual critic (Phase 4 deliverable)
- Supersedes: none (hardening of the existing critic; incident record in
  `docs/rendering-safeguards.md`)
- Authority: `docs/adr-0006-vision-critic-hardening.md` (decision gate `6ebb645`)
- Related: CWC-1.0.0 · FA-1.0.0 · LCC-1.0.0 (§9.4 reconciliation consumed verbatim)

## 1. Scope

**In scope:** the deterministic defect taxonomy and verdict schema of
`vision_critic.py`; per-class detection clauses and controls; the
dual-channel entry point (`audit_document_channels`) that consumes the
pymupdf position channel and the `typst.query` structure channel and
reconciles them per LCC-REC; `LayoutPlan` intent-vs-landed checks; the
wired `visual_regression` baseline consumer through
`qa_gate.run_prepress_qa_gate(visual_baseline_pdf=...)`; upstream
preflight and the K-pass retry loop as part of the critic's contract.

**Out of scope:** OCR (rejected, ADR-0006 §6); auto-invoking an external
VLM in CI (deferred-with-trigger); ink-raster top-edge clipping detection
(deferred-with-trigger); renderer geometry rejections (native Fletcher
`FigureLayoutError` — see §3 boundary); PDF/UA-1 (ADR-0003).

## 2. Inputs and division of labour

1. The critic MUST receive, at minimum: the rendered PDF, the compiler
   figure probes (geometry/intent), and source-derived expectations
   (`expected_labels`, editable SVG `source_by_figure`). Pixel-only
   inspection of a document is non-conforming (the incident root cause).
2. **Renderer** owns specification/runtime/layout rejection
   (`FigureLayoutError`, figure-policy repair). **FA** owns font
   admission (the critic consumes its inventory, never re-decides it).
   **LCC** owns layout-plan intent and the reconciliation rule; the
   critic consumes both verbatim and MUST NOT fork them.
3. Deterministic layers MUST run before any perceptual (VLM) layer;
   perceptual verdicts are advisory inputs to the K-pass loop, never the
   sole gate.

## 3. Defect taxonomy (closed; every kind MUST have a constructor)

`DefectKind` (14 kinds) is the failure-code surface. A control scans
`vision_critic.py` and FAILS if any kind lacks a `kind="..."` constructor
site — dead taxonomy is a contract violation (**R-VCC-1.1**). The kinds
`arrow_detached`, `connector_crossing`, `label_overlap` are **retired**:
those conditions are native-Fletcher render rejections
(`markdown_figures.py:394-524`) and MUST NOT re-enter the taxonomy
without a defect-level (not exception-level) path — reopen trigger
recorded in ADR-0006 §6 (**R-VCC-1.2**).

| Kind | Class | Clause |
| --- | --- | --- |
| `page_edge_overflow` | text past page edge/safety margin (6 pt) | R-VCC-2.1 |
| `text_outside_container` | >40 % of a center-inside span outside its figure probe | R-VCC-2.2 |
| `clipped_text` | center-inside span escaping **≥4 pt** (≈ one glyph lost) on the **left/right** edge within the 40 % band — below that is line-box bearing overhang, not a cut (measured false positive: STEM wrapped labels, 2.0 pt); top/bottom ascender-descender straddles stay benign | R-VCC-2.3 |
| `text_collision` | colliding word boxes, both axes ≥2 pt | R-VCC-2.4 |
| `missing_glyph` | tofu as U+FFFD **or NUL** (`.notdef` slots — pymupdf evidence) | R-VCC-2.5 |
| `font_substitution` | Telugu run in a non-Telugu/non-Noto family (silent fallback) | R-VCC-2.6 |
| `low_contrast` | WCAG 1.4.3/1.4.11 (4.5:1, 3:1 large) against white | R-VCC-2.7 |
| `illegible_downscale` | span < 12 px at 300 dpi | R-VCC-2.8 |
| `blank_figure` / `broken_image` | no ink in probe; fidelity SSIM < 0.90 (warn < 0.97) | R-VCC-2.9 |
| `opaque_mask` | sub-canvas white fill (the FIG-CANOV-01 signature) | R-VCC-2.10 |
| `missing_label` | expected source label absent from the centered figure box | R-VCC-2.11 |
| `misplaced_figure` | landed probe width ≠ `LayoutPlan.box_width_pt` by >2 pt | R-VCC-5.2 |
| `declaration_mismatch` | query channel vs pymupdf channel disagree (LCC-REC-001) | R-VCC-5.1 |

## 4. Verdict schema (structured, coordinates, fail-closed)

1. Every defect MUST be a `VisualDefect` with `kind`, `severity`,
   `source`, `message`, and — for geometry classes — `bbox_pt`
   `[x0, y0, x1, y1]` in **points** (**R-VCC-3.1**).
2. `verdict_from_defects` MUST map any `error` defect to `fail`, any
   warning-only set to `warn`, and the empty set to `pass`
   (**R-VCC-3.2**). Free-form prose verdicts are non-conforming.
3. `CriticVerdict.audit_trail` MUST carry the evidence fingerprint
   (`package_fingerprint`) for any VLM-based pass.

## 5. Channels, reconciliation, and plan intent

1. `audit_document_channels(pdf, source, probes, plan=None, ...)` MUST
   run the pymupdf geometry audit AND the `typst.query` image-element
   probe, then reconcile per LCC-1.0.0 §9.4: equality required;
   disagreement → `declaration_mismatch` carrying both values and the
   `LCC-REC-001` evidence tag — never a silent pass (**R-VCC-5.1**).
2. When a `LayoutPlan` is supplied, each plan image's `box_width_pt` is
   compared with the landed probe rect (±2 pt) → `misplaced_figure`
   (**R-VCC-5.2**). v1 control is synthetic-aligned/misaligned; wiring
   `plan_to_layout_state` to realize image boxes end-to-end is
   deferred-with-trigger (first pipeline run consuming an image plan —
   trigger recorded here and in the closure report).
3. Both channels MUST be independently exercised by controls; neither is
   assumed correct from documentation.

## 6. Resolution and evidence policy

1. Deterministic audits operate on vector geometry in points at full PDF
   resolution — no raster downscale in the decision path (**R-VCC-4.1**).
2. Perceptual evidence MUST be built at 300 dpi with native-resolution
   figure crops and overlapping 1024 px tiles (never whole-page 108 dpi
   overviews alone) — pinned by
   `test_build_spread_audit_package_full_resolution` (**R-VCC-4.2**).
3. Baseline comparisons render at a fixed dpi with the
   `visual_regression` all-gates-must-hold verdict (SSIM + blurred SSIM +
   tile gates + pixel fraction; pHash evidence-only).

## 7. Retry/repair and preflight (part of the critic's contract)

1. Error defects MUST feed the K-pass convergence loop
   (`max_outer_passes=8`, SHA-256 cycle detection); while error defects
   persist the run MUST end `converged=False`,
   `stop_reason="visual_defects_remain"` (**R-VCC-6.1**).
2. Upstream preflight MUST fail closed on Typst warnings (unknown font
   family included) and on font-coverage gaps — a green exit code alone
   is never sufficient evidence (**R-VCC-7.1**).

## 8. Visual baseline (wired consumer)

1. `qa_gate.run_prepress_qa_gate(..., visual_baseline_pdf=...)` MUST be
   exercised by a control with a **committed baseline PDF**
   (`tests/baselines/vcc_probe.pdf`): identical target → `pass`, changed
   target → `fail` (**R-VCC-8.1**).
2. The baseline's SHA-256 is pinned in the control; regenerating it
   requires updating the pin in review (silent regeneration fails the
   test) (**R-VCC-8.2**).

## 9. Non-claims

No OCR / universal accessibility certification · no VLM judgement is
claimed or required in v1 (`vlm_critic_fn` remains an external callback;
trigger for CI invocation = an offline version-pinned model artifact) ·
bbox heuristics do not detect ink-level clipping on the **top/bottom**
edges within the 40 % band (ascender/descender tolerance; trigger =
ink-raster detector) · container checks apply only to spans whose center
lies inside the figure probe · fidelity SSIM thresholds (0.90/0.97) are
calibrated starting points · cross-environment raster equivalence for
`compare_pdfs` inherits LCC's pinned-environment non-claim · the original
FIG-CANOV-01 run left no machine log (recorded unverifiable, ADR-0006 §4)
· PDF/UA-1 remains deferred (ADR-0003).

## 10. Clause → control map

| Clause | Controls |
| --- | --- |
| R-VCC-1.1 / R-VCC-1.2 | `test_taxonomy_kinds_all_constructed`, `test_taxonomy_retired_kinds_absent` |
| R-VCC-2.1 | `test_page_edge_overflow_control` (existing: `test_page_edge_overflow_detected`) |
| R-VCC-2.2 | `test_text_outside_container_control` |
| R-VCC-2.3 | `test_clipped_text_control` |
| R-VCC-2.4 | `test_text_collision_control` (existing: `test_colliding_text_runs_detected`) |
| R-VCC-2.5 | `test_missing_glyph_control` |
| R-VCC-2.6 | `test_font_substitution_real_render` |
| R-VCC-2.7 | `test_low_contrast_control` |
| R-VCC-2.8 | `test_illegible_downscale_control` |
| R-VCC-2.9 | existing: `test_blank_figure_detected`, `test_figure_fidelity_detects_source_render_divergence` |
| R-VCC-2.10 | existing: `test_audit_svg_masks_flags_incident_masks`, `test_convergence_fails_on_incident_opaque_mask` |
| R-VCC-2.11 | existing: `test_missing_expected_label_detected` |
| R-VCC-3.1 / R-VCC-3.2 | `test_verdict_coordinates`, `test_verdict_fail_closed` (existing: `test_verdict_from_defects_fail_warn_pass`) |
| R-VCC-4.1 / R-VCC-4.2 | `test_audit_document_channels_clean` (vector path), existing: `test_build_spread_audit_package_full_resolution` |
| R-VCC-5.1 | `test_declaration_mismatch_channel`, `test_fig_canov_01_replay_verdict` |
| R-VCC-5.2 | `test_misplaced_figure_plan` |
| R-VCC-6.1 | existing: `test_convergence_carries_defects_and_intent`, `test_convergence_fails_on_incident_opaque_mask` |
| R-VCC-7.1 | existing: `test_compile_typst_source_fails_on_unknown_font`, `test_renderer_coverage_gate_fails_with_no_fonts` |
| R-VCC-8.1 / R-VCC-8.2 | `test_visual_baseline_qa_gate_wired`, `test_visual_baseline_pin` |
| R-VCC-9.1 | `test_vcc_clause_control_matrix` |

## 11. Versioning

Fail-closed: any contract change bumps the version and the file name
(`vision-critic-<ver>.md`). Defect-kind additions/removals are semantic
changes. No compatibility layers in v1.
