# MOP-STEM-AUTH-EXTRACT v1.0 — Authoritative Text Supply Bundle (STEM Renderer Program)

**Issued:** 2026-12-19 · **Issuer:** architecture side (MOE Governance Series)
**Purpose:** supplies, as text artifacts, the authoritative wording the Cycle 2 report-back flagged as unavailable — the ADR-0013-RES rulings, the per-tool disposition register (Table 8), and the corrections register (C1–C12) — and closes the Typst-pin conflict (R-1) with fresh authoritative evidence.
**Provenance:** all E-sections below are extracted **verbatim** from `STEM_Renderer_Master_Operating_Prompt_v1.0.docx` (MOP-STEM-001 v1.0-F, evidence snapshot 2026-12-19), SHA256 `af94203c7518ab57ce3549c98c8379fd1ea669a2e731b9af809a0ae2c0c01566`. Table numbers cited are the v1.0-F document's own numbers.

**Ingestion rules (RFC 2119):**
1. Where a repository artifact conflicts with this bundle, the bundle text governs; the conflict MUST be reported, never silently patched.
2. Replace every field previously labeled "authoritative wording unavailable" with the bundle text verbatim (copy, do not paraphrase).
3. Any delta discovered between the bundle and a v1.1/v1.2 clause is fixed in the document, with the delta named in the audit report.
4. This bundle is a documentation input; it authorizes no probe execution and does not open the ADR-0013 gate.

---

## R-1 — Typst pin conflict: RESOLVED (recorded 2026-12-19)

**Conflict:** the Cycle 2 report-back states that the supplied directives assert Typst 0.15.1 ("0.15.2 does not exist") while the repository's ADR and evidence record 0.15.2.

**Authoritative evidence (fetched 2026-12-19, official sources):**

| Fact | Value | Source | Level |
|---|---|---|---|
| Latest Typst release | **v0.15.1, released 2026-07-17** (commit `9dfd3a0`), marked "Latest" | github.com/typst/typst/releases | FETCHED |
| Release sequence | 0.15.1 (2026-07-17) → 0.15.0 (2026-06-15) → 0.15.0-rc.1 (2026-06-09) → 0.14.2 (2025-12-12) → 0.14.1 (2025-12-03) → 0.14.0 (2025-10-24) → 0.13.1 (2025-03-07) → 0.13.0 (2025-02-19) | github.com/typst/typst/releases | FETCHED |
| 0.15.2 existence | **No 0.15.2 tag, release, or changelog entry exists** | github.com/typst/typst/releases; typst.app/docs/changelog/ | FETCHED |

**Ruling:**
1. The v1.0-F register is correct and current: **the pin is Typst 0.15.1**; the string `0.15.2` names a version that does not exist. Audit check A1 and grep-sweep pattern `0.15.2` remain enforceable as written.
2. The repository ADR/evidence recording 0.15.2 carries the **draft-era pin that correction C1 already reversed**. It is stale evidence, not a competing authority. The repository MUST record a dated corrections note on that ADR/evidence entry — "pin 0.15.2 is the draft error reversed by C1 (MOP-STEM-001 v1.0-F §5.5); authoritative source: github.com/typst/typst/releases, fetched 2026-12-19" — not a silent edit, per the v1.0-F rule that reversals go through recorded correction, never silent edits.
3. The executor's handling is endorsed: leaving the pin unchanged and labeling the conflict was the correct action.
4. Standing meta-rule: version constants are verified same-day against the official release history on probe day; any future 0.15.x bump requires a fresh P-01 probe and a recorded re-baseline.

---

## E-1 — Core constants (v1.0-F §4, Table 4 — selected rows, verbatim)

| Constraint | Value / rule | Verification duty |
|---|---|---|
| Typst pin | 0.15.1 (released 2026-07-17); 0.15.2 does not exist — pin re-baselined | P-01 probe prints version; CI asserts equality |
| PDF standard | Distribution builds compile with --pdf-standard ua-1 (verified supported value) | P-02 negative control: missing alt fails the build |
| Contracts | CWC-1.0.0, FA-1.0.0, LCC-1.0.0, VCC-1.0.0; ADR-0002..0012 untouched architecturally | Grep sweep: no contract version strings changed |
| License gate | No paid dependency; no cloud in the build path; GPL/LGPL entry only under ADR-0013-RES-1 | License register sweep on every dependency change |
| Rejected set | typshade, xenopict, lcapy, WikiMolGen, MolPic, paperplot stay out of the graph | Grep sweep: zero imports of rejected tools |
| Opt-in rule | Any renderer that changes default output ships behind a flag; default path stays byte-identical | Baseline byte-compare on the golden corpus |

