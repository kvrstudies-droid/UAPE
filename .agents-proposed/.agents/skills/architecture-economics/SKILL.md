---
name: architecture-economics
description: "Guides pre-code tech-stack selection across 4 mandatory axes (Adoptability, Suitability, Sustainability, Scalability), pairing rationale, compute/cost budgeting, adversarial skeptic review, and MAESTRO/OWASP 2026 threat modeling."
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Architecture Economics & Pre-Code Skepticism (`architecture-economics`)

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and `doc-grounding` citations govern this skill. No stack decision may cite unverified memory (`[UNVERIFIED_OFFLINE]` blocks `G2` sign-off until verified).

## 1. Four Mandatory Decision Axes (`principal-architect` · `L2B`)
Score every serious candidate option (at least 2–3 for Tier 2–3 decisions) against verified official docs:

1. **Adoptability:** Learning curve, documentation clarity, ecosystem maturity, debugging ergonomics, contributor onboarding speed.
2. **Suitability:** Fit to workload shape (CPU vs I/O, latency SLA, offline/local vs distributed, determinism, platform portability).
3. **Sustainability:** Maintenance burden, dependency count, upgrade/deprecation velocity, license compatibility (`SPDX` + root `LICENSE`), exit cost.
4. **Scalability:** Data volume growth, concurrency ceilings, partitioning/statelessness, vertical/horizontal headroom, graceful degradation.

## 2. Pairing Rationale & Rejected Alternatives
- **Justify pairings explicitly:** Explain *what pairs with what and why* (e.g., serialization overhead, shared runtime, single deploy unit, IPC cost, transactional boundary).
- **Record rejected options:** List every rejected alternative with the specific concrete reason it lost and the **reconsideration trigger** (observable metric, scale point, or version change) that would reopen the choice.

## 3. Pre-Code Compute, Speed, Memory & Cost Budgeting
Software engineering is not just writing code — budget resources *before* `G4`:
- **Latency & Throughput:** Target p50/p95/p99 or CLI/build runtime budget (or mark `N/A`).
- **Compute, Memory & KV/VRAM Ceilings:** Peak RAM, disk, CPU/GPU, and inference KV/context ceilings for target runtimes.
- **Cost & Quota Budget:** Default `$0/month` free/OSS route unless the human Owner explicitly approves spend; estimate per-request/token/storage/egress growth curves.
- **Efficiency Techniques Chosen:** State concrete levers (caching, batching, indexing, streaming, zero-copy formats, incremental rebuilds, local-vs-remote routing, static precomputation).

## 4. Adversarial Stress-Test & Threat Model (`stack-skeptic` · `L2C`)
Audit the draft ADR (`docs/adr/NNNN-*.md` and optional `docs/templates/stack-matrix-template.md`) read-only before code exists:
- **Engineering Traps:** N+1 query/RPC hazards, unbounded queues/memory, cold-start spikes, single points of failure, missing timeouts/idempotency, irreversible vendor lock-in, speculative over-engineering.
- **License & Supply Chain:** Copyleft contamination (`GPL`/`AGPL` vs repo license), missing root `LICENSE`, unmaintained dependencies, unpinned build artifacts.
- **Classic Threat Check (STRIDE-style):** Trust boundaries, spoofing/AuthN, tampering, repudiation/audit logs, information disclosure (`RED` Data Wall), DoS/resource exhaustion, elevation of privilege/AuthZ.
- **Agentic & LLM Threat Check (when AI features exist):**
  - **CSA MAESTRO (7 layers):** `https://labs.cloudsecurityalliance.org/maestro/` — check foundation models, data/RAG/memory, agent frameworks, deployment/infra, observability, security/compliance, and multi-agent ecosystem interactions.
  - **OWASP Top 10 for Agentic Applications `2026` (`ASI01–ASI10`):** `https://genai.owasp.org/top-10-for-agentic-applications-2026/`
  - **OWASP Top 10 for LLM Applications `2026`:** `https://genai.owasp.org/top-10-for-llm-applications-2026/`
  - Verify exact current risk identifiers against the live official PDF/page before citing individual item titles.

## 5. Verdict & Owner Override (`RISK_ACCEPTED`)
- Emit **`APPROVED`** or **`VETOED`** (with exact defects + testable fixes; optional `docs/templates/risk-signoff-template.yaml`).
- AI agents are **strictly advisory**. A `VETOED` finding blocks autonomous progression to `G4` until either fixed and re-checked, **or** explicitly overridden by the human Owner via written **`RISK_ACCEPTED`** (recording rationale, scope/duration, reconsideration trigger, and ADR/PR link).
- **Hard safety floor:** `RISK_ACCEPTED` **never** authorizes committing/transmitting `RED` secrets or unreviewed illegal license infringement.
