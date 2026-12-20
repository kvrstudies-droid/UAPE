# Licensing Audit — vendored Typst packages (lilaq chain + misc)

- **Audited:** 2026-12-19 · auditor: field-deployment (evidence-gated)
- **Artifacts:** `vendor_typst_packages/preview/<name>/<version>/` (12 packages; per-package sha256 in `vendor_typst_packages/VENDOR-RECORD.json`); upstream registry pin `github.com/typst/packages @ fad4d991`.
- **Verdict:** ELIGIBLE (all permissive) — CeTZ (LGPL) handled separately under RES-1 (`attribution/typst-cetz-RES-1.txt`), not vendored, build-time-only.

## 1. Direct licenses (from each vendored `typst.toml` `license` field — quoted exactly)

| Package | Version | `license =` (verbatim from typst.toml) | License file in tree |
|---|---|---|---|
| elembic | 1.1.1 | `MIT OR Apache-2.0` | LICENSE, LICENSE-APACHE, LICENSE-MIT |
| hy-dro-gen | 0.1.1 | `MIT` | LICENSE |
| komet | 0.1.0 | `MIT` | LICENSE |
| komet | 0.2.0 | `MIT` | LICENSE |
| lilaq | 0.6.0 | `MIT` | LICENSE |
| meander | 0.4.6 | `MIT` | LICENSE |
| mitex | 0.2.8 | `Apache-2.0` | LICENSE |
| sheetwise | 0.1.0 | `MIT` | LICENSE |
| suiji | 0.5.1 | `MIT` | LICENSE |
| tiptoe | 0.4.0 | `MIT` | LICENSE.txt |
| wrap-it | 0.1.1 | `Unlicense` | LICENSE |
| zero | 0.6.1 | `MIT` | LICENSE |

## 2. Transitive / embedded components

| Component | Where | License |
|---|---|---|
| hypher.wasm | hy-dro-gen 0.1.1 `assets/hypher.wasm` | MIT (Vanille-N hypher; package LICENSE covers) |
| komet.wasm | komet 0.1.0/0.2.0 `src/komet.wasm` | MIT |
| suiji core.wasm | suiji 0.5.1 `src/core.wasm` | MIT |
| mitex.wasm | mitex 0.2.8 `mitex.wasm` | Apache-2.0 |
| CeTZ 0.5.3 | NOT vendored; build-time only for fletcher | LGPL-3.0-or-later via **RES-1** (see `attribution/typst-cetz-RES-1.txt`) |

## 3. Native library inventory

WASM plugin modules only (above); no OS shared libraries.

## 4. Copyleft analysis

No GPL. The only copyleft in the Typst graph is CeTZ (LGPL-3.0-or-later) — **not vendored and never executed in-process**; consumed as build-time source by the typst compiler under the RES-1 ruling with attribution + reversal trigger recorded. (Per this mission's rule 2 wording, CeTZ remains "build-time source interpretation", not linking — the ruling stands as of 2026-12-19.)

## 5. Attribution plan

Existing: `attribution/typst-lilaq.txt` (chain), `attribution/typst-cetz-RES-1.txt`. This audit adds no new obligations; `VENDOR-RECORD.json` already carries per-package sha256 + license_file paths.

## 6. Unresolved questions / legal-review flags

1. RES-1 reversal trigger remains the recorded one (legal ruling that build-time source interpretation counts as linking) — would affect fletcher, not the lilaq chain.
2. `genotypst` (tree.wasm LGPL) is NOT vendored here; platform-review flag stays open in the V2 evidence map.

---

## Claim ledger

| # | Claim | Source | Verified |
|---|---|---|---|
| 1 | 12 packages, each with LICENSE file + sha256 record | VENDOR-RECORD.json + tree listing | Y |
| 2 | SPDX strings as quoted above | each vendored typst.toml `license` line | Y |
| 3 | CeTZ LGPL not vendored | tree listing + RES-1 record | Y |
