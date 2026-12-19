# Deep STEM renderer landscape and zero-budget safety rail

> **PROVENANCE + CORRECTIONS NOTE — 2026-12-19 (Cycle 3; documentation-only replication per delta D-5 mitigation).** This file is copied verbatim from `docs/stem-renderer-landscape-zero-budget-2026-12-19.md` at branch `arena/2baf828d-uape` commit `b59da1781c967e188c885c2d9f391ef0973aba47` (Cycle-2 research deliverable). Below this note the original text is preserved unchanged. Correction (per delta D-3 of `docs/adr-0013-cycle3-audit-delta-list.md`): the strings "0.15.2" in this document ("compiler 0.15.2 evidence pin", "Typst 0.15.2 accepts PDF/UA-1 exports", "compile on 0.15.2", "UAPE's verified 0.15.2 binding") record the **typst-py PyPI binding package version** the probe environment ran, as phrased pre-R-1 — they are NOT compiler-pin claims. The authoritative **Typst compiler pin is 0.15.1** (released 2026-07-17; still the latest release, fetched 2026-12-19 — bundle E-1, R-1). The dispositions cited here follow the authoritative bundle E-3 register where they conflict with ADR-0013 §1 (delta D-1). Gate remains CLOSED; this copy authorizes nothing.

**Research date:** 2026-12-19 UTC
**Scope:** Python ecosystem + Typst Universe candidates for academic/STEM rendering, data/statistics, logic/proof visualization, and verbal/non-verbal reasoning content; local/offline/zero-license-cost operating model; renderer failure safety rail with retained alt text.
**Evidence boundary:** ecosystem survey from official package catalogs/docs and PyPI metadata, cross-checked against current UAPE ADR-0013 and earlier isolated probes. Not an assertion that every package has been enumerated, independently validated, is academic-grade, or is approved for this repository. No dependencies were installed, no wheelhouse/worktree changes were made, and no project code was changed by this research.

## 1. Bottom line

There is no single “academic-grade STEM renderer.” Scientific computation, drawing, and accessibility are separate capabilities. Choose the **domain model/analysis package** for correct data and calculations; choose a **renderer** for geometry and typography; then validate the semantic description and the exported PDF independently. A package being open source, featured in a journal, or described as “publication-ready” is not evidence that its scientific output is correct or accessible.

For this repository, the most plausible **small, zero-recurring-cost, CPU-first stack** is:

1. **Python**: existing NumPy + Matplotlib for plots/diagnostic images; use SciPy/statsmodels/SymPy only where a named computation needs them. Existing opt-in proposals remain Schemdraw for circuit primitives and RDKit for molecular structure rendering; no implementation approval changes are inferred here.
2. **Typst**: native math/text/tables/shapes as the semantic foundation; `lilaq` 0.6.0 for plots as a probe-approved proposal, and `quadrille` for lightweight graph-paper math figures as a research candidate. `physica` typesets notation but does not calculate/plot. Version-pin packages and cache a local snapshot.
3. **Reasoning/assessment**: separate a deterministic item schema and validated answer key from its diagram renderer. A reasoning engine does not author a valid assessment bank, and an image renderer does not prove a solution.
4. **Fallback**: compatible secondary renderer → data-preserving table/text description → visibly labeled placeholder and diagnostic. Preserve the same authored alt and source data at each stage; never trace/AI-regenerate a science figure or change its numbers as a “fallback.” A placeholder means degraded output and must not be promotable as a clean deliverable.

“Zero budget” can mean no paid libraries, hosted APIs, licenses, or GPU requirement; it cannot mean zero compute, storage, maintenance, review, or domain validation. Python wheels and the local Typst package cache consume disk, and heavier scientific solvers can consume substantial CPU/RAM. No cloud/API calls are needed for the recommended path.

**Terminology clarified by the user:** “RUFF IMAGE” means “చిత్తు పఠం” (a rough/draft figure) or, when the academic-grade primary renderer fails, a fallback placeholder that preserves the figure’s exact intended dimensions so a person can insert the final image manually later. This applies where the output is a figure and a dimensioned reserved slot is safe and useful; it is not permission to substitute a misleading schematic or to claim the figure rendered successfully. The placeholder must be visibly marked as pending/manual insertion, keep the original figure ID/caption and authored alt/description in the manifest, and report the failure. “MOE&FDE” remains unexpanded because its meaning is unclear; recommendations below remain CPU/offline-first and avoid assuming an accelerator or deployment model.

## 2. Evidence levels and fit for this repository

