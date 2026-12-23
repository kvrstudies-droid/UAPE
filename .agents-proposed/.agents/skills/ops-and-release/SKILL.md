---
name: ops-and-release
description: "Guides vendor-neutral observability (structured logs, OpenTelemetry 1.46.0 + pinned GenAI dev semconv), fault tolerance, SLOs, reproducible builds, SLSA v1.2 provenance targets, and tested rollback runbooks."
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Observability, Resilience & Shipment (`ops-and-release`)

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and the 3-Class Data Wall override this skill. Scale ceremony to Risk Tier (Tier 1 = 1-line PR rollback note; Tier 2–3 = optional `docs/templates/ops-telemetry-template.yaml` + `docs/templates/shipment-manifest-template.md`).

## 1. Vendor-Neutral Observability (`L6A`)
Instrument once using open standards so monitoring backends stay swappable:
- **Structured Logging:** JSON lines with timestamp (UTC), level, service/version, event code, and **correlation/trace ID**. Scrub all `RED` data (secrets, tokens, credentials, unnecessary PII) before emitting.
- **Health Probes:** Separate `liveness` (process alive, no external deps) from `readiness` (required deps reachable, safe to accept traffic).
- **OpenTelemetry Semantic Conventions:** Use official SemConv `1.46.0` (`https://opentelemetry.io/docs/specs/semconv/`) for traces, metrics, logs, and resource attributes.
  - *AI / GenAI spans & metrics:* Moved to `https://github.com/open-telemetry/semantic-conventions-genai` and currently **Development status (unstable)** — explicitly pin the `schema_url` version in telemetry configs so upstream revisions do not silently break dashboards/alerts.
- **Alerting, SLOs & Ownership:** Never invent fictional SLOs; derive alerts from real user impact (error rate, latency, saturation, queue lag, failed health checks, token/cost spike). Assign a named metric owner and link every paging alert to a concrete runbook step.
- **AI / Production Drift Signals:** Track user feedback (thumbs/overrides/escalations), regression-trace capture, schema-validation failures, refusal/fallback rates, and input/output distribution shifts.

## 2. Fault Tolerance & Resilience (`L6A`)
Design failure boundaries explicitly — never rely on infinite waits or blind retries:
- **Explicit Timeouts:** Every network, disk-IPC, subprocess, and model/tool call sets a bounded timeout matching caller budgets.
- **Bounded Retries with Backoff + Jitter:** Retry *only* transient errors on **idempotent** operations; cap attempts and surface exhaustion loudly.
- **Circuit Breakers & Bulkheads:** Isolate slow/failing downstreams with concurrency limits, shedding, and graceful degradation (fallback output, cached read, or explicit `UNAVAILABLE` error).
- **Rate Limits & Graceful Shutdown:** Protect shared endpoints and budgets with per-caller limits; trap termination signals to stop intake, drain in-flight work within timeout, flush telemetry, and close handles cleanly.

## 3. Reproducible Release & Supply-Chain Engineering (`L6B`)
- **Reproducible Builds:** Pin runtime, package lockfiles, container digests, and build inputs; verify clean-environment build & smoke test.
- **Least-Privilege CI/CD:** Default workflow `permissions: contents: read`; pin third-party actions to full 40-char commit SHAs; download runtime scanners into temp dir with SHA-256 verification; pass event data via `env:`, never direct shell interpolation.
- **Provenance & Supply Chain:** Target **SLSA `v1.2`** (`https://slsa.dev/spec/v1.2/`) build provenance levels (`L1`–`L3`) appropriate to artifact distribution; attach SBOM/SPDX license bundle and checksums for released binaries/packages.
- **Config & Secrets Hygiene:** Ship `.env.example` with non-secret placeholder keys and required descriptions — never real credentials or defaults that fail open.
- **Zero-Downtime Migration & Rollback Runbook:** Document exact pre-flight backup, rollout order, verification probe, stop/abort criteria, **exact tested rollback commands**, and irreversible data effects (reverting code never auto-reverts mutated data).
- **Operator Docs & Changelog:** Update `CHANGELOG.md` (Keep a Changelog + SemVer) and operator `README.md` with install, run, health check, common failure modes, and escalation contacts.
