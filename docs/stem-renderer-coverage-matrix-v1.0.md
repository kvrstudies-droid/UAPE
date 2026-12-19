# STEM Renderer Coverage Matrix — v1.0 (Cycle 3, MOP-STEM-C3)

**Doc ID:** STEM-COV-MAT-v1.0 · **Date:** 2026-12-19 UTC · **Status:** REPORT — documentation-only. Gate CLOSED: this matrix authorizes no implementation, no probe execution, no dependency change; ADR-0013 remains PROPOSED and the runner remains silent until the Cycle-3 acceptance package v2 approval block (P7) is signed by the designated approver.
**Supersedes:** nothing (first issue). Consumed by: the Cycle-3 acceptance package v2 (§P3, per delta D-10). Companion artifacts: `docs/stem-renderer-master-operating-prompt-v1.2.md` (@ `5619605`), `docs/adr-0013-cycle3-audit-delta-list.md` (D-1..D-10), `docs/stem-academic-renderer-landscape-2026-12-19.md` and `docs/stem-renderer-landscape-zero-budget-2026-12-19.md` (replicated to main per D-5), `docs/adr-0013-cairo-prerequisite-proposal.md` + `docs/adr-0013-cairo-disposition-appendix.md`.
**Sole disposition authority:** `evidence/adr-0013/STEM_Authoritative_Extract_Bundle_v1.0.md` (@ `52e436b`; provenance SHA256 `af94203c…c01566`). Where any repository artifact conflicts with the bundle, the bundle governs and the conflict is reported in the delta list (D-1..D-10) — never silently patched.

## 1. Method (adversarial, falsifiable)

1. Every disposition, version, and licence in §2 is quoted or strictly derived from the bundle E-3 per-tool register (verbatim, 30 rows). No new candidate, no new fact, no paraphrase of dispositions.
2. Probe coverage uses the bundle E-5 matrix numbering (P-01..P-12). Recorded Cycle-2 evidence uses the Cycle-2 probe-plan numbering; per delta D-10 the two numberings collide and are disambiguated here as **C2-Pxx → E-5** (§6). All recorded evidence is RECORDED / NOT-REVERIFIED and is not acceptance evidence.
3. Fallback paths restate the normative two-layer model (v1.2 § Phase 3, correction C2) and the five-tier architecture (zero-budget landscape § 7.2, replicated on main) without inventing new tiers or new authorized substitutions.
4. Zero-budget fit is assessed against bundle E-1 (no paid dependency; no cloud in the build path; GPL/LGPL entry only under ADR-0013-RES-1) and the zero-budget landscape § 6 topology.
5. Every cell names its anchor (E-x / RES-x / C2-Pxx / D-x / C-x). A cell is falsified by any committed artifact that contradicts its anchor; contradictions MUST be reported as new deltas (ingestion rule 1), and this matrix is then revised as v1.1 with the delta named.

## 2. Domain × renderer coverage matrix (E-3 verbatim dispositions)

Legend: **APP** = ADOPT-PENDING-PROBE (probe authorization only; not adoption — cycle-2 package P2, bundle E-3). Domains follow the instruction of record: physics, chemistry, biology, technology, mathematics, reasoning, verbal/non-verbal reasoning, statistics. Rows 15–17 are documented gaps (no E-3 row exists — § 3).

