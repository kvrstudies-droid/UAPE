# ADR-0013 Cycle-3 Acceptance Package v2 — for the designated approver

**Doc ID:** ADR-0013-ACC-PKG-v2 · **Date:** 2026-12-19 UTC · **Status: P7 RECORDED 2026-12-19 — ACCEPT WITH CONDITIONS (eligibility correction only).** The approval block below is completed at the explicit direction of the repository owner (Field Deployment mission brief, 2026-12-19), recorded by the Field Deployment Engineer of record; the scope is exactly what the brief's Phase-0 wording authorizes ("ACCEPTED for the eligibility correction only; admission decisions remain per-renderer"). Amendment of record: `docs/adr-0013-amendment-eligibility-2026-12-19.md` (ADR-0013-AMD-1). The original status sentence is preserved verbatim below as the point-in-time record.
> ~~**Status:** PENDING APPROVER SIGNATURE — the P7 approval block is intentionally blank. Gate CLOSED until P7 is completed by the designated approver: ADR-0013 remains PROPOSED, the runner remains silent, and PR #9 remains unmerged.~~ (original text preserved; superseded by the P7 record below — PR #9's merge remains a separate recorded decision, per D-4.)
**Decision requested:** accept, accept with conditions, reject, or return ADR-0013 for revision — and, if accepting, record the precise in-scope candidates and conditions. Acceptance authorizes the Phase-0 probe matrix (bundle E-5) on the pin; it does **not** authorize renderer implementation beyond the recorded scope, release/deployment claims, contract activation, dependency changes, or CI changes. Those require later decisions after probe evidence is reviewed.
**Supersedes:** the Cycle-2 acceptance package (`docs/adr-0013-cycle2-acceptance-package.md`, branch `arena/2baf828d-uape` — branch-only artifact per delta D-5) as the operative approver-facing record. The Cycle-2 package remains a point-in-time branch record; its recorded owner authorizations are context, not a substitute for this package's P7.
**Authority chain:** bundle `evidence/adr-0013/STEM_Authoritative_Extract_Bundle_v1.0.md` (@ `52e436b`; provenance SHA256 `af94203c…c01566`) governs all dispositions and wording below · master operating prompt v1.2 (`docs/stem-renderer-master-operating-prompt-v1.2.md`, @ `5619605`) governs operation · delta list (`docs/adr-0013-cycle3-audit-delta-list.md`, D-1..D-10) records every reported conflict · coverage matrix v1.0 (`docs/stem-renderer-coverage-matrix-v1.0.md`, @ `81091c6e`) maps domains, probes, fallbacks, and zero-budget fit.

## P1 — Decision summary

1. ADR-0013 remains **PROPOSED on main** (commit `4c699b2`, with the dated corrections note per R-1/X11). The branch separately records acceptance-with-conditions plus a bounded implementation authorization; that status conflict is delta D-4 and is resolved **only** by the approver's decision in P7 — not by this package.
2. What acceptance **would** mean: recorded acceptance of ADR-0013 with explicit scope; the PR #9 merge decision becomes exercisable per the recorded bounded authorization; continuation of the probe matrix (E-5) on the pin under the v1.2 prompt's Phase 0; the Cairo trigger protocol remains as recorded in the proposal.
3. What acceptance **would not** mean: no release or deployment claims (the pure-vector structure blocker recorded at C2-P05 / E-5 P-02..P-03 territory remains an accessibility blocker; the exact-tip baseline remains runner-bound per D-9); no activation of the draft STEM figure contract; no CI changes; no dependency changes beyond the recorded scope; no reversal of any REJECT/DEFER absent its recorded trigger.
4. Evidence level for everything cited here: **RECORDED / NOT-REVERIFIED** on their source tips. None of it is acceptance evidence. The requested decision is recorded in P7.

## P2 — Disposition register (bundle E-3, verbatim, 30 rows)

