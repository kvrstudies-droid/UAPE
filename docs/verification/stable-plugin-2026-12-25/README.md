# Stable plugin renderers — 2026-12-25 round

**Scope:** the three admitted stable-plugin renderers in
`renderer-registry.json` — `schemdraw-circuit`, `rdkit-depict`, `ortools`.
**Status:** fresh testing + sustainability recorded; no 2026-12-19 promotions
were re-issued or changed (all three remain `admitted`, channel
`stable-plugin`).
**Governance:** `.agents-proposed` — docs + harness-adjacent change only; no
registry promotions re-decided; no 2026-12-19 admission reports were
rewritten.

## Why this record exists

The core renderers (Fletcher / Vega-Lite / python-stem) were completed and now
carry a sustainability record (`docs/verification/sustainability-core-renderers-2026-12-25/`),
but the **stable-plugin channel had no such record** — no sustainability
statement, no fresh evidence since the 2026-12-19 admission reports. This file
is that record, plus the fresh testing pass from this round.

## Testing (fresh, 2026-12-25)

Admission harness re-run — `PYTHONPATH=src python scripts/admission_harness.py --only schemdraw-circuit rdkit-depict ortools --no-report --out docs/verification/stable-plugin-2026-12-25/admission-report.json`
(full output in that JSON):

| Renderer | domain | determinism | offline | fonts | asset-quality | security | failure-semantics | platform-matrix | resource-exhaustion | semantic-fallback | licensing | operator-finalization | re-import-determinism |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| schemdraw-circuit | 5351 bytes, 340.0pt | sha256 `4063cb97f45cef14` | PASS | PASS | PASS | PASS | PASS (bounded FigureSpecError) | linux-x86_64 only | PASS | blocks=['table'] | license='MIT', attribution shipped | PASS | PASS |
| rdkit-depict | 8749 bytes, 260.0pt | sha256 `d16d335a676b39c5` | PASS | PASS | PASS | PASS | PASS (bounded FigureRenderError) | linux-x86_64 only | PASS | blocks=['list'] | license='BSD-3-Clause', attribution shipped | PASS | PASS |
| ortools | 27632 bytes, 380.0pt | 10 runs, unique payloads=1 | PASS | PASS ('అంశం' shaped) | PASS | PASS | PASS (bounded FigureSpecError) | linux-x86_64 only | PASS | blocks=['paragraph','table'] | license='Apache-2.0', attribution shipped | PASS | PASS |

**Determinism is byte-identical to the 2026-12-19 admission records**
(schemdraw sha256 `4063cb97f45cef14`; rdkit sha256 `d16d335a676b39c5`; ortools
unique payloads=1, same solver fixture). `admission-report.json` was written
with `--no-report`, so the dated 2026-12-19 admission reports were **not**
rewritten (see below).

Focused tests (2026-12-25, `.venv`, studio env sourced):

- `tests/test_plugin_renderers.py` + `tests/test_sandbox_policy.py` + `tests/test_renderer_registry.py` + `tests/test_figure_ir.py` → **66 passed, 2 skipped**.
- The 2 skips are the two strict-mode-without-bwrap tests (`test_strict_mode_fails_closed_without_bwrap`, `test_strict_mode_still_fails_closed_without_bwrap`) — they skip when bwrap is present, and assert fail-closed behavior only where bwrap is absent.
- The ortools/layout path is covered by the layout-suite tests
  (`test_non_overlap_allows_nodes_to_share_a_rank`,
  `test_layout_keeps_boxes_apart_and_every_edge_visible[sizes0..2]`,
  `test_layout_edge_bends_around_a_box_in_its_way`,
  `test_layout_random_graphs_stay_readable`,
  plus the non-overlap visual checks).

## Sustainability (the gap this round closes)

