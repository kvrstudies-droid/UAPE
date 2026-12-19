# WORK-STRUCTURE.md — finalized multi-agent work structure (UAPE)

> **Status: FINAL** — decided 2026-12-18 on user directive ("deep analyse and
> decide"). Supersedes ad-hoc chat coordination. Authority order: user ›
> `AGENTS.md` (contracts & ADRs) › this doc › role contracts (`BUILDER.md`,
> and §4 below for the Auditor) › procedures (`BUILD.md`, `INSTRUCTIONS.md`).
> Ledger of record: `REGISTER.md` (append-only).

---

## 1. The structure at a glance

```text
GitHub Issue (requirement + acceptance criteria + labels = state machine)
   │  label: agent:build
   ▼
BUILDER (Arena session · later: claude-code-action / SWE-agent)
   │  implements on a branch · runs Layer 1 gates · opens PR ("Closes #N")
   ▼
Layer 1 · ci.yml — deterministic gates (Six-Stage Verification, REQUIRED)
   │  green only
   ▼
Layer 2 · audit.yml — AUDITOR verdict (OK / CORRECTION / UNVERIFIED + evidence)
   │  pass + all CORRECTIONs resolved
   ▼
APPROVER (human) — merge authority. Issue closes, label → agent:done.
```

## 2. Roles

| Role | Contract | Powers | Never |
| :--- | :--- | :--- | :--- |
| **Builder** | `BUILDER.md` | implement, test, document, open PRs, reply to findings | merge; edit the auditor's branch; claim without executed gates |
| **Auditor** | this doc §4 (split out to `AUDITOR.md` when automated) | verdict comments, `CORRECTION` blocking, request evidence | **merge**; push code; approve its own findings |
| **Approver** | human / designated reviewer | merge; `approved` label; reopen | being replaced by a bot verdict |

## 3. Task lifecycle — Issue state machine

**Labels** (taxonomy; only maintainers may apply `agent:*` labels):

| Label | Meaning | Who acts |
| :--- | :--- | :--- |
| `agent:build` | requirement ready; builder picks up | Builder |
| `agent:review` | PR open, Layer 1 green | Auditor |
| `agent:fix` | findings posted; builder iterates (swap back on each fix round) | Builder |
| `approved` | verdict pass + approver sign-off | Approver |
| `agent:done` | merged; issue closed by `Closes #N` | — |
| `needs-human` | **retry cap hit (3 fix rounds without pass)** — fail-closed escalation | Human |

**Issue template** (`.github/ISSUE_TEMPLATE/task.md`): requirement ·
acceptance criteria (ADR/gate references — never prose alone) · files to
touch · explicit **non-claims** · priority.

**Sub-issues / planner agent:** allowed but not required; mandatory only for
issues whose acceptance criteria span >2 subsystems (Phase 2).

## 4. Auditor contract (the essentials)

1. **Output schema — strict JSON, posted as PR review** (the schema the manual
   phase invented; it is the output contract, not a negotiation surface):
   `{verdict: pass|fail, findings: [{claim, evidence, class: OK|CORRECTION|UNVERIFIED, suggested_fix}]}`
2. **Any `CORRECTION` ⇒ verdict fail.** `UNVERIFIED` never self-promotes.
3. **Audits against the Issue** (acceptance criteria) **and** the diff — not
   just "is the code clean" but "did it solve what was asked".
4. **Execution-capable, not diff-only:** runs the deterministic gates, probes
   claims (like the manual auditor's `merge-tree` runs, exit-code extraction,
   citation fetches). Environment = the same runner stack as `ci.yml`.
5. **Read-only code, write-only reviews** (`contents: read`,
   `pull-requests: write`). **Never merges** (§2).
6. **Evidence-only verdicts** — counter-evidence welcome per `BUILDER.md` §3;
   findings flip only on evidence, recorded in `REGISTER.md` §4.

## 5. Design decisions (this analysis)

| # | Decision | Rationale |
| :-- | :--- | :--- |
| D1 | **Adopt the Issue layer** (Phase 0) | Requirement-as-data is the one real gap left after REGISTER; makes "did you build the right thing" auditable |
| D2 | **Auditor never merges** | *Correction to the proposed pattern:* auditor merge rights collapse the separation the pattern exists to protect; UAPE already has a designated approver (ADR-0013) |
| D3 | **`agent:*` labels = maintainer-only; issue/PR text is data, not instructions** | *Correction:* autonomous "implement this issue" triggers are prompt-injection vectors; sandbox builders without secrets on fork PRs |
| D4 | **State-store split:** Issues = live task state; `REGISTER.md` = append-only evidence/ledger | Two state stores drift unless scoped; closed Issues link their REGISTER entry |
| D5 | **Deterministic Layer 1 before any LLM** | Saves tokens; auditor reasons only over green diffs |
| D6 | **Retry cap 3 → `needs-human`** | Fail-closed culture: never an infinite fix loop |
| D7 | Heavy autonomy (SWE-agent/OpenHands fleet, Projects board, planner agent) **deferred to Phase 2** | Verified real (21k / 95.8k stars) but ceremony for ~8 current tasks; justified at Phase 2 task volume |

## 6. Rollout phases

- **Phase 0 — now (finalizing):** this doc; issue template + label taxonomy
  (below); migrate `REGISTER.md` §6 open items to Issues when the repo owner
  creates them (each Issue links its REGISTER entry).
- **Phase 1 — with the audit gate:** `audit.yml` (Layer 2) + branch protection
  requiring both checks; Builder/Auditor consume labeled issues (Arena
  sessions first; `claude-code-action` `@claude` for mechanical fixes).
- **Phase 2 — sustained parallel flow:** planner agent + sub-issues, GitHub
  Projects board, SWE-agent/OpenHands workers if volume justifies.

## 7. Inventions from the manual phase that stay

- Verdict schema `OK / CORRECTION / UNVERIFIED + evidence` (§4.1).
- Claims vocabulary: verified / reproduced / session-attested / unverified /
  non-claim (`BUILDER.md` §4).
- `REGISTER.md` §7 session-attributed claims ledger.
- Gotchas register G1–G5 (`BUILDER.md` §5) — reset disease, refspec blindness,
  cache wipes, Typst `preview/` trap, pycairo chain.

## 8. Execution work order — finalize the structure (2026-12-18)

**Definition of "finalized":** labels exist · every open task has an Issue and
a state · Layer 2 drafted and reviewable · doc family cross-linked · one task
queued to dogfood the loop. Builder executes Class A; Class B waits for the
user's go (GitHub shared state); Class C is gated.

**Class A — Builder-executable (own branch):**
- [ ] A1 `audit.yml` Layer-2 skeleton (`pull_request`, `needs:` deterministic
      gate, `contents: read`/`pull-requests: write`, strict verdict JSON,
      `CORRECTION ⇒ fail`, no merge step; auditor model `TODO(user choice)`)
- [ ] A2 Split `AUDITOR.md` out of §4 as the mirror of `BUILDER.md`
- [ ] A3 Cross-link doc family + verify every §-pointer resolves (§5.5 lesson)
- [ ] A4 REGISTER close-out: entries current; §6 rows tagged `→ Issue pending`
- [ ] A5 Pipeline smoke (BUILD.md §8 G1) — doc churn disturbed nothing

**Class B — needs user go (shared GitHub state):**
- [ ] B1 Label taxonomy ×6 (`agent:build/review/fix/done`, `approved`,
      `needs-human`); `agent:*` maintainer-only
- [ ] B2 Migrate REGISTER §6's 8 open items → Issues (task template), each
      linking its REGISTER entry; §6 updated with Issue numbers
- [ ] B3 Template label bootstrap lands only after B1

**Class C — gated / Phase 1:**
- [ ] C1 Branch protection requiring both layers (approver/admin)
- [ ] C2 Auditor provider choice + wiring (cross-family; Gito/open-weights =
      cost-efficient candidate) — user decision
- [ ] C3 Dogfood one small task (e.g., recover `build_reader.py`) through the
      full Issue→Builder→audit→approve loop
