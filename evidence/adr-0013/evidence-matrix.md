# Phase 0 — STEM renderer evidence matrix (no production changes)

Date: 2026-12-18 · Branch `arena/e2fdb779-uape` @ `c181903` · Python 3.11.2 ·
typst-py **0.15.2** · Linux x86_64 · registry mirror `github.com/typst/packages` pin
`fad4d9917ceb94e5633fd6e0816c8159b760d31b` (blobless sparse checkout at
`/tmp/typst-packages`) · scratch venv `.cache/stem-probes/venv` (project env untouched).

Raw logs (committed alongside): `logs/baseline-suite.txt`, `logs/typst-probe-results.json`
(full tree sha256 + per-attempt errors), `logs/python-probe-results.json`,
`logs/pypi-identity.txt` (PyPI JSON dump), a local, uncommitted pip freeze (31-line
resolved transitive set), `logs/probe-commands.txt`.

Probe method: a candidate is **verified on the pin** only if a minimal fixture compiled or
rendered with typst-py 0.15.2 (Typst family) or CPython 3.11 (Python family) from
recorded local inputs. Typst compiles used `package_path=package_cache_path=
/tmp/typst-packages/packages` — every imported package was present in that tree, so no
network fetch could occur (a missing package would have raised a download error; none
did). Python probes ran only in the scratch venv. Every first-attempt failure is retained.

> **CORRECTIONS NOTE — 2026-12-19 (Cycle 3, R-1 + X11; visible recorded correction, never a silent edit).**
> The header line above ("typst-py **0.15.2**") and §D's "typst-py 0.15.2" record the
> **typst-py PyPI binding package version** the probe environment ran, not a Typst
> compiler release. Recorded ruling, verbatim per MOP-STEM-C3 R-1: *"pin 0.15.2 is the
> draft error reversed by C1, MOP-STEM-001 v1.0-F §5.5; source: official releases page,
> fetched 2026-12-19."*
>
> Fetched evidence (2026-12-19): latest Typst **compiler** release **v0.15.1**
> (2026-07-17, tag SHA `9dfd3a0…`, marked "Latest"); the 0.15.x compiler line is
> 0.15.1 → 0.15.0 → 0.15.0-rc.1; **no 0.15.2 compiler tag, release, or changelog entry
> exists** (github.com/typst/typst/releases — GitHub API, fetched 2026-12-19). On PyPI
> the `typst` binding has a 0.15.x line of 0.15.0 → 0.15.2 (0.15.2 uploaded 2026-11-05;
> **no binding 0.15.1 exists** — PyPI JSON API, fetched 2026-12-19); the 0.15.2 binding
> wraps compiler 0.15.1 (corroborated by README §13.2 "wheel reports 0.15.2 / PDF
> metadata reports Typst 0.15.1" and BUILD.md §13.3 "typst-py 0.15.2 wrapping typst
> 0.15.1"). The authoritative **compiler-pin constant is 0.15.1**
> (`STEM_Authoritative_Extract_Bundle_v1.0.md` E-1, v1.0-F §4 Table 4).
>
> The raw logs in `logs/` remain untouched as point-in-time records of the binding
> version that actually ran. Per-run dispositions in tables A/B predate the
> ADR-0013-RES-1/RES-2/RES-3 rulings (bundle E-3/E-4, verbatim, which govern where they
> conflict — see the corrections note on `docs/adr-0013-stem-renderer-set.md`). P-01
> remains the probe-day duty: print the compiler version; any 0.15.x bump requires a
> fresh P-01 probe and a recorded re-baseline. Original text preserved unchanged; this
> entry remains evidence for a PROPOSED ADR — no implementation is authorized.

---

## A. Typst family (source: registry mirror; artifact identity = sha256 of package tree,
full values in `logs/typst-probe-results.json`)

