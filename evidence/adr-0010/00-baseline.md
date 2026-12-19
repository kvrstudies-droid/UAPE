# ADR-0010 Phase −1 — Baseline report (2026-12-14)

> Amended per gate HOLD (2026-12-17 session work): environment section split into
> **Resolved probe environment** vs **Repository reproducibility limitation**;
> full manifests, wheel hash, SBOM, registry commit, npm lockfile, Node version and
> untracked-file disclosure archived as evidence files.

## Pre-change state

- **Commit (branch `arena/0ef20f2a-uape`)**: `274e456`
  (ADR-0010 first-pass delivery: docs + evidence only; zero production-code edits
  in that commit — see `git show --stat 274e456`: only `docs/` + `evidence/` files).
- **Prior gate commit re-verified**: `650adba` (ADR-0008, 317 passed + 1 skipped).
- **Worktree**: tracked files clean at gate-HOLD review time; **untracked files
  present and recorded** (see “Untracked files” below).
- **typst pin**: `pyproject.toml` line 42 = `typst==0.15.2` (wheel integrity archived).

## Resolved probe environment (fully recorded)

The probe environment is complete and archived — every probe in this ADR ran inside it:

| Component | Value | Evidence file |
|---|---|---|
| Python | 3.11.2 (`.venv`, CPython Debian build) | `logs/env-digest.txt` |
| Full env manifest (58 packages, `pip list --format=freeze`) | archived | `logs/env-manifest.txt` |
| **typst-py wheel (exact distribution hashed)** | `typst-0.15.2-cp39-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl`, SHA-256 `99fe0916980cab453e60332125e133c737bf3b76efd325b60d055c551e5887a1` | `logs/typst-py-dist-hashes.txt` |
| **Typst core version — distribution SBOM (stronger than build-path string)** | wheel `typst-0.15.2.dist-info/sboms/typst-py.cyclonedx.json` (334 components): `pkg:cargo/typst@0.15.1` (SHA-256 `d1cb79435d128de5d544…`), `typst-layout@0.15.1`, `typst-library@0.15.1`, `typst-pdf@0.15.1`, `typst-render@0.15.1` | archived `logs/typst-py-cyclonedx-sbom.json` |
| typst-py source repo | `github.com/messense/typst-py` (wheel METADATA Project-URL) | wheel METADATA (hashed wheel above) |
| Node (validator probes only) | v22.22.3 | `logs/node-version.txt` |
| npm | 10.9.8 | `logs/env-digest.txt` |
| Probe registry checkout (package sources/licences) | `/tmp/typstpk2` = `github.com/typst/packages` **HEAD `5839164c0dca76a80a8dfdad783630d3d324deb1`** (re-fetch: `git clone --depth1 --filter=blob:none --sparse https://github.com/typst/packages /tmp/typstpk2 && git -C /tmp/typstpk2 sparse-checkout set preview/...`) | recorded here + re-runnable |
| npm validator install | `/tmp/probes2/npmval` with full `package-lock.json` (18/18 packages carry `integrity` hashes) | `logs/npm-package-lock.json` |
| Installed artifacts (probe-only, not in git) | `@typfolio/dev-tools@0.1.0`, `@typfolio/verapdf-wasm@0.1.0` (wasm SHA-256 `22db541a…`, 31 MB) | `logs/env-digest.txt` |

## Repository reproducibility limitation (stated, not hidden)

The **repository** does not pin transitive environments, and this ADR does not
change that (no lockfile production files were added):

- Python: ranges only in `pyproject.toml` (`pymupdf>=1.25`, `types-pymupdf`,
  `pre-commit>=4.2`) — **no Python lockfile** in the repo. Re-resolving ranges on
  another day may select different transitive versions. The probe environment above
  is frozen by `logs/env-manifest.txt` (58 pins) + the hashed typst wheel; probes are
  reproducible from that manifest, not from `pyproject.toml` alone.