- **VERIFIED-ON-TIP:** none of the new ecosystem candidates below have been integrated or benchmarked on the project’s current tip.
- **RECORDED / partial probes:** prior isolated P-01/P-02/P-03 smoke tests: lilaq 0.6.0, Schemdraw 0.23 and RDKit 2026.9.3. These were narrow tests and do not certify full license chains, academic quality, alt-text association, or integration.
- **New P-05 evidence:** Typst 0.15.2 accepts PDF/UA-1 exports with missing-alt negative controls that fail. An SVG embedded as `image(alt:)` had a Figure structure with `/Alt`, `/K [0]`, and `/Pg`; a shape-only `figure(alt:)` had `/Alt` but empty `/K []` and no `/Pg`. Hence “alt present in source,” “Typst compile succeeded,” and “accessible in the resulting PDF” are not equivalent. See `evidence/adr-0013/cycle2-probe-run-2026-12-19.md` and Typst issue #8826.
- Existing UAPE dispositions are binding until a specifically recorded reversal: no CeTZ/LGPL chain, no GPL candidates without clearance, no unreviewed transitive/bundled-WASM dependencies, no new font inventory, no network fetch during production, no default-path byte drift. New package findings below do not change those dispositions.

## 3. Python ecosystem: scientific analysis, plotting, and figures

| Area | Candidates and best role | Zero-cost / resource profile | Caveat / UAPE relevance |
|---|---|---|---|
| Numeric foundation | NumPy; SciPy | Free/open-source; CPU; standard binary wheels for supported Python/platform combinations. NumPy arrays; SciPy optimization, integration, signal/image routines and statistics. | Newest PyPI release may raise Python floor: the current NumPy 2.5.5 and SciPy 1.18.1 metadata show Python ≥3.12, while UAPE supports Python ≥3.11. Pin a compatible release rather than “latest.” SciPy wheel license inventory must include bundled native runtime components; do not infer license clearance from the top-level BSD text. |
| Symbolic math | SymPy; SymEngine | Free/open-source; CPU; exact symbolic algebra, differentiation/integration, equation manipulation, logic helpers; SymEngine can be faster for some symbolic workloads. | Neither package is a document renderer or a proof assistant. Use the output as validated input to native Typst math. SymPy’s project page identifies BSD; SymEngine reports MIT. |
| Core static plot renderer | Matplotlib (already in UAPE); Seaborn; plotnine | Free, local; CPU; Matplotlib writes PDF/SVG/PNG; Seaborn is a statistical plotting layer on Matplotlib; plotnine offers grammar-of-graphics syntax. | SVG/PDF metadata is not a substitute for PDF structure tags. Matplotlib’s stable `savefig` format and metadata support is backend-dependent. For accessibility, place the exported SVG/PNG as a Typst image with meaningful `alt`, then inspect the resulting PDF tags. |
| Interactive plots | Plotly, Bokeh, Altair/Vega-Altair | Open-source local creation; HTML output can preserve interactivity without hosted services. | A browser HTML artifact is not a PDF figure; requires JavaScript/browser and may enlarge distribution. A static export may need a separately installed renderer (e.g., Kaleido/browser dependency), so it is not a zero-dependency fallback. |
| Tables / columnar data | pandas, Polars, NumPy; native Typst table | Free/open-source; computation local. | Not figure renderers. Prefer Typst native tables for accessible tabular fallback; carefully maintain headers, units, and row order. Polars or pandas is additional runtime mass; avoid both unless needed. |
| Statistical graphics | Matplotlib, Seaborn, statsmodels graphics, ArviZ; SciPy `stats` | Compute/statistics and plotting are separate. SciPy/statsmodels/ArviZ cover common descriptive, model, Bayesian diagnostics and uncertainty plots. | Correct model assumptions, sample size, uncertainty, multiple-testing, censoring, and missing-data policies must be stated. A pretty chart cannot validate inference. New PyPI versions may require Python ≥3.12. |
| Bayesian / probabilistic models | PyMC + ArviZ | Free/open source, CPU-capable; sampling cost can be high, optional JAX/GPU paths are not required for a baseline. | PyMC/ArviZ current releases in PyPI metadata require Python ≥3.12; dependency chain and target Python must be checked at selection time. Not a figure fallback. |
| Units and physical quantities | Pint; Astropy `Quantity`; unyt | Free/local. Add unit semantics and conversions to numeric pipelines; Astropy also handles astronomical time/coordinates/FITS. | Units package is a correctness guard, not a plotter. Current Astropy release floor is Python ≥3.12. Pin unit definitions and report conversions. |
| Plot composition / journal styles | Matplotlib style sheets; `pubfigure`; `figurekit`; `cnsplots`; `paperplot` | Many are free to download; resource cost varies. `pubfigure` currently advertises publication presets and uncertainty helpers. | Marketing and journal presets are not independent publication compliance. cnsplots resolved dependency chain remains REJECT for this repo due LGPL/bundled dependency/license-metadata findings; paperplot remains deferred under ADR. FigureKit and PubFigure are new, unverified candidates, not recommendations to install. |
| Graphs and flowcharts | NetworkX + Matplotlib; Python `graphviz` binding + Graphviz executable; Schemdraw for circuits | NetworkX is pure Python for graph objects; Graphviz Python wrapper is MIT but requires the system Graphviz executable; Schemdraw MIT, existing Matplotlib stack, broad circuit/timing/state/flow output. | A dependency-free renderer can use native Typst for small graphs. Graphviz installation is a system prerequisite and brings executable/provisioning burden. Schemdraw 0.23 had only minimal Cycle-2 deterministic SVG smoke evidence. |
| General 2D diagram/shape | SVG primitives (built-ins), Pillow/OpenCV for raster | Existing project pipeline has deterministic SVG safety/audit functionality. | Pillow raster output cannot preserve editable/selectable text or semantic links by itself; avoid rasterizing labels. OpenCV does not make rendered diagrams accessible. |
| 3D scientific visualization | PyVista/VTK; Mayavi; Plotly 3D; PyVista Vector | Free and locally executable; PyVista is MIT and NumPy-oriented; VTK/Mayavi are large compiled stacks. | High wheel/storage/RAM cost; display/GPU/headless setup can be difficult. `pyvista-vector` is a separate early candidate and not approved; its project claims are not validated by this survey. Not the default “under the hood” route for low-cost builds. |

