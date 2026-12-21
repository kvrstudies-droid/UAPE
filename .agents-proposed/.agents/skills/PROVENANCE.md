# Skills & External Artifact Provenance (`PROVENANCE.md`)

**Verified via `gh api`:** `2026-12-21` · **Re-verify:** `2027-03-21`

| Local Skill / Artifact | Upstream Repository | Full Pinned Commit SHA / Version | SPDX License | Root `LICENSE` Verified? | Local Modifications |
|---|---|---|---|---|---|
| `doc-grounding` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native |
| `ship-pipeline` | First-party | n/a (`v1.1.0`) | MIT (repo) | n/a | Native (archetype-neutral; replaces deprecated Antigravity `.agents/workflows/`) |
| `repo-governance` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Compact pointer; `UAPE`'s live `.agents/skills/repo-governance/` stays authoritative |
| `systematic-debugging` | `obra/superpowers` (`skills/systematic-debugging/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Verbatim upstream |
| `verification-before-completion` | `obra/superpowers` (`skills/verification-before-completion/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Verbatim upstream |
| `executing-plans` | `obra/superpowers` (`skills/executing-plans/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Rewritten as self-contained single-context `$0` edition; updated to `gitleaks git`, `sync_stacks.py`, `sync_agents.py`, `.agents/roles/reviewer.md` |
| `grill-me` (+ `grilling-reference.md`) | `mattpocock/skills` (`skills/productivity/{grill-me,grilling}/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Bundled `grilling-reference.md` directly so zero dangling skill call remains |
| `tdd` (+ `tests.md`, `mocking.md`) | `mattpocock/skills` (`skills/engineering/tdd/*`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Replaced unvendored `codebase-design` skill call with plain guidance |
| `code-review` | `mattpocock/skills` (`skills/engineering/code-review/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Sequential single-context `$0` default (fixed Step 4 contradiction); removed `/setup-matt-pocock-skills`; added Universal Alignment Signals (`UA`/`FA`/`DC`) |
| `handoff` | `mattpocock/skills` (`skills/productivity/handoff/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Defaults to repo `HANDOFF.md` instead of ephemeral `$TMPDIR`; archetype-neutral `A3` & Data Wall wording |
| `wait-what` | `mattpocock/skills` (`skills/productivity/wait-what/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Verbatim upstream |
| *Karpathy 4 principles (clean-room in `AGENTS.md`)* | `multica-ai/andrej-karpathy-skills` | `2c606141936f1eeef17fa3043a72095b4765b9c2` | **HTTP 404 — no root `LICENSE` file** | **NO** | **Not vendored / not copied verbatim**; rewritten clean-room in `AGENTS.md` (~10 lines) |

## First-Party Scripts & Universal Guides
- `scripts/sync_agents.py` — stdlib single-source generator (`.agents/roles/*.md` → `.github/agents/*.agent.md` + `.agents/agents/*.md`)
- `scripts/sync_stacks.py` — stdlib fail-closed stack detector & Dependabot v2 generator (ecosystem names verified vs GitHub Docs & `SchemaStore/schemastore` `dependabot-2.0.json`, `2026-12-21`)
- `scripts/validate_skills.py` — stdlib high-temperature validator (skills, agents, links, provenance, workflow security, ruleset parity, secrets, freshness stamps)
- `AGENTS-MICRO.md`, `ADOPTION-LEVELS.md`, `PROVIDER-APPENDIX.md` — first-party portability layer

## Pinned CI Dependencies (`.github/workflows/ci.yml`)
- `actions/checkout` (`v4`) → `11d5960a326750d5838078e36cf38b85af677262` (`2026-07-16`)
- `actions/setup-python` (`v5`) → `a26af69be951a213d495a4c3e4e4022e16d87065` (`2025-04-24`)
- `actions/dependency-review-action` (`v4`) → `2031cfc080254a8a887f58cffee85186f0e49e48` (`2026-03-03`)
- `gitleaks/gitleaks` CLI `v8.30.1` (`2026-03-21`, MIT) → `gitleaks_8.30.1_linux_x64.tar.gz` SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`; official README command `gitleaks git --config .gitleaks.toml --redact -v .`
- `google/osv-scanner` CLI `v2.8.0` (`2026-12-17`, Apache-2.0) → `osv-scanner_linux_amd64` SHA-256 `8ef2f8645e489d8801cfa658c6e7baca2a51e8972170a09e80bedd4ccb768494`; exit codes verified in `cmd/osv-scanner/internal/cmd/run.go` (`0`=clean, `1`=vulns, `127`=generic error, `128`=`ErrNoPackagesFound`, `129`=`ErrAPIFailed`, `130`=invalid config)
