---
name: Scoped Task
about: Work unit with mandatory Pre-Code Context Gate anchors
title: "[task] "
labels: ["type:task", "status:needs-triage", "tier:1-bounded"]
---

## User Story
As a `<user>`, I want `<behavior>` so that `<outcome>`.

## Acceptance Criteria (verifiable)
- [ ] Given `<state>`, when `<action>`, then `<observable result / failure behavior>`.

## Constraints & Out of Scope
- Constraints: `<functional / security / platform / $0 budget>`
- Out of scope: `<explicitly excluded>`

## Hierarchy & Pickup Rule
- Project -> Stage -> Spec / ADR: `<links>`
- Cycle (exactly one): `frame | design | build | verify | ship`
- Pickup rule: Assign Owner/agent and move label to `status:in-progress` before branching.