### 3.1 Physics and engineering Python candidates

- **General calculations:** NumPy/SciPy/SymPy; unit guards via Pint/Astropy. Choose the smallest stack that matches the task.
- **Quantum physics:** QuTiP (BSD-3-Clause) for dynamics of quantum/open systems; QuTiP-QIP separately for quantum information/circuits; Matplotlib for plotted results. Simulation may be CPU-intensive; circuit visualization is not simulation validation.
- **Astrophysics:** Astropy for FITS, coordinates, units and time scales; SciPy/Matplotlib for general analysis. Astropy is a large focused dependency, and current release metadata is Python ≥3.12.
- **Electronics / block diagrams:** Schemdraw for electrical schematics; Matplotlib/SVG. New Typst-specific circuit candidates are surveyed below. Standard-inspired drawings are not certification against IEC/IEEE/safety standards.
- **Materials / atomistic figures:** pymatgen (MIT) for structure/analysis; ASE for atomistic simulation and structures, but ASE is LGPL-2.1-or-later and excluded under UAPE’s license rule; InkAtoms surfaced as a new Matplotlib structure-artist project but needs release maturity, wheel, license-chain and reference validation. VTK views via pymatgen are heavier than a static Matplotlib renderer.

### 3.2 Chemistry Python candidates

- **RDKit** (BSD-3-Clause): strongest general open cheminformatics/model + 2D molecule renderer; supports molecular graph construction and SVG drawing. Validate atom/bond stereochemistry and invalid SMILES. Cycle-2 RDKit smoke test is partial only.
- **pymatgen** (MIT): materials structures, CIF and electronic-structure analyses; heavier than a single figure feature and its visual module may require VTK.
- **ASE** (LGPL-2.1-or-later): strong atomistic workflow, but not permitted under current no-LGPL policy absent a separate decision.
- **PubChem-like/source databases**: no remote lookup in production; normalize data offline. Package’s ability to fetch structures is not permission to use networks or imply scientific truth.
- **Molecular-string-renderer** (MIT) surfaced on PyPI as a new wrapper around RDKit/Pillow/Pydantic/ReportLab; not independently validated, redundant with RDKit for UAPE, and no reason to add a second molecular renderer yet.

### 3.3 Biology and bioinformatics Python candidates

| Candidate | Domain | Cautions |
|---|---|---|
| Biopython / Bio.Phylo / GenomeDiagram | sequence I/O, phylogenies, annotations and static figures | Flexible and established; optional drawing imports can add Matplotlib, NetworkX or Graphviz dependencies. Repository has Biopython license-chain clearance deferred; preserve that status. |
| scikit-bio | sequence/biological data structures and analysis | Candidate for computational data, not a universal figure renderer. Validate license, supported Python and dependency chain per pinned release. |
| dna-features-viewer | gene features and plasmid maps | MIT project claim, but UAPE’s prior dependency review deferred it because the chain involves Biopython. |
| pyCirclize | circos, chord diagrams, radar and phylogenetic plotting | Matplotlib-based; bioinformatics-specific but still requires exact version, license, physical-size/label and data-conformance tests. |
| pyGenomeViz | comparative genome organization and similarity links | Matplotlib outputs SVG/PDF/PNG/HTML; CLI can invoke alignment tools. Local output is feasible, but external alignment tools and input provenance need explicit control. |
| phylustrator | composable tree/genome/synteny/alignment figures | PyPI 0.11.0 listing reports MIT and standalone SVG; PDF/PNG optionally needs CairoSVG. Strong candidate for an isolated comparison probe, not adopted. |
| Genotypst (Typst) | FASTA/Newick, sequence alignments/logos, genome maps, trees | Existing UAPE license review rejects because bundled tree WASM includes LGPL-3.0-or-later and unverified crates. Keep rejected. |
| Typshade (Typst) | multiple sequence alignment, logos, tracks | GPL-2.0-only; existing ADR defers pending explicit licensing approval. Not a fallback under current license policy. |

