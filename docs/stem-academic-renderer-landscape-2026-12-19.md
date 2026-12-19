# STEM, technical, mathematical, and reasoning renderer landscape

> **PROVENANCE + CORRECTIONS NOTE — 2026-12-19 (Cycle 3; documentation-only replication per delta D-5 mitigation).** This file is copied verbatim from `docs/stem-academic-renderer-landscape-2026-12-19.md` at branch `arena/2baf828d-uape` commit `b59da1781c967e188c885c2d9f391ef0973aba47` (Cycle-2 research deliverable). Below this note the original text is preserved unchanged. Correction (per delta D-3 of `docs/adr-0013-cycle3-audit-delta-list.md`): the strings "0.15.2" in this document ("Typst runtime evidence pin 0.15.2", "0.15.2 behavior", "Typst 0.15.2 as repository evidence pin", "verified 0.15.2 binding", "0.15.2 has not been fully validated with AT") record the **typst-py PyPI binding package version** of the probe environment as understood pre-R-1 — they are NOT compiler-pin claims. The authoritative **Typst compiler pin is 0.15.1** (released 2026-07-17; still the latest release, fetched 2026-12-19 — bundle E-1, R-1). ADOPT-PENDING-PROBE dispositions cited here follow bundle E-3; the ADR §1 table conflicts are reported in delta D-1 and are not silently altered by this document. Gate remains CLOSED; this copy authorizes nothing.

**Research date:** 2026-12-19 (UTC)
**Purpose:** evidence-led candidate map and guarded fallback proposal for UAPE; not an ADR acceptance, dependency decision, or implementation authorization.
**Repository constraints applied:** Python 3.11; Typst runtime evidence pin 0.15.2 (user previously selected repository evidence over the conflicting 0.15.1 directive); offline-first; no paid services, no runtime network retrieval, no LGPL chain; FA inventory unchanged; ADR-0002–0013 gates remain in force.

## Executive assessment

There is no defensible claim that *all* Python/Typst academic renderers have been found, installed, or validated. The ecosystem is open-ended; package presence, a PyPI classifier, a Typst Universe listing, or an upstream “publication-ready” claim is not an academic-grade certification. “Academic grade” must be evaluated per figure type using domain correctness, source-data traceability, visible units/assumptions, layout/readability, licenses, pinned versions, deterministic exports, and accessible alternatives.

The strongest general architecture remains a **small number of data-driven primary engines plus an explicit fallback ladder**, not a package for every discipline. Use Python scientific packages to compute/validate data; render figures through tested vector-capable tools; place and tag the result through Typst. Do not treat the renderer as a scientific reasoning engine. New names surfaced in this search are exploratory leads, not approved dependencies.

## Candidate map and recommendation

“Current repo decision” reflects the committed ADR-0013 proposal; “research note” does not silently alter that status. Versions below are the versions visible in the source record or search result; they must be resolved to exact artifact hashes before any installation decision.

