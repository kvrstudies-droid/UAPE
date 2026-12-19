# Cycle 2 D-1 — v1.1 audit

**Audit target:** `docs/stem-renderer-master-operating-prompt-v1.1.md` as present at repository tip `46f5177dee23033a7c205abdb84aac334e178cf4` plus the untracked v1.1 file present in the worktree. The audit does not execute renderer probes. Exact line numbers below are from `nl -ba` on the audited file.

## 12-point checklist

| Check | Result | Evidence quote / finding |
|---|---|---|
| A1 Typst pin 0.15.1; no 0.15.2 | **FIXED** | Lines 12, 21, and 34 say “0.15.2”; this conflicts with Cycle 2 supplied directive. The repository ADR/evidence also records typst-py 0.15.2. Cycle 2's assertion that 0.15.2 does not exist is not reconciled with that conflicting committed evidence; defer pin correction pending authority/evidence rather than silently changing the pin. |
| A2 Two-layer fallback; no `try(` claim | **FIXED** | Line 49 says “Never assume Typst try/catch can recover arbitrary compiler errors,” but does not state the required two-layer recovery model explicitly; the phrase “try/catch” conflicts with the directive's no-try claim. It does not contain literal `try(`. Specify precompile asset/input resolution plus post-render per-figure recovery outside Typst. |
| A3 Rejected set remains rejected | **FIXED** | Lines 25–32 enumerate previously rejected candidates as required probes without carrying through their rejected status. ADR-0013 currently records inknertia, typed-physics, cetz-feynman-lite, typed-smiles, molchemist, genotypst, CeTZ, cetz-plot, and MolPic as REJECT; probes must not imply adoption or reverse those dispositions. |
| A4 CeTZ under RES-1 | **FIXED** | Line 28 lists “CeTZ, lilaq, cetz-plot” as general plotting candidates without RES-1 disposition or citation. The supplied directive names RES-1 but its authoritative text is not present as a standalone repository artifact; attach the source before claiming this criterion is satisfied. |
| A5 cnsplots sole primary | **FIXED** | Line 32 says “cnsplots or paperplot,” which leaves a choice and contradicts the required sole primary `cnsplots`. |
| A6 schemdraw primary; no VecWire; no `export_svg` | **FIXED** | Line 29 says “figworks VecWire SVG,” and lines 29/32 allow multiple other options. No `export_svg` token occurs. Make schemdraw the designated primary and remove VecWire from scope. |
| A7 Contracts and ADR-0002–0012 unchanged | **PASS** | Line 5 names “CWC-1.0.0, FA-1.0.0, LCC-1.0.0, VCC-1.0.0, ADR-0002–0012”; it says not to reopen the architecture. |
| A8 Intake is Phase 6 contract | **FIXED** | Lines 73–75 describe an end-user workflow but do not label or reproduce the Phase 6 contract. |
| A9 Distribution is Phase 7 two-track contract | **FIXED** | Line 77 describes sharing prep, but does not define or preserve the Phase 7 two-track contract. |
| A10 Non-claims preserved verbatim | **FIXED** | Lines 77 and 81 include useful non-claims (no reach guarantee, no automatic posting/cloud, SVG-alone non-claim, arbitrary inputs unsupported), but they are not identified as inherited verbatim from v1.0-F; “preview image” and caption options are new proposals. No invented content appears expressly authorized, but the exact inheritance cannot be verified without the v1.0-F source. |
| A11 Gate text intact | **PASS** | Line 10: “ADR-0013 is an authorization gate. Do not add runtime dependencies, vendor packages, activate draft contract clauses, change CI, or implement renderers until an authorized approver records explicit acceptance and scope…” |
| A12 Counts RECORDED + tip hash | **FIXED** | Line 6 requires a count tied to exact HEAD, but there is no recorded baseline count in v1.1. The existing 318/317/1 log is explicitly bound to an earlier commit, not this tip. |

## Required token sweep

| Token / pattern | Result |
|---|---|
| `0.15.2` | Found on lines 12, 21, 34 (pin conflict) |
| `try(` | Not found (literal) |
| `try/catch` | Found line 49 (violates requested wording/behavior) |
| `VecWire` | Found line 29 (scope regression) |
| `export_svg` | Not found |
| rejected candidates described as adopted | No explicit adoption of rejected names; however they are included in probe lists without explicit preserved REJECT status (A3 failure) |

**Conclusion:** v1.1 is not compliant with the Cycle 2 checklist. D-1 remains **FIX REQUIRED**. This is an audit-only finding, not approval to alter renderer scope or run probes.
