# Cycle 3 — audit delta list (R-2 ingestion rule 1 / X12)

**Date:** 2026-12-19 UTC · **Audited tip:** `34ea6cb0478fca8d4c9b732b1d737da6ab1fc9b6` (main, pre-Cycle-3-docs) · **Ingestion source:** `evidence/adr-0013/STEM_Authoritative_Extract_Bundle_v1.0.md` (committed verbatim `52e436b`; provenance SHA256 `af94203c…c01566`) · **Method:** line-level comparison of bundle E-sections against main-tip artifacts + branch `arena/2baf828d-uape` (`46f5177 → d9216bf → dc4006f → 27b3f11`) + same-day official-source verification (Typst releases page, PyPI, fetched 2026-12-19).

Rule applied: where an artifact conflicts with the bundle, the bundle text governs and the conflict is REPORTED here — never silently patched (X11/X12). Each delta below names the affected artifacts; none has been edited except where a dated, visible corrections note was mandated by R-1 ruling 2.

## D-1 — ADR-0013 §1 disposition table vs bundle E-3 register (bundle governs)

`docs/adr-0013-stem-renderer-set.md` §1 predates the RES rulings. Conflicting rows (bundle E-3 disposition vs ADR §1 disposition):

| Candidate | Bundle E-3 | ADR-0013 §1 | Conflict class |
|---|---|---|---|
| genotypst 0.12.0 | ADOPT-PENDING-PROBE | REJECT (bundled-WASM licence review: LGPL-3.0-or-later in `tree.wasm`) | Direct |
| cetz 0.5.3 + cetz-plot 0.1.4 | ADOPT-PENDING-PROBE under RES-1 | REJECT (direct/chained LGPL) | Direct — RES-1 resolves interpretation; attribution register mandated |
| typshade 0.1.4 | REJECT (licence) | DEFER (pending licensing approval) | Direct |
| cnsplots 0.8.0 | ADOPT-PENDING-PROBE (primary, per RES-2) | DEFER (with P12 pairing rule) | Direct — but see D-2 |
| paperplot 0.4.6 | REJECT (licence unverifiable) | DEFER (pair rule) | Direct |
| Bio.Phylo (biopython 1.89) | ADOPT-PENDING-PROBE | DEFER (licence clearance) | Direct |
| iplotx 1.9.0 | ADOPT-PENDING-PROBE | DEFER (new runtime deps) | Direct |
| dna-features-viewer 3.1.5 | ADOPT-PENDING-PROBE | DEFER (Biopython chain) | Direct |
| pyvista-vector 0.3.0 | ADOPT-PENDING-PROBE | DEFER (native mass) | Direct |
| MolPic / WikiMolGen | REJECT (no verifiable package / non-commercial) | REJECT (MolPic; WikiMolGen not listed) | Aligned for MolPic |
| matplotlib 3.11.2 / pyvista 0.49.3 | ADOPT (foundation) | not listed as a row | Omission |
| thermodraw 1.0.0; gatefold 1.0.0; floe 0.2.2; rdkit-dof 0.3.0; PhyloGeoPlot 0.1.5; oxford-matplotlib-theme 1.0.0; pltx 0.4.0; alchemist 0.2.0 | in register (mixed ADOPT-PENDING-PROBE / DEFER) | absent from §1 | Omission |

Handling: bundle text governs. The ADR's own dated corrections note (2026-12-19, commit `4c699b2`) already records that §1 predates the rulings and that the bundle governs; per X11 the §1 table itself is NOT silently rewritten. The authoritative register is bundle E-3 (and its verbatim reproduction in the Cycle-3 acceptance package P2).

## D-2 — cnsplots: RES-2 primacy vs P-04 dependency-chain preflight (unresolved approver question)

RES-2 (bundle E-4) designates cnsplots 0.8.0 (BSD-3-Clause) the sole primary journal-figure library on licence-verifiability grounds. Separately, the recorded Cycle-2 P-04 preflight (`evidence/adr-0013/cycle2-probe-run-2026-12-19.md`, `evidence/adr-0013/logs/cnsplots-resolution-summary.json`) found the resolved PyPI dependency chain (63 distributions) contains **SciPy 1.17.1 wheel bundled `libquadmath` under LGPL-2.1-or-later**, and 32 distributions without licence metadata — and rejected that resolved chain for the repository without install or render. These are not contradictory facts (upstream project licence vs resolved-wheel chain) but they are an unresolved gating tension: exercising the RES-2 primary requires a licence-clean dependency resolution or a RES-1-class recorded interpretation. Reported, not patched. Decision belongs to the approver (package v2, P7).

