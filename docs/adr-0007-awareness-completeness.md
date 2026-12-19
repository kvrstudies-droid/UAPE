# ADR-0007: Awareness completeness and layout optimization (bounded closure)

- **Status:** Accepted (decision gate — committed BEFORE implementation)
- **Date:** 2026-12-17
- **Follows:** ADR-0002 (CWC), ADR-0003 (FA), ADR-0004 (fonts), ADR-0005
  (LCC), ADR-0006 (VCC) — none reopened architecturally; this ADR extends
  LCC by **non-semantic amendment A2** (contract §13 rules) and adds
  controls elsewhere.
- **Branch:** `arena/0ef20f2a-uape` (no deviation)
- **Confidence:** High (five Phase-1 probes executed against the pinned
  stack; every disposition below cites file:line or probe output)

## 1. Mission and bounded scope

The four awareness layers (CWC, FA, LCC, VCC) are built but not "any
content" complete. This ADR selects a **bounded** closure set via a
weighted gate and defers the rest with named triggers. It does NOT
attempt to close everything.

**In scope (selected):**
1. **Gap A — layout objective function**: a deterministic energy scorer
   (alignment / overlap / whitespace / balance) over LCC block boxes,
   with candidate ranking and a new failure code `LCC-ENG-001`.
2. **Gap C — layout-non-convergence detection**: an explicit preflight
   issue code for Typst's non-convergence warning, with a real-repro
   control proving the gate fails (exit code alone is blind — proven).
