UNVERIFIED

## Summary
<!-- Plain-English summary: what changed, why, and a minimal example/visual if useful. -->

## Linked Scope & Hierarchy
- Issue: Closes `#<id>`
- Hierarchy: Project `<name>` -> Stage `<stage>` -> Spec `<link>` -> Task `#<id>` · Cycle: `<frame|design|build|verify|ship>`
- Gate(s) / Lens(es): `<e.g., G1–G6 · L4, L5A>` · Risk Tier: `Tier 0 | Tier 1 | Tier 2 | Tier 3 | HOTFIX`

## Pre-Code Context Gate Evidence
- [ ] Official docs & exact versions cited (no unresolved `[UNVERIFIED_OFFLINE]` for `G2`)
- [ ] User story + binary `AC-XX` acceptance criteria met (`L1B` domain state checked if state changed)
- [ ] Constraints & Data Wall class (`GREEN|YELLOW|RED`) checked and satisfied
- [ ] License horizon checked for new deps / potentially derived code (SPDX + root `LICENSE`)
- [ ] *(Tier 2–3 only; `N/A` for Tier 0–1)* 4-axis stack/pairing/budget ADR + `stack-skeptic` (`APPROVED` | Owner `RISK_ACCEPTED` link: `<url or N/A>`)
- [ ] *(Tier 2–3 only; `N/A` for Tier 0–1)* Eval set / OTel telemetry / rollback manifest checked
- [ ] Stack, agent parity, validator tests & neutrality verified (`test_validators.py`, `sync_stacks.py --check`, `sync_agents.py --check`, `validate_skills.py`)

## Verification Evidence (verbatim commands & exit codes)
```text
<command> -> exit 0
```

## AI Attribution & Separation of Duties
- **Authoring archetype / profile / tool / model / role:** `<none | A1..A5 / Profile-A..D + tool + model + role>`
- **Independent reviewer session (fresh context / different model):** `<tool + model + verdict link>`
- **Universal Alignment Signals check:** `UA: none | FA: none | DC: none`
- **Human Owner review / `RISK_ACCEPTED` override:** `<Yes - Tier / reason / link or N/A>`
- *Note: `Co-authored-by:` uses real verified identities only. `Signed-off-by:` (DCO) is human-only.*

## Rollback Plan
- Reversible? `Yes (revert PR)` | `No - describe rollback/migration`
- Governance / security impact: `none` | `<describe>`

Skipped / not checked: <items or none> · Residual risk: <items or none>
