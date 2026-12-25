# Sustainability record — core renderers (2026-12-25)

**Scope:** the three core-channel entries in `renderer-registry.json` —
`fletcher-diagram`, `vega-lite-bar`, `python-stem`.
**Status:** `recorded` (docs-only slice; no code changes; no re-verification of
tests). **Recorded under `.agents-proposed`** governance.

## Why this record exists

Testing for the three core renderers is complete and evidenced (see below), but
no sustainability statement — dependency posture, maintenance health, risks, and
what is *not* verified — existed anywhere in the repo before this slice. A grep
for `sustain` across `docs/`, `evidence/`, `contracts/`, `admission/`, `tests/`,
`scripts/`, `src/` turned up only `.agents-proposed/` methodology templates (which
define sustainability as one of the four stack-matrix adoption axes) and zero
filled-in records. This file is that record.

**Not claimed:** no maintainers named, no uptime SLA, no business-continuity
assurance beyond what the registry and the evidence dirs show. The registry pins
and the pinned dependency licenses are the verifiable facts, and those are cited
as such.

## Summary

| Renderer | Channel | License | In-repo? | Execution mode | Platforms | Pin discipline |
|---|---|---|---|---|---|---|
| `fletcher-diagram` | core | MIT (UAPE) | Yes (in-repo declarative, `markdown_figures.py`) | declarative | linux-x86_64, macOS, Windows | no Python deps (stdlib) |
| `vega-lite-bar` | core | MIT (UAPE) | Yes (in-repo declarative, `markdown_figures.py`) | declarative | linux-x86_64, macOS, Windows | no Python deps (stdlib) |
| `python-stem` | core | PSF-2.0 (matplotlib) + MIT (UAPE) | Yes (in-repo) | sandboxed-subprocess | linux-x86_64, macOS, Windows | `matplotlib>=3.9.0,<4.0.0` (in-use 3.11.2); `typst>=0.15.2,<0.16.0` |

## fletcher-diagram

- **What it is:** UAPE's built-in `fletcher` fence — a declarative LR-DAG
  renderer (`markdown_figures.py`). Not the upstream Typst library.
- **Evidence (2026-12-23 round):** `docs/verification/fletcher-2026-12-23/`
  — upstream data (`upstream.json`: 31 PASS / 12 DIFF / 8 COMPILES_NO_REF of 51
  upstream tests), UAPE fence results (`uape.json`: 29 WORKS / 2 FAILS of 31
  cases), gallery probes (`gal.json`: 23/23 OK), behavior probes
  (`results.json`: 342 WORKS / 5 NO_EFFECT / 1 FAILS of 348), plus
  `fletcher-verification.pdf` and `fletcher-review-samples.{md,pdf}`.
- **Known limitations (registry):** LR DAGs only; no parallel edges; no cycles.
- **Risks:** none in the declarative path. The upstream Typst library facts in
  the README (`v0.6.0`, packages fletcher/cetz/oxifmt/tidy) are
  **unverified at recording time** — the README's data scripts hard-code a
  `/tmp/fl` clone that is not shipped, and no upstream repository
  (`Jollywatt/typst-fletcher`) resolved against the GitHub API on 2026-12-25.
  Treat the upstream half of that evidence as file-evidence, not re-verified.
- **Revisit trigger:** any upstream verification that re-runs the Fletcher
  round; any platform addition to `supported_platforms`.

## vega-lite-bar

- **What it is:** UAPE's built-in `vega-lite` fence — a declarative bar-chart
  renderer (`markdown_figures.py`).
- **Known limitations (registry):** bar mark subset only; nominal x +
  quantitative y.
- **Evidence (2026-12-23 round):** `docs/verification/vega-lite-2026-12-23/`
  — `README.md` + `before-after.png` (six charts before/after the fixes) +
  `tests/test_vega_lite_rendering.py` (25 tests). Before-after chart set is the
  before-fix baseline, not a byte-diff proof.
- **Risks:** none in the declarative path. No independent external dependency.
- **Revisit trigger:** any change to the bar-mark subset, mark set, or
  `before-after.png` baseline.

## python-stem

- **What it is:** in-repo sandboxed-subprocess renderer (`stem_runner.py`);
  matplotlib Agg (no display) + typst-py binding for the archival/PDF path.
- **Evidence:** `docs/verification/python-stem-2026-12-25/` (Latin identity
  1,400-chart byte-identity across main/branch, Telugu rendered with 0
  `LastResort` boxes, Tamil refusal, 100-chart spot check — 100/100
  byte-identical) and `docs/verification/python-stem-hardening-2026-12-25/`
  (64/64 PASS harness JSONL, including X-05 guard regression; focused suite
  `tests/test_python_stem_rendering.py`: 10 tests; `test_stage2_stem.py`).
- **Dependencies:** `matplotlib>=3.9.0,<4.0.0` (pinned in-use at 3.11.2,
  PSF-2.0); `typst>=0.15.2,<0.16.0` (binding, Apache-2.0); vendored OFL-1.1
  Telugu stack (Noto Sans/Serif Telugu, Tiro Telugu) + matplotlib-bundled
  DejaVu for figure Latin.
- **GitHub API (2026-12-25, public):** `matplotlib/matplotlib` — not archived,
  last push 2026-12-25, ~23.6k stars, 1,505 open issues; `typst/typst` — Apache-2.0,
  not archived, last push 2026-12-25, ~58k stars, 1,372 open issues. Both
  dependencies are active and mature; the pins
  (`matplotlib>=3.9.0,<4.0.0`, `typst>=0.15.2,<0.16.0`) are the guard at the
  next major bump — no pending breakage is *known*, but a major bump is the
  one external trigger worth revisiting.
- **Known limitations (registry):** matplotlib subset via AST deny-list;
  bwrap absence → strict mode fails closed (correct bounded behavior); frozen
  100k-data-point guard (`STEM_DATA_POINT_LIMIT`) — refuses rather than
  exhausts memory; the 50k-point/6x4 strict_bwrap case is a correct bounded refusal (E2E-07: 0 artifacts, 1 diagnostic), not a defect.
- **Risks:** the only external-failure surfaces are the pinned major bumps and
  bwrap/strict-mode availability on a given host; both are bounded and
  operator-visible (strict mode fails closed loudly).

## What is NOT recorded (honest gaps)

1. **No sustainability for the stable-plugin channel** (schemdraw-circuit,
   rdkit-depict, ortools) — that channel is admitted/promoted but has no
   recorded sustainability statement here; the same question should be answered
   in the stable-plugin round that follows this slice.
2. **Upstream Fletcher 0.6.0 facts** (clone, package set, behavior table) are
   file-evidence only — not re-verified against any upstream repository.
3. **No SLA / no uptime / no release-cadence SLO** — nothing in the repo
   defines one for the core renderers; this record does not invent one.

## Revisit triggers (any one reopens this record)

- A major bump of `matplotlib` (4.x), `typst` (0.16.x), or the OFL font stack.
- Any change to the `supported_platforms` of a core renderer.
- Any change to the AST deny-list or the `STEM_DATA_POINT_LIMIT` guard.
- Any platform addition to `supported_platforms`.
