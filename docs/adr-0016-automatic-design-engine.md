# ADR-0016: Automatic Design Engine — Semantic Role Layer (ADE-1.0.0)

- **Status:** Accepted (Phase 1 decision gate — contract skeleton; implementation begins in Phase 2)
- **Date:** 2026-12-27
- **Precedes:** `contracts/design-engine-1.0.0.md` (ADE-1.0.0) ·
  `contracts/design-engine-1.0.0.schema.json`
- **Governs:** `docs/superpowers/plans/2026-12-27-automatic-design-engine-plan.md`
- **Does not reopen:** ADR-0002 (CWC), ADR-0003/0004 (FA), ADR-0005 (LCC),
  ADR-0006 (VCC), ADR-0015 (CE) — ADE consumes their outputs (validated IR,
  FA manifest families, LCC `layout_state` overrides, CE colour roles,
  `typst.query`/`pymupdf` dual-channel audit) and changes no existing
  contract semantics.
- **Branch:** `arena/71fec5d4-uape` (base `b4cedc9` of `main`)

## 1. Mission

Answer the open architectural question left by the Universal Content Wrapping
Protocol (`docs/uape-universal-content-wrapping-protocol.md`): **what does the
automatic design engine do with CWC's content semantics?**

Today, the engine understands only 8 content roles (`heading, body, list,
table, figure, stem, callout, math, caption` per `contracts/layout-composition-1.0.0.md`).
An external LLM following CWC emits `title`, subheading tiers, fenced code blocks,
display math, MCQs (single-choice, multi-select, numerical), `Source:`
attributions, authored `callout`/`note`/`warning` blocks, and `promotion`
sections — constructs that currently demote to `body` or have no design decision.

ADE-1.0.0 introduces an **additive, deterministic, fail-closed semantic design-role
and design-token layer** over the existing pipeline (`CWC → IR → LCC → master.typ`),
preserving byte-identical default renders when ADE tokens are absent.

## 2. Current-State Audit (base `b4cedc9`, read-verified)

| Construct | Current pipeline landing | Gap |
|---|---|---|
| Document `title` | Front matter `document_title`/`title` → running header only | No `title` block role or `content_type`-scaled display policy |
| `#` vs `##`–`######` | `HeadingNode.level` → `heading` | No distinct typographic tier between primary `heading` and `subheading` |
| Fenced code blocks | `markdown_parser.py:470-476` wraps non-figure fences in `ParagraphNode` with `TextSpan(code=True)` | Classified as `body`; no `CodeBlockNode` or `code-block` container/overflow policy |
| Display math `$$…$$` | `markdown_parser.py:407-415` wraps `math_block` in `ParagraphNode` | `classify_block()` returns `body` instead of `math`; `math` role is unreachable for blocks |
| MCQ (`[Q1.]`, options, `Ans:`, explanation) | Parsed as unlinked paragraph + list + paragraph | Protocol's page-group promise is unenforceable; no per-part control; multi-select (`Ans: A, C`) and numerical (`Ans: 42.5`) untyped |
| Authored callouts (`**Note:**`, `**Warning:**`) | Plain `ParagraphNode` | `DiagnosticCalloutNode` is pipeline-error-only; authored callouts get zero design treatment |
| `Source: …` | Plain `ParagraphNode` (protocol §4) | No `source-attribution` role |
| Page presets (`a5`, `legal`, `mobile`) | `master.typ:125-144` defines 5 presets (`a5` inherits A4 `2.5/2.8cm` margins); `layout_composition.py:726` checks `a4` vs `612.0pt` only | Python planner lacks `a5`, `legal`, and `mobile` usable-box geometry |

## 3. Owner Directives & Council Decisions

1. **MCQ as identified parts:** An MCQ decomposes into uniquely identified parts
   (`mcq-stem`, `mcq-option-*`, `mcq-answer`, `mcq-explanation`) so Typst and Python
   control each part precisely. Option labels are parsed as data (`Ans:` validates
   against real options). Multi-select (`Ans: A, C`) and numerical (`Ans: 42.5`,
   zero options) are first-class variants without false rejection.
2. **Closed, protocol-complete role set (`R-ADE-ROLE-001`):** The 8-role list is
   replaced by a closed, 1:1 role set covering every CWC-permitted construct
   (resolving the `heading-2` vs `subheading` overlap so `heading` = level 1 and
   `subheading` = levels 2–6). Anything outside the closed set fails closed
   (`ADE-CLS-001`).
3. **Typst + Python dimensional & algorithmic coupling:** Design tokens are
   derived from `(role, lang/script, content_type, page_preset)` using a modular
   typographic scale (`0.25pt` grid), Telugu optical leading compensation,
   adaptive `1-up`/`2-up`/`4-up` MCQ option grids via `measure()`, budgeted
   keep-together (`0.65 * usable_h_pt`), proportional `TableNode.column_widths`,
   and a single `PageGeometry` truth across `a4`, `a5`, `letter`, `legal`,
   `mobile`, and `custom`.

## 4. Weighted Decision Gate

Dimensions (weights sum 100): semantic completeness (16) · determinism/offline (16) ·
hood integration (14) · accessibility guarantees (12) · evidence/negative-control
strength (12) · reversibility (10) · dependency weight (10) · print/PDF-A compatibility (10).

| Option | Weighted /500 | Disposition |
|---|---|---|
| **A. Semantic design-role layer over existing IR/LCC chain** | **480** | **Chosen** — deterministic, offline, stdlib-only, byte-identical default |
| B. Geometry-driven design (heuristics) | 278 | Rejected — violates semantics-from-author invariant |
| C. Extend Typst-only (`master.typ` conditionals) | 314 | Rejected — blinds Python dual-channel audit |
| D. External VLM / design service | 156 | Rejected — non-deterministic, offline violation |

## 5. Non-Reopened Invariants & Reversibility

- **Default-path byte-identity:** Absent ADE tokens, `master.typ` uses frozen
  legacy defaults (`tok(key, legacy-fallback)` / `get-override(...)`) and produces
  byte-identical output to the pre-ADE baseline.
- **Zero new dependencies:** The ADE module is stdlib-only (CE-1.0.0 AST-controlled pattern).
- **High reversibility:** Phase 1 is contract-only; Phases 2–5 are additive and
  reversible by removing the ADE module, contract, and opt-in hooks.

## 6. Phased Execution & Exit Criteria

- **Phase 1 (this ADR):** ADR-0016 + `contracts/design-engine-1.0.0.md` + `.schema.json` + negative-control plan.
- **Phase 2:** Additive typed IR nodes (`TitleNode`, `CodeBlockNode`, `MathBlockNode`, `McqNode`, `CalloutNode`, `SourceAttributionNode`, `PromotionNode`) + 1:1 `classify_block` + negative controls.
- **Phase 3:** Stdlib-only token resolver + `PageGeometry` + `DesignPlan` artifact + `layout_state` wiring.
- **Phase 4:** Probe-gated `master.typ` consumption + CE colour role mapping + adaptive MCQ grids + `a5`/`mobile` spatial verification.
- **Phase 5:** Dual-channel (`typst.query` + `pymupdf`) verification + CI gates + evidence bundle.
