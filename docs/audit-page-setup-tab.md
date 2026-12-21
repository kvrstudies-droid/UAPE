# Audit — Operator Studio · Page Setup tab (Phase 0, read-only)

**Auditor role:** principal FDE / UI-UX lead / front-end lead / a11y reviewer / security reviewer / QA lead
**Date:** 2026-12-19 · **Branch:** `arena/b2f3179e-uape` · **Code audited:** `b5efdec`

## 0. Baseline correction (evidence discipline)

The mission brief cites `main @ 651d76c, 453 passed / 2 skipped, INV-001..032, gate 33/33`.
That baseline is stale. Verified actual state at audit time:

| Item | Brief says | Verified actual |
|---|---|---|
| main | `651d76c` | **`0d13d6a`** (PRs #23, #24 merged after the brief's baseline) |
| suite | 453 passed / 2 skipped | **480 passed / 2 skipped** (`.venv/bin/python -m pytest -q tests/`) |
| invariants | INV-001..032 | **INV-001..INV-036** (gap-closure round added 033..036) |
| gate | 33/33 | **37/37** (`scripts/build_release_manifest.py --outdir dist-release`) |
| gate target | 33/33 → 39/39 | mapped to **37/37 → 43/43** (INV-037..INV-042 unchanged in name) |

Several brief-listed "KNOWN DEFECTS" were repaired after that baseline (PRs #23/#24).
Section 2 verifies each against the current code and reports truth, not the stale list.

## 1. Gating questions

**Q1 — Is the tab needed?** **YES.** The tab owns the document's page/typography/template
layer: 20+ state leaves (`page.*`, `typography.*`, `template.*`, `src/uape_layout/studio/state.py:23-75`)
that feed every export's `#set page` / `#set text` emission (`src/uape_layout/studio/render.py:183-232`).
Removing the tab would orphan these leaves (INV-018 violation: no control, no `no_ui`) and leave
exports with no operator-facing geometry/typography control at all.

**Q2 — Does it fit the hood (named repairs)?** **YES, with the repairs named in §6.**
Fits the existing architecture: one control registry (INV-018/021/036), one audited write gate
(`state.apply_change`, INV-020), one pure emitter (`render.emit_typst_source`, CI-exercised),
one live diagram (`page_diagram_svg`). The repairs are schema renames + a typed length/unit
layer + validation module + UI rebuild + emitter completion + template layering — all inside
the established contracts. No new dependency required (pure Python + existing NiceGUI 4.2).

**Q3 — What is the bar?** The standards listed in the mission bar (§4 maps each to dimensions):
WCAG 2.2 (1.4.3, 2.4.3, 2.4.6, 2.4.7, 3.2.2, 3.3.1–3.3.4), ISO 9241-143:2012, NN/g form heuristics
(#3, #5, #9 + blur validation), Baymard form/layout rules, Material Design text fields,
Apple HIG (Entering data), Typst `page`/`text`/`par` semantics, CSS Paged Media L3, print
production (bleed 0.125in, PDF/X, TrimBox/BleedBox/MediaBox), JSON-schema naming conventions,
OWASP Input Validation (allowlist; validation ≠ sanitization; untrusted input), i18n key
convention `<product>.<screen>.<component>.<purpose>[.<variant>]`, optimistic/draft state rules.

## 2. KNOWN DEFECTS — verification against current code

| # | Brief claim | Verified status (observed) | Evidence |
|---|---|---|---|
| K1 | font picker subset | **PARTIALLY REPAIRED** — pickers are registry-dispatched curated allowlist (`list_font_families()`, FA R-FA-7.1 excludes system fonts), 4 font controls covered; but naming is `typography.base_family` not the target `typography.font.family`, and `font_stack` ordering UX is a plain multiselect | `controls.py:93-105`, `registry.py:297-316` |
| K2 | `typography.lang` single-value (no te+en) | **REPAIRED** — `lang_extras[]` + `font_stack[]` exist; INV-035 `script_warnings` shown in UI | `state.py:65-68`, `studio_app.py:215-221`, `registry.py` `LANG_SCRIPTS` |
| K3 | template picker current-only | **PARTIALLY REPAIRED** — `template_ids()` = registry + `*.typ` scan (current + master + others); but template is **not a layer** (no `applied_hash`, no `overridden_fields`, selection is decorative metadata) | `registry.py:225-242`, `state.py:70-74` |
| K4 | Import validation not wired | **REPAIRED** (PR #23/#24) — `run_import` pipeline with per-category `checks_run`, `ImportValidation` report state, visible report panel | `adapter.py:101+`, `state.py:87-116`, `studio_app.py:272-319` |

## 3. INFERRED DEFECTS — verification

| # | Inference | Verdict | Evidence (observed) |
|---|---|---|---|
| I1 | duplicate ownership `page.header.*`/`page.footer.*` vs `header.*`/`footer.*` | **CONFIRMED (schema-level)** — legacy `HfLegacy` still lives in `Page`; no writable control (NO_UI: "legacy field moved to header tab") so no dual-write, but the schema still carries both vocabularies | `state.py:43-58`, `controls.py:333-338` |
| I2 | `page.margin.link` ambiguous ("hyperlink" vs linked sides) | **CONFIRMED** — `link: bool` on Margin means "lock sides together"; name collides with hyperlinks used everywhere else (segments/nav) | `state.py:28`, `controls.py:83` |
| I3 | unit strings interpolated raw into Typst (injection) | **CONFIRMED** — `size: ` + `str(state.typography.base_size)` spliced as raw Typst code; `_q()` only quotes strings and is itself injectable via trailing backslash (`\"`-escape of `\\` unbalanced) | `render.py:218-220`, `render.py:174-177` |
| I4 | `typography.line_height` multiplier vs Typst `leading` | **CONFIRMED** — value "1.4" is a multiplier but named `line_height`; never emitted at all (no `par.leading` in source) | `state.py:64`, `render.py:218-220` |
| I5 | `numbering.style` enum vs Typst pattern | **CONFIRMED** — enum is `none\|arabic\|roman` (3 values, asymmetric casing in comments) vs Typst patterns `"1" "i" "I" "a" "A"`; numbering never emitted | `registry.py:40`, `render.py:214-216` |
| I6 | `page.paper` conflates media and trim | **CONFIRMED** — single `paper: a4\|a5\|letter\|legal\|custom`; no media/trim split; `custom` has no width/height fields; no bleed/media model | `state.py:49-50`, `registry.py:38` |
| I7 | `page.columns` not a Typst page property | **DISPUTED — resolve in P4 by compile test.** Typst ≥0.11 documents `page.columns`; the house emission bar (mission P4) mandates `#columns(n)[...]` block. Current code emits **neither** | `render.py:214-216` (absent) |
| I8 | `page.facing` vs `binding`; missing inside/outside | **CONFIRMED** — `facing: bool` exists, never emitted; Typst `binding`/margin `inside/outside` absent; margins model `left/right` only while bleed models `inside/outside` (two vocabularies) | `state.py:23-35`, `render.py` |
| I9 | no `margin.gutter` | **CONFIRMED** — no gutter in schema; `page.columns` exists without a column gap control | `state.py:23-29` |
| I10 | template change silently overrides operator margins | **CONFIRMED-INVERSE** — worse: template change overrides **nothing** (nothing consumes template at emit); `sync_template_version` writes `template.version` only; no `applied_hash`/`overridden_fields`; no audited apply/reset | `studio_app.py:196-205`, `render.py:183-232` |
| I11 | no aria-live error region | **CONFIRMED** — no error UI of any kind exists on the tab (no validation at all); no `aria-live`/`role=alert` anywhere in the studio | `studio_app.py:81-145` (bind), `175-232` |
| I12 | no unit field; inconsistent Reset naming | **CONFIRMED** — lengths are free strings ("2.5cm"); reset ids: `page_setup.reset`, `arrange.reset`, `header.reset`, `footer.reset`, `marketing.reset`, `community.reset`, `seo.reset`, **`seo.social_reset`** (pattern break); `page_setup.reset` button help claims "reset page.* + typography.*" but `reset_section(section="page")` resets **only `page`** (label lies) | `controls.py:107,156,161,164,183,198,212,230`, `studio_app.py:230-232`, `state.py:461-470` |
| I13 | no state revision / optimistic lock | **CONFIRMED** — `apply_change` has sequence audit but no `state.revision`; `save_state` writes disk on every keystroke; no draft/commit/rollback | `state.py:439-459`, `adapter.py:32-39` |
| I14 | `seo.lang` fallback to `typography.lang` | **REFUTED as missing — it exists**: `out["seo.lang"] = seo.lang or s.typography.lang` (cross-tab coordination partially present) | `src/uape_layout/studio/metadata.py:65` |
| I15 | page geometry silently dropped from export | **CONFIRMED (new finding, severity HIGH)** — `emit_typst_source` emits only `paper`, `flipped`, `lang`, `font`, `size`; margins, bleed, numbering, columns, facing are **never emitted**. The live diagram shows margin/bleed state that does not reach the output (WYSIWYG lie) | `render.py:205-232` vs `studio_app.py:224-228` |

## 4. Claim · source · verified · observed/inferred

Bar citations follow the mission brief's named clauses (standards documents are not
reachable from this sandbox — clause names/numbers are as listed in the bar; every
"verified" claim below is backed by a local file:line or command output).

| Claim | Source (bar) | Verified | Observed / Inferred |
|---|---|---|---|
| Errors are identified per-field | WCAG 3.3.1 / ISO 9241-143 §forms | ✗ no error UI exists | observed (`studio_app.py:81-145`) |
| Every input has a visible label + instructions | WCAG 3.3.2, 2.4.6 / Material text fields | partial: labels exist but show **raw state keys** (`page.margin.top`); registry `help` never rendered | observed (`controls.py:79-83`, `studio_app.py:81-145`) |
| Errors suggest the fix | WCAG 3.3.3 / NN/g #9 | ✗ no validation, no messages | observed |
| Error prevention (review/confirm/undo) | WCAG 3.3.4 / NN/g #5 | ✗ writes on every keystroke, no undo; Reset label misdescribes effect | observed (`studio_app.py:87-89`, `state.py:461-470`) |
| Logical tab order + visible focus | WCAG 2.4.3, 2.4.7 | unverified on render (row-order DOM exists; no focus customization) | inferred — verify in P3 via Playwright |
| Contrast AA for text/UI | WCAG 1.4.3 | unverified on render (default Quasar theme) | inferred — verify in P3 |
| On-input side effects controlled | WCAG 3.2.2 | ✗ each keystroke writes state + disk (`on_value_change` → `write` → `save_state`) | observed (`studio_app.py:87`, `adapter.py:32-39`) |
| Validate after blur, not submit-only | NN/g blur validation | ✗ no validation at all (neither blur nor submit) | observed |
| Constrain inputs to prevent slips | NN/g slips/mistakes | partial: selects constrained by registry; lengths are free text | observed (`controls.py:79-87`) |
| Single-column forms; don't split one entity | Baymard layout | ✗ 3–4 column rows; margins split across row (entity = margin set, shown as 4 unrelated inputs); bleed in another row | observed (`studio_app.py:182-193`) |
| Field description in close proximity | Baymard / Material assistive text | ✗ `help` text exists in registry but is never rendered | observed (`controls.py:30` vs `studio_app.py:81-145`) |
| Label + input + assistive text state model | Material text fields | ✗ label only (raw key) | observed |
| Required marking + note | Material | ✗ no required concept shown (all fields effectively optional) | observed |
| Dynamic validation, expected tab order, combo for text+list | Apple HIG Entering data | ✗ / partial (multiselect exists for stacks) | observed |
| Typst `#set page` receives page geometry | Typst page element / CSS Paged Media L3 | ✗ only `paper` + `flipped` emitted | observed (`render.py:214-216`) |
| left/right **mutually exclusive** with inside/outside | Typst margin semantics | n/a today (neither emitted); state mixes L/R margins with I/O bleed — must be modeled before emission | observed (`state.py:23-35`) |
| Bleed 0.125in standard; TrimBox/BleedBox/MediaBox | Print production / PDF/X | ✗ no bleed emission, no box metadata | observed |
| One casing, lowercase closed-set enums, no pass-through | JSON-schema naming | ✗ `numbering.style` values `arabic\|roman` (not lower-case word-set of the target enum), `line_height` vs `line_spacing`, `link` vs `sides_locked`, `paper` vs `media`+`trim` | observed (`state.py:23-74`) |
| Allowlist validation; validation ≠ sanitization; untrusted input | OWASP Input Validation | partial: import pipeline is allowlist-typed; **page inputs are unvalidated raw strings routed into Typst source** | observed (`import_pipeline.py` vs `render.py:218-220`) |
| i18n keys `studio.page_setup.<control>.<purpose>`; no hard-coded English | i18n convention | ✗ zero locale dictionaries in repo; all strings hard-coded English | observed (grep `i18n|locale|gettext|babel` → no hits) |
| Draft is speculative; roll back on failure; no temp in real list | Optimistic/draft state rules | ✗ no draft/commit layer; partial: audit trail + reset records exist | observed (`state.py:439-459`) |

## 5. 17-dimension scorecard (0–4)

| # | Dimension | Score | Evidence summary |
|---|---|---|---|
| D1 | clarity / mental model | 2 | Tab purpose clear; media/trim/bleed/gutter/template concepts absent or muddled (I6, I10) |
| D2 | IA / grouping | 2 | Row clusters exist (paper/margins/bleed/misc/typography) but no section headings, Baymard column layout violates |
| D3 | visual hierarchy | 2 | One heading + live diagram with caption; no section labels; reset buried at end |
| D4 | form design / labels / defaults | 1 | Labels = raw state keys; helper text never rendered; no error text; sane registry defaults |
| **D5** | **field naming (CRITICAL)** | **1** | `margin.link`, `paper` conflation, `line_height` misnomer, `numbering.style` enum, `base_family` vs `font.family`, margin L/R vs bleed I/O, `seo.social_reset`; labels are keys |
| D6 | error prevention / messages / recovery | 1 | No validation/errors/undo; keystroke commits; Reset help text misdescribes effect (I12) |
| **D7** | **accessibility (CRITICAL)** | **1** | No error identification/suggestion/announcement at all (3.3.1/3.3.3 fail outright); no aria-live; focus/contrast unverified on render |
| D8 | responsive | 1 | Fixed `w-64/w-56` widgets in non-wrapping rows; small-viewport overflow |
| D9 | consistency with other tabs | 2 | Shared `bind()` gives uniform (if poor) labeling; reset naming inconsistent (I12) |
| D10 | discoverability | 2 | Tab naming good; template version-sync behavior hidden; help undiscoverable |
| D11 | expert efficiency / novice safety | 1 | No shortcuts/undo/batch; novices face raw keys and silent accepts |
| D12 | localization | 1 | All-English hard-coded strings; no i18n key scheme (observed grep) |
| **D13** | **print/export semantics (CRITICAL)** | **0** | Geometry/numbering/columns/facing **never reach output**; no media/trim/bleed model; no PDF boxes; leading unconverted (I15, I3-I9) |
| **D14** | **cross-tab coordination (CRITICAL)** | 2 | seo.lang fallback exists (I14); header/footer single-writable-owner via NO_UI (I1 legacy lingers); no GeometryChanged/staleness; no template override recording |
| **D15** | **backend coordination (CRITICAL)** | 2 | Audited single write gate + sequence + no wall-clock (INV-020 green); but no draft/commit, no `state.revision`, raw exception text to operator (`f"Export rejected: {exc}"`), no compile-error→control mapping, no migration table |
| **D16** | **security/sanitization (CRITICAL)** | **1** | Import pipeline allowlist-strong; **Page Setup lengths/base_size spliced raw into Typst source**; `_q()` backslash-injectable; no typed parse→re-serialize (I3) |
| D17 | feasibility / state ownership | 3 | Pydantic model + registry machine-checks + legacy-append select handling + audited reset; no optimistic lock (I13) |

**Critical dimensions ≤ 1:** D5=1, D7=1, D13=0, D16=1 → **current state: NOT QUALIFIED.**
This is the premise of the mission (the brief's own defect list). Per protocol the verdict is
reported here; remediation P1–P5 is the qualification path; the hard stop fires at **P6** if any
critical dimension is still ≤ 1 after the fixes (that is when "report and pause" gates the merge).

## 6. Hard-stop evaluation

| Hard stop | Status |
|---|---|
| registry orphans at P0 | **NOT TRIGGERED** — `check_control_coverage()` (INV-018) passes in gate 37/37; every schema leaf has exactly one control or `NO_UI` entry (`controls.py:325-402`) |
| any Critical dim ≤ 1 | **REPORTED** (§5) — remediation is the mission; P6 re-scores and pauses if still ≤ 1 |
| `page.header.*` vs `header.*` cannot be separated without breaking INV-018 | **NOT TRIGGERED** — INV-018 already exempts legacy via `NO_UI`; removal + migration can keep INV-018 green (P1) |
| Typst emission cannot be made typed | **NOT TRIGGERED** — pure-Python parse→validate→re-serialize layer is feasible in `render`/new module (P2/P4) |
| a11y contract cannot be verified on NiceGUI render | **NOT TRIGGERED** — Quasar DOM exposes labels/focus/ARIA to Playwright probes (P3 verification) |
| template layering cannot record overrides | **NOT TRIGGERED** — `applied_hash` + `overridden_fields[]` + audited apply/reset are state-tractable (P5) |
| 453-test baseline regresses | monitored — actual baseline is **480 passed / 2 skipped** (held) |
| gate 33/33 drops | monitored — actual baseline is **37/37** (held) |
| a rename breaks saved state without a migration | **TO ENSURE IN P1** — schema_version bump + migration table required before any rename lands |

## 7. Verdict

**VERDICT: NOT QUALIFIED in current state (as expected).** The tab is needed and fits the hood;
four critical dimensions (D5, D7, D13, D16) score ≤ 1 and must be lifted above 1 — to ≥ 3 where
the bar demands proof — by the P1–P5 remediation. 15 of 16 inferred defects confirmed
(I14 refuted — already implemented). One new HIGH-severity finding beyond the brief's list:
**operator page geometry never reaches the export (I15)**.

Remediation map: P1 renames §3 I1/I2/I4/I5/I6/I8/I12 + deliverable 2 · P2 fixes D6/D16 (I3, I11, I13-part) ·
P3 rebuilds D1–D4/D7–D12 · P4 fixes D13 (I7/I9/I15) · P5 fixes D14/D15 (I10, I13) · P6 re-scores,
adds INV-037..042, holds suite + gate.
