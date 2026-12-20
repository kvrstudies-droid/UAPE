# FDE Report — Front-End Operator Controls & Import Integrity (2026-12-19)

Branch `arena/b2f3179e-uape` · Builder: Field Deployment Engineer ·
Mandated order: release verdict → per-PR status → registry/state changes →
evidence → security findings → dependency findings → blocker list →
INV status → migration plan.

## 1. Release verdict

**READY.** All six sub-features delivered (configurable header/footer tabs,
automatic marketing/community link collection, figure name collision
handling, duplicate detection, TOC, in-page navigation) with provenance,
validation status, and operator finalization as enforced cross-cutting
layers. INV-006..INV-010 are machine-checked in the release gate (not
conventions). The 385-test baseline is preserved (427 passed / 2 skipped =
385 + 42 new). CI is green on main after each of the four merged PRs.
Extraction never fetches; nothing is published without operator acceptance;
no new native dependency was introduced (difflib/stdlib only — rule 9
satisfied without a scorecard run). Migration is explicit. The closed
renderer-expansion mission is not regressed (INV-001..005 remain green in
the same gate run).

## 2. Per-PR status (all merged, all green on main)

| PR | content | merged as | CI on main |
|---|---|---|---|
| **PR-A** (foundation) | Canonical figure ID mapping, deterministic collision suffixes, hash-based duplicate detection (candidate-only), source-ID tagging, deterministic ResolutionRecords. INV-006 + INV-009 machine-checked. Re-import determinism test. | `150e144` → PR #16 | green |
| **PR-B** (security surface) | Parse-time link extraction, scheme allowlist (http/https/mailto/tel), recorded rejections (INV-006 continuity), candidate state (INV-007), zero-network extraction (INV-008: AST scan + socket-broken proof), difflib near-duplicate detection, provenance per link, link attribution surface defined. | `7df6ca3` → PR #17 | green |
| **PR-C** (anchor stability) | Heading hierarchy → nested TOC; anchors = slug + PR-A's shared deterministic suffix allocator; figure anchors reference canonical IDs (anchor-resolution-after-collision test); broken/duplicate anchor detection with recorded renames; operator depth/visibility controls (config ≠ deletion); a11y acceptance criteria (a11y_report). INV-009 extended to anchors. | `3b4ced1` → PR #18 | green |
| **PR-D** (consumer, last) | Data-driven header/footer tab schema (add/edit/reorder/enable/disable/remove); every operator action sequence-numbered + audited (wall-clock excluded → byte-comparable state); disable ≠ delete; remove explicit + audited; tabs consume PR-B link candidates only through the operator gate (INV-007 consumer-side, gate-checked); deterministic emitter payload. | `6d21ffb` → PR #19 | green |
| **Phase 5+6** (cross-cutting) | Operator finalization state machine (INV-010), legacy migration, admission-harness extension (deliverable 4), gate INV-010 check, this report. | see §9 | — |

## 3. Registry / state changes

- **Renderer registry: UNCHANGED.** No renderer admissions, promotions, or
  channel moves in this mission (governance rule 2 — nothing to promote).
- **New state layer** (additive; `schema_version` 1.0.0 preserved — Phase 0
  established single-import, so provenance is additive):
  - `import_integrity.ImportState` — canonical map, element→source tags,
    deterministic ResolutionRecords (derived layer; regenerated per import).
  - `link_extraction.LinkExtractionState` — link candidates + provenance +
    rejection/duplicate records (derived layer).
  - `navigation.NavigationState` — anchors, alias map, TOC tree, broken
    references, anchor rename records (derived layer).
  - `operator_state.OperatorState` — persisted operator layer
    (imported→candidate→accepted/rejected→published/archived) keyed by the
    deterministic record IDs.
  - `header_footer_tabs.TabConfig` — tab schema + audit trail (operator layer).
- **DocumentManifest schema: not changed** (source-ID tagging lives in the
  sidecar state — see Phase 0 Q2b: single-import → additive, no schema break).

## 4. Evidence (claim | source | verified)

| claim | source | verified |
|---|---|---|
| No front-end studio exists; delivery is backend-only (operator = CLI/state/audit) | grep sweep (0 UI frameworks/deps), single console script, ADR-0001 "Operator Review Hub … do not exist" | `docs/import-integrity-phase0-scope.md` Q2a |
| Pipeline is single-import (one source → one manifest → one document); provenance additive | schema.py manifest model, 1:1 parser signatures, `partition_manifest_into_chapters` = parallelism not assembly, CWC one-envelope = one unit | Phase 0 table Q2b (same file) |
| Same import → same canonical IDs → same anchors → same TOC | re-import determinism tests (`test_import_integrity.py`, `test_navigation.py`, `test_link_extraction.py`) + gate INV-009 (incl. anchors) | OBSERVED (green) |
| Extraction never fetches | `test_no_network_during_extraction_inv008` (sockets hard-broken) + AST scan of the extraction module + gate INV-008 | OBSERVED (green) |
| Nothing publishes without operator acceptance | PR-B `published_links` (empty until accepted), PR-D `tabs_from_link_candidates` (candidates alone → zero tabs), operator_state machine (candidate checkpoint mandatory); gate INV-007 producer+consumer | OBSERVED (green) |
| No silent deletion | rename/duplicate/removal records on every divergence (figures, links, anchors, tabs); gate INV-006 + `assert_no_silent_deletion` negative fixtures | OBSERVED (green) |
| Operator decisions persist across re-imports | `test_inv010_persistence_across_reimport`, gate INV-010 | OBSERVED (green) |
| 385 baseline preserved; 427 passed / 2 skipped | full suite runs (PR-A 397 → PR-B 406 → PR-C 416 → PR-D 421 → final 427) | OBSERVED |
| Release gate green with INV-001..010 (old + new) | `scripts/build_release_manifest.py` run → OVERALL PASS | OBSERVED |
| Admission harness extended (operator-finalization + re-import determinism) | `admission_harness.py` section 9 "Import integrity" — `persists=True; legacy-candidate=True`; byte-identical re-import | OBSERVED (`--only venn-sets` run) |
| a11y acceptance criteria | `navigation.a11y_report` (unique anchors, non-empty text, no level skips, figure alt present) + tests | OBSERVED |

