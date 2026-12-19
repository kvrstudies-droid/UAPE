# Licensing Audit — shapely (computational backend, arena)

- **Audited:** 2026-12-19 · auditor: field-deployment (evidence-gated)
- **Artifact under audit:** `shapely-2.2.0-cp311-cp311-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl`
- **Wheel sha256:** `5d61088e2ef71dafad0dd4fae8a521cc1f20da4a89d3096bab5b3260b39b3052` (= PyPI digest for shapely 2.2.0, observed via `pip download` + `sha256sum`)
- **Verdict:** ELIGIBLE-WITH-CONDITIONS (see §4/§6) — no GPL; GEOS is LGPL-2.1, shipped as separate replaceable shared objects, used subprocess-only.

## 1. Direct license

| Claim | Source | Verified |
|---|---|---|
| `License-Expression: BSD-3-Clause` | wheel `shapely-2.2.0.dist-info/METADATA` (observed with `zipfile` read) | Y |
| `License-File: LICENSE.txt`, `License-File: LICENSE_GEOS` | same METADATA | Y |
| LICENSE.txt text = "BSD 3-Clause License" (Sean C. Gillies / Casper van der Wel / Shapely Contributors) | `shapely-2.2.0.dist-info/licenses/LICENSE.txt` (quoted copy: `licensing/notices/shapely-LICENSE.txt`) | Y |

## 2. Transitive dependency table

| Dependency | Version | License (SPDX) | Bundled in wheel | Native | Path in wheel |
|---|---|---|---|---|---|
| numpy | >=1.26 (env pin 2.4.x) | BSD-3-Clause | N (separate wheel) | yes (C) | `numpy/` (own dist) |
| GEOS | 3.14.1 (C API 1.20.5) | **LGPL-2.1** | **Y** | yes | `shapely.libs/libgeos-d1e818bb.so.3.14.1`, `shapely.libs/libgeos_c-ac38a227.so.1.20.5` |

NumPy license recorded in `attribution/python-renderers.txt` (C-A2 note on libquadmath applies to the numpy stack already in core).

## 3. Native library inventory

| File (exact name in wheel) | Component | Version |
|---|---|---|
| `shapely.libs/libgeos-d1e818bb.so.3.14.1` | GEOS core | 3.14.1 |
| `shapely.libs/libgeos_c-ac38a227.so.1.20.5` | GEOS C API | 1.20.5 |
| `shapely/_geometry_helpers.cpython-311-x86_64-linux-gnu.so` | shapely C extension | 2.2.0 |
| `shapely/_geos.cpython-311-x86_64-linux-gnu.so` | shapely C extension | 2.2.0 |
| `shapely/lib.cpython-311-x86_64-linux-gnu.so` | shapely C extension | 2.2.0 |

License-gated GEOS files are enumerated by the bundled notice itself: `LICENSE_GEOS` says `Files: libgeos-*.so.*, libgeos_c-*.so.*, libgeos.dylib, libgeos_c.dylib, geos-*.dll, geos_c-*.dll` and `License: LGPLv2.1` (quoted at `licensing/notices/shapely-LICENSE_GEOS`). No other native libraries in wheel.

## 4. Copyleft analysis

| Component | License | In-process or subprocess-only | Mechanism |
|---|---|---|---|
| GEOS (`libgeos*.so.*`) | LGPL-2.1 (per LICENSE_GEOS header: "License: LGPLv2.1") | **subprocess-only** (mission rule 2) | Worker process imports `shapely` (which dlopens GEOS) only inside the sandboxed render worker; the document-compiler process never imports shapely (code generation is pure string building — `plugin_pipeline._geometry_code`). Relink/replace: the GEOS objects are **separate files** (`shapely.libs/libgeos-*.so.*`) a user can replace or relink against; no static linking; LGPL §6 relinking satisfied by replaceable-shipped-objects + our subprocess boundary. |
| shapely Python/C | BSD-3-Clause | either (permissive) | — |

**GPL: NONE.** (Raw byte scan note: generic string scans of binaries can hit coincidental byte triples; license determination here rests on METADATA + license files + file inventory, all listed above.)

## 5. Attribution plan (ship in release artifact)

| File | Ships where |
|---|---|
| `licensing/notices/shapely-LICENSE.txt` (BSD-3 text) | `attribution/` + wheel `share/uape_layout/` data |
| `licensing/notices/shapely-LICENSE_GEOS` (LGPL-2.1 + GEOS file list) | same |
| `attribution/python-renderers.txt` (extended with shapely/GEOS lines) | same |

## 6. Unresolved questions / legal-review flags

1. **GEOS LGPL-2.1 "subprocess-only" ruling is an operational interpretation** (consistent with the repo's C-A2/RES-1 style rulings). If a legal ruling ever treats worker-process dlopen of a bundled LGPL lib as in-process linking, shapely drops to BLOCKED pending relink redesign. Reversal trigger documented in the final report.
2. Determinism note: output comparison must use **normalized WKT**, not bytes (registry `known_limitations`).

---

## Claim ledger (Section 0 rule)

| # | Claim | Source | Verified |
|---|---|---|---|
| 1 | shapely 2.2.0 direct license is BSD-3-Clause | wheel METADATA `License-Expression` | Y |
| 2 | GEOS is LGPLv2.1 and bundled | wheel `licenses/LICENSE_GEOS` header lines 1–8 | Y |
| 3 | GEOS libs are separate replaceable .so files | wheel file listing (§3) | Y |
| 4 | No GPL component in wheel | file+license inventory (§2–3) | Y |
| 5 | GEOS version 3.14.1 / C API 1.20.5 | exact `.so` filenames | Y |
