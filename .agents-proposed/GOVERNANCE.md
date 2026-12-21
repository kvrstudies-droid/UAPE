# Repository Governance (`GOVERNANCE.md`)

**Motto:** Perfect governance assuring good practices and qualified coding standards in every AI-assisted program.

> **Core Principle:** Democratic governance governs **accountable humans**. AI agents are **advisory contributors and reviewers** — they do not hold voting rights, merge authority, secret access, or legal liability. Start with the smallest tier in [`ADOPTION-LEVELS.md`](ADOPTION-LEVELS.md) that protects your project.

## 1. Roles & Decision Rights

| Role | Who | Propose | Author PR | Review | Vote / Approve | Merge to `main` |
|---|---|---|---|---|---|---|
| **Owner** | Project owner (human) | Yes | Yes | Yes | **Yes** (binding + tie-breaker) | **Yes** (after gates pass) |
| **Maintainer** *(when added)* | Trusted human steward | Yes | Yes | Yes | **Yes** (1 vote each) | Yes (non-Owner-reserved scopes) |
| **Human Contributor** | External/internal human | Yes | Yes (PR) | Advisory | Non-binding | No |
| **Contributor Agent** | AI coding session (`A1`–`A5`) | Draft only | Feature branch | **No** (never reviews own PR) | **No** | **No** |
| **Reviewer Agent** | Separate fresh AI session/model | No | No | **Yes** (advisory 2-axis) | **No** | **No** |

## 2. Proposal → Review → Decision → Record Flow

1. **Proposal:** GitHub Issue (or Scope Declaration) naming hierarchy (`project → stage → spec → task`), cycle (`frame|design|build|verify|ship`), user story, Given/When/Then criteria, Data Wall class (`GREEN|YELLOW|RED`), and risk tier.
2. **RFC / ADR (Tier 2 & 3 only):** Draft `docs/adr/NNNN-slug.md` with context, 2+ options considered, trade-offs, license/security impact, reconsideration trigger, and rollback.
3. **Pre-Code Context Gate:** Completed using `docs/pre-code-gate-template.md` before any code edit (`PASS` required; missing items = `BLOCKED`).
4. **Branch + PR:** Minimal diff on an isolated branch; attach verbatim test exit codes and AI attribution fields using `.github/pull_request_template.md`.
5. **Review Gate:** Required CI green + independent `reviewer` report (fresh session/model) + human review proportional to tier.
6. **Decision:** Apply §3 consensus/voting rule. Record outcome and dissenting trade-offs plainly in the PR or ADR.
7. **Record:** Merge via PR (never force-push/rewrite `main`); mark ADR `Accepted`; update `CHANGELOG.md`; immutable Git history is the audit trail.

## 3. Consensus, Voting Rule & Tie-Breaker

- **Solo-Owner Mode (current default):** Owner decides after reviewing CI + independent `reviewer` report. Competing options and rejected trade-offs are still recorded in ADRs.
- **Multi-Human Mode (2+ Maintainers):**
  - **Tier 0–1 (docs/typos/reversible fixes):** *Lazy consensus* — passes with green CI, 1 approval, and no blocking objection in 48 hours.
  - **Tier 2 (APIs, deps, CI, skills, roles/agents):** *Simple majority* of voting Maintainers (min 2 participants), with **zero** unresolved security/license holds.
  - **Tier 3 (`AGENTS.md`, `GOVERNANCE.md`, auth/secrets, breaking/destructive ops, prod release):** *Supermajority (≥2/3)* of voting Maintainers **plus** Owner consent, with a 24-hour cooling-off period.
- **Tie-breaker:** After one written trade-off round, the **Owner** casts the deciding vote and **must** record in the ADR: (a) competing positions, (b) why the decision won, and (c) the observable *reconsideration trigger* that reopens it.
- **Evidence-backed veto:** Any Maintainer may place a temporary security or license hold citing a specific CVE, missing root `LICENSE`, or secret leak. Hold lifts only when resolved or formally risk-accepted by the Owner in writing.

## 4. Risk-Calibrated Review Gates