| # | Instruction domain | E-3 tool — verbatim disposition | Probe coverage (E-5) | Recorded evidence (C2-Pxx) | Fallback path (§4) | Zero-budget fit |
|---|---|---|---|---|---|---|
| 1 | Physics — Feynman / spacetime / mechanics | inknertia 0.1.0 (MIT) — APP · typed-physics 0.3.0 (MIT) — APP · cetz-feynman-lite 0.1.0 (MIT) — APP (secondary) | P-06 (three fixtures) NOT RUN | none | ladder | OK — MIT |
| 2 | Physics — thermal networks | thermodraw 1.0.0 (MIT) — APP | P-09 fixture NOT RUN | none | ladder | OK — MIT |
| 3 | Physics — quantum circuits | gatefold 1.0.0 (MIT) — DEFER (trigger: first quantum-content intake) | none scheduled | none | refusal path LCC-INTAKE-004 until intake arrives | OK — MIT (deferred) |
| 4 | Technology — electrical circuits | schemdraw 0.23 (MIT) — APP (**primary per RES-3**) · figworks 0.13.0 (MIT) — DEFER · lcapy 1.27.1 (LGPL-2.1) — REJECT (license + LaTeX chain) | P-09 fixture NOT RUN as matrix | C2-P02 PARTIAL (minimal-fixture byte identity) | ladder; circuit secondary = schemdraw only if not the failed primary | OK — MIT |
| 5 | Chemistry — structures/reactions | rdkit 2026.9.3 (BSD-3-Clause) — APP · typed-smiles 0.14.0 (MIT) — APP · molchemist 0.1.6 (MIT/BSD-3/Apache-2.0) — APP · alchemist 0.2.0 (MIT) — DEFER · xenopict 0.3 (GPL-3.0) — REJECT (license) · MolPic / WikiMolGen — REJECT · rdkit-dof 0.3.0 (MIT) — DEFER (opt-in aesthetic) | P-07 (presets + byte-identity) NOT RUN; P-09 fixture NOT RUN as matrix | C2-P03 PARTIAL (RDKit smoke; invalid-SMILES negative) | ladder; molecule secondary = RDKit only for a valid molecular graph | OK — BSD-3/MIT; no runtime network fetch (E-1) |
| 6 | Biology — sequences / phylogeny / genome maps | genotypst 0.12.0 (MIT) — APP (D-1: repo WASM licence review recorded LGPL-3.0-or-later in `tree.wasm`; bundle register governs, licence review remains recorded evidence — approver decides) · biopython 1.89 (Biopython License) — APP · iplotx 1.9.0 (MIT) — APP · dna-features-viewer 3.1.5 (MIT) — APP · PhyloGeoPlot 0.1.5 (MIT) — DEFER · typshade 0.1.4 (GPL-2.0-only) — REJECT (license) | P-08 (five fixtures) NOT RUN | none | ladder; no independently validated secondary → semantic text/table → చిత్తు పఠం placeholder | OK — MIT; Biopython licence chain noted (D-1) |
| 7 | Mathematics — scientific data plots | lilaq 0.6.0 (MIT) — APP · matplotlib 3.11.2 (PSF) — ADOPT (foundation) | P-05 (import smoke per adopted package) PARTIAL | C2-P01 PARTIAL (lilaq compile + repeat identity, limited fixture) | ladder; data-plot secondary = Matplotlib | OK — MIT/PSF |
| 8 | Statistics — journal figures | cnsplots 0.8.0 (BSD-3-Clause) — APP (**primary per RES-2**) · paperplot 0.4.6 — REJECT (license unverifiable) · pltx 0.4.0 (Apache-2.0) — DEFER · oxford-matplotlib-theme 1.0.0 (MIT) — DEFER | P-09 fixture NOT RUN | C2-P04 **NEGATIVE** (resolved chain rejected without install/render: LGPL-2.1-or-later `libquadmath` inside SciPy 1.17.1 wheel chain; 32/63 distributions without licence metadata) → **D-2 OPEN TENSION** | until D-2 resolves: Matplotlib foundation + semantic table → చిత్తు పఠం; the cnsplots path is NOT exercisable | OK with OPEN TENSION — approver decision required (licence-clean resolution or RES-1-class recorded interpretation) |
| 9 | Technology — 3D / engineering meshes | pyvista-vector 0.3.0 (MIT) — APP (D-1: ADR §1 records DEFER for native mass; bundle governs) · pyvista 0.49.3 (MIT) — ADOPT (foundation); vector path = `save_graphic()` per C11 | P-09 fixture (save_graphic path) NOT RUN | none | ladder; no validated secondary → semantic text → చిత్తు పఠం | OK — MIT; native-mass caveat recorded (D-1) |
| 10 | Cross-cutting — foundation drawing/plotting (Typst side) | cetz 0.5.3 + cetz-plot 0.1.4 (LGPL-3.0-or-later) — APP **under RES-1** (mandatory attribution register) | P-05 applies when adopted | C2-P05 structure finding applies to pure-vector output | the foundation is itself the in-document drawing surface; shape-only alt-structure blocker applies | OK with DUTY — LGPL-3.0-or-later attribution register mandatory (RES-1); zero monetary cost |
| 11 | Native typesetting (math / text / tables) | Typst native — compiler pin 0.15.1 (bundle E-1; no package) | P-01 duty PENDING in-repo run (same-day verification recorded, D-7); P-02/P-03 via C2-P05 | C2-P05 (negative control FAILS compile as required — verified; positive controls PASS compile) | native text/table IS the tier-3 semantic fallback for every domain | OK — no package cost |
| 12 | Reasoning — formal logic / proof layouts | **— no E-3 row (documented gap)** | — | none | native text/equations; landscape leads (curryst, frederic, fletcher; SymPy/Z3/PySAT) are NON-adopted research leads (zero-budget landscape § 5.1) | OK (native only) — no adopted renderer |
| 13 | Reasoning — verbal & non-verbal (assessment) | **— no E-3 row (documented gap)** | — | none | validated item schemas + deterministic primitives (zero-budget landscape § 5.2/§ 5.3); refusal path LCC-INTAKE-004; no answer-key generation by renderer | OK (native only) |
| 14 | Cross-cutting — layout toolkit | floe 0.2.2 (MIT) — DEFER (out of STEM scope) | — | none | n/a | OK (deferred) |

