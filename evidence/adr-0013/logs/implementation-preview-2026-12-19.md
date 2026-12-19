# ADR-0013 bounded implementation preview — test record

**Date:** 2026-12-19 UTC
**Branch:** `arena/2baf828d-uape`
**Base/source baseline:** `46f5177dee23033a7c205abdb84aac334e178cf4`
**Status:** implementation preview only; owner explicitly waived the baseline prerequisite for this bounded non-Cairo work. The full baseline is **UNVERIFIED**, and this is not release evidence.

## Provisioning and versions

- Isolated temporary venv: `/tmp/uape-cycle2-baseline.MMTVs4/venv` (not in repository).
- Python: 3.11.2.
- Typst Python package: 0.15.2.
- Schemdraw: 0.23.
- RDKit: 2026.09.3 (PyPI normalized version for requested `2026.9.3`).
- Typst source registry: `typst/packages` commit `fad4d9917ceb94e5633fd6e0816c8159b760d31b`; the approved pinned package closure was provisioned into `/tmp/uape-deployment-packages` for tests only.
- No packages, wheels, vendor source tree, or built artifacts were added to the repository. Production `pyproject.toml` changes are optional extras only.

## Commands and results

1. `python -m compileall -q src/uape_layout batch_orchestrator.py typst_renderer.py` — PASS.
2. TOML parse of `pyproject.toml`, listing extras — PASS (`dev`, `stem`, `stem-chemistry`, `stem-electrical`).
3. `git diff --check` — PASS.
4. With the pinned offline Typst package path set and the package root temporarily linked at the existing test helper path:

   `PYTHONPATH=src:. python -m pytest -q tests/test_stem_domain_renderers.py tests/test_markdown_figures.py tests/test_stage3_geometry.py`

   — **33 passed**. Coverage includes all Schemdraw allowlisted component constructors, repeated-byte SVG output after stable-ID normalization, RDKit stereochemical SMILES and invalid-input negative control, Lilaq rendering from a local-only package closure, markdown fence integration, missing exact-slot rejection, dimension-preserving placeholder generation, and Typst PDF placeholder compilation/visible identifier.

5. `sudo -n apt-get update` — Debian bookworm, updates, and security endpoints all unreachable locally. No apt packages installed in this sandbox; it still has no `pkg-config`, Cairo headers, or `cairo` module.
6. GitHub Actions PR workflow **Six-Stage Verification Gate #9** (run `50479641791`, commit `dc4006fa64b35447956df1ecaa5e767da1c467e2`) — **SUCCESS** in 2m54s. All steps passed, including Linux tool installation (Cairo/Pycairo prerequisites), Python dependency installation, CWC/FA/LCC/VCC gates, strict all-six-stage suite, wheel test, and trigger evidence upload: https://github.com/kvrstudies-droid/UAPE/actions/runs/50479641791.

The remote CI confirms that the prerequisites can be provisioned on the approved runner and validates this implementation commit. It is not the pre-change test result for base commit `46f5177dee23033a7c205abdb84aac334e178cf4`; the owner explicitly waived that sequencing requirement for this bounded work. The 33 local targeted passes are not by themselves a full baseline.

## Scope and limitations

- `schemdraw`/RDKit are opt-in Python extras; the default dependency set is unchanged. No arbitrary Python execution was added to Markdown STEM fences.
- `lilaq` is a local pinned Typst package, provisioned only when explicitly requested using `STEM_UNIVERSE_PACKAGES`; no network fetch is attempted by the Lilaq adapter.
- Dimensioned placeholders are marked degraded via figure diagnostics and `BookBuildResult.degraded`; they are not clean release output.
- P-05 remains an accessibility blocker for shape-only Typst figures. The targeted tests prove rendering and a visible placeholder, **not** screen-reader accessibility or a complete PDF/UA claim.
- Full baseline, full PDF structure/accessibility review, full build determinism, wheel install, and artifact-promotion gates remain outstanding. Cairo/Pycairo prerequisite trigger is documented in `docs/adr-0013-cairo-prerequisite-proposal.md`.
