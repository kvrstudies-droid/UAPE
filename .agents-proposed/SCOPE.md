# Project Scope (`SCOPE.md`)

> Update this file at the start of every stage/milestone. If a requested feature is not listed as **In Scope** or conflicts with **Out of Scope**, pause and confirm with the Owner before building.

## Mission
- Deliver a universal, vendor-neutral, 0-to-shipment AI engineering governance & skills scaffold staged safely inside `.agents-proposed/`.

## Current Stage
- Stage: `v3 — 6 Sequential Gates, 11 Canonical Tool-Isolated Roles, 16 Lenses, 17 Skills`
- Active Spec: [`docs/specs/2026-12-23-universal-0-to-shipment-design.md`](docs/specs/2026-12-23-universal-0-to-shipment-design.md)
- Active Plan: [`docs/plans/2026-12-23-universal-0-to-shipment-plan.md`](docs/plans/2026-12-23-universal-0-to-shipment-plan.md)

## In Scope
- Universal vendor-neutral methodology (`AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `SANDBOX-PLAYBOOK.md`, `ADOPTION-LEVELS.md`, `PROVIDER-APPENDIX.md`).
- 11 canonical roles → 11+11 generated dual-harness adapters, 17 skills (incl. mandatory `skill-bootstrap`), 5 opt-in Tier 2–3 templates (`docs/templates/`), stdlib validators + negative-control tests.

## Explicitly Out of Scope
- Modifying any live file in `kvrstudies-droid/UAPE` outside `.agents-proposed/`.
- Embedding vendor/model/engine names in core methodology files.
- Requiring Tier 0–1 PRs to fill opt-in Tier 2–3 templates.

## Anti-Goals (Failure even if it technically works)
- Violating the `$0` zero-budget constraint without explicit Owner approval.
- Merging code without passing required Risk-Tier gates and verification checks.
- Shipping unexplained black-box complexity the Owner cannot operate or roll back.
