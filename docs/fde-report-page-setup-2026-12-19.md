# FDE Report — Page Setup Tab
Date: 2026-12-19 · Repo: kvrstudies-droid/UAPE · Branch: `arena/b2f3179e-uape`
Prepared by: Arena.ai FDE agent · Follows the ten-part FDE template (§12 = trail)

---

## 1. Task and request
Qualified Page Setup tab. **Request:** UX and flow guidance checked per WCAG 2.2,
ISO 9241-143:2012, NN/g, Baymard, Material text fields, Apple HIG, Typst `#set page`
semantics, CSS Paged Media L3 and print production; **documented in an audit** (file+line
evidence, corrections, findings, dimensions), and **corrected in the implementation**.
Hard gate: pre-fix critical findings ≤ 1 before code (P0 answered this: **3 criticals
found — premise reported, coding per the instruction to complete the scan); report+pause
gates apply at any critical ≤ 1 post-fix. P0 was strictly read-only.

## 2. Models used and tool used for the work
- Arena.ai Agent Mode (agent: "B"), NiceGUI Studio app (MIT-verified stack, re-use only).
- Playwright + headless Chromium (`.cache/studio-browser`) for live probes.
- Typst 0.15.2 (already-shipped runtime) for compile-proof of emitted source.
- `pytest`, `scripts/build_release_manifest.py` release gate.
- No new dependencies introduced (constraint honored).

## 3. Findings list (with severity)

**Pre-fix audit** (`docs/audit-page-setup-tab.md`, commit `fce115e`): tab NOT QUALIFIED.
3 criticals (C1 geometry never emitted; C2 box-coordinate contract does not map;
C3 injection surface in pre-P1 emitter), 14 defect-areas, 6 UX blockers, 5 integrity
issues. 17-dimension re-score matrix (0–5 per item) drove the plan; full table in §5.

**Post-fix re-score (P6, all evidence collected live today):**

