# ADR-0012: Java veraPDF Controls (Change B)

- **Status: DRAFT — PROPOSED. Not accepted. Not implementable until an explicit
  approver record exists.**
- Scope: **Change B only** — real Java veraPDF validation controls. Independent of and
  revertible from Change A (ADR-0011). Does not modify ADR-0010; item 9 (WASM stack)
  remains DEFERRED and is **not** part of this ADR — B never uses WASM or any other
  validator substitute.

## 1. Problem

Compliance claims for PDF/A-2a and PDF/UA-1 currently have no required, executed Java
validator path in CI. Evidence so far is PROBED/VALIDATED only at identification level
(ADR-0010 §3.1, item 9 deferred). The environment has **no `java`** (Gate 0, 2026-12-18);
CI defines Java 21 and veraPDF 1.30.3 pins (`.github/workflows/ci.yml:18–82,43`) but no
required F1–F6 control job.

## 1a. Provenance precondition (stop-and-escalate gate)

Before any use of the pinned veraPDF installer, the exact installer and CLI artifacts
must be verified against **official signature/provenance material** (upstream release
signatures/hashes from the veraPDF project itself). The existing CI hashes were
previously described as **third-party-derived**; if official verification cannot be
established, **stop and escalate** — pins are never replaced silently, and B does not
proceed on unverified artifacts. Result of this check (pass/fail + material used) is
recorded in `evidence/adr-0012/` before the first F1 run.

## 2. Exact scope (files)

| File | Change |
|---|---|
| `tools/verapdf_helper.py` (new) | **standard-library-only** helper: argument-array subprocess execution, bounded timeouts, captured machine-readable **XML**, strict **size/parse/report** checks, no WASM or alternate-validator fallback (§3) |
| `tests/test_verapdf_helper.py` (new) | mocked helper tests (no Java): argument arrays, timeout, malformed/absent/oversized output, exit-code mapping table |
| `tests/test_verapdf_integration.py` (new) | real Java integration: F1–F6; **fails on missing prerequisites** (java/veraPDF), never silently skips |
| `.github/workflows/ci.yml` | add the dedicated required F1–F6 job (provision pinned Java + veraPDF per §3); existing jobs unchanged |
| `evidence/adr-0012/` (new) | provenance records (official verification), CLI help/source capture, profile reports, fixture hashes, rule IDs |

Not touched: `pyproject.toml` pins, Typst pin, goldens, showcase, ADR-0010, existing tests
beyond none (no existing test is modified).

## 3. Controls (F1–F6 + construction rules)

**Construction rules (helper):**
- Python **standard library only** (`subprocess` with an argument array; no `shell=True`,
  ever); bounded timeout with kill; stdout+stderr captured; output written to per-run
  artifact paths.
- **One valid machine-readable XML report per run/profile**, with strict **size bound,
  parse, and report-structure checks**; the report must correspond to the **requested
  input file and requested profile** (both verified from the report contents each run).
- **Outcome classification**: only a valid report that **explicitly establishes
  compliance** (or explicit noncompliance, for the failure side) is authoritative;
  missing binary, crash, timeout, missing/oversized/malformed/unknown report =
  **operational failure** (fail closed, distinct category).
- **CLI exit-code mapping confirmed before encoding** — classified from the pinned CLI's
  own `--help`/source at implementation time, never assumed.
- Never WASM, never another validator, never a silent fallback of any kind.

**Provenance (recorded before first run):** official-source Java version + distribution,
veraPDF version (1.30.3 per CI pin), install paths, SHA-256 of every artifact, the CLI's
own `--help` output and relevant source lines.

**F1 — real validation: ONE titled combined fixture, two separate calls:**
- Fixture: a single **titled combined fixture** (PDF/A and PDF/UA content in one
  document) — one fixture, not two.
- F1a: PDF/A-2a profile — **separate invocation** → report + outcome recorded.
- F1b: PDF/UA-1 profile — **separate invocation** → report + outcome recorded.
  (Two separate executions; one combined run does not satisfy F1.)

**F2/F3 — pinned Typst compiler acceptance controls only** (never labelled validation):
- F2: the **titleless twin** of the F1 fixture — the pinned Typst compiler must reject
  it for the **recorded missing-title reason** (actual compiler diagnostic captured
  verbatim). Compiler acceptance only; no conformance claim.
- F3: the **exact `a-4,ua-1` incompatible standards combination** — record the pinned
  compiler's **actual rejection** verbatim; do not generalize beyond that combination or
  that compiler version.

**F4–F6 — negative controls (all three proven; each specified before running):**
- For each of F4–F6, record **before execution**: the **source/mutation recipe**, the
  **requested profile**, the **expected rule category**, and — after execution — the
  **actual rule ID** observed in the report;
- each negative must produce a **valid, parseable report for the intended failure**
  while its **unmutated twin passes** under the same profile;
- **malformed-PDF / parser failures do NOT count** as a negative pass (a generic
  parse/error result is not evidence of the intended rule);
- record actual rule IDs and state honestly whether mutation inspection used the same
  parser or an independent one.

**Process controls:** mocked helper tests kept separate from real Java integration;
the CI job is **required** — the repository maintainer requires its **exact check name**
in branch protection — it runs F1–F6 and **fails when prerequisites are missing** —
never a silent skip; **production output remains PDF/A-2u** (this ADR changes no
production profile); the claim stays narrow (exact fixtures, exact profiles, exact
validator version) with the **manual accessibility remainder explicitly named**;
**B is independently revertible** (its own commits/files only).

## 4. Residual risks (named)

- Java distribution provenance is a recorded **mutable input**, not hash-pinned at the OS
  layer; veraPDF jar hashes are pinned but the JVM is not (recorded, per Gate 0 rules).
- F1 fixtures prove only the exact fixtures/profiles run; passing validation ≠ complete
  accessibility (forbidden equivalence; manual checks remain).
- Sandbox without `java` cannot execute F1–F6 locally; evidence must come from CI runs —
  local runs must fail closed on missing prerequisites (that failure is the control).
- Report schema changes in future veraPDF versions would break strict validation —
  version pin prevents silent drift; upgrade = explicit future change.

## 5. Non-claims

B does not claim: accessibility completeness; PDF/X; conformance of any output beyond the
exact fixture/profile recorded; WASM/Java equivalence (WASM is not used at all); that a
validator pass substitutes for ADR-0010 item 9's deferred licence/policy clearance.

## 6. Rollback

`git revert` of Change B's commits removes: helper, both test files, the CI job, evidence
stays as historical record (marked withdrawn). No other change depends on B; suite returns
to pre-B count; no residual reference (grep control recorded at implementation time).
