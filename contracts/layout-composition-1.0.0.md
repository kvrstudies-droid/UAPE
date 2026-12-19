# LCC-1.0.0 — Layout Composition Engine Contract

- Version: `1.0.0` (fail-closed)
- Status: **normative** for UAPE LCC v1 (Phase 3 deliverable)
- Supersedes: none (new layer)
- Authority: `docs/adr-0005-layout-composition.md` (decision gate `f40cdab`)
- Related: `contracts/content-waiver-checklist-1.0.0.md` (CWC-1.0.0),
  `contracts/font-assurance-1.0.0.md` (FA-1.0.0)

## 1. Scope

**In scope (v1):** content-role classification (text-aware); font-metric
hints (FA-manifest-backed, fontTools-measured); image analysis (focal
point, quiet zones, palette, contrast, native-size policy — saliency via
numpy spectral residual); layout plan generation (JSON Schema 2020-12);
bounded deterministic solver (kiwisolver continuous geometry + sequential
placement with operation bounds); verification of what landed where
(pymupdf positions + `typst.query` structure); visual-regression baseline
wiring; fail-closed failure taxonomy; deterministic offline operation.

**Out of scope (v1, recorded non-claims §11):** multi-column solving
(template is single-flow; model carries `columns` but v1 solves only
`columns=1` and MUST fail closed otherwise); cross-page float optimization
(CP-SAT trigger); section-aware running headers (hydra trigger); baseline
grid (gridlock trigger); procedural graphics (cetz rejected); face
detection; seam carving; gradient-based global optimization; PDF/UA-1
certification (ADR-0003 deferral); math-layout changes (mitex unchanged).

## 2. Roles and responsibilities

1. **Python (the brain).** Classification, hints, image analysis, plan
   generation, solver, verification driver, visual regression.
2. **Typst (the source of truth).** Line breaking, pagination, widow/orphan
   costs (`master.typ:87`), `measure`/`layout` fit truth, `query`/`locate`
   structure truth. LCC MUST NOT reimplement any of these in Python.
3. **FA (fonts).** LCC reads the FA manifest; every `family_hint` MUST be
   a manifest family (else `LCC-FNT-001`); LCC MUST NOT touch system fonts.
4. **CWC (content).** LCC reads CWC-passed IR fields only; LCC MUST NOT
   modify content fields or CWC semantics.
5. **Division of labour is normative:** a layout decision is *composed* by
   Python, *realized* by Typst, and *verified* against both channels
   (§9). No blind one-shot path: in-scope documents MUST pass through
   compose → render → verify, and verification failures MUST stop delivery.

### 2.1 Content-role mapping (text-aware, font-aware)

| IR node type (schema.py) | LCC role | FA role hint (family source) |
| --- | --- | --- |
| `HeadingNode` | `heading` | `display-te` → fallback `body-te`/primary |
| `ParagraphNode` | `body` | `body-te` (Telugu span) else `body-latin` → primary |
| `ListNode` | `list` | same as `body` |
| `TableNode` | `table` | same as `body` |
| `ImageNode` | `figure` | `figure-latin` → primary |
| `StemPlotNode` | `stem` | `figure-latin` → primary |
| `DiagnosticCalloutNode` | `callout` | `body-te` → primary |
| math spans / mitex outputs | `math` | `math` → primary |

An unknown node type MUST fail closed (`LCC-CLS-001`). `family_hint` MUST
resolve to a family present in the FA manifest; resolution failure MUST
fail closed (`LCC-FNT-001`).

## 3. Layout plan artifact (machine-readable JSON)

1. The layout plan is a single JSON object validated against
   `contracts/layout-composition-1.0.0.schema.json` (JSON Schema draft
   2020-12, generated from the pydantic models in
   `src/uape_layout/layout_composition.py`; drift is fatal —
   `LCC-SCH-001`).
2. The plan MUST be reproducible: identical inputs (manifest bytes, IR
   bytes, image bytes, engine version) MUST produce byte-identical plan
   JSON (sorted keys, no wall-clock fields —
   **R-LCC-10.1**).
3. Provenance MUST include: `engine_version`, `lcc_version`,
   `manifest_sha256`, `ir_sha256`, per-image `image_sha256`.