| Need | Strong candidates / role | License, runtime, and technical cautions | UAPE disposition / next action |
|---|---|---|---|
| Numerical arrays, optimization, signal processing | NumPy + SciPy: computation, not figure renderers | Broad capability; use pinned wheels and review each wheel’s bundled/native license notices. The SciPy PyPI page describes numerical algorithms for science/engineering and points to project docs/source. | NumPy already in the project; SciPy is not a general renderer and must not be pulled in implicitly. License-chain review is mandatory. |
| Symbolic and exact mathematics | SymPy: CAS, symbolic manipulation, LaTeX/code output; Typst native math; Typst `physica` for scientific notation | SymPy’s project identifies a New BSD license. `physica` is a Typst notation helper, not a proof checker or plotting engine. | SymPy may be used in isolated authored content workflows only after scope/dependency checks; `physica` is a Typst package candidate requiring pin compile and license review. |
| General numerical/scientific plotting | Existing Matplotlib Stage 2; Typst `lilaq` 0.6.0 | UAPE has Matplotlib already. Lilaq is the smallest tested Typst plotting candidate in ADR-0013 and had a limited local repeated compile on Typst 0.15.2 in Cycle 2; it is not yet an implementation approval. | Keep Matplotlib as data-plot fallback and lilaq as opt-in proposal, subject to ADR gates and full controls. |
| Introductory math graph paper / homework geometry | Typst `quadrille` 0.1.0 | Typst package submission describes axes, exact grid/scale, points, vectors, functions, cropping, no package dependencies. Its package license/version and 0.15.2 behavior still need source-of-record verification. | New research lead only. Probe on pin and audit license before any disposition. |
| Math function plots with CeTZ | Typst `simple-plot` 1.1.1 | Typst Universe result says it is built on CeTZ; the existing UAPE no-LGPL-chain rule rejects CeTZ-dependent packages. | **Do not adopt** under present constraint; no reversal without qualifying license/scope evidence. |
| Scientific plotting and charts in Typst | `lilaq` 0.6.0 | Existing evidence records an MIT chain and offline render; Cycle 2 reproduced one lilaq fixture twice byte-identically, but this is limited smoke evidence, not full validation. | ADOPT-PENDING-PROBE in the current proposal; implementation still requires a separate recorded approval. |
| Physics notation and calculations | Typst `physica`; Python SymPy/SciPy; unit-aware data validation (e.g., Pint as a future candidate) | Not diagram renderers. Unit conversion and numerical computation must be separated from visual design and be testable. No candidate here is validated by this research for all UAPE workflows. | New probes only after package identity, license chain, and pin compatibility are established. |
| Physics diagrams and mechanics | inknertia, typed-physics, cetz-feynman-lite; Typst `patatrac` surfaced as another physics diagram lead | Existing ADR marks the named CeTZ chain **REJECT**; no new package should be presumed free of that transitive dependency. Physics assertions need domain checks, not just a successful compile. | Preserve existing REJECT status. Investigate a new package only after full dependency/license scan. |
| Chemistry structures/reactions | RDKit; Typst typed-smiles/molchemist | UAPE Cycle 2 smoke-tested RDKit 2026.9.3 for repeated SVG and invalid-SMILES handling. Existing ADR rejects Typst chemistry candidates on CeTZ chain. | RDKit remains the viable opt-in proposal; verify wheel provenance, exact API, alt/sidecar, error recovery, and production fixture suite. Do not include unreviewed extras. |
| Chemistry authoring UI | `chemvas` 0.32.0 surfaced on PyPI | PyPI page describes editable molecule/reaction drawings and SVG/PDF/PNG/TIFF export; requires Python 3.12+, so incompatible with current Python 3.11 target. Desktop GUI is not a headless fallback. | Defer unless project Python target changes through a separate decision and automated CLI/headless behavior is proven. |
| Biology sequences, trees, genome figures | Bio.Phylo/Biopython; genotypst; typshade; dna_features_viewer; iplotx | Existing ADR has license/chain blockers: genotypst rejected on bundled WASM chain; Biopython and dependents deferred for license clearance; typshade deferred for GPL-2.0-only. | Preserve existing dispositions. No broad “biology supported” claim; use neutral tree/table rendering only where semantics can be retained. |
| Structural biology and molecular interactions | `bindview` 0.5.0, PandaMap/PandaPPI surfaced as exploratory PyPI leads | Bindview requires Python 3.12+; optional PLIP is GPL-2.0. Other new packages make broad publication claims that require independent scientific benchmark, input fixture, license, and reproducibility review. | Not current-target candidates. Do not install optional GPL extras. Human/domain review and fixture-based validation required before adoption. |
| Materials/chemistry publication plates | `mintmatter` 0.2.0 surfaced on PyPI | Claims support for CIF/POSCAR/XYZ/XRD/spectra/electrochemistry, manuscript plates, alt text and source specs. Claims are package-author descriptions, not independent validation. Check license, Python floor, I/O readers, scientific calculations, and exact output semantics. | Exploratory. Do not use as fallback until package and calculations are independently audited; avoids presenting marketing copy as verified fact. |
| Statistics and statistical reporting | SciPy `stats`, statsmodels, Matplotlib/Seaborn | SciPy provides statistical and numerical methods; statsmodels provides model estimation/inference and graphics. Visualization does not certify statistical validity. Reports should include model, assumptions, sample size, uncertainty, and multiple-testing policy. | Core tools are candidates for analysis only. Pin versions; keep tables/summary values in a semantic data artifact; render from validated results. |
| Machine learning figures | scikit-learn visualizers + Matplotlib | PyPI research result reflected a Python 3.12 minimum in current metadata, incompatible with project Python 3.11. Not required for the renderer pipeline. | Defer within current baseline; no dependency change. If future Python target changes, evaluate exact wheel and plotting-specific tests. |
| Graphs, flowcharts, proof trees, concept maps | Typst native shapes / `typart`; Python Graphviz, NetworkX, Matplotlib | `typart` 0.2.0 submission notes removal of CeTZ dependency, but package version/license and runtime behavior still need verification. Graphviz requires a system binary for many Python wrappers. Network diagrams are not proofs. | Prefer dependency-free Typst or current Matplotlib primitives for simple diagrams. Graphviz/NetworkX are separate candidates; require offline/system-binary controls. |
| Formal reasoning / theorem proof visualization | SymPy logic for symbolic Boolean work; theorem-prover projects only as separate research candidates | Some surfaced projects are experimental or noncommercial (e.g. CC BY-NC); others require external provers/system binaries. No generic verbal/non-verbal reasoning renderer establishes correctness. | Do not deploy a solver as an answer key without proof validation and human review. Keep reasoning engine and renderer as separate components. |
| Verbal reasoning | authored question banks, validated rubrics, typographic layout | This is a content/assessment domain, not a renderer package category. Must control reading level, ambiguity, source/rights, answer-key correctness, cultural bias, and age appropriateness. | No “all verbal reasoning supported” claim. Accept authored content and render it using ordinary text/table primitives. |
| Non-verbal reasoning | validated item schemas for matrices, rotations, series, spatial transformations; vector diagrams | Requires item-level truth tables/transform checks and psychometric validation. Image generation is not a reliable answer-key engine. | Use deterministic primitives or reviewed vector assets derived from item data. Mark generated items as drafts until human-verified. |
| Publication figure style checking | `paperplot`, `cnsplots`, `pltx`, `figurekit` surfaced in research | Existing ADR defers cnsplots and paperplot; Cycle 2 metadata preflight found a known LGPL component in the cnsplots SciPy wheel chain and 32 distributions without license metadata. New `figurekit` claims reproducible SVG/PDF and alt manifests but currently requires Python 3.12+ and has not been checked against UAPE policy. Matplotlib exports to vector formats and offers format-dependent metadata, but metadata is not equivalent to PDF/UA figure tagging; a proposal for SVG-level figure alt text is not evidence that installed versions support it. | Do not reopen rejected/deferred decisions by marketing claims. No cnsplots install. FigureKit is research-only; version/license/dependency, output and false-negative controls must be tested. Matplotlib can be a visual/data renderer but must have separately validated semantic description and accessible-document wrapping. |
| Scientific figure source/data preservation | `pydfig` 0.2.0 surfaced on PyPI | Claims to embed plot data/SMILES/structure in metadata; this may aid provenance but is not alternative text, accessible tagging, nor a fallback renderer. Metadata may also be stripped by social networks. | Optional research item only. Do not treat embedded data as accessibility or as proof of scientific correctness. |
| Raster/vector conversion | Pillow/OpenCV for decode/normalization; pyvista-vector for specialized scientific projection; SVG/PDF from source data | A raster can be traced into vector paths, but that changes representation, not scientific content; text in raster becomes shapes and is not semantically accessible. The new pyvista-vector source claims vectorization of raster screenshots but must be tested for topology, color legend, label fidelity and license; its status is not equivalent to a raw-data render. | Conversion is a last-resort visual compatibility path only, never the semantic or scientific fallback. Preserve original, record conversion and retain alt + data-sidecar. |

