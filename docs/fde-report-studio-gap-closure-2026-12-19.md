# FDE Report — Operator Studio gap closure (Import pipeline · mixed-script · registries)

Date: 2026-12-19 · Branch: `arena/b2f3179e-uape` · Base: main `651d76c` · Stack: NiceGUI 4.2.0 (unchanged)

## 1. Release verdict

**PASS.** All four reported gaps closed:

1. **CRITICAL — Import validation & security**: the Import tab's "Run import" now runs the FULL
   per-source pipeline (`uape_layout.studio.import_pipeline.run_import`): file validation
   (format allowlist md/typst/html/json, `MAX_SOURCE_SIZE` = 10 MB, strict UTF-8, filename
   policy — no `..`, no absolute paths, no symlinks) → AST guard on executable fenced blocks
   (existing `ast_guard.validate_stem_ast`) → PR #17 link extraction with scheme allowlist
   (http/https/mailto/tel) and recorded rejections → INV-023 classification → PR #16 collision +
   duplicate detection → sandbox policy check (bwrap+prlimit recorded) → candidate registration
   (candidates only, INV-024) → validation report panel (errors[] / warnings[] / rejections[] /
   per-file rows / collision + duplicate reports / sandbox row). Status `clean | degraded`:
   any error or rejection → degraded, never clean. Nothing is dropped silently (INV-006).
   Latent bug fixed along the way: the old handler imported a non-existent module
   (`uape_layout.docling_import`) and would crash on any upload.
2. **SCHEMA — mixed-script typography**: `typography.lang` kept (primary), added
   `typography.lang_extras[]` (multi-select, language registry) and `typography.font_stack[]`
   (ordered fallback chain). Typst emission is now
   `#set text(lang: "en", font: ("Libertinus Serif", "Noto Sans Telugu"), size: 11pt)` — the
   master.typ `te-fonts` shape. INV-035: declared extra-script without a supporting registry
   font produces a warning (warn-only, never blocks).
3. **UX — font picker**: `typography.base_family`, `typography.font_stack[]`, and both
   Header/Footer segment font pickers now query the FA assured font registry
   (`adapter.list_fonts()` → `{family, scripts[], path, license}` from `fonts/manifest.json`:
   vendored + typst-embedded + figure families) — no hardcoded list.
4. **UX — template picker**: `template.id` queries `adapter.list_templates()` →
   `[{id, version, label}]` (working template `current`, shipped `master` template, plus any
   `*.typ` discovered in template directories) — `current` is present and marked selected; no
   hardcoded current-only list. Selecting a template syncs `template.version` from the registry.

Gate: **33/33 → 37/37 PASS** (INV-033..INV-036 added; INV-001..INV-032 unchanged and green).
Suite: **453/2 baseline preserved** (473 passed / 2 skipped with the 20 new tests).

## 2. Phase status

| Phase | Scope | Status |
|---|---|---|
| P1 | Import validation + security + INV-033 + INV-034 (critical) | DONE |
| P2 | Mixed-script typography + INV-035 | DONE |
| P3 | Font picker registry query (INV-036 part) | DONE |
| P4 | Template picker registry query (INV-036 part) | DONE |
| P5 | INV-036 machine check + full suite + release gate + FDE report | DONE |

## 3. Evidence (claim | source | verified)