4. The plan is applied to the renderer through the existing
   `layout_state` overrides channel (`width_scale`, `leading_mult`,
   `gap_after_pt`, `block_order`, `palette_overrides`);
   `master.typ` MUST NOT be forked by this layer.
5. `block_order` MUST equal the IR block order unless a placement
   decision records an explicit, provenance-carrying reorder; IR order is
   the default and the tested case.
6. **Opt-in entry point (R-LCC-3.5):** layout composition is opt-in
   via `plan_to_layout_state(plan)` passed to
   `renderer.render(layout_state=...)` — the state carries `lcc_plan`
   provenance plus derived `overrides`/`block_order`. Without the
   opt-in (no `layout_state`, or empty), the render MUST be
   **byte-identical** to the pre-LCC default path (SHA-256 pinned in
   `tests/baselines/lcc_probe_v1.json`, control
   `test_default_path_byte_identity`). With the opt-in, the plan MUST
   be consumed: the state reaches `sys_inputs` and the output differs
   from the default path (`test_optin_consumes_plan`).

## 4. Measurement contract (Typst is the source of truth)

1. Python line-count/height estimates are **hints** (`*_hint` fields) and
   MUST be labelled as such in the schema; they MUST NOT drive pass/fail.
2. Measured values (`measured_height_pt`) MUST come from Typst `measure`
   (contextual, `width:`-sized block) or `layout` (container = page −
   margins), probed through `typst.query`/`eval` on the source —
   **R-LCC-1.4**.
3. `measure(width: auto)` = infinite single line (verified: `winf` ≫
   `w50`); `measure(block(height: 1fr))` returns `0.0` — remaining-height
   questions MUST use `layout`. These semantics are recorded facts, not
   assumptions.
4. Hint-vs-measure divergence MUST be reported in the verification
   report (informational, non-fatal); only measured values feed
   constraint checks.
5. **Available space and `1fr` (workaround consistency):** available
   space MUST be computed in Python as page − margins from `PageSetup`
   and cross-checked against a Typst `layout` probe (they MUST agree);
   `measure` MUST NEVER be called on a `1fr` block — `measure` of a
   `1fr` block returns `0.0` (verified fact, §3 capability table), so
   remaining-height questions use `layout`. The engine's probe generator
   contains no `1fr` (grep control) — **R-LCC-4.5**.

## 5. Solver contract (bounded, deterministic, fail-closed)

1. Continuous geometry (image box fit, alignment ties) uses
   `kiwisolver` with REQUIRED constraints for bounds and WEAK suggestions
   for preferred sizes; discrete placement is sequential in IR order.
2. **Operation bounds (normative):** with `n` blocks and `m` images,
   variables ≤ `4m + 2n`, constraint rows ≤ `8m + 6n`, placements O(n),
   image analysis O(pixels) with fixed 64×64 saliency working set —
   **R-LCC-5.4**. Wall-clock is logged by tooling but MUST NOT be stored
   in plan bytes (R-LCC-10.1 byte-reproducibility wins); the bound test
   asserts variable/row counts.
3. Hard constraints (violation → `LCC-CST-001`, fail closed):
   image box within column width and max height; requested figure width ≥
   120 pt; margins ≥ 0; `columns == 1` in v1; every placement id exists
   in IR; `block_order` is a permutation of IR ids.
4. Soft constraints (recorded, never fail): preferred width = native
   width at 96 dpi; gap-after defaults per role (heading 14 pt, body
   8 pt, figure 10 pt, callout 10 pt).
5. Infeasibility MUST surface as a structured `LCC-CST-001` error with
   the violated bounds — never a silent best-effort layout.
6. The plan carries a `ConstraintReport` (`solver`, `hard_ok`,
   `violations`, `n_variables`).

## 6. Image contract (image-aware)

1. Per image the plan records: native px, aspect, focal point
   (normalized 0–1), quiet zones (px, L/T/R/B), palette (≤5 hex,
   frequency-ordered), dominant text color, WCAG contrast ratio,
   requested pt size, crop policy, `upscale_required`, saliency peak
   ratio — **R-LCC-6.1**.
2. **No silent upscales:** `upscale_required = true` iff requested pixels
   (pt × 96/72) exceed native pixels; controls assert both directions —
   **R-LCC-6.3**.
