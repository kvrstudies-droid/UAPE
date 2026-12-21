---
name: ship-pipeline
description: Chains specialist roles sequentially from tracked Issue through Pre-Code Context Gate, TDD build, QA verification, security/license audit, independent review, and PR handoff. User-invoked via /ship-pipeline.
license: MIT
metadata:
  owner: project-owner
  version: "1.1.0"
  invocation: user-invoked
  upstream: "none"
---

# `/ship-pipeline` — Chained Multi-Agent Delivery Pipeline

> Replaces deprecated `.agents/workflows/*.md` in Antigravity. Default `$0` mode: **Sequential Single-Context** (one role per phase; update `HANDOFF.md` between phases to protect free-tier quotas). Never skip the Pre-Code Context Gate or the human Owner merge gate.

## Stages & Handoff Artifacts
1. **Frame & Design (`product-architect`)** — Run `grill-me` → write User Story, Given/When/Then criteria, constraints (incl. Data Wall class), and `SCOPE.md`/ADR draft. **Human Gate:** Owner confirms scope.
2. **Pre-Code Context Gate (`doc-grounder`)** — Run `doc-grounding` → complete `docs/pre-code-gate-template.md` (`PASS` or `BLOCKED`). **Hard stop if `BLOCKED`.**
3. **Build (`builder`)** — Follow `executing-plans` (single-context) + `tdd` (red→green vertical slice) on an isolated feature branch; commit with Conventional Commits 1.0.0 + real-only `Co-authored-by:`. Run `sync_stacks.py --write` if adding a stack, `sync_agents.py --write` if editing `.agents/roles/*.md`.
4. **Verify (`qa-verifier`)** — Run full test suite, lint, typecheck, `scripts/sync_stacks.py --check`, `scripts/sync_agents.py --check`, `scripts/validate_skills.py`, and negative tests; use `systematic-debugging` on failures and `verification-before-completion` before `READY`.
5. **Security & License Audit (`security-license-auditor`)** — Run MIT `gitleaks git --config .gitleaks.toml --redact -v .`, `osv-scanner scan source -r .`, license scan, Data Wall check, and Actions audit (mandatory Tier 2/3; fast secret scan Tier 1).
6. **Independent Review (`reviewer` — FRESH session or different provider/model!)** — Two-axis Spec + Standards review plus Universal Alignment Signals (`UA`/`FA`/`DC`).
7. **PR & Owner Merge Gate (`coordinator`)** — Open PR with `.github/pull_request_template.md`, AI attribution, report gate word, and closing disclosure. **Human Owner merges to `main`.** *(In `A3` disposable sandboxes: do NOT merge until completely finished with the session!)*
