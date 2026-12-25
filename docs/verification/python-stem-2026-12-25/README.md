# python-stem render verification — 2026-12-25

Round: `python-stem` under `.agents-proposed` (issue #59). Boxes, silent figure
drops and missing font fingerprint are the defects this pass removes.

## Evidence files

- `telugu-rendered.png` / `telugu-rendered.svg` — title `ఆంధ్రప్రదేశ్ ఫలితాలు`,
  x-label `శాతం (%)`, Telugu tick labels (`అ`/`బ`/`స`): 31 glyph definitions,
  18 from Noto Sans Telugu, **0** `LastResort` boxes. (Latin twin output is
  byte-identical to `main` — see below.)
- `tamil-refusal.json` — Tamil title refused: no SVG/PNG produced, one
  reader-facing diagnostic, `no assured font covers` text.
- `latin-identity.json` — 1400-chart Latin corpus (harsh/ordinary/short) plus a
  100-chart spot check on the final four-family list.

## Corpus methodology

Both sides rendered in the same venv (`.venv`) with the same corpus (seed 901
harsh/ordinary/short, plus 100 spot-check charts on the final family-list
candidate). `main` is `git archive a57461c` (PR #58 merge). Both runs used one
process per checkout (`sys.path` insert), sandbox mode `auto`. Outputs compared
byte-for-byte (SVG bytes + alpha PNG bytes).

Result: **1400 drawn charts, 1400 on both sides; 0 draw-state flips; 0 SVG
mismatch; 0 PNG mismatch. Spot check: 100/100 byte-identical.** Latin output is
unchanged.

## What changed (code)

- `stem_runner.py` — harness bootstrap registers the assured font stack;
  family list `DejaVu Sans` (Latin fallback) → `Noto Sans Telugu` →
  `Noto Serif Telugu` → `Tiro Telugu`.
- `stem_runner.py` — `_stem_font_files` / `_stem_font_fingerprint` /
  `_inject_stem_fonts`; fingerprint folded into `compute_stem_cache_key`.
- `stem_runner.py` — multi-figure refusal (more than one populated figure).
- `stem_runner.py` — FT2Font coverage check over all visible `Text` objects
  (titles, axes labels, tick labels, legends); uncovered scripts refused.

## What stayed out of scope

- Printed-text-size guard / widening for `python-stem` (defect 3 — needs an
  owner refuse-vs-widen choice; follow-up slice).
- Telugu inside mathtext `$...$` (not supported; no promise made).
- `_FONT_BOOTSTRAP`-style sandbox containment changes (not touched).