## 5. Security findings

- **Extraction is the trust boundary.** Links are attacker-influenced text.
  Mitigations machine-checked: scheme allowlist (javascript:/file:/data:/ftp:
  rejected + recorded — `test_scheme_allowlist_and_recorded_rejections`),
  zero network surface (no network imports exist in the extraction module;
  runtime succeeds with sockets destroyed), no shortlink resolution, lexical
  URL normalization only (never a redirect-follow). Fetching remains a
  separate explicit operator action in the existing sandbox (unchanged).
- **Candidate-state gate is the publication boundary.** A poisoned link
  cannot reach tabs/attribution without an explicit operator acceptance
  (INV-007 producer + consumer machine-checked).
- **Audit trails exclude wall-clock on purpose** (byte-comparable operator
  state for INV-010); ordering is sequence-numbered. If forensics later
  requires timestamps, add them as a separate audit sink — do not break
  determinism of the state layer.
- No new attack surface in the compiler: all new modules are pure-Python
  state/analysis layers; INV-001 (no backend imports in the compiler
  process) unaffected — the import-integrity modules import only stdlib +
  pydantic + the existing schema.

## 6. Dependency findings

- **Zero new dependencies.** Similarity detection = `difflib` (stdlib);
  URL parsing = `urllib.parse` (stdlib); no native dep introduced → rule 9
  (14-row scorecard) not triggered. claim|source|verified: new-module import
  lists | `ast` scan of the four new modules | verified by gate INV-008 scan
  + tests.
- Existing pins untouched (typst/markdown-it-py/pydantic etc.).

## 7. Blocker list

**None open.** Hard stops evaluated at Phase 0 and continuously:
Q2a/Q2b unambiguous (evidenced) · no multi-import schema change (additive
only) · extraction sanitized without fetch (machine-checked) ·
operator-finalization complements (not collapses) the clean/degraded model
(`test_clean_degraded_and_finalization_are_independent`) · every INV
machine-checkable (all five in the gate) · no new native dep · migration
path defined (§9).

## 8. INV-006..INV-010 status (release-gate machine checks)

| invariant | statement | gate check | status |
|---|---|---|---|
| INV-006 | No silent deletion: every removal/merge/rename has a recorded resolution | `INV-006-no-silent-deletion` (figure + anchor rename/duplicate records; negative fixtures raise) | **PASS** |
| INV-007 | Candidate state mandatory: nothing published without operator acceptance | `INV-007-candidate-state-mandatory` (producer: all candidates `candidate`; consumer: tabs empty until accepted) | **PASS** |
| INV-008 | Parse-time sanitization, zero fetch: scheme allowlist + no network | `INV-008-extraction-sanitized-no-fetch` (allowlist + rejection records + AST scan + socket-broken run) | **PASS** |
| INV-009 | Canonical-ID stability: same import → same IDs → same anchors → same TOC | `INV-009-canonical-ids-deterministic` (figure map + nav state byte-identical on re-import) | **PASS** |
| INV-010 | Operator finalization persists across re-imports; transitions valid; legacy explicit, never auto-accepted | `INV-010-operator-finalization-persists` (decision survives re-ingest; illegal transition raises; legacy entries candidate) | **PASS** |

INV-001..005 (closed mission) re-verified green in the same gate run.

## 9. Migration plan (existing imported content)

1. **Name mapping:** run `analyze_import(figures, derive_source_id(...))` over
   each existing document's figures → `canonical_map` (old figure name →
   canonical ID) + rename/duplicate records. Same for headings via
   `build_navigation` (anchor map).
2. **Explicit legacy state:** `migrate_legacy(name_to_canonical)` creates
   `legacy=True` operator entries at **candidate** — the mapping is explicit
   and **nothing is auto-accepted** (auto-accept would violate INV-007).
   Deterministic (sorted; byte-comparable).
3. **Operator triage:** the operator walks legacy candidates
   (accept → publish, or reject → archive) through `operator_state.transition`
   with `actor=` recorded. Until triaged, legacy items stay out of every
   published surface (tabs/attribution/figure index).
4. **Re-import stability:** once triaged, decisions persist across re-imports
   (INV-010; deterministic record IDs from INV-009 are the persistence key).
5. **Legacy content that pre-dates declared names** (`fig-id` absent): its
   generated IDs (`img_/stm_`) are already canonical — zero migration, zero
   records, no action needed.

_DoD: FDE report in mandated order ✓; four merged PRs (A–D), CI green on
main after each ✓; INV-006..010 machine-checked in the release gate ✓;
admission harness extended (operator-finalization + re-import determinism) ✓;
migration path defined ✓; link attribution surface defined (empty until
operator acceptances) ✓; 385 baseline preserved (427 passed) ✓._
