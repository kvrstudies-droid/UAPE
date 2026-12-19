# Licensing Audit — ortools (computational backend, arena)

- **Audited:** 2026-12-19 · auditor: field-deployment (evidence-gated)
- **Artifact under audit:** `ortools-9.15.6755-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`
- **Wheel sha256:** `7a85a68ffb3fc1967e78624f40d3707aae459e82e3f2d9fe02e91788b3c7bf2a` (= PyPI digest, observed via `pip download` + `sha256sum`)
- **Verdict:** ELIGIBLE-WITH-CONDITIONS — no GPL library present; EPL COIN-OR components subprocess-only with notices shipped; **EPL version UNVERIFIED** (legal-review flag; blocks stable-plugin, warns on arena).

## 1. Direct license

| Claim | Source | Verified |
|---|---|---|
| `License: Apache 2.0` + `Classifier: License :: OSI Approved :: Apache Software License` | wheel `ortools-9.15.6755.dist-info/METADATA` | Y |
| `License-File: LICENSE` = Apache License 2.0 text | `ortools-9.15.6755.dist-info/licenses/LICENSE` (quoted: `licensing/notices/ortools-LICENSE`) | Y |
| Wheel ships **no third-party notices** (LICENSE is the bare Apache text; "epl" grep hit is the word "replaced") | full-text scan of the 202-line LICENSE | Y |

## 2. Transitive dependency table

