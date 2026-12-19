# Skill: Layout Composition (LCC-1.0.0)

Reusable method for composing, rendering, measuring, and verifying
layouts in UAPE under the layout-composition contract.

## When to use

- Composing a machine-readable layout plan from IR content (roles,
  figures, page budget) and applying it through `layout_state`.
- Verifying what actually landed (positions + structure channels,
  visual regression) before delivery.
- Any question of "where will this fit / did it fit / is it verifiable".

## Authority order

1. `contracts/layout-composition-1.0.0.md` — the normative contract.
2. `docs/adr-0005-layout-composition.md` — why this architecture
   (Option B), what was rejected and with what trigger.
3. Official Typst docs for Typst behaviour; this repo's probes for
   pinned-version facts.

## Method

1. **Gate first.** Read ADR-0005; never implement before the decision
   record exists. Re-verify capabilities before adopting anything new
   (the Phase-1 table in ADR-0005 §3 is the pattern: probe, record
   evidence, then decide).
2. **Classify (text-aware).** IR node → LCC role (contract §2.1);
   unknown types fail closed with `LCC-CLS-001`.
3. **Resolve fonts (font-aware).** `family_hint` from the FA manifest
   only; anything else fails closed with `LCC-FNT-001`.
4. **Analyze images (image-aware).** Spectral-residual saliency (peak
   ratio ≥ 5 active), quiet zones (10 % activity bands), corners,
   kmeans palette (seed 42), WCAG ≥ 4.5, `upscale_required` from native
   px. Failure → `LCC-IMG-001`.
5. **Solve bounded.** kiwisolver for image boxes (REQUIRED bounds,
   WEAK preferences via edit variables); sequential placement in IR
   order; operation bounds vars ≤ 4m+2n, rows ≤ 8m+6n; infeasible →
   `LCC-CST-001` (never a silent best effort).
6. **Emit the plan.** JSON Schema 2020-12, byte-reproducible (no
   wall-clock), provenance hashes (manifest/IR/images/engine).
7. **Render + measure (Typst = truth).** `measure`/`layout` probes via
   `typst.query`; Python `*_hint` values never decide anything.
8. **Verify both channels.** pymupdf word boxes (margins ±4 pt, word
   IoU > 0.25, page budget, font inventory) + `typst.query` structure
   (figure alt, counts). Non-empty issues = fail closed.
9. **Visual regression in the loop.** Compare against
   `tests/baselines/lcc_probe_v1.png` (150 dpi, existing SSIM/pHash
   thresholds); same-machine renders must be byte-identical.
10. **Prove it.** One control per clause (contract §12), full suite
    green (baseline 224 + 1 + LCC controls), CI gate step green.

## Entry point (opt-in, R-LCC-3.5)

```python
plan = build_plan(manifest, font_manifest, image_paths)      # compose
state = plan_to_layout_state(plan)                           # lcc_plan + overrides
out = renderer.render(stage3, layout_state=state)            # consume
issues = verify_render(out.pdf_bytes, source_bytes, plan)    # both channels + reconciliation
```

Without the opt-in (`layout_state=None`/`{}`) the render is **byte-identical
to the pre-LCC default path** (SHA-256 pinned in
`tests/baselines/lcc_probe_v1.json`). With it, `sys_inputs.layout_state`
carries `lcc_plan` (provenance) and derived `overrides`/`block_order` that
`master.typ` already honours. Not a front-matter key — the CWC envelope
stays closed (authoring kit §F).

## Reconciliation (R-LCC-9.4)

Both channels gate independently and **both must pass** (union of issues =
PASS iff empty). On shared facts: query = declared intent, pymupdf = landed
geometry; equality required; disagreement → `LCC-REC-001` with both values
(structured defect, never a silent pass). Word overlap/OVF = positions
channel only; figure-ink collisions = `vision_critic` only (§8.5 boundary
control).

## Failure codes (exactly these 14)

`LCC-CLS-001` classification · `LCC-MSR-001` measurement ·
`LCC-CST-001` constraint · `LCC-OVF-001` overflow · `LCC-OVL-001`
overlap · `LCC-FNT-001` font · `LCC-IMG-001` image · `LCC-DET-001`
determinism · `LCC-ACC-001` accessibility · `LCC-SCH-001` schema ·
`LCC-BGT-001` page budget · `LCC-REC-001` cross-channel disagreement · `LCC-ENG-001` layout-energy evaluation (§14, amendment A2) ·
`LCC-PRN-001` external PDF/X conversion unavailable/failed (§15.6, amendment A3).

## Baseline & calibration provenance (R-LCC-11.3 / R-LCC-7.6)

`tests/baselines/lcc_probe_v1.{typ,png,json}` — probe source, image,
calibration constants, engine versions, and a mandatory `reason`, all
hash-checked by `python -m uape_layout.layout_composition check`.
`tests/baselines/lcc_calibration/` re-measures the saliency substitute
(blob-TL ≈ 11.1, blob-BR ≈ 23.6, uniform ≈ 1.0, framed quiet zones ≈
margins) within recorded tolerances. Silent regeneration fails the gate.

## Triggers (deferred, not rejected)

- CP-SAT (`ortools`): disjunctive cross-page float constraints appear.
- `hydra`: section-aware running headers required by content.
- `gridlock`: cross-block baseline-grid requirement in scope.
- face detection: portrait-dominant figure class appears.
- seam carving: retargeting requirement (preprocessing only, never
  layout composition).
- multi-column solving: a multi-column template is adopted (v1 is
  `columns=1` fail-closed).
- `cetz` stays rejected (LGPL-3.0 + no procedural-graphics requirement);
  `framefit` stays rejected (`measure`/`query` equivalent verified).

## Anti-patterns (each has a control)

- Python-side "measurements" treated as truth (hints only).
- System-font or default-template fallback (FA gate owns this).
- Wall-clock in plan bytes (byte-reproducibility control).
- One-shot render without verification (verify_render is mandatory).
- Adding a Universe package without version+license+maintenance evidence.
- Claiming pixel coordinates from Typst `measure` (points; pixels only
  at rasterization).
