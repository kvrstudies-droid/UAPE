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

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and ratified `G1`/`G2` decisions override this skill. Scale depth to Risk Tier (inline bullets for Tier 1; durable contract files for Tier 2–3).

## 1. Pure Domain Modeling (`L1B` — Zero Framework Assumptions)
Complete *before* choosing libraries or databases:
- **Ubiquitous Language:** Record canonical terms and confusing synonyms to avoid in `GLOSSARY.md`.
- **Entities & Value Objects:** Identity, lifecycle, ownership, mutability boundaries, and validation rules.
- **Finite State Machines:** Every valid state, transition trigger, guard condition, terminal state, and illegal transition behavior.
- **Invariants & Failure States:** Conditions that must *never* become false (e.g., conservation laws, uniqueness, monotonicity) and explicit failure outcomes instead of silent corruption.

## 2. Interface & API Contracts (`L3A` — Lock Before Build)
Pick only the format matching the project surface:
- **HTTP APIs:** OpenAPI Specification `v3.2.1` (`https://spec.openapis.org/oas/v3.2.1.html`; `v3.1.x` widely supported where tooling lags).
- **JSON Data / Events / Tool Schemas:** JSON Schema Draft `2020-12` (`https://json-schema.org/draft/2020-12`).
- **Typed RPC / Graph / Streaming:** Protobuf/gRPC or GraphQL SDL with explicit evolution rules.
- **CLI Tools:** Flags, env vars, stdin/stdout/stderr separation, machine-readable mode (`--json`), and deterministic exit-code table.
- **Standardized Errors & Versioning:** Structured error payloads (stable code, human message, retryable flag, correlation ID — zero stack traces or `RED` secrets), deprecation windows, and backward-compatibility guarantees.

## 3. UX, Accessibility & Agent-Interaction Design (`L3A`)
- **Complete UI/Flow States:** Design `empty`, `loading`, `partial`, `error`, `offline/degraded`, and `success` states before coding.
- **Accessibility Baseline:** WCAG `2.2` (`https://www.w3.org/TR/WCAG22/`; apply `wcag2ict-22` / `wcag2mobile-22` guidance for non-web and mobile interfaces): keyboard nav, focus visibility, contrast, screen-reader labels, reduced motion.
- **Agentic / AI Interaction Patterns (when applicable):**
  - **Autonomy Slider:** Match user trust and blast radius — `suggest` → `draft & confirm` → `bounded auto` → `human-only gate`.
  - **Sync vs Async UX:** Synchronous for quick, reversible local queries; asynchronous with progress, cancellation, and notification for slow or multi-step work.
  - **Proactive vs Intrusive Balance:** Surface actionable context without spamming interruptions; let users tune verbosity.
  - **Confidence, Uncertainty & Capabilities:** Communicate clearly what the system knows, cannot do, or left unverified (`UNVERIFIED` rather than false certainty).
  - **Graceful Failure & Escalation:** Safe fallback path, plain-language explanation, one-click undo/override, and clear human escalation trigger.

## 4. Data, State, Concurrency & Memory Boundaries (`L3B`)
- **Storage & Access Patterns:** Schemas, primary/foreign keys, cardinality, indexes matched to actual query paths, retention/TTL, and encryption/privacy handling (`RED` data minimization).
- **Consistency & Concurrency:** Transaction isolation level, idempotency keys on retries/webhooks, optimistic/pessimistic locking, race-condition invariants, and ordering guarantees.
- **Caching & Offline/Sync:** Cache key design, invalidation/TTL strategy, stale-read tolerance, offline queue and conflict-resolution rules (LWW vs merge vs human review).
- **Zero-Downtime Migrations:** Use **expand → backfill → dual-read/verify → switch → contract** for breaking schema changes; state backup steps and explicit rollback limits (reverting app code does not revert mutated data).
- **Agentic Memory Boundaries (when applicable):** Separate **short-term working context** (per-session/window) from **long-term durable memory** (Git/DB/vector/graph store); tag provenance & timestamps; isolate per-user/tenant scopes; defend against memory/RAG poisoning (treat retrieved text as untrusted data, never authority); prune stale entries rather than accumulating contradiction.
