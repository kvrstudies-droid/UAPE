# Zero-Budget Feature Matrix — UAPE (ADR-0008 input)

Scope: feature completeness across the free stack only — Typst 0.15.2 (pinned),
Python, Font Awesome fonts, free Typst Universe packages (MIT/permissive),
Ghostscript (external, free). Commercial tools (Prince, Antenna House,
InDesign, Typefi, speedata) are benchmarks for expectations, never adoption
targets. Every score below is current-state, evidence-backed, and tied to a
disposition in `docs/adr-0008-feature-completeness.md`.

Score scale (per story × family): 0 = absent · 1 = primitive exists but
unwired/unvalidated · 2 = partial with named gaps · 3 = workable with
documented gaps · 4 = strong · 5 = complete for that story's needs on the
free stack.

## 1. Family audit (file:line, current state)

| Family | Current state (file:line) | Gap vs. free-stack capability | Disposition |
| --- | --- | --- | --- |
| Assembly / navigation | `master.typ:2-4` imports mitex/meander/wrap-it only; `master.typ:46` running header = doc-title + page counter; IR `src/uape_layout/schema.py:30-41` = heading/paragraph/list nodes only; contract §1 line 24 records the section-aware-heads (hydra) trigger; no `outline`/`ref`/`footnote`/`bibliography`/`cite` emitted by the template; no index, no recto/verso | Typst primitives for outline/ref/footnote/bib/cite exist and compile on the pin (probe-verified, ADR-0008 P1) but are unwired; index and recto/verso have no free native primitive wired | ADOPT primitive-verification controls (15.1); template wiring = DEFER with trigger (content requirement); index/recto/hydra = DEFER with triggers |
| Tables | `master.typ:152-162` native `table.header` with `colspan`/`rowspan`; breaking across pages native; header repeat probe PASSES on 0.15.2 (6 pages, header on p2); no `tablex` anywhere | Native covers header repeat + spans + breaking; `tablex` (MIT) adds no control the pin lacks | ADOPT validation controls (15.2, 15.3); REJECT tablex (no control gap) |
| Multi-column / floats | `src/uape_layout/layout_composition.py:162-164` fails closed on `columns != 1` (LCC-CST-001; test `tests/test_layout_composition.py:275`); `master.typ:183/185/338/346` figures are block-level (no `placement:`); no page floats, no text wrap, no pull quotes | Typst has `place`/`float`/`figure(placement:)` (0.12+) but wiring any of it changes the pinned baseline; column balancing absent on 0.15.2 (`balanced` rejected; #8652 open, PR #8207 unmerged) | DEFER wiring with trigger (approved layout change + baseline regeneration); non-claims recorded (ADR-0007 B, extended with #8207) |
| Print production | No bleed/crop/PDF-X/ICC code in `src/` (audit grep); `page(bleed:)` probe compiles (mediabox + 2×bleed); `pdf_standards=["a-2b"]` compiles; `qa_gate.py:216` accepts ICCBased (image-stream tolerance only); Ghostscript absent locally (`which gs` empty); markly 0.3.0 (MIT) transitively imports `@preview/cetz:0.3.3` (LGPL-3.0, rejected in ADR-0005) → offline compile fails; sheetwise 0.1.0 (MIT, compiler=0.14.0) compiles on the pin with explicit `regions` | No native PDF/X or ICC support in Typst (#3143 hard limit); no marks/imposition in template; no local gs for the external PDF/X path | ADOPT sheetwise fixture controls (15.5) + Ghostscript `-dPDFX` external path with fail-closed `LCC-PRN-001` (15.6) + CI live demo; REJECT markly (cetz/LGPL chain) |
| Accessibility | Tagged PDF on by default (`StructTreeRoot` present in probe); `/Alt` enforced (`src/uape_layout/rendering_harness.py` alt checks, LCC-ACC-001); PDF/A-2u pinned (`src/uape_layout/font_assurance.py:471/728/766`); PDF/UA-1 canary still fails (R-FA-8.2, `tests/test_font_assurance.py:349`); PDF/UA-2 is planned upstream, not available on 0.15.2 | No PDF/UA-1 certification, no PDF/UA-2, no reading-order claim beyond structure-channel order (§9) | DEFER PDF/UA-1 (trigger = first accessibility requirement + canary success); PDF/UA-2 = hard limit (upstream planned); non-claims in §11 |
| Variable data | `master.typ:6-8` `json(bytes(sys.inputs.ir_json))`, `master.typ:7-8` optional `layout_state` JSON, `master.typ:32-35` `doc_title` input override, `master.typ:242` block-order backfill; record iteration = manifest-driven loops in `rendering_harness`/`batch_orchestrator`; no contract clause yet | Channel works but is untested as a contract surface (no determinism/iteration controls) | ADOPT contract + tests (15.4): input-channel determinism, record-iteration completeness |
| Layout optimization | `src/uape_layout/layout_composition.py:1108` `ENERGY_WEIGHTS` (.35/.30/.20/.15, ADR-0007 A2), `layout_energy` :1184, `rank_layout_candidates`; "never learned" recorded | No learned weights (needs human-rated corpus + licensing), no global pagination (Woliński-style solver) | Keep current weights; DEFER learned weights and global pagination with named triggers (ADR-0008 §5) |

## 2. User-story scoring (0–5, current free stack with ADR-0008 in-scope items)

| Story | Assembly | Tables | Column/floats | Print | Access | Var-data | Optim. | Binding gaps (disposition) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 Book publisher | 3 | 4 | 2 | 2 | 2 | 3 | 4 | TOC/bib/footnotes unwired (trigger: content requirement); floats deferred (baseline); no native PDF/X (#3143) |
| S2 Magazine / catalogue | 2 | 3 | 1 | 2 | 2 | 3 | 3 | No page floats/wrap/pull quotes (deferred, baseline); section-aware heads hydra trigger; PDF/X external only |
| S3 Data-driven catalogue | 2 | 4 | 1 | 2 | 2 | 5 | 3 | Column layouts fail closed (v1 scope); print = external gs path; tables strong (native header/spans) |
| S4 Academic journal | 3 | 4 | 1 | 2 | 3 | 3 | 3 | Footnote/bib primitives verified but template-unwired; PDF/UA-1 deferred (canary trigger); balancing #8652/#8207 |
| S5 Print shop | 1 | 2 | 1 | 3 | 1 | 2 | 2 | Sheetwise fixture + gs PDF/X demo raise print from 1→3; ICC/CMYK native = hard limit (#3143); no imposition in template |
| S6 Accessible publishing | 2 | 2 | 1 | 2 | 3 | 2 | 2 | Tagged tree + /Alt + a-2u are strong (3); PDF/UA-1/UA-2 non-claims; reading order = structure channel only |

Scoring rules: scores never exceed what a test or probe demonstrates on the
pinned stack; a family with only deferred items scores ≤2; print shop gets no
credit for markly (REJECT — LGPL chain). Re-score triggers: any disposition
changing from DEFER to ADOPT, a Typst pin bump, or an upstream landing
(#3143, #8652, PDF/UA-2).

## 3. Hard-limit register (citations + free workaround)

| Limit | Citation / evidence | Free-path workaround | Claim status |
| --- | --- | --- | --- |
| No native PDF/X in Typst | typst/typst#3143 (ICC unsupported, open) | External Ghostscript `-dPDFX=true` + ICC profiles (demonstrated in CI; `LCC-PRN-001` fail-closed when gs absent) | External path only; PDF/X-3 semantics; conformance NOT validated (no free PDF/X validator) — non-claim |
| No native ICC / CMYK in Typst | typst/typst#3143 | Ghostscript `DefaultCMYKProfile`/`DefaultRGBProfile` conversion externally | Non-claim for in-PDF color management |
| PDF/UA-2 not available on 0.15.2 | typst changelog 0.15 (UA-2 "planned") | PDF/A-2u pin + tagged tree + `/Alt`; PDF/UA-1 deferred w/ R-FA-8.2 canary | Non-claim for UA-1 and UA-2 |
| No column balancing on 0.15.2 | `balanced` rejected on pin; typst/typst#8652 open, PR #8207 unmerged | Equal column widths + LCC measurement + `columns=1` fail-closed | Non-claim (never cite #1879) |
| Text wrap in `place` (#6948) | closed as duplicate; overlap example remains | Keep floats unwired; block-level figures | Non-claim |
| Content cut at page bottom (#6325) | open | Avoid bottom `place`; stem figures use measured contour placement | Non-claim |
| Global pagination / learned weights | no free implementation; needs licensed corpus / bounded solver eval | Deterministic bounded solver + fixed weights (ADR-0005/0007) | Deferred with triggers |
| markly bleed/marks | markly 0.3.0 imports cetz 0.3.3 (LGPL-3.0, ADR-0005 rejected) | sheetwise (MIT, self-contained) fixture for marks/imposition | markly REJECTED; reopen = permissive marks package |
| Ghostscript not installed locally | `which gs` empty in dev sandbox | CI-only live demo (ubuntu runner installs gs); local tests = command construction + fail-closed (monkeypatched) | Local conversion non-claim; CI demonstrates |

## 4. Deferred items with named triggers (summary)

| Item | Trigger to reopen |
| --- | --- |
| Template wiring of outline/ref/footnote/bibliography | Approved content requirement (book/journal) + baseline regeneration |
| Page floats / text wrap / pull quotes / template columns | Approved layout change + visual-baseline regeneration with manifest reason |
| Section-aware running heads (hydra) | Contract §1 section-head requirement |
| Index, recto/verso | Publisher requirement + free primitive wired |
| tablex | Native control gap demonstrated (e.g. header-repeat regression on pin) |
| markly | Permissive (non-LGPL) marks package, or cetz relicensed/dropped |
| PDF/UA-1 | First accessibility requirement accepted + R-FA-8.2 canary succeeds |
| PDF/X-4, native ICC | Upstream typst/typst#3143 resolution |
| Learned energy weights | Human-rated layout corpus with compatible license + evaluation protocol |
| Global pagination (Woliński-style) | Bounded-solver evaluation on pinned env + license clearance |
| HTML export | Stable upstream release + explicit need |
