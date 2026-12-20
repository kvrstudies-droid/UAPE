# FDE Report — Release Ergonomics: one-command Operator Studio

Date: 2026-12-19 · Branch: `arena/b2f3179e-uape` · Base: `main@7825f2e`
Mission: make "run the studio and see it in a browser" a single,
reproducible, offline command — and prove it in CI.

## 1. Release verdict

**PASSED_BRANCH — RELEASE CANDIDATE.**
Release gate `scripts/build_release_manifest.py --outdir dist-release` →
`release-checks.json`: **33 checks, OVERALL: PASS** (failed: []) — INV-001..010
and INV-017..032-studio all green and **unchanged** (no new invariants).
Full suite on the clean-bootstrapped tree: **453 passed, 2 skipped** — baseline
preserved exactly. One-command launch proven: `scripts/run_studio.sh` →
HTTP 200 on http://localhost:8080 with the ten-tab shell.

## 2. Phase status

| Phase | Status | Result |
|-------|--------|--------|
| A `[studio]` extra | COMPLETE | `pyproject.toml [project.optional-dependencies] studio = ["nicegui==4.2.0"]`; `pip install -e ".[studio]"` → nicegui 4.2.0 installed; `import studio_app` OK. `pytest-asyncio` declared in `dev` (test-only). |
| B `scripts/bootstrap_studio.sh` | COMPLETE | idempotent (`set -euo pipefail`, every step checked-before-running). Clean-room proof: wiped `.venv .cache vendor_typst_packages ~/.cache/typst` → bootstrap → **exit 0**; second run → **"(none — tree already healthy)", all steps SKIP, 2.6 s**. Steps: venv · project+dev (pycairo rescue via chain) · studio extra · cairo chain (only when `import cairo` fails; skipped when libcairo2-dev present) · typst vendor (offline restore from tracked `vendored_packages/`, then pinned typst/packages API, then `provision_typst_packages.py`) · wheelhouse (exact-filename PyPI re-provision + rdkit strip → pin `188df10ed95bead3`) · bwrap 0.9.0 + libcap shim (only when missing) · summary + `.cache/studio-env.sh`. |
| C `scripts/run_studio.sh` | COMPLETE | `exec .venv/bin/python studio_app.py --show "$@"`; `studio_app.py` gained `--host/--port/--show/--no-show` (default 8080; `parse_known_args` tolerates harness argv). Live smoke: HTTP 200, 77 KB shell, clean log. |
| D CI `studio-smoke` job | COMPLETE (in PR) | separate job on ubuntu-latest: apt `libcairo2-dev pkg-config` · `pip install -e ".[dev,studio]"` · `pytest -v tests/test_studio_app.py -q` (the 10-tab render test). Main suite job unchanged (stays nicegui-free; conftest plugin remains conditional). |
| E `docs/runbook-operator-studio.md` | COMPLETE | one command; ten-tab guided-tour table (live SVG, live strip, UTM, SERP/social previews, compile, evidence); flags; troubleshooting table (nicegui/typst/bwrap/wheelhouse/pycairo/port/headless); "what is not delivered" (no cloud URL, no login, no live data). |
| F verify + gate + report | COMPLETE | clean-checkout bootstrap exit 0 ✓ · three-tab manual smoke PASS (Page Setup a4→a5 audited; SEO title→SERP resolved; Publish export_format + target toggle with publication state read-only/backend-owned) ✓ · 453/2 ✓ · gate 33/33 PASS ✓ · CI studio-smoke green on PR (see §4) ✓ |

## 3. Evidence (claim | source | verified)

| Claim | Source | Verified |
|---|---|---|
| Clean-room bootstrap exit 0 | wiped `.venv .cache vendor_typst_packages ~/.cache/typst`; `bash scripts/bootstrap_studio.sh` | observed exit 0 (summary: built 1/2/2b/3/4/5/6/7) |
| Bootstrap idempotent (second run no-op) | second run summary | observed: "built: (none — tree already healthy)", 2.6 s |
| rdkit strip pin preserved | bootstrap wheelhouse step output | observed: `e6076cffb29373e0 -> 188df10ed95bead3 (3 members removed)`; `sha256sum -c licensing/WHEELHOUSE.sha256` pass |
| One-command launch | `scripts/run_studio.sh --no-show` + curl | observed: `http=200 bytes=77191`, log clean |
| Ten tabs render | `tests/test_studio_app.py::test_all_ten_tabs_render` (NiceGUI user harness) | passed in the 453 run; wired as CI studio-smoke job |
| 453 passed / 2 skipped | `. .cache/studio-env.sh && .venv/bin/python -m pytest -q` | observed (86.6 s) |
| Gate 33/33 | `dist-release/release-checks.json` | observed: `total: 33 overall: True failed: []` |
| cairo chain recipe reproducible | clean-room build log | observed: pkgconf 3.0.11 → zlib 1.3.1 → libpng 1.6.47 → pixman 0.46.4 → cairo 1.18.6 → CPython 3.11 headers → pycairo 1.29.2; `import cairo` OK |
| bwrap recipe reproducible | clean-room build log | observed: bubblewrap 0.9.0 + libcap shim (capget/capset/cap_from_name) built; step 7 in summary |
| NiceGUI tooling-only | `pyproject.toml` | `[studio]` extra only; wheel base deps unchanged (gate clean-install passes) |

## 4. CI

Two jobs in `.github/workflows/ci.yml`: `verify-all-stages` (unchanged — the
full suite runs **without** nicegui) and `studio-smoke` (installs
`.[dev,studio]` with system `libcairo2-dev`, runs the 10-tab render test).
PR CI verdict recorded in the PR; main green after merge (both jobs).

## 5. Hard stops

None triggered. Network-blocked steps degrade to skip-with-message and are
recorded in the bootstrap summary (typst API fallback, tarball fetches); the
offline-first paths (tracked `vendored_packages/`, cached wheelhouse, pinned
tarball SHA-256) cover a network-free re-bootstrap. All provisioning steps
have scripts + recoverable recipes (`provision_typst_packages.py`,
`strip_unlicensed_fonts.py`, pinned codeload URLs with SHA-256 pins in
`bootstrap_studio.sh`).

Two build bugs surfaced during clean-room proving and were fixed in the
script (not documented as workarounds, per the hard-stop rule): (1) CPython
headers need the `Include/cpython/` subtree (`cpython/pymem.h`); (2) `.pc`
expansion must use each file's own assignments (meson libdir is
`lib/x86_64-linux-gnu`), which is what `fix_pcs` now does.

## 6. DoD

- [x] Clean-checkout bootstrap exit 0 (wiped venv+cache+vendor; proven)
- [x] One-command launch → browser → ten tabs (`run_studio.sh`; `--show` opens the browser; `--no-show` for headless)
- [x] Ten tabs render in CI (`studio-smoke` job runs `test_all_ten_tabs_render`)
- [x] 453 passed / 2 skipped preserved
- [x] Release gate 33/33 PASS (INV-001..032 unchanged)
- [x] Bootstrap idempotent (run twice; second no-op)
- [x] Runbook reproducible on a clean checkout (every step lands on a bootstrap step, no workarounds)

## 7. Dependencies

Added (declared): `nicegui==4.2.0` in the new `studio` extra (MIT; tooling
only, not a wheel dependency), `pytest-asyncio` in `dev` (test-only). No
wheel base dependency changed; no native dependency added; no licensing
change; INV-001..032 untouched.