No single “biology renderer” is enough: a sequence alignment, phylogenetic tree, genomic feature map, protein interaction, and spatial cell image have distinct data semantics and scientific failure modes.

## 4. Typst Universe: catalogued package candidates

Typst is local-first. Universe packages are versioned sources cached on the local machine; an offline build can use a pinned registry snapshot. Package listing or successful compilation alone says nothing about alt association, scientific correctness, package maintenance or license-chain clearance.

| Package / version seen | Task | Cost / dependency / status note |
|---|---|---|
| Typst native math/figure/image/shapes (compiler 0.15.2 evidence pin) | equations, basic plotting primitives, captions, semantic wrappers | Lowest extra package cost. Current accessibility docs: `image(alt:)`, `figure(alt:)`, math alt via `math.equation(alt:)`, and PDF/UA-1 checking. P-05 still found a pure-vector-only figure with orphaned alt structure, so use a semantic `image(alt:)` output for SVG assets and inspect `/K`/`/Pg` in the compiled PDF. |
| `lilaq` 0.6.0 | scientific/statistical plots (line, scatter, bars, box/violin, quiver, contour, colormesh, errors, subplots) | MIT; candidate in ADR-0013. Partial isolated offline/determinism probe only. Alt text belongs on a containing image/figure with structure-relationship validation; package-level plot coverage is not data correctness. |
| `quadrille` 0.1.0 | graph paper, math/physics homework plots, vectors, measured data | Package page says plain Typst, no dependencies, MIT. Low-cost candidate for simple graphs; not a full scientific plotting engine. |
| `physica` 0.9.8 | scientific notation: vectors, tensors, derivatives, Dirac notation | Code MIT; docs CC BY-ND 4.0 per Universe listing. Typesetting helper only—no numerical solver or figure renderer. Separate documentation redistribution terms matter. |
| `simple-plot` 1.1.1 | function plots, Riemann-sum/instructional calculus figures | Its own license is MIT, but it is built on CeTZ v0.5.2; CeTZ chain conflicts with UAPE’s current no-LGPL disposition. Do not use in current project. |
| `CeTZ` 0.5.3; `fletcher` 0.6.0; `cetz-plot` | general drawing, node/arrow diagrams, plotting | Broad coverage, but fletcher is built on CeTZ and CeTZ/cetz-plot are rejected by existing license analysis. The shape-only alt problem also affects pure vector drawings. |
| `patatrac` 0.5.0; `inknertia` 0.1.0; `energy-dia` 0.1.0; `typed-physics` 0.3.0 | mechanics/physics diagrams, energy/orbital diagrams and circuit models | Listings indicate CeTZ-based chains, and `patatrac` repository says LGPL-3.0. Preserve UAPE REJECT decisions. A library that computes idealized values still needs comparison to domain reference fixtures. |
| `ohmage` 26.12.6; `zap` 0.6.0; `circuiteria` 0.2.1; `electify` | electronic circuit diagrams / block circuits | Ohmage and Zap listings report MIT and “standards-inspired”; Circuiteria says CeTZ-based; Zap also uses CeTZ. Verify exact manifest and full package closure before considering; symbols are not certified by IEEE/IEC. Existing approved electrical primary remains Schemdraw. |
| `quill` 0.8.0 | quantum circuit diagrams with manual grid and instruction-driven Tequila model | Typst package listing shows a useful diagram DSL. This draws circuit structure, not quantum states/results; check manifest/license/runtime snapshot before considering. |
| `molchemist` 0.1.6; `typed-smiles` 0.14.0; `alchemist` 0.2.0 | molecular structure/reaction diagrams from SMILES, MOL/SDF | Current UAPE ADR rejects typed-smiles/molchemist/alchemist due CeTZ/LGPL dependency chain; preserve REJECT. For chemistry computation + schematic structure, RDKit remains the current proposal. |
| `michem` 0.1.0; `reshikist` 0.3.2 | chemistry structures, reactions and mechanisms | Michem claims Apache-2.0 own code, Chitin WASM and optional CeTZ adapter; needs bundled component/license audit. Reshikist claims MIT OR Apache-2.0, but returns `none` when parse/render fails; that can silently omit a figure unless caller converts `none` into a visible error/placeholder. Neither is a safe fallback without explicit error detection and source/alt tests. |
| `materia` 0.1.0 | crystal structures, reciprocal-space diagrams, band panels and declarative molecular-orbital diagrams | Interesting new specialist package (Typst ≥0.15) with explicit disclaimers: some diagrams schematic/user-input rather than calculated values. WASM/parser/license chain and stability not reviewed; probe only after manifest/SBOM review. |
| `molfig` 0.1.6 | protein/molecule coordinate files to static OBJ/SVG/PNG | New package; includes molfig WASM derived from Mol* and can emit heavy SVG. Needs license inventory/provenance, memory, data semantics and accessibility tests. Not a zero-mass baseline dependency. |
| `proteograph` 0.2.5 | proteomics spectra/XIC, protein sequence diagrams | GPLv3 listing; not permitted under current license gates. |
| `genotypst` 0.12.0; `typshade` 0.1.4 | bioinformatics data analysis/visualization | Genotypst rejected for LGPL-3.0-or-later bundled tree WASM; Typshade deferred because GPL-2.0-only. No disposition changes. |
| `typart` 0.3.0 | ML/CS/engineering diagrams: flowcharts, sequence, neural networks, packet layouts, matrices and PRISMA | Claims fast native Typst diagrams. New lead; inspect dependency tree/license, compile on 0.15.2, and test content semantics, bounds, and alt association. It is not a scientific plotting solver. |
| `nlpict` 0.1.0 | NLP/network/transformer teaching diagrams and computation annotations | Listing says native Typst vector shapes, no drawing dependencies, MIT, Typst ≥0.15. New lead for diagrams, not an inference implementation. |
| `curryst` 0.6.0; `frederic` 0.1.0 | inference trees and Fitch-style natural-deduction layouts | Typeset proofs only; rendering a derivation does not check it. Check exact licenses and package pins. Deprecated `prooftrees` should not be selected over active candidates. |
| `flautomat` 0.2.0; `finite` 0.5.1; `h-graph` 0.1.0; `diagraph` | finite automata / graph diagrams | Machine diagrams are not proof verification. `finite` and some graph packages are CeTZ based; h-graph defaults to Fletcher. Dependency and license audit first. |
| `ctheorems` 2.0.0; `theoretic` 0.4.0; `lemming` 0.3.1 | theorem/proof environments, numbering, cross-reference | Typesetting helpers, not a formal logic engine. Use native theorem/body text and only claim correctness if proof was independently checked. |
| `moustaches` 0.1.3 | French statistics, weighted quartiles/histograms and math grids | Own license is MIT, but listing explicitly uses CeTZ/cetz-plot/fletcher; not compatible with current UAPE license decision. |

