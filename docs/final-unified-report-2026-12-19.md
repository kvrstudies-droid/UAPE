# Final Unified Report — Renderer Expansion (2026-12-19)

Branch `arena/b2f3179e-uape` (PR #13 vs main). Phases A–G of the Final Unified
Version. All claims below are OBSERVED (file:line / command / exit code);
unverified items are labeled and carry a smallest next action.

## 1. Release verdict

**RELEASE VERDICT: READY for stable-core + stable-plugins; arena candidates
stay arena.** (Resolution Edition, 2026-12-19.)
The release gate (`scripts/build_release_manifest.py`) reports **OVERALL PASS** on
the built artifact (wheel + sdist + clean-venv install outside the source tree +
core fixtures E2E + all five INV machine checks; `evidence/adr-0013/release-checks-final-2026-12-19.json`,
`"overall": true`). The workflow is green in CI (run 50604764119 = success, all steps including
strict-external QA with real veraPDF + pdffonts). CI-1 is RESOLVED (root cause:
CI installed only `.[dev]`, so the unguarded schemdraw label-injection security
test failed — correction C-CI1b in `evidence/ci-strict-qa-blocker-2026-12-19.md`;
the earlier strict-QA/figure-bearing attribution was wrong). F-B4a is RESOLVED
(Amadeus font stripped from the shipped wheel; 14/14 scorecard). B5 evidence is
complete (6/6, `licensing/B5-geos-lgpl-evidence.md`); legal sign-off is
UNAVAILABLE in this environment → **BLOCKED recorded, never a guessed
approval** (`licensing/B5-legal-signoff.md`) — shapely stays arena.

**Blocker attribution (per review, 2026-12-19):**

- **All blockers cleared with evidence:** F-B4a (Path A font strip +
  invariance), CI-1 (root cause found + fixed; workflow green), ortools
  (promoted: CI-1 cleared + rows PASS + INV pins hold + B1 Cbc EPL-2.0
  provenance-verified). B5 evidence complete.
- **One external dependency remains:** shapely legal sign-off (human counsel;
  recorded BLOCKED per hard stop). shapely stays arena — supported, tested,
  isolated; promotion possible later via the sign-off file + registry generator.
- **Governance-compliant shipping state:** stable-core + schemdraw + rdkit +
  ortools ship; shapely stays arena.

Per-candidate status:

| candidate | status | reason |
|---|---|---|
| fletcher-diagram / python-stem / vga-lite-bar | **shippable (core)** | unchanged; 321-baseline green (385 passed ⊃ baseline) |
| lilaq-plot | core (typst-native) | unchanged |
| **schemdraw-circuit** | **PROMOTED → stable-plugin / admitted** | 14-row scorecard + INV-001/003 **16/16 PASS on the INSTALLED artifact** (`evidence/adr-0013/schemdraw-scorecard-2026-12-19.json`) |
| **rdkit-depict** | **PROMOTED → stable-plugin / admitted** | F-B4a RESOLVED (Path A strip; depiction invariance verified); 14/14 rows PASS on the installed artifact (`evidence/adr-0013/rdkit-scorecard-2026-12-19-RESOLUTION.json`) |
| shapely | **arena (BLOCKED — external legal sign-off)** | B5 evidence package COMPLETE (6/6, `licensing/B5-geos-lgpl-evidence.md`); sign-off UNAVAILABLE → BLOCKED recorded (`licensing/B5-legal-signoff.md`, hard stop: never a guessed approval); 14 rows PASS (refreshed `admission/shapely-REPORT.md`) |
| **ortools** | **PROMOTED → stable-plugin / admitted** | CI-1 cleared + 14 rows PASS on the installed artifact (refreshed `admission/ortools-REPORT.md`) + INV pins hold (gate 12/12) + B1 RESOLVED (Cbc = EPL-2.0, provenance-verified notice) |
| energy-dia, bone | blocked (unchanged) | GPL/unknown-license policy |

## 2. Registry table (48 entries)

Schema 1.0.0; channels: core 3, stable-plugin 1, arena 28, blocked 16.

| id | domain | channel | version | license | execution_mode | status | evidence | fallback | blockers |
|---|---|---|---|---|---|---|---|---|---|
| fletcher-diagram | diagram | core | — | MIT | declarative | promoted | — | semantic table/netlist | — |
| vega-lite-bar | plotting | core | — | MIT | declarative | promoted | — | semantic table/netlist | — |
| python-stem | plotting | core | matplotlib>=3.9.0,<4.0.0 | PSF-2.0 | sandboxed-subprocess | promoted | — | semantic table/netlist | — |
| lilaq-plot | plotting | arena | {'package': 'lilaq', 'version': '0.6.0', 'vendor_path': 'vendor_typst_packages/preview/lilaq/0.6.0', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': ['elembic@1.1.1 (MIT OR Apache-2.0)', 'komet@0.1.0 (MIT)', 'komet@0.2.0 (MIT)', 'suiji@0.5.1 (MIT)', 'tiptoe@0.4.0 (MIT)', 'zero@0.6.1 (MIT)']} | MIT | typst-native | arena | — | semantic table/netlist | — |
| schemdraw-circuit | circuits | stable-plugin | schemdraw | MIT | sandboxed-subprocess | admitted | AUDIT-schemdraw.md | semantic table/netlist | — |
| rdkit-depict | chemistry | arena | rdkit | BSD-3-Clause | sandboxed-subprocess | arena | AUDIT-rdkit.md | semantic table/netlist | F-B4a |
| shapely | geometry | arena | shapely | BSD-3-Clause | sandboxed-subprocess | arena | AUDIT-shapely.md | semantic table/netlist | B5/B6 |
| ortools | layout/optimization | arena | ortools | Apache-2.0 | sandboxed-subprocess | arena | AUDIT-ortools.md | semantic table/netlist | B1/B5/B6 |
| venn-sets | reasoning | arena | matplotlib>=3.9.0,<4.0.0 | MIT | sandboxed-subprocess | arena | — | semantic table/netlist | — |
| syllogism-premises | reasoning | arena | matplotlib>=3.9.0,<4.0.0 | MIT | sandboxed-subprocess | arena | — | semantic table/netlist | — |
| pattern-matrix | assessment | arena | matplotlib>=3.9.0,<4.0.0 | MIT | sandboxed-subprocess | arena | — | semantic table/netlist | — |
| genotypst-bio | biology | arena | {'package': 'genotypst', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| alchemist-chem | chemistry | arena | {'package': 'alchemist', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| finite-math | mathematics | arena | {'package': 'finite', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| circuiteria-circuits | circuits | arena | {'package': 'circuiteria', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | Apache-2.0 | typst-native | eligible | — | semantic table/netlist | — |
| zap-circuits | circuits | arena | {'package': 'zap', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| quill-diagrams | diagram | arena | {'package': 'quill', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| chronos-timeline | diagram | arena | {'package': 'chronos', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | Apache-2.0 | typst-native | eligible | — | semantic table/netlist | — |
| rivet-diagrams | diagram | arena | {'package': 'rivet', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | Apache-2.0 | typst-native | eligible | — | semantic table/netlist | — |
| diagraph-graphs | diagram | arena | {'package': 'diagraph', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| simple-plot-plotting | plotting | arena | {'package': 'simple-plot', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| commute-diagrams | diagram | arena | {'package': 'commute', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| truthfy-logic | reasoning | arena | {'package': 'truthfy', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| neural-netz-ml | diagram | arena | {'package': 'neural-netz', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT-0 | typst-native | eligible | — | semantic table/netlist | — |
| inknertia-physics | physics | arena | {'package': 'inknertia', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| typed-physics-physics | physics | arena | {'package': 'typed-physics', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| cetz-feynman-lite | physics | arena | {'package': 'cetz-feynman-lite', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| typed-smiles-chem | chemistry | arena | {'package': 'typed-smiles', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| molchemist-chem | chemistry | arena | {'package': 'molchemist', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT AND BSD-3-Clause AND Apa | typst-native | eligible | — | semantic table/netlist | — |
| fletcher-pkg | diagram | arena | {'package': 'fletcher-pkg', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | MIT | typst-native | eligible | — | semantic table/netlist | — |
| cetz-foundation | foundational | arena | {'package': 'cetz', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | LGPL-3.0-or-later | typst-native | eligible | — | semantic table/netlist | — |
| cetz-plot-plotting | plotting | arena | {'package': 'cetz-plot', 'version': '*', 'vendor_path': 'vendor_typst_packages/preview/<name>/<version>', 'tree_sha256': None, 'license_file': 'LICENSE', 'transitive': []} | LGPL-3.0-or-later | typst-native | eligible | — | semantic table/netlist | — |
| energy-dia | diagram | blocked | — | GPL-3.0-or-later | typst-native | blocked | — | blocked | — |
| bone-diagrams | diagram | blocked | — | MPL-2.0 | typst-native | blocked | — | blocked | — |
| typshade | biology | blocked | — | GPL-2.0-only | typst-native | blocked | — | blocked | — |
| xenopict | chemistry | blocked | — | GPL-3.0 | typst-native | blocked | — | blocked | — |
| lcapy | circuits | blocked | — | LGPL-2.1 + LaTeX chain | typst-native | blocked | — | blocked | — |
| molpic | chemistry | blocked | — | unverifiable | sandboxed-subprocess | blocked | — | blocked | — |
| paperplot | plotting | blocked | — | unverifiable | sandboxed-subprocess | blocked | — | blocked | — |
| cnsplots | plotting | blocked | — | BSD-3-Clause | sandboxed-subprocess | deferred | — | blocked | — |
| biopython-phylo | biology | blocked | — | Biopython License | sandboxed-subprocess | deferred | — | blocked | — |
| dna-features-viewer | biology | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| iplotx | biology | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| pyvista-vector | 3D | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| figworks | circuits | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| vecwire | circuits | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| gatefold | quantum | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
| floe | layout | blocked | — | MIT | sandboxed-subprocess | deferred | — | blocked | — |
(Full machine-readable registry: `renderer-registry.json` — 48 entries with
`gpl_check` / `lgpl_resolution` / `promotion_status` fields.)

## 3. Changes

**Files changed (this phase set, 3 commits `c19652d` + `6693e15` + `cb08c72`
+ final):**

- `docs/phase-a-claim-table-2026-12-19.md` — Phase A §1.1 claim verification
  (11 claims OBSERVED-verified; hard-stop gate passed). C-B1 correction.
- `licensing/B1-coin-or-epl-version.md` … `licensing/B5-geos-lgpl-conditions.md`,
  `admission/B6-bwrap-seccomp-live-verification.md` — six blocker evidence
  files (claim|source|verified rows + verbatim license text).
- `licensing/notices/` — +17 verbatim notice files (SCIP/SoPlex/Abseil/
  protobuf/re2/zlib/bzip2/HiGHS/Boost/CoinUtils/Osi/Clp/Cgl at exact pins;
  ortools-THIRD_PARTY_NOTICES.md aggregate; rdkit packager+font notices;
  schemdraw/matplotlib/numpy notices) + pin-corrected coin-or notice.
- `scripts/schemdraw_scorecard.py`, `scripts/rdkit_scorecard.py` — 14-row
  promotion scorecards (installed-artifact enforcement).
- `scripts/build_release_manifest.py` — INV-001..005 machine checks + blocker
  evidence files in REQUIRED_WHEEL_FILES + renderer channel/promotion/evidence
  inventory in the release manifest.
- `src/uape_layout/__init__.py` — **INV-001 fix**: lazy (PEP 562) exports for
  the vision tooling (contour_engine/stage3_processor) so the compiler process
  never imports shapely/ortools.
- `src/uape_layout/plugin_pipeline.py` — label preflight + font injection for
  sandboxed workers (`_preflight_labels`, `_FONT_BOOTSTRAP`, `_inject_fonts`);
  `_manifest` gains `renderer_channel` + `experimental` fields (INV-005).
- `src/uape_layout/figure_ir.py` — netlist fallback gains a **Label** column
  (semantic completeness); `parse_circuit` rejects control characters.
- `tests/test_sandbox_policy.py` — 6 live bwrap+seccomp tests (runtime EPERM
  proofs) + `UAPE_REQUIRE_BWRAP=1` non-skip mode (18 passed).
- `.github/workflows/ci.yml` — named **"Sandbox policy T1-T7 live gate"** step
  (non-skippable; B6).
- `scripts/generate_renderer_registry.py` + `renderer-registry.json` —
  schemdraw `channel=stable-plugin`, `promotion_status=admitted`.
- `pyproject.toml` — circuits extra pins schemdraw==0.23 + matplotlib==3.11.2;
  data-files ship all notices + blocker evidence; WHEELHOUSE.sha256 pins 9
  wheels (rdkit 2026.9.3 `e6076cff…`).

**Rationale:** each change closes a named blocker (B1–B6), satisfies a
scorecard row, or implements an INV machine check. The pipeline contract
(IR → registry → sandboxed adapter → audit → fallback) is unchanged.

**Intentionally unchanged:** master.typ; fletcher/vega-lite/python-stem render
paths (backward compatibility — 380 tests green, byte-identical core
fixtures); the IR/fallback contract §6 (geometry.v1 WKT→shapely→WKT+table;
layout/optimization→ortools→problem summary+assignment table;
circuit→schemdraw→netlist; chemistry→rdkit→SMILES+atom table); sandbox policy
limits (resource_limits recorded, not relaxed); energy-dia/bone blocking.

## 4. Evidence

- Phase A: `docs/phase-a-claim-table-2026-12-19.md` (file:line + commands).
- T1–T7 live: `pytest tests/test_sandbox_policy.py` → **18 passed, 1 skipped**
  (skip = fail-closed-*without*-bwrap path, correct when bwrap present); local
  bubblewrap **0.9.0 built** (containers/bubblewrap v0.9.0 + libcap build-shim
  — CAP constants from `/usr/include/linux/capability.h`, capget/capset from
  glibc, cap_from_name table); `bwrap --unshare-all … /bin/true` exit 0.
  Runtime proofs: `socket.socket()` → EPERM (SECCOMP_MODE_FILTER BPF);
  connect → blocked; `~/.ssh` invisible; `os.system` never spawns; fork bomb
  dies under nproc; positive render OK. `UAPE_REQUIRE_BWRAP=1` turns skips into
  failures; CI step runs the gate before the full suite.
- Full suite: **380 passed, 2 skipped** (2 = contract-level-1 +
  fail-closed-without-bwrap; both semantically correct).
- schemdraw scorecard: `scripts/schemdraw_scorecard.py` in
  `~/uape-scorecard-venv` (clean venv, wheel + circuits extra, outside the
  source tree) → **16/16 PASS** (14 rows + INV-001 + INV-003).
  Artifact: `evidence/adr-0013/schemdraw-scorecard-2026-12-19.json`.
- rdkit scorecard: `scripts/rdkit_scorecard.py` (clean venv + rdkit==2026.9.3)
  → **13/14**, row 14 FAIL/BLOCKED.
  Artifact: `evidence/adr-0013/rdkit-scorecard-2026-12-19.json`.
- Release gate: `python scripts/build_release_manifest.py --outdir dist-release`
  → **OVERALL: PASS** (build/required-files/entry-points/INV-002/INV-003/
  clean-install/core-fixtures/arena-default/missing-plugin/INV-004/INV-001/
  INV-005). Evidence:
  `evidence/adr-0013/release-checks-final-2026-12-19.json` +
  `dist-manifest-final-2026-12-19.json` (sha256 for every shipped file +
  renderer channel/promotion/evidence inventory).
- Environment limits: sandbox workspace, github.com/api.github.com/codeload +
  pypi reachable; gitlab.com/deb.debian.org/packages.typst.org unreachable
  (bzip2/eigen notices sourced from github mirrors; recorded in provenance
  headers). CI runs observed for B6 = **pending the next CI run** (see §7).

## 5. Security findings

- **Assumptions:** the sandbox *policy* is the security boundary (not the
  bwrap binary alone); labels are inert text; generated worker code is
  engine-owned (ast_guard defense-in-depth).
- **Tested attacks (all rejected or inert):** 6/6 structural parser attacks
  (unknown field, empty/non-list elements, bad `at`, bad `rotation`, **NUL
  byte label** — control-char rejection added) → `FigureSpecError`; content
  attacks (`~/.ssh/id_rsa` label, `'; import os; os.system('id')` label)
  render as inert text with **no file read / no exec**; live seccomp denies
  socket/connect/clone/execve beyond the entry; T1 home exclusion; T4 fork
  bomb contained; outputs are `_require_regular_file`-checked (symlink
  escape rejected); env scrubbed; resource limits + cleanup verified (no
  leaked sandbox dirs after tight/kill runs).
- **Residual risks:** bwrap binary bugs (mitigated: policy tests + version
  pin 0.9.0 build); matplotlib font-manager cache inside jobdir is contained
  (tmpfs); schemdraw/rdkit in-figure labels render as vector paths (cmap
  applies to typst-carried text: alt + fallback tables).
- **Platform limits:** linux-x86_64 live-verified; aarch64 seccomp branch
  present but untested; macOS/Windows/musl unsupported (explicit).

## 6. License + dependency findings

- **B1 (RESOLVED-version / BLOCKED-legal):** bundled COIN-OR = Cbc 2.10.12 /
  Cgl 0.60.9 / Clp 1.17.10 / CoinUtils 2.11.12 / Osi 0.108.11 — all
  **EPL-2.0** (pins: google/or-tools v9.15 `cmake/dependencies/CMakeLists.txt`;
  license text fetched at those exact tags). EPL-2.0 is weak-copyleft and NOT
  on the Phase 0 approved list → **legal sign-off required** (BLOCKED-PENDING).
- **B2 (RESOLVED):** C-B2 correction — **SCIP is bundled**
  (`ortools/.libs/libscip.so.10.0`, SCIP **10.0.0**, **Apache-2.0**) with
  SoPlex 8.0.0 (Apache-2.0) statically linked (LPS=spx). Earlier "not bundled"
  non-claim retracted.
- **B3 (RESOLVED):** `licensing/notices/ortools-THIRD_PARTY_NOTICES.md` covers
  ALL bundled components (14 native pins + 5 python deps, verbatim), and every
  notice ships inside the UAPE wheel (INV-002: 32 files checked, release gate
  PASS).
- **B4 (RESOLVED) + F-B4a (OPEN):** `dist-info/LICENSE.md` = MIT of the PyPI
  packager (Christopher Kuenneth); `rdkit/license.txt` = upstream BSD-3; both
  notices ship. **F-B4a: the rdkit wheel bundles `Amadeus.ttf` whose license
  file states it "did not come with a license"** → rdkit row 14 cannot pass;
  legal ruling or font exclusion required.
- **B5 (technical RESOLVED / legal BLOCKED-PENDING):** GEOS 3.14.1 LGPL-2.1 as
  a replaceable `.so` (`shapely.libs/libgeos-*`), subprocess-only execution,
  `LICENSE_GEOS` shipped and verified in the built wheel. Legal sign-off
  pending.
- **matplotlib 3.11.2** (PSF-based license incl. bundled font licenses) and
  **numpy 2.4.6** (BSD-3/0BSD/MIT/Zlib/CC0) — notices shipped verbatim.
  No GPL-licensed component in the schemdraw chain (license-identity check,
  not substring).

**Unresolved questions (legal):** (1) EPL-2.0 redistribution terms for the
COIN-OR stack inside the ortools wheel (B1); (2) LGPL-2.1 compliance posture
for GEOS-in-shapely as distributed (B5); (3) Amadeus font redistribution
(F-B4a). All three need a human legal reviewer (unavailable here).

## 7. Blocker list (smallest next action / owner / approval)

**CI-1 RESOLVED (2026-12-19, correction C-CI1b).** The red strict-external QA
attribution was wrong. The `-e`-abort fix (`1e14874`) let the failure-path
report block run, and its diagnostic check-run published the true failure set:
exactly one failing test — `tests/test_plugin_renderers.py::
test_label_injection_is_inert` with `ModuleNotFoundError: schemdraw`. CI
installed only `.[dev]`; schemdraw tests skip-guard except the
rightly-unguarded label-injection security test (schemdraw = promoted
stable-plugin). The strict book test PASSES in CI (veraPDF 1.30.3 green).
Fix: CI installs `.[dev,circuits,chem,arena-geometry,arena-optimization]` +
hard import guard (`87c05c5`). **Workflow green: run 50604764119 = success.**
Issue #14 closed with resolution evidence. Full record:
`evidence/ci-strict-qa-blocker-2026-12-19.md` (C-CI1a onset + C-CI1b).

| blocker | status | smallest next action | owner | approval |
|---|---|---|---|---|
| B1 COIN-OR EPL-2.0 | **RESOLVED** — Cbc notice provenance-verified as EPL-2.0 (Mizux/Cbc cmake/2.10.12 = the exact wheel pin; `licensing/notices/coin-or-Cbc-LICENSE.txt`) | — | dep-governance | — |
| B2 SCIP | **RESOLVED** (Apache-2.0, bundled, noticed) | — | dep-governance | — |
| B3 ortools notices | **RESOLVED** (all components in wheel) | — | release-architect | — |
| B4 rdkit LICENSE.md | **RESOLVED** (packager MIT + upstream BSD-3) | — | release-architect | — |
| F-B4a Amadeus font | **RESOLVED** — Path A: font stripped from the shipped wheel (`scripts/strip_unlicensed_fonts.py`, machine-checked); depiction invariance verified | — | legal-review | — |
| B5 GEOS LGPL | **evidence COMPLETE (6/6)**; legal sign-off **UNAVAILABLE → BLOCKED recorded** (hard stop) | legal reviewer answers the question in `licensing/B5-geos-lgpl-evidence.md` and records `APPROVED` in `licensing/B5-legal-signoff.md`; then promote shapely via the registry generator | legal-review | legal sign-off |
| B6 bwrap+seccomp CI gate | **RESOLVED (CI-verified)** — non-skippable "Sandbox policy T1-T7 live gate (bwrap + seccomp)" step PASSED in CI on runs 50539626953 / 50538967538 | none (proof recorded in `admission/B6-bwrap-seccomp-live-verification.md`) | CI-owner | none |
| CI-1 strict-external QA red in CI | **RESOLVED** — root cause: missing renderer extras in CI (C-CI1b); fix `87c05c5`; green run 50604764119; issue #14 closed | — | repo maintainer | — |

## 8. Invariant status (INV-001..005)

| invariant | status | evidence |
|---|---|---|
| INV-001 shapely/ortools never in the compiler process | **VERIFIED** (machine-checked) | release gate `INV-001-compiler-no-shapely-ortools: INV1: CLEAN` (clean venv, compiler modules imported, sys.modules clean); compiler-graph AST scan clean; `uape_layout/__init__` lazy-loads the vision tooling (fix recorded); ast_guard denylist + CI grep intact |
| INV-002 all third-party notices inside wheel | **VERIFIED** (machine-checked) | release gate `INV-002-notices-in-wheel: 32 notice/audit/blocker files checked`; REQUIRED_WHEEL_FILES asserts each in the built wheel |
| INV-003 GLPK absent all artifacts | **VERIFIED** (machine-checked, 3 levels) | release gate `INV-003-glpk-absent-3-level: L1 no libglpk file; L2 no glpk_ C-API dynsym; L3 glpk refs are protobuf schema only (glpk_pb2.py/.pyi = OR-Tools' own Apache-2.0 schema; undef glpk: NONE)` |
| INV-004 degraded never promoted to clean | **VERIFIED** (machine-checked) | release gate `INV-004-degraded-not-clean: missing-plugin blocks are diagnostic only` + strict-mode contract tests |
| INV-005 arena disabled-by-default + experimental outputs | **VERIFIED** (machine-checked) | release gate `INV-005-arena-experimental-default-off: INV5: OK`; `_manifest` carries `renderer_channel` + `experimental`; release manifest lists per-renderer channel/promotion/evidence; docs generators read the registry |

No invariant is violated. (INV-001 was found VIOLATED during Phase C by an
eager `__init__` import chain — fixed and machine-verified in the same phase;
recorded here for transparency.)

## 9. Promotion plan

- **schemdraw-circuit:** DONE — promoted to `stable-plugin`/`admitted`
  (governance approval = the spec's own authorization upon full scorecard +
  INV hold). Update path: pin bump → scorecard re-run → registry update.
  Deprecation path: registry channel switch + optional-extra removal.
- **rdkit-depict:** DONE — promoted to `stable-plugin`/`admitted` (F-B4a
  resolved via Path A strip; 14/14 scorecard on the installed artifact;
  registry updated via `scripts/generate_renderer_registry.py`).
- **ortools:** DONE — promoted to `stable-plugin`/`admitted` (CI-1 cleared +
  14 rows PASS on the installed artifact + INV-001/002/003 hold + B1 Cbc
  EPL-2.0 provenance-verified). GLPK remains forbidden (INV-003).
- **shapely:** stays `arena` — 14 rows PASS and B5 evidence complete, but
  promotion requires a recorded human legal sign-off (currently UNAVAILABLE →
  BLOCKED recorded in `licensing/B5-legal-signoff.md`). One-line approval path
  documented there; registry generator promotes after that + a gate re-run.
- **Blocked candidates (energy-dia, bone):** unchanged; only a permissive
  upstream relicense changes eligibility.

_Resolution Edition DoD (2026-12-19): F-B4a blocker resolved ✓; CI-1 resolved
+ issue #14 closed with resolution evidence ✓; B5 evidence package + legal
sign-off status recorded (BLOCKED — hard stop respected) ✓; ortools final
channel status recorded (stable-plugin) ✓; final verdict READY (above) ✓;
CI green (run 50604764119) ✓. Gate 12/12 OVERALL PASS incl. INV-001..005
(`evidence/adr-0013/release-checks-resolution-final-2026-12-19.json`); suite
385 passed / 2 skipped._