## Candidate tiers

### Tier A — current, reusable foundation (not a statement that all are installed here)

- Typst 0.15.2 as repository evidence pin. Official docs document `figure(alt:)`, `image(alt:)`, and compile failure when PDF/UA-1 alt is missing. The newly run P-05 probe found that this compile-time gate is not enough: for a shape-only figure the generated PDF structure contained `/Alt` but an empty `/K []` and no `/Pg`, while an SVG image had `/Alt`, `/K [0]`, and `/Pg`. The shape-only figure compiles under `ua-1`, yet its alt may be orphaned from assistive technology. This corresponds to Typst issue #8826 (reported on 0.15.1); 0.15.2 has not been fully validated with AT. Treat this as an accessibility blocker, not as a supported fallback.
- Python numerical stack already declared in `pyproject.toml`: NumPy, Matplotlib; Typst binding. Additional SciPy/statsmodels/SymPy are not blanket requirements and should be added only for a named feature.
- Cycle 2 evidence: limited isolated render smoke probes for lilaq 0.6.0, schemdraw 0.23, and RDKit 2026.9.3 only. These did not install production dependencies or implement the renderer API.

### Tier B — candidate probing queue

Probe only after license and environment gates: quadrille, physica, typart 0.2.0, any CeTZ-free plot option, new chemistry/biology packages, FigureKit, pydfig, and pyvista-vector. For each candidate: exact package version/commit, license chain, wheel/source hashes, transitive/system dependencies, offline cache source, minimal positive/negative fixtures, alt placement, SVG sidecar, repeat-output hash, and exact Python/Typst pin.