## D-3 — grep-sweep pattern `0.15.2`: literal absence is impossible; classified occurrences (interpretation note)

R-1 ruling 1 keeps the sweep pattern enforceable "as written" (E-6: "stale, non-existent pin must not survive in any artifact") while ruling 2 MANDATES a dated corrections note whose specified wording itself contains the token ("pin 0.15.2 is the draft error reversed by C1…"). The two clauses conflict if read literally. Resolution applied across Cycle-3 artifacts (consistent with the already-committed corrections notes): the token MUST NOT occur as a compiler-pin claim; it MAY occur only inside (a) mandated correction wording, and (b) the binding-package fact (typst-py 0.15.2 wraps compiler 0.15.1 — README §13.2, BUILD §13.3). Occurrences in Cycle-3 documents are enumerated in each document's token-sweep table (v1.2: one binding-context occurrence; package v2: quoted E-2 corrections table; this file: this note). Same-day verification (fetched 2026-12-19): the latest Typst compiler release remains **v0.15.1** (2026-07-17); no 0.15.2 compiler release exists.

## D-4 — branch implementation event (gate-boundary record)

Commit `d9216bf` (branch `arena/2baf828d-uape`, 2026-12-19) added bounded implementation: `src/uape_layout/stem_domain_renderers.py` (+192 lines), `tests/test_stem_domain_renderers.py` (+143), opt-in extras in `pyproject.toml` (`stem`, `stem-chemistry`, `stem-electrical`), `master.typ` + harness/parser/schema wiring, probe scripts under `evidence/adr-0013/probes/` and `scripts/stem_probe_runner.py`, plus Cycle-2 docs/evidence. Authorization trail: owner probe authorization and a subsequent bounded implementation-development authorization are recorded in `docs/adr-0013-cycle2-acceptance-package.md` §P7 (branch artifact). Verification: local targeted run 33 passed; GitHub Actions "Six-Stage Verification Gate" run `50479641791` SUCCESS on `dc4006f` (Cairo/Pycairo provisioned by the approved runner). PR #9 (branch → main) is OPEN and unmerged.

Boundary status on main: `docs/adr-0013-stem-renderer-set.md` (commit `4c699b2`, postdating the branch commits) states ADR-0013 remains **PROPOSED** with no implementation authorized, while the branch package records acceptance-with-conditions plus the bounded implementation authorization. This status conflict is REPORTED here and resolved only by the approver's next recorded decision (package v2, P7 approval block). This Cycle-3 run did not merge PR #9, did not touch the runner, and made no code/dependency/CI/FA changes.

## D-5 — Cycle-2 deliverables reside on the branch, not on main

`docs/stem-renderer-master-operating-prompt-v1.1.md`, `docs/stem-cycle2-d1-audit.md`, `docs/adr-0013-cycle2-acceptance-package.md`, `docs/adr-0013-cairo-prerequisite-proposal.md`, `docs/adr-0013-opt-in-renderer-operation.md`, the two Cycle-2 landscape research docs, and `evidence/adr-0013/cycle2-*.md` + `logs/` + `probes/` exist only on `arena/2baf828d-uape`. Main-tip traceability therefore depends on that branch remaining un-deleted. Recorded; no copy of implementation files was made to main.

## D-6 — "authoritative wording unavailable" labels: closed

R-2 ingestion rule 2 (replace every such label with bundle text verbatim): a code-search sweep over the repository (fetched 2026-12-19) returns zero occurrences of the label on main. The bundle (E-2/E-3/E-4) now supplies the corrections register, per-tool register, and RES rulings verbatim; v1.2 and package v2 consume them verbatim. Historical occurrences inside point-in-time branch evidence (e.g., Cycle-2 report-back) are intentionally untouched.

## D-7 — same-day version-constant re-verification (R-1 ruling 4 / standing meta-rule)

