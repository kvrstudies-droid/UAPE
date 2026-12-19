# STEM Figure Contract 1.0.0 — DRAFT (PROPOSED, NOT IMPLEMENTED)

- **Status: PROPOSAL ONLY.** This document is not accepted, not implemented, and has no
  tests. It does **not** modify CWC-1.0.0, FA-1.0.0, LCC-1.0.0, VCC-1.0.0, or any ADR.
  Activation requires: (1) explicit acceptance of ADR-0013 by the designated approver,
  (2) acceptance of this contract with its own record, (3) the tests in §6 passing with
  recorded CI evidence. Until then no clause below is normative for production.
- Proposed version: `stem-figure-1.0.0` · namespace prefix for codes: **`SF-`** (never
  reuse `LCC-` codes; existing contracts untouched).
- Scope: figures produced by the ADR-0013 adopted set (lilaq, schemdraw,
  rdkit) and any future renderer admitted under this contract, integrated as **opt-in**
  paths that preserve default-path byte identity.

## 1. Normative clauses (proposed)

**SF-C1 — Figure identity.** Every STEM figure in a document has a stable figure ID
(author-declared or derived deterministically from source position + content hash). One
ID ↔ one semantic figure.

**SF-C2 — Alt text placement.** For an image inside a figure, alt text is carried by
`image(alt: …)` unless the image and its surrounding content form a single semantic unit,
in which case `figure(alt: …)` carries it. Exactly **one** meaningful description exists
per semantic figure — never duplicated across image+figure, never machine-generated
placeholder text (no "figure", "image", "plot" stubs, no empty strings).

**SF-C3 — SVG is not an accessibility claim.** Vector markup alone proves nothing about
accessibility. For complex/data-rich SVG figures a **textual sidecar** (separate
description artifact) is retained; the pipeline must verify (a) sidecar **identity**
(it belongs to this figure ID), (b) **association** (linked from the figure in the
document), and (c) **correspondence** (its description matches the embedded alternative
description; divergence = failure). The sidecar is supporting text — **not** proof that
the output PDF is accessible.

**SF-C4 — Inputs resolved before compile.** All figure inputs (data, assets, local
package snapshots) are resolved, existence-checked, and hash-recorded **before**
compilation. **No runtime network fetching, ever.** Missing offline package = fatal (see
§4), not a download opportunity.

**SF-C5 — Per-figure failure isolation.** Recovery is implemented at a layer that can
identify an **individual figure**, replace it with a **safe, visibly labeled
placeholder** (reader-visible text such as "Figure unavailable: <figure ID>"), and
recompile the document. Typst `try/catch` is **not** assumed to recover arbitrary compile
errors. **Raw error text must never be rendered** into the document.

**SF-C6 — Honest outcomes.** A recovered figure failure yields a document containing the
placeholder plus a **machine-readable diagnostic** (JSON: figure ID, SF- code, stage,
renderer, cause class). It MUST NOT be reported as a successful final-quality figure. If
recovery fails or the document itself cannot compile, the **build fails** and MUST NOT
leave a stale or partial PDF represented as the new output (write to temp + atomic
promote only on success; prior artifact left untouched and clearly dated).

**SF-C7 — "Never stops production" = graceful per-figure degradation only.** Document-
level failures are never suppressed. The build fails on: missing required document input,
unrecoverable template error, unavailable offline package, QA-gate failure, or any §4
fatal code.

**SF-C8 — Determinism & provenance.** Adopted renderers run with recorded versions,
inputs, and hashes; any randomness is seeded; output must be byte-identical across
repeat builds under recorded conditions (schemdraw adoption is conditional on this —
metadata-induced byte drift must be eliminated and tested).

**SF-C9 — Opt-in only.** New renderers are reachable only through explicit figure-type
dispatch; the default production path (current template + Stage 2 matplotlib STEM) keeps
byte identity. Fonts: no font enters production without a separate approved FA
disposition.

**SF-C10 — Standards non-combination.** PDF/A-2u remains the production default. Nothing
in this contract adds or substitutes PDF standards; any validator use follows its own
gated controls (narrow claims only).

## 2. Failure taxonomy (proposed `SF-` codes)

| Code | Condition | Class |
|---|---|---|
| `SF-AST-001` | missing asset (figure input file absent at pre-compile resolution) | recoverable (per-figure placeholder) |
| `SF-AST-002` | corrupt asset (unreadable/parse-fails: bad image bytes, invalid SMILES/data) | recoverable (per-figure placeholder) |
| `SF-RND-001` | unsupported renderer (figure type not in admitted set for this build) | recoverable (per-figure placeholder) |
| `SF-RND-002` | renderer exception (adopted renderer raised during figure generation) | recoverable (per-figure placeholder) |
| `SF-OUT-001` | placeholder used (output contains SF placeholder — reported in diagnostics; **not** a quality success) | outcome marker |
| `SF-ACC-001` | missing alt (semantic figure without one meaningful description) | **fatal** for the figure's claim; build fails in strict mode (default for accepted contract) |
| `SF-ACC-002` | missing sidecar for complex/data-rich SVG figure | **fatal** (strict mode) |
| `SF-ACC-003` | mismatched sidecar (identity/association/correspondence check failed) | **fatal** (strict mode) |
| `SF-PKG-001` | unavailable offline package (required Typst package absent from local snapshot) | **fatal** (document-level) |
| `SF-DOC-001` | document compile/recovery failure (document-level Typst error, recovery layer failed) | **fatal** |
| `SF-DOC-002` | output-integrity failure (final artifact missing/stale/partial on promote) | **fatal** |