## E-2 — Corrections register C1–C12 (v1.0-F §5.5, Table 6 — verbatim)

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

## E-3 — ADR-0013 per-tool disposition register (v1.0-F §7, Table 8 — verbatim, 30 rows)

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

## E-4 — ADR-0013 rulings RES-1..RES-3 (v1.0-F §7 — verbatim)

**ADR-0013-RES-1 — LGPL interpretation (CeTZ chain).** The constraint 'no LGPL chain' is interpreted to govern code linked or embedded into distributed software artifacts. Typst packages are source-level build inputs interpreted at compile time; the emitted PDF is an output document, not a linked derivative of the library, in the same way TeX or GCC output is not governed by the toolchain's license. Adopting cetz 0.5.3 and cetz-plot 0.1.4 (LGPL-3.0-or-later) is therefore permitted under a mandatory attribution register, and the owner MUST obtain an explicit policy ruling before this interpretation is relied on in any regulatory context. Trigger for reversal: an explicit legal ruling that build-time source interpretation counts as linking.

**ADR-0013-RES-2 — Journal-figure primacy.** cnsplots 0.8.0 (BSD-3-Clause) is the sole primary journal-figure library because it is the only Cell/Nature/Science-style candidate with a verifiable license. Both-with-a-rule operation (cnsplots plus paperplot) is withdrawn because paperplot's license is unverifiable. Trigger for reversal: paperplot publishes license metadata and a live repository.

**ADR-0013-RES-3 — Circuit primacy.** schemdraw 0.23 (MIT) is the primary circuits renderer. lcapy is rejected on license (LGPL-2.1) and on its LaTeX/circuitikz output chain; figworks is deferred because its claimed VecWire capability is not evidenced and its circuit path is CircuiTikZ (LaTeX). Trigger for reversal: figworks evidences a pure-Python deterministic SVG circuit path.

## E-5 — Phase 0 probe matrix P-01..P-12 (v1.0-F §6, Table 7 — verbatim)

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

## E-6 — Grep sweep list (v1.0-F §11, Table 12 — verbatim)

