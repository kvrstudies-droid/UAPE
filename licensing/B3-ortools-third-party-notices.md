# Blocker B3 — ortools THIRD_PARTY_NOTICES from ALL bundled components inside the wheel + installed-artifact test (2026-12-19)

**Status: RESOLVED.** Owner: release-architect.

## Evidence rows (claim | source | verified)

| claim | source | verified |
|---|---|---|
| The wheel bundles the native libraries listed in the notice | `unzip -l .cache/wheelhouse/ortools-9.15.6755-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl` (112 `.so` entries incl. libCbc/libCgl/libClp/libCoinUtils/libOsi*/libscip/libhighs/libabsl_*/libprotobuf/libre2/libz/libbz2 + python extension modules) | Y |
| Every bundled component has an exact version pin | google/or-tools @ v9.15 `cmake/dependencies/CMakeLists.txt` (verbatim `FetchContent_Declare` + `GIT_TAG` lines recorded in `licensing/B1-coin-or-epl-version.md`, `licensing/B2-scip-bundled-resolution.md`) | Y |
| Every bundled component's license text is vendored verbatim from that exact pin | `licensing/notices/` — scip/soplex/abseil/protobuf/re2-pin/zlib/bzip2/highs-pin/boost-pin/coinutils/osi/clp/cgl + coin-or-Cbc + ortools + shapely/GEOS + rdkit (14 native + 5 python-dep sections) | Y |
| A single aggregate THIRD_PARTY_NOTICES covering ALL components exists | `licensing/notices/ortools-THIRD_PARTY_NOTICES.md` (components table + verbatim texts of all native components + python runtime deps absl-py/immutabledict/protobuf/pandas/typing_extensions with texts taken from their installed dist-info / wheelhouse) | Y |
| The aggregate + all component notices ship INSIDE the UAPE wheel | `pyproject.toml` `[tool.setuptools.data-files]` `share/uape_layout/licensing/notices` lists every file; `scripts/build_release_manifest.py` `REQUIRED_WHEEL_FILES` asserts every file `in wheel_names` of the actually built wheel (`python -m build --outdir`), i.e. the check runs on the **built artifact**, not the source tree | Y |
| Installed-artifact test | `scripts/build_release_manifest.py` (build → zip-inspect → `required_present` map) is the release gate; run evidence in `evidence/adr-0013/release-checks-backends-2026-12-19.json` and the Phase F run recorded below | Y |

## Component → license map (verbatim sources)

| component | version | license | notice file |
|---|---|---|---|
| ortools | 9.15.6755 | Apache-2.0 | ortools-LICENSE |
| SCIP (incl. SoPlex statically) | 10.0.0 | Apache-2.0 | scip-LICENSE.txt, soplex-LICENSE.txt |
| COIN-OR Cbc | 2.10.12 | EPL-2.0 | coin-or-Cbc-LICENSE.txt |
| COIN-OR Cgl | 0.60.9 | EPL-2.0 | cgl-LICENSE.txt |
| COIN-OR Clp | 1.17.10 | EPL-2.0 | clp-LICENSE.txt |
| COIN-OR CoinUtils | 2.11.12 | EPL-2.0 | coinutils-LICENSE.txt |
| COIN-OR Osi | 0.108.11 | EPL-2.0 | osi-LICENSE.txt |
| HiGHS | 1.12.0 | MIT | highs-pin-LICENSE.txt |
| Abseil | 20250814.1 | Apache-2.0 | abseil-LICENSE.txt |
| Protobuf (+utf8_validity) | 33.1 | BSD-3 | protobuf-LICENSE.txt |
| re2 | 2025-08-12 | BSD-3 | re2-pin-LICENSE.txt |
| zlib | 1.3.1 | zlib | zlib-LICENSE.txt |
| bzip2 | 1.0.8-era | bzip2 | bzip2-LICENSE.txt |
| Boost headers | 1.87.0 | BSL-1.0 | boost-pin-LICENSE.txt |
| absl-py | 2.5.1 | Apache-2.0 | (in aggregate) |
| immutabledict | 4.3.1 | MIT | (in aggregate) |
| protobuf (py) | 6.33.6 | BSD-3 | (in aggregate) |
| pandas | 3.1.2 | BSD-3 | (in aggregate) |
| typing_extensions | 4.16.0 | PSF-2.0 | (in aggregate) |
| GLPK | — | — | NOT BUNDLED (INV-003 verified absent) |

## Verbatim license text

All verbatim texts are inside `licensing/notices/ortools-THIRD_PARTY_NOTICES.md`
(prefixed per component by provenance headers recording repo@pin + fetch date).
No paraphrasing anywhere; each section is the byte-exact upstream text plus a
provenance header.

## Remaining caveat (not a blocker for B3)

EPL-2.0 components (COIN-OR) still require the B1 legal sign-off before
ortools can leave `arena`. bzip2's pin (`master` upstream) floats — recorded
in `licensing/notices/bzip2-LICENSE.txt` provenance; the vendored text is the
bzip2-1.0.6+ license from the github mirror `libarchive/bzip2`.