**Universe search coverage:** targeted category and exact-package searches plus a GitHub repository tree snapshot surfaced 2,735 manifest paths before the GitHub recursive tree hit its truncation limit. This is a sampled discovery process, not a complete package inventory; package names/descriptions and versions change. Every candidate must be verified against its exact `typst.toml`, dependency imports and license files before any adoption.

## 5. Reasoning and assessment: do not confuse renderer, solver, and test

### 5.1 Formal logic / mathematical reasoning

- Python: SymPy `logic` for symbolic Boolean manipulation; Z3 (`z3-solver`) for SMT constraints; PySAT (`python-sat`) for SAT/MaxSAT prototypes; NetworkX/Graphviz/Matplotlib for graph/trace display. Solver versions, native wheels, license chain and proof output must be checked. A SAT/SMT result is not automatically a human-readable proof certificate.
- Typst: `curryst`, `frederic`, `fletcher` and related packages typeset proof trees, derivation lines, or graph structures. They are diagram/layout packages, not proof checkers. Prefer plain Typst text/equations for the fallback.
- Reasoning-visualization candidates such as `ResolutionViz` are educational application projects, not core package dependencies; evaluate their parser/solver/test behavior and license independently.

### 5.2 Non-verbal / visual reasoning

Candidates like `raven-gen` produce procedurally generated Raven’s Progressive Matrices-style images and source rules. They are **item/data generators**, not academic test publishers or norms. Before an item is used in an assessment, require: machine-readable rule spec; exactly one correct option proof; distractor equivalence/ambiguity checks; seed replay; visual readability; human SME review; pilot data; psychometric calibration and fairness analysis. Avoid copied Raven/commercial-bank stimuli unless rights are documented. A package-generated bank must not be represented as standardized or IQ-valid without independent validation.

