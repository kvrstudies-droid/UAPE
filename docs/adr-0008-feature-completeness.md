# ADR-0008: Feature Completeness and Zero-Budget Parity

- **Status:** DECIDED (decision gate committed BEFORE any implementation, per
  acceptance criteria)
- **Date:** 2026-12-14
- **Branch:** `arena/0ef20f2a-uape`
- **Input:** `docs/zero-budget-feature-matrix.md` (Phase 0 audit + Phase 1
  scoring, committed with this ADR)
- **Contracts:** `contracts/layout-composition-1.0.0.md` (amendment A3,
  §15) — no contract fork; CWC/VCC/FA untouched (no needed extension found)

## 1. Decision summary

Run a feature-completeness gate over the free stack only (Typst 0.15.2 +
Python + FA fonts + free Universe packages + Ghostscript). Commercial tools
(Prince, Antenna House, InDesign, Typefi, speedata) are benchmarks for
expectations, never adoption targets; no paid dependencies, no cloud.

Gate dispositions (bounded in-scope set = A–E below):

| # | Item | Disposition |
| --- | --- | --- |
| 1 | Document assembly (outline/ref/footnote/bib/cite) | **ADOPT (controls only):** primitive-verification fixtures on the pin (15.1); template wiring DEFERRED (trigger: content requirement); index/recto/verso/hydra heads DEFERRED (triggers named) |
| 2 | Tables | **ADOPT** native `table.header` repeat + colspan/rowspan validation (15.2, 15.3); **REJECT tablex** (native covers every control we need on 0.15.2; reopen = demonstrated native control gap) |
| 3 | Multi-column / floats scoped subset (page floats, text wrap, pull quotes) | **DEFER with trigger** (approved layout change + baseline regeneration) — wiring breaks the pinned baseline; balancing non-claims extended with PR #8207 (#8652 open; never #1879) |
| 4 | Print preflight | **ADOPT (bounded):** sheetwise 0.1.0 (MIT, self-contained, compiles on pin) fixture controls (15.5); Ghostscript `-dPDFX=true` external PDF/X-3 path with fail-closed `LCC-PRN-001` + CI live demo on a Typst PDF/A-2b output (15.6); **REJECT markly 0.3.0** (imports cetz 0.3.3 = LGPL-3.0, rejected in ADR-0005; reopen = permissive marks package) |
| 5 | PDF/UA-1 | **DEFER (unchanged):** trigger = first accessibility requirement accepted + R-FA-8.2 canary success; tagged tree + `/Alt` + a-2u remain the verified accessibility surface |
| 6 | Variable data (`sys.inputs` + JSON + loops) | **ADOPT contract + tests** (15.4): input-channel determinism and record-iteration completeness |
| 7 | Layout optimization | **Keep current weights** (ADR-0007 A2); **DEFER** learned weights (trigger: licensed human-rated corpus + evaluation protocol) and global pagination (trigger: bounded-solver evaluation + license clearance) |

No commercial adoption · no paid dependency · no cloud · no claim beyond
what the tests demonstrate · no regression below 307+1.

## 2. Phase 0 audit (summary; full file:line table in the matrix)

- **Assembly:** template emits doc-title + page counter only
  (`master.typ:46`); IR node kinds are heading/paragraph/list/…
  (`src/uape_layout/schema.py:30-41`); outline/ref/footnote/bib/cite
  primitives probe-verified working on the pin but unwired; contract §1
  line 24 already records the section-aware-heads (hydra) trigger.
- **Tables:** native `table.header` + colspan/rowspan at
  `master.typ:152-162`; header-repeat probe passed (6 pages, header on
  p2); breaking native; `tablex` absent.
- **Multi-column/floats:** `columns != 1` fails closed
  (`src/uape_layout/layout_composition.py:162-164`,
  `tests/test_layout_composition.py:275`); figures block-level
  (`master.typ:183/185/338/346`, no `placement:`).
- **Print:** no bleed/crop/PDF-X/ICC code in `src/` (grep audit);
  `page(bleed:)` probe compiles (mediabox + 2×bleed); `pdf_standards=
  ["a-2b"]` compiles; `qa_gate.py:216` tolerates ICCBased image streams
  only; Ghostscript absent locally (`which gs` empty → CI-only live demo,
  same precedent as stage-2 CI-only work).
- **Accessibility:** tagged PDF default-on (`StructTreeRoot` present in
  probe); `/Alt` enforced (LCC-ACC-001); a-2u pinned
  (`font_assurance.py:471/728/766`); PDF/UA-2 planned upstream (0.15).
- **Variable data:** `sys.inputs` JSON channel live
  (`master.typ:6-8/32-35`), block-order backfill (`master.typ:242`);
  no contract clause or controls yet.
- **Optimization:** energy present post-A2 (`layout_composition.py:1108`
  weights, `:1184` function); no learned weights, no global pagination.

## 3. Feature matrix and user-story scoring

