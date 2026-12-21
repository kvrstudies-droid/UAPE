UNVERIFIED

## Summary
<!-- Plain-English summary: what changed, why, and a minimal example/visual if useful. -->

## Linked Scope & Hierarchy
- Issue: Closes `#<id>`
- Hierarchy: Project `<name>` -> Stage `<stage>` -> Spec `<link>` -> Task `#<id>` · Cycle: `<build|verify|ship>`
- Risk Tier: `Tier 0 | Tier 1 | Tier 2 | Tier 3 | HOTFIX`

## Pre-Code Context Gate Evidence
- [ ] Official docs & exact versions cited (`<link to gate record>`)
- [ ] User story + verifiable Given/When/Then acceptance criteria met
- [ ] Constraints & Data Wall class (`GREEN|YELLOW|RED`) checked and satisfied
- [ ] License horizon checked for new deps / potentially derived code (SPDX + root `LICENSE`)
- [ ] Stack & agent parity verified (`sync_stacks.py --check`, `sync_agents.py --check`, `validate_skills.py`)

## Verification Evidence (verbatim commands & exit codes)
```text
<command> -> exit 0
```

## AI Attribution & Separation of Duties
- **Authoring archetype / tool / model / role:** `<none | A1..A5 + tool + model + role>`
- **Independent reviewer session (fresh context / different model):** `<tool + model + verdict link>`
- **Universal Alignment Signals check:** `UA: none | FA: none | DC: none`
- **Human Owner review required:** `<Yes - Tier / reason>`
- *Note: `Co-authored-by:` uses real verified identities only. `Signed-off-by:` (DCO) is human-only.*

## Rollback Plan
- Reversible? `Yes (revert PR)` | `No - describe rollback/migration`
- Governance / security impact: `none` | `<describe>`

Skipped / not checked: <items or none> · Residual risk: <items or none>