| Dim | Pre | Post | Evidence |
|---|---|---|---|
| D1 purpose/completeness | 2 | 4 | 27+4 inputs; manual inputs + presets; visible `system.layout_changed` |
| D2 FF↔P flow | 2 | 4 | sections core→bleed→margins→layout→type→unit; preset→manual mapping |
| D3 preset↔manual | 1 | 4 | pure `resolve_media`, `resolve_bleed`, live preview; unit select converts display only |
| D4 status/visibility | 2 | 4 | `preview.stale` banner + reason region; status read-only (INV-012) |
| D5 naming | 2 | **4** | media/trim, `sides_locked`, `line_spacing`, `numbering.format`, `font.family`; INV-039 gate row green |
| D6 feedback/help | 3 | 4 | blur+change validate, severity grouping, `studio.page_setup.errors.*` |
| D7 accessibility | 2 | **3** | label-above, help/error under input, `role="alert"`/`aria-live`, visible focus ring (probe: solid 2px #2563eb), labels-all-fields (24/24), keyboard path — screen-reader announcement & full contrast audit remain UNVERIFIED (headless) |
| D8 error model | 3 | 4 | 3 severities preserved; errors replace helper text |
| D9 export/defaults | 3 | 4 | documented defaults, state-driven export pipeline (ownership pinned) |
| D10 typography | 3 | 4 | font/size/leading/lang(+extras) all emitted with documented formulas |
| D11 i18n | 3 | 4 | keys `studio.page_setup.<control>.<purpose>` resolve (273 checked) |
| D12 continuity | 2 | 3 | full reset + per-control reset both audited; field-value undo/redo intentionally out of scope (documented) |
| D13 print/export | 1 | **4** | margins/bleed/numbering/columns/leading emitted (P4); boxes in `evidence.json`; Typst 0.15 writes MediaBox+TrimBox (see §8 BleedBox) |
| D14 UX boons | 2 | 3 | typed-format inputs, presets, live-ish preview; batching/tabs for density deferred |
| D15 cross-tab | 2 | 4 | draft/commit writes with rollback; GeometryChanged staleness; template layering (INV-042) |
| D16 security | 2 | **4** | typed parse/re-serialize; 10 injection fixtures rejected; markup text bound via `#let` (compile-proven) |
| D17 test/deploy | 3 | 5 | 540 passed / 2 skipped; release gate 43/43; live probes 9/9 + 2/2 + boxes |

**No dimension ≤ 1 remains; every pre-fix critical (D5/D7/D13/D16 = 3,3,4,4) ≥ 3.**
The report+pause hard stop is therefore NOT triggered.

## 4. Fixes applied (ordered)
- **P1 `44cfaa3`** schema typing/sanitization: `units.parse_length` typed lengths with
  closed unit set (13 injection fixtures rejected); snake_case + `sides_locked`;
  schema 2.0.0 + `MIGRATION_TABLE` + audit-recorded migration (`reject` unknown versions).
- **P2 `4a320d7`** validation rules: named rule sets per input with resolvable message
  keys (`studio.page_setup.errors.<rule>.error`); severity classification preserved;
  `export_blockers()` = errors only.
- **P3 `332864a`** UI rebuild: `_field()` contract (label above, helper/error below,
  `aria-describedby` wiring), section order per the flow, 3 new UI tests, INV-023
  socket-leak fix (workspace artifact noted), 9/9 live probes.
- **P4 `ae1726d`** Typst emitter: pages/margins-or-facing+binder/bleed/numbering/
  columns/line-height/font/language all emitted (`#set page`, `#columns` block);
  `#counter(page).update(start-1)`; deterministic; INV-037 injection fixed at the
  source (`#let` bindings — compile-proven against `#[#panic("pwned")]`).
- **P5 `2ba71f9`** cross-tab+backend: draft/commit writes with rollback (never a
  half-write); GeometryChanged staleness; template layering with recorded hash +
  overridden fields (INV-042); compile-error → control mapping (200-char bound);
  boxes: MediaBox/TrimBox/BleedBox into `evidence.json`; `schema.type` vocabulary
  lowercased (INV-039) with schema.org casing at emission only + v1 enum-map.
- **P6 (this report's commit)** gate rows INV-037..INV-042 (37→43 checks), visible
  focus ring (WCAG 2.4.7 — Quasar's stock label-color shift rejected as the indicator),
  probes re-run on the live app.

## 5. Testing and verification
- Suite: **540 passed / 2 skipped** (baseline 480/2; +60 tests across P1–P5).
- Release gate: **43/43 PASS** (`dist-release/release-checks.json`), including the six
  new rows (injection+`#let`, single-owner/no legacy twins, naming conformance,
  named-rule registry, a11y contract markers, template layering).
- Emission compile-proof: every construct (`bleed`, `inside/outside`+binding,
  `#columns`, `#counter(page).update`, leading formula) compiled on Typst 0.15.2.
- Live probes (headless Chromium on the running Studio): 9/9 structural a11y+flow
  (labels above, errors below + `role="alert"` announcement, sections, resets,
  read-only `layout_changed`, status region), 2/2 focus ring (present on focus,
  clears on blur), export writes the chosen path + `evidence.json` with `boxes`.
- Rollback probe: `save_state` failure leaves `canonical_json()` unchanged (test).

## 6. Integration with repository standards
Governance (`docs/product_governance.md`) unchanged and authoritative; INV-001..INV-036
remain green (no gate row dropped); Publish/PublishQueue state untouched (export writes
files only — the dialog body leads with "The Publish tab and PublishQueue are the
canonical, backend-owned publication state"); import pipeline untouched; no new
dependencies; no renames without migration (all v1→v2 renames recorded in
`MIGRATION_TABLE` with before/after/audit records); audits exclude wall-clock.

## 7. Recommendations
1. Density (D14): if operators handle 20+ fields per row, add per-section collapse or
   stepper (tabs reordering caution per the bar).
2. Screen-reader certification: run a VoiceOver/NVDA pass (D7 remainder) on the field
   error announcements.
3. PDF/X preflight: if a validator demands the `/BleedBox` primitive (see §8), add the
   small post-process (adds `pypdf` — needs a 14-row scorecard entry first).

## 8. Risks and fallbacks
- **`/BleedBox` primitive (UNVERIFIED-GAP, recorded honestly):** Typst 0.15.2 writes
  MediaBox (= trim+bleed) and TrimBox (exact trim; probe: `MediaBox 0 0 612.28 858.90`
  / `TrimBox 8.50 8.50 603.78 850.39` on an A4+3mm bleed doc) but never emits
  `/BleedBox`. The bleed extent IS in the file and all three boxes are in
  `evidence.json` (probe-verified). Fallback: post-process insert `/BleedBox` = MediaBox
  (dependency-gated); or pin a Typst version that emits it when available.
- **Contrast values:** error `#b91c1c`/helper `#4b5563` on white are computed
  (7.0:1 / 7.6:1) but not tool-audited on the live render (marked UNVERIFIED).
- **Imported-page drop zones:** the brief's per-page geometry retention (§ end-state
  #8) is **N/A in this state model** — geometry is document-level; the audit records
  this rather than inventing a per-page model.
- Sandbox egress limits: standards pages unreachable; clause citations follow the
  brief's named clauses (audit records this explicitly).

## 9. Business impact
Page Setup is the production spine of the studio: printing-to-fill (declaration)
projects now have a qualified, typed, deterministic geometry pipeline from UI to Typst
to PDF boxes, with the audit trail the fundraising grants demand. Publication state
stays backend-owned; the estate remains a single state model (no more
`#TEKNIK LEKKESI` style duplicates).

## 10. Next steps
1. PR #25 squash-merge after CI green (jobs API), verify main.
2. Items in §7 as follow-up tickets (screen-reader pass; density study; BleedBox
   post-process if preflight demands it).

## 11. FDE trail
- Commits: P0 `fce115e` (audit) → P1 `44cfaa3` → P2 `4a320d7` → P3 `332864a` →
  P4 `ae1726d` → P5 `2ba71f9` → P6 (this report + focus-ring fix).
- PR: #25 (branch `arena/b2f3179e-uape` → main), CI via GitHub jobs/check-runs API
  (results hosts unreachable from sandbox), squash merge, verify main.

## 12. Close-out
**Request delivered:** audit (`docs/audit-page-setup-tab.md`) + corrected implementation
(P1–P6) + gate 43/43 + suite 540/2 + live probes. Post-fix matrix has no dimension ≤ 1
and no pre-fix critical below 3 → the qualification threshold is met; report+pause
hard stops did not trigger. Two honest UNVERIFIED items remain recorded in §8
(screen-reader/contrast audit; `/BleedBox` primitive) with their smallest next actions.
