---
name: evals-and-improvement
description: "Guides deterministic testing, component and holistic AI evaluation sets, safe experimentation (shadow/canary/A-B), and closed-loop continuous learning without premature fine-tuning."
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Validation, Evaluations & Improvement Loops (`evals-and-improvement`)

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and `verification-before-completion` override this skill. Never present a single passing sample as proof of reliability for non-deterministic behavior.

## 1. Deterministic Verification Pyramid (`L5A`)
Map every binary `AC-XX` criterion from `G1` to executable positive and negative checks:
- **Unit & Domain Invariants:** Fast, isolated checks covering finite state machines, edge values, error paths, and pure logic.
- **Contract & Schema Tests:** Validate payloads, CLI flags/exit codes, OpenAPI/JSON Schema compliance, and backward compatibility.
- **Integration & Migration Tests:** Real storage/IPC boundaries, idempotency under retries, concurrency contention, and forward + rollback migration paths.
- **Property / Fuzz / Performance Tests (when warranted):** Randomized boundary inputs, regression seeds, latency/memory/bundle budgets against `G2` targets.
- **End-to-End & Accessibility:** Critical user journeys including degraded/error states and WCAG `2.2` spot checks.

## 2. AI & Agentic Evaluation Strategy (`L5B` — When Non-Deterministic)
Integrate evals into the lifecycle *before* shipping:
- **Curated Evaluation Sets:** Build versioned datasets covering happy paths, boundary cases, adversarial/prompt-injection inputs, unexpected formats, and known past regressions. Never leak eval answers into prompts/training.
- **Component Evals:**
  - *Tools:* Correct tool choice, valid arguments, refusal on unauthorized actions, error recovery.
  - *Planning:* Dependency ordering, scope adherence, loop/budget termination.
  - *Memory / Retrieval:* Recall precision, staleness rejection, provenance preservation, zero cross-tenant bleed.
  - *Learning / Adaptation:* Measurable gain over frozen baseline with zero regression on safety controls.
- **Holistic Evals:** End-to-end task completion, **consistency** across repeated runs, **coherence**, **hallucination/citation grounding**, unexpected-input handling, and cost/latency per task.
- **Go/No-Go Thresholds:** Define pass rates, variance bounds, and hard-fail safety gates upfront; record verbatim receipts (dataset version + commit SHA + model/runtime profile + pass/fail breakdown).

## 3. Safe Experimentation & Rollout Signals
When production exposure warrants staged learning (never fault-inject in production without explicit Owner approval + containment + rollback):
- **Shadow Mode:** Replay mirrored traffic alongside baseline; compare outputs/latency/cost with zero user impact.
- **Canary Rollout:** Route small slice first; gate expansion on error-rate, latency, safety, and feedback thresholds.
- **A/B & Bandits:** Use only with clear hypothesis, sample-size/stopping rule, guardrail metrics, and privacy compliance.

## 4. Closed-Loop Continuous Improvement (`L6C`)
Turn every real failure into durable capability:
1. **Capture Signal:** Incidents, user feedback, support issues, eval regressions, and `reviewer` `BLOCKING`/`UA`/`FA`/`DC` findings.
2. **Root Cause (Human-in-the-Loop for Tier 2–3):** Reproduce minimally; separate prompt/context gaps, tool/API defects, missing invariants, retrieval staleness, and distribution shifts.
3. **Prioritize & Refine:** Fix smallest lever first — deterministic code/validation → clearer contracts/docs → prompt/tool refinement → ADR update.
4. **Lock Regression Eval:** Add the failing case permanently to the test/eval suite *before* closing the issue.
5. **Learning Ladder (Prefer Cheaper, Reversible First):**
   - *First:* Nonparametric improvements (curated exemplars, `GLOSSARY.md`, runbooks, structured repo notes).
   - *Second:* Prompt/tool/routing optimization verified on held-out eval set.
   - *Last (only with measured gap + Owner approval + data/license clearance):* Offline parametric learning (supervised fine-tuning, preference optimization, or verifiable-reward training) — version dataset hashes, eval deltas, and rollback checkpoints.