| Constant | Value | Source (fetched 2026-12-19) |
|---|---|---|
| Typst compiler latest | v0.15.1 (2026-07-17) — unchanged; no 0.15.2, no 0.16.x | github.com/typst/typst/releases |
| PyPI `typst` binding | 0.15.2 (2026-11-05) wrapping compiler 0.15.1 | recorded README §13.2 / BUILD §13.3 evidence; PyPI JSON (2026-12-19 corrections notes) |
| pycairo latest | 1.29.2 (released 2026-10-04; Windows wheels bundle cairo 1.18.6) | PyPI project page + pycairo changelog |
| Auxiliary sandbox observed | Python 3.12.16; cairo C 1.18.4; pycairo 1.29.0 (inside project range `>=1.27.0,<2.0.0`); `pkg-config` present; `import cairo` OK | local run, recorded in D-8 |

## D-8 — Cairo/Pycairo prerequisite trigger: exercised in an auxiliary environment (not the approved repo runner)

The proposal (`docs/adr-0013-cairo-prerequisite-proposal.md`, branch artifact) required trigger condition 1: a permitted build runner provisioning `libcairo2-dev` + `pkg-config` + Python dev headers + pinned pycairo. On 2026-12-19 the assistant's auxiliary sandbox provided: cairo C library 1.18.4, `pkg-config` (cairo module present), pycairo 1.29.0 importable (`cairo.cairo_version_string()` = 1.18.4), Python 3.12.16, and a successful `pip install --dry-run` resolution of the project's dependency set (including pycairo). A dated, visible addendum records this on the proposal file itself (branch). Limitations, stated without overclaim: the auxiliary environment is NOT the repository's recorded environment (Python 3.11.2 target; ==1.29.2 CI pin), the private repository cannot be cloned from the sandbox (no credentials), so no full-suite baseline was collected there; the exact-pin VERIFIED-ON-TIP baseline still requires the approved runner. The GitHub Actions run `50479641791` remains the strongest provisioning evidence.

## D-9 — test-count labels (standing)

318 collected / 317 passed / 1 skipped (`tests/test_stage2_stem.py:212`, bwrap control) is **RECORDED / NOT-REVERIFIED / NOT CURRENT-TIP EVIDENCE**, bound to branch `arena/e2fdb779-uape @ c181903` with typst-py 0.15.2 in the probe environment. It must never be presented as current-tip evidence; the first successful full-suite rerun must confirm the skip reason (not pre-state it) and binds its own tip. Cycle-3 doc commits (`5619605…`) are documentation-only: zero code, dependency, CI, font, or runner changes; the code delta between `46f5177` and `34ea6cb` is nil, so the recorded count's code-relevance is unchanged, while its environment binding remains historical.

## D-10 — probe-plan label collision: bundle E-5 P-01..P-12 vs Cycle-2 probe-plan P-01..P-12 (recorded 2026-12-19; discovered during coverage-matrix construction)

The authoritative probe matrix (bundle E-5, v1.0-F §6 Table 7, verbatim) and the Cycle-2 acceptance package §P3 probe plan / Cycle-2 probe-run record use the same labels P-01..P-12 with **different meanings**: E-5 P-01 is "typst --version on the pin" while Cycle-2 P-01 is the lilaq scientific-plot smoke probe; E-5 P-04 is "Determinism" while Cycle-2 P-04 is the cnsplots licence/dependency preflight; E-5 P-09 is the eight-fixture Python SVG matrix while Cycle-2 P-09 is "schematic recovery". v1.2 §Phase 0 declares E-5 the probe authority and then lists recorded evidence under Cycle-2 labels without a mapping — the collision is here RECORDED, not silently unified. The authoritative disambiguation (C2-Pxx → E-5 coverage mapping, all evidence RECORDED / NOT-REVERIFIED) is maintained in the Cycle-3 coverage matrix (`docs/stem-renderer-coverage-matrix-v1.0.md`, §6) and consumed by the Cycle-3 acceptance package v2 (P3). No evidence is reinterpreted; no probe is re-run; no disposition changes. Going forward, probe reports MUST use the E-5 numbering and cite Cycle-2 evidence as C2-Pxx.

## Sweep summary for this file

Tokens in this file occur exclusively in conflict-reporting, corrections-quoting, or register-citation context (bundle E-2/E-3 quotes, D-3 interpretation note, D-9 label, D-10 label-collision tokens P-xx/C2-Pxx). No occurrence asserts adoption of a rejected tool, a stale compiler-pin claim, `try(`, or `export_svg`. This file is audit text, not a release artifact. (D-10 added 2026-12-19; D-1..D-9 text above preserved unchanged.)