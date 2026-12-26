## Pre-Code Context Gate — `SCAFFOLD-001` (Tier 2: Governance, Skills, Agents & CI Templates)

- **Gate status:** `PASS` (bounded to `.agents-proposed/` staging folder; zero live repo files modified)
- **Hierarchy:** Project `UAPE / Reusable Starter` → Stage `Governance Scaffold` → Spec `Owner Revised Prompt + Deep Audit (2026-12-21)` → Task `SCAFFOLD-001`
- **Cycle (exactly one):** `build` (staging v2 draft for Owner review/grilling)
- **Role / Model / Mode:** `coordinator` + `doc-grounder` + `builder` · session default · `sequential`

### 1. Official Documentation Consulted (`2026-12-21`)
| Library / Standard / Tool | Exact Version / Ref | Official Source URL / Local Doc | Verified Contract | Accessed |
|---|---|---|---|---|
| Agent Skills Specification | current (LF Projects) | `https://agentskills.io/specification` | `name` 1–64 lowercase/digits/hyphens matching dir; `description` 1–1024; `<500` lines recommended | `2026-12-21` |
| Claude Code Memory | v2.1.277+ | `https://code.claude.com/docs/en/memory` | Native `AGENTS.md` read only when no `CLAUDE.md`/`CLAUDE.local.md`; `@AGENTS.md` import; `<200` lines target | `2026-12-21` |
| OpenAI Codex `AGENTS.md` | current | `https://developers.openai.com/codex/agent-configuration/agents-md` | Root→CWD 1 file/dir; `project_doc_max_bytes` = 32 KiB default | `2026-12-21` |
| GitHub Copilot Custom Agents | current | `https://docs.github.com/en/copilot/reference/custom-agents-configuration` | `.github/agents/*.agent.md`; valid tools `execute`, `read`, `edit`, `search`, `agent`, `web`, `todo`; 30k char max | `2026-12-21` |
| Google Antigravity Custom Subagents | current | `https://antigravity.google/docs/subagents/` | `.agents/agents/<name>.md`; tools `read_file`, `edit_file`, `write_file`, `run_command`, `send_message`; `/swarm` free, `/boost`/`/teamwork` paid | `2026-12-21` |
| Antigravity Rules & Skills | builtin | `/opt/antigravity/builtin/skills/agy-customizations/docs/{rules,skills}.md` | Per-file 24,000 B cap; 20,000 tok aggregate rules budget; `.agents/workflows/` deprecated (`migrate-workflows`) | `2026-12-21` |
| GitHub Rulesets & Security | current | `https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets`, `https://docs.github.com/en/code-security/getting-started/github-security-features` | Public Free: rulesets, secret scanning/push protection, CodeQL, dependency review, attestations; Private Free: Dependabot, dep graph, SBOM, `SECURITY.md` | `2026-12-21` |
| Dependabot v2 Schema | current | `https://github.com/SchemaStore/schemastore/blob/master/src/schemas/json/dependabot-2.0.json` | Confirmed valid values incl. `docker`, `docker-compose`, `pre-commit`, `pip`, `uv`, `npm`, `bun` (`bun.lock` only), `gomod`, `cargo` | `2026-12-21` |
| Arena.ai Agent Mode | `2026-11-18` | `https://help.arena.ai/articles/5432423882-how-to-use-agent-mode`, `https://arena.ai/blog/coding-in-agent-mode` | Disposable sandbox, GitHub OAuth PRs, anonymous/swappable models, push locked after PR merge/close, `/download-workspace` rescue | `2026-12-21` |
| Conventional Commits | `1.0.0` | `https://www.conventionalcommits.org/en/v1.0.0/` | `<type>[scope][!]: <desc>`, footer tokens (`Co-authored-by:`, `BREAKING CHANGE:`) | `2026-12-21` |
| `gitleaks` CLI | `v8.30.1` | `https://github.com/gitleaks/gitleaks/blob/v8.30.1/README.md` | MIT license; official command `gitleaks git --config .gitleaks.toml --redact -v .` (`--redact` default 100%); SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` | `2026-12-21` |
| `osv-scanner` CLI | `v2.8.0` | `https://github.com/google/osv-scanner/blob/v2.8.0/cmd/osv-scanner/internal/cmd/run.go` | Apache-2.0; exit codes `0`=clean, `1`=`ErrVulnerabilitiesFound`, `127`=generic, `128`=`ErrNoPackagesFound`, `129`=`ErrAPIFailed`, `130`=invalid config; SHA-256 `8ef2f8645e489d8801cfa658c6e7baca2a51e8972170a09e80bedd4ccb768494` | `2026-12-21` |
| `pip-licenses` | current | `https://github.com/raimon49/pip-licenses/blob/master/README.md` | Verified `--fail-on`, `--partial-match`, `--allow-only`, `--format=markdown`, `--output-file` | `2026-12-21` |

