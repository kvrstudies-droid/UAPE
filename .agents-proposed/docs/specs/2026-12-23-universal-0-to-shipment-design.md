# Design: Universal 0-to-Shipment AI Engineering Methodology (`.agents-proposed/` v3)

- **Status:** Approved by Owner (`2026-12-23`) with added requirement: mandatory conversation-start `skill-bootstrap` skill & rule (skill lookup before ANY response, including clarifying questions)
- **Date:** `2026-12-23`
- **Branch:** `feat/agents-proposed-scaffold` (base `main` at `cf24b02`)
- **Scope:** Strictly inside `.agents-proposed/`. **Zero** modifications to live `kvrstudies-droid/UAPE` files (`AGENTS.md`, `.agents/skills/repo-governance/`, `skills/`, `.github/workflows/ci.yml`, source code, tests).
- **Data Wall Class:** `GREEN` (public governance/methodology specification)
- **Risk Tier:** `Tier 2` (governance, roles, skills, templates, validator invariants)

> **Count Correction Note (transparent record):** During brainstorming, the recommended Option B label casually said "9 Canonical Tool-Isolated Roles" while naming **11 distinct roles**. Rather than artificially merging epistemic or permission boundaries (which would break read-only vetoes or domain-before-stack separation), this design faithfully specifies all **11 canonical roles** covering **16 engineering lenses** across **6 sequential phase gates**.

---

## 1. Intent & Why

`.agents-proposed/` v2 (staged `2026-12-21`) already provides a strong governance foundation: lean `AGENTS.md` + `AGENTS-MICRO.md`, `ADOPTION-LEVELS.md` (L0/L1/L2), `A1`–`A5` tool archetypes, 3-Class Data Wall (`GREEN`/`YELLOW`/`RED`), 24-Hour Exit Test, dated `PROVIDER-APPENDIX.md`, `PROVENANCE.md` with verbatim MIT licenses, single-source `sync_agents.py` (dual-harness generation), `sync_stacks.py`, and fail-closed `validate_skills.py`.

However, real-world software failures in AI-assisted engineering — across CLIs, web/mobile apps, embedded services, data/ML pipelines, agentic systems, and distributed platforms — happen when teams jump straight from an idea to code without:
1. Pure domain modeling & state machines *before* picking tools.
2. Evidence-grounded 4-axis tech-stack selection, pairing rationale, and compute/token/cost budgeting *before* writing a line of code.
3. Adversarial pre-code skepticism & threat modeling (lock-in, memory/cost traps, license conflicts, agentic/app threats).
4. Explicit interface, UX, accessibility, and agent-interaction contracts (plus autonomy slider & graceful degradation).
5. Data, persistence, concurrency, idempotency, memory-boundary, and zero-downtime migration design.
6. Production observability, fault tolerance, SLOs, reproducible builds, provenance, and rollback runbooks.
7. Execution physics for constrained runtimes (prefix-cache-friendly prompt ordering, compact append-only blackboard deltas, rolling compaction, rate-limit backoff, anti-loop escalation, no conversational judge agents).
8. Closed-loop evaluation & continuous learning (turning incidents, review findings, and user feedback into regression evals and durable repository memory) plus risk-tiered human-agent collaboration.

