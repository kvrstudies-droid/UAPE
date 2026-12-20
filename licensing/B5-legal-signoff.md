# B5 — GEOS/shapely legal sign-off

Date: 2026-12-19
Evidence package: `licensing/B5-geos-lgpl-evidence.md` (6/6 verified)

## Status

**NOT AVAILABLE.** No legal counsel can be contacted from this environment.
Per Resolution Edition §7 hard stop ("if legal sign-off is unavailable, record
a blocked decision — never a guessed approval"):

**Decision recorded: BLOCKED — shapely remains `arena`.**

## Promotion condition (unchanged)

Promote shapely to `stable-plugin` (via `scripts/generate_renderer_registry.py`)
**only after** this file records an `APPROVED` human legal sign-off answering
the question in `licensing/B5-geos-lgpl-evidence.md`. If sign-off is
`REJECTED` or `UNAVAILABLE` beyond the freeze deadline, UAPE's official stance
on the shapely renderer is: supported and tested, but **arena-only** — the
LGPL-2.1 GEOS boundary is documented (`B5-geos-lgpl-evidence.md`,
`B5-geos-lgpl-conditions.md`, `licensing/notices/shapely-LICENSE_GEOS`) and
the GEOS shared objects are replaceable, but UAPE makes no LGPL linking claim
beyond the recorded subprocess-only facts.

## To record a sign-off

Replace the Status section with:

    Status: APPROVED (or REJECTED)
    Signed by: <name/role>
    Date: <date>
    Scope: <what was reviewed; any conditions>

…then run the registry generator with shapely promoted and pass the full
release gate.
