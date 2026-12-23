---
name: ship-pipeline
description: Chains the 6 sequential gates, 11 tool-isolated roles, and 16 engineering lenses from session bootstrap through framing, evidence-based architecture, contracts, TDD build, verification/evals/security/review, and Day-2 shipment.
license: MIT
metadata:
  owner: project-owner
  version: "2.0.0"
  invocation: user-invoked
  upstream: "none"
---

# `/ship-pipeline` — Universal 6-Gate 0-to-Shipment Pipeline

> Replaces deprecated legacy workflow files. Default runtime mode: sequential single-context (`Profile-A`/`Profile-B`); scale ceremony to the task's **Risk Tier** (`GOVERNANCE.md` §4) and repository **Adoption Level** (`ADOPTION-LEVELS.md`: L0 collapses to 3 checkpoints; L1 standard; L2 full 6 gates). Never skip `skill-bootstrap`, required Pre-Code Context Gate items, or the human Owner merge gate.

## Gate Flow (`G0` → `G6`, 11 Canonical Roles, 16 Lenses)
- **`G0` Entry (`coordinator` · `L0`):** Invoke `skill-bootstrap` **before any response** + `execution-physics` (select `Profile-A`–`D`, lock 4-tier prefix ordering, append State Deltas, compact at threshold, escalate to Owner after `>3` bounces without new evidence). Confirm hierarchy (`project -> stage -> spec -> task`), single cycle (`frame|design|build|verify|ship`), Data Wall class (`GREEN|YELLOW|RED`), and Risk Tier (`Tier 0–3|HOTFIX`).
- **`G1` Frame & Domain (`product-domain-framer` · `L1A`, `L1B` — cycle `frame`):** Run `grill-me` + `contracts-and-state` §1 → User Story, Non-Goals, binary `AC-XX` criteria, and pure domain model/state machines *before* picking tools. **Owner confirms scope.**
- **`G2` Evidence & Architecture (`design`):**
  - `doc-grounder` (`L2A`): Run `doc-grounding` → pin exact versions, official docs, breaking changes, SPDX + root `LICENSE` (flag `[UNVERIFIED_OFFLINE]` if web unavailable).
  - `principal-architect` (`L2B`): Run `architecture-economics` → 4 axes (`Adoptability`, `Suitability`, `Sustainability`, `Scalability`), pairing rationale, rejected alternatives, compute/memory/cost budget, and ADR draft.
  - `stack-skeptic` (`L2C`, strictly read-only): Stress-test N+1/memory/lock-in/license traps + STRIDE/MAESTRO/OWASP `2026` threats → `APPROVED` or `VETOED` (Owner-only written `RISK_ACCEPTED` override; never on `RED` secrets or illegal licenses).
- **`G3` Contracts & Data (`contract-data-engineer` · `L3A`, `L3B` — cycle `design`):** Run `contracts-and-state` §§2–4 → API/schema/CLI/error contracts, UI/WCAG `2.2`/autonomy-slider UX, storage/concurrency/idempotency, expand-contract migrations, and agentic memory boundaries.
- **`G4` Build (`core-builder` · `L4` — cycle `build`):** Confirm required `G1`–`G3` items read `PASS` (or `RISK_ACCEPTED`). Follow `executing-plans` + `tdd` (`RED -> GREEN` vertical slice) on an isolated feature branch; Conventional Commits 1.0.0 + real-only `Co-authored-by:`. Run `sync_stacks.py --write` / `sync_agents.py --write` when adding stacks or editing `.agents/roles/*.md`.
- **`G5` Verify, Secure & Review (`verify`):**
  - `qa-evaluator` (`L5A`, `L5B`): Run `evals-and-improvement`, `systematic-debugging` on failures, and `verification-before-completion` before `READY` (unit/integration/contract/perf tests + multi-sample AI evals when non-deterministic).
  - `security-license-auditor` (`L5C`, read-only + scanners): Run `gitleaks`, `osv-scanner`, license scan, CI least-privilege audit, Data Wall & MAESTRO/OWASP `2026` checks (`0 CRIT/HIGH` or Owner `RISK_ACCEPTED`).
  - `reviewer` (`L5D`, **fresh session / separate model**): Run `code-review` (two axes + `UA`/`FA`/`DC` + Tier 2–3 ADR/contract/ops drift check).
- **`G6` Ship, Observe & Learn (`ship`):**
  - `sre-release-captain` (`L6A`, `L6B`): Run `ops-and-release` → structured logs, probes, OTel `1.46.0` (GenAI *Development* pinned), resilience, reproducible build, SHA-pinned CI, SLSA `v1.2` target, `.env.example`, tested rollback runbook, `CHANGELOG.md`, Shipment Manifest.
  - `coordinator` (`L6C`): Open PR using `.github/pull_request_template.md`, update `HANDOFF.md`, route incidents/feedback/defects into regression evals. **Human Owner merges to `main`.** *(In `A3` disposable sandboxes, do not merge until finished!)*