### Tier C — do not use as silent fallback

- Packages rejected for LGPL/CeTZ or bundled WASM license chains; packages with GPL extras; noncommercial licenses; Python versions outside the project target; remote-data or hosted rendering services; AI image generation when exact scientific values or item correctness must be preserved.
- Generic screenshot tracing, OCR-only figures, or “best effort” rasterization where a plotted value, molecule bond, circuit connection, or reasoning answer may be changed without notice.

## Fail-safe rendering ladder (proposal, no implementation authority)

1. **Preflight canonical content.** Validate content schema, source hash, data type/units, figure ID, renderer version/pins, and user-authored meaningful alt. Store immutable input data plus a structured text sidecar (description, axes/units, series labels, transformations, provenance, warnings). No renderer should invent missing data.
2. **Primary renderer.** Render from the same normalized semantic input. Prefer SVG or Typst-native vector output for line art/charts; use native text, not text baked into pixels. Record output SHA-256 and renderer diagnostics.
3. **Domain-compatible secondary renderer.** Only if an independently implemented fallback accepts the same canonical input and has passed equivalence controls. Example: data plot → Matplotlib fallback; circuit → schemdraw only if it is not already the failed primary; chemistry → RDKit only for a valid molecular graph. Do not use a different renderer merely because it can draw something visually similar.
4. **Deterministic raster fallback.** Allowed only for a visual asset with intact data/description and a pinned rasterizer. Preserve the canonical input and sidecar. Raster conversion cannot repair semantic loss and is not an accessibility guarantee.
5. **Visible placeholder.** If no safe equivalent can be rendered, emit a clearly labeled “Figure unavailable” placeholder with figure ID and a machine-readable diagnostic; retain authored alt and sidecar. Never silently substitute, regenerate scientific data, expose exception text in the page, or call the degraded PDF clean.

**Alt rule:** author the description once for the semantic figure, not once per renderer. If the figure body is a single image, use the image’s `alt`; if the composition itself is one semantic unit, use `figure(alt:)`; never set both redundantly. Complex/data-rich figures need an associated text sidecar. A sidecar does not establish PDF accessibility by itself.

**PDF/UA caution:** Typst documentation says PDF images as inputs are not supported for PDF/UA-1 and recommends SVG instead; the same docs state that image alt is required and missing alternative text causes a UA-1 export failure. The exact compiler behavior still must be tested on UAPE’s verified 0.15.2 binding and export path. A compile pass is not full accessibility proof; run a validator and human/assistive-technology checks under the existing gates.

## What qualifies as an academic-grade candidate

A candidate must pass all applicable controls before being called supported:

