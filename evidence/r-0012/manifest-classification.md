# Manifest classification — 58 entries, four groups, derived from metadata + actual use

Source: `evidence/adr-0010/logs/env-manifest.txt` (58 name==version lines, sha256
`095e5575f1077f03917a7b22c2743e1c527318bee99cc1a41a0b93e27adc6d79`).
Classification method (brief item 6): dependency metadata (`pip show` Requires /
Required-by) **and** actual use (import grep across `src/`, `tests/`, root `*.py`;
import grep of `evidence/adr-0010/probes/*.py`; `pyproject.toml` dependencies;
`.pre-commit-config.yaml`; `.github/workflows/ci.yml`). No guessed category counts.
The manifest is a **version constraint source, not a hashed lock** (per brief).

Counts: **local project 1 · build/dev tooling 17 · probe-only 2 · application/test 38** (Σ = 58).

## A. Local project (1)

| Package | Evidence |
|---|---|
| `uape-layout-engine==0.1.0` | the repository project itself (editable install, `direct_url.json` editable=true) |

## B. Build / developer tooling (17)

Roots: `pip`, `setuptools`, `meson`, `meson-python`, `ninja`, `patchelf`, `pkgconf`
(PyPI pkgconf 3.0.7.post0 — provides the `pkg-config` binary used by meson during the
native builds), `pre_commit`. Transitives by metadata: `pyproject-metadata` ← meson-python;
`nodeenv`, `identify`, `cfgv` ← pre_commit; `virtualenv` ← (pre-commit environment);
`python-discovery` ← virtualenv; `distlib`, `platformdirs` ← virtualenv;
`filelock` ← python-discovery + virtualenv; `packaging` ← meson-python + pyproject-metadata
(+ shared with application/test consumers pytest/matplotlib/virtualenv — **counted in
group D**, listed here only as a metadata fact; every manifest line is counted exactly once).

Used for: installing/building dependencies and pre-commit hooks (hooks are
`language: system` local hooks). CI installs tooling via `pip install --upgrade pip
setuptools wheel` + `-e ".[dev]"` (ci.yml:86–87).

## C. Probe-only (2)

| Package | Evidence |
|---|---|
| `seenread==0.1.1` | **root** (Required-by: none); requires fonttools/pymupdf/uharfbuzz/unshape; imported nowhere in `src/`, `tests/`, root scripts, or probe scripts (probe-script imports = stdlib + `typst` only). Used by the ADR-0007 P4 extraction probe (docs/adr-0007:61 — verdict recorded, **rejected**: AGPL-3.0-or-later licence + measured false-DIFFERENT rate). Mentioned only in contracts/docs prose, never imported. |
| `unshape==0.5.0` | Required-by: `seenread` only; imported nowhere; probe-only by dependency of the above. |

(These two are why the environment carries an AGPL-licensed distribution: it is an
installed probe leftover, **not** a runtime dependency and not importable from product
code paths. Licence posture unchanged: AGPL prohibited for adoption without external-process
+ licence-authority sign-off.)

## D. Application / test dependencies (38)

Actual-use roots imported in `src/`+`tests/`+root: `pydantic`(+`pydantic_core`,
`annotated-types`, `typing-inspection`, `typing_extensions`), `markdown-it-py`(+`mdurl`,
`mdit-py-plugins`), `PyYAML`, `python-docx`(+`lxml`), `polars`(+`polars-runtime-32`),
`openpyxl`(+`et_xmlfile`), `matplotlib`(+`contourpy`, `cycler`, `kiwisolver`, `numpy`,
`pillow`, `fonttools`, `pyparsing`, `python-dateutil`(+`tzdata`), `packaging`),
`opencv-python-headless` (cv2, vision path), `pymupdf`, `typst`, `pycairo`,
`uharfbuzz`, `shapely`.
Test-only: `pytest`(+`pluggy`, `iniconfig`, `Pygments`), `hypothesis`(+`sortedcontainers`).

Full list (38): PyYAML, Pygments, annotated-types, contourpy, cycler, et_xmlfile,
fonttools, hypothesis, iniconfig, kiwisolver, lxml, markdown-it-py, matplotlib,
mdit-py-plugins, mdurl, numpy, opencv-python-headless, openpyxl, packaging, pillow,
pluggy, polars-runtime-32, polars, pycairo, pydantic, pydantic_core, pymupdf, pyparsing,
pytest, python-dateutil, python-docx, shapely, sortedcontainers, typing-inspection,
typing_extensions, typst, tzdata, uharfbuzz.

## E. Facts relevant to Change A scoping (no implementation — see approval status)

- Lock target = **Linux x86_64 + CPython 3.11** (not universal).
- `typst==0.15.2` must remain unchanged (core pin).
- Local project and tooling (groups A/B) are kept **out of** the third-party runtime/test
  lock scope; group C (probe-only) must also be excluded from the production lock — its
  presence in the manifest reflects historical environment state, not a runtime need.
- `setuptools==66.1.1` (manifest) vs `pyproject.toml` build-system `setuptools>=69.0`:
  resolve via a separately pinned build environment or approved project wheel — never a
  silent baseline upgrade.
- The manifest has no hashes/provenance; a hash lock is a separate, gated deliverable
  (draft ADR-0011).
