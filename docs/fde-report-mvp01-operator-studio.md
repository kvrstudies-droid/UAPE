# FDE Report — MVP 01: Operator Studio

Date: 2026-12-19 · Branch: `arena/b2f3179e-uape` · Base: `main@2a3d812`
Engine: built from the user's FINALIZED BUILDER INSTRUCTIONS (pinned at
`docs/mvp01-operator-studio-spec.md`).

## 1. Release verdict

**PASSED_BRANCH — RELEASE CANDIDATE.** Release gate
`scripts/build_release_manifest.py --outdir dist-release` →
`release-checks.json`: **33 checks, OVERALL: PASS** (exit 0) — every Mission
A check (build, required-files-in-wheel, entry-points, clean-install,
core-fixtures, arena-not-default-core, missing-plugin-degrades, INV-001..010)
plus every MVP 01 check (INV-017-studio..INV-032-studio, 16/16 PASS).
Test suite: **453 passed, 2 skipped** (the two bwrap-present skips are the
evergreen ones). Zero regressions against the restored baseline (427+26 new).

## 2. Per-tab status

| # | Tab | Status | Evidence |
|---|-----|--------|----------|
| 1 | Page Setup | COMPLETE | paper/orientation/margins/bleed/columns/facing/numbering/template + typography bound; read-only SVG page diagram (geometry from state); audited reset |
| 2 | Import | COMPLETE | file picker (HTML/Markdown/text), kind open-string, dedupe/collision policies, link-extraction enable+schemes, run → PR #16/#17 bridge (`extract_links_from_manifest`), recorded-removal report |
| 3 | Arrange | COMPLETE | TOC + nav; link-candidate accept/reject/reorder; duplicate resolutions (read-only); tab editor; audited reset |
| 4 | Header | COMPLETE | full formatting surface + segment list editor (add/remove/reorder) + live SVG strip + accepted-link picker (accepted-only) + audited manual URL |
| 5 | Footer | COMPLETE | identical surface (descent) |
| 6 | Marketing | COMPLETE | candidate gate accept/reject/reorder, funnel_stage, platform_hint, UTM builder + final-URL preview, manual add, accepted summary, one-clear-action advisory, audited reset |
| 7 | Community | COMPLETE | same gate; platform/icon/label; coverage; audited reset |
| 8 | SEO & Metadata | COMPLETE | panels A Search / B Social / C Structured Data / D Document Metadata; authoring-time validation (INV-027); SERP + social card previews of RESOLVED values; JSON-LD + doc-metadata previews; per-panel audited reset |
| 9 | Preview | COMPLETE (read-only) | header/footer SVG strips, page diagram, SERP + social resolved previews, audit status + diagnostics + degraded banner, live compiled PDF via typst binding with degraded fallback |
| 10 | Publish | COMPLETE (state backend-owned) | export pdf/pdfa-2u/html → artifact + evidence (idempotency key = state hash, artifact sha256, resolved metadata, fallback records); target toggles; retry disabled outside uncertain (UI never advances publication state); missed_run_policy |

Render proof: `tests/test_studio_app.py::test_all_ten_tabs_render` drives the
real page through NiceGUI's user harness (`@pytest.mark.nicegui_main_file`).
The app also serves standalone (`studio_app.py`, port 8090).

## 3. Registry / state changes

- NEW pure-Python studio package `src/uape_layout/studio/` (7 modules):
  `state.py` (§7 StudioState — 184 schema leaves; apply_change /
  reset_section = the only writers; sequence-ordered audit; no wall-clock),
  `controls.py` (§8 registry — 174 controls; NO_UI exemptions with reasons;
  `check_control_coverage()` = INV-018), `classify.py` (INV-023 ruleset
  v1.0.0), `metadata.py` (§9 fallback chain + validation + builders),
  `adapter.py` (OperatorStateAdapter: load_state/save_state/derive/
  list_candidates/list_collisions/list_tabs/classify_link),
  `render.py` (INV-022/026/031 render-trace + SVG previews), `checks.py`
  (gate-facing `run_all()`).
- NEW `studio_app.py` (NiceGUI 10-tab app; every write routes through
  `OperatorStateAdapter.set_control` — verified in
  `test_ui_writes_go_through_state_layer`).
