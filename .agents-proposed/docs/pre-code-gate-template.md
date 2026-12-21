## Pre-Code Context Gate — `<TASK-ID>` (Tier `<0|1|2|3|HOTFIX>`)

- **Gate status:** `PASS` | `BLOCKED` *(if ANY required item is missing/incomplete, mark `BLOCKED` and do NOT write code)*
- **Risk-calibrated depth:** Tier 0 (typos/docs) = items 4 + 6 · Tier 1–3 = all 6 items · `HOTFIX` = containment + 24h backfill
- **Role / Model / Archetype / Mode:** `<role>` · `<model>` · `<A1..A5 + tool>` · `sequential | parallel`

### 1. Official Documentation Consulted
| Library / Tool | Exact Version | Official Source URL / Local Type | Verified APIs / Params / Errors | Accessed |
|---|---|---|---|---|
| `<name>` | `<x.y.z>` | `<url>` | `<symbol(param: type) -> ret; raises X>` | `YYYY-MM-DD` |
- *Not found in official docs (STOP & ask Owner):* `none` | `<list>`

### 2. User Story & Acceptance Criteria
- **Story:** As a `<user>`, I want `<behavior>` so that `<outcome>`.
- **Acceptance Criteria (verifiable):**
  - Given `<starting state>`, when `<action>`, then `<observable result / failure behavior>`.
- **Edge Cases:** `<list>`

### 3. Constraints & Data Wall Class
- Data Wall Class: `GREEN` (public) | `YELLOW` (internal draft) | `RED` (forbidden from external AI)
- Functional: `<…>` · Non-functional: `<…>` · Security/Privacy: `<…>`
- Performance: `<… or N/A>` · Platform/Runtime: `<…>` · Accessibility: `<… or N/A>` · Integration: `<… or N/A>`

### 4. License Horizon Check
| Source / Dependency | Version / Full SHA | SPDX License | Root `LICENSE` Present? | Obligations | Compatible? | Distribution Trigger |
|---|---|---|---|---|---|---|
| `<pkg / snippet>` | `<ver/sha>` | `<SPDX>` | `Yes / No` | `<attribution/copyleft/patent>` | `Yes / No` | `<static/dynamic/none>` |
- *Non-trivial AI-generated logic flagged for human license review:* `No | Yes (<files>)`

### 5. Stack & Version Record
- Language/Runtime: `<…>` · Framework: `<…>` · DB/Storage: `<… or N/A>`
- Build/Package Mgr: `<…>` · CI: `<GitHub Actions / …>` · Deploy Target: `<…>`
- Lockfile / dependency-graph compatibility verified: `Yes | No`
- New stack/manifest introduced? `No | Yes -> run python3 scripts/sync_stacks.py --write + update ci.yml in same PR`
- Canonical role edited? `No | Yes -> run python3 scripts/sync_agents.py --write in same PR`

### 6. Active Spec / Sprint / Task ID & Open Questions Requiring Human Decision
- **Hierarchy:** Project `<name>` → Stage `<stage>` → Spec `<spec-id/link>` → Task `<#issue>`
- **Cycle (exactly one):** `frame` | `design` | `build` | `verify` | `ship`
- **Open questions requiring Owner decision:** `none` | `<question + concrete options + recommendation>`
