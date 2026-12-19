# ADR-0013 Cycle 2 — acceptance package for authorized approver

**Decision requested:** accept, reject, or return ADR-0013 for revision, and if accepting, record the precise in-scope candidates and conditions. Acceptance authorizes only the listed Phase 0 probes; it does **not** authorize renderer implementation, dependency changes, contract activation, or CI changes. Those require a later decision after probe evidence is reviewed.

**Gate:** The prior exact-tip baseline gate was explicitly overridden by the owner on 2026-12-19 for bounded work on the approved non-Cairo scope. This override is not evidence of a passing baseline; the baseline remains **UNVERIFIED**. Cairo/Pycairo provisioning and baseline collection are deferred and triggered once Cairo development prerequisites are available. Production releases must still pass the full baseline and release gates.

## P1 — Decision summary

ADR-0013 remains proposed. The existing Phase 0 record reports candidate findings, but Cycle 2 requires revalidation under its own pin and scope. Candidate dispositions for this package are **ADOPT-PENDING-PROBE**, **REJECT**, or **DEFER**; no candidate is approved for implementation. Cycle 2 probes are not run before recorded acceptance. The requested decision is whether to authorize the named bounded probes, not whether to accept implementation.

Evidence level for the existing Phase 0 record: **RECORDED, NOT-REVERIFIED on current tip**. Existing log states Typst 0.15.2, while Cycle 2 directive asserts 0.15.1; this discrepancy is a blocking question for the approver. See `evidence/adr-0013/cycle2-evidence-hygiene.md` and D-1 audit `docs/stem-cycle2-d1-audit.md`.

## P2 — Disposition register

This is the Cycle 2 proposed disposition register reconstructed from the candidate register in `docs/adr-0013-stem-renderer-set.md`. It does not claim to reproduce a missing Table 8 verbatim; that source table was not supplied as a text artifact. **ADOPT-PENDING-PROBE** means probe authorization only; it is not implementation approval. Existing reject/defer dispositions remain until a new approved evidence review satisfies reversal conditions.

| Domain | Candidate(s) | Cycle 2 disposition | Gate condition |
|---|---|---|---|
| Physics | inknertia; typed-physics; cetz-feynman-lite | REJECT | CeTZ/LGPL chain; no reversal without permitted license/scope evidence. |
| Chemistry | typed-smiles; molchemist | REJECT | CeTZ/LGPL chain. |
| Biology | genotypst | REJECT | bundled WASM LGPL/unverified crates per committed review. |
| Biology | typshade | DEFER | GPL-2.0-only requires explicit licensing clearance. |
| Plotting | CeTZ; cetz-plot | REJECT | LGPL chain. RES-1 citation/source must be attached before any exception is considered. |
| Scientific plotting | lilaq | ACCEPTED FOR OPT-IN IMPLEMENTATION DEVELOPMENT | P-01 smoke probe recorded; implementation remains non-release pending full verification. |
| Electrical/circuit | schemdraw | ACCEPTED FOR OPT-IN IMPLEMENTATION DEVELOPMENT | P-02 smoke probe; deterministic ID normalization implemented and target repeatability tested. |
| Electrical/physics | figworks; VecWire | DEFER | Python ≥3.12 / toolchain constraints in existing record; VecWire excluded from primary scope. |
| 3D figures | pyvista-vector | DEFER | native dependency mass and remote-helper review. |
| Chemistry structures | RDKit | ACCEPTED FOR OPT-IN IMPLEMENTATION DEVELOPMENT | P-03 smoke probe recorded; implementation remains non-release pending full verification. |
| Chemistry structures | xenopict | DEFER | undeclared dependency issue and no demonstrated need for second renderer. |
| Chemistry structures | MolPic | REJECT | identity/artifact/license not verified in existing record. |
| Biology | Bio.Phylo; dna_features_viewer | DEFER | Biopython license clearance. |
| Biology | iplotx | DEFER | additional dependency approval and named use case. |
| Journal figures | cnsplots | REJECT for current resolved chain; disposition reversal requires a new LGPL-free resolution plus complete license clearance | PyPI dry-run resolved 63 distributions; SciPy 1.17.1 bundled metadata includes libquadmath LGPL-2.1-or-later; 32 distributions lack license metadata. No install/render performed. Evidence: `evidence/adr-0013/logs/cnsplots-resolution-summary.json`. |
| Journal figures | paperplot; pltx | DEFER | Existing evidence gaps; no scope expansion without separate justification. |

## P3 — Probe matrix plan (historical authorization gate; subsequently accepted)

Probe identifiers P-01…P-12 are planning labels. P-01 through P-05 have limited recorded Cycle 2 evidence, including the P-05 PDF-structure blocker; P-06 through P-12 remain NOT RUN. The exact scope and limitations are in `evidence/adr-0013/cycle2-probe-run-2026-12-19.md`. These probes do not replace integration, full baseline, or release verification.

