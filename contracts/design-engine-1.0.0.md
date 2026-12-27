# ADE-1.0.0 — Automatic Design Engine Contract

- Version: `1.0.0` (fail-closed, additive)
- Status: **normative contract skeleton** (Phase 1 — precedes Phase 2–5 implementation)
- Authority: `docs/adr-0016-automatic-design-engine.md` (decision gate)
- Machine schema: `contracts/design-engine-1.0.0.schema.json`
- Related (untouched semantics): CWC-1.0.0 · FA-1.0.0 · LCC-1.0.0 · VCC-1.0.0 · CE-1.0.0

## 1. Scope & Non-Interference

**In scope:** semantic role classification (`R-ADE-ROLE-001`), MCQ/assessment part
typing, design-token resolution `(role, lang/script, content_type, page_preset) → DesignTokens`,
single-truth `PageGeometry`, `DesignPlan` artifact over `layout_state`, and
ADE failure codes (`ADE-*`).

**Out of scope:** modifying CWC envelope keys or validation semantics; inventing
colours outside CE-1.0.0 `resolve_theme()`; introducing non-stdlib dependencies;
emitting `cmyk()` into PDF/A-2u archival builds.

**Default-path byte-identity (`R-ADE-DEF-001`):** When ADE tokens are absent from
`layout_state`, `master.typ` MUST fall back to legacy defaults and produce
byte-identical output to the pre-ADE baseline.

## 2. Closed Semantic-Role Taxonomy (`R-ADE-ROLE-001`)

Every construct permitted by the CWC protocol MUST map 1:1 to exactly one
canonical role in the closed v1.0.0 set. Anything outside this set MUST fail
closed with `ADE-CLS-001` (never silently demoted).

| Role | Scope | Protocol / IR Construct | Sub-roles / Notes |
|---|---|---|---|
| `title` | block | Front matter `document_title` / `title` (`TitleNode`) | Scaled by `content_type` (`chapter` \| `section` \| `appendix`) |
| `heading` | block | `#` (`HeadingNode.level == 1`) | `heading-1` |
| `subheading` | block | `##`–`######` (`HeadingNode.level >= 2`) | `heading-2`…`heading-6` (1:1 with level ≥ 2; zero overlap with `heading`) |
| `body` | block | Plain `ParagraphNode` | — |
| `code-block` | block | Non-figure fenced blocks (`CodeBlockNode`) | Optional `language` tag; plain monospace container |
| `list` | block | `ListNode` | `list-ordered`, `list-unordered`, `list-definition-leadin` |
| `table` | block | `TableNode` (incl. figure-fallback tables) | `table-header`, `table-body` |
| `mcq` | composite | `McqNode` (`single`, `multi`, `numerical`) | Parts: `mcq-stem`, `mcq-option-*`, `mcq-answer`, `mcq-explanation` |
| `callout` | block | Authored bold lead-ins (`CalloutNode`) | `note`, `warning`, `info`, `tip`, `example`, `definition`, `theorem` |
| `source-attribution` | block | `Source: …` under heading (`SourceAttributionNode`) | `sticky` with preceding heading |
| `figure` | block | `ImageNode` (standalone + registered fences) | Includes `caption` sub-role; preserves `inline-svg` vs numbered figure |
| `stem` | block | `StemPlotNode` (`python-stem`) | No adjacent metadata block |
| `math-display` | block | `$$…$$` (`MathBlockNode`) | Centered display equation block |
| `math-inline` | span | `$…$` (`MathSpan.display == False`) | Inline math span |
| `promotion` | block | End-of-doc community links (`PromotionNode`) | Explicit promo rule; negative-controlled vs `References` |

Span-level emphasis flags (`strong`, `emph`, `code`, `link` on `TextSpan`)
carry span-level token rules (weight, slant, accessibility redundancy check)
and are NOT block roles.

## 3. MCQ & Assessment Part Contract (`R-ADE-MCQ-001`)

1. `McqNode` carries `kind` (`"single" | "multi" | "numerical"`), `question_number`,
   `stem`, `options: List[McqOption]` (`{label, content}`), `answers: List[str]`,
   and optional `explanation`.
2. For `kind in ("single", "multi")`:
   - `options` MUST contain at least 2 items (`ADE-MCQ-001` if 0, `ADE-MCQ-004` if 1).
   - Every label in `answers` MUST exist in `{opt.label for opt in options}` (`ADE-MCQ-002`).
3. For `kind == "numerical"` (e.g. `Ans: 42.5`): 0 options is valid (exempt from
   `ADE-MCQ-001` and `ADE-MCQ-004`).
4. Explanation math that fails to typeset MUST fail with `ADE-MCQ-003`.
5. Adaptive option grid (`1-up` / `2-up` / `4-up`) is driven by measured option
   width vs `usable_w_pt`; `stem + options + answer` stay `breakable: false` when
   measured height ≤ `0.65 * usable_h_pt`.

## 4. Page Geometry & Spatial Envelope (`R-ADE-GEO-001`)

`PageGeometry` is the single spatial source of truth across Python and Typst:

