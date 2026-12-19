# Cairo Disposition Appendix — ADR-0013 Cycle 3

**Doc ID:** ADR-0013-APPX-CAIRO v1.0 · **Date:** 2026-12-19 UTC · **Status:** PROPOSED — mirrors ADR-0013 status; Gate CLOSED. Documentation-only: adds no dependency, changes no CI file, configures no runner, touches no code. Closing deliverable of the Cycle-3 sequence (report-back row 15, @ `934e1ace`).
**Purpose:** consolidates the Cairo/Pycairo disposition evidence for Cycle 3 and fixes the exact PROPOSED → TRIGGERED semantics, per the instruction of record: install Cairo development if possible; otherwise proceed with the remaining options and hold Cairo as PROPOSED, triggered when its requirements are fulfilled.
**Parent records:**
- ADR-0013 — `docs/adr-0013-stem-renderer-set.md` (PROPOSED; dated corrections note at `4c699b2`)
- Cairo/Pycairo prerequisite proposal — `docs/adr-0013-cairo-prerequisite-proposal.md` (main @ `6d8753e2`; Cycle-3 addendum committed on branch `arena/2baf828d-uape` @ `b59da178`)
- Cycle-3 delta list — `docs/adr-0013-cycle3-audit-delta-list.md` (D-7 same-day version re-verification; D-8 trigger exercise; @ `df5dde9b`)
- Coverage matrix — `docs/stem-renderer-coverage-matrix-v1.0.md` (§5 zero-budget statement; @ `81091c6e`)
- Report-back — `docs/adr-0013-cycle3-report-back.md` (@ `934e1ace`)

## 1. Why Cairo matters to this project

`pyproject.toml` declares `pycairo>=1.27.0,<2.0.0` as the headless vector PDF/SVG/PNG surface for Stage 4B fixed-canvas cards, and `docs/rendering-safeguards.md` records the "HarfBuzz + Cairo card" guardrail (font coverage per script run, missing-glyph rejection, overflow fail-closed, atomic output replacement) plus the build note that Linux hosts need Cairo development headers and `pkg-config` when PyCairo is built from source. Cairo availability therefore gates baseline collection and release claims — it does not gate the documentation cycle, which is why the Gate can stay CLOSED while this appendix records the disposition.

## 2. Disposition of record

The instruction of record directs: install Cairo development libraries if possible; otherwise proceed with the remaining options and hold Cairo as **PROPOSED**, with the trigger firing (**TRIGGERED**) when its requirements are fulfilled. On 2026-12-19 the "install if possible" branch was exercised in the AI-assisted auxiliary sandbox: Cairo development capability was found present there (§3), but the auxiliary sandbox is not the repository's recorded build environment, so the disposition remains **PROPOSED** and the trigger remains **unfired**. This appendix records the evidence, its limits, and the exact transition semantics.

## 3. Trigger conditions (proposal § Trigger — operative text, preserved)

Resume this item when either:

1. a permitted build runner can provision `libcairo2-dev`, `pkg-config`, `python3-dev`, and the pinned `pycairo==1.29.2` from its approved Debian/PyPI mirror; or
2. the documented no-root topology-C recipe in `BUILD.md` §10.4 can provision the pinned Cairo source build and Python headers with recorded source hashes/provenance.

Then, in a fresh isolated environment from exact commit/tree identity:

1. capture apt/mirror or local-toolchain provenance and versions;
2. build/import Pycairo and confirm `cairo.cairo_version_string()`;
3. run `pytest --collect-only -q`, then the full test suite and documented BUILD.md gates;
4. capture all commands, output, source hashes and results under `evidence/adr-0013/`;
5. mark the exact-tip baseline VERIFIED only if every required gate passes. A successful module import alone does not clear the baseline.

Standing prohibitions remain: no alternate Cairo binding; no vendored native Cairo artifacts; no loosening of the project's Pycairo pin; no treating the existing dependency as optional without a separate reviewed decision. The proposal remains a hard gate for release/deployment claims.

## 4. Auxiliary-environment exercise — recorded facts (2026-12-19; delta D-8)

| Fact | Value | Anchor |
|---|---|---|
| Cairo C library | 1.18.4 present | auxiliary run, recorded in D-8 |
| `pkg-config` | present and resolving | same |
| pycairo | 1.29.0 importable; `cairo.cairo_version_string()` = 1.18.4 | same |
| Project pin | `pycairo>=1.27.0,<2.0.0` — satisfied by the observed binding | `pyproject.toml` @ main |
| CI pin | `pycairo==1.29.2` — NOT matched by the observed 1.29.0; discrepancy recorded, not resolved | D-8 |
| Upstream latest | pycairo 1.29.2 (released 2026-10-04; Windows wheels bundle cairo 1.18.6) | D-7 (PyPI page + changelog, fetched 2026-12-19) |
| Python | 3.12.16 (auxiliary sandbox) vs 3.11.2 recorded repository target | D-7/D-8 |
| Dependency resolution | `pip install --dry-run` of the project dependency set (including pycairo) succeeded | D-8 |
| Baseline collected | NONE — the private repository cannot be cloned from the sandbox (no credentials) | D-8 |

The same facts are recorded as a dated, visible addendum on the proposal file itself (branch @ `b59da178`, replicated to main @ `6d8753e2`).

## 5. Limits and non-claims

1. The auxiliary sandbox is NOT the repository's recorded environment (Python 3.11.2 target; `==1.29.2` CI pin). Its observation is preparatory evidence only; it does NOT satisfy trigger condition 1 or 2.
2. No full-suite baseline was or could be collected in the auxiliary environment; the exact-tip VERIFIED-ON-TIP baseline requires the approved runner. GitHub Actions run `50479641791` remains the strongest provisioning evidence of record.
3. The observed pycairo 1.29.0 satisfies the declared project range but not the CI pin; the discrepancy is recorded for the approver, never silently resolved.
4. No implementation is authorized by this appendix: ADR-0013 remains PROPOSED; the runner remains silent; PR #9 remains unmerged (verified OPEN on 2026-12-19: head `b59da178`, base `4c699b2`).

## 6. PROPOSED → TRIGGERED semantics

- Cairo is **TRIGGERED** when a trigger condition (§3) is met AND evidenced per the five-step protocol in the recorded runner environment. Evidence MUST be runner-side artifacts (configuration, install log, probe output) recorded under `evidence/adr-0013/`; an auxiliary-sandbox observation never satisfies the protocol.
- Upon TRIGGERED, the Cairo-dependent paths (Stage 4B fixed-canvas cards; the "HarfBuzz + Cairo card" safeguard) become eligible for the bounded scope already recorded for the branch decision — and nothing beyond it.
- Until TRIGGERED, every Cairo-dependent figure path keeps the standard fallback ladder: layer-1 harness preflight (v1.2 § Phase 3, correction C2) and, where a figure fails, the document-layer recovery path ending in the చిత్తు పఠం / "RUFF IMAGE" dimensioned placeholder — Cairo unavailability must never surface silently.

## 7. Zero-budget

Cairo, `pkg-config`, and pycairo are free components; the disposition adds no cost at any layer. "Zero budget" does not mean zero maintenance or review duty (zero-budget landscape § 1).

## 8. Token sweep (this file)

`0.15.2` — absent (version references use the compiler pin 0.15.1 or the D-7 pointer). `try(` — absent. `export_svg` — absent. "SVG alone is accessible" claims — absent. TODO / FIXME / XXX / undefined / NaN — absent.