**Per-domain reading notes (anchors):** row 4 and row 8 primacy rest on RES-3 and RES-2 verbatim (bundle E-4; restated in v1.2 § Rulings). Rows 6 and 9 carry the D-1 register conflicts; the bundle text governs while the repo licence/mass reviews remain recorded evidence — the approver decides (package v2, P5/P7). Row 8's exercisability is gated by D-2. Row 10's RES-1 interpretation carries the reversal trigger "an explicit legal ruling that build-time source interpretation counts as linking" and the duty to obtain an explicit policy ruling before regulatory reliance.

## 3. The grade-version (年级版本) dimension — recorded information gap

No committed artifact defines academic grade bands (年级) or grade-version variants: the bundle (E-1..E-9), ADR-0013, the v1.2 operating prompt, and both landscape documents enumerate tools, versions, licences, probes, and domains — not grade bands. The "version" dimension of the instruction of record is satisfied by the E-3 verbatim per-tool version pins (column "E-3 tool"). The grade-band dimension is therefore recorded as **UNDEFINED-BY-SOURCE**: per the Phase 6 service rules (bundle E-8: the pipeline never guesses content; unsupported domain → refusal with nearest supported domain, LCC-INTAKE-004), this matrix MUST NOT invent a grade-band mapping. If the owner supplies grade-band definitions (or an approver waives the dimension), a v1.1 of this matrix will map them per row with per-row falsifiability anchors. This is a documented information gap, not a silent omission.

## 4. Fallback path specification (normative references; no new tiers invented)

**Two layers (v1.2 § Phase 3 — correction C2):**
- **Layer 1 — harness preflight (before compilation):** resolve and hash every input; verify existence, size, and signature; classify placeholders; validate content schema and figure metadata. No runtime fetch. Exactly one useful human-written alternative description per semantic figure via `figure(alt:)` or `image(alt:)` under the single-semantic-unit rule; empty, generic, duplicated, or fabricated descriptions fail.
- **Layer 2 — per-figure recovery (outside the compiler):** labelled placeholder + structured diagnostic; raw exception text never enters the document. Where the manifest declares exact slot dimensions, the placeholder is the dimensioned reservation — a reader-visible box drawn at exactly those width/height, marked "FIGURE PENDING — MANUAL INSERTION" with the stable figure ID (the చిత్తు పఠం / "RUFF IMAGE" fallback). Without declared dimensions the build **fails closed** rather than guessing a size. Any placeholder-bearing build is degraded (`BookBuildResult.degraded`) and MUST NOT be promoted as clean release output. Document-level failures remain fatal.

**Five tiers (zero-budget landscape § 7.2, replicated on main):** 1 primary renderer → 2 compatible alternate renderer (only with independent equivalence evidence) → 3 semantic textual alternative (exact source facts) → 4 dimension-preserving draft/placeholder (చిత్తు పఠం) → 5 document-level failure (abort; atomically retain last known-good output).

**Authorized tier-2 substitutions (evidence-bounded):** data plot → Matplotlib (foundation ADOPT); circuit → schemdraw only if it is not the failed primary; molecule → RDKit only for a valid molecular graph. No other cross-domain substitution is authorized; a generic chart package cannot replace a molecular or proof-diagram engine. Raster/vector conversion is a format-conversion path only — it never repairs semantic loss and is never the semantic fallback.

## 5. Zero-budget statement (MOE&FDE UNDER ZERO BUDGET)

Every renderer named in §2 is free and open-source at its pinned version; no paid dependency and no cloud service in the build path (bundle E-1). Compliance costs that remain (zero monetary cost): the RES-1 attribution register for the CeTZ chain; a licence-clean dependency resolution for cnsplots before any use (D-2); the offline package snapshot and no-runtime-network-fetch duties (P-10); and the Cairo/Pycairo native prerequisite, handled per `docs/adr-0013-cairo-disposition-appendix.md` (PROPOSED; auxiliary-sandbox availability recorded as D-8, neither trigger condition satisfied). "Zero budget" does not mean zero compute, storage, maintenance, review, or domain validation (zero-budget landscape § 1).

