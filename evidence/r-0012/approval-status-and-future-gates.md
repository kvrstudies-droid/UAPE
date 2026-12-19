# Approval status and future-work gates (R-0011/R-0012 brief items 12, 26–30)

Date: 2026-12-18 · Branch `arena/e2fdb779-uape` (Arena-assigned, status active).

## 1. Approver record — ABSENT (item 12)

| Check | Finding |
|---|---|
| Designated repository approver | **None named.** `docs/adr-0010…md` line 3: "No designated ADR approver exists…"; repository has **no CODEOWNERS** (verified by file search); no approver is named in AGENTS.md or the runbook. |
| Builder approval prompt | The builder session surfaced an approval prompt during Gate 1; it was **skipped/unanswered**. Per this brief, **the builder's approval prompt is not an approval** — and no answer was recorded in any case. |
| Any other approval artifact in repo/branch | None found (no approval record file, no maintainer sign-off commit). |

**Consequence:** production implementation of Change A and Change B does **not** start.
This session stops after evidence and drafts, as instructed.

**Gated statement: EVIDENCE EXECUTED — PRODUCTION IMPLEMENTATION GATED.**

What this session delivered before stopping (evidence/draft class only):
- Gate 0: environment restoration + acceptance run (PROBED, builder sandbox), report,
  raw logs, manifest byte-equality, baseline-hash reconciliation table, manifest
  four-way classification, pycairo local-artifact record.
- Gate 1: ADR-0010 reconciliation (unchanged, PROPOSED, dispositions 1/1/8, HOLD
  amendments intact), draft `docs/adr-0011-dependency-integrity-lock.md` (PROPOSED),
  draft `docs/adr-0012-java-verapdf-controls.md` (PROPOSED), this note.

Untouched (as required): production source, existing tests, CI, dependency constraints,
Typst pin, goldens, showcase paths.

## 2. Future work — research-gated only (items 26–30; no code change now)

| Item | Gate before ANY work beyond research |
|---|---|
| **P2 balancing** | **NO RELEASED PROBE TARGET** until a release tag is proven by ancestry/artifact evidence to contain PR #8207 (inclusion test: `git merge-base --is-ancestor 89495172a5b6a697cbf2d6c560efb2da9dfd173b '<tag>^{}'`). Latest release v0.15.1 (2026-07-17) predates the merge (17:14 UTC same day) and lacks it. Include #8652's breakable-block cases; test each actual US-1 requirement independently. **No development-build substitution; no code change now.** |
| **US-1 layout quality** | **Hypothetical until a real requester supplies a style guide and sample document.** When triggered, test **balanced final columns, flush-bottom pages, full-page balancing, and reduced whitespace separately** (never as one combined claim). |
| **US-2 books** | Research order: first test block-flow, split figures with continuation captions, breakable tables. First-class notes/references/navigation **only if a named user story requires them**. |
| **US-3 EPUB** | Only after a **named publisher and acceptance document** exist. EPUB = semantic lane, not PDF conversion. A proof must generate a minimal EPUB from semantic source with package, navigation, internal-link, notes, math, language, image-alt, EPUBCheck, and human-review controls. EPUBCheck validates; it does not export. No Node/Ace adoption without a separate justified dependency and licence gate. |
| **US-4 print** | Requires the **exact print-provider target** before evaluating Ghostscript or a specialist-authoring lane. Without an independent validator and legal clearance: claim only a **tested print candidate + structural preflight — never PDF/X conformance**. |
| **Dormant options** | **FOP, PDFBox, typst-lens, WASM, and alternative renderers** remain dormant until a named user need, a smallest decisive experiment, licence/security review, and maintenance owner are all recorded. |

All of the above remain research-only under their own user and ADR gates; nothing in this
note authorises implementation.
