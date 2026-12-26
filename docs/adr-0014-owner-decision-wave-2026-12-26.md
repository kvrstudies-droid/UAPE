# ADR-0014: Owner decision wave — 2026-12-26

- **Status: ACCEPTED** (owner decision, 2026-12-26; implemented and CI-verified on
  branch `owner/decision-wave-2026-12-26`, merged to main).
- Supersedes no ADR; records the pending owner decisions surfaced by issues
  #36–#39, #48, #50 and the #53 review follow-ups in one place, per the
  documentation-and-adrs discipline: one dated record, alternatives named,
  consequences stated.

## 1. Context

PR #68 (issue #53) left a set of items explicitly parked for owner decisions:
which license governs distribution (#36), how the pip-audit advisories are
handled (#37), whether book builds stamp /BleedBox (#38), whether the
`.agents-proposed/` governance scaffold is adopted (#39), what happens about
the fletcher fence's unbounded layout search (#50), and how the verification
gaps of the 2026-12-23 fletcher pass are dispositioned (#48). The #53 cleanup
items (hard-coded `/tmp/fl` paths, the weak licence check) and the parked
`_match_dict` hex-tail hardening round also awaited a decision. The owner
authorized a decision wave with direct commits to main.

## 2. Decisions

### D1 — License: Apache-2.0 (#36)

**Decision:** distribute UAPE under Apache-2.0. `LICENSE` at the repository
root; declared in `pyproject.toml` as `license = {file = "LICENSE"}` so wheel
and sdist metadata carry it.

**Alternatives considered:**
- *Proprietary / all-rights-reserved*: rejected — the repository already
  publishes its admission evidence, audits and verification records, and a
  private-only grant would make every future share a renegotiation.
- *MIT*: rejected — shorter, but its implicit patent posture is weaker for a
  codebase that ships computational backends (GEOS, OR-Tools/SCIP, shapely).
- *Defer*: rejected — distribution is blocked without a license, and the
  third-party obligations (OFL fonts, LGPL GEOS, EPL COIN-OR) already demand a
  stated grant to build on.

**Consequences:** explicit patent grant matches the existing
`licensing/` audit discipline; the INV-002 release gate keeps shipping the
third-party notices unchanged; `tests/test_license.py` pins the canonical
text, the packaging declaration and the required notices (replacing the weak
two-words-absent check flagged in #53). Third-party obligations are unchanged.

### D2 — Advisories: pillow accepted in writing, pytest upgraded (#37)

**Decision:**
- **pillow CVE-2026-137940** (GHSA-rr9w-vmjp-9cg9): risk ACCEPTED in writing.
  No fixed release exists (13.0.0 is latest), the vector is `ImageMath`
  divide/modulo with `INT32_MIN`, no `ImageMath` use exists in this
  repository's code or tests, and the dependency arrives transitively via
  matplotlib/rdkit. Re-check at the next pillow release; re-triage if any
  dependency grows an ImageMath path.
- **pytest CVE-2025-71176** (GHSA-6w46-j5rx-g56g): floor moved to
  `pytest>=9.0.3,<10.0.0` (the fix release). pytest-asyncio 1.x declares
  `pytest>=8.4` with no upper cap (PyPI, checked 2026-12-26); the CI
  studio-smoke asyncio suite is the compatibility proof.

**Consequences:** dev/test hosts stop exposing the predictable
`/tmp/pytest-of-{user}` risk; pip-audit's pillow finding remains until upstream
ships a fix (recorded here so the acceptance is auditable).

### D3 — Book builds do NOT stamp /BleedBox (#38, Option A)

**Decision:** Studio-only stamping stands. `compile_typst_pdf` keeps calling
`insert_bleedbox`; the book pipeline (`typst_renderer.py`,
`batch_orchestrator.py`) does not. The docstring now names the scope and the
reason instead of the over-broad "every compiled PDF" claim.

**Alternatives considered:** *stamp book output too* — rejected: book output
is digital-distribution PDF/A-2u, stamping would shift byte-level baselines
and require reopening the veraPDF controls (ADR-0012) with no printer or
customer needing print boxes there.

**Consequences:** none on behavior; the #34 wording is corrected; if a print
customer appears, reopen as a scoped change with baseline/veraPDF work
budgeted.

### D4 — Governance scaffold: adopt the small part (#39, Option B)

**Decision:** adopt exactly three files from `.agents-proposed/` —
`SECURITY.md`, `CHANGELOG.md` and `PRE-CODE-GATE.md` — at the repository
root; the rest of the scaffold stays as reference. The issue's "its own
reviewed PR" isolation is preserved by committing the adoption as its own
atomic commit; `AGENTS.md` and the `repo-governance` skill are untouched.

**Alternatives considered:** *keep as reference only* — rejected, it leaves
the shipping gaps (no security policy, no changelog, no pre-code gate) open;
*adopt fully* — rejected, the full AGENTS.uape-delta process outweighs a solo
owner's needs.

**Consequences:** vulnerability reporting has a documented private path; the
changelog convention exists before the first distribution; the pre-code gate
is checkable. Remaining scaffold files stay in `.agents-proposed/` (not
active).

### D5 — Fence layout: stated 90 s wall-clock budget, refusal rule (#50)

**Decision:** the layered router's ordering search gets a stated wall-clock
budget of **90 seconds** (`SEARCH_TIME_BUDGET_S`, overridable via
`UAPE_FENCE_SEARCH_TIME_BUDGET_S` for tests/CI). The readability rule is
**refuse**: after the budget expires the figure is refused with a message
naming the bound — never silently slow, never a warn-and-draw-anyway. The
order-count budget (SEARCH_BUDGET/SEARCH_WORK) stays; it bounds how often the
search tries, the wall clock bounds what one try costs (a K(10,12) measured
351.8 s with no limit). 90 s ≈ 3.5x the 60-node/120-edge reproduce case
(~25.6 s) with headroom over the slowest accepted K(8,8) (~71 s).

**Alternatives considered:** *accept unbounded* — rejected (the issue's own
acceptance asks for a stated bound); *warn and draw* — rejected, a figure that
takes minutes to lay out is also one a reader cannot parse; *shorter budget*
— rejected, it would refuse K(8,8) which is accepted today.

**Consequences:** worst-case figure layout time is bounded and covered by
tests (`test_layered_router_refuses_at_its_stated_time_budget`, the
surfacing-through-router-choice test, and the pinned 90 s default);
`FenceLayoutBudgetExceeded` subclasses `FigureLayoutError` so the degrade
ladder and QA diagnostics handle refusals unchanged. Optimality of crossings
remains a non-claim (unchanged from the issue).

### D6 — Verification gaps disposition (#48)

**Decision:** the five unchecked verification items are dispositioned as
follows: PDF/A validation of the fence-bearing book output is covered
continuously by CI's strict veraPDF gate (ADR-0012 controls) and needs no
separate pass; **print output**, **Telugu label review by a native reader**,
**exhaustive upstream setting combinations** and **older Typst versions / HTML
export** remain OPEN verification work, recorded as such — they need either a
physical print run, a native reader, or upstream releases this repository does
not control. The issue stays open as the tracker for exactly those four.

**Consequences:** no false "verified" claim is introduced; the CI-covered item
is named so the remaining four are honestly scoped.

### D7 — #53 dispositions: cleanups done, design limits accepted

**Decision:**
- **Done:** the `/tmp/fl` verification scripts now take `FL_ROOT` (and
  `UAPE_REPO_ROOT` for `build.py`) with the old paths as defaults — no path is
  hard-coded; the licence check is replaced by the positive content-pinned
  `tests/test_license.py` (D1); the parked `_match_dict` hex-tail hardening is
  implemented with tests; the small-text floor, QA traceability and BleedBox
  edge cases were already closed by PR #68.
- **Accepted as documented design limits (product calls, not defects):** the
  layered router draws an edge over boxes when no bend clears (visible but
  crossing labels), and connectors carry no arrowheads so direction is
  conveyed by left-to-right layer order. Both are visible, deterministic and
  audited; changing them is a layout-design decision deferred until a reader
  or customer case demands it. The dense-graph time bound (D5) bounds their
  cost.

**Consequences:** #53's remaining checkboxes are dispositioned; the two
accepted limits are recorded here so they are decisions, not oversights.

## 3. Non-claims

- Apache-2.0 is a licensing decision, not legal advice; third-party license
  obligations (OFL, LGPL-2.1, EPL, BSD, PSF) continue to govern their
  components and ship via `licensing/`.
- The 90 s budget bounds layout search only; figure compile time (Typst) and
  the rest of the pipeline keep their existing resource policies.
- D7's accepted limits are product calls recorded for audit; they can be
  revisited by a future ADR superseding this one.

## 4. Rollback

Each decision is independently revertable: D1 by reverting the LICENSE/
pyproject/test commit; D3 by reverting the docstring commit; D4 by deleting
the three adopted files; D5/D7-code by reverting the router/parse commits; D2
by restoring the pytest floor. The ADR itself stays (history is not rewritten).
