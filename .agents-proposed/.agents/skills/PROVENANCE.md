# Skills & External Artifact Provenance (`PROVENANCE.md`)

**Verified via `gh api`:** `2026-12-21` · **Standards verified:** `2026-12-23` · **Re-verify:** `2027-03-21`

| Local Skill / Artifact | Upstream Repository | Full Pinned Commit SHA / Version | SPDX License | Root `LICENSE` Verified? | Local Modifications |
|---|---|---|---|---|---|
| `skill-bootstrap` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native clean-room conversation-start skill-first gate |
| `execution-physics` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native vendor-neutral runtime profiles, 4-tier prefix, State Delta, compaction, anti-loop |
| `architecture-economics` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native 4-axis stack economics, pairing, budgets, skeptic veto, MAESTRO/OWASP `2026` |
| `contracts-and-state` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native domain modeling, contracts, UX/WCAG `2.2`/autonomy slider, state/migrations/memory |
| `evals-and-improvement` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native deterministic + AI eval strategy, safe rollout, closed-loop learning ladder |
| `ops-and-release` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native OTel `1.46.0` (GenAI *Development*), resilience, reproducible builds, SLSA `v1.2`, rollbacks |
| `doc-grounding` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Native (added `[UNVERIFIED_OFFLINE]` queue-back rule) |
| `ship-pipeline` | First-party | n/a (`v2.0.0`) | MIT (repo) | n/a | Native (6 gates, 11 roles, 16 lenses, vendor-neutral; replaces deprecated legacy workflows) |
| `repo-governance` | First-party | n/a (`v1.0.0`) | MIT (repo) | n/a | Compact pointer; `UAPE`'s live `.agents/skills/repo-governance/` stays authoritative |
| `systematic-debugging` | `obra/superpowers` (`skills/systematic-debugging/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Verbatim upstream |
| `verification-before-completion` | `obra/superpowers` (`skills/verification-before-completion/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Verbatim upstream |
| `executing-plans` | `obra/superpowers` (`skills/executing-plans/SKILL.md`) | `522986dabe61efd8bee711a6ffe30df679cf6195` (`v7.1.0`) | MIT (`THIRD_PARTY_LICENSES/obra-superpowers.MIT`) | Yes | Self-contained single-context `$0` edition; updated to `gitleaks git`, `sync_stacks.py`, `sync_agents.py`, `.agents/roles/reviewer.md` |
| `grill-me` (+ `grilling-reference.md`) | `mattpocock/skills` (`skills/productivity/{grill-me,grilling}/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Bundled `grilling-reference.md` directly so zero dangling skill call remains |
| `tdd` (+ `tests.md`, `mocking.md`) | `mattpocock/skills` (`skills/engineering/tdd/*`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Replaced unvendored `codebase-design` skill call with plain guidance |
| `code-review` | `mattpocock/skills` (`skills/engineering/code-review/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Sequential single-context `$0` default; Universal Alignment Signals (`UA`/`FA`/`DC`); Tier 2–3 ADR/contract/ops drift check |
| `handoff` | `mattpocock/skills` (`skills/productivity/handoff/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Defaults to repo `HANDOFF.md`; archetype-neutral `A3`, Data Wall, gate/lens/profile/checkpoint fields |
| `wait-what` | `mattpocock/skills` (`skills/productivity/wait-what/SKILL.md`) | `6634aff3416b6cd9cc6ac825ab68349096ff35eb` | MIT (`THIRD_PARTY_LICENSES/mattpocock-skills.MIT`) | Yes | Verbatim upstream |
| *Karpathy 4 principles (clean-room in `AGENTS.md`)* | `multica-ai/andrej-karpathy-skills` | `2c606141936f1eeef17fa3043a72095b4765b9c2` | **HTTP 404 — no root `LICENSE` file** | **NO** | **Not vendored / not copied verbatim**; rewritten clean-room in `AGENTS.md` |

## Verified External Standards (`2026-12-23`)
| Standard | Verified Version / Status | Official URL | Used By |
|---|---|---|---|
| OpenAPI Specification | `v3.2.1` latest (`v3.1.x` widely supported) | `https://spec.openapis.org/oas/v3.2.1.html` | `contracts-and-state` |
| JSON Schema | Draft `2020-12` | `https://json-schema.org/draft/2020-12` | `contracts-and-state` |
| WCAG 2.2 | W3C Recommendation (+ `wcag2ict-22`, `wcag2mobile-22`) | `https://www.w3.org/TR/WCAG22/` | `contracts-and-state`, `evals-and-improvement` |
| OpenTelemetry SemConv | `1.46.0` (GenAI repo separate, **Development status**) | `https://opentelemetry.io/docs/specs/semconv/` · `https://github.com/open-telemetry/semantic-conventions-genai` | `ops-and-release` |
| CSA MAESTRO | 7-layer agentic threat modeling framework | `https://labs.cloudsecurityalliance.org/maestro/` | `architecture-economics`, `security-license-auditor` |
| OWASP GenAI Security | Agentic Top 10 `2026` (`ASI01–ASI10`) · LLM Top 10 `2026` | `https://genai.owasp.org/top-10-for-agentic-applications-2026/` · `https://genai.owasp.org/top-10-for-llm-applications-2026/` | `architecture-economics`, `security-license-auditor` |
| SLSA Specification | `v1.2` (build provenance levels L0–L3) | `https://slsa.dev/spec/v1.2/` | `ops-and-release` |

## First-Party Scripts & Universal Guides
- `scripts/sync_agents.py` — stdlib single-source generator (`.agents/roles/*.md` → `.github/agents/*.agent.md` + `.agents/agents/*.md`, 11 roles)
- `scripts/sync_stacks.py` — stdlib fail-closed stack detector & Dependabot v2 generator (ecosystem names verified `2026-12-21`)
- `scripts/validate_skills.py` — stdlib high-temperature validator (17 skills, 11+11 agents, permission isolation, vendor-neutrality lint, links, provenance, workflow security, ruleset parity, secrets, freshness stamps)
- `scripts/test_validators.py` — zero-dependency stdlib `unittest` negative-control suite
- `AGENTS-MICRO.md`, `ADOPTION-LEVELS.md`, `PROVIDER-APPENDIX.md`, `docs/templates/*` — first-party portability & Tier 2–3 template layer

## Pinned CI Dependencies (`.github/workflows/ci.yml`)
- `actions/checkout` (`v4`) → `11d5960a326750d5838078e36cf38b85af677262` (`2026-07-16`)
- `actions/setup-python` (`v5`) → `a26af69be951a213d495a4c3e4e4022e16d87065` (`2025-04-24`)
- `actions/dependency-review-action` (`v4`) → `2031cfc080254a8a887f58cffee85186f0e49e48` (`2026-03-03`)
- `gitleaks/gitleaks` CLI `v8.30.1` (`2026-03-21`, MIT) → `gitleaks_8.30.1_linux_x64.tar.gz` SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`
- `google/osv-scanner` CLI `v2.8.0` (`2026-12-17`, Apache-2.0) → `osv-scanner_linux_amd64` SHA-256 `8ef2f8645e489d8801cfa658c6e7baca2a51e8972170a09e80bedd4ccb768494`
