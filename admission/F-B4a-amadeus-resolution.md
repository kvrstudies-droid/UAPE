# F-B4a resolution — Amadeus.ttf unlicensed font (2026-12-19)

**Status: RESOLVED — Path A (strip + document + test).**
Artifact: `rdkit-2026.9.3-cp311-cp311-manylinux_2_28_x86_64.whl` (upstream
sha256 `e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef`,
re-downloaded from PyPI and re-verified against `licensing/WHEELHOUSE.sha256`).

## 1. Claim table (claim | source | verified)

| # | claim | source (command / file:line) | verified |
|---|-------|------------------------------|----------|
| 1 | Default depiction does NOT use Amadeus | clean-venv probe (spec §3.1 verbatim, `/tmp/rdkit-probe`, `rdkit==2026.9.3`): `AMADEUS_IN_SVG: False`, `FONT_FAMILY: []` for SMILES `CCO`, default `MolDraw2DSVG` options | Y |
| 2 | No default-path code references the font | `grep -rn "Amadeus" <site-packages>/rdkit --include="*.py"` (excluding comicMode/test) → **empty** = `NO_DEFAULT_PATH_REFERENCE` | Y |
| 3 | The wheel ships `rdkit/Data/Fonts/Amadeus.ttf` | zipfile member listing (sha256 `675400dc5b1dabb48ece9ca50b281a48fbf6caf683de0b99a2232a130065f641`) | Y |
| 4 | The accompanying `amadeus_font_license.txt` is NOT a license | verbatim text (below): *"This font was found on the internet and did not come with a license."* + *"This is no guarantee of such freedom."* | Y |
| 5 | Path C (license verified) is unavailable | the artifact's own "license" file is an explicit non-license; primary sources (FontSquirrel page, Dieter Steffmann collection) unreachable from the build environment and, per the disclaimer, carry no grant to verify | Y |
| 6 | `rdkit/Chem/Draw/FreeSans.ttf` also ships with no license evidence | same-dir listing (no license file); `rdkit/license.txt` (1580 B) contains **no** FreeSans/FreeFont mention (`freesans@-1 freefont@-1`) | Y |
| 7 | FreeSans is non-load-bearing | rename-away probe: default depiction renders without it — `CCO` svg = 1995 B (byte-size equal to the pre-mission scorecard row-1 evidence "ethanol: svg 1995B"); atom-labelled render 3137 B, no error | Y |
| 8 | Stripping does not alter default depiction output | before/after site-packages strip, sha256 of default renders: `CCO 1e330cce4885759b`, aspirin `d16d335a676b39c5` (= pre-mission scorecard row-2 determinism hash), benzene `beeae19ce9a65e34` — **identical** | Y |
| 9 | The strip is recorded, reproducible, machine-checked | `licensing/wheelhouse-mutations.json` (upstream `e6076cff…` → stripped `188df10ed95bead3…`, 3 members removed with per-member sha256 + reasons); `scripts/strip_unlicensed_fonts.py --check` → `STRIP CHECK OK`; test `tests/test_no_unlicensed_fonts_in_wheel.py` | Y |

## 2. Verbatim: `rdkit/Data/Fonts/amadeus_font_license.txt` (847 B, removed with the font)

> This font was found on the internet and did not come with a license. While we
> try to make sure that all the fonts on fontsquirrel.com are properly licensed
> for commercial use, there are many fonts that have either been abandoned by
> their authors or the authors distribute their fonts without an explicit
> license.
>
> It is our opinion that if the unlicensed font is freely available for download
> from either the original source or from multiple free-font sites then we
> assume it to be safe to use the font commercially. This is no guarantee of
> such freedom, but there are so many unlicensed free fonts distributed by
> primary sources that the intentions must be read that the font is free to use
> how you like.
>
> We are not lawyers and don't pretend to be them on TV. Please report any
> errors/violations you know of. http://www.fontsquirrel.com/contact

This is a statement of **absence** of license ("did not come with a license",
"no guarantee of such freedom", "We are not lawyers") — not a grant.

## 3. Decision

**Path A — strip.** `Amadeus.ttf`, its non-license disclaimer, and the
unlicensed `FreeSans.ttf` are removed from the shipped artifact by
`scripts/strip_unlicensed_fonts.py` (deterministic repack; every other wheel
member preserved byte-for-byte; wheel `RECORD` updated). The modification is
recorded in `licensing/wheelhouse-mutations.json` + `attribution/rdkit.md` +
`licensing/notices/rdkit-FONT-LICENSES.txt` and machine-checked by
`tests/test_no_unlicensed_fonts_in_wheel.py`. Remaining wheel fonts
(ComicNeue-Regular.ttf, Telex-Regular.ttf) each carry a license file in the
same directory (`OFL.txt`, `telex_font_license.txt`).

Repacked wheel: `rdkit-2026.9.3-cp311-cp311-manylinux_2_28_x86_64.whl`
sha256 `188df10ed95bead3c215d4b4e8dc4b833e13e13615b04e01cac86799e2661def`.
