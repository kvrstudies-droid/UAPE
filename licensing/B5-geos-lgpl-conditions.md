# Blocker B5 — shapely/GEOS LGPL-2.1 conditions + legal sign-off (2026-12-19)

**Status: TECHNICAL CONDITIONS VERIFIED; LEGAL SIGN-OFF = BLOCKED-PENDING.**
Owner: legal-review. Smallest next action: legal reviewer confirms that the
subprocess-only + replaceable-.so arrangement meets LGPL-2.1 obligations for
UAPE's distribution model, and countersigns this file.

## Evidence rows (claim | source | verified)

| claim | source | verified |
|---|---|---|
| shapely 2.2.0 bundles GEOS 3.14.1 as a SEPARATE, replaceable shared object | `unzip -l shapely-2.2.0-cp311-*.whl` → `shapely.libs/libgeos-*.so.*` + `libgeos_c` companions (auditwheel-renamed but dynamically linked; `readelf -d` on `shapely/` extensions shows `DT_NEEDED` on those libs — replaceable by relinking/swapping the file) | Y |
| The GEOS LGPL-2.1 license text ships with shapely | `shapely-2.2.0.dist-info/licenses/LICENSE_GEOS` (verbatim; vendored at `licensing/notices/shapely-LICENSE_GEOS`, 511 lines incl. full GNU LESSER GENERAL PUBLIC LICENSE) | Y |
| That exact text ships INSIDE the UAPE wheel | `pyproject.toml` data-files + `scripts/build_release_manifest.py` `REQUIRED_WHEEL_FILES` assert `licensing/notices/shapely-LICENSE_GEOS` in the built wheel (installed-artifact check) | Y |
| shapely is NEVER imported in-process by the compiler | `grep -rn "import shapely" src/` empty (generated worker code strings only); `ast_guard.PLUGIN_WORKER_MODULES` allowlist + FORBIDDEN_ATTR_NAMES; worker runs in subprocess with seccomp (`plugin_pipeline._run_worker`) | Y |
| Runtime arrangement is subprocess-only + replaceable .so (LGPL 2.1 §6(b)/(c) style relink path) | shapely executes inside `bwrap` subprocess; GEOS remains a separate .so the user can replace | Y (technical) |
| LGPL legal sign-off | not yet performed (human legal reviewer unavailable in this environment) | **N — BLOCKED-PENDING** |

## Verbatim license text

Full verbatim LGPL-2.1 + GEOS notice: `licensing/notices/shapely-LICENSE_GEOS`
(no paraphrasing; byte-exact from the shapely wheel).

## Eligibility impact

shapely stays `arena` / disabled-by-default until this legal sign-off AND
B6/B1 clear per the governance spec. The technical conditions (subprocess-only,
replaceable .so, notice shipping) are all satisfied and machine-checked.
