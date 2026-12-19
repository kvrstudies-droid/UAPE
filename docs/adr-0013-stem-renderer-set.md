# ADR-0013: STEM Renderer Set (physics, chemistry, biology, plotting, fallback)

> **STATUS AMENDMENT — 2026-12-19 (ADR-0013-AMD-1; visible recorded correction, never a
> silent edit).** ADR-0013 moves **PROPOSED → ACCEPTED for the eligibility correction
> only** (ADR-0013-AMENDMENT, `docs/adr-0013-amendment-eligibility-2026-12-19.md`), with
> the approval recorded in the Cycle-3 acceptance package P7 block at the explicit
> direction of the repository owner (Field Deployment mission brief, 2026-12-19).
> Admission decisions remain per-renderer (Phase-7 admission harness); shipment is a
> separate release decision. Two evidence corrections (C-A1: cetz/cetz-plot declare
> LGPL-3.0-or-later and energy-dia declares GPL-3.0-or-later — they are NOT "MIT";
> C-A2: the numpy 2.4.6 wheel still vendors LGPL-2.1-or-later libquadmath) are recorded
> in the amendment with observed values. The original status text below is preserved
> unchanged as the point-in-time record.

- **Status: PROPOSED — not accepted.** No designated repository approver is recorded;
  this proposal is not approval and grants no implementation authority. **Phase 4
  implementation is forbidden until this ADR is explicitly accepted** by the designated
  approver with recorded scope. ADR-0002–0012 remain architecturally unchanged.
- Evidence: `evidence/adr-0013/evidence-matrix.md` + `logs/` (probe commands, raw JSON,
  baseline suite) + `genotypst-wasm-licence-review.md` (bundled-WASM third-party licence
  chain, closing the reviewer gate item). Probe date 2026-12-18, pin = typst-py
  **0.15.2** / CPython **3.11** / Linux x86_64, registry mirror pin `fad4d991…d31b`.

> **CORRECTIONS NOTE — 2026-12-19 (Cycle 3, R-1 + X11; visible recorded correction, never a silent edit).**
> The pin line above ("pin = typst-py **0.15.2**") and §5's "Typst 0.15.2" carry the
> draft-era conflation reversed by correction **C1**. Recorded ruling, verbatim per
> MOP-STEM-C3 R-1: *"pin 0.15.2 is the draft error reversed by C1, MOP-STEM-001
> v1.0-F §5.5; source: official releases page, fetched 2026-12-19."*
>
> Fetched evidence (2026-12-19): the latest Typst **compiler** release is **v0.15.1**
> (2026-07-17, tag SHA `9dfd3a0…`), marked "Latest"; the 0.15.x release line is
> 0.15.1 → 0.15.0 → 0.15.0-rc.1; **no 0.15.2 tag, release, or changelog entry exists**
> (github.com/typst/typst/releases; typst.app/docs/changelog — GitHub API, fetched
> 2026-12-19). The string "0.15.2" in this entry names the **typst-py PyPI binding
> package version** (PyPI `typst` 0.15.2, uploaded 2026-11-05; no binding 0.15.1
> exists; PyPI JSON API, fetched 2026-12-19) — the binding that wraps compiler 0.15.1
> (corroborated by README §13.2: "The Python `typst` wheel reports `0.15.2`; its
> generated PDF metadata reports `Typst 0.15.1`", and BUILD.md §13.3: "typst-py 0.15.2
> wrapping typst 0.15.1"). The authoritative **compiler-pin constant is 0.15.1**
> (MOP-STEM-001 v1.0-F §4 Table 4, E-1). The original text of this entry is preserved
> above unchanged.
>
> Standing meta-rule (R-1 ruling 4): version constants are verified same-day against
> the official release history on probe day; P-01 prints the compiler version and CI
> asserts equality; any 0.15.x bump requires a fresh P-01 probe and a recorded
> re-baseline.
>
> Additionally (Cycle 3, ingestion rule 1 of `STEM_Authoritative_Extract_Bundle_v1.0.md`,
> SHA256 `af94203c…c01566`): the §1 disposition table in this proposal predates the
> ADR-0013-RES-1/RES-2/RES-3 rulings (v1.0-F §7, verbatim in bundle E-4 and the
> per-tool register Table 8, verbatim in bundle E-3). Where this proposal and the
> bundle conflict, **the bundle text governs**; the conflict is reported in the Cycle-3
> audit delta list, not silently patched here. This ADR remains **PROPOSED**; no
> implementation is authorized.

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

Phase 0 complete (this evidence). **This proposal stops here:** no implementation,
contract activation, dependency change, or CI change occurs until explicit recorded
approver acceptance of this ADR with its scope. Contract design that follows
(`contracts/stem-figure-1.0.0-DRAFT.md`) is proposal material only.
