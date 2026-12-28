# ADE-1.0.0 Verification & Rollout Evidence Bundle (2026-12-28)

- **Authority:** `docs/adr-0016-automatic-design-engine.md` (ADR-0016) · `contracts/design-engine-1.0.0.md` · `contracts/design-engine-1.0.0.schema.json`
- **Plan:** `docs/superpowers/plans/2026-12-27-automatic-design-engine-plan.md`
- **Tracking:** Issue #78 · Issue #82

## 1. Phase-by-Phase Delivery & Evidence Trail

| Phase | Scope | PR / Commit | Verification Evidence |
|---|---|---|---|
| Phase 1 | ADR-0016 + `design-engine-1.0.0.{md,schema.json}` + plan | PR #77 (`4831288`) | `jsonschema` Draft 2020-12 `20/20`, `6/6` CI green |
| Phase 2 | Typed IR (`schema.py`), `design_engine.py`, `markdown_parser.py` `ade_typed` opt-in | PR #77 (`4831288`), PR #80 (`8de0ebb`) | `8/8` Phase 2 controls + R2 golden-baseline `MANIFEST.sha256` `4/4` + `6/6` CI green |
| Phase 3 | `design_engine_tokens.py`, `design_engine_geometry.py`, `link_extraction.py` (`INV-024`), `docs/ade-operator-guide.md` | PR #81 (`e71a193`), PR #83 (`013dd70`), PR #84 (`7864c11`), PR #85 (`16b96a7`), PR #86 (`8c97845`) | Modular `0.25pt` scale, Telugu `1.15`, Gestalt proximity, proportional table widths, `PageGeometry` 6 presets, digital `4.5:1` WCAG negative control, `plan_reproducible_bytes`, `6/6` CI green |
| Phase 4 | `master.typ` opt-in consumption (`has-ade`, adaptive `1/2/4-up` MCQ, `a5` `16mm` margins, `>= 110pt` contour guard, `digital` gradient vs `print` solid `PromotionNode`) | PR #87 (`d0df688`) | Default-path `a4`+`mobile` byte-identity, live Typst `a-2u` render + `<probe>` + adaptive MCQ check, `6/6` CI green (`52197155009` / `52197162009`) |
| Phase 5 | `audit_ade_dual_channel` (`typst.query` + `pymupdf` + `PageGeometry`), `veraPDF 2u` probe, `.github/workflows/ci.yml` ADE-1.0.0 gate, evidence bundle | This PR | Dual-channel positive/negative controls + CI `Automatic design engine gate (ADE-1.0.0)` |

## 2. Studio Surface Follow-Up (Deferred Behind Operator Gate)

- Studio Page Setup token-set selector remains behind the operator acceptance gate (`INV-024` / `state == "accepted"`), consuming `build_design_plan(..., token_set=...)` with zero changes to default renders when unset.

## 3. Rollout & Rollback Plan

- **Rollout:** ADE is strictly opt-in (`ade_typed=False` default in `markdown_parser.py`; `has-ade == false` default in `master.typ`). Pre-ADE renders remain byte-identical (`R-ADE-DEF-001`, verified by `test_golden_baseline_default_path.py` and `test_phase4_default_path_byte_identity_a4_and_mobile`).
- **Rollback (high reversibility by construction):** Revert the ADE gate in `.github/workflows/ci.yml`, revert opt-in `has-ade` blocks in `master.typ`, and remove `src/uape_layout/design_engine*.py` + `contracts/design-engine-1.0.0.*` — no existing CWC/FA/LCC/VCC/CE contracts or default paths are altered.