Committed as `docs/zero-budget-feature-matrix.md` (7-family audit with
dispositions, 6-story × 7-family scoring table, hard-limit register,
deferred-trigger table). Scores never exceed what a probe or test
demonstrates on the pinned stack. Re-score triggers: any disposition
change, pin bump, or upstream landing (#3143, #8652, PDF/UA-2).

Headline gaps the gate accepts as bounded: S2/S3/S4 column+float score 1
(deferred wiring), S5 print 3 (sheetwise + gs path; native ICC/PDF-X = hard
limit), S6 access 3 (tagged+/Alt+a-2u; UA-1/UA-2 non-claims).

## 4. ADR-0008 gate details

### 4.1 Bounded in-scope set (what WILL be implemented)

- **A (assembly):** one fixture control compiling outline + `ref` +
  footnote + `bibliography`/`cite` on the pin, offline, with text
  extraction assertions (LCC R-LCC-15.1).
- **B (tables):** two fixture controls — `table.header` repeat across
  pages (text on p2 asserted) and colspan/rowspan rendering (15.2, 15.3).
- **C (print):** sheetwise 0.1.0 vendored under
  `tests/fixtures/typst_packages/` (MIT, version pinned, LICENSE
  recorded; package files are .typ/.toml only — no binary assets) with
  positive imposition fixture + negative bad-job fail-closed control
  (15.5); `src/uape_layout/print_preflight.py` with pure
  `pdfx_command()` (argv: `-sDEVICE=pdfwrite -dPDFX=true` + optional
  `-sDefaultRGBProfile`/`-sDefaultCMYKProfile`) and `convert_pdfx()`
  failing closed with `LCC-PRN-001` when gs is absent or the conversion
  fails (15.6); CI step installing ghostscript + free ICC profiles and
  running the external path on a Typst-produced PDF/A-2b file.
- **D (variable data):** two controls — same-input byte determinism +
  differing `doc_title` input produces differing output, and record
  iteration renders every record with a negative absent-record assertion
  (15.4).
- **E (registers):** hard-limit register + matrix-reference control
  (15.7): the ADR/matrix documents must carry every required citation
  (#3143, #8652, #8207, #6948, #6325, PDF/UA-2, gs `-dPDFX`, cetz
  rejection) and every deferred item must name a trigger.

Failure-code impact: exactly one new code, `LCC-PRN-001` (print; §10,
A3) → `FAILURE_CODES` becomes 14; AGENTS.md/SKILL.md updated; contract
§12 matrix rows R-LCC-15.1–15.7 with test-name coverage both directions
(existing `cmd_check` re-derivation).

### 4.2 Explicitly out of scope (deferred with triggers)

Per the matrix §4 trigger table: template wiring of outline/bib/footnotes;
page floats/wrap/pull quotes/template columns; hydra heads; index/recto;
tablex; markly; PDF/UA-1; PDF/X-4/native ICC (upstream #3143); learned
weights; global pagination; HTML export.

### 4.3 Migration risk and reversibility

- **Baseline risk:** none by construction — `master.typ` and the visual
  baselines are NOT touched (no layout change, no regeneration).
- **Reversibility:** every ADOPT item is additive and independently
  revertable: fixture tests and `print_preflight.py` can be dropped
  without contract re-fork (A3 rows removed); sheetwise fixture removal
  restores package-set; `LCC-PRN-001` removal requires a §10 amendment
  (same idempotent re-derivation as A1/A2). DEFER items change nothing.
- **Dependency risk:** sheetwise is MIT and self-contained (compile probe
  succeeded with a package_path containing no other packages); no new
  runtime dependency enters `pyproject.toml` (Ghostscript is an external
  tool discovered at runtime, fail-closed).
- **License risk:** cetz (LGPL) stays out of the tree via the markly
  rejection; no GPL/AGPL package adopted.

### 4.4 What would change this decision

- Typst ships native PDF/X or ICC (#3143 closes) → replace external gs
  path with native control, retire the CI demo.
- PR #8207 merges and `balanced` lands on a pin bump → reassess column
  balancing non-claims (keep fail-closed until pin bump).
- First accessibility requirement accepted → run PDF/UA-1 (canary path)
  as its own gate.
- A permissive marks package appears (or markly drops cetz) → reassess
  marks adoption against sheetwise.
- Upstream PDF/UA-2 lands → extend the accessibility surface with its own
  verification, no silent claim.

## 5. Verification plan (Phases 4–5)

1. New controls: R-LCC-15.1–15.7 in `tests/test_feature_parity.py`
   (fixture-based, deterministic, offline; no paid dependency; no silent
   fallback).
2. Contract A3: §10 code row, §11 non-claims additions, §12 matrix rows,
   §13 amendment note, new §15 clauses; `cmd_check` re-derives green.
3. CI: LCC gate green with new count; dedicated Ghostscript PDF/X demo
   step (ubuntu runners ship/install gs) exercising the external path on
   a Typst PDF/A-2b output; pre-commit 5/5.
4. Non-regression: 307+1 preserved as the floor, new count reported
   honestly; grep sweeps (no stale refs, no #1879 as current, no
   `balanced: true` promised on 0.15.2, no PDF/X claimed for speedata).
5. Hard limits: every register row evidenced by a test or a doc line
   (15.7 asserts the register is complete).

## 6. Citations

- typst/typst#3143 (ICC unsupported / no native PDF/X) — hard limit.
- typst/typst#8652 open, PR #8207 unmerged — column balancing deferred.
- typst/typst#6948 closed-as-duplicate — wrap in `place` non-claim.
- typst/typst#6325 open — bottom `place` cut-off non-claim.
- Typst 0.15 changelog — PDF/UA-2 planned; PDF/UA-1 available (deferred
  by our gate, not by capability).
- Ghostscript pdfwrite `-dPDFX` distiller parameter (PDF/X-3 semantics;
  DefaultRGB/DefaultCMYK resource requirements) — external free path.
- markly 0.3.0 → `@preview/cetz:0.3.3` (LGPL-3.0) — rejection basis
  (ADR-0005 keeps cetz rejected).
- sheetwise 0.1.0 (MIT, compiler=0.14.0) — adoption basis; compile probe
  on 0.15.2 passed.
- Benchmarks for expectations only (not adoption): Prince/AH/InDesign/
  Typefi/speedata feature sets; Paged.js/Vivliostyle as prior context.
  speedata PDF/X is NOT confirmed and must never be cited.
