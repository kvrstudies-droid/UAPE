## Pre-Code Context Gate — `<TASK-ID>` (Tier `<0|1|2|3|HOTFIX>`)

- **Gate status:** `PASS` | `BLOCKED` | `RISK_ACCEPTED (Owner written)` *(required items for this Risk Tier must pass before `G4`)*
- **Risk-calibrated depth:** See `GOVERNANCE.md` §4.1 (Tier 0 = task ID + license if copying · Tier 1 = lean inline, no template spam · Tier 2–3 = full `G1`–`G3` · `HOTFIX` = containment + 24h backfill)
- **Active Gate / Lens / Role / Runtime Profile:** `<G0..G6>` · `<L0..L6C>` · `<canonical-role>` · `<Profile-A..D / A1..A5>`

### 1. Official Documentation Consulted (`L2A` · `doc-grounder`)
| Library / Tool / Standard | Exact Version | Official Source URL / Local Type | Verified APIs / Params / Deprecations | Accessed |
|---|---|---|---|---|
| `<name>` | `<x.y.z>` | `<url>` | `<symbol(param: type) -> ret; raises X>` | `YYYY-MM-DD` |
- *Not found / `[UNVERIFIED_OFFLINE]` (blocks `G2` sign-off until verified):* `none` | `<list>`

### 2. User Story, Acceptance Criteria & Domain Model (`L1A`/`L1B` · `product-domain-framer`)
- **Story (`L1A`):** As a `<user>`, I want `<behavior>` so that `<outcome>`.
- **Binary Acceptance Criteria (`AC-XX`):**
  - `AC-01`: Given `<starting state>`, when `<action>`, then `<observable result / failure behavior>`.
- **Non-Goals / Anti-Goals & Edge Cases:** `<list>`
- **Domain Model & State Machines (`L1B`):** `N/A (Tier 0 / unchanged state)` | `<entities, finite state transitions, invariants, failure states>`

### 3. Constraints & Data Wall Class
- Data Wall Class: `GREEN` (public) | `YELLOW` (internal draft) | `RED` (forbidden from external AI)
- Functional: `<…>` · Non-functional: `<…>` · Security/Privacy: `<…>`
- Performance: `<… or N/A>` · Platform/Runtime: `<…>` · Accessibility (WCAG `2.2`): `<… or N/A>` · Integration: `<… or N/A>`

### 4. License Horizon Check (`L2A`)
| Source / Dependency | Version / Full SHA | SPDX License | Root `LICENSE` Present? | Obligations | Compatible? | Distribution Trigger |
|---|---|---|---|---|---|---|
| `<pkg / snippet>` | `<ver/sha>` | `<SPDX>` | `Yes / No` | `<attribution/copyleft/patent>` | `Yes / No` | `<static/dynamic/none>` |
- *Non-trivial AI-generated logic flagged for human license review:* `No | Yes (<files>)`

### 5. Stack, 4-Axis Economics, Pairing & Compute Budget (`L2B` · `principal-architect`)
- Language/Runtime: `<…>` · Framework: `<…>` · DB/Storage: `<… or N/A>` · Build/CI/Deploy: `<…>`
- Lockfile compatibility verified: `Yes | No` · New stack/manifest? `No | Yes -> sync_stacks.py --write + ci.yml` · Role edited? `No | Yes -> sync_agents.py --write`
- **4-Axis Matrix, Pairing Rationale & Compute/Memory/Cost Budget:** `N/A (Tier 0–1 existing stack)` | `<summary or link to ADR / docs/templates/stack-matrix-template.md>`

### 6. Pre-Code Skeptic & Threat Sign-Off (`L2C` · `stack-skeptic`)
- **Status:** `N/A (Tier 0–1)` | `APPROVED` | `VETOED` | `RISK_ACCEPTED` *(Owner written rationale + trigger; never on `RED` secrets or illegal licenses)*
- **Summary / Threat Check (STRIDE / MAESTRO / OWASP `2026`):** `N/A` | `<link to docs/templates/risk-signoff-template.yaml>`

### 7. Active Spec / Hierarchy & Open Owner Decisions
- **Hierarchy:** Project `<name>` → Stage `<stage>` → Spec `<link>` → Task `#<id>` · Cycle: `frame | design | build | verify | ship`
- **Open questions requiring Owner decision:** `none` | `<question + concrete options + recommendation>`
