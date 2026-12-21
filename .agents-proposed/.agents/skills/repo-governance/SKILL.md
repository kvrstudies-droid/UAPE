---
name: repo-governance
description: Summary governance skill for proposed starter kits. In kvrstudies-droid/UAPE, the existing live .agents/skills/repo-governance/SKILL.md remains authoritative until an Owner-approved PR promotes changes.
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Repository Governance (Proposed Alignment Pointer)

> **Inside `kvrstudies-droid/UAPE`:** Do not replace the existing `.agents/skills/repo-governance/SKILL.md` with this file — read the live skill and `AGENTS.uape-delta.md`.  
> **In a new repository:** Treat `GOVERNANCE.md` + `AGENTS.md` + `docs/pre-code-gate-template.md` as the complete governance ruleset.

## Core Non-Negotiables
1. Start every PR summary and final report with exactly one gate word (`READY`, `UNVERIFIED`, `BLOCKED`, or `HOTFIX`) followed by a blank line.
2. End every final report with `Skipped / not checked: <items or none> · Residual risk: <items or none>`.
3. Complete the Pre-Code Context Gate (`PASS`) before writing, editing, or suggesting code.
4. Never commit, push, or force-push directly to `main`; never expose secrets; never self-review or self-merge AI-authored PRs.
5. Respect human Owner sign-off for Tier 3 changes (`AGENTS.md`, `GOVERNANCE.md`, auth/secrets, breaking/destructive ops, prod releases).
