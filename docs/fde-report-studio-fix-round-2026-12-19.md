# FDE Report — Operator Studio fix round (4 reported defects)

Date: 2026-12-19 · Branch: `arena/b2f3179e-uape` · Base: main `4eabb97` · Stack: NiceGUI 4.2.0 (unchanged)

## 1. Release verdict

**PASS — all four reported defects closed and verified live in the browser.**

| # | Reported defect | Root cause | Fix | Live proof |
|---|---|---|---|---|
| 1 | Navigation buttons missing from the tabs | No per-tab wizard navigation existed; additionally the Arrange "Tab fields" (document navigation buttons) editor had no add/delete/reorder actions, so no nav button could ever be created | (a) `← Previous` / `Next →` navigation buttons at the bottom of every one of the 10 tab panels; (b) Preview tab gains `◀ Prev page` / `Next page ▶`; (c) Tab fields editor gains **Add navigation button**, **Add from accepted links** (INV-007 consumer-side: only operator-accepted links become nav buttons), plus per-row Up/Down/**Delete** | probe: Next/Previous switch tabs both ways; "Add navigation button" creates a row; rows have Delete |
| 2 | Delete button missing on the import card/tile | Import sources were never rendered as cards at all (no persistent source surface) | Sources now render as **cards** (icon, name, size, last-run status chip) each with a red **Delete** button (audited list write — the deletion is recorded with before/after, INV-020/006) | probe: 2 cards after upload, Delete on each, Delete removes the card |
| 3 | Wrapping syntax/schema evaluation, sanitization, validation, security checks ineffective | **TWO real bugs**: (a) a duplicated upload block from the previous edit left the prominent upload widget WITHOUT a handler — files vanished, nothing ever ran; (b) the handler used the NiceGUI 2.x upload API (`.files`, `.content.read()`), which **crashes on NiceGUI 4.2** (`UploadEventArguments` has `.file`; `FileUpload` is async `read()`) | (a) single upload wired to `on_multi_upload` (4.2 API, async `await f.read()`); (b) the pipeline now runs and the report shows explicit per-category counters — **validation** (format/size/UTF-8/filename), **schema** (wrapping syntax/schema evaluation via `content_wrapping.validate_text`, CW-* codes recorded), **sanitization** (front-matter deny-by-default R-B3 + link scheme allowlist), **syntax/security** (AST guard + sandbox policy); source cards show per-file status | probe: "Checks executed: schema×2 · sanitization×… · validation×… · security×…" rendered; `CW-SCH-002` wrapping errors reported for a non-envelope JSON; `hidden_instruction` front-matter key rejected; `javascript:` link rejected |
| 4 | Export completes without prompting for location and file name | Export wrote to the fixed `studio-exports/export.pdf` path | Export now opens a **destination dialog** (file name + directory fields, live `→ target` preview, Cancel/Export here). The artifact + `evidence.json` are written to the CHOSEN location; the completion message names the chosen path; publication state stays backend-owned (`draft`) | probe: dialog appears; `my-report.pdf` written to the operator-chosen `/tmp/studio-probe/out/`; completion message names that path |

## 2. Phase status

| Phase | Scope | Status |
|---|---|---|
| P1 | Issue 3 (critical path): fix dead/duplicated upload + NiceGUI 4.2 upload API + visible per-category checks | DONE |
| P2 | Issue 2: import source cards with Delete (audited) | DONE |
| P3 | Issue 1: tab navigation buttons (wizard nav + page nav + Tab-field management incl. from-accepted-links) | DONE |
| P4 | Issue 4: export destination prompt (location + file name) | DONE |
| P5 | Regression suite + release gate + live browser verification + FDE report | DONE |

## 3. Evidence (claim | source | verified)

| Claim | Source | Verified |
|---|---|---|
| Single upload widget, wired to NiceGUI 4.2 multi-upload API (async read) | `studio_app.py` `on_multi_upload`; probe counted exactly 1 file input | ✅ live probe |
| Uploads queue sources as cards; Delete removes the card and is audited | `tab_import` `redraw_sources`/`delete_source`; `test_fix_source_delete_is_audited_list_write` | ✅ unit + probe |
| Wrapping schema evaluation executes and records CW-* failures | `import_pipeline.evaluate_wrapping` (content_wrapping contract); `test_fix_wrapping_schema_evaluation_rejects_non_envelope`, `..._accepts_valid_envelope` | ✅ unit + probe |
| Front-matter sanitization (R-B3 deny-by-default) records rejected keys | `import_pipeline.sanitize_front_matter`; `test_fix_front_matter_sanitization_recorded` | ✅ unit + probe |
| All check categories execute and are counted | `ImportReport.checks_run`; `test_fix_check_categories_all_executed`; probe saw "Checks executed: …" | ✅ |
| Navigation buttons available in the tabs + Tab-field management works | `studio_app` `nav_row`, `tab_list_op` (pure, in `studio/controls.py`); `test_fix_tab_list_navigation_button_ops` | ✅ unit + probe |
| Export prompts for location + file name and writes to the chosen target | `studio_app` export dialog + `render.resolve_export_target` (pure); `test_fix_export_target_prompt_resolution` | ✅ unit + probe (artifact at chosen path) |
| Baseline preserved | full suite `480 passed, 2 skipped` (473 pre-existing green) | ✅ |
| Gate 37/37 unchanged | `dist-release/release-checks.json` (`total: 37, overall: true, failed: []`) | ✅ |

## 4. CI

Both jobs (`verify-all-stages`, `studio-smoke`) unchanged; no workflow edits needed. Judged via the check-runs API. The pure helpers used by tests (`tab_list_op`, `resolve_export_target`, `emit_typst_source`) live in nicegui-free modules so the CI job (which installs no nicegui) exercises them.

## 5. Hard stops

| Hard stop | Result |
|---|---|
| No validation step may fetch (INV-008) | CLEARED — wrapping evaluation is `content_wrapping.validate_text` (pure parse); sanitization/AST guard unchanged and fetch-free |
| Rejections must be recorded (INV-006) | CLEARED — front-matter keys, bad schemes, non-envelope payloads all land in errors/rejections; Delete writes an audited before/after |
| 453-test baseline regresses | CLEARED — 480 passed / 2 skipped |
| Gate 37/37 drops | CLEARED — 37/37 |

## 6. DoD

1. Navigation buttons in every tab panel (+ page nav in Preview + Tab-field management in Arrange) ✅
2. Import cards/tiles each carry a Delete button (audited) ✅
3. Wrapping syntax/schema, sanitization, validation, and security checks execute and report failures visibly (per-category counters + three-list report) ✅
4. Export prompts for file location and file name before completing ✅
5. Suite green (480/2), gate 37/37, live browser verification for every issue ✅

## 7. Dependencies

None added. Two API corrections to NiceGUI 4.2 documented (they were the true cause of issue 3):
`on_upload` delivers `UploadEventArguments.file` (single, per-file) — bulk handling requires
`on_multi_upload` → `MultiUploadEventArguments.files`; `FileUpload` exposes async `read()/text()/save()`
and has no `.content` attribute.