## 6. Probe coverage summary — C2-Pxx → E-5 mapping (per delta D-10)

| Cycle-2 evidence (C2-Pxx; RECORDED / NOT-REVERIFIED) | Maps to E-5 | Result | Anchor |
|---|---|---|---|
| C2-P01 lilaq 0.6.0 smoke | P-05 import smoke (partial — lilaq only) | PARTIAL PASS (compile + repeat identity, limited fixture) | `evidence/adr-0013/cycle2-probe-run-2026-12-19.md` (branch); D-10 |
| C2-P02 schemdraw 0.23 minimal-fixture byte identity | P-09 (partial — schemdraw fixture only) | PARTIAL PASS (byte-identical in that fixture/environment only) | same |
| C2-P03 RDKit 2026.9.3 smoke (valid + invalid SMILES) | P-09 (partial — RDKit fixture only) | PARTIAL PASS | same |
| C2-P04 cnsplots licence/dependency preflight | P-11 territory (licence register) + P-09 precondition | **NEGATIVE** — resolved chain rejected without install or render | same + `cnsplots-resolution-summary.json`; D-2 |
| C2-P05 alt/UA-1 compile controls + PDF structure inspection | P-02 (negative control) + P-03 (positive controls) | Negative control FAILS compile as required (verified); positive controls PASS compile; pure-vector structure blocker recorded (`/Alt` present, `/K []` empty, no `/Pg`) — accessibility blocker, not a pass | same |
| — (not run) | P-01 version-on-pin duty | PENDING in-repo run; same-day release verification recorded (compiler v0.15.1 latest, D-7) | delta list D-7 |
| — (not run) | P-06 / P-07 / P-08 fixtures | NOT RUN | bundle E-5 |
| — (not run) | P-09 full eight-fixture matrix | NOT RUN (partials above only) | bundle E-5 |
| — (not run) | P-10 offline · P-11 full sweep · P-12 baseline-on-tip | NOT RUN; baseline count 318/317/1 skip is RECORDED on `arena/e2fdb779-uape @ c181903` — never current-tip evidence (D-9) | delta list D-9 |

## 7. Open items requiring an approver decision

1. **D-2** — cnsplots RES-2 primacy vs the LGPL-in-resolved-chain preflight negative (row 8).
2. **D-4** — branch implementation event `d9216bf` / PR #9 merge decision; main-vs-branch acceptance-status conflict.
3. **D-10** — probe-plan label collision; adopt E-5 numbering going forward; treat Cycle-2 evidence as mapped per §6.
4. **Grade-band definitions absent** (§3) — supply definitions or waive the dimension.
5. **ADR-0013 acceptance + scope** — Cycle-3 acceptance package v2, P7 (intentionally blank).

## 8. Falsifiability anchors (what would change this matrix)

- E-5 P-06/P-07/P-08/P-09 fixtures rendering on the pin would upgrade rows 1/5/6/4/8/9 from UNPROBED/PARTIAL to PROBED (full verification duties still apply).
- A licence-clean cnsplots dependency resolution, or a RES-1-class recorded interpretation, would open row 8's primary path (D-2).
- paperplot publishing licence metadata and a live repository fires RES-2's recorded reversal trigger.
- figworks evidencing a pure-Python deterministic SVG circuit path fires RES-3's recorded reversal trigger.
- An explicit legal ruling that build-time source interpretation counts as linking reverses RES-1.
- Any committed artifact contradicting a cell's anchor MUST be reported as a new delta (ingestion rule 1); this matrix is then revised as v1.1 with the delta named.

## 9. Token sweep (this file)

- `0.15.2` — absent (version references use "compiler pin 0.15.1" or the D-7 pointer; the PyPI binding is referenced as "the pinned binding" without the token).
- `try(` — absent. `export_svg` — absent (the pyvista vector path is named only as `save_graphic()`, per C11).
- Rejected-tool tokens (typshade, xenopict, lcapy, MolPic, WikiMolGen, paperplot) — occur ONLY inside verbatim E-3 register quotation in REJECT/DEFER meaning (authorized register context per bundle E-6).
- "SVG alone is accessible" claims — absent; the SVG-alone non-claim is standing (E-7).
- TODO / FIXME / XXX / undefined / NaN — absent.