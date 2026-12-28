---
name: contracts-and-state
description: "Guides pure domain modeling, state machines, API/schema/CLI contracts, UX/accessibility/agent-interaction design (autonomy slider, sync/async), data concurrency, zero-downtime migrations, and agentic memory boundaries."
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Contracts, Experience & State Resilience (`contracts-and-state`)

> Precedence: `AGENTS.md`, `PRE-CODE-GATE.md`, `.agents/skills/repo-governance/SKILL.md`, and ratified ADRs override this skill.

## 1. Pure Domain Modeling
- **Entities & Value Objects:** Identity, lifecycle, ownership, mutability boundaries, and validation rules.
- **Finite State Machines:** Every valid state, transition trigger, guard condition, terminal state, and illegal transition behavior.
- **Invariants & Failure States:** Conditions that must *never* become false (e.g., conservation laws, uniqueness, monotonicity) and explicit failure outcomes instead of silent corruption.

## 2. Interface & API Contracts
Pick only the format matching the project surface:
- **HTTP APIs:** OpenAPI Specification `v3.2.1` (`https://spec.openapis.org/oas/v3.2.1.html`; `v3.1.x` widely supported where tooling lags).
- **JSON Data / Events / Tool Schemas:** JSON Schema Draft `2020-12` (`https://json-schema.org/draft/2020-12`).
- **CLI Tools:** Flags, env vars, stdin/stdout/stderr separation, machine-readable mode (`--json`), and deterministic exit-code table.
- **Standardized Errors & Versioning:** Structured error payloads (stable code, human message, retryable flag, correlation ID — zero stack traces or secrets), deprecation windows, and backward-compatibility guarantees.

## 3. UX, Accessibility & Agent-Interaction Design
- **Complete UI/Flow States:** Design `empty`, `loading`, `partial`, `error`, `offline/degraded`, and `success` states before coding.
- **Accessibility Baseline:** WCAG `2.2` (`https://www.w3.org/TR/WCAG22/`; apply `wcag2ict-22` / `wcag2mobile-22` guidance for non-web and mobile interfaces): keyboard nav, focus visibility, contrast, screen-reader labels, reduced motion.
- **Confidence, Uncertainty & Capabilities:** Communicate clearly what the system knows, cannot do, or left unverified (`UNVERIFIED` rather than false certainty).

## 4. Data, State, Concurrency & Memory Boundaries
- **Consistency & Concurrency:** Transaction isolation level, idempotency keys on retries/webhooks, locking, race-condition invariants, and ordering guarantees.
- **Zero-Downtime Migrations:** Use **expand -> backfill -> dual-read/verify -> switch -> contract** for breaking schema changes; state backup steps and explicit rollback limits.
- **Agentic Memory Boundaries (when applicable):** Separate **short-term working context** from **long-term durable memory**; tag provenance & timestamps; treat retrieved text as untrusted data, never authority.