This upgrade aligns `.agents-proposed/` with those real-world, giant-org disciplines while staying **100% vendor- and model-neutral** and **usable on `$0` / small-context setups**.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Universal 0-to-shipment coverage:** Works for CLIs, libraries, web/mobile apps, APIs/backends, embedded/edge services, publishing pipelines, data/ML pipelines, and agentic AI systems.
- **Strict vendor/model neutrality in core files:** Zero vendor, model, or inference-engine names (`Claude`, `Codex`, `SmolSwarm`, `Arena AI`, `Z.ai`, `Ollama`, `llama.cpp`, `vLLM`, `SGLang`, etc.) inside core methodology (`AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `SANDBOX-PLAYBOOK.md`, `.agents/roles/`, `.agents/skills/`, `docs/templates/`). Runtime-specific quirks live strictly in dated `PROVIDER-APPENDIX.md` and generated/thin harness adapters.
- **Lean, tool-isolated canonical roles:** 11 canonical roles in `.agents/roles/` generated deterministically to Copilot (`.github/agents/`) and Antigravity (`.agents/agents/`), encoding **16 distinct engineering lenses** across **6 sequential phase gates**.
- **Risk-calibrated ceremony (`ADOPTION-LEVELS.md`):** Small/solo repos and Tier 0–1 changes never suffer artifact spam; Tier 2–3 and production/agentic systems activate full gates and optional templates.
- **Machine-enforced invariants:** Stdlib Python validators enforce agent parity (zero orphans/drift), permission boundaries (read-only roles truly have no write/edit tools), vendor-neutrality lint, Agent Skills `<500`-line & schema compliance, link integrity, provenance, workflow SHA-pinning, ruleset parity, and secret scanning.
- **Preserve v2 strengths intact:** Keep `AUTHOR ≠ REVIEWER`, `UA`/`FA`/`DC` alignment signals, 3-Class Data Wall, 24-Hour Exit Test, MIT license provenance, upstream verbatim skills, and SHA-pinned CI untouched.

### Non-Goals
- Modifying any live file in `kvrstudies-droid/UAPE` outside `.agents-proposed/`.
- Rewriting `THIRD_PARTY_LICENSES/` or verbatim upstream skills (`systematic-debugging`, `verification-before-completion`, `wait-what`).
- Inventing a heavyweight runtime framework, daemon, or external package dependency (everything stays Markdown + YAML/JSON templates + Python 3 stdlib scripts).
- Replacing `UAPE`'s domain-specific contracts (`CWC`, `FA`, `LCC`, `VCC`, `ADR-0001..0013`) — only updating `AGENTS.uape-delta.md` for safe future adoption.
- Hardcoding specific cloud vendors, observability backends, agent frameworks, or proprietary model APIs.

### Anti-Goals (Failure even if it technically works)
- Leaking vendor/model names into core roles, skills, or standing rules.
- Requiring Tier 0 typo fixes to generate `PRD_SPEC.md`, `DOMAIN_MODEL.md`, `DATA_STATE_PLAN.md`, and `OPS_TELEMETRY.yaml`.
- Losing independent `reviewer` separation (`Author ≠ Reviewer`) or letting `stack-skeptic` / `security-license-auditor` / `reviewer` hold edit/write tools.
- Using "conversational judge agents" instead of deterministic receipts (exit codes, schema checks, CVE/secret scans, cited official docs, human approvals).
- Breaking the zero-dependency stdlib contract (`sync_stacks.py`, `sync_agents.py`, `validate_skills.py` must run on plain Python 3.12 with no pip installs).
- Exceeding Antigravity's 24,000-byte per-file rule cap, recommended `AGENTS.md` `<=150 lines / <=8 KiB`, `AGENTS-MICRO.md` `<=25 lines`, or Agent Skills `<500 lines`.

---

## 3. Constraints & Verified External Standards (`2026-12-23`)

| Standard / Spec | Verified Version / Status | Official Source | How Used in v3 | Accessed |
|---|---|---|---|---|
| Agent Skills Spec | Current (LF Projects) | `https://agentskills.io/specification` | `SKILL.md` frontmatter + `<500` lines guideline | `2026-12-21` (in `PRE-CODE-GATE.md`) |
| OpenAPI Specification | `v3.2.1` latest (`v3.1.2`/`v3.1.1` widely used) | `https://spec.openapis.org/oas/v3.2.1.html` | Optional HTTP API contract format (`G3`) | `2026-12-23` |
| JSON Schema | Draft `2020-12` (latest published) | `https://json-schema.org/draft/2020-12` | Optional data/event/CLI JSON contract format (`G3`) | `2026-12-23` |
| WCAG 2.2 | W3C Recommendation (+ `wcag2ict-22`, `wcag2mobile-22`) | `https://www.w3.org/TR/WCAG22/` | Optional UI/non-web/mobile accessibility baseline (`G3`) | `2026-12-23` |
| OpenTelemetry SemConv | `1.46.0` (GenAI moved to separate repo, **Development status**) | `https://opentelemetry.io/docs/specs/semconv/` · `https://github.com/open-telemetry/semantic-conventions-genai` | Vendor-neutral logs/metrics/traces (`G6`); GenAI explicitly labeled *Development — pin schema URL* | `2026-12-23` |
| CSA MAESTRO | 7-layer agentic threat modeling framework | `https://labs.cloudsecurityalliance.org/maestro/` · `https://github.com/CloudSecurityAlliance/MAESTRO` | Pre-code & G5 agentic threat modeling (`G2`/`G5`) | `2026-12-23` |
| OWASP GenAI Security | Top 10 for Agentic Apps `2026` (`ASI01–ASI10`) + LLM Top 10 `2026` | `https://genai.owasp.org/top-10-for-agentic-applications-2026/` · `https://genai.owasp.org/top-10-for-llm-applications-2026/` | Agentic/LLM risk checklist (`G2`/`G5`); do not enumerate individual `ASI01` name until PDF verified | `2026-12-23` |
| SLSA Specification | `v1.2` (build provenance levels L0–L3) | `https://slsa.dev/spec/v1.2/` | Optional release provenance & supply-chain target (`G6`) | `2026-12-23` |

*(Unverified detail recorded openly: exact `ASI01` title inside the OWASP Agentic Top 10 2026 PDF was not retrieved in the search snippet; skills will reference the official PDF URL and `ASI01–ASI10` without guessing `ASI01`'s wording, or verify it at implementation time.)*

---

## 4. Approaches Considered

| Approach | Summary | Trade-offs | Decision |
|---|---|---|---|
| **Option A** | 12–14 separate canonical role files (1 file per matrix title + `reviewer` + `learning-curator`) | Literal org-chart parity; heavy maintenance (28+ generated adapter files), harder role selection for solo repos, duplicates identical permission sets | Rejected |
| **Option B** | **6 Sequential Gates + 11 Canonical Tool-Isolated Roles + 16 Composable Phase Lenses** (collapsible by `ADOPTION-LEVELS.md` L0/L1/L2) | Covers 100% of giant-org & agentic-systems rigor *plus* preserves independent `reviewer` and learning loop; strict permission isolation; lean enough for solo `$0` and big teams | **Selected by Owner** |
| **Option C** | Keep v2's 7 roles, add new disciplines only as skills/templates | Smallest diff; loses dedicated read-only tool isolation for `stack-skeptic` and separate SRE/release accountability | Rejected |

---

## 5. Architecture: 6 Sequential Gates, 11 Canonical Roles, 16 Lenses

No implementation code (`G4`) may be written until `G1`, `G2`, and `G3` required items for the task's **risk tier** are satisfied (`PASS`).

### 5.1 Canonical Role & Tool-Permission Matrix

| # | Role (`name`) | Gate(s) | Lenses Covered (16 Total) | Copilot Tools | Antigravity Tools | Write / Exec Class | Primary Artifact(s) |
|---|---|---|---|---|---|---|---|
| 1 | `coordinator` | `G0` / All / `G6` | **L0** Gate Orchestrator & Compaction · **L6C** Learning & Improvement Curator | `read, search, edit, agent, todo` | `read_file, edit_file, write_file, send_message` | Governance/blackboard docs only; **no shell exec**, **no prod code** | `HANDOFF.md`, State Deltas, Checkpoint, Eval-Feedback backlog |
| 2 | `product-domain-framer` | `G1` | **L1A** Product-Framer · **L1B** Domain-Modeler | `read, search, edit, todo` | `read_file, edit_file, write_file, send_message` | Specs/domain docs only; **no shell exec**, **no tech selection** | User stories, ACs, Non-Goals, Domain Model & State Machines |
| 3 | `doc-grounder` | `G2` | **L2A** Doc-Grounder | `read, search, web, edit, execute` | `read_file, google_search, edit_file, write_file, run_command, send_message` | Evidence ledger / Pre-Code Gate + **read-only CLI `--help`/type inspection**; **no prod code** | Evidence Table / Ledger, License Horizon Check |
| 4 | `principal-architect` | `G2` | **L2B** Principal-Architect (4-axis + pairing + economics/compute) | `read, search, edit, todo` | `read_file, edit_file, write_file, send_message` | ADRs & stack matrix only; **no shell exec**, **no prod code** | ADR + Stack/Pairing & Cost/Compute Matrix |
| 5 | `stack-skeptic` | `G2` | **L2C** Adversarial Skeptic & Pre-Code Threat Modeler | `read, search, web` | `read_file, google_search, send_message` | **STRICTLY READ-ONLY** (no edit, no write, no exec) | Risk Sign-Off (`APPROVED` / `VETOED` / Owner `RISK_ACCEPTED`) |
| 6 | `contract-data-engineer` | `G3` | **L3A** Contract, UX & Agent-Interaction Designer · **L3B** Data, State, Memory & Migration Engineer | `read, search, edit, todo` | `read_file, edit_file, write_file, send_message` | Contracts/schemas/migration plans only; **no prod impl** | Interface/UX/Error contracts + Data/State/Memory plan |
| 7 | `core-builder` | `G4` | **L4** Core-Builder | `read, search, edit, execute` | `read_file, edit_file, write_file, run_command, send_message` | Full build/test write+exec inside scoped branch | Vertical-slice diffs mapped to `AC-XX` + TDD proof |
| 8 | `qa-evaluator` | `G5` | **L5A** Verification-QA & Perf · **L5B** Agentic/System Eval Engineer | `read, search, edit, execute` | `read_file, edit_file, write_file, run_command, send_message` | Tests/evals write+exec; **no prod edits to silence failures** | Criterion-to-test matrix, exit codes, eval receipts |
| 9 | `security-license-auditor` | `G5` | **L5C** SecOps, Supply Chain, License, Data Wall & MAESTRO/OWASP Auditor | `read, search, execute` | `read_file, run_command, send_message` | **READ-ONLY + scanner exec** (never patches silently) | Severity-ranked findings (`0 CRIT/HIGH` gate or Owner `RISK_ACCEPTED`), license table |
| 10 | `reviewer` | `G5` | **L5D** Independent Reviewer (fresh session, `Author ≠ Reviewer`, `UA`/`FA`/`DC`) | `read, search, execute` | `read_file, run_command, send_message` | **FRESH-SESSION READ-ONLY + diff/check exec** | Two-axis Spec + Standards report + `UA`/`FA`/`DC` verdict |
| 11 | `sre-release-captain` | `G6` | **L6A** Observability-SRE · **L6B** Release-Captain | `read, search, edit, execute` | `read_file, edit_file, write_file, run_command, send_message` | CI/Docker/OTel/runbooks/CHANGELOG write+exec | Telemetry spec, CI/CD, reproducible build, rollback runbook, Shipment Manifest |

*Permission invariant enforced by `validate_skills.py` (checked on **both** canonical `.agents/roles/*.md` AND generated `.github/agents/*.agent.md` + `.agents/agents/*.md`):*
- **Read-only roles** (`stack-skeptic`, `security-license-auditor`, `reviewer`) MUST NOT declare mutating tools (`edit`, `edit_file`, `write_file`, `replace_file_content`).
- **Governance/design-only roles** (`coordinator`, `product-domain-framer`, `principal-architect`, `contract-data-engineer`) MUST NOT declare shell execution tools (`execute`, `run_command`).
- **`doc-grounder`** retains `execute` (Copilot) / `run_command` (Antigravity) symmetrically for offline `A2` `--help`/local type/version inspection only; role policy forbids editing production code.

### 5.2 Owner Authority & Override Path (`VETOED` vs `RISK_ACCEPTED`)
Consistent with `GOVERNANCE.md` §1 & §3, AI agents are **strictly advisory** — they hold zero binding authority over the human Owner.
- `stack-skeptic` emits `APPROVED` or `VETOED` (with concrete defects/remediations). `security-license-auditor` enforces `0 CRITICAL / 0 HIGH` by default.
- A `VETOED` / `CRITICAL` / `HIGH` finding blocks autonomous progression to `G4`/`G6` unless either (a) remediated technically and re-verified, **or** (b) explicitly overridden by the human Owner via **`RISK_ACCEPTED`** — requiring written rationale, scope/duration or reconsideration trigger, and ADR/PR record.
- Hard safety floor: `RISK_ACCEPTED` **never** authorizes committing/transmitting `RED` secrets or unreviewed illegal license infringement.

### 5.3 Per-Task Risk-Tier Gate Matrix (Proposed — Owner to Confirm)
Repo **adoption levels** (`ADOPTION-LEVELS.md` L0/L1/L2) set which files a repo installs; **task risk tiers** set which gate checks a specific PR must run (no artifact spam on Tier 0–1!):

| Risk Tier | Typical Tasks | `G1` (`L1A`/`L1B`) | `G2` (`L2A`/`L2B`/`L2C`) | `G3` (`L3A`/`L3B`) | `G4` | `G5` (`L5A`–`L5D`) | `G6` (`L6A`–`L6C`) |
|---|---|---|---|---|---|---|---|
| **Tier 0** | Typos, comments, formatting | Task ID only (`N/A` rest) | `L2A` license only if copying; `L2B`/`L2C` = `N/A` | `N/A` | Edit | Clean diff + validators | `N/A` |
| **Tier 1** | Bounded bugfix / small reversible feature on existing stack | User story + ACs; `L1B` inline (1–3 lines) *only if* state/invariants change | `L2A` docs/version for touched APIs; `L2B`/`L2C` = `N/A` unless adding dep/API/state | `N/A` unless interface/schema changes | TDD slice | Tests + fast secret scan + fresh `reviewer` | Brief rollback line in PR (no YAML/manifest files) |
| **Tier 2** | New stack/dep/license, public API/schema, DB migration, CI, `.agents/roles/`, skills, AI/agentic feature | Full `L1A` + `L1B` | Full `L2A` + `L2B` (4-axis + pairing + compute/budget + ADR) + `L2C` (`stack-skeptic` review) | Required for any touched interface/UX/state/memory | TDD slice | Full QA/evals + SecOps + fresh `reviewer` | Telemetry/SLOs/rollback + manifest if runtime/service |
| **Tier 3** | `AGENTS.md`, `GOVERNANCE.md`, auth/secrets, breaking/destructive ops, PII/regulated data, prod release | Full `L1A` + `L1B` | Full `L2A` + `L2B` + `L2C` + full MAESTRO/OWASP threat check | Mandatory | TDD slice | Full QA/evals + SecOps + fresh `reviewer` + Owner sign-off (+24h cooling-off in multi-maintainer mode) | Full `OPS_TELEMETRY`, tested rollback, SLSA target (if publishing), eval regression hook |
| **`HOTFIX`** | Active outage or secret leak | Containment record | Immediate version/impact note | `N/A` during containment | Narrow fix | Targeted verify + secret scan | Immediate rollback note · **24h full backfill** (`G1`–`G6` + post-incident ADR + regression test/eval) |

### 5.4 Role Renames & Orphan Cleanup
From v2 (7 roles) → v3 (11 roles):
- `product-architect` → **split** into `product-domain-framer` (G1, domain before tools) and `principal-architect` (G2, post-evidence architecture & economics).
- `builder` → **renamed** `core-builder` (G4).
- `qa-verifier` → **renamed** `qa-evaluator` (G5).
- **New:** `stack-skeptic` (G2), `contract-data-engineer` (G3), `sre-release-captain` (G6).
- **Retained (refined):** `coordinator`, `doc-grounder`, `security-license-auditor`, `reviewer`.
- Old generated files for `product-architect`, `builder`, `qa-verifier` in `.github/agents/` and `.agents/agents/` are deleted cleanly so `sync_agents.py --check` exits `0` with zero orphans.

### 5.5 Cycle Vocabulary Compatibility
Keep the 5 short cycle names used in existing labels/templates (`frame | design | build | verify | ship`) and map them cleanly 1-to-1 to the 6 Gates so existing workflows stay simple:
- `frame` → Gate 1 (`G1 Frame & Domain`)
- `design` → Gate 2 (`G2 Evidence & Architecture`) + Gate 3 (`G3 Contracts & Data`)
- `build` → Gate 4 (`G4 Build`)
- `verify` → Gate 5 (`G5 Verify, Secure & Review`)
- `ship` → Gate 6 (`G6 Ship, Observe & Learn`)

---

## 6. Composable Skills Library (11 → 17 Skills)

Keep all existing 11 skills (preserving upstream verbatim MIT skills untouched!). Add **6 cohesive, first-party, vendor-neutral skills** (each strictly `<500` lines, registered in `PROVENANCE.md`):

0. **`skill-bootstrap`** *(session entry — mandatory before ANY response, including clarifying questions)*
   - **Owner Requirement (`2026-12-23`):** Establishes how to discover, prioritize, and invoke/read repository skills whenever starting *any* conversation — **before** replying, asking clarifying questions, exploring files, or running commands.
   - **Contents:** Hard skill-first rule; universal discovery fallback across harnesses (native skill loader → read `.agents/skills/<name>/SKILL.md` → copy-paste `AGENTS-MICRO.md` in `Profile-D`); priority order (Owner/Data Wall/repo governance → bootstrap & process skills → phase/domain skills); original clean-room rationalization/red-flags table; Owner-waiver rule; prompt-injection safety boundary.
   - **Wired into:** `AGENTS.md` (first line of Mandatory Read Order), `AGENTS-MICRO.md` (rule 1), `SANDBOX-PLAYBOOK.md` (6-Line Bootstrap Prompt), `ship-pipeline/SKILL.md` (`G0` entry), and `coordinator.md`.

1. **`execution-physics`** *(cross-cutting — `coordinator` + all roles)*
   - **4 Abstract Runtime Execution Profiles** (vendor-neutral, mapped to concrete tools only in `PROVIDER-APPENDIX.md`):
     - `Profile-A: Local-Bounded` (single shared-weight local checkpoint, bounded VRAM, rotating-role sequential/micro-batch `N <= 4`, deterministic flags guidance without hardcoding one engine).
     - `Profile-B: Rate-Limited-Remote` (capped free/shared remote API, `N <= 2` staggered requests, conservative context window cap, early compaction, exponential backoff `2s -> 4s -> 8s` on `429`/`503` dropping to `N = 1`).
     - `Profile-C: Full-Harness` (full agentic IDE/CLI/CI, optional parallel read-only tasks only when independent and quota permits).
     - `Profile-D: Small-Context-Chat` (`8K–16K` / offline / copy-paste, uses `AGENTS-MICRO.md`, single atomic turn).
   - **4-Tier Immutable-to-Mutable Prompt Prefix Topology** (for cache reuse on any local or remote engine):
     - Tier 1: Immutable Charter (no timestamps, UUIDs, turn counters, or dynamic role text).
     - Tier 2: Immutable Project Seed (problem statement, constraints, target platforms, repo layout).
     - Tier 3: Append-Only Artifact Blackboard (chronological ratified outputs & compact State Deltas; never reorder prior entries until compaction).
     - Tier 4: Mutable Tail Directive (`ACTIVE_ROLE`, `ACTIVE_GATE`, `ACTIVE_LENS`, `ATOMIC_OBJECTIVE`).
   - **Compact State Delta Protocol** (`gate`, `role`, `lens`, `status`, `artifact_id`, `doc_citations`, `summary`, `blocking_issues`, `next_role`).
   - **Rolling Compaction & Checkpoints** (distill superseded drafts/resolved `VETOED` turns into `RATIFIED_CHECKPOINT_vN`, re-read Git as ground truth after compaction — never trust chat memory).
   - **Anti-Loop Circuit Breaker:** `>3` bounces on the same Gate without new verified evidence → halt and escalate conflicting trade-off to the human Owner.
   - **No Conversational Judge Agents:** Gate progression requires deterministic receipts only.

2. **`architecture-economics`** *(G2 — `principal-architect` + `stack-skeptic`)*
   - **4 Mandatory Axes:** Adoptability, Suitability, Sustainability, Scalability.
   - **Pairing Rationale & Rejected Alternatives:** Explicitly justify *what pairs with what and why* (IPC/serialization, deployment unit, operational cohesion) + record rejected options and reconsideration triggers.
   - **Pre-Code Compute, Speed, Memory & Cost Budgeting:** Latency/SLA targets, memory/KV/VRAM ceilings, token/inference/infra budget (`$0` first or approved cap), efficiency techniques (caching, batching, indexing, streaming, local-vs-remote routing).
   - **Adversarial Pre-Code Veto (`stack-skeptic`):** N+1 hazards, cold starts, vendor lock-in, single points of failure, license incompatibilities (copyleft/missing root `LICENSE`), over-engineering, and **pre-code threat modeling** (classic STRIDE-style + CSA MAESTRO 7 layers + OWASP Agentic/LLM Top 10 `2026` when applicable).

3. **`contracts-and-state`** *(G1B / G3 — `product-domain-framer` + `contract-data-engineer`)*
   - **Pure Domain Modeling (L1B):** Core entities, value objects, ubiquitous language (`GLOSSARY.md`), finite state machines, invariants, failure states — *zero framework/DB assumptions*.
   - **Interface & API Contracts (L3A):** OpenAPI `3.2`/`3.1`, JSON Schema `2020-12`, Protobuf/gRPC/GraphQL, CLI flags & exit-code tables, standardized error payloads, backward-compatibility/versioning rules.
   - **UX, Accessibility & Agent-Interaction Design (L3A):** Wireflows/states (empty/loading/error/degraded), WCAG 2.2 baseline (plus non-web/mobile notes when applicable), **autonomy slider** (suggest / draft-and-confirm / bounded-auto / escalate), **sync vs async UX**, communicating capabilities/confidence/uncertainty, proactive-vs-intrusive balance, graceful failure & human override.
   - **Data, State, Concurrency & Memory (L3B):** Storage schemas, indexing, transaction isolation, idempotency keys, locking/concurrency, cache invalidation, offline/sync conflict handling, **zero-downtime forward/backward migrations** (expand-contract + rollback limits), and **agentic memory boundaries** (short-term context vs long-term durable store, retention, provenance, poisoning defense, no cross-tenant bleed).

4. **`evals-and-improvement`** *(G5B / G6C — `qa-evaluator` + `coordinator`)*
   - **Deterministic + Holistic Evaluation Strategy:** Map `AC-XX` to unit/integration/contract/property/fuzz/perf/E2E tests. For non-deterministic/AI systems: curated evaluation sets, component evals (tools, planning, memory, learning), holistic evals (E2E, consistency, coherence, hallucination, unexpected/adversarial inputs). **Never present one passing sample as a guarantee.**
   - **Safe Experimentation:** Shadow mode, canary deploys, A/B testing, gradual rollout thresholds (only when warranted and approved; never fault-inject in production without owner sign-off + containment).
   - **Closed-Loop Continuous Improvement:** Route production incidents, user feedback, review defects, and eval regressions into durable improvement backlog → refine prompt/tool/code/ADR → add permanent regression eval → update `GLOSSARY.md` / `CHANGELOG.md` / runbooks. Note **offline vs in-context learning** trade-offs (small-model fine-tuning/SFT/DPO/RLVR only when justified by measured baseline + license/data clearance; default to nonparametric exemplars + repo memory first!).

5. **`ops-and-release`** *(G6A / G6B — `sre-release-captain`)*
   - **Observability & Telemetry (L6A):** Structured JSON logging with correlation IDs (redacting `RED` data), health/readiness/liveness probes, OpenTelemetry semantic conventions (`1.46.0`; note GenAI semconv is separate & *Development* status — pin schema URL!), metrics/traces/alerting thresholds, distribution-shift & user-feedback signals, metric ownership.
   - **Fault Tolerance & Resilience (L6A):** Explicit timeouts, bounded retries with exponential backoff + jitter, circuit breakers, bulkheads/rate limits, graceful shutdown, idempotent handlers.
   - **Reproducible Release Engineering (L6B):** Locked/reproducible builds, containers/binaries, CI/CD with least-privilege permissions & full-SHA pins, `.env.example` (never real secrets), **SLSA `v1.2`** provenance target (when publishing artifacts), SBOM/license bundle, changelog, zero-downtime migration & **tested rollback runbooks**, operator `README.md`.

### Existing First-Party Skills Updated
- **`ship-pipeline/SKILL.md`:** Upgrade from 7 linear steps to the **6-Gate / 11-Role / 16-Lens** pipeline, referencing `execution-physics`, `architecture-economics`, `contracts-and-state`, `evals-and-improvement`, `ops-and-release`, `ADOPTION-LEVELS.md` collapse rules, and `stack-skeptic` pre-code veto.
- **`handoff/SKILL.md`:** Align active-role list to 11 roles, add `active_gate`, `active_lens`, `runtime_profile`, and pointer to State Delta / checkpoint.
- **`doc-grounding/SKILL.md`:** Add explicit `[UNVERIFIED_OFFLINE]` queue-back rule (matching `execution-physics` when web search is temporarily unavailable — cannot pass G2 sign-off until verified!).
- **`code-review/SKILL.md`:** Keep MIT attribution and two-axis + `UA`/`FA`/`DC` core; ensure zero vendor wording; add quick check for `G2`/`G3` ADR/contract drift and `G6` rollback/telemetry presence when Tier 2–3.

*(Wait: check `executing-plans/SKILL.md` and `tdd/SKILL.md` and `repo-governance/SKILL.md` for old role names like `builder`/`qa-verifier`/`product-architect` and update those references cleanly!)*

---

## 7. Governance, Docs, Templates & Scripts Updates

### Lean Standing Docs (stay within budgets!)
- **`AGENTS.md`** (`<=150 lines / <=8 KiB`, vendor-neutral!): Update role count (11), skill/template pointers, `Runtime Profiles` pointer, and note clearly that harness-adapter directories and root shim files are thin *adapters*, not core methodology (no vendor names in `AGENTS.md`!). Remove the vendor name from line 3 HTML comment (`AGENTS.md:3`).
- **`AGENTS-MICRO.md`** (`<=25 lines`, vendor-neutral!): Update to reflect 6 gates (compactly!), Domain+Stack+Budget check before coding, State Delta / compaction reminder, and report gate.
- **`GOVERNANCE.md`:** Add **Autonomy Slider & Escalation Design** table (risk-tier → human-agent autonomy level: Tier 0–1 supervised auto-draft, Tier 2 ADR+approval, Tier 3 explicit owner sign-off + cooling-off), **Owner `RISK_ACCEPTED` override policy**, **Trust Lifecycle & Accountability** (no agent voting/merge rights), update role table/parity rules for 11 canonical roles, and mirror the §5.3 Risk-Tier Gate Matrix. Keep all voting/security/supply-chain rules intact.
- **`ADOPTION-LEVELS.md`:**
  - **Level 0 — Lite:** Collapses 6 gates to 3 minimal checkpoints (Frame+Check → Build+Test → SecretScan+PR); **no** template spam.
  - **Level 1 — Standard:** Adds `pre-code-gate-template.md`, `adr/0000-template.md`, CI/ruleset/dependabot, stdlib validators.
  - **Level 2 — Full Org / 0-to-Shipment:** All 6 gates, 11 roles, 16 lenses, 17 skills, optional `docs/templates/*`, dual-harness parity.
  - Add **Agentic / AI Systems** overlay row (eval sets, MAESTRO + OWASP Agentic/LLM Top 10 `2026`, OTel GenAI dev semconv, autonomy slider, memory poisoning & compaction).
- **`SANDBOX-PLAYBOOK.md`:** Pair existing `A1`–`A5` archetypes cleanly with the 4 Runtime Execution Profiles (`Local-Bounded`, `Rate-Limited-Remote`, `Full-Harness`, `Small-Context-Chat`), update 6-Line Bootstrap Prompt role list to 11 roles, preserve 3-Class Data Wall + 24-Hour Exit Test.
- **`PROVIDER-APPENDIX.md`:** Keep dated vendor notes here **only**; add mapping column showing which Runtime Execution Profile fits each provider archetype; keep `Re-verify: 2027-03-21` intact.
- **`docs/pre-code-gate-template.md`:** Extend cleanly with concise Tier-gated checkboxes for **Domain Model & State Machines** (`L1B`), **4-Axis Stack, Pairing & Compute/Budget Check** (`L2B`), and **Pre-Code Skeptic & Threat Sign-Off** (`L2C`: `APPROVED|VETOED|RISK_ACCEPTED|N/A (Tier 0–1)`).
- **Optional Tier 2–3 Templates (`docs/templates/`):** Created strictly as opt-in templates (*never required for Tier 0–1!*):
  1. `stack-matrix-template.md` (4 axes + pairing + compute/token/cost budget + rejected options)
  2. `risk-signoff-template.yaml` (skeptic verdict `APPROVED|VETOED|RISK_ACCEPTED` + MAESTRO/OWASP threats + lock-in/license/memory/cost check + Owner override fields)
  3. `state-delta-template.yaml` (append-only blackboard State Delta + `RATIFIED_CHECKPOINT_vN` block)
  4. `ops-telemetry-template.yaml` (OTel, logs, health/readiness, SLOs, retries/breakers, alerts, drift)
  5. `shipment-manifest-template.md` (reproducible build, SLSA v1.2 target, `.env.example`, rollback runbook, eval regression link)
- **`HANDOFF.md`:** Add `Active Gate`, `Active Lens`, `Runtime Profile`, and `Last Checkpoint ID`; update active role enum to 11 roles.
- **`SCOPE.md`, `GLOSSARY.md`, `AGENTS.uape-delta.md`, `README.md`, `CHANGELOG.md`, `PROVENANCE.md`:** Synchronize names, counts (11 roles, 16 lenses, 17 skills, 6 gates), glossary definitions (Runtime Profile, State Delta, Autonomy Slider, `RISK_ACCEPTED`, MAESTRO, SLSA, OTel GenAI dev), and non-destructive `UAPE` promotion steps.
- **`.github/pull_request_template.md` & `.github/ISSUE_TEMPLATE/task.md`:** Add optional Gate/Lens checkboxes + Risk Tier + Eval/Telemetry/Rollback lines (lightweight for Tier 0–1).

### Stdlib Script Upgrades (zero external dependencies!)
- **`scripts/sync_agents.py`:** Keep single-source generator unchanged in CLI/interface; verify `VALID_COPILOT_TOOLS` and `VALID_AGY_TOOLS` cover `stack-skeptic` (`read, search, web` / `read_file, google_search, send_message`) and `doc-grounder` (`read, search, web, edit, execute` / `read_file, google_search, edit_file, write_file, run_command, send_message`). Regenerate `.github/agents/` (11 files) & `.agents/agents/` (11 files); remove the 3 obsolete v2 generated role pairs (`product-architect`, `builder`, `qa-verifier`).
- **`scripts/validate_skills.py`:** Add **2 new high-signal fail-closed checks** (with negative-control verification during implementation):
  1. **Role Permission-Isolation Invariant (canonical + generated):** Check `.agents/roles/*.md`, `.github/agents/*.agent.md`, AND `.agents/agents/*.md`. Read-only roles (`stack-skeptic`, `security-license-auditor`, `reviewer`) MUST NOT declare mutating tools (`edit`, `edit_file`, `write_file`, `replace_file_content`). Governance/design-only roles (`coordinator`, `product-domain-framer`, `principal-architect`, `contract-data-engineer`) MUST NOT declare shell execution tools (`execute`, `run_command`).
  2. **Vendor-Neutrality Lint (core methodology only):** Scan:
     - `*.md` bodies (after stripping YAML frontmatter): `AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `SANDBOX-PLAYBOOK.md`, `.agents/roles/*.md`, `.agents/skills/*/SKILL.md`, `.agents/skills/*/references/*.md`, `docs/pre-code-gate-template.md`, `docs/templates/*.md`
     - Non-markdown templates (full file text): `docs/templates/*.yaml`
     - Case-insensitive word-boundary regex covering: `claude`, `codex`, `smolswarm`, `arena\.ai`, `arena ai`, `z\.ai`, `ollama`, `llama\.cpp`, `vllm`, `sglang`, `chatgpt`, `gemini`, `copilot`, `antigravity`, `openai`, `anthropic`. *(Exempt: `PROVIDER-APPENDIX.md`, `PROVENANCE.md`, `PRE-CODE-GATE.md`, `README.md`, `AGENTS.uape-delta.md`, `docs/specs/`, `THIRD_PARTY_LICENSES/`, and YAML frontmatter adapter keys like `copilot_tools`.)*
     - Also clean the 2 pre-existing hits found during audit: `AGENTS.md:3` (`Claude Code`) and `.agents/skills/ship-pipeline/SKILL.md:14` (`Antigravity`).
  3. **Verify counts & links:** Confirm `docs/templates/` markdown links & secrets are scanned (already covered by `rglob`) and stdout prints accurate counts (17 skills, 11 Copilot agents, 11 Antigravity agents).

*(Explicitly left to the builder during implementation: exact wording of regex exemptions if any legitimate word appears in upstream MIT skill bodies — never edit verbatim upstream MIT skills! Also note `doc-grounder` retains `execute`/`run_command` symmetrically for offline `--help`/type checks, verified against §5.1.)*

---

## 8. Builder's Check & Open Questions

A fresh builder-check subagent reviewed this spec (`2026-12-23`) and flagged 5 items. All 5 have been resolved directly in this document:
- **Resolved #1 (Risk-Tier Matrix):** Added §5.3 defining `Tier 0 / 1 / 2 / 3 / HOTFIX` per gate (Owner to confirm while reviewing).
- **Resolved #2 (`VETOED` vs Owner Authority):** Added §5.2 `RISK_ACCEPTED` override path consistent with `GOVERNANCE.md` §1 & §3 (Owner to confirm hard safety floor).
- **Resolved #3 (`doc-grounder` tool list):** Reconciled §5.1 table and note symmetrically (`execute` / `run_command` kept for read-only CLI inspection).
- **Resolved #4 (Vendor-neutrality lint mechanics):** Removed `CLAUDE.md` wording from `AGENTS.md`, added `antigravity`/`openai`/`anthropic`, included `.agents/skills/*/references/*.md` + full-text `docs/templates/*.yaml`, and recorded the 2 existing hits (`AGENTS.md:3`, `ship-pipeline/SKILL.md:14`).
- **Resolved #5 (`replace_file_content` permission ban):** Added `replace_file_content` to banned mutating tools and checked both canonical and generated files.

Once approved by the Owner, the next step is `superpowers:writing-plans` to produce a concrete, atomic, TDD-verified implementation plan.

---

## 9. Verification Criteria (for the upcoming implementation)
1. `python3 .agents-proposed/scripts/sync_stacks.py --root .agents-proposed --check` → exit `0`.
2. `python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --check` → exit `0` (`11` canonical → `11` Copilot + `11` Antigravity, zero orphans).
3. `python3 .agents-proposed/scripts/validate_skills.py --root .agents-proposed` → exit `0` (`17` skills, `11`+`11` agents, zero vendor leaks, zero broken links, zero permission violations, budgets met).
4. **Negative controls** (in temp copy, cleaned up):
   - Adding `edit_file` OR `replace_file_content` to `stack-skeptic` (canonical or generated) → exit `1`.
   - Adding `execute` to `principal-architect` → exit `1`.
   - Putting a hardcoded vendor/model name inside a core skill body OR `docs/templates/*.yaml` → exit `1`.
   - Leaving an orphan old agent file (e.g., `builder.agent.md`) → exit `1`.
   - Exceeding `500` lines in a `SKILL.md` or `25` lines in `AGENTS-MICRO.md` → exit `1`.
5. `git status` / `git diff --name-only main` shows **100%** of modified/created files are under `.agents-proposed/` (zero live `UAPE` files touched).

---

## 10. Rollback Plan
Everything is isolated on `feat/agents-proposed-scaffold` inside `.agents-proposed/`. Rollback is a single `git revert` (or deleting `.agents-proposed/`). No live `UAPE` code, contracts, CI workflows, or branches are affected.