3. `crop_policy`: `fit-width` (default), `fit-box` (both bounds),
   `cover-focal` (fill box, crop away from focal point).
4. Determinism: `cv2.setRNGSeed(42)` before every kmeans; fixed
   criteria/attempts; identical image bytes → identical analysis bytes —
   **R-LCC-4.4 / R-LCC-10.2**.

## 7. Image analysis techniques (verified methods only)

1. **Spectral-residual saliency** (Hou & Zhang 2007): gray → 64×64 →
   log spectrum → 3×3 box residual → IFFT energy → Gaussian blur;
   `peak_ratio = max/mean`. Controls: synthetic blob `peak_ratio ≥ 5.0`
   (**R-LCC-7.1**), uniform image `< 3.0` (**R-LCC-7.2**). The plan
   records the peak ratio; focal = `0.7·saliency_peak + 0.3·corner_centroid`
   when `peak_ratio ≥ 5.0`, else corner centroid (or center).
2. **Quiet zones:** border bands of gradient activity ≤ 10 % of peak
   activity (**R-LCC-7.3**); framed-content probe MUST report margins ≥
   10 % of the respective dimension.
3. **Corners:** `cv2.goodFeaturesToTrack` (deterministic) — focal
   tiebreak only.
4. **Palette:** `cv2.kmeans`, K=5, seed 42, 3 attempts, 20 iterations.
5. **Contrast:** WCAG 2.1 relative-luminance formula; the recorded text
   color MUST achieve `contrast ≥ 4.5` against the page background
   (black-on-white / white-on-dominant, pick the higher) —
   **R-LCC-7.5**.
6. Face detection, seam carving, colorthief, `cv2.saliency` module: NOT
   used (ADR-0005 §5 — module absent from this OpenCV build; others
   deferred/rejected).
7. **Calibration fixture (anti-drift):** the saliency/quiet-zone
   calibration is committed under `tests/baselines/lcc_calibration/`
   (synthetic images + expected peaks/quiet zones + tolerances +
   reason). The gate MUST fail if measured values drift from the
   manifest beyond tolerance, or if the manifest's calibration
   constants disagree with this module's constants —
   **R-LCC-7.6**.

## 8. Visual verification (in the loop)

1. `visual_regression.py` (`compare_page_images`) MUST be wired as a
   test: a committed deterministic probe baseline
   (`tests/baselines/lcc_probe_v1.png`) compared against a fresh render
   at 150 dpi with the existing thresholds (SSIM ≥ 0.995 / blurred ≥
   0.999 / tile gates / pixel fraction ≤ 0.005 / pHash evidence-only) —
   **R-LCC-11.1**. Thresholds are resolution-independent **ratios**;
   page-size generalization (A4, 200×300, 400×600 at fixed 150 dpi) MUST
   be tested; cross-dpi threshold behaviour is a recorded non-claim
   (§11) — **R-LCC-8.5**.
1b. **Baseline provenance (anti-silent-regeneration):**
   `tests/baselines/lcc_probe_v1.json` MUST record: probe-source
   (`lcc_probe_v1.typ`) SHA-256, baseline-image SHA-256, engine/LCC
   versions, all calibration constants, and a non-empty `reason`. The
   gate recomputes both hashes and compares constants to the module; any
   mismatch — or a baseline update without a `reason` — fails closed
   (`LCC-SCH-001`) — **R-LCC-11.3**.
2. Same-machine determinism: two renders of the probe MUST be
   byte-identical (EPOCH_ZERO timestamps, FA fonts) — **R-LCC-10.3**.
   Determinism claims are pinned to declared dependency versions —
   **R-LCC-10.4**: `kiwisolver` declared as a direct dependency
   (`>=1.5,<1.6`), `numpy` floored to `>=2.4,<3`, `cv2` as declared
   (`>=4.10,<5`); tested builds (cv2 4.14.0, numpy 2.4.6, kiwisolver
   1.5.1) are recorded in ADR-0005 §9. Cross-environment byte
   equivalence is a non-claim (§11).
