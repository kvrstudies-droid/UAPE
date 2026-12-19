# STEM Cycle 2 — report-back (2026-12-19 UTC)

## Gate status

**Probe authorization recorded; implementation-development scope subsequently authorized, execution blocked on exact-tip baseline.** After receiving the P-05 report, the repository owner stated “I AGREE WITH YOUR RECOMMENDATIONS, UPDATE PYPROJECT.TOML, WHEELS, WORKTREES, AND ANY REQURIED DO CODING.” This is recorded in `docs/adr-0013-cycle2-acceptance-package.md` as scope for opt-in lilaq 0.6.0, schemdraw 0.23, RDKit 2026.9.3, and the renderer-independent safety rail. The ADR is accepted with conditions; the separate STEM Figure Contract remains unaccepted/unactivated. No code/dependency changes may start until a VERIFIED-ON-TIP baseline passes.

## D-1 audit verdicts

Audit: `docs/stem-cycle2-d1-audit.md`.

- PASS: A7 contracts/architecture preservation; A11 gate intact.
- FIXED REQUIRED: A1 pin statement; A2 recovery wording; A3 rejected-candidate status; A4 CeTZ/RES-1; A5 sole cnsplots primary; A6 schemdraw/VecWire scope; A8 Phase 6 intake; A9 Phase 7 distribution; A10 verbatim non-claims inheritance; A12 count status/tip binding.
- Token sweep: `0.15.2` found; literal `try(` absent; `try/catch` found; `VecWire` found; `export_svg` absent; rejected candidates are named in probe lists without preserving their REJECT status.
- The v1.1 document has not been rewritten because authoritative v1.0-F wording and RES-1 source are not available in repository text and must not be invented.

## D-2 evidence log and readiness

Baseline status: **RECORDED / NOT-REVERIFIED / NOT CURRENT-TIP EVIDENCE**. The log records 318 collected / 317 passed / 1 skipped on `arena/e2fdb779-uape @ c181903`; this is not bound to current `HEAD 46f5177dee23033a7c205abdb84aac334e178cf4`. Do not present that number as current-tip evidence. The recorded skip: `tests/test_stage2_stem.py:212`, bwrap control, with bwrap absent in the recorded environment.

Current readiness: pytest **READY in an isolated temp venv**, but full baseline **BLOCKED** at collection by two missing-cairo import errors; exact command/result: `evidence/adr-0013/logs/cycle2-full-baseline-attempt.txt`. Typst 0.15.2 **READY in an isolated temp venv**; lilaq package snapshot/cache **READY for P-01 only**; FA font files **READY as repository artifacts only** (gate not run); full offline build **BLOCKED**. Apt provisioning failed because Debian hosts are outside sandbox network access. No repository dependencies were changed. After owner authorization, P-01 lilaq, P-02 schemdraw, and P-03 RDKit minimal smoke probes ran; each was byte-identical over two output generations, partial results only. P-04's license/dependency metadata preflight identified a SciPy bundled LGPL-2.1 component and 32 distributions without license metadata; the resolved cnsplots chain was rejected without installation or rendering. P-05 was subsequently run as a narrow compile-control probe: missing alt caused PDF/UA-1 compile errors, but structure inspection found a shape-only figure with `/Alt` and empty `/K []` / no `/Pg`; it is an accessibility blocker, not a pass. P-06–P-12 remain NOT RUN. See `evidence/adr-0013/cycle2-evidence-hygiene.md` and `evidence/adr-0013/cycle2-probe-run-2026-12-19.md`.

Pin status: use existing repository evidence as selected by the owner: Typst 0.15.2. The Cycle 2 text's 0.15.1 assertion remains a discrepancy to correct in the derivative prompt; it does not override repository pin evidence. This selection is not independent verification that the runtime is presently available.

## D-3 acceptance package and approver response

Package: `docs/adr-0013-cycle2-acceptance-package.md`. Owner approval reference: explicit “I APPROVED” and “I AM THE OWNER” messages in Arena; user directed the role label “Repository owner.” Authorized scope recorded: P-01–P-12 only, subject to readiness and current pin evidence. No implementation authorization. RES-1 and the authoritative verbatim v1.0-F Table 8/C1–C12 source are still missing from repository text; package identifies these as source blockers rather than fabricating exact material.

## D-4 inert staging and banner transcript

Staged inert runner: `scripts/stem_probe_runner.py`. Invocation: `python scripts/stem_probe_runner.py`.

```text
Probe authorization recorded; runner is inert and has no execution implementation.
Renderer implementation gate remains CLOSED pending probe review and separate approval.
No packages downloaded; no fixtures executed; no renderer invoked.
exit=3
```

The staged runner was exercised before the partial P-01–P-03 probes and was not changed to execute probes. Its transcript confirms the gate behavior at the time; the runner remains an inert stub. P-01–P-03 were later executed by dedicated probe fixtures, not by this runner. P-04 was a metadata-only preflight; P-05 was later run with a dedicated fixture; P-06–P-12 have not run.

## D-5 workflow and non-claims inheritance

The v1.1 user workflow has not been certified as Phase 6/7-equivalent or as inheriting v1.0-F non-claims verbatim. The D-1 audit records this as FIX REQUIRED. Do not ship derivatives as compliant until the authoritative v1.0-F source is supplied and compared line by line. Existing non-claims remain: no guaranteed reach, no automatic posting/cloud processing, SVG alone does not establish accessibility, and arbitrary input support is not claimed.

## D-6 blockers and exact decisions requested

1. **Environment readiness:** provide pkg-config and Cairo development files in an approved isolated environment (or another verified way to provide Pycairo), then rerun the full baseline against the exact current tip. The first successful rerun must report the skipped test name and reason. The failed collection attempt is not a baseline count.
2. **Source fidelity:** provide authoritative v1.0-F text and RES-1 source so the D-1 corrections and non-claims can be reconciled verbatim and any CeTZ disposition can be properly cited.
3. **Probe execution:** P-01–P-03 have partial smoke evidence only. Clear the full-suite/Cairo environment blocker and complete P-04–P-12 only where license review and fixtures permit; do not treat partial probes as acceptance. No implementation or repository dependency changes.
4. **Next gate:** review probe evidence and submit a separate explicit implementation decision with scope. No implementation is currently authorized.

All current test counts cited above are **RECORDED** and tied to their historical tip; none are claimed as VERIFIED-ON-TIP.
