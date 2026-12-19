# ADR-0013: STEM Renderer Set (physics, chemistry, biology, plotting, fallback)

- **Status: ACCEPTED WITH CONDITIONS — implementation-development scope recorded 2026-12-19.** The repository owner/designated approver accepted opt-in implementation development for **lilaq 0.6.0, schemdraw 0.23, and RDKit 2026.9.3**, plus the renderer-independent failure safety rail. Scope, exclusions, the P-05 accessibility blocker, and the baseline execution stop are recorded in `docs/adr-0013-cycle2-acceptance-package.md`. This does not accept other candidates, change rejected/deferred dispositions, or activate the separate STEM Figure Contract draft. ADR-0002–0012 remain architecturally unchanged.
- Evidence: `evidence/adr-0013/evidence-matrix.md` + `logs/` (probe commands, raw JSON,
  baseline suite) + `genotypst-wasm-licence-review.md` (bundled-WASM third-party licence
  chain, closing the reviewer gate item). Probe date 2026-12-18, pin = typst-py
  **0.15.2** / CPython **3.11** / Linux x86_64, registry mirror pin `fad4d991…d31b`.

## 1. Decision summary (per-tool dispositions)

| Family | Candidate | Disposition | One-line reason |
|---|---|---|---|
| Typst physics | inknertia 0.1.0 | **REJECT** | core imports CeTZ → LGPL chain |
| Typst physics | typed-physics 0.3.0 | **REJECT** | core imports CeTZ → LGPL chain |
| Typst physics | cetz-feynman-lite 0.1.0 | **REJECT** | core (src/render.typ) imports CeTZ → LGPL chain |
| Typst chemistry | typed-smiles 0.14.0 | **REJECT** | core imports CeTZ → LGPL chain |
| Typst chemistry | molchemist 0.1.6 | **REJECT** | alchemist 0.2.0 core imports CeTZ → LGPL chain (own licence otherwise permissive; wasm bundle noted) |
| Typst biology | **genotypst 0.12.0** | **REJECT** | bundled-WASM licence review found **LGPL-3.0-or-later** at exact embedded versions (`newick-0.11.0`, `sorbus-0.12.1` in `tree.wasm`) + 5 unverified crates → no-LGPL-chain constraint (evidence: `genotypst-wasm-licence-review.md`) |
| Typst biology | typshade 0.1.4 | **DEFER** | GPL-2.0-only — pending explicit licensing approval; GPL ≠ MIT |
| Typst plotting | cetz 0.5.3 | **REJECT** | LGPL-3.0-or-later (constraint) |
| Typst plotting | cetz-plot 0.1.4 | **REJECT** | LGPL-3.0-or-later + CeTZ chain |
| Typst plotting | **lilaq 0.6.0** | **ADOPT (proposed)** | MIT chain (elembic/komet/suiji/tiptoe/zero all MIT-or-Apache), on-pin offline render, deterministic |
| Python electrical | **schemdraw 0.23** | **ADOPT (proposed), conditional** | MIT, pure-Python on existing matplotlib stack; **must pass determinism control** (double-run byte mismatch recorded) |
| Python electrical | figworks 0.13.0 | **DEFER** | requires Python ≥3.12 (incompatible with 3.11 target); CairoSVG native + vectex TeX toolchain unapproved |
| Python electrical | vecwire 0.3.0 | **DEFER** | requires Python ≥3.12; young (0.3.0, 2026); TeX extra unapproved |
| Python 3D | pyvista-vector 0.3.0 | **DEFER** | vtk ~100 MB native mass; pooch remote-helper needs network-path review |
| Python chemistry | **rdkit 2026.9.3** | **ADOPT (proposed)** | BSD-3-Clause, cp311 wheel, deps (numpy/Pillow) already pinned, deterministic render |
| Python chemistry | xenopict 0.3 | **DEFER** | undeclared dependency `six` (metadata defect); second chemistry renderer unjustified |
| Python chemistry | MolPic | **REJECT** | PyPI 404 — identity/artifact/licence unverifiable |
| Python biology | Bio.Phylo (biopython 1.89) | **DEFER** | Biopython License Agreement (NOASSERTION) — clearance required |
| Python biology | iplotx 1.9.0 | **DEFER** | adds new runtime deps (pandas/networkx) — needs named user need + dependency approval |
| Python biology | dna_features_viewer 3.1.5 | **DEFER** | MIT itself, but chain includes Biopython licence |
| Journal plots | cnsplots 0.8.0 | **DEFER (with P12)** | ~55-package dependency mass; licence unverified |
| Journal plots | paperplot 0.4.6 | **DEFER (with P11)** | source gitee-only (unverifiable here), declares no deps yet imports scipy, assumes Times New Roman (FA issue). **Rule applied: at most one primary or defer both → DEFER BOTH** |