A low-cost pipeline can use deterministic SVG primitives and parameterized rule templates, export each stimulus as image plus a text alternative describing non-answer-revealing visual components, and keep its answer key separate/private. Tests verify every candidate option, transformation, and key under independent logic, not only image hashes. No generic “AI makes a question” step should set the answer key.

### 5.3 Verbal reasoning

Verbal reasoning is a content/assessment domain rather than a specialized renderer: analogies, classification, syllogisms, inference, vocabulary, and reading-comprehension items can be typeset with Typst text/math/tables. Key requirements are correct and unambiguous stems, source/rights, age/reading-level, language/dialect, bias, distractor quality, answer-key rationale, and review. No package makes arbitrary verbal questions academically validated by itself. Do not synthesize or publish arbitrary questions without provenance/SME controls.

### 5.4 Statistics / psychometrics

Statistical packages (SciPy, statsmodels, statsmodels graphics, PyMC/ArviZ, lifelines) can calculate and visualize statistics; they do not supply assessment validity. Psychometric item response models need item calibration, sampling assumptions, fit diagnostics, standard errors, differential item functioning, and population documentation. Keep raw responses and scoring keys out of public figure alt text. Figures should provide a non-sensitive summary plus accessible tables/long description as appropriate.

## 6. Recommended zero-budget topology

**Small default (project-friendly):** existing project Python + Matplotlib + NumPy; Typst native layout/math; optional local `lilaq` package for data plots; schemas and file-based data inputs; static SVG placed as Typst image with authored `alt`.

**Optional domain worker (only when the document contains that feature):** Schemdraw for circuits; RDKit for molecules; one bioinformatics renderer (e.g., phylustrator/pyGenomeViz) only after license clearance and a named use case; SymPy/Z3/PySAT for validated symbolic work, all decoupled from rendering. Use an optional extra or explicit worker rather than loading every domain stack into the default path.

**Avoid as baseline:** VTK/PyVista, full PyMC/JAX acceleration, quantum chemistry or DFT solvers, GUI-only desktop drawing, `cnsplots` dependency mass, auto-installed Graphviz binaries, web APIs, hosted notebooks, AI image services, or every candidate package at once. These may be locally free but not cheap in RAM, CPU, setup time, system prerequisites, licensing review or reproducible distribution.

**Bundle policy:** pin the compiler and exact Typst Universe package versions; vendor or pre-seed exact package trees with license manifests/hashes; pre-download permitted wheels into a project-approved offline wheelhouse only after baseline and license approval; rebuild the wheelhouse on pinned Python/platform; no production network fetch. Do not check bulky wheels into Git by default; follow a separate artifact/cache policy. A wheelhouse is not a runtime library and must be tested by offline installation.

## 7. Safe fallback architecture for generated figures

### 7.1 One canonical semantic payload

For each figure keep an immutable manifest with stable `figure_id`, renderer/domain, normalized source data or graph, units/axes/series/labels, source hash, pinned renderer version, authored alt text, optional long description/table sidecar, output hash, and degradation status. Validate it before render; never derive answer-key/scientific data from pixels.

The alt string is authored/selected once from this semantic payload and passed unchanged to whichever renderer output is embedded. The sidecar is linked by the same figure ID and hash. A mismatch is fatal. A sidecar does not prove PDF accessibility.

### 7.2 Tiered fallback (does not conflate other domains)

1. **Primary:** domain-specific renderer from canonical input; validate output exists, parses, has expected visible elements, matches labels/units and hashes.
2. **Compatible alternate renderer:** only a renderer that accepts the same canonical semantic model and has separate reference-fixture equivalence tests. Examples: a plain line/scatter/bar plot may switch between lilaq and Matplotlib; simple electrical circuit may switch only between two independently checked circuit backends; molecule depiction may switch RDKit to an independently validated renderer given the same stereochemical graph. A generic chart package cannot replace a molecular or proof-diagram engine.
3. **Semantic textual alternative:** use exact source facts as a native accessible table/list/paragraph (e.g., rows of x/y observations plus axis units; node/edge list; atom/bond/stereo description) and an explicit “figure unavailable” label. This is often the safest fallback for detailed/complex figures and works without image conversion.
4. **Dimension-preserving draft/placeholder (the user’s “RUFF IMAGE” fallback):** where a final rendered figure cannot be produced and reserving space is appropriate, draw a visibly marked native Typst box exactly matching the canonical figure slot’s width and height (including any declared aspect ratio/placement constraints). Label it “FIGURE PENDING — MANUAL INSERTION” plus the stable figure ID; retain the intended caption and authored alt/long description in document metadata/sidecar, not as if the placeholder were the missing image. Record the primary failure and placeholder status in structured diagnostics. A later manual insertion must be checked against that same dimension contract and should retain the figure ID/description. Output is **degraded**, never clean/ready for shipment. If there is no authoritative expected size, do not invent one: use the document’s declared slot or report a blocked build. Do not use this placeholder where omission would be unsafe or change the scientific/assessment meaning; fail the document or use a verified textual/data representation instead.
5. **Document-level failure:** if package snapshot, template, font, compile or PDF QA is missing/fails, abort and atomically retain the last known-good output. Do not suppress a document-level failure as a per-figure fallback.