- *Not found in docs (flagged openly):* Z.ai `chat.z.ai` / `ZCode` exact free-tier quotas & privacy policy; OpenCode exact instruction precedence order; GitHub Copilot Free monthly numeric request cap; `arXiv:2602.11988v3` PDF table deltas (abstract only verified).

### 2. User Story & Acceptance Criteria
- **Story:** As a zero-budget project owner using free AI harnesses and cloud sandboxes, I want a complete, provider-neutral, deeply audited `.agents-proposed/` governance, multi-agent, and skills scaffold so that I can grill and approve it before changing any live repository file.
- **Criteria:**
  - Given `.agents-proposed/` is created, when inspecting `git status` and `git diff main`, then zero existing files in `kvrstudies-droid/UAPE` are modified.
  - Given `sync_stacks.py --check`, `sync_agents.py --check`, and `validate_skills.py` are run, then all exit `0`, AND negative controls (drift, orphan, floating SHA, shell-injection, ruleset mismatch, broken link, missing provenance, invalid tool name) all exit `1`.
  - Given external MIT skills or GitHub Actions are referenced, then every commit SHA is a real 40-char SHA resolved via `gh api` (`2026-12-21`) and MIT license texts are bundled verbatim.

### 3. Constraints & Data Wall Class
- Data Wall Class: `GREEN` (public OSS scaffold; zero secrets/private data)
- Functional: Works across Tool Archetypes `A1`–`A5` without vendor lock-in.
- Non-functional: Root `AGENTS.md` ≤150 lines / ≤8 KiB; `AGENTS-MICRO.md` ≤25 lines; every `SKILL.md` <500 lines.
- Security/Privacy: Zero secrets, least-privilege CI (`contents: read`), SHA-pinned Actions, `RUNNER_TEMP` isolated downloads, MIT `gitleaks` CLI, Apache-2.0 `osv-scanner`.
- Budget: `$0/month` free tiers and open-source tools only.
- Platform: Linux/macOS/Windows portable paths; Python 3 stdlib scripts (zero external deps).

### 4. License Horizon Check
| Source / Artifact | Version / Full SHA | SPDX License | Obligations | Compatible? | Distribution Trigger |
|---|---|---|---|---|---|
| `obra/superpowers` | `v7.1.0` (`522986dabe61efd8bee711a6ffe30df679cf6195`) | `MIT` | Retain notice (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Redistributing skill files |
| `mattpocock/skills` | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | `MIT` | Retain notice (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Redistributing skill files |
| `multica-ai/andrej-karpathy-skills` | `2c606141936f1eeef17fa3043a72095b4765b9c2` | **NONE (HTTP 404 on root `LICENSE`)** | Do NOT copy verbatim | N/A (clean-room only) | Avoided by rewriting principles in own words |
| `gitleaks/gitleaks` CLI | `v8.30.1` | `MIT` | Downloaded at CI runtime into `$RUNNER_TEMP` | Yes | None |
| `google/osv-scanner` CLI | `v2.8.0` | `Apache-2.0` | Downloaded at CI runtime into `$RUNNER_TEMP` | Yes | None |
| `actions/checkout` | `11d5960a326750d5838078e36cf38b85af677262` (`v4`) | `MIT` | Referenced by CI only | Yes | None |
| `actions/setup-python` | `a26af69be951a213d495a4c3e4e4022e16d87065` (`v5`) | `MIT` | Referenced by CI only | Yes | None |
| `actions/dependency-review-action` | `2031cfc080254a8a887f58cffee85186f0e49e48` (`v4`) | `MIT` | Referenced by CI only | Yes | None |

### 5. Stack & Version Record
- Repo base: `kvrstudies-droid/UAPE` (`main` at `cf24b02`), branch `feat/agents-proposed-scaffold`
- Validator/generator runtime: Python 3 (stdlib only; tested on Python 3.12 in VM; PyYAML not installed in VM)
- CI template target: GitHub Actions `ubuntu-latest`, Python `3.12`, `gitleaks` `v8.30.1`, `osv-scanner` `v2.8.0`
- Note: `UAPE`'s own CI uses Python `3.11` (preserved when migrating `UAPE`)

### 6. Active Spec / Sprint / Task ID & Open Questions Requiring Human Decision
- Active Task: `SCAFFOLD-001` (cycle: `build`)
- Owner to grill `.agents-proposed/` before promoting any file to live `UAPE` or a new starter repo.
- Confirm public vs private repo visibility and `tdd` vs `test-driven-development` preference.