3. **Gap B — multi-column/float/balanced non-claims**: keep the existing
   fail-closed solver boundary, update non-claims with corrected issue
   evidence (no #1879), pin the boundary by test.
4. **Gap D disposition**: keep the a-2u extraction probe + ToUnicode as
   the closed subset; **reject seenread** with measured evidence.

**Accepted as already closed:** Gap E (vision-in-the-loop: VCC K-pass +
SSIM fidelity + structured verdicts; VLM optional per ADR-0006 §6/§7).

**Deferred with named triggers:** Gap F (image semantics), Gap G
(PDF/UA-1), Gap H (baseline grid).

## 2. Phase 0 — current-state audit (file:line)

| Gap | What exists today (file:line) | Verdict |
| --- | --- | --- |
| A. Layout objective | LCC is a **constraint solver only**: REQUIRED rows `w ≤ column_width`, `h ≤ max_height`, `w ≥ min width`, aspect, `w ≤ native` (`src/uape_layout/layout_composition.py:572-578`) + WEAK preferred-size suggestions (`:583-586`). Grep for `score\|energy\|objective\|cost\|rank` in `layout_composition.py` = **zero hits**. Contract: hard → `LCC-CST-001`, soft "recorded, never fail" (§5, contract:127-134); widow/orphan costs are Typst's (`master.typ` costs policy, guard R-LCC-8.7 contract:229-233) | **Gap real** — no scoring path of any kind |
| B. Multi-column / floats | `PageSetup.columns` validator **fails closed** at `columns≠1` (`layout_composition.py:155-162`, `LCC-CST-001`); pinned by `tests/test_layout_composition.py:277`. Template is single-flow: no page `#columns` in `master.typ` (the `columns:` occurrences at `master.typ:49/:151` are **table** column widths). Contract §1 already records multi-column / cross-page-float / balanced-grid out of scope (contract:23-27) | **Closed by fail-closed + non-claims** (evidence stale — updated by A2) |
| C. Layout non-convergence | `audit_typst_warnings` (`src/uape_layout/typst_preflight.py:48-68`) classifies **every** warning as fail-closed (`typst/warning` → `compile_typst_source` raises, `:71-96`); no dedicated issue code, no control using the real warning text | **Mechanism exists; no dedicated detection or control** |
| D. Text-extraction fidelity | FA a-2u extraction probe `check_extraction_probe` (`src/uape_layout/font_assurance.py:427-483`, R-FA-5.2/5.3) with positive+negative controls (`tests/test_font_assurance.py:193/:197`); ToUnicode checks (`qa_gate.py:74/:156/:264`); PDF/UA probe helpers (`font_assurance.py:471/:728/:766`). No glyph-outline/render-equivalence proof | **Partially closed** (probe + ToUnicode); seenread-style proof absent |
| E. Vision-in-the-loop | VLM optional callback never auto-invoked (ADR-0006 §6/§7, `convergence_engine.py:159/:332-356`); deterministic loop = K-pass convergence + structured `VisualDefect` verdicts + source-vs-render SSIM fidelity (`vision_critic.py:1113`) | **Closed (accepted)** — matches PaperFit's closed-loop claim deterministically |
| F. Image semantics | `ImageNode` has no semantic fields (`src/uape_layout/schema.py:60-71`); `ImageDecision` = focal/quiet zones/palette/contrast/`saliency_peak_ratio`/no-upscale (`layout_composition.py:182-200`); spectral-residual saliency per contract §7. **No face/subject detection, no `text_safe_area` / `text_surface_policy`** | **Gap real**; face detection already named out-of-scope (contract:25) |
| G. PDF/UA | Renderer pins `pdf_standards=["a-2u"]` (`typst_renderer.py:128`); FA carries a **UA-1 deferral canary** `pdf_ua1_probe_failure_reason` (`font_assurance.py:775-798`, R-FA-8.2 — corpus cannot pass because equations lack an alt channel) with control `tests/test_font_assurance.py:349`; alt-text mechanics enforced via `/Alt` (`rendering_harness.py:318-328`) + `test_alt_text_missing_fails_closed` | **Deferred with an active tripwire** (ADR-0003) |
| H. Baseline grid | Grep `baseline grid\|gridlock\|lock(` over `src/`, `contracts/`, `master.typ` = **zero code hits**; contract §1 names "baseline grid (gridlock trigger)" (contract:25) | **Absent; trigger already named** |

## 3. Phase 1 — gap analysis and the five probes

### Probe results (executed 2026-12 against the pinned stack)

| # | Probe | Result |
| --- | --- | --- |
| P1 | PR #5017 "New flow layout, with multi-column floats" | **MERGED 2024-09-25** (GitHub API) — the flow-layouter rewrite **is** in 0.15.2; multi-column floats exist in Typst, LCC simply does not solve them (fail-closed, §2B) |
| P2 | `columns(balanced: true)` on typst-py **0.15.2** | **ERROR: `unexpected argument: balanced`** — not available on the pin; plain `#columns` compiles. Issue #8652 (column balancing improvement) **open** |
| P3 | gridlock 0.4.0 (Unlicense, `compiler = "0.13.0"`) on 0.15.2 | **INCOMPATIBLE**: `lock()` fails `cannot compare length and string` (its `text.top-edge` arithmetic); retry with `top-edge`/`bottom-edge` set still fails `cannot compare 35.75pt with 1em`. Not adoptable without forking |
| P4 | seenread on a real FA-font Typst PDF (subset Type0 fonts, pymupdf extraction correct) | **License: AGPL-3.0-or-later OR LicenseRef-Commercial.** Verdicts on a clean document: **7 SAME / 7 DIFFERENT / 0 UNKNOWN** — false DIFFERENTs on Latin word segmentation (`"Headi"` vs `"Latin"`) and on Telugu (reconstruction inserts U+FFFD: `తెలు�గు�`). Not adoptable as a gate (false-positive rate would fail green builds) |
| P5 | Convergence warning via typst-py | Plain `typst.compile` **returns the PDF (exit-code blind)**; `compile_with_warnings` surfaces **0.15.2 text: `document did not converge within five attempts`** (+ `... did not stabilize` sub-warnings; the older issue text was `layout did not converge within 5 attempts` — both MUST match); repo gate `compile_typst_source` **FAILS** on it (generic `typst/warning`) |

### Gap-by-gap analysis

| Gap | Real in code? | Cost to close | Blocks "any content"? | Vehicle |
| --- | --- | --- | --- | --- |
| A | Yes (§2A) | Pure Python over existing plan boxes; no dependency; must keep plan bytes/solver untouched (R-LCC-10.1) | Quality, not correctness — but it is the missing objective layer every cited work (O'Donovan, LayoutDM, DesignEval, CAL-RAG, Crit-to-Craft) treats as table stakes | **Contract amendment A2** (new §14 + `LCC-ENG-001`) |
| B | Boundary already fails closed | Non-claims text + verified pin (exists, `:277`) | No — product is single-flow; multi-column would be a new content class | Non-claims (A2 §11) + existing control |
| C | Mechanism exists, code indistinguishable from generic warnings | Regex + issue code + real-repro control (~small) | Yes for pathological templates: a non-converging document currently fails as a generic `typst/warning` with no diagnosis; and exit code alone is **proven blind** | Tests + `typst_preflight` refinement (covered by existing R-VCC-7.1; no contract bump) |
| D | Probe/ToUnicode closed; outline proof absent | seenread rejected on license **and** measured accuracy; a-2u path needs no change | No — extraction is correct on the FA corpus today (pymupdf text verified in P4) | Non-claims (A2 §11) with rejection evidence + trigger |
| E | Closed | — | — | Accepted (ADR-0006) |
| F | Yes (§2F) | Face/subject detection needs a pinned offline model — new dependency class, determinism risk | No for text-heavy content; yes for photo-heavy content classes | Defer-with-trigger |
| G | Deferred with canary | UA-1 needs corpus changes (equation alt channel) — ADR-0003 territory | No for archival a-2u delivery | Defer-with-trigger (canary tested) |
| H | Absent | gridlock incompatible (P3); native baseline-grid would touch master.typ pagination — out of bounded set | No (leading is uniform today) | Defer-with-trigger |

## 4. Weighted decision gate

Dimensions (weights sum 100): 'any content' impact (30) · cost/risk,
higher = cheaper/safer (25) · evidence readiness (20) ·
determinism/offline fit (15) · contract fit, extends-not-forks (10).
Scores 1–5. Adopt the challenger only if it beats the incumbent by ≥5
and no stop condition fires.

| Option | Scores | Weighted |
| --- | --- | --- |
| **B. Bounded closure**: A (energy + `LCC-ENG-001`) + C (non-convergence control) + B/D non-claims with corrected evidence + E accepted + F/G/H deferred-with-trigger | 5, 4, 5, 5, 5 | **91.0** |
| A. Status quo + documentation only | 2, 5, 4, 5, 4 | 75.0 |
| C. Full awareness push: multi-column solver + UA-1 now + gridlock fork + seenread gate + face detection | 5, 1, 3, 2, 1 | 54.0 |
| D. seenread-first extraction hardening | 2, 2, 3, 3, 3 | 53.0 |

**Decision: Option B.** Margin +16 over next-best. Stop conditions: all
clear — entry points known, no new package required (energy is pure
numpy-free arithmetic on plan boxes), Typst/typst-py pinned, FA inventory
untouched, every check bounded (O(n²) pairwise boxes, n small), gridlock
and seenread rejected on probe evidence rather than adopted blind.

### Per-item dispositions

| Item | Disposition | Trigger / evidence |
| --- | --- | --- |
| A. Layout objective function | **ADOPT** — `layout_energy` + `rank_layout_candidates`, clauses R-LCC-14.x, code `LCC-ENG-001`, amendment A2 (non-semantic: plan schema, solver bounds, existing codes unchanged; energy is computed on demand, **never stored in plan bytes**) | — |
| B. Multi-column / balanced / floats | **ACCEPT (fail-closed) + non-claims updated** — no solver work; citations corrected: PR #5017 merged (floats exist), #6948 closed-duplicate (overlap example remains), #6325 open (place cut at page bottom), `balanced: true` absent on 0.15.2 (P2), **#1879 must not be cited** (fixed 2023) | Reopen when a product requirement needs page columns ⇒ new ADR, solver extension |
| C. Convergence detection | **ADOPT (controls)** — dedicated issue code `typst/layout-nonconvergence` matching both warning spellings; real-repro control (gate fails) + exit-code-blindness control (plain compile returns PDF) | — |
| D. seenread-style glyph proof | **REJECT** (recorded, not silently dropped) — AGPL-3.0-or-later OR commercial **and** 7/14 false DIFFERENTs on a clean FA-font Typst PDF (P4) | Reopen if: permissive license AND <1% false-DIFFERENT on the FA corpus AND Telugu reconstruction without U+FFFD |
| E. Vision-in-the-loop | **ACCEPT as closed** — deterministic visual loop exists; VLM stays optional (ADR-0006 §6, G7 persistence trigger) | — |
| F. Image semantics (face/subject, text-surface policy) | **DEFER-WITH-TRIGGER** — contract §1 already excludes face detection | Trigger: offline, version+license+SHA-256-pinned subject detector in the FA-style provenance discipline, plus `text_safe_area`/`text_surface_policy` clauses when adopted |
| G. PDF/UA-1 | **DEFER-WITH-TRIGGER** — ADR-0003; canary `pdf_ua1_probe_failure_reason` (R-FA-8.2) must keep failing | Trigger: corpus gains an equation-alt channel and the UA-1 probe succeeds → ADR-0003 revisit |
| H. Baseline grid | **DEFER-WITH-TRIGGER** — gridlock 0.4.0 incompatible on 0.15.2 (P3); forking is out of the bounded set | Trigger: a gridlock release declaring 0.15 compatibility that passes a vendored probe, or a native LCC baseline-grid clause when content requires it |

**Rejected candidates stay rejected:** OpenType.js, Pango, WeasyPrint,
ReportLab, Yoga, kiwi.js (no reversing evidence); seenread joins the
rejected list with measured evidence; gridlock is deferred (incompatible),
not rejected forever.

## 5. Affected surfaces, migration risk, reversibility

- **Affected:** `contracts/layout-composition-1.0.0.md` (new §14, §10
  row, §12 rows, §11 non-claim evidence, §13 **Amendment A2** — no file
  rename, `LCC_VERSION` stays `1.0.0` per §13 rules: plan schema, solver
  bounds, thresholds of existing analyses, and existing failure-code
  semantics unchanged); `layout_composition.py` (energy + ranking +
  `LccFailure.ENG`); `typst_preflight.py` (non-convergence issue code);
  new controls in `tests/test_layout_composition.py` + a dedicated
  convergence control file; AGENTS/SKILL "12 codes" → 13.
- **Not touched:** plan JSON schema (energy never enters plan bytes),
  solver, renderer, master.typ, ADR-0002–0006 decisions, FA inventory,
  VCC contract (R-VCC-7.1 already requires fail-on-warnings).
- **Migration risk: low** (additive). **Reversibility: high** (revert
  the A2 clauses/functions; enum entry removal is a one-line revert).
- **What would change this decision:** a product requirement for page
  columns; a compatible gridlock release; a permissive, accurate
  seenread-class prober; UA-1 corpus readiness; a pinned offline subject
  detector; a Typst release shipping `columns(balanced: true)`.

## 6. Non-claims

No aesthetic-quality guarantee beyond the named energy terms (the score
is a deterministic structural proxy, **not** human aesthetics) · no
multi-column/balanced-column/float optimization (fail-closed; corrected
citations above) · no OCR · no glyph-outline render-equivalence proof
(seenread rejected with evidence) · no face/subject detection · no
PDF/UA-1 certification (canary active) · no baseline-grid enforcement ·
no claim that exit codes detect Typst warnings (proven blind; warnings
path only) · energy weights are recorded constants, not learned
preferences · cross-environment numeric equality of energy floats is
pinned only to the tested builds (inherits LCC §11).
