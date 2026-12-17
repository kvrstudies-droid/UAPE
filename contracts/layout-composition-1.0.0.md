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

## 8. Visual verification (in the loop)

1. `visual_regression.py` (`compare_page`) MUST be wired as a test: a
   committed deterministic probe baseline (`tests/baselines/lcc_probe_v1.png`)
   compared against a fresh render at 150 dpi with the existing
   thresholds (SSIM ≥ 0.995 / blurred ≥ 0.999 / tile gates / pixel
   fraction ≤ 0.005 / pHash evidence-only) — **R-LCC-11.1**.
2. Same-machine determinism: two renders of the probe MUST be
   byte-identical (EPOCH_ZERO timestamps, FA fonts) — **R-LCC-10.3**.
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

## 11. Non-claims

No aesthetic-quality guarantee · no PDF/UA-1 certification · no
saliency-equals-human-attention claim (computational proxy only) · no
gradient global optimization · no cross-document learning · no
multi-column v1 · Pang et al. web results not claimed for print ·
seam carving out of scope · no claim of pixel coordinates from Typst
measure (points) · hint values are never quality claims.

## 12. Clause → control map

| Clause | Controls |
| --- | --- |
| R-LCC-1.1 / R-LCC-1.2 / R-LCC-1.3 | `test_role_classification_map`, `test_unknown_role_fails_closed`, `test_family_hint_must_match_manifest` |
| R-LCC-1.4 | `test_measure_probe_is_truth_for_heights`, `test_measure_probe_failure_is_msr` |
| R-LCC-2.1 / R-LCC-2.4 | `test_plan_schema_roundtrip_and_drift`, `test_columns_v1_restricted` |
| R-LCC-3.1 / R-LCC-3.2 | `test_schema_drift`, `test_example_plan_validates` |
| R-LCC-4.4 | `test_palette_deterministic` |
| R-LCC-5.3 / R-LCC-5.4 | `test_infeasible_image_box_fails_closed`, `test_solver_bounds` |
| R-LCC-6.1 / R-LCC-6.3 | `test_image_analysis_contract_fields`, `test_no_silent_upscale_both_directions`, `test_missing_image_fails_closed` |
| R-LCC-7.1 / R-LCC-7.2 / R-LCC-7.3 / R-LCC-7.5 | `test_saliency_positive_control`, `test_saliency_negative_control`, `test_quiet_zone_framed_control`, `test_wcag_contrast_recorded` |
| R-LCC-8.1 / R-LCC-8.2 / R-LCC-8.4 | `test_overflow_negative_control`, `test_overlap_negative_control`, `test_page_budget_negative_control`, `test_positions_channel_pymupdf` |
| R-LCC-9.1 / R-LCC-9.2 / R-LCC-9.3 | `test_positions_channel_pymupdf`, `test_structure_channel_query`, `test_alt_text_missing_fails_closed` |
| R-LCC-10.1 / R-LCC-10.2 / R-LCC-10.3 | `test_plan_reproducible_bytes`, `test_palette_deterministic`, `test_render_deterministic_bytes` |
| R-LCC-11.1 / R-LCC-11.2 | `test_visual_baseline_passes`, `test_visual_baseline_detects_change` |
| R-LCC-12.1 / R-LCC-12.2 | `test_failure_code_set_matches_contract`, `test_cli_check_passes`, `test_cli_schema_out` |
| R-LCC-13.1 | `test_clause_control_matrix` |

## 13. Versioning

Fail-closed: any contract change bumps the version. Plans carry
`lcc_version`; a plan whose `lcc_version` ≠ the module's `LCC_VERSION`
MUST fail closed (`LCC-SCH-001`). No compatibility layers in v1.