| Claim | Source | Verified |
|---|---|---|
| Import pipeline runs all 9 steps per source | `src/uape_layout/studio/import_pipeline.py` (`run_import`); `tests/test_studio_import_pipeline.py` | ✅ unit + gate |
| File validation: format/size/UTF-8/filename/symlink rejected + recorded | `validate_source` + 4 negative tests (traversal, absolute, symlink fixture via tmp_path) | ✅ |
| AST guard on executable fences records `ValidationError{file, block, reason}` | `test_ast_guard_failure_recorded_with_block` (os.system fence → degraded + recorded) | ✅ |
| Scheme violations rejected + recorded (INV-006); no fetch ever (INV-008) | `test_scheme_allowlist_rejections_recorded_never_silent`; pipeline module docstring + PR #17 reuse | ✅ |
| Collisions + duplicates reported (PR #16), re-import deterministic | `test_collision_and_duplicate_reports`, `test_reimport_determinism` | ✅ |
| Candidates registered as candidates only; accepted-only picker (INV-034) | `test_inv034_link_spine_end_to_end`; gate INV-034 row | ✅ |
| `typography.lang_extras[]` + `typography.font_stack[]` round-trip; emission `#set text(lang: …, font: (…))` | `test_typography_schema_mixed_script_fields`, `test_typst_emission_mixed_script` | ✅ |
| Font registry exposes per-font `scripts[]` (hard stop cleared) | `test_inv035_font_registry_exposes_scripts` (every row has scripts+license) | ✅ |
| Missing-script font stack warns; covered stack silent (INV-035, warn-only) | `test_inv035_missing_font_warns_covered_never_warns` + adapter surface test | ✅ |
| All 45 select/multiselect controls: options == registry call (INV-036) | `test_inv036_every_select_control_options_equal_registry_call`; gate INV-036 row | ✅ |
| Font/template pickers == live `list_fonts()`/`list_templates()` calls | `test_inv036_font_and_template_pickers_query_registries` | ✅ |
| Baseline preserved | full suite `473 passed, 2 skipped` (453 pre-existing all green) | ✅ |
| Gate 37/37 | `dist-release/release-checks.json` (`total: 37, overall: true, failed: []`) | ✅ |

## 4. CI

Both existing jobs (`verify-all-stages`, `studio-smoke`) unchanged and green on the PR and on
main after merge. No new dependencies, no workflow changes required: the gate grows through
`studio_inv_rows()` (checks.py `run_all()`), so the release job reports 37 rows automatically.
Judged via the check-runs API (results hosts blocked in the sandbox).

## 5. Hard stops

| Hard stop | Result |
|---|---|
| Validation step without fetch (INV-008) | CLEARED — pipeline is parse-time pure; reuses PR #17 extraction (no network modules) |
| Source rejected without INV-006 record | CLEARED — every rejection is a `ValidationEntry` in the report (asserted in INV-033) |
| Font registry cannot expose `scripts[]` | CLEARED — `FontEntry.scripts` exists in `fonts/manifest.json` (vendored rows carry it explicitly; embedded/figure rows derive from their FA roles) |
| Select control cannot query a registry | CLEARED — 45/45 select+multiselect controls dispatch through `registry.registry_options()`; no inline option lists remain |
| 453-test baseline regresses | CLEARED — 473 passed / 2 skipped (453 ⊂ 473) |
| Gate 33/33 drops | CLEARED — 37/37 (33 pre-existing + 4 new) |

## 6. DoD

1. Import tab wired to the full pipeline with visible validation report panel (errors /
   warnings / rejections + per-file status + collision/duplicate/sandbox rows) ✅
2. `typography.lang_extras[]` + `typography.font_stack[]` state fields + UI controls ✅
3. Font picker queries `list_fonts()` (Page Setup + Header/Footer segments) ✅
4. Template picker queries `list_templates()`; `current` marked selected; version syncs ✅
5. INV-033..INV-036 machine-checked in the release gate ✅
6. FDE report in mandated order (this document) ✅
7. CI green on main; 453/2 preserved (473/2 with new tests); gate 37/37 ✅

## 7. Dependencies

No new dependencies (NiceGUI 4.2.0, pydantic, stdlib only). Two deliberate deviations from
the brief's illustrative sketch, recorded per evidence discipline:

1. **Font defaults**: the sketch used `Liberation Sans`. The FA contract (R-FA-7.1, master.typ
   `te-fonts`) excludes system fonts at compile, and Liberation Sans is not in the assured
   registry; NiceGUI additionally rejects select values outside the options list. Defaults are
   therefore master.typ's real tuple: `base_family="Libertinus Serif"`,
   `font_stack=["Libertinus Serif", "Noto Sans Telugu"]`. Existing state files with legacy
   values still load (the binder shows legacy values as switchable options — never a crash).
2. **AST-guard scope**: "any fenced code block" is implemented as every fence in an
   *executable* language (python/py/stem/python-stem) running `validate_stem_ast`; other fence
   dialects (typst, fletcher, smilies, json) have no executing code path and are guarded by
   their declarative parsers at render time. Blanket-validating them as Python would reject
   every typst-bearing manuscript. Policy is declared in the pipeline module docstring.
3. **Template registry contents**: the distribution ships one document template
   (`master.typ`) plus the working-template alias (`current`); the registry scans
   `templates/` so future templates appear without code changes. `crown_quarto_2col` is a
   free-form `page_preset` front-matter key (contract-allowlisted), not a template.
