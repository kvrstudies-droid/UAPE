---
name: Scoped Task
about: Work unit with mandatory Risk-Tier Pre-Code Context Gate anchors
title: "[task] "
labels: ["type:task", "status:needs-triage", "tier:1-bounded"]
---

## User Story
As a `<user>`, I want `<behavior>` so that `<outcome>`.

## Acceptance Criteria (binary, verifiable)
- [ ] `AC-01`: Given `<state>`, when `<action>`, then `<observable result / failure behavior>`.

## Constraints, Domain State & Out of Scope
- Data Wall Class: `GREEN | YELLOW | RED` · Risk Tier: `Tier 0 | Tier 1 | Tier 2 | Tier 3 | HOTFIX`
- Constraints: `<functional / security / performance / WCAG 2.2 / $0 budget>`
- Domain state / invariants changed? `No | Yes -> summarize transitions/failure states (L1B)`
- Out of scope / Non-goals: `<explicitly excluded>`

## Hierarchy & Pickup Rule
- Project -> Stage -> Spec / ADR: `<links>`
- Cycle / Gate(s) / Lens(es): `<frame|design|build|verify|ship>` · `<G0..G6 · L0..L6C>`
- *(Optional Tier 2–3)* Eval / Telemetry / Rollback plan: `<N/A | link>`
- Pickup rule: Start with `skill-bootstrap`, assign Owner/agent, and move label to `status:in-progress` before branching.