1. Correctness against domain reference fixtures (e.g., molecule stereochemistry; sequence alignment coordinate/labels; circuit connectivity; statistical intervals and units; plot axes and uncertainty).
2. Complete license/SBOM review, including transitive, bundled WASM, native libraries, fonts, and optional extras; no blocked terms.
3. Exact supported Python/Typst version and offline install/build proof.
4. Deterministic repeat render and stable metadata, with seeded randomness documented.
5. Vector or print-appropriate output inspected at target physical size; grayscale/color-vision control where applicable.
6. Alt text, semantic wrapper, sidecar and PDF tag checks with positive and negative tests.
7. Failure injection for missing/corrupt asset and renderer exception; placeholder + diagnostic, no silent content substitution.
8. Citation/attribution and provenance export; scientific assumptions not inferred silently.

## Scope boundary and exact next action

This research **does not** establish every package or tool that exists, and does not prove “academic grade” globally. It is a current candidate map drawn from official Typst documentation/registry, PyPI project pages, and project GitHub sources discoverable under the environment’s network restrictions. Current ADR-0013 dispositions remain unchanged except for the separately recorded cnsplots dependency-license preflight. No packages from this search were installed, and no renderer, dependency, CI, FA, or contract changes are authorized by this document.

Next: classify any new candidate as adopt/reject/defer, then authorize only a bounded probe list. Start with the existing proven workflow: Matplotlib for data plots; lilaq for opt-in Typst plotting; schemdraw for circuits; RDKit for molecular structures; and generated placeholders as the non-semantic failure fallback. Treat biology, formal reasoning, and verbal/non-verbal assessment as limited until candidate-specific reference fixtures and licenses are cleared.

## Source register (official project/package sources)

- Typst package repository, versioned manifests, package cache conventions: https://github.com/typst/packages
- Typst accessibility guide: https://typst.app/docs/guides/accessibility/
- Typst `figure` reference: https://typst.app/docs/reference/model/figure/
- Typst `image` reference: https://typst.app/docs/reference/visualize/image/
- Typst PDF export / PDF-UA restrictions: https://typst.app/docs/reference/pdf/
- NumPy: https://pypi.org/project/numpy/
- SciPy: https://pypi.org/project/scipy/
- SymPy: https://pypi.org/project/sympy/
- statsmodels: https://pypi.org/project/statsmodels/
- scikit-learn: https://pypi.org/project/scikit-learn/
- Matplotlib: https://pypi.org/project/matplotlib/
- RDKit: https://pypi.org/project/rdkit/
- Schemdraw: https://pypi.org/project/schemdraw/
- PyVista Vector: https://pypi.org/project/pyvista-vector/
- Chemvas (Python 3.12+): https://pypi.org/project/chemvas/
- Bindview: https://pypi.org/project/bindview/
- Typst Quadrille submission: https://github.com/typst/packages/pull/5931
- Typst simple-plot submission (CeTZ-based): https://github.com/typst/packages/pull/3815
- Typst math-plot submission (closed; illustrates name/extension and licensing checks, not an approved candidate): https://github.com/typst/packages/pull/5814
- FigureKit: https://pypi.org/project/figurekit/
- dFIG reference implementation: https://pypi.org/project/pydfig/
- Matplotlib `savefig` output/metadata contract: https://matplotlib.org/stable/api/_as_gen/matplotlib.pyplot.savefig.html
- Matplotlib SVG backend metadata contract: https://matplotlib.org/stable/api/backend_svg_api.html
- Biopython Bio.Phylo tutorial: https://biopython.org/docs/latest/Tutorial/chapter_phylo.html
- RDKit drawing API: https://www.rdkit.org/docs/source/rdkit.Chem.Draw.html
- Typst issue #8826: pure-vector-only figure alt may compile with empty structure kids / no page association: https://github.com/typst/typst/issues/8826
- Typst issue is not proof of resolution in 0.15.2; P-05 fixture on 0.15.2 reproduced the empty `/K` and missing `/Pg` shape-only structure. Evidence and limitations: `evidence/adr-0013/cycle2-probe-run-2026-12-19.md`.