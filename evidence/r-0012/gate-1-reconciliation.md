# Gate 1 — ADR-0010 reconciliation (from authoritative records, not from prompt)

Date: 2026-12-18 · Workspace: `/home/REDACTED/UAPE`, branch `arena/e2fdb779-uape`, HEAD `f8f35a7`-era worktree (tree = `66a23ff` for all ADR files).

## Method

Read the tracked authoritative file `docs/adr-0010-second-pass-selective-adoption.md`
(573 lines, restored by recovery merge `950defd`, identical to the amended delivery
`66a23ff`) plus its evidence directory `evidence/adr-0010/`. Nothing was recreated from
conversation memory or prompt text.

## Reconciliation result — NO CHANGES REQUIRED

| Check | Authoritative record | Result |
|---|---|---|
| Status | line 3: "Status: PROPOSED — not accepted. No designated ADR approver exists…" | preserved verbatim; still PROPOSED |
| Dispositions | §1 summary: **adopt-proposed 1 (#10) · reject 1 (#5) · defer 8 (#1–4, #6–9)**; §3 table rows 1–10 | matches delivery `66a23ff` and session record (1/1/8) |
| Gate HOLD amendments | header amendment block; §1 amendment note; §3.1 narrowed controls + offline-evidence note; Item 9 → DEFER (licence/policy clearance conditions); Item 10 → PROPOSED independently, decoupled from item 9 | all present |
| Implementation gate | §8: "Implementation plan (Phase 3) — FORBIDDEN until ADR-0010 accepted" | present; binding |
| Evidence references | `evidence/adr-0010/00-baseline.md`, probes, logs | present in tree (merge `950defd`) |
| Forbidden equivalences / claim ceilings | amendments list (merge ≠ acceptance; validator pass ≠ complete accessibility; etc.) | present |

## Consequence

ADR-0010 content is preserved as delivered. No rewrite, no renumbering, no status change.
Acceptance still requires an explicit approver record; merge ≠ acceptance. Until then the
gated phrase applies to production work: **EVIDENCE EXECUTED — PRODUCTION IMPLEMENTATION GATED**.

Pre-gate work may add research/draft-ADR/probe/log/evidence only (this note and the two
draft ADRs below are of that class). Production source, existing tests, CI, dependency
constraints, the Typst pin, goldens, and showcase remain untouched.
