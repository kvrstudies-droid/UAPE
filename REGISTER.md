# REGISTER — two-session coordination ledger (UAPE)

> **Purpose:** the single up-to-date source of truth for the parallel work of
> session `e16c3fb8` (docs/driver, branch `arena/e16c3fb8-uape`) and session
> `e2fdb779` (evidence/audit, branch `arena/e2fdb779-uape`).
>
> **Rules (all sessions):**
> 1. **Append-only.** Corrections are *new entries*, never rewrites or deletes.
> 2. Every entry is attributed: `date · session · action · ref · status`.
> 3. File owner: session `e16c3fb8` (canonical content home). The other
>    session contributes entries in its verification reports; the owner folds
>    them in. If a future session writes here directly, prefix entries with
>    your session id and append only.
> 4. If both sessions ever share one branch (requires a re-pointed branch
>    note from the user), this register also serves as the **writer token**:
>    the session named in §1 "current writer" is the only one that commits;
>    the other reports and waits.

---

## 1. Branch registry

| Branch | Session | Tip | Purpose | Status |
| :--- | :--- | :--- | :--- | :--- |
| `arena/e16c3fb8-uape` | e16c3fb8 | `c701633` | Canonical docs + driver + register (BUILD.md Rev 2.1, INSTRUCTIONS.md, scripts/, import/) | active |
| `arena/e2fdb779-uape` | e2fdb779 | `48bd8dc` | Evidence + proposals + Rev 1 doc import (audit evidence of what was verified) | active, **approver gate open** at `73e710d` |
| merge base | — | `73e710d` | ADR-0013 gate commit | frozen |

**Current writer:** `e16c3fb8`. **Sister-branch visibility gotcha:** each
sandbox's `remote.origin.fetch` refspec is narrowed to its *own* branch —
plain `git fetch` never shows the sibling. Use `git ls-remote origin` or an
explicit-refspec fetch (discovered 2026-12-18 by e2fdb779).

## 2. Environment gotchas register

| # | Gotcha | Disposition |
| :-- | :-- | :-- |
| G1 | **Inter-turn reset disease**: local HEAD resets to branch base between turns; commits survive only on the remote | Repair = `git fetch` + soft-reset onto `origin/<own branch>` (superset tree), never touch the sister's ref. Hit by e16c3fb8 ×2, e2fdb779 ×3 |
| G2 | Narrow fetch refspec hides the sister branch | `git ls-remote origin` for ground truth |
| G3 | `.venv`, `.cache/` (pip, Typst, cairo prefix), `/tmp` mirrors wiped on reset | Rebuild recipes: BUILD.md §5 + §10.4 (no-root cairo) + §6 (Typst cache seeding) |
| G4 | `packages.typst.org` unreachable in allowlisted sandboxes | Seed `~/.cache/typst/packages/preview/` from GitHub `typst/packages` (namespace dir `preview/` is mandatory — silent-ignore trap) |
| G5 | pycairo has no Linux wheels | `libcairo2-dev pkg-config python3-dev` or the §10.4 field recipe |

## 3. Work log (append-only)

| # | Date | Session | Action | Ref | Status |
| :-- | :--- | :--- | :--- | :--- | :--- |
| 1 | 2026-12-18 | e16c3fb8 | INSTRUCTIONS.md (operating instructions, green-suite verified) | `b373c81` | done |
| 2 | 2026-12-18 | e16c3fb8 | BUILD.md Rev 1 (FDE build guide, MoE, 18 citations) | `39e5a71` | done |
| 3 | 2026-12-18 | e2fdb779 | Verbatim doc import + provenance (audit baseline) | `48bd8dc` | done |
| 4 | 2026-12-18 | e2fdb779 | Audit round 1: 9-row claim audit + bucket table; found E14 mischaracterization, 7b, Row 4, E5/E9/E16 defects | report in chat | done |
| 5 | 2026-12-18 | e16c3fb8 | Rev 2: audit corrections + §8B import-folder pipeline + driver + demo content (317×2 re-verified, byte-identical PDFs, CWC tamper control) | `3165a92` | done |
| 6 | 2026-12-18 | e2fdb779 | Audit round 2: Rev 2 verification; 1 correction (§5.5→§8B.5) + 3 nits; F-citations spot-checks | report in chat | done |
| 7 | 2026-12-18 | e16c3fb8 | Rev 2.1: all round-2 findings fixed (x-ref, archive race, exit 3, gitignore processed/, F9 dropped → F3/F4); F1–F8 all live-verified | `c701633` | done |
| 8 | 2026-12-18 | e2fdb779 | Independent verification of `c701633`: 6/6 fixes confirmed, exit contract live-tested, merge-tree = 2-file add/add conflict only, F1–F8 confirmed ×2, F9 dead ×3 | report in chat | done |
| 9 | 2026-12-18 | e16c3fb8 | REGISTER.md created (this file); de-confliction protocol active | `0734378` | done |
| 10 | 2026-12-18 | e16c3fb8 | BUILDER.md — Builder role contract (loop, reply contract, claims vocabulary, gotchas, DoD) | `4d59d0d` | done |
| 11 | 2026-12-18 | e16c3fb8 | WORK-STRUCTURE.md — finalized 4-layer/3-role structure (Issue state machine adopted as Phase 0; auditor-never-merges + label-authority corrections; state-store split) + issue template | `76c3002` | done |
| 12 | 2026-12-18 | e16c3fb8 | Work order issued: finalize work structure (Class A builder-executable A1–A5; Class B needs user go B1–B3; Class C gated C1–C3) — WORK-STRUCTURE.md §8 | this commit | issued |

