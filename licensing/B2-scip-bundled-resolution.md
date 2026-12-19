# Blocker B2 — SCIP bundled? License resolution (2026-12-19)

**Status: RESOLVED (with dated correction C-B2).** SCIP **is** bundled; the
exact version and license are pinned from verified sources. Owner:
dep-governance.

## Dated correction (C-B2)

- **C-B2 (2026-12-19)**: Prior audits recorded "SCIP is not bundled in the
  ortools wheel" (non-claim). OBSERVED contradiction: `unzip -l
  ortools-9.15.6755-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`
  lists **`ortools/.libs/libscip.so.10.0`** (plus `SCIP*` symbol tables in
  `libortools.so.9`, `knapsack_solver` and `_pywraplp.so`, which reference
  `libscip.so.10.0` and expose `SCIP_MIXED_INTEGER_PROGRAMMING`). The earlier
  non-claim is retracted.

## Evidence rows (claim | source | verified)

| claim | source | verified |
|---|---|---|
| SCIP is bundled in the ortools wheel | `unzip -l` → `ortools/.libs/libscip.so.10.0`; `nm -D --undefined-only libortools.so.9` → `U SCIPaddCoefLinear`, `U SCIPaddCons`, … | Y |
| The bundled SCIP version is **10.0.0** | google/or-tools @ v9.15 `cmake/dependencies/CMakeLists.txt` (fetched 2026-12-19 via api.github.com): `FetchContent_Declare(scip GIT_REPOSITORY "https://github.com/scipopt/scip.git" GIT_TAG "v10.0.0")` — consistent with soname `libscip.so.10.0` | Y |
| SCIP 10.0.0 is licensed **Apache-2.0** | `licensing/notices/scip-LICENSE.txt` = verbatim `LICENSE` from github.com/scipopt/scip @ v10.0.0 (fetched 2026-12-19) — first lines verbatim: `                                 Apache License` / `                           Version 2.0, January 2004` | Y |
| SoPlex (SCIP's LP kernel, built-in) is bundled inside libscip | ortools v9.15 pin `soplex v8.0.0` with `set(LPS "spx" ... FORCE)` (verbatim from the same CMakeLists) — the wheel contains no separate libsoplex, i.e. statically linked into `libscip.so.10.0` | Y |
| SoPlex 8.0.0 is licensed **Apache-2.0** | `licensing/notices/soplex-LICENSE.txt` = verbatim `LICENSE` from github.com/scipopt/soplex @ v8.0.0 | Y |
| SCIP remains **unused by the UAPE optimization path** | UAPE `optimization.v1` maps ONLY to `pywraplp`/`model_builder` with solver `"CBC"` / `"SCIP"`? — OBSERVED: `src/uape_layout/plugin_pipeline.py` `_layout_code` uses `pywraplp.Solver.CreateSolver("CBC")` and model_builder for assignment; SCIP solver string is not referenced in `src/` (`grep -rn SCIP src/` empty) | Y |
| GLPK remains ABSENT from the wheel (INV-003) | same `unzip -l` listing: no `libglpk`; `strings`/`nm` scans of all 3 levels (see AUDIT-ortools.md) | Y |

## Verbatim license text

Full verbatim text: `licensing/notices/scip-LICENSE.txt` (Apache License 2.0,
11,358 bytes, SHA-computable from file) and `licensing/notices/soplex-LICENSE.txt`
(identical Apache-2.0 standard text). Both are shipped in the wheel as part of
`licensing/notices/ortools-THIRD_PARTY_NOTICES.md` (see B3).

## Eligibility impact

Apache-2.0 is on the approved list (Phase 0). SCIP/SoPlex bundling does NOT
add a license blocker. The remaining ortools blockers are B1 (Cbc EPL-2.0
legal sign-off) and B5 (GEOS LGPL for shapely). ortools stays `arena` until
B1 clears.
