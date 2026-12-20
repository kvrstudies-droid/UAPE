# attribution / rdkit (rdkit-depict)

Package: `rdkit==2026.9.3` (pyproject `[chem]` pin; registry `rdkit-depict`)
Upstream license: **BSD-3-Clause** — `rdkit/license.txt` inside the wheel.
Packager license: **MIT** — `rdkit-2026.9.3.dist-info/LICENSE.md` (Kuenneth).
Reconciliation record: `licensing/B4-rdkit-license-reconciliation.md`.
Notices shipped in the UAPE wheel: `licensing/notices/rdkit-LICENSE.txt`,
`rdkit-PACKAGER-LICENSE.md`, `rdkit-FONT-LICENSES.txt`.

## Documented artifact modification (2026-12-19, F-B4a Path A)

**Not a silent mutation.** The wheel UAPE ships/installs from its wheelhouse is
repacked by `scripts/strip_unlicensed_fonts.py` with these removals
(full record incl. per-member sha256: `licensing/wheelhouse-mutations.json`):

| removed member | reason |
|---|---|
| `rdkit/Data/Fonts/Amadeus.ttf` | no license; accompanying `amadeus_font_license.txt` is a FontSquirrel disclaimer — *"This font was found on the internet and did not come with a license."* / *"This is no guarantee of such freedom."* (full verbatim text: `admission/F-B4a-amadeus-resolution.md` §2) |
| `rdkit/Data/Fonts/amadeus_font_license.txt` | the above non-license disclaimer for the removed font (verbatim preserved in the admission file) |
| `rdkit/Chem/Draw/FreeSans.ttf` | no license evidence anywhere in the artifact (font name table family "FreeSans"; `rdkit/license.txt` has no FreeSans/FreeFont mention); non-load-bearing — default depiction renders byte-identical SVG without it |

Hashes (sha256):

- upstream wheel: `e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef`
- repacked wheel: `188df10ed95bead3c215d4b4e8dc4b833e13e13615b04e01cac86799e2661def`
  (deterministic repack: every other member byte-identical; wheel `RECORD`
  updated to drop the removed rows)

The repack is reproducible: re-stripping a freshly downloaded upstream wheel
yields the same hash (machine-checked by
`tests/test_no_unlicensed_fonts_in_wheel.py`). Default depiction output is
unchanged by the strip (before/after render hashes identical:
`CCO 1e330cce4885759b`, aspirin `d16d335a676b39c5`, benzene `beeae19ce9a65e34`).

Fonts that remain in the artifact: `rdkit/Data/Fonts/ComicNeue-Regular.ttf`
(OFL-1.1 — `OFL.txt` in the same directory) and `rdkit/Data/Fonts/Telex-Regular.ttf`
(OFL-1.1 — `telex_font_license.txt` in the same directory). Verbatim texts:
`licensing/notices/rdkit-FONT-LICENSES.txt`.
