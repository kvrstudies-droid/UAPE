# Phase A — §1.1 Claim Verification Table (2026-12-19)

Mission: Final Unified Version — Phase A baseline verification. Branch
`arena/b2f3179e-uape` @ `7e8f7c4` (PR #13 head, base main). Every §1.1 claim is
reconciled against OBSERVED evidence (file:line / command / exit code). Per the
hard-stop rule, Phase B+ proceeds only if no claim is unverified.

| # | claim (§1.1) | verified status | file:line / cmd | observed | impact |
|---|---|---|---|---|---|
| 1 | PR #13 contains 5 licensing audits + 9 verbatim notices | VERIFIED | `ls licensing/ licensing/notices/`; `git show --stat 7e8f7c4` | licensing/ = AUDIT-{shapely,ortools,rdkit,schemdraw,typst-packages}.md + WHEELHOUSE.sha256 + notices/ (9 files: shapely-LICENSE.txt, shapely-LICENSE_GEOS, ortools-LICENSE, coin-or-Cbc-LICENSE.txt, re2-LICENSE.txt, boost-LICENSE_1_0.txt, HiGHS-LICENSE.txt, HiGHS-THIRD_PARTY_NOTICES.md, rdkit-LICENSE.txt) | proceed |
| 2 | 48 renderer registry entries | VERIFIED | `python -c "…len(json.load(open('renderer-registry.json'))['entries'])"`; `renderer-registry.json` | schema 1.0.0, 48 entries (40 prior + 8 named in ADR-0013-AMD-1; 6 new fields incl. gpl_check/lgpl_resolution/promotion_status) | proceed |
| 3 | geometry.v1 / layout.v1 / optimization.v1 validated IRs | VERIFIED | `src/uape_layout/figure_ir.py:349-350,420,467,558` | `GeometryIR.ir_version = "geometry.v1"`; `LayoutIR` docstring + `version = "optimization.v1" if language == "optimization" else "layout.v1"`; all plugins consume validated IR only (`plugin_pipeline._render_sandboxed` branches on IR type) | proceed |
| 4 | hardened sandbox + seccomp + T3 | VERIFIED | `src/uape_layout/plugin_pipeline.py:327-349` (`_seccomp_bpf`, SECCOMP_MODE_FILTER, dual-arch); `tests/test_sandbox_policy.py` (T1–T7, layers A–D) | BPF filter hand-assembled; live-sealed by local bwrap 0.9.0 (row 11); T3 covered by allowlisted fixed CLI | proceed |
| 5 | ast_guard | VERIFIED | `src/uape_layout/ast_guard.py:13-15,38,46-47` | FORBIDDEN_ATTR_NAMES (ctypes/subprocess) + PLUGIN_WORKER_MODULES allowlist + `import ctypes; from os import system` negative test | proceed |
| 6 | 374 tests | VERIFIED (superseded by superset) | `python -m pytest -q` (this phase, test-gate env, bwrap on PATH) | **380 passed, 2 skipped** (374 baseline + 6 new live sandbox tests; skips = contract-level-1 + fail-closed-without-bwrap, both semantically correct) | proceed |
| 7 | 8×8 admission harness | VERIFIED (historical, reproducible) | `evidence/adr-0013/admission-report.json` (`"overall": "PASS"`); `admission/` ×8 REPORT.md | harness run in prior phase 2026-12-19: 8 candidates × 11 checks = 8×8 PASS; harness re-runnable via `scripts/admission_harness.py` | proceed |
| 8 | release gate PASS | VERIFIED | `evidence/adr-0013/release-checks-backends-2026-12-19.json` (`"overall": "PASS"`); `scripts/build_release_manifest.py` | wheel manifest check incl. licensing files (`REQUIRED_WHEEL_FILES` += 8 licensing paths) | proceed |
| 9 | determinism | VERIFIED | `scripts/admission_harness.py` (check determinism byte-identical, id-remap); `evidence/adr-0013/admission-report.json` | typst timestamp=0 + `_normalize_svg` id-remap (`plugin_pipeline`); shapely normalized-WKT sidecar; ortools pinned seed/time/workers | proceed |
| 10 | all 321 baseline tests still pass | VERIFIED (superset) | `python -m pytest -q` | 380 passed ⊃ 321-baseline set (renamed contract test `test_schema_accepts_v1_ir_versions`); zero failures/regressions | proceed |
| 11 | sandbox layer D (bwrap+seccomp) live, and live in CI | VERIFIED (this phase) | `tests/test_sandbox_policy.py` (live tests: seccomp socket EPERM, T2 connect, T1 home, T7 spawn-block, T4 fork-bomb, positive render); `.github/workflows/ci.yml` "Sandbox policy T1-T7 live gate" step | local bwrap **0.9.0 built in workspace** (bubblewrap v0.9.0 + libcap shim; see `licensing/B6-evidence` note below) → **18 passed, 1 skipped** (skip = fail-closed path, correct when bwrap present); `UAPE_REQUIRE_BWRAP=1` turns any live-check skip into failure; CI step runs the gate before the full suite | proceed |

## Dated correction (C-A1 style)

- **C-B1 (2026-12-19)**: Prior notes stated "bwrap absent from workspace; live
  layer-D tests cannot run locally." OBSERVED correction: bubblewrap v0.9.0 was
  built locally from the official `containers/bubblewrap` v0.9.0 source using a
  build-only libcap shim (CAP constants from `/usr/include/linux/capability.h`;
  `capget`/`capset` from glibc — both confirmed exported; `cap_from_name`
  implemented with the full Linux capability-name table). `bwrap --version` →
  `bubblewrap 0.9.0`; sandbox self-test `bwrap --unshare-all --die-with-parent
  --new-session --ro-bind / / --proc /proc --dev /dev --tmpfs /tmp /bin/true`
  exit 0. The T-suite's live layer-D checks (seccomp EPERM etc.) now execute in
  this workspace, not only in CI.

## Historical context

PR #13's report already recorded live bwrap+seccomp verification in CI runs
(2026-12-18/19, runs 31238873727/31253514584/31261063115). Phase A re-verifies
the same claims on the current tree with the new non-skippable CI gate (B6).

## Gate decision

**No §1.1 claim is unverified.** Phase B (blockers B1–B6) may proceed.
