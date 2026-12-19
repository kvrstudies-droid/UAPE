# Baseline hash reconciliation — complete deduplicated path/hash/result table

Source: `evidence/adr-0010/logs/prechange-hashes.txt` (15 rows as committed; historical
log not modified). Comparison run: 2026-12-18 in this workspace (sha256sum per path).
Rule: missing **untracked** showcase files are **unavailable evidence — not matched**;
they are not regenerated (brief items 4 and 8).

## Table (15 rows → 14 unique paths; row 11 is an exact duplicate of row 10)

| # | Path | Recorded sha256 (first 12…) | Result |
|---|---|---|---|
| 1 | `tests/baselines/lcc_calibration/blob_br.png` | `b2618ce4ed8a…` | **MATCHED** (file present, hash equal) |
| 2 | `tests/baselines/lcc_calibration/blob_tl.png` | `c629fe8219b1…` | **MATCHED** |
| 3 | `tests/baselines/lcc_calibration/calibration.json` | `6312ca1f5ceb…` | **MATCHED** |
| 4 | `tests/baselines/lcc_calibration/framed.png` | `d489e95d2625…` | **MATCHED** |
| 5 | `tests/baselines/lcc_calibration/uniform.png` | `28a6dc2612bf…` | **MATCHED** |
| 6 | `tests/baselines/lcc_probe_v1.json` | `c1bc82cc66d0…` | **MATCHED** |
| 7 | `tests/baselines/lcc_probe_v1.png` | `f6d48b5000ec…` | **MATCHED** |
| 8 | `tests/baselines/lcc_probe_v1.typ` | `9c73b3bc99db…` | **MATCHED** |
| 9 | `tests/baselines/vcc_probe.pdf` | `da932392a579…` | **MATCHED** |
| 10 | `showcase/november_2026_showcase.PDF` (untracked, uppercase) | `3f1878045e88…` | **MISSING — UNAVAILABLE EVIDENCE** (not matched; not regenerated) |
| 11 | `showcase/november_2026_showcase.PDF` — **duplicate row** (identical path and hash to row 10) | `3f1878045e88…` | duplicate of row 10; same disposition |
| 12 | `showcase/november_2026_showcase.zip` (untracked) | `a7b13a8d9a56…` | **MISSING — UNAVAILABLE EVIDENCE** (not matched; not regenerated) |
| 13 | `showcase/november_2026_showcase.md` (tracked) | `02ed1a5ae7b2…` | **MATCHED** |
| 14 | `master.typ` | `548f90c2f955…` | **MATCHED** |
| 15 | `pyproject.toml` | `c4243989703f…` | **MATCHED** |

**Totals:** 15 rows · 14 unique paths · **12 MATCHED** · **2 unique paths MISSING /
unavailable** (3 rows) · 0 hash mismatches among present files.

## Duplicate/ambiguous row resolution (exact path list)

- Rows 10 and 11 are the same path `showcase/november_2026_showcase.PDF` with the same
  recorded hash `3f1878045e880e1643aa07bb57c155f014a8b6863d2d09014d6471a5ff902086`
  (double-recorded during the original prechange capture). Deduplicated to one unique
  missing path.
- Observation (recorded, not a substitution): the missing uppercase `.PDF`'s recorded hash
  equals the **tracked** `showcase/download/november_2026_showcase.pdf`
  (`3f1878045e88…`, verified this session). The uppercase file itself remains
  **unavailable**; equality of recorded hashes does not restore the path.
- `showcase/november_2026_showcase.zip` remains unavailable. Both untracked artifacts were
  lost with the sandbox reset; they are not part of the git tree and will not be
  regenerated or silently replaced.

## Tracked showcase identities (separate record, current session)

| Tracked path | sha256 (2026-12-18) |
|---|---|
| `showcase/download/november_2026_showcase.pdf` | `3f1878045e880e1643aa07bb57c155f014a8b6863d2d09014d6471a5ff902086` |
| `showcase/november_2026_showcase.md` | `02ed1a5ae7b2faf96569fe8ff80295fe082e7ccbceb3e1e1668e94ed9932308b` |

Path-specific staging stays in force: runbook-named uppercase paths
`showcase/november_2026_showcase.{PDF,zip}` **and** tracked lowercase
`showcase/download/november_2026_showcase.pdf` are protected explicitly (case-sensitive
paths; hashes are not used as path exclusions).

## Showcase rebuild claim

**No showcase rebuild is claimed.** The builder recipe and its inputs have not been
restored as a validated pipeline; per brief item 8 a rebuild claim requires the actual
builder recipe. None is made.

## Supersession note

`gate-0-report.md` §5 states "14 entries" and "all 11 entries whose files exist match".
Correct counts are the ones in this table (15 rows / 14 unique / 12 matched / 2 unique
missing). The report file is left unrewritten; this table is the authoritative
reconciliation.
