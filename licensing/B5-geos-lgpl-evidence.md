# B5 — GEOS LGPL evidence package (shapely 2.2.0)

Status: **EVIDENCE COMPLETE** (6/6 points, every claim copied from the shipped
artifacts on 2026-12-19). Legal sign-off: **NOT AVAILABLE in this environment**
— see `licensing/B5-legal-signoff.md`. Per Resolution Edition §7 hard stop, the
recorded decision is **BLOCKED (arena-only)** — shapely is NOT promoted until
human legal sign-off is recorded.

Format: `claim | source | verified`.

| # | Claim | Source (artifact path) | Verified |
|---|-------|------------------------|----------|
| 1 | The shapely Python wrapper is **BSD-3-Clause** (wheel `License-Expression`), one of the approved permissive licenses (MIT/BSD-3/Apache-2.0/PSF). Note: prior drafts called it "MIT"; the wheel METADATA states `BSD-3-Clause`. Both are on the approved list; the observed value governs. | shapely 2.2.0 wheel / installed dist `shapely-2.2.0.dist-info/METADATA` (`License-Expression: BSD-3-Clause`); same value recorded in `admission/shapely-REPORT.md` §1 | OBSERVED |
| 2 | The **bundled GEOS is LGPL-2.1**, declared verbatim in the license file shipped inside the distribution: "Name: Geometry Engine Open Source (GEOS) … License: LGPLv2.1", followed by the full GNU LGPL 2.1 text. | `licensing/notices/shapely-LICENSE_GEOS` (extracted verbatim from `shapely-2.2.0.dist-info/licenses/LICENSE_GEOS`; provenance line in the file itself) | OBSERVED |
| 3 | GEOS arrives as **separate, replaceable shared objects**, dynamically linked — the LGPL relinking right is structurally preserved: `shapely.libs/libgeos_c-ac38a227.so.1.20.5` has `NEEDED [libgeos-d1e818bb.so.3.14.1]` (dynamic linkage; nothing is statically linked into UAPE code). | `readelf -d` on the installed `shapely.libs/libgeos_c-ac38a227.so.1.20.5`; files listed by `ls` of `site-packages/shapely.libs/` (libgeos 3.14.1 + libgeos_c 1.20.5) | OBSERVED |
| 4 | The license text travels with the distribution: `licensing/notices/shapely-LICENSE.txt` (BSD-3 wrapper license) **and** `shapely-LICENSE_GEOS` (LGPL GEOS) ship in the wheel's `licensing/notices/`; wheel license-file count = 32 (INV-002, machine-checked). | `licensing/notices/`; release-gate check INV-002 in `evidence/adr-0013/release-checks-resolution-2026-12-19.json` (evidence contains the 32-file listing) | OBSERVED |
| 5 | **Subprocess-only interaction.** The compilation pipeline never links or imports GEOS/GDAL/shapely in-process: shapely is reached only through the standalone renderer subprocess `scripts/renderers/shapely_backend.py`, invoked via `run_node`-style isolation (`shapely_` prefix contract). Machine-checked invariant INV-001 pins the import graph; `src/uape_layout/ast_guard.py` denylists both `shapely` and `ortools` (lines 107-108) as forbidden imports anywhere in the pipeline. | `tests/test_invariant_no_backend_imports.py` (INV-001); `src/uape_layout/ast_guard.py` | OBSERVED |
| 6 | **No in-process linking right is exercised.** Because the only contact with the LGPL library is a separate OS process boundary and replaceable `.so` files, UAPE exercises none of the LGPL in-process linking obligations (§6 relinking/dlopen). The GEOS binaries can be replaced with a user-built GEOS without modifying UAPE. | structural consequence of rows 3 + 5; INV-001 keeps it from regressing silently (`on_violation: BLOCKED`) | OBSERVED (structural) |

## Ready-to-file legal question

> May UAPE ship the shapely 2.2.0 Python wheel — which bundles the LGPL-2.1
> GEOS libraries as separate, dynamically-linked, replaceable shared objects
> (`shapely.libs/libgeos-*.so`), with the LGPL-2.1 text shipped verbatim
> (`LICENSE_GEOS`) — given that the UAPE compilation pipeline itself never
> links, imports, or dlopens GEOS/GDAL/shapely in-process (machine-checked
> invariant INV-001 + AST denylist), and touches shapely only through the
> standalone subprocess renderer `scripts/renderers/shapely_backend.py`?
> Specifically: (a) does this subprocess-only, dynamically-linked,
> replaceable-objects arrangement satisfy LGPL-2.1 §6 for a binary
> distribution of a permissive-licensed wrapper project; (b) is GEOS reached
> across a process boundary (rather than in-process dlopen) fully within the
> "LGPL-via-subprocess-only" policy UAPE operates under; (c) are any
> additional obligations triggered (notice-text sufficiency, user-facing
> relink instructions, patent notices)?

## Scorecard status (unchanged)

All 14 rows on the installed artifact PASS (`admission/shapely-REPORT.md`,
generated 2026-12-19 by `scripts/admission_harness.py`; overall PASS). The
scorecard is necessary but not sufficient: Resolution Edition requires the
recorded legal sign-off as an independent promotion condition.
