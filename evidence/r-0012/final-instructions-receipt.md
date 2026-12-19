# Receipt — R-0011/R-0012 FINAL EXECUTION INSTRUCTIONS

Date: 2026-12-18 · Branch `arena/e2fdb779-uape` (Arena-assigned, active, clean at
`dc7adf0` before this commit; origin branch tip matched).

## 1. Source-of-truth alignment (items 1–7) — verified against committed files

| Instruction item | State on this branch |
|---|---|
| 1–2: builder branch = evidence-bearing source; no pre-change suite rerun for another checkout's missing venv | This session IS the builder session on the Arena-assigned branch; evidence files present (`git ls-files evidence/r-0012/`); **no rerun performed** |
| 3: not a production change; preserve lineage; no replayed cumulative diff; no branch switching/creation | Lineage intact (`3fd5d0c` → `950defd` recovery merge → `f8f35a7` → `9f4a18d` → `dc7adf0` → this commit); only additive evidence/draft commits for R-0012; no branch operations |
| 4: Gate 0 raw log = 317 passed, 1 skipped, 0 failed, 0 xfailed, 72.66 s; skip `tests/test_stage2_stem.py:212` (bwrap); cold/intermediate history retained; **PROBED in builder sandbox only** | Confirmed in `gate-0-review.md` + `logs/suite-run1/2/3.txt` |
| 5: manifest = version constraints; classification 1 local / 17 tooling / 2 probe-only / 38 app-test; AGPL `seenread`/`unshape` excluded from production lock | `manifest-classification.md`; exclusion named in ADR-0011 §2 |
| 6: pycairo exact local artifact; full hashes/inputs/ELF/ldd; four distinct wheel streams = non-bit-reproducibility; rebuild ≠ same wheel; RUNPATH-absoluteness portability caveat | `pycairo-artifact.md` |
| 7: baseline table 15 rows / 14 unique / 12 matched / 2 unavailable / 0 present-file mismatches; no regeneration; no rebuild claim; exact-path staging protecting uppercase runbook paths AND tracked lowercase `showcase/download/november_2026_showcase.pdf` | `baseline-hash-reconciliation.md`; staging rules restated there |

## 2. Governance (items 8–9) — gate REMAINS CLOSED

- ADR-0010: read on this branch, **PROPOSED and unchanged** (dispositions 1/1/8, HOLD
  amendments intact) — not recreated.
- ADR-0011 / ADR-0012: **PROPOSED drafts**, updated below, not accepted.
- **No designated repository approver is named; the earlier approval prompt was
  unanswered. "Be ambitious" is not an approval record.** → Production changes (Change A,
  Change B) are **not implemented**.

**EVIDENCE EXECUTED — PRODUCTION IMPLEMENTATION GATED.**

## 3. Draft corrections applied from items 15, 17, 21–22 (drafts only)

- **ADR-0011:** integrity controls now **six** — added explicit post-install
  **resolved-version comparison passes** control; residual-inputs control expanded to OS
  packages + action tags + Java distribution + native wheels (outside the Python lock)
  with the **no unrelated engines/dependencies/SBOM tools** scope guard; probe-only
  exclusion names `seenread`/`unshape` (AGPL) explicitly.
- **ADR-0012:** F1 = **one titled combined fixture, two separate calls** (PDF/A-2a, then
  PDF/UA-1); F2 = **titleless twin**, pinned Typst rejection with **recorded
  missing-title reason**, compiler-acceptance-only; F3 = **exact `a-4,ua-1`
  combination**, pinned compiler's actual rejection recorded, no generalization; F4–F6
  each require a pre-run **source/mutation recipe + requested profile + expected rule
  category** and a recorded **actual rule ID**, unmutated twin passes, malformed-PDF/
  parser failure does not count.

## 4. Future research (items 24–29) — recorded, not implemented

Updated in `approval-status-and-future-gates.md`: P2 = **NO RELEASED PROBE TARGET**
(v0.15.1 predates #8207 merge; ancestry test `git merge-base --is-ancestor
89495172a5b6a697cbf2d6c560efb2da9dfd173b '<tag>^{}'` before any future-pin probe;
include #8652 breakable-block cases; no dev build, no code change —
[typst releases](https://github.com/typst/typst/releases) ·
[#8652](https://github.com/typst/typst/issues/8652)); **US-1 hypothetical** until a real
requester supplies style guide + sample document (four properties tested separately);
US-2 block-flow/split-figures/breakable-tables first; US-3 only after named publisher +
semantic acceptance ([EPUBCheck](https://github.com/w3c/epubcheck) validates, does not
export; [Ace](https://github.com/daisy/ace) needs its own dependency/licence gate);
US-4 needs exact print-provider target, else tested print candidate + structural
preflight only (never PDF/X); **FOP, PDFBox, typst-lens, WASM, alternative renderers**
dormant behind named-need + experiment + licence/security + owner record.

## 5. Final acceptance (items 30–33) — not yet applicable

Items 30–32 are conditional on **approved changes**; none exist, so no post-change suite
run, CI-duration measurement, or final-diff production inspection is due at this point.
They become binding the moment an approver records Change A and/or Change B. Narrow-claim
rule (item 33) already governs every statement in `gate-0-report.md`,
`gate-0-review.md`, and the draft ADRs: named artifacts, exact environment, exact
profiles, exact validator version, measured outcomes only — no universal correctness,
complete accessibility, PDF/X, EPUB, or cross-platform reproducibility claims.