| ID | Candidate / scope | Planned evidence and Definition of Done |
|---|---|---|
| P-01 | lilaq scientific plot | Offline fixture compiles on approved Typst pin; package provenance/license chain; repeat output hash; alt and negative-alt control; record package snapshot identity. |
| P-02 | schemdraw basic circuit SVG | Fixture renders; deterministic metadata control demonstrated by byte-identical repeated SVG; alt/sidecar linkage and invalid-input control recorded. |
| P-03 | RDKit SMILES structure SVG | Valid and invalid SMILES controls; output repeat hash; verified API; alt/sidecar linkage; license and wheel provenance. |
| P-04 | cnsplots journal-style fixture | License/dependency SBOM reviewed; minimal offline render; repeat output comparison; no unapproved fonts; only proceed if dependency mass and license are acceptable. |
| P-05 | shared figure wrapper | Verify actual Typst `figure(alt:)` / `image(alt:)` behavior on the approved pin and missing-alt negative control; never infer PDF/UA from compiler success. |
| P-06 | SVG sidecar contract | Sidecar identity, association, correspondence positive test and absent/mismatched-sidecar negative controls. |
| P-07 | missing asset recovery | Missing/corrupt asset becomes labeled placeholder and structured diagnostic; raw exception text absent; document recovery tested outside Typst compiler. |
| P-08 | unsupported renderer recovery | Unsupported domain dispatch yields visible marker and machine-readable failure code without raw exception text. |
| P-09 | schematic recovery | Renderer exception control isolated to figure and recovery result not misreported as clean production output. |
| P-10 | offline and dependency gate | Offline run succeeds only with pre-provisioned snapshot; missing snapshot fails without network request. |
| P-11 | determinism / artifact promotion | Repeat builds and stable hash; injected failure cannot overwrite prior good output or promote partial PDF. |
| P-12 | accessibility and PDF validation controls | Verify only exact supported command/API and available validator; missing-alt negative control; report limited claims. No UA-1 claim absent complete pinned validation and human review. |

## P4 — License register and RES-1

Existing source-of-record license evidence is `evidence/adr-0013/evidence-matrix.md`, `evidence/adr-0013/genotypst-wasm-licence-review.md`, and `evidence/adr-0013/logs/pypi-identity.txt`. Those records are **RECORDED / NOT-REVERIFIED on current tip**. The license review must include all direct, transitive, bundled-WASM and optional dependencies for each proposed candidate. LGPL chain is out of scope unless the authorized approver records a separate explicit exception consistent with project governance; GPL candidates remain deferred pending explicit clearance.

| Candidate | Recorded license status | Cycle 2 handling |
|---|---|---|
| lilaq | MIT + recorded permissive dependency chain | pending probe/review |
| schemdraw | MIT | pending determinism and license recheck |
| RDKit | BSD-3-Clause | pending artifact/license recheck |
| cnsplots | unverified in prior register; substantial dependency set | do not adopt unless reverified and fully cleared |
| CeTZ/cetz-plot chain | LGPL-3.0-or-later recorded | rejected |
| genotypst tree WASM | LGPL-3.0-or-later and unverified crates recorded | rejected |
| typshade | GPL-2.0-only recorded | deferred pending explicit approval |
| Remaining deferred candidates | per evidence matrix | no change absent documented trigger |

**RES-1:** Citation/source text is not present in the repository materials available for this package. No license claim is attributed to RES-1 here. Before any exception based on RES-1, the authorized approver must attach the source, exact passage, retrieval/provenance metadata, and explain applicability. This item is a blocker, not a guessed citation.

## P5 — Corrections register C1–C12

The authoritative C1–C12 wording from the referenced v1.0-F source is not supplied as a text artifact. The following are a Cycle 2 correction checklist derived from the current directives and D-1 findings, **not represented as verbatim source corrections**. Transcribe and reconcile against v1.0-F before approver acceptance.

| ID | Required correction / check |
|---|---|
| C1 | Resolve Typst pin conflict from authoritative repository pin evidence; do not assert 0.15.1/0.15.2 without proof. |
| C2 | No claim that Typst has try/catch recovery; use external two-layer fallback. |
| C3 | Preserve current REJECT decisions absent a qualifying reversal. |
| C4 | Treat CeTZ under RES-1 only after source citation and license-chain review. |
| C5 | cnsplots is the sole proposed journal primary; no paired alternative. |
| C6 | schemdraw is the primary electrical candidate; exclude VecWire from primary scope. |
| C7 | Preserve CWC/FA/LCC/VCC 1.0.0 and ADR-0002–0012. |
| C8 | User intake follows Phase 6 contract exactly. |
| C9 | Distribution follows Phase 7 two-track contract exactly. |
| C10 | Inherit all v1.0-F non-claims verbatim; do not expand claims. |
| C11 | Keep approval gate closed; no self-approval or implicit scope. |
| C12 | Label historic test counts RECORDED / NOT-REVERIFIED and bind them to their source tip. |