## 4. Findings register (audit → disposition)

| Finding | Raised by | Disposition | Ref |
| :--- | :--- | :--- | :--- |
| E14: #8207 merged 2026-07-17 (post-v0.15.1) — "lone dissenter" framing wrong | e2fdb779 | FIXED in Rev 2 (§13.3 + appendix) | `3165a92` |
| 7b: ADR enumeration (0001 = ingestion-contract-decision.md; no 0009) | e2fdb779 | FIXED in Rev 2 | `3165a92` |
| Row 4: package phrasing (build surface ≠ master.typ alone) | e2fdb779 | FIXED in Rev 2 (§6) | `3165a92` |
| E5 (403 URL) / E9 (Java list source) / E16 (#9152 closed-as-dup) | e2fdb779 | FIXED in Rev 2 (appendix) | `3165a92` |
| §5.5→§8B.5 broken x-ref | e2fdb779 | FIXED Rev 2.1 | `c701633` |
| `import/processed/` untracked-snowball | e2fdb779 | FIXED Rev 2.1 (gitignored, local-only) | `c701633` |
| exit-1 label broader than doc | e2fdb779 | FIXED Rev 2.1 (exit 3 = unexpected error; live-tested) | `c701633` |
| `--archive` hot-folder race | e2fdb779 | FIXED Rev 2.1 (archives only consumed files) | `c701633` |
| F9 dead (docufi, http+https ×3) | both | DROPPED; re-cited F3/F4 | `c701633` |
| F1–F8 citations | both | ALL live-verified independently by both sessions | — |
| 317-passed claim | e2fdb779 (was UNVERIFIED) | RE-EXECUTED on second rebuilt env; still session-attested for e2fdb779's env | `3165a92` |

## 5. Decisions & protocol (active)

**Work structure: `WORK-STRUCTURE.md` (FINAL 2026-12-18)** — 4 layers
(Issues → Builder/PR → deterministic ci.yml → audit.yml) + 3 roles
(Builder/Auditor/Approver); Issues = task state, REGISTER = evidence.

1. **Canonical content home** = `arena/e16c3fb8-uape`. No doc re-imports to the
   sister branch (her Rev 1 import stays as audit evidence).
2. **File ownership**: doc/driver/register changes → e16c3fb8 only. e2fdb779 =
   evidence + proposals + chat-reported findings.
3. **Never** reset/force-push/rebase the sister's ref. Repair loops stay local.
4. **Merge recipe (approver, gate open)**: merge `e16c3fb8` first, then
   `e2fdb779`; resolve the `BUILD.md`/`INSTRUCTIONS.md` add/add conflict by
   **taking the `e16c3fb8` side** (e2fdb779's provenance headers remain
   recoverable from `48bd8dc`). Confirmed via `git merge-tree`: exactly these
   two files, nothing else.

## 6. Open items register

| Item | Owner | Gate class | Note |
| :--- | :--- | :--- | :--- |
| Relocate `.cache/showcase/build_reader.py` → `scripts/` | e16c3fb8 | 🔒 blocked (gate tooling) | file lost in reset disease; needs recovery/reconstruction |
| Pin-lock the five Typst packages | e16c3fb8 | 🔒 blocked (pins) | — |
| CI caches (pip + Typst) | e16c3fb8 | 🔒 blocked (CI) | — |
| Strict-QA evidence bundle on deployment host | ops | ✅ safe | ADR-0012 provenance rule applies |
| TOC/footnotes/bib template wiring | e16c3fb8 | 🔒 blocked (product + baselines) | trigger: content requirement |
| R-FA-8.2 PDF/UA-1 canary run | e16c3fb8 | ✅ run / 🔒 adopt | needs pinned verifier |
| Print-track watch (#3143/#6012/krilla #407) | both | ✅ watch / 🔒 code | quarterly re-check |
| `balanced`-columns re-probe | e16c3fb8 | ✅ probe / 🔒 pin bump | merged upstream, absent from pin |

## 7. Session-attributed claims ledger (not re-verifiable cross-env)

| Claim | Attested by | Evidence home |
| :--- | :--- | :--- |
| 317 passed / 1 skipped ×2 rebuilt envs | e16c3fb8 | this chat + Rev 2 addendum |
| PDFs `44fd9fa2…` (×2 byte-identical), `0ef17464…` | e16c3fb8 | Rev 2 addendum (`output/` gitignored) |
| CWC tamper → reject/exit 1 | e16c3fb8 | Rev 2 addendum |
| FA gate PASS / schema diff 0 / examples accept | e2fdb779 | audit report (round 1) |
| Exit contract 1/3 live-extracted-script test | e2fdb779 | audit report (round 2) |