| # | Candidate | Version | Licence (manifest) | Dep graph (source imports) | Min compiler | Probe (command → result) | Disposition |
|---|---|---|---|---|---|---|---|
| T1 | **inknertia** (ploliver/inknertia) | 0.1.0 (only) | MIT | → **cetz** (core: lib.typ, feynman.typ, newtonian.typ, spacetime.typ) | 0.14.0 | `probe_typst.py` → RENDER_OK (tree `9ef7f463…05917`, PDF 11,014 B) | **REJECT — LGPL chain** (cetz) |
| T2 | **typed-physics** (GeronimoCastano/typed-physics) | 0.3.0 (4 versions) | MIT | → **cetz** (core: src/lib.typ, mechanics/fbd.typ, electricity/*) | none stated | same → RENDER_OK (tree `dab2c635…10feb`, 9,836 B) | **REJECT — LGPL chain** |
| T3 | **cetz-feynman-lite** (ZhouRui-xzit) | 0.1.0 | MIT (own) | → **cetz** (core src/render.typ; tidy only in docs) | 0.15.0 | same → RENDER_OK (tree `0c2b90e9…0c8c6`, 6,501 B) | **REJECT — LGPL chain** |
| T4 | **typed-smiles** (GeronimoCastano) | 0.14.0 (20 versions) | MIT (own) | → **cetz** (core: src/molecule/*, src/reaction/*) + chemformula (MIT) | 0.15.0 | same → RENDER_OK (tree `2d59048a…d9f69b`, 5,547 B) | **REJECT — LGPL chain** |
| T5 | **molchemist** (rice8y/molchemist) | 0.1.6 (7 versions) | MIT AND BSD-3-Clause AND Apache-2.0 AND (Apache-2.0 WITH LLVM-exception); THIRD_PARTY_NOTICES incl. emscripten/libcxx/musl licences | → **alchemist 0.2.0 → cetz** (alchemist lib.typ line 1 imports cetz:0.5.2 — core, not examples); bundles `molchemist_plugin.wasm` + `molchemist_smiles_plugin.wasm` | 0.14.0 | same → RENDER_OK incl. wasm plugin execution on local SDF (tree `a6956567…475a6`, 5,827 B) | **REJECT — LGPL chain** (via alchemist); wasm/licence stack otherwise reviewable |
| T6 | **genotypst** (apcamargo/genotypst) | 0.12.0 (12 versions) | MIT (own) | **bundled-WASM chain reviewed** (`genotypst-wasm-licence-review.md`, locks copied to `logs/`): `alignment.wasm` 14/14 permissive; `genome_map.wasm` 98/101 permissive + 3 unverified; **`tree.wasm` contains LGPL-3.0-or-later** — `newick-0.11.0` + `sorbus-0.12.1` at exact embedded versions (upstream tag Cargo.toml) + 2 unverified | none stated | `probe_typst.py` v1/v2 API errors retained → **v3 RENDER_OK** (tree `0e5933c6…148ad`); repeat-compile determinism: **identical=True** (`1c3b973c…`) | **REJECT** — no-LGPL-chain constraint (probe facts retained; adoption withdrawn by licence evidence) |
| T7 | **typshade** (rice8y/typshade) | 0.1.4 (5 versions) | **GPL-2.0-only** (manifest) | none (standalone) | 0.13.0 | v1 render FAIL ("MSF empty" — fixture dialect error, retained) → v2 RENDER_OK (tree `f17f33c3…ba57c5`, 19,772 B) | **DEFER — GPL-2.0-only, pending explicit licensing approval** (GPL ≠ MIT) |
| T8 | **cetz** (cetz-package/cetz) | 0.5.3 (26 versions) | **LGPL-3.0-or-later** (manifest + LICENSE) | → oxifmt (MIT OR Apache-2.0) | 0.15.0 | RENDER_OK (tree `c240eb71…74de26`); repeat-compile **identical=True** (`f07493e6…`) | **REJECT — direct LGPL, no-LGPL-chain constraint** |
| T9 | **lilaq** (lilaq-project/lilaq) | 0.6.0 (6 versions) | MIT (own) | → elembic 1.1.1 (MIT OR Apache-2.0; `@preview/my-package` hit is a doc comment), komet 0.3.0 (MIT), suiji 0.5.1 (MIT; cetz only in README/examples), tiptoe (MIT), zero 0.7.1 (MIT) — **no LGPL in chain** | 0.13.0 | RENDER_OK (tree `0e117a14…ace3b`, 17,087 B); repeat-compile **identical=True** (`7661ece2…`) | **ADOPT (proposed)** — scientific plotting |
| T10 | **cetz-plot** (cetz-package/cetz-plot) | 0.1.4 (5 versions) | **LGPL-3.0-or-later** | → **cetz** (LGPL) + tidy (MIT, manual only) | 0.13.1 | v1 render FAIL (API misuse, retained) → v2 RENDER_OK (tree `887f075c…507bc`, 8,870 B) | **REJECT — direct + chained LGPL** |

Chain rule applied as instructed: any candidate depending on CeTZ/cetz-plot violates the
no-LGPL-chain constraint; adoption would require a complete dependency review **and** a
recorded authorized scope change. No such authorization exists — none adopted by assumption.

## B. Python family (identity from PyPI JSON `logs/pypi-identity.txt`; probes in scratch venv)

| # | Candidate | Identity / version | Licence | Requires-python | Deps (direct → resolved) | Probe → result | Disposition |
|---|---|---|---|---|---|---|---|
| P1 | **schemdraw** (cdelker/schemdraw) | PyPI `schemdraw` 0.23, wheel `schemdraw-0.23-py3-none-any.whl` sha256 `b6af33cf175fb7692ed3f71b5d2702c400e009ae26efe76c6fa4f85d34e0fac5` | **MIT** (PyPI field) | ≥3.9 ✓ | core = none; matplotlib extra only (matplotlib already a project dep) | v1 FAIL (API misuse, retained) → **v2 RENDER_OK**, but double-run **identical=False** (SVG embeds non-deterministic metadata — control required) | **ADOPT (proposed), conditional on determinism control** |
| P2 | **figworks** (maiani/figworks) | PyPI `figworks` 0.13.0 | **MIT** (repo LICENSE via api.github.com) | **≥3.12 → INCOMPATIBLE** with supported CPython 3.11: `pip install --dry-run figworks` → "from versions: none" | svg.py, lxml, matplotlib≥3.11, **CairoSVG≥2.8** (native cairo), PyYAML, **vectex≥0.5 (TeX toolchain)** | install rejected on 3.11 (recorded); TeX/native toolchain absent here | **DEFER — Python-version gate + TeX/native toolchain approval required** |
| P3 | **vecwire** (maiani/vecwire) | PyPI `vecwire` 0.3.0 (young: first release line 2026) | **MIT** (classifier + repo LICENSE) | **≥3.12 → INCOMPATIBLE** ("from versions: none") | lxml; `tex` extra → vectex (TeX) | install rejected on 3.11 (recorded) | **DEFER — Python-version gate + publication/maturity evidence + TeX approval** |
| P4 | **pyvista-vector** (pyvista/pyvista-vector) | PyPI 0.3.0, manylinux x86_64 wheel | **MIT** (repo LICENSE) | ≥3.11 ✓ | **pyvista≥0.48 → vtk-9.7.2 (~100 MB native)** + pooch/requests/rich (pooch = remote-data fetch helper — network-path review needed) | dry-run resolution recorded (no install — native mass) | **DEFER — native mass + remote-helper review** |
| P5 | **rdkit** (kuelumbus/rdkit-pypi; rdkit.org) | PyPI `rdkit` 2026.9.3, wheel `rdkit-2026.9.3-cp311-cp311-manylinux_2_28_x86_64.whl` sha256 `e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef` | **BSD-3-Clause** (PyPI field) | none declared; cp311 wheel ✓ | numpy, Pillow — **both already in the project manifest** | **RENDER_OK** (SMILES→SVG+PNG), double-run **identical=True**; `rdMolDraw2D` module absent in this wheel (Draw.MolToSVG used — recorded) | **ADOPT (proposed)** — chemistry structures |
| P6 | **xenopict** (swamidass/xenopict) | PyPI 0.3, py3-none-any | **MIT** (classifier) | ≥3.9 ✓ | colorcet, lxml, matplotlib, networkx, numpy, pydantic✓, **rdkit**, shapely✓, simplejson — plus **UNDECLARED `six`** (import fails without it; metadata defect) | v1 FAIL (`No module named 'six'` — retained) → after installing six: **RENDER_OK**, identical=True | **DEFER — undeclared-dependency defect + second chemistry renderer not justified yet** |
| P7 | **MolPic** | **PyPI 404** (`molpic`/`MolPic`) — canonical identity, artifact, and licence **cannot be established** | unverified | — | — | identity probe failed | **REJECT — identity unverifiable** |
| P8 | **Bio.Phylo** (biopython/biopython) | PyPI `biopython` 1.89, cp311 manylinux wheels | **"Biopython License Agreement" (GitHub license NOASSERTION)** — bespoke, needs explicit clearance | ≥3.10 ✓ | numpy | **RENDER_OK** (newick→PNG via Phylo.draw), identical=True | **DEFER — licence clearance required** |
| P9 | **iplotx** (fabilab/iplotx) | PyPI 1.9.0, py3-none-any | **MIT** (field + classifier) | ≥3.10 ✓ | matplotlib≥3.10.1✓, numpy≥2✓, **pandas≥2 (NEW — not in project manifest)**; networkx used in probe (new) | v1 FAIL (layout=None bug — retained) → with explicit layout **RENDER_OK**, identical=True | **DEFER — adds new runtime deps; needs named user need + dependency approval** |
| P10 | **dna_features_viewer** (Edinburgh-Genome-Foundry) | PyPI 3.1.5, py3-none-any | **MIT** (repo LICENSE) | none declared | matplotlib✓, **Biopython (chain → bespoke licence)**, packaging | **RENDER_OK**, identical=True | **DEFER — inherits Biopython licence clearance** |
| P11 | **cnsplots** (faridrashidi/cnsplots) | PyPI 0.8.0 | **unverified** (empty field, no classifier) | ≥3.10,<4 ✓ | dry-run = **~55 packages** (scanpy, anndata, numba, llvmlite, zarr, scikit-learn, scipy, …) | resolution recorded only (no install — dependency mass) | **DEFER — dependency mass + licence unverified** (see P12 pairing rule) |
| P12 | **paperplot** (gitee.com/geo-tech/paper-plot) | PyPI 0.4.6 | **unverified** (empty field, no classifier; source only on **gitee — unreachable from allowed hosts**) | ≥3.6 ✓ | **declares NOTHING (`requires_dist=None`) yet imports scipy** (undeclared dep; fixed ad hoc in scratch with scipy for the probe) | v1 FAIL (`No module named 'scipy'` — retained) → **RENDER_OK** after ad-hoc scipy; identical=True; warns "Times New Roman not found" (assumes a system font — FA-inventory issue) | **DEFER — with P11: at most one primary or defer both → DEFER BOTH** (unverifiable source/licence, undeclared deps, font assumption) |

## C. Standing constraints applied

- No candidate installed into the project environment (scratch venv only); `pyproject.toml`,
  lockfiles, CI, FA fonts, production code untouched (worktree check at commit time).
- No runtime network fetch in any probe (local package path / pre-fetched wheels);
  remote-data tools (e.g. PubChem-at-build-time) excluded from the production path by rule.
- Fonts: paperplot's Times-New-Roman assumption and any bundled plotting fonts would
  require a separate approved FA disposition — none added.
- LGPL/GPL findings: no adoption without the recorded scope/licence approvals; GPL is not
  treated as equivalent to MIT.

## D. Baseline (deliverable 1)

`logs/baseline-suite.txt`: collection **318 tests**; **317 passed, 1 skipped** (bwrap
control `tests/test_stage2_stem.py:212`), 0 failed, 0 xfailed; **72.37 s**; Python 3.11.2;
Linux 6.1.158+ x86_64; typst-py 0.15.2; external tools: prlimit present, bwrap/pdffonts/
verapdf/gs/java absent. This is the exact pre-change baseline on this checkout.