| Renderer | License | Dependency posture | Platform | Known limitations (registry) |
|---|---|---|---|---|
| schemdraw-circuit | MIT (PyPI schemdraw 0.23 wheel sha256 `b6af33cf…`) | pure Python, no native deps, no matplotlib extra used; attribution shipped (licensing/notices) | linux-x86_64 only | declarative element/netlist dialect (no user Python); SVG metadata normalized for byte-determinism (ADR-0013 §2.2 condition) |
| rdkit-depict | BSD-3-Clause (PyPI rdkit 2026.9.3 upstream wheel sha256 `e6076cff…`; UAPE repack sha256 `188df10e…`, fonts stripped, see `attribution/rdkit.md`) | native C++ (manylinux_2_28 cp311 wheel); platform/wheel review at admission | linux-x86_64 only | verified API only (Draw.MolToSVG class path); invalid SMILES fails closed to semantic fallback; PNG RGB known limitation; macOS/Windows/linux-aarch64/musl = explicit unsupported (scorecard row 4); licensing/wheelhouse-mutations.json |
| ortools | Apache-2.0 (ortools 9.15.6755) | native stack (abseil, protobuf, re2, COIN-OR Cbc/CLP/CoinUtils/Cgl/Osi, SCIP, HiGHS); GLPK/GLP (GPLv3) must NEVER be enabled; provenance-verified 2026-12-19 (EPL/COIN-OR-B1: Mizux/Cbc cmake/2.10.12 = exact wheel pin) | linux-x86_64 only | PROMOTED 2026-12-19 (CI-1 run 50604764119 + 14 rows); solver determinism requires pinned seed/time/workers; platform wheel matrix must be verified offline; EPL-2.0 provenance-verified |

**Discrepancy, honestly recorded:** `admission/ortools-REPORT.md` (and the
registry generator's comment) say ortools is "PROMOTED 2026-12-19", while the
registry itself registers all three stable-plugin renderers — including
ortools — as `promotion_status="admitted"`. The registry is authoritative;
this record treats ortools as **admitted**, not promoted, and leaves the
status string untouched (promotion status is a governance decision, not a
round outcome).

## Harness change (this round, additive)

`scripts/admission_harness.py` gained a `--no-report` flag so re-audits can
write fresh evidence under `docs/verification/` without `emit_report()`
silently overwriting the dated `admission/<renderer>-REPORT.md` files (which
hard-code a 2026-12-19 date). Default behavior (with no flag) is unchanged.

## What is NOT recorded (honest gaps)

1. **The scorecards** were not re-run in this round — both require an
   installed wheel OUTSIDE the checkout (installed-artifact rule; a source
   tree fails the check). Their 2026-12-19 results stand as the record:
   schemdraw **16/16 PASS** (`evidence/adr-0013/schemdraw-scorecard-2026-12-19.json`);
   rdkit **14/14 PASS after F-B4a** (initial run 13/14 — row 14 license/attribution
   FAIL for Amadeus.ttf, resolved 2026-12-19 per `admission/F-B4a-amadeus-resolution.md`
   — evidence in `rdkit-scorecard-2026-12-19-RESOLUTION.json`); ortools **14/14**
   per its REPORT (not separately re-checked — no scorecard JSON exists for it
   under evidence/adr-0013/).
2. **Platform matrix** is linux-x86_64 only for all three — macOS/Windows are
   explicitly unsupported, not untested-"ok".
3. **Layer D bwrap-positive assertions** remain CI-gated; skipped here
   (and the strict-fail-closed tests skip where bwrap exists).
4. **No sustainability/uptime SLA is defined** for any stable-plugin renderer.

## Revisit triggers

- Upgrade/bump of any pinned dependency (schemdraw 0.24, rdkit 2026.9.4,
  ortools 9.15.x).
- Any platform addition (macOS/Windows/linux-aarch64).
- Any 2026-12-19 promotion re-issue or registry status change (decision — not
  an outcome of a round).
- Any change to `supported_platforms` or the `--no-report` semantics above.