3. Verification issues that MUST stop delivery: margin overflow,
   word overlap, page-budget excess, font-inventory mismatch, missing
   alt text on figures (structure channel), schema drift, determinism
   mismatch, visual-regression verdict `fail` — each with its §10 code.
   Overflow uses a 4 pt tolerance around margins to absorb line-metric
   (ascender/descender) padding of pymupdf word boxes; deliberate control
   overflows are ≥ 15 pt outside.
4. False-positive posture: overflow uses **word-level** ink boxes (line
   boxes of headings may overhang the margin by leading while ink stays
   inside); overlap uses word-level bbox IoU > 0.25 with a bbox
   intersection prefilter (normal flow never overlaps words); controls
   prove detection on synthetic overlap and silence on a clean render.
5. **Scope boundary with `vision_critic` (R-LCC-8.6):** LCC's word-IoU
   detector covers **text-word** overlap only. Figure/drawing ink
   collisions (standalone figure rect over body words) are owned by
   `vision_critic.audit_ink_collisions` (Tier-1) — LCC MUST NOT
   duplicate that check, and a control MUST prove the boundary is not a
   hole: a figure-collision case is caught by `vision_critic` while LCC
   word-IoU stays silent (and vice versa for word overlap).
6. **Widow/orphan costs guard (R-LCC-8.7):** LCC does not implement or
   directly assert `text.costs` behaviour (non-claim, §11); it MUST NOT
   regress the policy — `master.typ` still sets
   `costs: (hyphenation: 100%, widow: 100%, orphan: 100%, runt: 100%)`
   (grep guard control).

## 9. What landed where (dual channel)

1. **Positions channel (authoritative for geometry):** pymupdf
   span/word/block extraction from the rendered PDF, coordinates in
   **points** on the page (pixels appear only when visual regression
   rasterizes at a fixed dpi) — **R-LCC-9.1**.
2. **Structure channel (authoritative for intent):** `typst.query` /
   `typst.eval` on the source — heading/figure selectors, `metadata` +
   `locate` page/x/y probes, `alt` fields — **R-LCC-9.2/9.3**.
3. Both channels MUST be exercised by controls; neither is assumed
   correct from documentation alone.
4. **Reconciliation policy (disagreement is a defect, never a silent
   pass) — R-LCC-9.4:**
   - Each channel gates its own domain and **both MUST pass** for a
     PASS verdict (`verify_render` = union of all issues; empty = pass).
   - **Precedence on shared facts:** the structure channel
     (`typst.query`) is authoritative for *declared intent* (which
     image elements/figures/alt exist in the source); the positions
     channel (pymupdf) is authoritative for *landed geometry* (what is
     actually in the PDF, in points). Neither overrides the other —
     equality is required where both observe the same fact.
   - **Shared fact v1:** image-element count — distinct `image`
     sources in the structure channel vs distinct raster images in the
     positions channel. A mismatch emits **`LCC-REC-001`** with both
     values in the detail (structured disagreement record).
   - Word-level overlap and margin overflow are positions-only (the
     structure channel has no geometry); figure-level ink collisions
     are `vision_critic`-only (§8.5) — LCC does not duplicate them.
   - Scope: repeated-image-on-multiple-pages layouts are outside LCC v1
     (known limitation of the count comparison; §11 non-claim).

## 10. Failure taxonomy (fail-closed)

Every code is defined here; the module's `FAILURE_CODES` MUST equal this
set (tested), and any code not defined here MUST NOT be emitted.

| Code | Class | Meaning |
| --- | --- | --- |
| `LCC-CLS-001` | classification | unknown IR node type / unmappable role |
| `LCC-MSR-001` | measurement | Typst measure/query probe failed or returned non-finite |
| `LCC-CST-001` | constraint | solver infeasible / bound violated (§5.3) |
| `LCC-OVF-001` | verification | content outside page margins (points) |
| `LCC-OVL-001` | verification | distinct text blocks overlap (IoU > 0.25) |
| `LCC-FNT-001` | font | family_hint ∉ FA manifest, or rendered font ∉ FA inventory |
| `LCC-IMG-001` | image | image analysis failed / non-finite saliency / unreadable bytes |
| `LCC-DET-001` | determinism | plan or render bytes differ across identical runs |
| `LCC-ACC-001` | accessibility | figure missing alt text (structure channel) |
| `LCC-SCH-001` | schema | plan ≠ checked-in schema (drift) / plan fails validation |
| `LCC-BGT-001` | budget | page count exceeds plan page budget |
| `LCC-REC-001` | reconciliation | the two what-landed-where channels disagree on a shared fact (§9.4) — structured defect, fail closed |
| `LCC-ENG-001` | energy | layout-energy evaluation failed: empty/non-finite/degenerate boxes (§14) |
| `LCC-PRN-001` | print | external PDF/X conversion unavailable or failed: Ghostscript absent/non-zero exit/no PDF output (§15.6) |