Per delta D-1, the authoritative register is bundle E-3, reproduced here **verbatim**; where any repository artifact conflicts, this text governs and the conflict is reported in the delta list, never silently patched.

| Tool | Disposition | What it closes | Decision-change trigger |
|---|---|---|---|
| inknertia 0.1.0 (MIT) | ADOPT-PENDING-PROBE | Feynman diagrams, spacetime/Minkowski worldlines, free-body mechanics on the Typst side | P-06 fixture failure |
| typed-physics 0.3.0 (MIT) | ADOPT-PENDING-PROBE | Declaration-derived mechanics/circuit figures with solution consistency | P-05/P-06 failure; behavior diverges from claim |
| cetz-feynman-lite 0.1.0 (MIT) | ADOPT-PENDING-PROBE (secondary) | Feynman backup renderer; exercised only if inknertia fails a fixture | Redundant with inknertia on pass |
| typed-smiles 0.14.0 (MIT) | ADOPT-PENDING-PROBE | SMILES to 2D molecular diagrams in-document | P-07 preset claims unverifiable |
| molchemist 0.1.6 (MIT/BSD-3/Apache-2.0) | ADOPT-PENDING-PROBE | Molfile/SDF/SMILES rendering; byte-identity duty on the pin | P-07 byte-identity fails on 0.15.1 |
| alchemist 0.2.0 (MIT) | DEFER | Skeletal formulas as backup if the Molfile path fails | typed-smiles or molchemist probe failure |
| genotypst 0.12.0 (MIT) | ADOPT-PENDING-PROBE | FASTA/Newick, MSA, sequence logos, genome maps, phylogenetic trees | P-08 fixture failure |
| typshade 0.1.4 (GPL-2.0-only) | REJECT (license) | — (gap recorded as non-claim: TeXshade-style conservation shading) | Project relicenses to a permissive license |
| cetz 0.5.3 + cetz-plot 0.1.4 (LGPL-3.0-or-later) | ADOPT-PENDING-PROBE under RES-1 | Foundation drawing/plotting for all adopted Typst STEM packages | RES-1 reversed by ruling |
| lilaq 0.6.0 (MIT) | ADOPT-PENDING-PROBE | Scientific data plotting in-document | P-05 failure |
| floe 0.2.2 (MIT) | DEFER | Design-system layout toolkit — out of STEM scope | Layout-system rebuild is scheduled |
| schemdraw 0.23 (MIT) | ADOPT-PENDING-PROBE | Circuit schematics, deterministic SVG | P-09 failure |
| pyvista-vector 0.3.0 (MIT) | ADOPT-PENDING-PROBE | 3D meshes to publication vector SVG/PDF | P-09 failure on save_graphic path |
| thermodraw 1.0.0 (MIT) | ADOPT-PENDING-PROBE | Thermal network diagrams; zero runtime dependencies | P-09 failure |
| gatefold 1.0.0 (MIT) | DEFER | Quantum circuit diagrams | First quantum-content intake arrives |
| figworks 0.13.0 (MIT) | DEFER | Publication SVG framework (capability differs from draft) | Pure-SVG circuit path evidenced |
| lcapy 1.27.1 (LGPL-2.1) | REJECT (license + LaTeX chain) | — | Relicense and pure-Python output path |
| rdkit 2026.9.3 (BSD-3-Clause) | ADOPT-PENDING-PROBE | 2D molecular depiction, grids, scaffold highlighting; SVG | P-09 failure |
| xenopict 0.3 (GPL-3.0) | REJECT (license) | — (property-shading gap recorded) | Relicense to permissive |
| MolPic / WikiMolGen | REJECT (no verifiable package / non-commercial) | — | PyPI package with permissive license appears |
| rdkit-dof 0.3.0 (MIT) | DEFER (opt-in aesthetic) | Depth-of-field molecule images | Owner requests the effect |
| biopython 1.89 (Biopython License) | ADOPT-PENDING-PROBE | Bio.Phylo trees; GenomeDiagram linear/circular maps | P-09 failure |
| iplotx 1.9.0 (MIT) | ADOPT-PENDING-PROBE | Universal tree/network rendering incl. Biopython inputs | P-09 failure |
| dna-features-viewer 3.1.5 (MIT) | ADOPT-PENDING-PROBE | Sequence annotation maps, SVG | P-09 failure |
| PhyloGeoPlot 0.1.5 (MIT) | DEFER | Phylo + geographic overlays | First geographic phylo intake |
| cnsplots 0.8.0 (BSD-3-Clause) | ADOPT-PENDING-PROBE (primary) | Cell/Nature/Science figure styles; significance annotations | P-09 failure |
| paperplot 0.4.6 (unverifiable) | REJECT (license unverifiable) | — | License metadata + live repository appear |
| pltx 0.4.0 (Apache-2.0) | DEFER | — (preset claims withdrawn) | Preset capabilities evidenced |
| oxford-matplotlib-theme 1.0.0 (MIT) | DEFER | Oxford-styled theme | Institutional branding request |
| matplotlib 3.11.2 (PSF) / pyvista 0.49.3 (MIT) | ADOPT (foundation) | Plotting and 3D foundation; save_graphic() for vector SVG | Version drift breaks baseline |

