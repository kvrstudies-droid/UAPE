# Cycle 2 probe execution record — 2026-12-19 UTC

**Authorization:** owner-approved P-01–P-12 probe scope is recorded in `docs/adr-0013-cycle2-acceptance-package.md`. **This does not authorize implementation.**

## Environment

- Probe Python: CPython 3.11.2 (temporary venv `/tmp/uape-cycle2-probes`; not part of repository).
- Reproducible fixture: `evidence/adr-0013/probes/cycle2_smoke_p02_p03.py`, SHA-256 `da57ba4ed433b5aad2a568a618c143e017a88e4362da9c7e2d54f13d63b603fb`. Command: `/tmp/uape-cycle2-probes/bin/python evidence/adr-0013/probes/cycle2_smoke_p02_p03.py`.
- Typst package runtime: typst-py 0.15.2 was provisioned in a separate temporary baseline venv. No Typst registry package snapshots were downloaded.
- Network/package activity: P-02/P-03 packages downloaded from PyPI into the temporary probe venv only. No repository environment, `pyproject.toml`, lock file, or package vendor directory was modified.
- Full baseline attempted from `git archive` of exact tip `46f5177dee23033a7c205abdb84aac334e178cf4` in `/tmp/uape-cycle2-baseline.MMTVs4`. Full test collection stopped with 2 import errors (`cairo` missing) after reporting 302 collected. No baseline test suite result is claimed. The initial full dependency install failed building Pycairo because pkg-config and the Cairo development dependency are absent. No successful full-suite rerun, hence no Cycle 2 skip reason re-verification.

## P-02 — schemdraw 0.23 smoke probe (partial)

- Install source: PyPI distribution `schemdraw==0.23` in isolated temporary venv; core and SVG rendering only. No project dependency change.
- Fixture: `schemdraw.Drawing(show=False)` with `Resistor()` and `Line().right()`, saved twice to SVG.
- Results: both SVG SHA-256 values were `4d7e818e6dd9dd9e7040a39650d7be2f40581f344932050ffb5a2e33ff1ad3b8`; byte-identical **in this minimal fixture/environment**.
- Disposition implication: this evidence updates only the minimal determinism observation; it does not reverse any prior conditional status or establish robust deterministic export. Additional fixtures, metadata-variation controls, sidecar/alt integration, license chain and offline cache controls are still required.
- Status: **PARTIAL PASS**, not complete P-02.

## P-03 — RDKit 2026.9.3 smoke probe (partial)

- Install source: PyPI `rdkit==2026.9.3` plus resolved numpy/Pillow wheels in isolated temporary venv.
- Fixture: ethanol SMILES `CCO` through `Chem.MolFromSmiles` and `Draw.MolToSVG`; two SVG outputs were SHA-256 `1e330cce4885759b083ee0328aa5ab402e1b2edfceb37206fb2b068b1997f436` and byte-identical. Invalid text `not-smiles` returned `None` (RDKit emitted parser diagnostics to stderr, not into a document).
- Status: **PARTIAL PASS**, not complete P-03. This does not establish license-chain completeness, package offline reproducibility, figure alt/sidecar association, document fallback, PDF output, or publication suitability.

## P-01 — lilaq 0.6.0 smoke probe (partial)

- Registry snapshot: `typst/packages` commit `fad4d9917ceb94e5633fd6e0816c8159b760d31b`, sparse checkout in `/tmp/uape-cycle2-typst-packages`; exact package versions and direct dependency tree previously recorded in `evidence/adr-0013/evidence-matrix.md`. Source was retrieved from GitHub, an allowed host, into `/tmp`, not the repository package vendor path.
- Compiler: typst-py 0.15.2 in the temporary baseline venv. Source fixture: `evidence/adr-0013/probes/cycle2_p01_lilaq.typ`, with a single `figure(alt:)`, simple sine curve, and labeled axes.
- Reproducible command: `/tmp/uape-cycle2-baseline.MMTVs4/venv/bin/python evidence/adr-0013/probes/cycle2_p01_lilaq.py`.
- Two PDF outputs were byte-identical, SHA-256 `8ca3c5cda92e383825925c3bc385570c4376498548b824417a9f846bc32d493a`.
- **Partial pass only:** the source alt attribute was accepted by the compiler; this does not establish PDF/UA, alt extraction, human quality, sidecar association, or negative missing-alt behavior. This does not authorize packaging/vendor changes.

## P-04 — cnsplots license/dependency preflight (render blocked)

- PyPI metadata dry-run command: `/tmp/uape-cycle2-probes/bin/python -m pip install --dry-run --report /tmp/uape-cycle2-cnsplots-resolution.json cnsplots==0.8.0`; resolver produced 63 candidate distributions. No wheels were installed; no cnsplots code was imported or rendered.
- Upstream repository license endpoint: `https://api.github.com/repos/faridrashidi/cnsplots/license` returned BSD-3-Clause for the project itself. Root package PyPI metadata does not declare a license. The resolved SciPy 1.17.1 wheel metadata includes bundled `libquadmath` with LGPL-2.1-or-later terms, a known conflict with the repository's no-LGPL-chain constraint. Further, 32/63 resolved distributions lack both a license field and a license classifier in the resolver metadata.
- Decision for this resolved candidate chain: **REJECT / do not install or render** unless an alternative, fully reviewed LGPL-free dependency resolution is demonstrated. This is a license/dependency preflight negative result, not a render probe. Summary: `evidence/adr-0013/logs/cnsplots-resolution-summary.json`.

## P-05 — Typst alt / PDF-UA-1 control (partial, significant limitation found)

- Reproducible fixture: `evidence/adr-0013/probes/cycle2_p05_typst_alt_ua1.py`; command: `/tmp/uape-cycle2-baseline.MMTVs4/venv/bin/python evidence/adr-0013/probes/cycle2_p05_typst_alt_ua1.py`.
- Compiler/API: Typst 0.15.2 from the isolated baseline venv; compile uses `pdf_standards=["ua-1"]`, `ignore_system_fonts=True`, and `font_paths=[]`; temporary tiny SVG only.
- Compile-time controls: shape-only `figure(alt:)` and `image(alt:)` compile; their respective missing-alt negative controls fail with `PDF/UA-1 error: missing alt text`. Repeated outputs within each single run were identical. Across separate invocations output hashes changed, so no cross-invocation determinism is claimed (timestamp/reproducibility control remains open).
- **PDF structure inspection with the already available temporary PyMuPDF** found a critical distinction: the shape-only figure has `/S /Figure`, `/Alt (A red square)`, but `/K [ ]` and no `/Pg` association. The image case has `/Alt (A red square)`, `/K [ 0 ]`, and `/Pg ...`. The compiler accepting the shape-only export therefore does not prove that assistive technology can encounter its alt text. This matches the concern documented in Typst issue #8826 for pure vector content. We do not claim PDF/UA conformance or accessible delivery from this probe.
- Status: **PARTIAL PASS for compile controls; ACCESSIBILITY BLOCKER for pure-vector-only figures in this fixture**. Needs Typst-pin-specific structure/AT investigation and a validated alternative semantic composition before any implementation decision.

## P-06–P-12

**NOT RUN.** These require a reviewed sidecar contract, external fallback/recovery harnesses, deterministic artifact promotion controls, and/or a fully provisioned build environment. Their absence is not a pass. Renderer implementation remains outside authorized scope.

## Limits

These are isolated smoke probes after authorization—not production renderer integrations and not cycle completion. No accessibility, PDF/UA, universal fallback, CI, release, or implementation claim follows. The default production path and FA inventory were not modified.
