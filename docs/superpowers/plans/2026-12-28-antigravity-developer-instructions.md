UNVERIFIED

# Instructions for the Google Antigravity (Arena) developer agent — UAPE

**Date:** 2026-12-28
**Issued by:** Owner-directed independent governance review (MoE panel + FDE operating model)
**Authority:** `AGENTS.md` and `.agents/skills/repo-governance/SKILL.md` v4.0 remain the operating authority. This document adds agent-specific instructions; it replaces nothing and authorizes no commits by itself.
**Applies to:** All work on `kvrstudies-droid/UAPE` by the Antigravity/Arena coding agent.

## 0. Non-negotiable guardrails (repo law, phrased for the agent)

1. **Never merge any PR**, including your own. Never submit an APPROVED review.
2. **Never push to `main`**; never force-push or rewrite reviewed history.
3. Never change permissions, secrets, rulesets, or branch protection.
4. **ADR before code**: any contract semantic change (CWC/FA/LCC/VCC/CE/ADE) requires a separate owner-approved ADR before implementation.
5. **Fail closed**: unknown constructs raise named codes (`ADE-*`), never silently demote.
6. **Byte-identity default**: absent opt-in flags ⇒ legacy behavior, byte-identical output.
7. **Stdlib-only** for engine modules (CE-1.0.0 AST-controlled pattern); no new dependencies.
8. Every behavior claim carries evidence (test name, run link, SHA); green CI is necessary, not sufficient.
9. The owner's merge/approval/release authority is human and cannot be delegated to any agent, including you.

## 1. Verified repository state (2026-12-28, API-verified)

- `main` @ `b4cedc943df2424f0ff0d58284d3bd1b72f68df9`:
  - PR #76 **merged** — Phase 0 publication (roadmap, PR #74 remediation plan, Phase 0 evidence record).
  - PR #73 **merged** — CE-1.0.0 colour engine (ADR-0015), by owner 2026-12-27T12:32Z.
- **PR #77 open** (ADE-1.0.0): head `df93b2c` on `arena/71fec5d4-uape`, base `main` @ `b4cedc9`. **8 files, +1498/−14, 7 commits** — Phase 1 (ADR-0016 + contract + schema) **and** Phase 2 (typed IR in `schema.py`, `design_engine.py`, `markdown_parser.py` `ade_typed` opt-in, `tests/test_design_engine_phase2.py`). CI on head: 6/6 checks green ([run 52153595118](https://github.com/kvrstudies-droid/UAPE/actions/runs/52153595118) / [run 52153588782](https://github.com/kvrstudies-droid/UAPE/actions/runs/52153588782)).
  - Independent governance review (COMMENT, findings **F1–F8**) posted at head: [pullrequestreview-6523222752](https://github.com/kvrstudies-droid/UAPE/pull/77#pullrequestreview-6523222752). **No APPROVED review yet.**
- **PR #74 open** (Studio hardening + Tauri shell): **HOLD** — 3 Critical + 7 Important findings; remediation plan on main (`docs/superpowers/plans/2026-12-27-pr74-reconciliation-remediation-plan.md`).
- Tracking issues: [#75](https://github.com/kvrstudies-droid/UAPE/issues/75) (roadmap execution) · [#78](https://github.com/kvrstudies-droid/UAPE/issues/78) (ADE-1.0.0 findings F1–F8 + Phase 3–5 gates — **your primary checklist**).

## 2. Immediate tasks — PR #77 (in order, before any new work)

1. **F1** — Reconcile PR metadata. Suggested title: `feat(ade): ADE-1.0.0 contract + Phase 2 typed IR (ADR-0016)`. Body: cumulative scope table (8 files vs `b4cedc9`, additions/deletions, commit list), and remove the "No code changes — planning document only" claim.
2. **F2** — Fix the plan-document status line ("planning purpose only; no code is authorized") to reflect reality: Phase 1 contract + Phase 2 implementation, authorized by owner comment 2026-12-27T18:17:15Z ("PROCEED TO EXCUTE"), still subject to formal review.
3. **F3** — Add the Phase 2 exit-gate test the plan promises: `test_default_path_byte_identity` asserting `parse_markdown_to_ir(..., ade_typed=False)` (and the manifest variant) produce IR identical to the pre-PR baseline for fixtures containing `$$…$$`, fenced code, `[Q1.]` MCQ, `**Note:**` callout, `Source:`, and an end-of-doc promo section.
4. **F7** — Add schema `if/then`: `media_target == "print"` ⇒ `gradient` null and `surface_mode` `light` on tokens; keeps the WCAG/digital-only gate machine-checked (may defer to Phase 3 with owner disposition).
5. **F5/F6** — Add the PromotionNode detection-window negative control (heading must be within the last two blocks; anything else stays unclassified) and note the parse-time fail-closed behavior for operator docs.
6. Reply **inline** to each governance-review finding with either a commit link or a written disposition; do not resolve threads by assertion.
7. Re-run CI on the new head; then request the owner's formal review. **You do not merge.**

## 3. Phase 3 preparation (only after PR #77 is approved and merged)

Implement per plan §5.2/§6 with these exit gates, each as a named test:

| Gate | Test / evidence |
|---|---|
| Token resolver stdlib-only | AST import-control test (CE pattern) |
| `PageGeometry` single truth | exact `usable_w_pt × usable_h_pt` for a4/a5/letter/legal/mobile + custom |
| Deterministic scale | 0.25pt grid snap; monotonic title → heading → subheading → body → caption |
| Telugu leading | optical compensation control at `lang=te` |
| Proportional table widths | content-aware `column_widths` test vs `1fr` baseline |
| Digital gradients | 4.5:1 WCAG **negative** control (fail closed) |
| Promotion seam | `link_extraction`/`import_pipeline` traversal test (INV-024) |
| Plan determinism | `plan_reproducible_bytes` |
| Schema parity | token-set parity + drift test |

Machine-schema note: jsonschema Draft 2020-12 validation is now **mandatory** in every handoff report (the 2026-12-27 handoff skipped it; it was run independently on 2026-12-28 and passed **14/14** — keep it that way).

## 4. Mandatory handoff-report format (from your next message onward)

1. **Cumulative PR scope table** (all files vs base, +/-, added/modified) — never just the last commit.
2. Full commit list with SHAs.
3. Checks table with run links and head SHA.
4. Validations RUN vs SKIPPED (explicit; no silent skips), with commands.
5. "Skipped / not checked" + residual-risk paragraph.
6. Authorization reference (link the owner comment/issue that authorizes the work).
7. Explicit statement: "agent does not merge; approval pending".

## 5. Escalation rules

- CI red on your head → stop, report, fix; never stack new features on red.
- Contract semantics touch → stop, draft ADR, wait for the owner.
- Unsure about owner intent → ask in the PR (visible on GitHub), not in chat only.
- If a review finding looks wrong, answer with evidence (test, probe, SHA), never assertion alone.

## 6. Non-claims

- No claim that Phase 3/4/5 are authorized by this document; they gate on PR #77 merging.
- No claim that 6/6 green checks equal Phase 2 exit: **F3 (byte-identity probe) remains open**.
- No claim of print/PDF/A conformance for gradients: `gradient.linear(...)` under PDF/A-2u (verapdf) is still probe-gated.

---

Skipped / not checked: local clone and test execution of PR #77 head (API + patch review only) · Residual risk: findings F1–F3 unaddressed at time of writing; formal approval outstanding.
