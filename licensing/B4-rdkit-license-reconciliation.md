# Blocker B4 — rdkit LICENSE.md reconciliation (2026-12-19)

**Status: RESOLVED (with dated correction C-B4 and a new finding F-B4a).**
Owner: release-architect.

## Dated correction (C-B4)

- **C-B4 (2026-12-19)**: The claim "rdkit LICENSE.md is MIT while metadata says
  BSD-3" looked contradictory. OBSERVED reconciliation: BOTH are true of
  DIFFERENT works inside the same wheel:
  - `rdkit-2025.9.5.dist-info/LICENSE.md` = **MIT License, Copyright (c) 2022
    Christopher Kuenneth** — the license of the **PyPI packaging wrapper**
    (the `rdkit` distribution on PyPI is packaged by Kuenneth's wrapper
    project), and `METADATA: License-File: LICENSE.md` points at it.
  - `rdkit/license.txt` = **BSD 3-Clause License** (Rational Discovery LLC,
    Greg Landrum, Julie Penzotti and others) — the license of the **upstream
    RDKit code**, matching `METADATA: License: BSD-3-Clause`.

## Evidence rows (claim | source | verified)

| claim | source | verified |
|---|---|---|
| Wheel ships a MIT LICENSE.md | `zipfile` read `rdkit-2025.9.5.dist-info/LICENSE.md` (1077 bytes): `MIT License` / `Copyright (c) 2022 Christopher Kuenneth` (full text in `licensing/notices/rdkit-PACKAGER-LICENSE.md`) | Y |
| Metadata declares BSD-3 | `rdkit-2025.9.5.dist-info/METADATA`: `License: BSD-3-Clause`, `License-File: LICENSE.md` | Y |
| Upstream code license is BSD-3 | `rdkit/license.txt` (1580 bytes): `BSD 3-Clause License` (full text = `licensing/notices/rdkit-LICENSE.txt`) | Y |
| Both texts are required notices for redistribution | the wheel distributes both works (packager wrapper + upstream code) | Y |
| Font assets carry their own licenses | `rdkit/Data/Fonts/*.txt` extracted verbatim → `licensing/notices/rdkit-FONT-LICENSES.txt`: roboto = Apache-2.0; telex = SIL OFL (reserved name Telex) | Y |

## New finding (F-B4a) — Amadeus font has NO license

`rdkit/Data/Fonts/amadeus_font_license.txt` states verbatim: *"This font was
found on the internet and did not come with a license. While we try to make
sure that all the fonts on fontsquirrel.com are properly licensed for
commercial use, there are many fonts that have either been abandoned by their
authors or the authors distribute their fonts without an explicit license."*
An unlicensed bundled font is a redistribution risk. Impact: **rdkit's
scorecard row 14 (license/attribution) cannot pass** while Amadeus ships;
rdkit therefore cannot be promoted until either (a) legal review accepts the
risk in writing, or (b) the Amadeus font is excluded/replaced. Smallest next
action: legal reviewer rules on Amadeus redistribution; alternative: configure
the rdkit depict path to never load `Amadeus` (it is only a font asset — the
SMILES+atom-table fallback never touches fonts).

## Correct notice set in the UAPE wheel

- `licensing/notices/rdkit-LICENSE.txt` — upstream BSD-3 (unchanged)
- `licensing/notices/rdkit-PACKAGER-LICENSE.md` — packager MIT (new)
- `licensing/notices/rdkit-FONT-LICENSES.txt` — font license texts incl. the
  Amadeus no-license statement (new)