- NEW tests: `tests/test_studio_core.py` (23 unit proofs incl. negative
  fixtures), `tests/test_studio_app.py` (3), `tests/conftest.py` (NiceGUI
  user plugin).
- CHANGED: `scripts/build_release_manifest.py` (+`studio_inv_rows()`:
  INV-017..032-studio appended to checks; any non-PASS blocks the release),
  `pyproject.toml` (`asyncio_mode = "auto"` for the NiceGUI test fixtures),
  `.gitignore` (studio runtime artifacts).
- NOT CHANGED: every backend module outside the studio adapter; wheel base
  dependencies; renderer registry; admission harness; INV-001..010; license
  policy; shapely/ortools policy.

## 4. Evidence (claim | source | verified)

| Claim | Source | Verified |
|---|---|---|
| Suite 453 passed / 2 skipped | `pytest -q` (full run env) | observed this session |
| Gate 33 checks OVERALL PASS | `dist-release/release-checks.json` | observed (failed: []) |
| INV-018: 184 leaves / 174 controls / 0 violations | `check_control_coverage()` via gate INV-018-studio | observed |
| All 16 INV-017..032 PASS | gate rows INV-017-studio..INV-032-studio | observed |
| 10 tabs render | `test_all_ten_tabs_render` (NiceGUI user harness) | passed |
| UI writes audited | `test_ui_writes_go_through_state_layer` (before/after/sequence + reset reason) | passed |
| Classification fetch-free | `test_inv023_no_network_during_classification` (socket patched to raise) + AST scan (no difflib/similarity) | passed |
| NiceGUI 4.2.0 MIT | PyPI JSON `License-Expression: MIT`, pure-python wheel | verified in S0 (recorded) |
| Gate checks deterministic | `studio_inv_rows()` executed twice — byte-equal output | observed |
| Live PDF preview | typst binding compiles resolved state at runtime; degraded banner otherwise | runs in Preview tab |

## 5. Security

- Extraction never fetches (INV-008 untouched; classification socket-broken
  proof INV-023). Scheme allowlist at import; recorded removals (INV-006).
- Accepted-only link picker + manual URLs audit-recorded (INV-025) — no
  unreviewed link can reach header/footer.
- HTML export escapes metadata values (`html.escape`); JSON-LD via
  `json.dumps`.
- UI has no direct state writes: single gate `set_control` (audited);
  publication state is backend-owned (UI retry is a no-op outside
  `uncertain`).
- Studio tooling only — NiceGUI is not a wheel dependency.

## 6. Dependencies

- Added (tooling/tests only): nicegui 4.2.0 (MIT), pytest-asyncio (MIT,
  test-only). No wheel base dependency changed; no native dependency added;
  no licensing change.

## 7. Blockers

None. No hard stop triggered (NiceGUI MIT ✓; state layer exists ✓;
classification fetch-free ✓; picker accepted-only ✓; all pin-to-pin
dimensions satisfiable ✓; all invariants machine-checkable ✓; baseline
intact ✓).

## 8. INV-017..032 status

017 PASS (state round-trip restores every control) · 018 PASS (0 orphan
either way) · 019 PASS (derive hash equal) · 020 PASS (before/after/sequence
+ no-write-without-record) · 021 PASS (registry defaults == schema defaults;
reset reasons recorded) · 022 PASS (all h/f dimensions bound + deterministic
render) · 023 PASS (rules-table + determinism + fetch-free + override wins) ·
024 PASS (candidates only; rejection recorded) · 025 PASS (accepted-only
picker; manual audited) · 026 PASS (render-trace clean) · 027 PASS
(thresholds incl. negative fixtures) · 028 PASS (FallbackRecord for every
fallback) · 029 PASS (OG 4-tag min, Twitter 6-tag, JSON-LD structural) ·
030 PASS (sync check incl. divergence negative) · 031 PASS (emission trace
clean) · 032 PASS (previews == resolved). INV-001..010 all still PASS in the
same gate run.

## 9. Migration plan

None required. The studio writes its own `studio-state.json` (schema_version
1.0.0) alongside the document; there is no legacy studio state to migrate.
Existing documents are unaffected (no backend change). Future schema changes
must bump `schema_version` and keep `apply_change` as the only writer.