No fallback should change data, molecule stereochemistry, statistical values, graph edges, answer options, or proof steps. Rasterization/vector tracing is a format-conversion path only, not a semantic fallback. OCR/vectorization of screenshot text is never the authoritative alternative.

### 7.3 Accessible output rules

- Put generated SVG/PNG in Typst’s `image(path, alt: "...")` when the figure is a single raster/vector asset. In this repository’s P-05 probe, Typst 0.15.2 produced `/Alt`, `/K`, and `/Pg` for an embedded SVG image, unlike the shape-only figure. This is narrow structure evidence, not an across-the-board PDF/UA claim.
- For a Typst-native drawing composition use `figure(alt:)` only with a PDF structure/AT regression fixture confirming a page association and nonempty structure children on the **pinned compiler**. The shape-only 0.15.2 case failed that check even though compilation accepted it; prefer export-to-SVG then `image(alt:)` if equivalence and vector content are preserved.
- Preserve caption and alt separately where both carry distinct meaning; avoid duplicate/overridden descriptions. Do not set image alt and figure alt redundantly.
- Complex, data-rich plots require a longer text/table representation alongside concise alt. Alt must not expose confidential answer keys or private source data.
- Validate actual final PDF structure and reading order, not merely SVG `<title>`, source attributes or compile success. `veraPDF`/PDF/UA validators plus human screen-reader checks are additional independent gates; no such complete validator/AT run is evidenced here.

### 7.4 Required negative/positive tests before release

- Primary renderer success; secondary renderer success from same canonical payload; output/hash and expected labels compare; seeded random control.
- Missing asset, corrupt SVG/image, invalid SMILES, invalid chart data, renderer exception, unsupported renderer, missing snapshot, external network request attempt.
- Alt missing, blank, generic/duplicate, sidecar missing/mismatched; verify fatal vs degrade behavior as specified.
- PDF structure: correct image `/Alt`; figure structure `/K` and `/Pg`; inspect reading order and tagged text; deliberately broken shape-only fixture must stay red.
- Fallback content exact source values/edges and units; never raw exception in page; diagnostic JSON maps ID, stage, renderer, failure code, cause class.
- Rebuild from distinct empty output folders; byte identity; failed rebuild does not overwrite previous good PDF; degraded build cannot pass production QA.

## 8. Academic-grade fitness rubric

A tool is only “supported” for a particular output when all applicable controls pass:

1. **Scientific correctness:** published/reference fixtures for formulas, axes, units, ordering, molecular bonds/stereochemistry, tree branch lengths, sample sizes, uncertainty and data transformations.
2. **Typography/print:** exact target-size output, no clipping, legible type, grayscale/color-vision redundant encoding, embedded fonts under FA policy; selected editable/vector text where needed.
3. **Reproducibility:** exact versions and wheel/source hashes; offline package snapshot; deterministic build (timestamp policy stated); stable output hash; seeded stochastic data/algorithms.
4. **Accessibility:** authored alt; semantic source representation; valid PDF structure relationship; sidecar correspondence; accessibility tools and human review. Never infer accessibility from “SVG” or “Tagged PDF” alone.
5. **License/supply chain:** direct/transitive/native/WASM/optional dependencies, fonts, data and sample assets; SPDX/license text; Python/platform wheel provenance; no undisclosed network path.
6. **Failure controls:** positive and negative tests; isolated per-figure recovery; fail-closed document compile; no stale artifact promotion.
7. **Assessment validity:** for reasoning content, correct key, plausible distractors, pilot data, psychometric evidence and rights clearance. A visually perfect original matrix problem is not a standardized test.

## 9. Research source register

### Typst and package catalog