- npm/Node: the repo has **no npm project** at all; the validator probe environment
  exists only under `/tmp` and is frozen by `logs/npm-package-lock.json` (integrity
  hashes) + exact Node `v22.22.3`.
- Registry checkout: exact commit recorded above; `main` moves, so licence/source
  quotes in `01-citations.md` are dated 2026-12-14 and anchored to that SHA for
  the packages whose manifests were read from it.
- Offline re-run: `pip install -r <(grep -v '^#' logs/env-manifest.txt)` restores the
  Python side; `npm ci --offline` is **not** claimed — npm install needs registry
  access; the lockfile + integrity hashes verify what was installed when it was.

## Test baseline

- Command: `.venv/bin/python -m pytest -q` (no markers deselected; full suite).
- **317 passed, 1 skipped, 84.82 s** (log: `logs/baseline-suite.log`, file 17120 bytes).
- The single skip is pre-existing: `tests/test_stage2_stem.py:212` — requires a
  bubblewrap-sandboxed container (`_BWRAP_CONTAINER`/`_BWRAP_INNER` env), absent in
  this environment (`bwrap: Operation not permitted`). Recorded as a pre-existing
  environment exception, **not** a test edited by this work.
- Toolchain: Python 3.11.2, typst-py 0.15.2 (wheel hashed above), pymupdf 1.29.5,
  no `typst` CLI, no Rust toolchain, no Java, no Ghostscript, no LaTeX — all
  `command -v` misses recorded in `logs/env-digest.txt`.
- Approver for gate: **none exists in the repository** (no `CODEOWNERS`, no
  approver record). Therefore ADR-0010 ships as *Proposed* (see §4 of the report);
  no production implementation is authorised by this baseline.

## Hashes taken before any ADR-0010 edits (`logs/prechange-hashes.txt`)

SHA-256 of **14 unique files** (15 lines; the file contains one duplicated
`showcase/november_2026_showcase.PDF` entry from the original command —
recorded, harmless): 9 golden artefacts under `tests/baselines/`
(`lcc_calibration/blob_br.png`, `blob_tl.png`, `calibration.json`,
`framed.png`, `uniform.png`, `lcc_probe_v1.{json,png,typ}`,
`vcc_probe.pdf`), 3 showcase files (`november_2026_showcase.{PDF,zip,md}`),
`master.typ`, `pyproject.toml`. Environment digests in `logs/env-digest.txt`
(pip-freeze sha `095e5575…`, pre-commit-config sha `553a3f17…`).
The amendment pass re-hashed the identical file list → `logs/postcheck-hashes.txt`
— **hashes identical**.

## Untracked files disclosed (gate-HOLD requirement)

Present in the worktree, **not produced or modified by this ADR**, not referenced by
any test (`grep -rn "showcase" tests/` → only an unrelated literal
`'Scalar showcase title'` string in `test_stage1_ir.py`; no test opens any
`showcase/` path), and **not included in commit `274e456`** (verified via
`git show --name-only 274e456`: no `.wasm`, no `node_modules`, no archive binaries —
only `docs/`/`evidence/` text):

| Path | SHA-256 | Bytes |
|---|---|---|
| `showcase/november_2026_showcase.PDF` | `3f1878045e880e1643aa07bb57c155f014a8b6863d2d09014d6471a5ff902086` | 2419326 |
| `showcase/november_2026_showcase.zip` | `a7b13a8d9a5694fe63614687329521bf93fd2c4a2d74300d4619765aeee3fca1` | 17294143 |

(Both re-hashed into `logs/untracked-showcase-hashes.txt`; identical to the
pre-change golden hashes → the earlier “clean except two untracked files” wording
now names them explicitly as inert, pre-existing, untracked artefacts.)

## Non-regression chain status

224+1 → 257+1 → 272+1 → 292+1 → 298+1 (`dc6b97b`) → 307+1 (`6184931`) →
**317+1 (`650adba`; re-verified at `274e456`: 317 passed + 1 skipped, identical
golden hashes)**. Baseline green → Phase 0 permitted.