- `a4`: `210.0 × 297.0 mm` (`595.28 × 841.89 pt`), `T/B 70.87pt`, `L/R 79.37pt` → `436.54 × 700.15 pt` usable
- `a5`: `148.0 × 210.0 mm` (`419.53 × 595.28 pt`), opt-in ADE `16mm` margins → `328.82 × 504.57 pt` usable
- `letter`: `215.9 × 279.4 mm` (`612.00 × 792.00 pt`), `T/B 70.87pt`, `L/R 79.37pt` → `453.26 × 650.26 pt` usable
- `legal`: `215.9 × 355.6 mm` (`612.00 × 1008.00 pt`), `T/B 70.87pt`, `L/R 79.37pt` → `453.26 × 866.26 pt` usable
- `mobile`: `108.0 × 192.0 mm` (`306.14 × 544.25 pt`), `T/B 22.68pt`, `L/R 19.84pt` → `266.46 × 498.90 pt` usable
- `custom`: Studio `trim_mm` and margins (`usable_w_pt × usable_h_pt`)

### 4.1 Media Target, Bounded Gradients, Dark-Vibrant Accents & Studio Promotion Seam (`R-ADE-UI-001`)

1. **`media_target` (`"print" | "digital"`):**
   - Defaults to `"print"` for `a4`, `a5`, `letter`, `legal` (PDF/A-2u archival + photocopy-safe) and `"digital"` for `mobile`, Studio web previews, and `vector_card.py` social cards (overridable).
2. **2-Stop WCAG-Audited Gradients (Digital Only):**
   - Only emitted when `media_target == "digital"`. Uses a 2-stop `GradientSpec` (`start_colour_role`, `end_colour_role`, `angle_deg` mapped to Typst `gradient.linear(...)`) on `promotion` CTA cards and `title` hero banners (never behind body prose).
   - **Hard WCAG gate:** `min(contrast(ink, stop1), contrast(ink, stop2)) >= 4.5` via CE-1.0.0 `contrast_ratio`. Any gradient failing the `4.5:1` floor MUST fail closed (`ADE-CLS-001` or `CE-ERR-1` contrast gate).
3. **Dark-Surface Vibrant ("Neon-Safe") Accent Presets:**
   - Raw neon on white paper is prohibited (fails WCAG `4.5:1` and B/W photocopying). Vibrant OKLCH accents (e.g. electric cyan, emerald, coral) are permitted on `"digital"` only when paired with a deep dark surface (`surface_mode: "dark_vibrant"`, e.g. `#0F172A` / `#111827`) whose foreground text and accent both clear `4.5:1` contrast via CE-1.0.0.
4. **Studio `PromotionNode` Seam & Pill-CTA Card Rules:**
   - `link_extraction.extract_links_from_manifest` and `studio/import_pipeline.py` MUST traverse `PromotionNode.links` alongside `HeadingNode`/`ParagraphNode`/`ListNode` so content-derived promotional and community links continue flowing into `classify_link` → `Marketing.candidates[]` / `Community.candidates[]` under the operator acceptance gate (`INV-024`).
   - Accepted `PromotionNode` items render as crisp bordered cards on `"print"` and as **2-column / pill-CTA cards** (`corner_radius_pt: 6.0`, platform icon + bold label + directional `→` + optional 2-stop gradient / `dark_vibrant` surface) on `"digital"`.

## 5. Failure Codes (`ADE-*`)

| Code | Condition |
|---|---|
| `ADE-CLS-001` | Construct has no design role in closed v1.0.0 taxonomy (`R-ADE-ROLE-001`) |
| `ADE-MCQ-001` | Choice-based MCQ stem without options (`options` empty) |
| `ADE-MCQ-002` | Any answer label in `answers` not present among option labels |
| `ADE-MCQ-003` | Explanation carries math that fails to typeset |
| `ADE-MCQ-004` | Choice-based MCQ has fewer than 2 options |

## 6. Negative-Control Plan (Required Before Phase 2–4 Exit)

Every Phase 2–4 PR MUST include passing positive controls and failing negative
controls for:
1. Unknown IR block / unmappable role → fails closed with `ADE-CLS-001`.
2. Absent ADE token set → byte-identical render (`R-ADE-DEF-001`).
3. Choice MCQ without options → `ADE-MCQ-001`; `<2` options → `ADE-MCQ-004`.
4. Single or multi-select (`Ans: A, E`) with missing option label → `ADE-MCQ-002`.
5. Numerical `Ans: 42.5` with 0 options → **passes** (exempt from `ADE-MCQ-001/004`).
6. Malformed explanation math → `ADE-MCQ-003`.
7. `References` / `Bibliography` link list at end of doc → NOT classified as `promotion`.
8. All 5 `page_preset` geometries (`a4`, `a5`, `letter`, `legal`, `mobile`) → exact `usable_w_pt × usable_h_pt`, `a5`/`mobile` contour-wrap disabled when side-prose `< 110pt`.
9. Gradient / `dark_vibrant` token failing `4.5:1` WCAG contrast against `ink` → fails closed; `PromotionNode` links MUST be extracted by `link_extraction` into Studio candidates.