## 3. Fallback behavior table (recoverable vs fatal)

| Situation | Outcome | Document produced? | Reported as figure success? | Build result |
|---|---|---|---|---|
| Missing asset (`SF-AST-001`) | figure → labeled placeholder + diagnostic | yes (with placeholder) | **no** (`SF-OUT-001` marker) | success **only if** strict-alt/package/doc checks pass — placeholder figure is a *degraded* document, recorded as such; release gates reject degraded docs for shipment |
| Corrupt asset (`SF-AST-002`) | same as above | yes (with placeholder) | no | as above |
| Unsupported renderer (`SF-RND-001`) | same | yes (with placeholder) | no | as above |
| Renderer exception (`SF-RND-002`) | same (exception message goes to **diagnostics only**, never into the page) | yes (with placeholder) | no | as above |
| Missing alt (`SF-ACC-001`) | no fallback — fail | **no** | n/a | **FAIL** |
| Missing/mismatched sidecar (`SF-ACC-002/003`) | no fallback — fail | no | n/a | **FAIL** |
| Offline package absent (`SF-PKG-001`) | no download attempt — fail | no | n/a | **FAIL** |
| Document-level compile error (`SF-DOC-001`) | no silent catch — fail; temp output discarded; previous artifact untouched | no new artifact | n/a | **FAIL** |
| Output promote failure (`SF-DOC-002`) | fail; never leave partial as final | no | n/a | **FAIL** |

Rule: a build that contains placeholders may complete only as a **diagnostic build**;
shipment requires zero `SF-OUT-001`, zero `SF-ACC-*`, zero fatal codes.

## 4. Traceability matrix (clause → proposed test → CI control)

| Clause | Proposed test (names are proposals, not existing tests) | CI control |
|---|---|---|
| SF-C1 | `test_stem_contract_figure_ids.py::test_ids_stable_across_rebuild` | required job (post-acceptance) |
| SF-C2 | `test_stem_contract_alt.py::test_image_alt_used_inner`, `::test_figure_alt_single_unit`, `::test_no_duplicate_or_empty_alt` | required job |
| SF-C3 | `test_stem_contract_sidecar.py::test_sidecar_identity_association_correspondence`, `::test_svg_markup_alone_not_claimed` | required job |
| SF-C4 | `test_stem_contract_offline.py::test_no_network_paths`, `test_unavailable_offline_package_fails_sf_pkg_001` | required job (offline control: snapshot-only package path) |
| SF-C5 | `test_stem_contract_fallback.py::test_renderer_exception_yields_labeled_placeholder`, `::test_raw_error_text_never_in_pdf` | required job |
| SF-C6 | `test_stem_contract_fallback.py::test_diagnostic_json_present`, `test_output_integrity_sf_doc_002`, `test_degraded_build_not_shippable` | required job |
| SF-C7 | `test_stem_contract_fallback.py::test_document_level_failure_fails_build`, `::test_stale_pdf_not_promoted` | required job |
| SF-C8 | `test_stem_contract_determinism.py::test_repeat_build_byte_identity` (per adopted renderer, seeded) | required job |
| SF-C9 | `test_default_path_byte_identity` (existing suite must remain green unchanged) + opt-in dispatch test | full existing suite (baseline 318) |
| SF-C10 | `test_no_standard_combination` (pdf_standards remains `["a-2u"]` on default path) | full existing suite |

Phase 5 verification (post-acceptance only): full baseline suite with exact before/after
counts, pre-commit, CI evidence, per-renderer controls (minimal fixture on pin, repeat
determinism, alt placement + sidecar association, visible placeholder on intended
recoverable failure, hard failure on unrecoverable errors, offline snapshot success),
plus PDF/UA-1 positive/negative probes **only after** verifying the exact CLI option on
the pinned compiler with authenticated tooling — compiler acceptance or validator success
is never proof of complete accessibility; manual assistive-technology review stays
explicit.

## 5. SVG/PDF accessibility truth table

| Layer | What it establishes | What it does NOT establish |
|---|---|---|
| **Source alt** (`image(alt:)` / `figure(alt:)`, SF-C2) | a human-meaningful description exists in the authored source | that it survived compilation; that the PDF exposes it |
| **Sidecar text** (SF-C3) | supporting description exists, is identified, associated, and corresponds to the embedded alt | PDF accessibility; PDF/UA conformance; assistive-technology usability |
| **Typst compilation** (0.15.2 acceptance) | the compiler accepted the source (incl. alt arguments on this pin) | semantic correctness; standards conformance; that an /Alt or structure entry is meaningful |
| **PDF structure inspection** (tagged tree, /Alt keys, structure order) | structural keys are present as inspected | correctness/completeness of structure; reading-order quality; that descriptions are accurate |
| **Validator evidence** (gated, authenticated, pinned tooling) | the exact artifact/profile passed the exact validator version's rules (narrow claim) | complete accessibility; human-review equivalence; cross-version behaviour |
| **Human / AT review** (manual, explicit remainder) | real-world usability for intended audiences | universal accessibility; completeness across AT matrix without a recorded protocol |

Standing equivalences (unchanged from ADR-0010 amendments): SVG markup ≠ accessibility;
validator pass ≠ complete accessibility; compilation ≠ standards correctness.

## 6. Activation gate

No clause in this draft is implemented or enforced until ADR-0013 and this contract are
explicitly accepted by the designated repository approver, and §4's tests exist and pass.
Current state: **PROPOSAL — EVIDENCE EXECUTED, PRODUCTION IMPLEMENTATION GATED.**
