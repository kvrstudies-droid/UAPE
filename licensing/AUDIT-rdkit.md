# Licensing Audit — rdkit (renderer, arena / stable-plugin-candidate)

- **Audited:** 2026-12-19 · auditor: field-deployment (evidence-gated)
- **Artifacts:** installed `rdkit-2026.9.3.dist-info` (pin `rdkit==2026.9.3`, wheel sha256 `e6076cff…fef` recorded in `attribution/python-renderers.txt` from the 2026-12-19 PyPI probe), and the installed `rdkit.libs/` native set.
- **Verdict:** ELIGIBLE-WITH-CONDITIONS — BSD-3-Clause core; **Qt/GUI verified absent/unimported**; the mission's "Cairo drawing backend" claim is **CONTRADICTED for this artifact** (cairo neither bundled nor linked); notice gap for RDKit core + Boost fixed by shipped notices.

## 1. Direct license

| Claim | Source | Verified |
|---|---|---|
| `License: BSD-3-Clause` | `rdkit-2026.9.3.dist-info/METADATA` | Y |
| `License-File: LICENSE.md` **is the wheel packager's MIT text** ("MIT License, Copyright (c) 2022 Christopher Kuenneth") — NOT the RDKit core license | `rdkit-2026.9.3.dist-info/licenses/LICENSE.md` head/tail read | Y |
| RDKit core upstream license = "BSD 3-Clause License" | verbatim fetch `github.com/rdkit/rdkit` `license.txt` → `licensing/notices/rdkit-LICENSE.txt` | Y |

## 2. Transitive dependency table

| Dependency | Version | License (SPDX) | Bundled in wheel | Native | Path |
|---|---|---|---|---|---|
| numpy | 2.4.x | BSD-3-Clause | N | yes | own dist |
| Boost (iostreams, numpy311, python311, random, regex, serialization, wserialization) | 1.85.0 | BSL-1.0 | **Y** | yes | `rdkit.libs/libboost_*.so.1.85.0` |
| PyQt5/PyQt6 | not installed / not bundled | GPL/Commercial | **N** | — | — |
| Cairo | not bundled, not linked | LGPL-2.1/MPL-1.1 | **N** | — | — |

## 3. Native library inventory + GUI verification

- `rdkit.libs/` contains `libRDKit*.so.1` (20+ module libs) + 7 `libboost_*-*.so.1.85.0` and **nothing else** (observed `ls | grep -v libRDKit`).
- **Qt: ABSENT and not imported.** No Qt shared libs; ELF `DT_NEEDED` of `libRDKitMolDraw2D-f504b271.so.1` lists **no** Qt/cairo entries (observed via ELF dynamic-section parse). `rdkit/Chem/Draw/__init__.py:28-48` imports Qt only behind `find_spec(pyqt_pkg)` guards for the optional Qt drawer (`rdMolDraw2DQt`); our worker uses `Draw.MolToSVG` / `Draw.MolToImage` which never touch it (and PyQt is not installed → guard fails anyway).
- **Cairo: NOT the backend in use for this pin.** `libRDKitMolDraw2D` merely *mentions* the string "cairo" (optional feature name) but does not link it (DT_NEEDED above). `Draw.MolToImage` uses PIL; `Draw.MolToSVG` writes SVG directly. Registry record corrected accordingly (`gui_license_exception` retained: Qt modules must never be imported).

## 4. Copyleft analysis

| Component | License | Status |
|---|---|---|
| Qt/GUI | GPL/Commercial | **ABSENT — must stay so** (rule 5). Worker codegen imports only `rdkit.Chem` + `rdkit.Chem.Draw`; AST worker allowlist admits `rdkit` and the tests assert `rdMolDraw2DQt` never imported. |
| Cairo | LGPL-2.1/MPL-1.1 | **not linked/not imported** in this wheel; if a future pin bundles cairo, it becomes subprocess-only + notice, or BLOCK. |
| Boost | BSL-1.0 (permissive) | bundled; notice shipped (§5). |
| everything visible | BSD-3-Clause / BSL-1.0 | no GPL. |

## 5. Attribution plan

Ship: `licensing/notices/rdkit-LICENSE.txt` (core BSD-3), `licensing/notices/boost-LICENSE_1_0.txt`, plus a note that the wheel's `LICENSE.md` is the packager's MIT text (all three texts preserved). Extend `attribution/python-renderers.txt`.

## 6. Unresolved questions / legal-review flags

1. The dist-info `License: BSD-3-Clause` vs shipped `LICENSE.md` (MIT, packager) mismatch is a packaging artifact of the PyPI "rdkit" distribution; our attribution ships both texts. Legal-review flag: confirm BSD-3 remains the governing license for the binary libs (upstream `license.txt` says BSD-3).
2. Promotion to stable-plugin stays gated on the "platform audit" (multi-arch wheels) per registry note.

---

## Claim ledger

| # | Claim | Source | Verified |
|---|---|---|---|
| 1 | rdkit 2026.9.3 metadata license BSD-3-Clause | dist-info METADATA | Y |
| 2 | shipped LICENSE.md is MIT (packager) | dist-info LICENSE.md | Y |
| 3 | upstream RDKit core is BSD-3 | github.com/rdkit/rdkit license.txt (verbatim copy in notices) | Y |
| 4 | Qt/GUI absent & unimported | rdkit.libs listing + DT_NEEDED + guarded import inspection | Y |
| 5 | Cairo not bundled/linked (mission claim contradicted for this pin) | DT_NEEDED + libs listing | Y |
| 6 | Boost 1.85 bundled under BSL-1.0 | rdkit.libs listing + boost LICENSE_1_0 fetched | Y |


## 2026-12-19 updates (Phase B evidence)

- **C-B4**: `dist-info/LICENSE.md` = MIT of the **PyPI packager** (Christopher
  Kuenneth); `rdkit/license.txt` = upstream **BSD-3**; `METADATA License:
  BSD-3-Clause` refers to upstream. Both notices now ship
  (`rdkit-LICENSE.txt`, `rdkit-PACKAGER-LICENSE.md`, `rdkit-FONT-LICENSES.txt`)
  — see `licensing/B4-rdkit-license-reconciliation.md`.
- **F-B4a**: the bundled **Amadeus font has no license**
  (`rdkit/Data/Fonts/amadeus_font_license.txt` states it was "found on the
  internet and did not come with a license"). rdkit cannot pass scorecard
  row 14 while Amadeus ships — legal ruling or font exclusion required.

## Addendum 2026-12-19 — F-B4a resolved by documented strip (Path A)

The Amadeus.ttf finding (no license; the accompanying file is a FontSquirrel
disclaimer of non-license) is resolved: the font, its non-license disclaimer,
and the unlicensed Chem/Draw/FreeSans.ttf are removed from the shipped wheel by
scripts/strip_unlicensed_fonts.py (deterministic repack; upstream e6076cff… →
stripped 188df10e…). See admission/F-B4a-amadeus-resolution.md and
attribution/rdkit.md. Row 14 of the promotion scorecard flips to PASS on the
stripped artifact ("Amadeus font not bundled").