ADOPT-PENDING-PROBE means probe authorization only; it is not implementation approval.

## P3 — Probe matrix (bundle E-5, verbatim) and recorded evidence (per delta D-10)

Bundle E-5 pass criteria, verbatim:

| # | Probe | Pass criterion |
|---|---|---|
| P-01 | typst --version on the pin | Reports exactly 0.15.1; CI asserts equality; any drift fails |
| P-02 | ua-1 negative control: compile a document with one image lacking alt, --pdf-standard ua-1 | Compilation FAILS with an alt/UA-1 error (verified Typst behavior) |
| P-03 | Positive controls: figure(alt:), image(alt:), math.equation alt under ua-1 | All three compile and produce a tagged PDF |
| P-04 | Determinism: compile the same source twice; then with a fixed metadata date if supported | Byte-identical outputs, or recorded downgrade to content-identical determinism |
| P-05 | Import smoke test: each adopted Typst package imports and its minimal example compiles on 0.15.1 | 12/12 adopted-package examples compile without warnings that change output |
| P-06 | inknertia feynman / spacetime / newtonian fixture figures | Three fixtures render; SVG/PNG sidecars written; alt present |
| P-07 | typed-smiles journal presets and molchemist byte-identity claims | Preset names claimed in Section 5.2 exist in the shipped API; molchemist output byte-identical across two runs; SDF/SMILES fixtures render |
| P-08 | genotypst FASTA / Newick / MSA / genome map / phylo tree fixtures | Five fixtures render on the pin |
| P-09 | Python SVG fixtures: schemdraw circuit; RDKit molecule; Bio.Phylo tree; iplotx tree; dna-features-viewer map; cnsplots styled plot; pyvista-vector mesh; thermodraw network | Eight fixtures render valid SVG (signature check passes); alt strings recorded |
| P-10 | Offline probe: full build with network disabled after cache warm | Build succeeds using cached packages; no network syscalls in log |
| P-11 | License register sweep | Every entry recorded; zero rejected-license imports in the tree |
| P-12 | Baseline count confirmation on tip | Exact test count logged before and after; unchanged |

Per delta D-10, the bundle E-5 numbering and the Cycle-2 probe-plan numbering collide; the authoritative disambiguation is coverage matrix v1.0 §6, consumed here:

