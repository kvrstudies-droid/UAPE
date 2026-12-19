# Proposed contract / hard-limit register diffs for ADR-0010 — NOT APPLIED

> Gate-HOLD status: this file is a **proposal for reviewer/approver consideration
> only**. It is **not** applied to `contracts/` or `docs/` in this commit, and the
> register sweep must **not** be described as “corrected” until an authorised
> reviewer applies an accepted version. ADR-0010 is Proposed; Phase 2 blocked.

Current facts at delivery time (probe session; access date 2026-12-14):

- `docs/zero-budget-feature-matrix.md:21` and `:51` — **PR #8207 status is
  STALE** (matrix says “unmerged”; primary: merged 2026-07-17T17:14:20Z, merge
  commit `89495172a5b6a697cbf2d6c560efb2da9dfd173b`).
- `contracts/layout-composition-1.0.0.md:344` + `docs/adr-0008-feature-completeness.md:162`
  — same stale “PR #8207 unmerged” sentence.
- `contracts/layout-composition-1.0.0.md:333` + `docs/zero-budget-feature-matrix.md:48`
  — “no free PDF/X validator is bundled” — TRUE at delivery; becomes stale
  **only if** Item 9 is ever adopted (it is now DEFERRED).
- No “PDF/A and PDF/UA cannot combine” statement exists in tracked files
  (grep-verified) — no correction needed there.
- No “95%” / unsupported “verified/independent/compliant/secure” claims found
  in tracked files beyond the narrower statements already reviewed.

---

## 1. #8207 row (both files) — amended wording per HOLD (tag ancestry, probe-only)

Replace the stale “not merged” sentence with **exactly**:

> PR #8207 (“Add page balancing”) was **merged to `main` on 2026-07-17**
> (merge commit `89495172a5b6a697cbf2d6c560efb2da9dfd173b`; api.github.com,
> accessed 2026-12-14). It is **not part of any published release**: the newest
> release is v0.15.1 (2026-07-17T11:12:06Z) and the merge commit is **not
> reachable from the `v0.15.1` tag** (compare API: `diverged, ahead_by=61,
> behind_by=35`). On the pinned engine (typst-py 0.15.2 / core 0.15.1 per wheel
> SBOM) the capability is absent (probed: `balanced` unknown argument; no
> `balancer` module). **No claim is made about the content of any future
> release branch — future-branch status is unverified.**

Rationale: tag-ancestry + pin probe only; avoids the prohibited release-content
overclaim while staying falsifiable. Access date on every URL.

## 2. PDF/X row (contract:333 / matrix:48) — separate citation from #3143

Replace/extend with **exactly**:

> **PDF/X (non-capability):** the pinned engine exposes no PDF/X standard:
> `typst-pdf`’s `enum PdfStandard` (crates/typst-pdf/src/format.rs:727 ff.,
> accessed 2026-12-14) has variants for PDF 1.4–2.0, PDF/A-1a/b, A-2a/b/u,
> A-3a/b/u, A-4/4f/4e and PDF/UA-1 — **no PDF/X variant**; and the pinned CLI
> rejects it (`pdf_standards=["pdf/x-1a"]` → `unknown pdf standard: pdf/x-1a`,
> probed 2026-12-14). The separate **ICC / colour-management gap** is upstream
> issue **#3143 (open)** — cited for ICC only, **not** for PDF/X. The free
> path remains Ghostscript `-dPDFX` + ICC profile with its caveats (documented
> separately, requires `gs` which is absent in this environment).

Rationale: gate HOLD requires PDF/X and ICC citations to be independent; #3143
is an ICC issue, the enum + CLI probe are the PDF/X evidence.

## 3. PDF/UA-2 row — REPORTED / HISTORICAL, not reverified

Use **exactly**:

> **PDF/UA-2:** recorded from prior-session REPORTED context (planned/announced
> upstream) — **not reverified in this pass** (no primary source re-fetched;
> repo-root CHANGELOG fetch returned 404 on 2026-12-14). The only current,
> probed claim: the pinned engine rejects it (`pdf_standards=["ua-2"]` →
> `unknown pdf standard: ua-2`, typst-py 0.15.2, 2026-12-14).

Rationale: no primary fetched → historical label mandatory.

## 4. EPUB row — tested-API wording only

Use **exactly**:

> **EPUB:** the tested API on typst-py 0.15.2 **rejected**
> `format="epub"` (probed 2026-12-14: compile raised for the epub format);
> no claim about upstream support status or future versions (supported-format
> documentation was not fetched this pass).

## 5. PDF/A + PDF/UA combination row (if a register sentence is added after acceptance)

Use **exactly** (decoupled from Item 9; no validator dependency):

> On typst-py 0.15.2 (core 0.15.1 per wheel SBOM), the pinned CLI
> **accepted** the combinations `["a-2a","ua-1"]`, `["a-2b","ua-1"]` and
> `["a-2u","ua-1"]` for **the titled fixture documents** recorded in
> `evidence/adr-0010/probes/combined-standards-results.json` (sha256 per
> artifact) and **rejected** `["a-4","ua-1"]` (CLI overlap error) and all
> combinations **without** a document title (“missing document title”).
> CLI acceptance is **not** conformance validation; validation, where claimed,
> is stated separately with validator + version + artifact + profile.

## 6. Optional Item-1 register sentence (only if ADR-0010 accepted)

> Package-level flush-bottom (procrustes 0.1.0, opt-in) can approximate bottom
> alignment within one line height on the probed fixtures
> (`evidence/adr-0010/probes/abc-results.json`); it is **not** page/column
> balancing — core balancing remains an upstream/pin limitation (see #466/#8207
> row above).

## 7. Stale-claim sweep results (verified line numbers, not applied)

- “PR #8207 unmerged” → **STALE** at exactly four tracked locations:
  `contracts/layout-composition-1.0.0.md:344`,
  `docs/zero-budget-feature-matrix.md:21`,
  `docs/zero-budget-feature-matrix.md:51`,
  `docs/adr-0008-feature-completeness.md:162` → replacement in §1.
  (A prior draft of this file cited `contract:53`/`matrix:159`/`adr-0008:90` —
  those line numbers did not survive verification and are withdrawn.)
- `contracts/layout-composition-1.0.0.md:506` and
  `docs/adr-0008-feature-completeness.md:25/99` mention #8207 only inside
  upstream-limit/revisit lists — **no status claim**, left unchanged.
  `docs/adr-0008-feature-completeness.md:134` is a revisit trigger
  (“#8207 merges **and** `balanced` lands on a pin bump”) — only the first
  conjunct is now true; trigger stays as written.
- “no free PDF/X validator is bundled/validated” → **true at delivery**
  (Item 9 deferred) at `contracts:333` + `docs/zero-budget-feature-matrix.md:48`;
  §2 replacement prepared for use only if Item 9 is ever adopted. Note
  `matrix:48` currently attributes the PDF/X non-capability to **#3143** —
  §2 separates the citations (ICC vs PDF/X).
- “PDF/A and PDF/UA cannot combine”, “95%”, unsupported
  “verified/independent/compliant/secure” → **none found** in tracked files
  (grep sweep recorded in ADR-0010 §10); no insertions proposed.