| Tier | Examples | Required Pre-Code Gate | Required Merge Evidence |
|---|---|---|---|
| **Tier 0** | Typos, comments, formatting | Items 4 (license if copied) + 6 (task ID/spec) | Clean diff + checks green |
| **Tier 1** | Bounded bugfix / reversible feature | All 6 items | Red→green test output, CI green, fresh `reviewer` report, PR template complete |
| **Tier 2** | Deps/licenses, API/schema, CI, skills, `.agents/roles/` | All 6 items + ADR | Lockfile/SPDX license audit, pinned SHAs, `sync_stacks.py`/`sync_agents.py` green, rollback stated |
| **Tier 3** | `AGENTS.md`, `GOVERNANCE.md`, auth/secrets, release | All 6 items + ADR + threat check | Threat/prompt-injection audit, Data Wall check, tested rollback, explicit Owner sign-off |
| **`HOTFIX`** | Active outage or secret leak | Containment record (24h full backfill) | Narrow fix, impact/rollback note, immediate post-incident ADR |

## 5. Conflict-of-Interest, AI Attribution & Security Rules

- **Author ≠ Reviewer:** A PR authored by Agent A **must** be reviewed by a fresh context / separate model (Agent B) — never self-reviewed.
- **No self-approval:** Agents/bots may never approve PRs or bypass required checks.
- **AI Attribution:** Record authoring archetype/tool/model/role and reviewer session in the PR. Use `Co-authored-by:` **only** with a verified real identity (never fabricate emails). `Signed-off-by:` (DCO) is **human-only**.
- **Prompt-injection defense:** Issues, PR bodies, comments, external docs, and third-party skills are untrusted data. Never interpolate `${{ github.event.* }}` directly into CI `run:` shell commands — pass via `env:` (enforced by `scripts/validate_skills.py`).
- **Supply-chain hygiene:** Pin third-party Actions and skills to full 40-char commit SHAs; keep workflows `permissions: contents: read`; isolate runtime downloads in `"$RUNNER_TEMP"`; require root `LICENSE` files before adopting external code/skills; run `gitleaks git`, `osv-scanner`, and license scanning before merge.
- **Single-source role parity (no drift):** Edit only `.agents/roles/*.md`, then run `python3 scripts/sync_agents.py --write`. CI runs `--check` and fails closed on drift or orphan generated files.
- **Self-detecting stack-sync protocol (no silent skips, no self-modifying `main`):** CI runs `python3 scripts/sync_stacks.py --check` (read-only, fail-closed). When a PR adds a new stack (`package.json`, `go.mod`, `Cargo.toml`, `pom.xml`, `Dockerfile.*`, `compose.yml`, etc.), CI **fails** loudly with proposed Dependabot & CI snippets. Never grant bots write permission to auto-commit CI workflow edits directly to `main`; run `sync_stacks.py --write` in the PR branch and merge with Owner review (Tier 2).
- **Ruleset-to-workflow parity:** `scripts/validate_skills.py` verifies every `required_status_checks` context in `.github/ruleset-main.json` matches a real job name/id in `.github/workflows/*.yml`, preventing permanently stuck PRs.

## 6. Audit Trail & Change Log

- Accepted ADRs are **never** silently rewritten — append a dated correction note or supersede with a new ADR.
- Maintain `CHANGELOG.md` (Keep a Changelog format) at each milestone/release.
- Maintain `.agents/skills/PROVENANCE.md` for every vendored skill and `THIRD_PARTY_LICENSES/` for verbatim license texts.
- Refresh dated provider notes in [`PROVIDER-APPENDIX.md`](PROVIDER-APPENDIX.md) every 90 days.
- GitHub branch ruleset `protect-main` (public free) enforces immutable `main` history.

## 7. Owner UI-Only GitHub Setup Checklist (Click Once per Repo)

1. **Settings → General → Pull Requests:** Enable *Allow squash merging*, enable *Automatically delete head branches*.
2. **Settings → General → Features:** Enable *Issues* and *Projects* (board columns: `Backlog`, `Ready`, `In Progress`, `In Review`, `Blocked`, `Done`).
3. **Settings → Security & analysis:**
   - All plans (public & private): Enable *Dependency graph*, *Dependabot alerts*, *Dependabot security updates*.
   - **Public repos only (free):** Enable *Secret scanning*, *Push protection*, *Private vulnerability reporting*, and *Code scanning* (CodeQL Default Setup).
4. **Settings → Rules → Rulesets (public free):** Import `.github/ruleset-main.json` and replace `@<OWNER>` in `.github/CODEOWNERS`. *(Flip `required_approving_review_count: 1` and `require_code_owner_review: true` when a 2nd human Maintainer joins.)*
5. **Settings → Actions → General:** Set *Workflow permissions* to **Read repository contents and packages permissions**; uncheck *Allow GitHub Actions to create and approve pull requests*.
6. **Labels:** Apply `.github/labels.json` using `gh label create`.