Python deps (from wheel METADATA `Requires-Dist`; license per each package's wheel METADATA observed 2026-12-19):

| Dependency | Version (resolved) | License (SPDX) | Bundled in ortools wheel | Native | Source of license claim |
|---|---|---|---|---|---|
| absl-py | 2.5.1 | Apache-2.0 | N | N | absl_py-2.5.1 METADATA `License-Expression` |
| numpy | >=2.0.2 (env 2.4.x) | BSD-3-Clause | N | yes | C-A2 record + numpy METADATA |
| pandas | 3.1.2 | BSD-3-Clause | N | yes | pandas-3.1.2 wheel METADATA `License-Expression` |
| protobuf | 6.33.1 | BSD-3-Clause ("3-Clause BSD License") | N (py) / **Y** `libprotobuf.so.33.1.0` (native) | yes | protobuf-6.33.1 wheel METADATA |
| typing-extensions | 4.16.0 | PSF-2.0 | N | N | typing_extensions-4.16.0 METADATA `License-Expression` |
| immutabledict | 4.3.1 | MIT | N | N | immutabledict-4.3.1 METADATA `License-Expression` |

Native deps bundled inside the wheel (from zip file listing):

| Component | Files (exact) | License (SPDX) | Evidence class |
|---|---|---|---|
| abseil-cpp | `ortools/.libs/libabsl_*.so.2508.0.0` (~80 libs), `ortools.libs/libabsl_*.so.2508.0.0` | Apache-2.0 | upstream project license; **no notice in wheel** |
| protobuf | `ortools/.libs/libprotobuf.so.33.1.0`, `libutf8_validity.so.33.1.0` | BSD-3-Clause | upstream; no notice in wheel |
| re2 | `ortools/.libs/libre2.so.11` | BSD-3-Clause | upstream LICENSE quoted at `licensing/notices/re2-LICENSE.txt` (github.com/google/re2) |
| COIN-OR Cbc | `ortools/.libs/libCbc.so.2`, `libCbcSolver.so.2` | **EPL (1.0 or 2.0 — version UNVERIFIED)** | soname only; upstream current text `licensing/notices/coin-or-Cbc-LICENSE.txt` (Eclipse Public License - v 2.0) |
| COIN-OR Clp | `libClp.so.1`, `libClpSolver.so.1` | EPL (same caveat) | soname |
| COIN-OR Cgl | `libCgl.so.0` | EPL (same caveat) | soname |
| COIN-OR CoinUtils | `libCoinUtils.so.2` | EPL (same caveat) | soname |
| COIN-OR Osi | `libOsi.so.0`, `libOsiCbc.so.2`, `libOsiClp.so.1` | EPL (same caveat) | soname |
| SCIP | `libscip.so.10.0` | Apache-2.0 (SCIP ≥ 8; **not verifiable from artifact**) | soname `scip.so.10.0` implies SCIP 10.x; legal-review flag |
| HiGHS | `libhighs.so.1` | MIT | upstream text `licensing/notices/HiGHS-LICENSE.txt` (from highspy 1.16.1 wheel) |
| bzip2 | `libbz2.so.1` | bzip2-1.0.6 (BSD-like permissive) | soname; notice needed |
| zlib | `libz.so.1` | Zlib | soname; notice needed |
| GMP / MPFR | **not present** (no `libgmp*`/`libmpfr*` in wheel listing) | — | file listing |
| GLPK | **ABSENT — see §3** | GPLv3 (if it were present → BLOCK) | verified below |

## 3. Native library inventory + GLPK verification (mission: "verify, do not assume")

**GLPK is ABSENT/DISABLED — verified at three independent levels (2026-12-19):**

1. **No library file:** no `libglpk*` / `glpk*.dll` anywhere in the wheel listing.
2. **No dynamic symbols:** ELF `SHT_DYNSYM` of `libortools.so.9`, `libClpSolver.so.1`, `libCbcSolver.so.2`, `libCoinUtils.so.2` contains **zero** `glpk_*`/`glp_*` C API symbols (the only "Glpk" symbols are protobuf parameter-message C++ stubs `operations_research::math_opt::GlpkParametersProto` — a solver-parameter type, not the GLPK library).
3. **Compiled-out error text:** `libCoinUtils.so.2` contains the string **"GLPK is not available"**; CBC/CLP only carry CLI help strings ("Will write a glpk solution file…"). Raw `GPL` byte-triples elsewhere are x86-64 instruction immediates, not license text (contexts inspected).

GMP/MPFR: **not present** in the wheel (no files, no symbols).

## 4. Copyleft analysis

| Component | License | In-process / subprocess-only | Obligation & mechanism |
|---|---|---|---|
| COIN-OR (Cbc/Clp/Cgl/CoinUtils/Osi) | EPL-1.0 or EPL-2.0 (version UNVERIFIED) | **subprocess-only** (mission rule) | EPL notice obligation: source/licence availability + notices preserved. The wheel ships **no COIN-OR notice** → we ship `licensing/notices/coin-or-Cbc-LICENSE.txt` (verbatim upstream EPL-2.0 text) + a provenance note that the bundled release could be EPL-1.0 (legal-review flag). Never imported in the document-compiler process (`plugin_pipeline._layout_code` is pure codegen; the worker imports `ortools` only inside the sandbox). |
| GLPK | GPLv3 | **ABSENT** (§3) | If any future wheel enables GLPK → **BLOCK** (rule 1). Registry carries `gpl_check` permanently. |
| GMP/MPFR | LGPL-3.0+ | not present | nothing to do |
| SCIP | Apache-2.0 (claimed) | subprocess-only anyway | UNVERIFIED against artifact (flag) |
| everything else | Apache-2.0 / BSD-3 / MIT / Zlib / bzip2 | permissive | notices shipped (§5) |

## 5. Attribution plan (ship in release artifact)

`licensing/notices/`: `ortools-LICENSE` (Apache-2.0), `coin-or-Cbc-LICENSE.txt` (EPL-2.0 verbatim + provenance), `re2-LICENSE.txt`, `HiGHS-LICENSE.txt`, `HiGHS-THIRD_PARTY_NOTICES.md` (covers bundled third-party of HiGHS build). Add `attribution/ortools-native-notices.txt` summarizing abseil/protobuf/bzip2/zlib/SCIP with SPDX + flags. All shipped under `share/uape_layout/` data-files and referenced by the release manifest.

## 6. Unresolved questions / legal-review flags

1. **EPL version for bundled COIN-OR unverified** (sonames carry no version; wheel has no COIN-OR notice). Both EPL-1.0 and EPL-2.0 are acceptable under mission policy **subprocess-only**, but the exact notice text should match the bundled release. **Blocks stable-plugin; arena with warning.** Smallest next action: identify bundled COIN-OR versions from upstream OR-Tools 9.15 build recipe (github.com/google/ortools, allowed host) at legal review.
2. SCIP license asserted Apache-2.0 from release history; not confirmable from the artifact. Same promotion bar.
3. `GlpkParametersProto` stubs exist; our worker codegen must never request `GLPK` solver ids (enforced by allowlisting CP-SAT / GLOP / SCIP-free solver ids in codegen; registry `gpl_check`).

---

## Claim ledger

| # | Claim | Source | Verified |
|---|---|---|---|
| 1 | ortools 9.15.6755 direct license Apache-2.0 | wheel METADATA + LICENSE text | Y |
| 2 | CBC/CLP/CoinUtils/Cgl/Osi bundled as separate .so | wheel listing (§2) | Y |
| 3 | COIN-OR EPL version is 1.0 or 2.0 | sonames only; upstream master text is EPL-2.0 | **N — UNVERIFIED** (legal flag) |
| 4 | GLPK absent/disabled | files + dynsym + error strings (§3) | Y |
| 5 | GMP/MPFR absent | wheel listing | Y |
| 6 | abseil Apache-2.0, protobuf/re2 BSD-3, HiGHS MIT | upstream licenses (notices dir) + highspy wheel | Y (version match for bundled libs: soname-only) |
| 7 | SCIP Apache-2.0 | not in artifact | **N — UNVERIFIED** (legal flag) |


## 2026-12-19 updates (Phase B evidence)

- **C-B2**: SCIP **is** bundled (`ortools/.libs/libscip.so.10.0`, SCIP 10.0.0,
  Apache-2.0 — see `licensing/B2-scip-bundled-resolution.md`); the earlier
  "SCIP not bundled" non-claim is retracted.
- **B1 pin**: bundled COIN-OR = Cbc 2.10.12 / Cgl 0.60.9 / Clp 1.17.10 /
  CoinUtils 2.11.12 / Osi 0.108.11, all **EPL-2.0** (pins from google/or-tools
  v9.15 `cmake/dependencies/CMakeLists.txt`; license text fetched at those exact
  tags — see `licensing/B1-coin-or-epl-version.md`).
- **B3**: complete THIRD_PARTY_NOTICES for ALL bundled components now exists
  (`licensing/notices/ortools-THIRD_PARTY_NOTICES.md`) and ships in the wheel
  (see `licensing/B3-ortools-third-party-notices.md`).
- SoPlex 8.0.0 (Apache-2.0) is statically linked inside libscip (LPS=spx).
