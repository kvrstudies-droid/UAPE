# Instructions for the Google Antigravity (Arena) developer agent — UAPE

**Date:** 2026-12-28 — **rev 4** (rev 3 + review corrections: §2.1.3 reworded — PR #77 has no inline review threads; dates in this document are IST, UTC+5:30, while commit timestamps are UTC. Round-2 verification unchanged: schema harness 20/20, Phase 2 tests 8/8, CI 6/6 on `70621c7`)
**Issued by:** Owner-directed independent governance review (MoE panel + FDE operating model)
**Authority:** `AGENTS.md` and `.agents/skills/repo-governance/SKILL.md` v4.0 remain the operating authority. This document adds agent-specific instructions; it replaces nothing and authorizes no commits by itself.
**Applies to:** All work on `kvrstudies-droid/UAPE` by the Antigravity/Arena coding agent.
**Status:** The facts in §1–§2 are API-verified against the repository as of 2026-12-28 (PR get/commits/files/check-runs/reviews; schema harness 20/20; head schema blob `6bbe1f93` SHA-verified; full `tests/test_design_engine_phase2.py` executed locally at head — **8/8 passed**, deps installed: `pyyaml`, `markdown-it-py`, `mdit-py-plugins` + transitive modules). Do not edit §1–§2 without a new verification round.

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

## 1. Verified repository state (rev 4 — 2026-12-28, API-verified; independently re-verified at rev 4 — schema blob `6bbe1f93` recomputed byte-identical, schema harness 20/20 re-run, Phase 2 tests 8/8 re-run)

- `main` @ `b4cedc943df2424f0ff0d58284d3bd1b72f68df9` (unchanged since rev 1):
  - PR #76 **merged** — Phase 0 publication (roadmap, PR #74 remediation plan, Phase 0 evidence record).
  - PR #73 **merged** — CE-1.0.0 colour engine (ADR-0015), by owner 2026-12-27T12:32Z.
- **PR #77 open** (ADE-1.0.0): head `70621c7ef37b5079e8e34e0eaa2947611e27f31e` on `arena/71fec5d4-uape`, base `main` @ `b4cedc9`. **8 files, +1561/−14, 8 commits** — Phase 1 (ADR-0016 + contract + schema) **and** Phase 2 (typed IR in `schema.py`, `design_engine.py`, `markdown_parser.py` `ade_typed` opt-in, `tests/test_design_engine_phase2.py`). Head commit `70621c7` is the fix commit addressing review findings (claimed F1/F2/F3/F6/F7 — verified, see §2). CI on head: 6/6 checks green ([run 52158519607](https://github.com/kvrstudies-droid/UAPE/actions/runs/52158519607) / [run 52158514351](https://github.com/kvrstudies-droid/UAPE/actions/runs/52158514351)).
  - Governance round 1 (COMMENT, findings **F1–F8**) at `df93b2c`: [pullrequestreview-6523222752](https://github.com/kvrstudies-droid/UAPE/pull/77#pullrequestreview-6523222752). Round 2 verification of `70621c7`: [verification comment](https://github.com/kvrstudies-droid/UAPE/pull/77#issuecomment-8128926634) + [round-2 COMMENT review](https://github.com/kvrstudies-droid/UAPE/pull/77#pullrequestreview-6523403052) (2026-12-28). **No APPROVED review exists at `70621c7` — merge gate unchanged.**
- **PR #74 open** (Studio hardening + Tauri shell): **HOLD** — 3 Critical + 7 Important findings; remediation plan on main (`docs/superpowers/plans/2026-12-27-pr74-reconciliation-remediation-plan.md`).
- Tracking issues: [#75](https://github.com/kvrstudies-droid/UAPE/issues/75) (roadmap execution) · [#78](https://github.com/kvrstudies-droid/UAPE/issues/78) (ADE-1.0.0 findings + Phase 3–5 gates — **your primary checklist**).

## 2. Round-2 verification — findings status after `70621c7` (2026-12-28, all API-verified)

| Finding | Claim in the `70621c7` handoff | Verdict | Evidence / residual |
|---|---|---|---|
| **F1** PR metadata | Title/body updated to cumulative 8-file scope | **Closed** | Title `feat(ade): Phase 1 contract (ADR-0016) & Phase 2 typed IR / classifier`; body declares 8 files / +1561−14 / 8 commits vs `b4cedc9` — matches `get_files`/`get_commits` exactly |
| **F2** Plan status | Header reconciled with recorded authorization | **Closed** (residual R1) | Header now states Phase 1+2 under owner authorization 2026-12-27T18:17:15Z; **R1:** plan §8 execution table row 4 still reads "Not started" for Phase 2 — fix in the next docs commit |
| **F3** Byte-identity test | `test_default_path_byte_identity` added | **Closed at type level** (residual R2) | Fixture covers `$$…$$`, fenced code, `[Q1.]` MCQ, `**Note:**`, `Source:`, end-of-doc promo; asserts default ≡ `ade_typed=False` and no ADE-only node types on the default path. **Executed locally at head: passes (8/8 file run)**; green in CI. **R2:** upgrade to a pinned golden-baseline bytes/SHA-256 drift test at Phase 3 (§3) |
| **F4** Report format | Cumulative scope declared in handoff | **Closed** (process) | The `70621c7` handoff declared cumulative scope + explicit "Skipped / not checked" — §4 format remains mandatory |
| **F5** Operator docs | Deferred to Phase 3 wiring | **Open** (as declared) | Document parse-time fail-closed `ADE-MCQ-001` under `ade_typed=True` in operator docs at Phase 3 |
| **F6** Promotion window | `test_promotion_window_negative_control` added | **Closed** | Real assertion: promo heading + link list followed by a trailing block stays `[heading, list, paragraph]` (not classified as promotion); **executed locally at head: passes (8/8 file run)** |
| **F7** Schema coupling | `if/then` added to `design-engine-1.0.0.schema.json` | **Closed** | Independently re-validated with jsonschema 4.26.0 Draft 2020-12: **20/20** (7 positive + 13 negative), including print+`GradientSpec` rejected, print+`surface_mode:"dark_vibrant"` rejected, the round-1 evidence instance (print+gradient+dark_vibrant) now rejected, and print+`gradient: null` still accepted |
| **F8** Approval trail | "ready for your formal APPROVED review & merge" | **Open — owner action** | One DISMISSED review; governance round 1 COMMENT; **no APPROVED review at `70621c7`. The agent does not merge.** |

### 2.1 What you still owe on PR #77 (small, docs-level — do before requesting review)

1. Fix plan §8 execution-table row 4 disposition (Phase 2 is implemented in this PR at `70621c7`; rows 2–3 say "Done" — make row 4 consistent). (R1)
2. Remove the literal `UNVERIFIED` marker line from the top of the committed plan document (`docs/superpowers/plans/2026-12-27-automatic-design-engine-plan.md`). Status markers belong in handoff reports, not in committed normative documents.
3. Post one consolidated reply in the PR conversation mapping findings F1–F8 to the `70621c7` fix commit (or a written disposition per finding). Note: PR #77 has **no inline review threads** — governance rounds 1–2 were body-only reviews ([`6523222752`](https://github.com/kvrstudies-droid/UAPE/pull/77#pullrequestreview-6523222752), [`6523403052`](https://github.com/kvrstudies-droid/UAPE/pull/77#pullrequestreview-6523403052); API-verified 2026-12-28) — so there are no inline threads to reply to or resolve. Do not resolve anything by assertion.
4. CI is already green on `70621c7` (6/6; runs 52158519607 / 52158514351). Keep it green on any further push, then request the owner's formal review. **You do not merge.**

## 3. Phase 3 preparation (only after PR #77 is approved and merged)

Implement per plan §5.2/§6 with these exit gates, each as a named test:

| Gate | Test / evidence |
|---|---|
| Token resolver stdlib-only | AST import-control test (CE pattern) |
| `PageGeometry` single truth | exact `usable_w_pt × usable_h_pt` for a4/a5/letter/legal/mobile + custom |
| Deterministic scale | 0.25pt grid snap; monotonic title → heading → subheading → body → caption |
| Telugu leading | optical compensation control at `lang=te` |
| Proportional table widths | content-aware `column_widths` test vs `1fr` baseline |
| Golden-baseline byte identity (R2) | pinned pre-ADE baseline bytes/SHA-256 drift test — upgrades the F3 type-level control |
| Operator docs (F5) | parse-time fail-closed `ADE-MCQ-001` under `ade_typed=True` documented for operators |
| Digital gradients | 4.5:1 WCAG **negative** control (fail closed) |
| Promotion seam | `link_extraction`/`import_pipeline` traversal test (INV-024) |
| Plan determinism | `plan_reproducible_bytes` |
| Schema parity | token-set parity + drift test |

Machine-schema note: jsonschema Draft 2020-12 validation is **mandatory** in every handoff report. Current bar: **20/20** (rev 2, 2026-12-28; `check_schema` valid; 7 positive + 13 negative incl. the `media_target=print` coupling both ways). Any schema edit re-runs the full matrix — `python3 json.load` alone is not validation.

## 4. Mandatory handoff-report format (unchanged; the `70621c7` handoff is the compliant example)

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

- No claim that Phase 3/4/5 are authorized by this document; they gate on PR #77 being approved and merged by the owner.
- F3 is closed at **type level**; golden-baseline byte equality is a Phase 3 gate (R2).
- The 20/20 schema validation covers structure only, not colour resolution: the 4.5:1 WCAG gradient negative control is a Phase 3 gate.
- No claim of print/PDF/A conformance for gradients: `gradient.linear(...)` under PDF/A-2u (verapdf) is still probe-gated (Phase 4).

---

Skipped / not checked (rev 4): byte-identity of rendered PDF output (requires a pinned Typst render probe; gated at Phases 3–4) · Residual risk: **F8 — no APPROVED review at head `70621c7`**; residuals R1 (plan §8 row 4) and R2 (golden baseline) recorded above; merge authority stays with the human owner.