**Smallest coherent set that passed Phase 0: `lilaq`, `schemdraw`, `rdkit`.**
(genotypst passed its render and determinism probes but is rejected on its
bundled-WASM licence chain — §3.) The candidate list is **not approved scope** — it
becomes scope only if/when this ADR is explicitly accepted.

## 2. Adopted-candidate detail (proposed)

### 2.1 lilaq 0.6.0 — Typst scientific plotting
- **Closes:** no general scientific plotting capability in the pinned template (feature
  matrix: plotting limited to hand-built CeTZ-free primitives; matplotlib only for STEM
  raster/SVG via Stage 2).
- **Licence chain:** lilaq MIT; elembic (MIT OR Apache-2.0), komet MIT, suiji MIT
  (CeTZ references README/examples only), tiptoe MIT, zero MIT. **No LGPL/GPL.**
- **Reproducibility/offline:** tree sha256 `0e117a141a16830248704f45ea5a22897bcb5f978647904b45a9e489973ace3b`;
  compiled offline via `package_path`; repeat-compile PDF sha256 identical
  (`7661ece235158d99…`). Registry pin recorded.
- **Output/failures:** vector PDF page content; failure mode on missing dep = Typst
  compile error (document-level fail-closed today).
- **Existing gates:** must be added to `vendor_typst_packages` snapshot (Phase 4) —
  default path byte-identity preserved by opt-in usage only.
- **Reversal evidence:** upstream relicensing to copyleft; a determinism regression on the
  pin; a smaller MIT plotting candidate with equal coverage.

### 2.2 schemdraw 0.23 — Python electrical schematics
- **Closes:** electrical/circuit figure production (no candidate previously in repo).
- **Licence:** MIT (PyPI); wheel sha256
  `b6af33cf175fb7692ed3f71b5d2702c400e009ae26efe76c6fa4f85d34e0fac5`.
- **Dependencies:** pure-Python core; rendering rides the **existing** matplotlib pin —
  no new transitive runtime deps for the basic SVG path.
- **Reproducibility/offline:** offline render OK; **double-run byte identity FAILED**
  (SVG embeds non-deterministic metadata) → adoption is **conditional** on a Phase-4
  determinism control (suppress date/hash-varying metadata; test asserted byte-identity).
- **Output/failures:** SVG/PNG via matplotlib; failure = Python exception (must map to
  the proposed per-figure fallback, §contract).
- **Existing gates:** output enters through the same figure QA (alt text, colorspace);
  matplotlib already exercised by Stage 2.
- **Reversal evidence:** determinism control not achievable; upstream licence change.

### 2.3 rdkit 2026.9.3 — Python chemistry structures
- **Closes:** molecule structure rendering (SMILES → structure) — the only chemistry
  candidate whose identity, licence, and wheel all verified.
- **Licence:** BSD-3-Clause; wheel sha256
  `e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef`
  (`cp311-cp311-manylinux_2_28_x86_64`).
- **Dependencies:** numpy + Pillow — **already in the project manifest** (no new pins).
- **Reproducibility/offline:** render probe SVG+PNG offline; double-run identical=True.
  Note: `rdMolDraw2D` absent in this wheel build — `Draw.MolToSVG` path verified instead
  (recorded; integration must use the verified API only).
