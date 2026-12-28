# Active Agent Skills Provenance (`.agents/skills/PROVENANCE.md`)

**Last verified:** `2026-12-28` · **Authority:** `AGENTS.md`, `docs/adr-0014-owner-decision-wave-2026-12-26.md` (D4)

## Active Skills (`.agents/skills/`)

| Skill | Origin | Version | SPDX License | Purpose |
|---|---|---|---|---|
| `repo-governance` | Repository-native (`UAPE`) | `4.0` | MIT | Authoritative risk-calibrated engineering workflow, report gates, and scope rules |
| `doc-grounding` | First-party (`UAPE`, adapted from `.agents-proposed`) | `1.0.0` | MIT | Official-doc verification before coding or changing CI/packaging configs |
| `ops-and-release` | First-party (`UAPE`, adapted from `.agents-proposed`) | `1.0.0` | MIT | Observability, resilience, reproducible builds, SLSA v1.2 targets, rollback runbooks |
| `contracts-and-state` | First-party (`UAPE`, adapted from `.agents-proposed`) | `1.0.0` | MIT | Domain modeling, JSON Schema Draft 2020-12 / OpenAPI / CLI contracts, WCAG 2.2, concurrency |

## Legacy Domain Playbooks (`skills/`)

Kept in place per `AGENTS.md` (not auto-discovered as agent skills):
- `skills/content-wrapping-contract/SKILL.md`
- `skills/font-assurance/SKILL.md`
- `skills/layout-composition/SKILL.md`
- `skills/color-engine/SKILL.md`

## Reference Scaffold (`.agents-proposed/`)

Remains reference-only per ADR-0014 D4 (`docs/verification/phase2-skills-reconciliation-2026-12-28.md` records the full 17-skill gap analysis and disposition).