## 11. Non-claims

No aesthetic-quality guarantee · no PDF/UA-1 certification · no
saliency-equals-human-attention claim (computational proxy only) · no
gradient global optimization · no cross-document learning · no
multi-column v1 · Pang et al. web results not claimed for print ·
seam carving out of scope · no claim of pixel coordinates from Typst
measure (points) · hint values are never quality claims ·
**cross-environment byte-reproducibility of plans/renders is NOT
verified** (kmeans/FFT/kiwisolver behaviour pinned only to the tested
builds — cv2 4.14.0, numpy ≥ 2.4, kiwisolver 1.5.1; the calibration
fixture detects drift in-environment) · **`text.costs` (widow/orphan)
effect is verified by the existing convergence audits, not by LCC
directly; LCC only guards that `master.typ` still sets the costs policy
(grep control) and does not regress it** · cross-dpi (non-150)
visual-regression threshold behaviour untested · repeated-image-on-
multiple-pages reconciliation out of scope · the full `vision_critic`
Tier-1/Tier-2 suite is not re-verified by LCC (only the figure-collision
boundary control) · no CI cross-version matrix (deliberate: single
pinned env; trigger = first reported cross-env plan-byte divergence) ·
**multi-column/float evidence (ADR-0007 P1/P2):** Typst's flow
layouter rewrite (PR #5017) merged 2024-09-25 so multi-column floats
exist in Typst, LCC still solves `columns=1` only and fails closed;
`columns(balanced: true)` is NOT available on the pinned 0.15.2
(`unexpected argument: balanced`; #8652 open); #6948 is closed as a
duplicate while its overlap example remains, #6325 (content in
`place` cut off at the page bottom) is open — these are the citations,
**not** #1879 (fixed in 2023, must never be cited) · **seenread-style
glyph-outline proof REJECTED with evidence (ADR-0007 P4):** seenread
0.1.1 is AGPL-3.0-or-later OR commercial and produced 7 DIFFERENT
verdicts on a clean FA-font Typst PDF (Latin segmentation + Telugu
U+FFFD reconstruction) — reopen trigger: permissive license AND <1%
false-DIFFERENT on the FA corpus AND Telugu reconstruction without
U+FFFD · gridlock 0.4.0 is incompatible with the pinned 0.15.2
(`lock()` length/string comparison failure — ADR-0007 P3); baseline
grid trigger = a gridlock release passing a vendored 0.15 probe OR a
native LCC baseline-grid clause · image-semantics trigger = an
offline, version+license+SHA-256-pinned subject detector plus
`text_safe_area`/`text_surface_policy` clauses · PDF/UA-1 trigger =
the R-FA-8.2 canary `pdf_ua1_probe_failure_reason` succeeding (the
corpus gaining an equation-alt channel) · energy scores are
deterministic structural proxies, never human-aesthetics claims ·
**feature-parity non-claims (A3, ADR-0008):** no native PDF/X or ICC
in Typst (#3143) — the external Ghostscript `-dPDFX` path has PDF/X-3
semantics only, is demonstrated in CI, and full PDF/X conformance is
NOT validated (no free PDF/X validator in the stack) · PDF/UA-2 is
planned upstream (0.15) — a-2u/a-2b plus the tagged tree and `/Alt`
remain the claimed accessibility surface; PDF/UA-1 stays deferred (R-FA-
8.2 trigger) · reading order = IR/structure-channel order (§9), no
page-diff-aware reordering claim · the template emits no TOC/
footnotes/bibliography today (R-LCC-15.1 verifies primitives only;
wiring trigger in ADR-0008 §4.2); no index, no recto/verso, no
section-aware running heads (hydra trigger, §1) · `tablex` not adopted
(native header repeat/spans verified — reopen on a demonstrated native
control gap) · markly rejected (cetz 0.3.3 LGPL-3.0 chain) — the
sheetwise fixture claims no print-shop conformance · column balancing
cites #8652 open + PR #8207 unmerged (never #1879) · learned energy
weights and global pagination are deferred with named triggers
(ADR-0008 §4.2) · `sys.inputs` determinism is claimed only for
identical pinned inputs (R-LCC-15.4).

## 12. Clause → control map

| Clause | Controls |
| --- | --- |
| R-LCC-1.1 / R-LCC-1.2 / R-LCC-1.3 | `test_role_classification_map`, `test_unknown_role_fails_closed`, `test_family_hint_must_match_manifest` |
| R-LCC-1.4 | `test_measure_probe_is_truth_for_heights`, `test_measure_probe_failure_is_msr` |
| R-LCC-2.1 / R-LCC-2.4 | `test_plan_schema_roundtrip_and_drift`, `test_columns_v1_restricted` |
| R-LCC-3.1 / R-LCC-3.2 | `test_schema_drift`, `test_example_plan_validates` |
| R-LCC-3.5 | `test_default_path_byte_identity`, `test_optin_absent_layout_state_byte_identical`, `test_optin_consumes_plan` |
| R-LCC-4.4 | `test_palette_deterministic` |
| R-LCC-4.5 | `test_available_space_matches_layout_probe`, `test_no_1fr_in_measure_probes` |
| R-LCC-5.3 / R-LCC-5.4 | `test_infeasible_image_box_fails_closed`, `test_solver_bounds` |
| R-LCC-6.1 / R-LCC-6.3 | `test_image_analysis_contract_fields`, `test_no_silent_upscale_both_directions`, `test_missing_image_fails_closed` |
| R-LCC-7.1 / R-LCC-7.2 / R-LCC-7.3 / R-LCC-7.5 | `test_saliency_positive_control`, `test_saliency_negative_control`, `test_quiet_zone_framed_control`, `test_wcag_contrast_recorded` |
| R-LCC-7.6 | `test_calibration_fixture_no_drift` |
| R-LCC-8.1 / R-LCC-8.2 / R-LCC-8.4 | `test_overflow_negative_control`, `test_overlap_negative_control`, `test_page_budget_negative_control`, `test_positions_channel_pymupdf` |
| R-LCC-8.5 | `test_page_size_generalization` |
| R-LCC-8.6 | `test_figure_collision_boundary_vision_critic` |
| R-LCC-8.7 | `test_master_typ_costs_policy_untouched` |
| R-LCC-9.1 / R-LCC-9.2 / R-LCC-9.3 | `test_positions_channel_pymupdf`, `test_structure_channel_query`, `test_alt_text_missing_fails_closed`, `test_typst_query_signature_regression` |
| R-LCC-9.4 | `test_reconcile_disagreement_unit`, `test_reconcile_disagreement_integration` |
| R-LCC-10.1 / R-LCC-10.2 / R-LCC-10.3 | `test_plan_reproducible_bytes`, `test_palette_deterministic`, `test_render_deterministic_bytes` |
| R-LCC-10.4 | `test_dependency_pins_declared` |
| R-LCC-11.1 / R-LCC-11.3 | `test_visual_baseline_passes`, `test_visual_baseline_detects_change`, `test_baseline_provenance_gate`, `test_baseline_provenance_tamper_fails` |
| R-LCC-12.1 / R-LCC-12.2 | `test_failure_code_set_matches_contract`, `test_cli_check_passes`, `test_cli_schema_out` |
| R-LCC-13.1 | `test_clause_control_matrix` |
| R-LCC-14.1 / R-LCC-14.2 / R-LCC-14.3 / R-LCC-14.4 | `test_layout_energy_ranks_aligned_over_shuffled`, `test_layout_energy_detects_overlap_and_real_probe_is_clean`, `test_layout_energy_fail_closed_on_degenerate_input`, `test_layout_energy_deterministic_with_stable_tiebreak`, `test_layout_energy_never_in_plan_bytes` |
| R-LCC-15.1 | `test_assembly_primitives_render_on_pin` |
| R-LCC-15.2 | `test_table_header_repeats_across_pages` |
| R-LCC-15.3 | `test_table_colspan_rowspan_render` |
| R-LCC-15.4 | `test_sys_inputs_output_is_deterministic`, `test_record_iteration_renders_all_records` |
| R-LCC-15.5 | `test_sheetwise_imposition_fixture`, `test_sheetwise_invalid_job_fails_closed` |
| R-LCC-15.6 | `test_pdfx_command_construction`, `test_pdfx_convert_fails_closed_without_gs` |
| R-LCC-15.7 | `test_hard_limit_register_and_matrix_citations` |

## 13. Versioning and amendments

Fail-closed: any contract change bumps the version. Plans carry
`lcc_version`; a plan whose `lcc_version` ≠ the module's `LCC_VERSION`
MUST fail closed (`LCC-SCH-001`). No compatibility layers in v1.

**Amendment registry.** Semantic changes (plan schema fields, solver
bounds/thresholds, failure-code meaning) MUST bump the version AND the
file names (`layout-composition-<ver>.{md,schema.json}`). Non-semantic
hardening amendments that add only verification clauses, controls,
reconciliation policy, provenance gates, and non-claims — with the plan
schema, solver bounds, thresholds, and existing failure-code semantics
unchanged — are recorded here with an id instead of a file rename:

- **A1 (2026-12-17, adversarial-hardening closure):** adds
  `LCC-REC-001` (reconciliation, §9.4), clauses R-LCC-3.5, 4.5, 7.6,
  8.5, 8.6, 8.7, 9.4, 10.4, 11.3, the baseline-provenance gate,
  cross-environment non-claims, and the process record in ADR-0005 §9.
  Plan schema semantics, solver bounds, analysis thresholds, and the
  meaning of the original eleven codes are unchanged; `LCC_VERSION`
  remains `1.0.0`.

- **A2 (2026-12-17, awareness-completeness closure, ADR-0007):** adds
  `LCC-ENG-001` (§14), clauses R-LCC-14.1–14.4 (layout energy: scorer,
  fail-closed evaluation, deterministic ranking, plan purity), and the
  corrected multi-column/seenread/gridlock/UA-1/subject-detector
  non-claim evidence in §11. The energy report is computed on demand
  from caller-supplied boxes and is **never** stored in plan bytes; the
  plan schema, solver bounds, existing analysis thresholds, and the
  meaning of the original twelve codes are unchanged; `LCC_VERSION`
  remains `1.0.0`.

- **A3 (2026-12-14, feature-completeness gate, ADR-0008):** adds
  `LCC-PRN-001` (external print preflight, §15.6), clauses
  R-LCC-15.1–15.7 (assembly/table/variable-data/print/fixture/register
  verification), and the feature-parity non-claims in §11. The plan
  schema, solver bounds, analysis thresholds, and the meaning of the
  original thirteen codes are unchanged; `LCC_VERSION` remains `1.0.0`.


## 14. Layout energy (objective function) — Amendment A2

Deterministic structural scoring over axis-aligned block boxes, after
O'Donovan et al. (alignment/balance/white space), LayoutDM (overlap),
and CAL-RAG (normalised overlap). It is a **quality report and ranking
device**, not a solver constraint and not an aesthetic claim.

1. **Scorer (R-LCC-14.1).** `layout_energy(boxes, *, page_width_pt,
   page_height_pt)` MUST compute all four terms, lower-is-better:
   - `alignment_energy` ∈ [0, 1] — fraction of unordered box pairs that
     share NONE of the six coordinates (xL/xC/xR, yT/yC/yB) within
     0.5 pt; `n < 2` → 0.0;
   - `overlap_ratio` ≥ 0 — sum of pairwise intersection areas divided
     by the sum of box areas (CAL-RAG normalisation);
   - `spacing_energy` ∈ [0, 1] — variance of consecutive vertical gaps
     (boxes sorted by top edge) divided by `page_height_pt²`, clamped;
     `n < 2` → 0.0;
   - `balance_energy` ∈ [0, 1] — area-weighted centre-of-mass x
     deviation from the page centre, divided by `page_width_pt / 2`,
     clamped;
   - `total` = 0.35·alignment + 0.30·overlap + 0.20·spacing +
     0.15·balance. The weights are recorded constants (never learned).
   Recorded floats MUST be rounded to 6 decimals.
2. **Fail-closed evaluation (R-LCC-14.2).** Empty input, non-finite
   coordinates, non-positive width/height, or a page with non-positive
   dimensions MUST raise `LccError(LCC-ENG-001)`. Overlap is REPORTED
   (`overlap_ratio`), never raised here; controls MUST show detection
   on synthetic overlapping boxes (0.125 measured) and a near-clean
   value on the committed rendered probe (< 0.05 measured, 0.0324).
3. **Ranking (R-LCC-14.3).** `rank_layout_candidates(candidates, …)`
   MUST order candidate ids by `(round(total, 9), id ascending)` — a
   total order with an ASCII tie-break; identical inputs MUST produce
   identical orders.
4. **Plan purity (R-LCC-14.4).** The energy report MUST be computed
   on demand from caller-supplied boxes and MUST NOT be added to plan
   bytes, the plan schema, or `plan_to_layout_state` output — §3, §10
   (original twelve codes), and R-LCC-10.1 byte-reproducibility are
   unchanged by this section (amendment A2).

## 15. Print production and feature parity — Amendment A3

Free-stack feature-completeness surface per ADR-0008. Every clause is
additive verification: no plan-schema, solver-bound, threshold, or
existing failure-code meaning changes (amendment A3, §13).

1. **Assembly primitives (R-LCC-15.1).** A fixture MUST compile
   `outline`, `ref`, `footnote`, `bibliography`/`cite` on the pinned
   Typst (0.15.2) offline and assert the extracted text (TOC entry,
   resolved reference, footnote marker, cited work). The template does
   NOT emit these today (unwired = deferred; trigger named in ADR-0008
   §4.2) — this clause claims primitive availability only. Index and
   recto/verso are out of scope (triggers in ADR-0008 §4.2).
2. **Table header repeat (R-LCC-15.2).** A multi-page fixture using
   native `table.header` MUST place the header row on page ≥ 2 (text
   extraction asserted) on the pin.
3. **Table spans (R-LCC-15.3).** A fixture with `colspan`/`rowspan`
   MUST compile and expose all spanned cell text. `tablex` is NOT
   adopted (reopen = demonstrated native control gap).
4. **Variable data (R-LCC-15.4).** The `sys.inputs` JSON channel MUST
   be deterministic: identical inputs → identical PDF bytes
   (timestamp-pinned compile), a changed `doc_title` input → different
   bytes; record iteration MUST render every record (all N present, an
   N+1th record absent as the negative control). No runtime file IO
   beyond `sys.inputs`/manifest is claimed.
5. **Print marks/imposition fixture (R-LCC-15.5).** sheetwise 0.1.0
   (MIT, compiler 0.14.0, self-contained) MUST be vendored under
   `tests/fixtures/typst_packages/` with its LICENSE recorded and MUST
   compile an imposition fixture on the pin; an invalid job MUST fail
   closed (Typst panic → compile error). markly is REJECTED (cetz 0.3.3
   LGPL-3.0 chain, ADR-0005/0008); no print-shop conformance is
   claimed.
6. **External PDF/X path (R-LCC-15.6).** `pdfx_command()` MUST be a
   pure argv builder (`-sDEVICE=pdfwrite -dPDFX=true` plus optional
   `-sDefaultRGBProfile`/`-sDefaultCMYKProfile`); `convert_pdfx()` MUST
   fail closed with `LCC-PRN-001` when Ghostscript is absent, the
   conversion exits non-zero, or no PDF output is produced (no silent
   fallback). The CI gate MUST demonstrate the external path on a
   Typst-produced PDF/A-2b output. Non-claims: no native PDF/X or ICC
   in Typst (#3143), PDF/X-3 semantics only, full PDF/X conformance NOT
   validated, local conversion with gs absent NOT claimed.
7. **Hard-limit register (R-LCC-15.7).** The ADR-0008 feature matrix
   (`docs/zero-budget-feature-matrix.md`) register MUST cite every hard
   limit (#3143, #8652/#8207, #6948, #6325, PDF/UA-2 planned,
   cetz/markly rejection, gs-absent) with a free workaround or explicit
   non-claim, and MUST name a trigger for every deferred item; the
   control asserts those citations and triggers are present.