## P6 — Scope statement template

**Decision:** [accept probes / reject / return for revision]
**In scope for probe authorization only:** [candidate IDs/names, versions, domains]
**Out of scope:** renderer implementation; runtime dependency changes; package downloads before acceptance; contract activation; CI changes; fonts; any rejected/deferred candidate unless individually listed with explicit rationale.
**Opt-in flags:** [none during probe-only stage; later proposed flags, if any]
**Pin and environment:** [authoritative Typst version, Python version, platform, offline cache identity]
**Conditions / limits:** [license, determinism, accessibility, offline, data retention]
**Evidence required for next gate:** [P-IDs and DoD]

## P7 — Conditions, rollback, and approval

### Conditions (initial probe-authorization phase; superseded only by decisions below)

1. At the initial phase, probe authorization was required before P-01–P-12 execution.
2. Probe scripts are inert by default and refuse execution while the gate is PROPOSED.
3. No project dependency or production-code change was authorized in the initial probe decision.
4. Implementation required a separate recorded approval; the subsequent implementation-development authorization below supplied it.
5. All non-claims from the authoritative v1.0-F must be inherited verbatim in derivative documents.

### Rollback

If an authorized probe reveals an unacceptable license chain, nondeterminism without viable control, inaccessible output, online-only behavior, or regression risk: stop the candidate, preserve logs, mark REJECT/DEFER with evidence, remove any probe-only staged artifacts only through ordinary reviewed changes, and retain the production baseline untouched. No existing accepted system behavior is changed in this phase.

### Approval block — owner authorization recorded from conversation

- Name: **Repository owner** (personal name not supplied; per owner instruction use this role label)
- Role / authority basis: **User-declared repository owner and designated approver**
- Initial decision: **Accept probe authorization only** (historical decision; superseded by the subsequent implementation-development authorization below).
- Initial scope and conditions: P-01–P-12 only; no implementation/dependency changes at that phase. This initial phase restriction is no longer the current authorization.
- Date (UTC): **2026-12-19**
- Approval reference: **Owner's explicit “I APPROVED” and “I AM THE OWNER” messages in the Arena conversation; the owner selected repository pin evidence as authoritative and authorized using the “Repository owner” label.**

**This records the initial probe-phase decision only. It was superseded by the explicit implementation-development authorization and baseline-gate override recorded below and on 2026-12-19.**

### Subsequent owner decision — implementation development authorization (2026-12-19 UTC)

After receiving the Cycle 2 report-back, including the P-05 structural accessibility limitation, the repository owner stated: **“I AGREE WITH YOUR RECOMMENDATIONS, UPDATE PYPROJECT.TOML, WHEELS, WORKTREES, AND ANY REQURIED DO CODING.”** This is recorded as a separate implementation-development authorization, scoped to:

- Opt-in work on the recommended candidate set only: **lilaq 0.6.0**, **schemdraw 0.23**, and **RDKit 2026.9.3**, plus a renderer-independent figure failure safety rail.
- Necessary project dependency metadata, pinned local build artifacts/wheels, tests, and implementation code for that scope.
- Preserve default-path byte identity; keep all previously rejected/deferred candidates out of scope; do not revise CWC/FA/LCC/VCC 1.0.0 or ADR-0002–0012; no runtime network fetches, cloud processing, automatic posting, or PDF/UA/complete-accessibility claim based solely on compilation.
- The P-05 finding is a blocking design constraint: a shape-only `figure(alt:)` cannot be treated as accessible. Any opted-in figure path must validate the actual PDF structure association and use a tested semantic-image path or fail closed with authored textual content/diagnostic.

**Execution gate disposition (updated 2026-12-19):** the pre-change exact-tip baseline attempt against `46f5177dee23033a7c205abdb84aac334e178cf4` was BLOCKED at collection because Pycairo/Cairo development prerequisites were unavailable locally (see `evidence/adr-0013/logs/cycle2-full-baseline-attempt.txt`). Debian apt endpoints are unreachable in this sandbox. The owner explicitly authorized proceeding with the approved non-Cairo scope; the bypass is recorded, not disguised as a passing pre-change baseline. The Cairo/Pycairo provisioning trigger was subsequently exercised on the approved GitHub Actions runner: PR workflow #9 (run `50479641791`) installed Linux tools and passed all six strict verification stages on implementation commit `dc4006fa64b35447956df1ecaa5e767da1c467e2`. This verifies the current integration commit but does not retroactively turn the pre-change base run into a pass. Release remains gated by outstanding P-05 accessibility review and any other release criteria; no complete PDF/UA claim is made. No draft contract is activated.