| Cycle-2 evidence (C2-Pxx; RECORDED / NOT-REVERIFIED) | Maps to E-5 | Result |
|---|---|---|
| C2-P01 lilaq 0.6.0 smoke | P-05 (partial — lilaq only) | PARTIAL PASS (compile + repeat identity, limited fixture) |
| C2-P02 schemdraw 0.23 minimal-fixture byte identity | P-09 (partial — schemdraw fixture only) | PARTIAL PASS (that fixture/environment only) |
| C2-P03 RDKit 2026.9.3 smoke (valid + invalid SMILES) | P-09 (partial — RDKit fixture only) | PARTIAL PASS |
| C2-P04 cnsplots licence/dependency preflight | P-11 territory + P-09 precondition | **NEGATIVE** — resolved chain rejected without install or render (LGPL-2.1-or-later `libquadmath` inside SciPy 1.17.1 wheel chain; 32/63 distributions without licence metadata) → D-2 |
| C2-P05 alt/UA-1 compile controls + PDF structure inspection | P-02 + P-03 | Negative control FAILS compile as required (verified); positive controls PASS compile; pure-vector structure blocker recorded (`/Alt` present, `/K []` empty, no `/Pg`) — accessibility blocker, not a pass |
| — | P-01 / P-04 / P-06 / P-07 / P-08 / P-09 (full) / P-10 / P-11 (full) / P-12 | NOT RUN on the current tip; P-12's standing count (318/317/1 skip) is RECORDED / NOT-REVERIFIED on `arena/e2fdb779-uape @ c181903` (D-9) and is never current-tip evidence |

None of this is acceptance evidence. All probe reports from acceptance forward MUST use the E-5 numbering and cite Cycle-2 evidence as C2-Pxx.

## P4 — R-1 ruling and RES rulings (bundle R-1 + E-4, verbatim)

**R-1 ruling (2026-12-19):** (1) the pin is Typst **0.15.1**; the string "0.15.2" names a version that does not exist; audit check A1 and the grep-sweep pattern remain enforceable as written. (2) Repository artifacts recording the draft-era pin carry dated corrections notes — never silent edits. (3) The executor's handling (pin unchanged, conflict labeled) is endorsed. (4) Standing meta-rule: version constants are verified same-day against the official release history on probe day; any future bump requires a fresh P-01 probe and a recorded re-baseline. (Same-day re-verification, fetched 2026-12-19: compiler v0.15.1 remains latest — delta D-7.)

**ADR-0013-RES-1 — LGPL interpretation (CeTZ chain).** The constraint 'no LGPL chain' is interpreted to govern code linked or embedded into distributed software artifacts. Typst packages are source-level build inputs interpreted at compile time; the emitted PDF is an output document, not a linked derivative of the library, in the same way TeX or GCC output is not governed by the toolchain's license. Adopting cetz 0.5.3 and cetz-plot 0.1.4 (LGPL-3.0-or-later) is therefore permitted under a mandatory attribution register, and the owner MUST obtain an explicit policy ruling before this interpretation is relied on in any regulatory context. Trigger for reversal: an explicit legal ruling that build-time source interpretation counts as linking.

**ADR-0013-RES-2 — Journal-figure primacy.** cnsplots 0.8.0 (BSD-3-Clause) is the sole primary journal-figure library because it is the only Cell/Nature/Science-style candidate with a verifiable license. Both-with-a-rule operation (cnsplots plus paperplot) is withdrawn because paperplot's license is unverifiable. Trigger for reversal: paperplot publishes license metadata and a live repository.

**ADR-0013-RES-3 — Circuit primacy.** schemdraw 0.23 (MIT) is the primary circuits renderer. lcapy is rejected on license (LGPL-2.1) and on its LaTeX/circuitikz output chain; figworks is deferred because its claimed VecWire capability is not evidenced and its circuit path is CircuiTikZ (LaTeX). Trigger for reversal: figworks evidences a pure-Python deterministic SVG circuit path.

## P5 — Corrections register (bundle E-2, verbatim, C1–C12)