| Pattern | Why it must be absent |
|---|---|
| svg is accessible / SVG alone (case-insensitive) | No claim that SVG alone is accessible — non-claim in Section 15 |
| 0.15.2 | Stale, non-existent pin must not survive in any artifact |
| try( in .typ sources | No reliance on the non-existent Typst try/catch |
| export_svg in Python sources | pyvista 0.49.x exposes save_graphic(), not export_svg |
| VecWire / MolPic / paperplot / xenopict / lcapy / typshade / WikiMolGen | Rejected tools must not appear in imports or docs as adopted |
| TODO / FIXME / XXX / undefined / NaN in QA pack | Release artifacts must be complete, not work-in-progress |
| —accessibility— claims without a test ID | Every accessibility claim cites the control that proved it |
| Stale baseline counts (compare to tip log) | Counts must match the confirmed tip count |

## E-7 — Residual risks and non-claims (v1.0-F §15, Table 18 — verbatim)

| Kind | Statement | Monitoring / trigger |
|---|---|---|
| Risk | Platform limits drift: Discord's free limit changed to 20 MB in August 2026; others may move | Matrix re-verification before each release (A10) |
| Risk | X, Threads, Facebook pages bot-blocked — their no-PDF status is conservative inference, not fetched fact | Treat as Track B until officially verified |
| Risk | Matterhorn Protocol text is SNIPPET-level; the enforced gate is Typst's own ua-1 behavior | No gate depends on unfetched sources |
| Risk | LGPL interpretation RES-1 is an engineering ruling, not legal advice | Owner obtains counsel ruling before regulatory reliance |
| Risk | PDF/UA-2 not yet supported by Typst (planned); WTPDF is the successor frame | Re-probe when Typst ships ua-2 |
| Risk | Claimed package capabilities (typed-smiles journal presets, molchemist byte-identity, genotypst DP detail) verified only as plausibility | P-07 probes before dependent clauses activate |
| Non-claim | SVG alone is never claimed accessible; sidecar is mandatory | Standing; enforced by LCC-STEM-003 |
| Non-claim | Biology beyond the adopted packages is not claimed | Standing; refusal path LCC-INTAKE-004 |
| Non-claim | No package/flag behavior beyond what was probed on the current pin | Standing; probe register checked at build start |
| Non-claim | Journal-aesthetic peer-review acceptance is not guaranteed | Standing |
| Non-claim | No audience-growth or community-size outcome is guaranteed by the distribution pack | Standing; mechanics only |
| Non-claim | No accessibility level beyond PDF/UA-1 machine checks is claimed | Standing; human audit out of scope |

## E-8 — Phase 6/7 contract essentials (v1.0-F §12–13 — verbatim key clauses)

**Phase 6 service rules:** Two service rules protect the owner's trust in the output. First, the pipeline never guesses content: a missing number, section or asset is either a labelled placeholder or a refusal — never an invented value — and every 【placeholder】 in delivered work is listed in the covering reply. Second, the pipeline never publishes: Phase 7 derivatives are generated for the owner, but uploads to social platforms are performed by the owner from their own accounts, which keeps the build path free of cloud services and credentials.

**Phase 6 run stages:** S1 Validate (manifest schema; LCC-INTAKE-001 fail-fast) → S2 Preflight (asset existence/size/signature; placeholder classification) → S3 Generate (adopted renderers only; seeds pinned) → S4 Compile (`typst compile --pdf-standard ua-1`) → S5 QA (metrics, codes, budget check LCC-DIST-001) → S6 Package (version-named PDF + QA pack + figure contact sheet) → S7 Revise (owner annotates → re-run as v<n+1>). Versioned outputs: `<slug>_v<n>_ua1.pdf`.

**Phase 7 two-track rule:** Track A — platforms with verified native PDF/document support: LinkedIn (up to 100 MB and 300 pages per document post), Telegram (up to 2 GB free, 4 GB Premium), WhatsApp (documents up to 2 GB), and Discord (PDF supported; 20 MB free, 50 MB Nitro Basic, up to 1 GB Nitro): tagged distribution PDF compiled under ua-1 within each target's budget. Track B — platforms where native PDF support is absent or unverified (X, Instagram, Reddit, Threads, Pinterest, YouTube, TikTok; Facebook pending official verification): numbered JPEG/PNG carousels at 1080×1350 portrait (or 1080×1080 square), one per key page, each with its own .alt.txt sidecar, plus a caption block; the owner posts images and shares the PDF through a link or channel archive.

**Intake failure codes:** LCC-INTAKE-001 (FATAL, manifest missing/schema-invalid → fail-fast refusal), LCC-INTAKE-002 (MAJOR, missing/corrupt asset → labelled placeholder, document still emits), LCC-INTAKE-003 (MAJOR, missing alt → preflight warns, ua-1 still requires final alt), LCC-INTAKE-004 (FATAL, unsupported domain → refusal with nearest supported domain), LCC-DIST-001 (FATAL, budget exceed → derivative rejected/substituted), LCC-DIST-002 (MAJOR, declared target without derivative → gap listed and closed).

## E-9 — Acceptance criteria A1–A10 (v1.0-F §14, Table 17 — verbatim)

| # | Criterion | Evidence artifact |
|---|---|---|
| A1 | ADR gate passed before any implementation code landed | ADR-0013 ACCEPTED with probe matrix attached |
| A2 | Every adopted tool probed on the 0.15.1 pin | Probe report P-01..P-12 with commands and outputs |
| A3 | Every guard G-1..G-10 has positive and negative controls in CI | CI evidence report with per-guard results |
| A4 | SVG accessibility non-claim recorded; sidecar enforced | Non-claims register + LCC-STEM-003 refusal demo |
| A5 | No claim beyond what is tested; every accessibility claim cites a control ID | Release grep sweep output |
| A6 | No paid dependency, no cloud in build, license register clean | License register + sweep log |
| A7 | Baseline counts preserved on tip; default path byte-identical | Tip count log + golden-corpus compare |
| A8 | Intake service renders a real owner-content project end-to-end | Review pack: versioned PDF + QA pack + contact sheet |
| A9 | Distribution derivatives respect verified budgets per target | Budget check results against Appendix C matrix |
| A10 | Platform matrix re-verified before release; changes logged | Matrix re-verification log |

---

*End of bundle. Source: MOP-STEM-001 v1.0-F (`STEM_Renderer_Master_Operating_Prompt_v1.0.docx`, SHA256 af94203c…c01566). This bundle is documentation, not an authorization: ADR-0013 stays PROPOSED until the authorized approver records acceptance and scope.*