- Typst Universe master catalog: https://typst.app/universe/package/
- Typst package repository, manifest/dependency/license policies: https://github.com/typst/packages
- Typst accessibility guide: https://typst.app/docs/guides/accessibility/
- Typst image reference: https://typst.app/docs/reference/visualize/image/
- Typst figure reference: https://typst.app/docs/reference/model/figure/
- Typst PDF export and PDF/UA: https://typst.app/docs/reference/pdf/
- Typst issue #8826, shape-only Figure structure with missing page association report: https://github.com/typst/typst/issues/8826
- Lilaq: https://typst.app/universe/package/lilaq/
- Quadrille: https://typst.app/universe/package/quadrille/
- Physica: https://typst.app/universe/package/physica/
- Simple Plot: https://typst.app/universe/package/simple-plot/
- CeTZ: https://typst.app/universe/package/cetz/
- Fletcher: https://typst.app/universe/package/fletcher/
- Ohmage: https://typst.app/universe/package/ohmage/
- Zap: https://typst.app/universe/package/zap/
- Quill: https://typst.app/universe/package/quill/
- Patatrac: https://typst.app/universe/package/patatrac/
- Typed-physics: https://typst.app/universe/package/typed-physics/
- Materia: https://typst.app/universe/package/materia/
- Typed-smiles: https://typst.app/universe/package/typed-smiles/
- Molchemist: https://typst.app/universe/package/molchemist/
- Michem: https://typst.app/universe/package/michem/
- Reshikist: https://typst.app/universe/package/reshikist/
- Genotypst: https://typst.app/universe/package/genotypst/
- Typshade: https://typst.app/universe/package/typshade/
- Proteograph: https://typst.app/universe/package/proteograph/
- Typart: https://typst.app/universe/package/typart/
- NLPict: https://typst.app/universe/package/nlpict/
- Curryst: https://typst.app/universe/package/curryst/
- FredeRic: https://typst.app/universe/package/frederic/
- Finite automata: https://typst.app/universe/package/finite/

### Python ecosystem and task-specific sources

- NumPy: https://pypi.org/project/numpy/
- SciPy: https://pypi.org/project/scipy/
- SymPy: https://pypi.org/project/sympy/
- Matplotlib savefig format/metadata: https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.savefig.html
- Matplotlib SVG backend: https://matplotlib.org/stable/api/backend_svg_api.html
- statsmodels: https://pypi.org/project/statsmodels/
- Seaborn: https://pypi.org/project/seaborn/
- PyMC: https://pypi.org/project/pymc/
- Astropy: https://pypi.org/project/astropy/
- QuTiP: https://github.com/qutip/qutip
- Schemdraw: https://pypi.org/project/schemdraw/
- RDKit: https://pypi.org/project/rdkit/ and https://www.rdkit.org/docs/source/rdkit.Chem.Draw.html
- pymatgen: https://pypi.org/project/pymatgen/
- ASE: https://pypi.org/project/ase/
- Biopython/Bio.Phylo: https://biopython.org/docs/latest/Tutorial/chapter_phylo.html
- pyCirclize: https://github.com/moshi4/pyCirclize
- pyGenomeViz: https://pypi.org/project/pygenomeviz/
- Phylustrator: https://pypi.org/project/phylustrator/
- Graphviz Python API and system-binary requirement: https://pypi.org/project/graphviz/
- PySAT: https://github.com/pysathq/pysat
- Z3: https://pypi.org/project/z3-solver/
- Raven-gen (research lead, not test validation): https://pypi.org/project/raven-gen/
- PubFigure (research lead only): https://pypi.org/project/pubfigure/

## 10. Recommendation and next gate

Keep the **default** lean: existing Matplotlib/NumPy plus Typst native layout. Evaluate one new package only for a named feature, pin its version, and keep the rest optional. For UAPE’s existing ADR scope, lilaq/Schemdraw/RDKit remain proposed opt-in candidates and the previously rejected/deferred status remains binding. Current Typst-derived options CeTZ packages (simple-plot, typed physics, circuits, chemistry) cannot be silently substituted for those choices under the license rule. Typst packages surfaced here—particularly newer specialist options—need exact manifest/SBOM review before any change.

For an accessible visual fallback, prefer a generated SVG embedded as a Typst **image with alt** rather than only inline Typst paths, because the current P-05 output structure associates the imported image alt with page content while the pure-vector-only figure had an orphaned alt key. Keep an exact source-data sidecar and a parallel native table/text description for complex figures. If no semantically compatible renderer works, emit the placeholder and mark the build degraded; do not convert arbitrary failed science art into a generic chart.

The user clarified “RUFF IMAGE” as a rough/draft figure or exact-dimension placeholder for later manual image insertion when an academic-grade renderer fails, where applicable. “MOE&FDE” remains unclear and should be expanded before any hardware-specific changes are authorized. This report is research and architecture guidance only; it does not activate ADR-0013’s renderer set or change project dependencies/contracts.