| # | Draft claim | Verified record (2026-12-19) | Effect |
|---|---|---|---|
| C1 | Typst pinned at 0.15.2 | 0.15.2 does not exist; latest stable is 0.15.1 (2026-07-17) | Pin re-baselined to 0.15.1; P-01 asserts it |
| C2 | In-language try/catch placeholder | No try/catch in Typst scripting; assert/panic/build-time errors only | Fallback re-engineered as harness preflight + document-layer alt (Section 9) |
| C3 | typshade usable | License is GPL-2.0-only | REJECTED under license gate; genotypst (MIT) covers the domain with a recorded capability gap |
| C4 | xenopict is MIT | License is GPL-3.0 | REJECTED; RDKit depiction is the primary path |
| C5 | lcapy listed as Python physics option | LGPL-2.1; output is circuitikz LaTeX | REJECTED (license + LaTeX chain); schemdraw is the circuits primary |
| C6 | MolPic: name/SMILES to figures | Not on PyPI; no licensable package | REJECTED (no verifiable artifact) |
| C7 | WikiMolGen listed without license | PolyForm Noncommercial 1.0.0; GitHub-only | REJECTED (non-commercial, unpackaged) |
| C8 | paperplot as co-primary journal figures | No license metadata; dead homepage; unmaintained since 2023-12 | REJECTED; cnsplots chosen as sole primary |
| C9 | pltx has Nature/LaTeX presets | Apache-2.0 ROC/confusion helpers; presets not found | DEFERRED; capability claim withdrawn until evidenced |
| C10 | figworks provides VecWire circuit schematics | figworks 0.13.0 exists (MIT) but VecWire not found; CircuiTikZ/LaTeX path | DEFERRED; circuits primary is schemdraw |
| C11 | pyvista-vector via export_svg | pyvista 0.49.3 has no export_svg; vector SVG via Plotter.save_graphic() | Probe and implementation use save_graphic() |
| C12 | CeTZ family treated as MIT-neutral | cetz and cetz-plot are LGPL-3.0-or-later; every STEM package builds on CeTZ | ADR-0013-RES-1 interpretation adopted; attribution register mandated |

## P6 — Scope statement template (completed only in P7)

**Decision:** [accept / accept with conditions / reject / return for revision]
**In scope:** [candidate IDs/names, versions, domains; probe IDs authorized]
**Out of scope:** renderer implementation beyond the recorded scope; runtime dependency changes; contract activation; CI changes; fonts; any rejected/deferred candidate unless individually listed with explicit rationale.
**Opt-in flags:** [as recorded; default path stays byte-identical — E-1 opt-in rule]
**Pin and environment:** [compiler pin 0.15.1; supported Python pin; platform; offline snapshot identity]
**Conditions / limits:** [licence, determinism, accessibility, offline, data retention; the pure-vector structure blocker remains a release gate]
**Evidence required for next gate:** [E-5 probe IDs with Definition of Done; exact-tip baseline VERIFIED per D-9 discipline]

## P7 — Approval block (RECORDED 2026-12-19 — see header amendment note)

