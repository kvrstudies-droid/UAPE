---
name: execution-physics
description: "Governs runtime execution profiles, immutable-to-mutable prompt prefix ordering, append-only State Delta blackboards, rolling compaction, rate-limit backoff, and anti-loop escalation across local and remote AI runtimes."
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Execution Physics & Anti-Bloat Protocol (`execution-physics`)

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and the 3-Class Data Wall override this skill. Vendor/model/engine mappings live exclusively in `PROVIDER-APPENDIX.md`.

## 1. Four Abstract Runtime Execution Profiles
Never assume unlimited parallel agents, infinite context, or separate model weights per role:

| Profile | Runtime Shape | Concurrency & Pacing | Context / Cache Discipline |
|---|---|---|---|
| **`Profile-A`: Local-Bounded** | Single shared-weight local checkpoint, bounded memory/VRAM | Sequential or tightly bounded micro-batch (`N <= 4`), rotating `ACTIVE_ROLE` at tail | Keep quantized KV cache / prefix stable; avoid loading separate weights per role |
| **`Profile-B`: Rate-Limited-Remote** | Capped/shared remote API or free tier | `N <= 2` staggered (`~1.5s`); on HTTP `429`/`503`, backoff `2s -> 4s -> 8s` and drop to `N = 1` | Conservative window cap (e.g., `16K` tokens); early compaction (e.g., `10K` tokens) |
| **`Profile-C`: Full-Harness** | Full agentic CLI/IDE/CI with file, test, and subagent tools | Sequential default; parallel read-only tasks *only* when independent and quota allows | Re-read Git/durable specs after compaction; keep standing instructions lean |
| **`Profile-D`: Small-Context-Chat** | `8K–16K` offline or copy-paste chat interface | Single atomic turn (`N = 1`) | Load `AGENTS-MICRO.md`; pass one concrete task slice and exact file excerpt |

## 2. Four-Tier Immutable-to-Mutable Prompt Prefix Topology
Order every inference prompt strictly from least-mutable to most-mutable so any local or remote prefix-caching engine maximizes cache reuse:

1. **Tier 1 — Immutable Charter:** Standing rules, role catalog, evidence rules, and delta schema. *Forbidden:* timestamps, UUIDs, turn counters, or dynamic role text.
2. **Tier 2 — Immutable Project Seed:** Problem statement, constraints, target platforms, and initial repository layout. Fixed for the stage.
3. **Tier 3 — Append-Only Artifact Blackboard:** Chronological ratified gate outputs and compact State Deltas. Never edit or reorder prior blocks until a compaction checkpoint runs.
4. **Tier 4 — Mutable Tail Directive:** Injected strictly in the final tokens: `ACTIVE_ROLE`, `ACTIVE_GATE` (`G1`–`G6`), `ACTIVE_LENS` (`L0`–`L6C`), `ATOMIC_OBJECTIVE`.

## 3. Compact State Delta Protocol
Write blackboard updates using `docs/templates/state-delta-template.yaml` (keep summaries terse — link to files instead of pasting whole specs):

```yaml
gate: <G1..G6>
role: <canonical-role-name>
lens: <L0..L6C>
status: <PROPOSED|APPROVED|VETOED|RISK_ACCEPTED|VERIFIED|BLOCKED>
artifact_id: <e.g., FRM-01, EVID-02, ADR-03, DIFF-04, TEST-05>
doc_citations:
  - <Library/Standard vX.Y — Official URL (YYYY-MM-DD)>
summary: |
  <Concise rationale, unified diff summary, or verbatim exit-code receipt>
blocking_issues: <none | exact defect blocking progression>
next_role: <next canonical role>
```

## 4. Rolling Compaction, Anti-Loop & Deterministic Judges
- **Rolling Compaction:** When Tier 3 nears the active profile's cap (e.g., `24K` tokens local, `10K` tokens rate-limited remote), freeze Tier 3, distill superseded drafts and resolved `VETOED` turns into one `RATIFIED_CHECKPOINT_vN` entry, and preserve only active gate artifacts. After compaction, **re-read Git (`git status`, `git diff`, `HANDOFF.md`) as ground truth** — never trust chat memory.
- **Anti-Loop Circuit Breaker:** If any gate bounces between roles **`>3` times** without new verified evidence (new official doc, new test receipt, or changed constraint), **STOP** and escalate the exact conflicting trade-off to the human Owner.
- **No Conversational Judge Agents:** Gate progression requires deterministic receipts only — verified official-doc citations, schema/validator checks, passing exit codes, CVE/secret scans, or explicit human Owner approvals (`RISK_ACCEPTED`). Prose confidence scores never unlock a gate.
- **Handoff Hygiene:** Before hitting a quota ceiling or switching profiles/archetypes, run `.agents/skills/handoff/SKILL.md` and commit WIP on the feature branch (never `main`, never `RED` secrets).