- **Output/failures:** SVG/PNG; deterministic given same input (verified); failure =
  invalid SMILES → None → must fail closed (placeholder), never silent.
- **Existing gates:** FA unaffected (no fonts); QA colorspace/alt checks apply to output.
- **Reversal evidence:** licence change; determinism regression; wheels no longer
  published for the supported platform/Python.

## 3. Rejected candidates — reversal conditions

- **CeTZ chain (inknertia, typed-physics, cetz-feynman-lite, typed-smiles, molchemist,
  cetz, cetz-plot):** reversal requires (a) upstream licence change, or (b) a **recorded
  authorized scope change** with a complete dependency review — neither exists.
- **genotypst 0.12.0 (bundled-WASM chain):** the Phase-0 third-party licence review of
  all three shipped wasm artefacts and their full `Cargo.lock` trees found
  **LGPL-3.0-or-later** in `tree.wasm` at the exact embedded versions (`newick-0.11.0`,
  `sorbus-0.12.1`, both `LGPL-3.0-or-later` per upstream tag `Cargo.toml`), plus five
  unverified crates (`itertools`, `rustc_version`, `derefable`, `identity-hash`,
  `pest`). `alignment.wasm`'s chain is fully permissive; that does not save the package.
  Reversal requires (a) upstream relicensing/replacement of `newick`+`sorbus` with
  re-issued wasm artefacts and a re-run of the licence review (new hashes), or (b) a
  **recorded authorized scope change** accepting an LGPL-3.0-or-later
  build-time-linked chain — neither exists. Full method, inventories, and failure log:
  `evidence/adr-0013/genotypst-wasm-licence-review.md`.
- **MolPic:** reversal requires an established canonical identity with release artifact
  and licence.

## 4. Deferred candidates — triggers

typshade → explicit GPL licensing approval · figworks/vecwire → Python ≥3.12 target
decision + TeX/native toolchain approval (+ maturity evidence for vecwire) ·
pyvista-vector → native-mass + remote-helper (pooch) review · xenopict → upstream
declares `six` + justification for a second chemistry renderer · Bio.Phylo and
dna_features_viewer → Biopython licence clearance · iplotx → named user need + new-dependency
approval · cnsplots/paperplot → per-candidate licence/source verification (deferred pair).

## 5. Non-claims

This ADR (if accepted) would not adopt every researched tool; would not claim complete
figure coverage, accessibility, or determinism beyond the recorded probes; would not
change CWC/FA/LCC/VCC 1.0.0, Typst 0.15.2, PDF/A-2u, or CI policy by itself; would not
permit runtime network fetches, LGPL chains, or font-inventory changes without their own
approvals.

## 6. Phase gating

Phase 0 evidence and bounded Cycle 2 P-01–P-05 probes are recorded. The owner accepted
implementation-development scope for the three proposed candidates and failure safety
rail. On 2026-12-19 the owner explicitly overrode the exact-tip baseline prerequisite for
bounded non-Cairo implementation work only. The **pre-change base** baseline remains
UNVERIFIED because local Pycairo/Cairo prerequisites could not be installed. The approved
GitHub Actions runner later provisioned them and passed the full six-stage strict workflow
on implementation commit `dc4006fa64b35447956df1ecaa5e767da1c467e2` (run `50479641791`).
That validates the implementation tree but does not retroactively certify the old base
commit. P-05 accessibility review remains a release blocker; do not claim complete PDF/UA
or release readiness. See `docs/adr-0013-cycle2-acceptance-package.md`.

The separate `contracts/stem-figure-1.0.0-DRAFT.md` remains **not accepted / not activated**.
Contract acceptance, CI activation, or broader candidate scope needs its own explicit
record after implementation tests and resolution of the P-05 PDF structure finding.
The new decision does not alter existing accepted contracts or ADR-0002–0012.