- Name: Repository owner (kvrstudies-droid), per explicit directive in the Field Deployment mission brief, 2026-12-19
- Role / authority basis: repository owner; the brief directs verbatim: "Update the Gate decision record to reflect the corrected evidence. Do NOT silently bypass the Gate — document the approval so the audit trail is clean. Move ADR-0013 from PROPOSED to ACCEPTED for the eligibility correction only; admission decisions remain per-renderer." Recorded on the owner's behalf by the Field Deployment Engineer of record (no self-approval of scope beyond the brief's words is claimed).
- Decision (ACCEPT / ACCEPT WITH CONDITIONS / REJECT / RETURN FOR REVISION): **ACCEPT WITH CONDITIONS — eligibility correction only**
- In-scope candidates, versions, and conditions: the eligibility reclassification of `docs/adr-0013-amendment-eligibility-2026-12-19.md` §2 (lilaq 0.6.0, fletcher 0.6.0, genotypst 0.12.0 flagged, alchemist 0.2.0, neural-netz 0.3.0, finite 0.5.1, circuiteria 0.2.1, zap 0.6.0, quill 0.8.0, chronos 0.3.0, rivet 0.3.1, diagraph 0.3.8, simple-plot 1.2.0, commute 0.3.0, truthfy 0.6.0, inknertia 0.1.0, typed-physics 0.3.0, cetz-feynman-lite 0.1.0, typed-smiles 0.14.0, molchemist 0.1.6, cetz 0.5.3 + cetz-plot 0.1.4 under RES-1 + attribution register, schemdraw 0.23, rdkit 2026.9.3) with the observed licence evidence and C-A1/C-A2 corrections; plus the bounded implementation scope of the brief (renderer registry, shared semantic IR, plugin mechanism, arena-first Typst and sandboxed-Python dialects with the existing fallback/audit backbone, admission harness, packaging verification). Conditions: `eligibility != admission != shipment`; no default-runtime additions; three active paths byte-stable; rule 3–10 of the brief's Non-Negotiable Rules enforced. energy-dia 0.1.0 (GPL-3.0-or-later) and bone 0.1.0 (MPL-2.0) remain NOT ELIGIBLE on fetched evidence.
- D-2 resolution (cnsplots: licence-clean dependency resolution / RES-1-class recorded interpretation / alternative primary / defer): **RES-1-class recorded interpretation for aggregation vs linking, as recorded in AMD-1 §1.5; cnsplots itself remains DEFER (register disposition preserved; its resolved chain evidence is not re-litigated here).**
- D-4 resolution (PR #9 merge decision; main-vs-branch acceptance-status conflict): **Not exercised by this approval; PR #9 merge remains a separate recorded decision. Acceptance-status conflict resolved as: main ADR-0013 = ACCEPTED-for-eligibility-correction only (AMD-1); implementation scope = this branch's recorded scope.**
- D-10 acknowledgment (E-5 numbering authoritative; Cycle-2 evidence consumed via the coverage-matrix §6 mapping): **Acknowledged — E-5 numbering remains authoritative for all probe reports.**
- Grade-version dimension (supply grade-band definitions or waive — coverage matrix v1.0 §3 records it UNDEFINED-BY-SOURCE): **Waived for this cycle (stays UNDEFINED-BY-SOURCE; no grade bands invented).**
- Date (UTC): 2026-12-19
- Signature / approval reference: owner directive recorded in the Field Deployment mission brief (2026-12-19), transcribed into this block by the Field Deployment Engineer of record on branch `arena/b2f3179e-uape`; amendment of record `docs/adr-0013-amendment-eligibility-2026-12-19.md` (ADR-0013-AMD-1).

**Standing note:** this block is completed ONLY by the designated approver. The Cycle-3 run leaves it blank — no self-approval, no implicit scope. Until signed: ADR-0013 remains PROPOSED, the runner remains silent, and PR #9 remains unmerged.

## Rollback

If an accepted probe reveals an unacceptable licence chain, nondeterminism without a viable control, inaccessible output, online-only behavior, or regression risk: stop the candidate, preserve logs, mark REJECT/DEFER with evidence, remove probe-only staged artifacts only through ordinary reviewed changes, and retain the production baseline untouched. No existing accepted system behavior changes in this phase.

## Non-claims and token sweep (this file)

- Nothing here authorizes implementation beyond a signed P7 scope; no release or complete-PDF/UA claim; no claim that any unprobed candidate works; no reversal of REJECT/DEFER absent recorded triggers; no grade-band mapping is invented (coverage matrix §3 UNDEFINED-BY-SOURCE). The v1.2 gate text (§ Authority, gate 3) remains binding.
- Token occurrences are classified: "0.15.2" occurs only inside the quoted bundle E-2 corrections table (mandated correction wording — authorized context per D-3); `try(` and `export_svg` — absent (the pyvista vector path is named only as `save_graphic()`, C11); rejected-tool tokens (typshade, xenopict, lcapy, MolPic, WikiMolGen, paperplot) occur only inside the verbatim E-3/E-2 register quotation in REJECT/DEFER meaning (authorized register context per E-6); "SVG alone is accessible" claims — absent (E-7 standing non-claim).