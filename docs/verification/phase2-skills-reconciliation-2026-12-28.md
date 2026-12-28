# Phase 2: Portable Skills Reconciliation (2026-12-28)

**Authority:** `AGENTS.md`, `docs/adr-0014-owner-decision-wave-2026-12-26.md` (D4), `docs/superpowers/plans/2026-12-27-uape-implementation-roadmap.md` (§3 Phase 2).

## 1. Inventory & Disposition Summary

| Source | Count | Disposition |
|---|---:|---|
| `.agents/skills/repo-governance/` | 1 | **Retained authoritative & untouched** (ADR-0014 D4) |
| `skills/{color-engine,content-wrapping-contract,font-assurance,layout-composition}/` | 4 | **Retained in place** as legacy domain playbooks (`AGENTS.md`) |
| `.agents-proposed/.agents/skills/*` | 17 | **Gap-analyzed below** — 3 first-party MIT skills selectively adopted; 14 left as reference |

## 2. Gap Analysis of `.agents-proposed/.agents/skills/*`

| Proposed Skill | Origin / License | Disposition | Rationale |
|---|---|---|---|
| `doc-grounding` | First-party MIT | **ADOPTED** → `.agents/skills/doc-grounding/` | Fills uncovered pre-code official-docs + license verification workflow for Phases 3–5 |
| `ops-and-release` | First-party MIT | **ADOPTED** → `.agents/skills/ops-and-release/` | Fills uncovered SLSA v1.2, reproducible build, health-probe, and rollback runbook guidance for Phase 5 |
| `contracts-and-state` | First-party MIT | **ADOPTED** → `.agents/skills/contracts-and-state/` | Fills uncovered OpenAPI/JSON Schema/CLI/WCAG 2.2/migration contract guidance |
| `repo-governance` | First-party MIT | **Not adopted (already live)** | Live `.agents/skills/repo-governance/` v4.0 is authoritative |
| `systematic-debugging` | `obra/superpowers` MIT | **Not adopted (covered)** | Provided by active superpowers plugin |
| `verification-before-completion` | `obra/superpowers` MIT | **Not adopted (covered)** | Provided by active superpowers plugin |
| `executing-plans` | `obra/superpowers` MIT | **Not adopted (covered)** | Provided by active superpowers plugin |
| `tdd`, `code-review`, `grill-me`, `handoff`, `wait-what` | `mattpocock/skills` MIT | **Not adopted (covered/deferred)** | Covered by `repo-governance` + superpowers (`test-driven-development`, `requesting-code-review`, `/grill-me`) |
| `skill-bootstrap`, `execution-physics`, `architecture-economics`, `evals-and-improvement`, `ship-pipeline` | First-party MIT | **Not adopted (reference-only)** | Heavyweight multi-role/6-gate scaffold rejected for solo-owner adoption in ADR-0014 D4 |

## 3. Verification Evidence

- Validator: `python3 scripts/validate_skills.py` (`validate_skills: OK`, exit `0`).
- Negative-control suite: `tests/test_skills_governance.py` covers live repo validation plus fail-closed controls for invalid skill names, missing provenance entries, broken relative markdown links, and secret-token patterns.
- `AGENTS.md` and `.agents/skills/repo-governance/` remain unchanged.
