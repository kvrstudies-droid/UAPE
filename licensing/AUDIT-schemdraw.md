# Licensing Audit — schemdraw (renderer, arena / stable-plugin-candidate)

- **Audited:** 2026-12-19 · auditor: field-deployment (evidence-gated)
- **Artifact:** installed `schemdraw-0.23.dist-info` (pin `schemdraw==0.23`, wheel sha256 `b6af33cf…ac5` recorded in `attribution/python-renderers.txt` from the 2026-12-19 PyPI probe).
- **Verdict:** ELIGIBLE — MIT, pure Python, no native code, no copyleft.

## 1. Direct license

| Claim | Source | Verified |
|---|---|---|
| `License: MIT` | `schemdraw-0.23.dist-info/METADATA` | Y |
| `License-File: LICENSE.txt` (MIT text) | `schemdraw-0.23.dist-info/licenses/LICENSE.txt` | Y |

## 2. Transitive dependency table

| Dependency | Version | License | Bundled | Native |
|---|---|---|---|---|
| matplotlib | 3.9.x (env) | PSF-2.0 | N | optional |
| (schemdraw extras) | not required by our worker | — | — | — |

## 3. Native library inventory

None — pure Python package (no `.so` in dist).

## 4. Copyleft analysis

None. No LGPL/EPL/GPL components.

## 5. Attribution plan

Already covered by `attribution/python-renderers.txt` (schemdraw MIT line). No new notices required.

## 6. Unresolved questions / legal-review flags

None. Promotion gated on fixtures only (registry `known_limitations`), not licensing.

---

## Claim ledger

| # | Claim | Source | Verified |
|---|---|---|---|
| 1 | schemdraw 0.23 is MIT | dist-info METADATA + LICENSE.txt | Y |
| 2 | no native libs | dist listing | Y |
