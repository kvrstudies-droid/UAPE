# UAPE Automatic Design Engine — Semantic Role Plan

**Repository:** `kvrstudies-droid/UAPE`
**Branch:** `arena/71fec5d4-uape` (base `b4cedc9` of `main`)
**Plan status:** Phase 1 & Phase 2 implemented under owner authorization ("PROCEED TO EXCUTE", 2026-12-27T18:17:15Z); Phase 3–5 remain gated on PR #77 approval & merge
**Methodology:** `.agents-proposed/` skills (6-gate `frame · design · build · verify · ship`, ADR-before-code, weighted decision gate, evidence-over-claims, fail-closed semantics) applied to the active `repo-governance` skill v4.0
**Date:** 2026-12-27

> This plan preserves existing UAPE governance, accepted ADRs (ADR-0002/0003/0004/0005/0015), contracts (CWC, FA, LCC, CE), and engineering invariants (determinism, offline, fail-closed, byte-identity default). It does not authorize commits to `main`, contract semantic changes without separate scoped review, or unapproved Phase 3–5 build steps.

## 0. Scope declaration

- **User / problem:** The Universal Content Wrapping Protocol (CWC, `docs/uape-universal-content-wrapping-protocol.md`) makes the *content* semantics unambiguous to Typst and Python — title, heading, subheading, bold, italic, MCQ, callout, note, table, figure, math. The open question is: **what does the automatic design engine do with that semantic knowledge?** Today the engine knows only a reduced role set; the plan defines how every protocol construct becomes a deterministic *design* decision (typography scale, spacing, emphasis, colour role, keep-together, page-break policy) rather than a guess.
- **Goal:** A plan for one automatic design engine (ADE) that consumes the protocol's semantic roles and produces an audited, deterministic, fail-closed design plan — reusing the existing hood (CWC parser → IR → LCC → `master.typ` → CE colour tokens → convergence loop), not forking it.
- **In scope:** Semantic-role taxonomy extension; role → design-token mapping; design-plan artifact; engine wiring seams; determinism/negative-control discipline; phased implementation plan with gates.
- **Out of scope:** Changing CWC/FA/LCC/CE contract *semantics* without separate scoped review; replacing `AGENTS.md`; wholesale promotion of `.agents-proposed`; direct `main` commits; merging PRs; production deployment.
- **Acceptance:** Each phase yields a bounded scope, decision gate, implementation PR with negative controls, evidence record, and explicit owner disposition for residual risk.

## 1. The question, answered directly

The protocol answers **"what is this content?"** (a semantic label). The design engine must answer **"how should this content be designed?"** (a design decision). They are two layers of one contract:

```
CWC protocol ──► semantic label ──► design role ──► design tokens ──► Typst/Python action
(title, H1-H6,   (IR node + role)   (type scale,     (spacing, weight,   (master.typ,
 bold, italic,   classify_block)    gap, emphasis,   colour role,       layout_state,
 MCQ, callout,                      keep-together,   align, colour)     CE colour_tokens)
 note, table,                       page-break)
 figure, math)
```

Without the middle two layers, the protocol's semantic richness is **inert**: the parser can know a block is an MCQ, but if the engine has no `mcq` design role, the MCQ renders exactly like a body paragraph. The plan closes that gap with a **design-role taxonomy** and a **design-token resolver**, both deterministic and fail-closed.

## 2. Current-state audit (file:line, base `b4cedc9`, read-verified)

| Protocol construct | Where the semantics land today | Design role today | Gap |
|---|---|---|---|
| `#`–`######` headings, subheadings | `markdown_parser.py:357` (`heading_open`) → `HeadingNode` (`schema.py:29`) → `master.typ:182-183` `heading(level: …)` | `heading` (LCC `ROLE_TO_FA_ROLE` `layout_composition.py:88`) | Subheading is only a heading level — no distinct typographic treatment between level 2 and level 3 beyond Typst defaults |
| **bold / italic / code / links** | `TextSpan.bold/italic/code/link` (`schema.py:6-13`) → `render-spans` (`master.typ:146-168`) `strong/emph/raw/link` | none (span-level flags, no block role) | Span emphasis has no design-engine role — no weight/colour/size policy, no accessibility check on bold-only emphasis |
| **MCQ** (`[Q1.]`, options, `Ans:`) | **not a typed IR node** — protocol §4 convention only; parser sees paragraph + list | none | The protocol promises "pagination keeps the question, its options, and its answer in one page group" — **no typed MCQ node exists to enforce this**; no per-part control (stem, each option A/B/C/D, answer, explanation), no option-alignment, answer-emphasis, or exam-design policy |
| **Callout / note** (`**Note:**`, `**Warning:**` bold lead-ins) | plain paragraphs (protocol: no alert syntax exists) | none (no `note`/`callout` block role for authored content) | `DiagnosticCalloutNode` (`schema.py:91`) exists but is a *pipeline failure* node, not an authored callout; authored callouts get zero design treatment |
| **Title / document title** | YAML front matter `document_title` (protocol §6) → `typst_renderer.py` `doc_title` | none (metadata only, running header) | No title design role — no display-typeface, size, or spacing policy for the document title block |
| **Table** | `TableNode` (`schema.py:53`) → `master.typ:201-211` | `table` | Header row is always `strong` — no zebra/stripe, width, or wrap policy as a design role |
| **Code blocks** (```` ```python ````, ```` ```bash ````, ```` ```sql ````) | `markdown_parser.py:470-476` wraps non-figure fences in `ParagraphNode` with a single `TextSpan(code=True)` | `body` (no `CodeBlockNode` exists) | Fenced code blocks are indistinguishable from prose paragraphs at block level — no monospace container, background, padding, or keep-together/overflow policy |
| **Figure / `fletcher` / `vega-lite` / `python-stem`** | `ImageNode`/`StemPlotNode` → `master.typ:213-249` | `figure` / `stem` | Caption styling is Typst default; no caption design role (`inline-svg` uses `supplement: none`, imported images use Typst numbering) |
| **Math** (`$…$` / `$$…$$`) | `MathSpan` (`schema.py:15`); `math_block` (`markdown_parser.py:407-415`) is wrapped in `ParagraphNode` | `math` in `ROLE_TO_FA_ROLE`, but `classify_block()` returns `body` for `math_block`! | Display math blocks never receive the `math` role; no display-vs-inline size/leading/centering policy |
| **Source attribution** (`Source: …` under heading) | plain `ParagraphNode` (protocol §4) | none | No `source-attribution` role — renders as ordinary body text instead of muted/italic attribution |
| **Rejected / dropped LLM habits** (protocol §1–§2) | HTML & `:::` abort (`IngestionContractError`); unsupported diagrams abort/degrade; `>` blockquotes, `---` HR, indented code, and `$$…$$ (eq-1)` are silently dropped; `~~strike~~`, `==hl==`, `[^1]`, task/def lists print literal | none | External LLMs frequently emit these; parser boundary must stay explicit so ADE never guesses or silently styles forbidden syntax |
| **Colour** | CE-1.0.0 (`contracts/color-engine-1.0.0.md`, ADR-0015) → `sys.inputs.color_tokens` → `master.typ tok()` | CE roles (paper/ink/line/danger/…) | CE is colour-only; it has no content-role awareness — the ADE must map design roles to CE colour roles |

**Core finding:** the protocol's semantic universe is larger than the engine's role universe. The engine today understands 8 content roles (`heading, body, list, table, figure, stem, callout, math, caption` per `contracts/layout-composition-1.0.0.md:45-58`) — and even `math` is unreachable for `$$…$$` blocks because `markdown_parser.py` wraps them in `ParagraphNode` — while the protocol authoring universe includes **title, subheading tiers, span emphasis, fenced code blocks, display math, MCQ (single-choice, multi-select, numerical, with identified parts), source attribution, note/callout, and promotions**. The 8-role list is not sustainable as an external-LLM authoring contract (owner directive, 2026-12-27); the plan replaces it with a protocol-complete, closed role set (§5.1.2), decomposes the MCQ into its identified parts (§5.1.1), and covers all external LLM authoring styles (§5.1.3).

## 3. Council positions (MoE convergence, planning lens)

| Seat | Position that survives into the decision |
|---|---|
| Product / UX | The author's semantic label must survive end-to-end to a design decision — an MCQ the engine cannot *design as an MCQ* is a broken contract, not a style choice |
| Design council | Design roles must be **derived from content semantics, never guessed from layout geometry** — no "looks like a heading so style it like one" heuristics. The role set must be **protocol-complete and closed**: every construct an external LLM can emit has exactly one role, anything else fails closed. The current 8-role list is **not sustainable** for an external authoring surface (owner directive, 2026-12-27) — it cannot name title, subheading, MCQ, note, or authored callout, forcing semantic loss at the boundary. |
| Architecture | Reuse the existing chain (CWC → IR → LCC role → plan → Typst). The ADE is an **additive semantic layer**, not a new renderer — forking `master.typ` or the convergence loop is rejected |
| Front-end / Typst | `master.typ` stays static and zero-injection; design tokens travel as `sys.inputs` JSON (the `layout_state` / `color_tokens` pattern); absent tokens ⇒ legacy defaults ⇒ byte-identical render |
| Back-end / data | Determinism is non-negotiable: same IR + same engine version ⇒ same design plan bytes (the `plan_reproducible_bytes` discipline from ADR-0005 §9) |
| QA / accessibility | Every new design role needs a negative control (unknown role fails closed `LCC-CLS-001` pattern) and an accessibility check (bold-only emphasis, colour-alone encoding) |
| DevOps / release | Phased rollout behind the existing six-stage CI; byte-identity default preserved so the 688-test baseline stays green |
| Forward-deployed engineer | Ship seams, not a big-bang: typed IR nodes → role taxonomy → token resolver → plan wiring, each byte-compatible by default, each with a negative control |

## 4. Weighted decision gate

Dimensions (weights sum 100): semantic completeness (16) · determinism/offline (16) · hood integration (14) · accessibility guarantees (12) · evidence/negative-control strength (12) · reversibility (10) · dependency weight (10) · print/PDF-A compatibility (10). Scores 1–5 (5 best), weighted total /500.

| Option | Scores (sem, det, int, a11y, ev, rev, dep, prn) | Weighted /500 |
|---|---|---|
| **A. Semantic design-role layer over the existing IR/LCC chain (chosen)** | 5, 5, 5, 5, 5, 5, 5, 5 | **480** |
| B. Geometry-driven design (engine detects "looks like an MCQ" from layout) | 2, 3, 3, 2, 2, 3, 4, 3 | 278 |
| C. Extend Typst-only (`master.typ` conditionals on content patterns) | 3, 4, 2, 3, 3, 3, 5, 4 | 314 |
| D. External design service / VLM picks design per block | 3, 1, 1, 2, 1, 1, 1, 1 | 156 |

**Decision: Option A.** Runners-up lose at their strongest point:
- **B** violates the founding invariant — semantics come from the author's labels, not from geometry heuristics; geometry-detection is non-deterministic in intent and unverifiable.
- **C** leaves Python-side audit (the `vision_critic`/LCC dual channel) unable to verify design decisions against the semantic roles, and spreads policy across two languages.
- **D** violates determinism/offline — the same rejection ADR-0015 applied to colour (Option F there).

## 5. Architecture (the design, Option A)

### 5.1 Semantic-role taxonomy (additive, fail-closed)

One canonical role per protocol construct, mapped 1:1 from IR nodes/spans. Unknown constructs fail closed (`LCC-CLS-001` pattern), never silently demoted:

| Protocol construct | New/confirmed design role | Source |
|---|---|---|
| document title (front matter) | `title` (scaled by `content_type`: `chapter` / `section` / `appendix`) | `document_title` / `title` → new `TitleNode` (optional) |
| `#` primary section heading | `heading` (`heading-1` sub-role) | `HeadingNode.level == 1` |
| `##`–`######` subheadings | `subheading` (`heading-2`…`heading-6` sub-roles — distinct typographic tier; 1:1 with `level ≥ 2`, no overlap with `heading-1`) | `HeadingNode.level >= 2` |
| paragraph | `body` | `ParagraphNode` |
| bold / italic / code / link spans | span-level emphasis flags (`strong`, `emph`, `code`, `link`) — design tokens for weight/slant, **no new block role** | `TextSpan` |
| fenced code block (```` ```python ````, ```` ```bash ````, …) | `code-block` (plain monospace container; optional `language` tag) | new `CodeBlockNode` (replacing `ParagraphNode` wrapping) |
| MCQ / assessment (`[Q1.]`, options, `Ans:`, explanation) | `mcq` (composite block decomposed into identified parts — see §5.1.1; supports `single-choice`, `multi-select`, `numerical`, `true-false`) | new `McqNode` (typed: kind, stem, options, answers, explanation) |
| callout (`**Note:**`, `**Warning:**`, `**Tip:**`, `**Example:**`, `**Definition:**`, `**Theorem:**`, Telugu equivalents) | `callout` (authored; distinct from pipeline `diagnostic`, with `note`/`warning`/`info`/`tip`/`example`/`definition`/`theorem` sub-roles) | new `CalloutNode` (kind, title, body) |
| source attribution (`Source: …` under heading) | `source-attribution` | new `SourceAttributionNode` |
| list | `list` (`list-ordered`, `list-unordered`, `list-definition-leadin` for `- **Term:** desc`) | `ListNode` |
| table (incl. figure-fallback tables) | `table` (`table-header`, `table-body`, plus alignment/density policy) | `TableNode` |
| figure (standalone image + registered fence figures) | `figure` (+ `caption`, preserving `inline-svg` vs imported numbering) | `ImageNode` |
| `python-stem` plot | `stem` | `StemPlotNode` |
| math (`$…$` / `$$…$$`) | `math-display` (block, new `MathBlockNode`) and `math-inline` (span, `MathSpan.display == False`) | `MathBlockNode` / `MathSpan` |
| promotion / community links (protocol §5) | `promotion` (deterministic end-of-document link-only section rule) | new `PromotionNode` (or `SectionRole` tag) |

### 5.1.1 MCQ & Assessments: composite block with identified parts and all LLM styles

An MCQ is **not** one atomic block. It decomposes into **uniquely identified parts**, each individually addressable by Typst and Python so each can be controlled precisely:

| # | Part | Authoring form (CWC protocol §4 + LLM variants) | Design role | Per-part controls |
|---|---|---|---|---|
| 1 | **Stem** | `[Q1.] A 12 V battery drives 2 A through a lamp. Its resistance is:` | `mcq-stem` | keep-with-options (never orphaned from its options); emphasis-safe weight; math typesetting |
| 2..N | **Options (2–6+)** | `- A) $3\,\Omega$` (also `A.`, `(A)`, `**A)**`, `1.` after `[Q1.]`, Telugu `(అ)`/`(ఆ)`/`(ఇ)`/`(ఈ)`) | `mcq-option` (with `mcq-option-<label>` e.g. `mcq-option-a`…`-d`+) | label alignment (letter + content); wrap policy; minimum line length; visual balance across options |
| N+1 | **Correct answer(s)** | `Ans: B`, `Ans: A, C`, `Ans: 42.5` (also `**Ans:**`, `Answer:`, `Correct Answer:`, `సమాధానం:`) | `mcq-answer` | **distinct typographic emphasis** (bold lead + accent colour role via CE-1.0.0); never mixed into the stem; placement token (`inline_after_question` \| `end_of_section_key` \| `hidden_student_copy`) |
| N+2 | **Explanation** | `By Ohm's law, $R = \frac{V}{I} = \frac{12}{2} = 6\,\Omega$.` (or `Explanation:` / `Solution:` lead-in) | `mcq-explanation` | body weight, indented under the answer; keep-with-answer; may carry math |

**Why this decomposition is mandatory (owner directive, 2026-12-27):**

1. **Each part is unique and individually identified.** Treating an MCQ as one blob means Typst and Python cannot address the stem, an option, the answer, or the explanation separately. Only with the parts typed can the engine apply *precise* control: the stem must never be split from its options across a page break, each option keeps its letter-label alignment, the answer gets its own emphasis, and the explanation nests under it.
2. **The parts are enforceable invariants, not style.** The protocol already promises "pagination keeps the question, its options, and its answer in one page group" — that promise is only assertable if the parser emits typed parts. A page-group invariant over an atomic block is unverifiable.
3. **Option labels are data.** Option labels (`A`–`D`+, `1`–`4`, `(అ)`–`(ఈ)`) are semantic identifiers — the answer key references them. They must be parsed as fields (not buried in the option text) so `Ans: B` or multi-select `Ans: A, C` resolves against real option labels, and so the engine can validate that every answer label exists among the options.
4. **All assessment styles covered without false rejection:**
   - **Single-choice (`Ans: B`):** 2–6+ options, 1 answer label resolved against options.
   - **Multi-select (`Ans: A, C`):** protocol §4 explicitly permits comma-separated answers; `answers: List[str]` validates *every* label against the parsed options.
   - **Numerical / short-answer (`Ans: 42.5`):** protocol §4 explicitly permits numeric answers with **zero options**; classified as `kind="numerical"`, exempt from `ADE-MCQ-001`/`ADE-MCQ-004` (which apply only to choice-based questions).
   - **True / False (2 options):** minimum option count is 2 (`ADE-MCQ-004`), so 2-option questions remain valid.
5. **Determinism and negative controls.** Each part carries its own failure mode: choice-based stem without options (`ADE-MCQ-001`), answer label not among the options (`ADE-MCQ-002`), explanation referencing math that fails (`ADE-MCQ-003`), choice-based question with fewer than 2 options (`ADE-MCQ-004`). A single atomic node cannot express these.

**IR representation:** `McqNode` carries `kind: Literal["single", "multi", "numerical"]`, `question_number: str` (e.g. `"Q1"`), `stem` (spans), `options: List[McqOption]` (each `{label: "A", content: spans}`), `answers: List[str]` (parsed option labels or numeric/short-answer value), and `explanation: List[spans]` (optional). The parser normalizes option markers (`- A)`, `- A.`, `- (A)`, `**A)**`) into canonical labels and derives `mcq-option-<label>` at classification time; an MCQ with 2, 3, 4, or 5+ options stays valid — the labels, not a hardcoded count of 4, are the identity.

### 5.1.2 The expanded role set and why the 8-role list is not sustainable

The current 8-role list (`heading, body, list, table, figure, stem, callout, math, caption`) is **not sustainable as the contract for external LLM authoring** — the owner's directive is accepted as a design requirement, with the reasoning below.

**Why 8 roles fail an external-LLM authoring surface:**

1. **Semantic loss at the boundary.** An external LLM following the CWC protocol can *write* a title, a subheading, a fenced code block, display math, an MCQ (single, multi-select, or numerical), source attribution, a note/callout, or a promotion section — constructs the 8-role list cannot name (or misclassifies as `body`). The author is forced to emit semantics the engine has no role for, and the engine is forced to demote or ignore them. A contract the author can satisfy but the engine cannot honor is not a contract.
2. **The protocol and the role list disagree.** The protocol defines constructs (title, subheading tiers, MCQ with identified parts, `Source:`, note/callout, code blocks, display math) that have no corresponding role. Every such construct is a silent semantic gap — the document *parses* but the intended design never happens.
3. **Role granularity, not role count, is the real requirement.** The issue is not merely "8 is too few" — it is that the role set must cover **every construct the protocol permits an author to emit**, and must be closed (fail-closed on anything outside it) with **strict 1:1 mapping** (no ambiguous overlap such as `heading-2` vs `subheading`). A sustainable list is one where: for every construct in the protocol, there is exactly one role; for every role, there is a token set; and anything else fails closed with a named code.
4. **Authoring-style stability.** External LLMs converge on a stable style when the role vocabulary is stable, explicit, and machine-checked. An ambiguous or incomplete role list produces divergent authoring styles (different MCQ formatting, inconsistent callout phrasing, colon-inside vs colon-outside bold lead-ins) that the engine then cannot normalize deterministically.

**The expanded, protocol-complete role set (v1.0.0):**

| Role | Block/span | Covers (protocol) | Status |
|---|---|---|---|
| `title` | block | document title (front matter `document_title`/`title`, scaled by `content_type`) | new |
| `heading` (`heading-1`) | block | `#` top-level section heading | existing, level-pinned (level 1) |
| `subheading` (`heading-2`…`heading-6`) | block | `##`–`######` subheadings, never skipping levels (1:1 with level ≥ 2) | new (replaces level ≥ 2 overlap) |
| `body` | block | plain paragraphs | existing |
| `strong` / `emph` / `code` / `link` | span-level | `**bold**`, `*italic*`, `` `inline code` ``, `[label](url)` | new (span emphasis flags, not block roles) |
| `code-block` | block | non-figure fenced blocks (```` ```python ````, ```` ```bash ````, ```` ```sql ````) | new (`CodeBlockNode`) |
| `list` (`list-ordered`/`list-unordered`/`list-definition-leadin`) | block | `-`, `1.`, and `- **Term:** desc` items | existing, sub-typed |
| `table` (`table-header`/`table-body`) | block | GFM pipe tables + figure-fallback tables | existing, sub-typed |
| `mcq` (+ `mcq-stem`, `mcq-option-*`, `mcq-answer`, `mcq-explanation`) | composite block | `[Q1.]` stem, options, `Ans:` (`B`, `A, C`, `42.5`), explanation | new (`McqNode`) |
| `callout` (`note`/`warning`/`info`/`tip`/`example`/`definition`/`theorem`) | block | bold lead-ins (`**Note:**`, `**Note**:`, Telugu `**గమనిక:**`, etc.) | new (authored; distinct from pipeline `diagnostic`) |
| `source-attribution` | block | `Source: …` directly under a heading | new (`SourceAttributionNode`) |
| `figure` (+ `caption`) | block | standalone images and registered fence figures (`fletcher`, `vega-lite`, Stable/Arena) | existing, sub-typed |
| `stem` | block | `python-stem` plots (no adjacent metadata block) | existing |
| `math-display` | block | `$$…$$` display math blocks | existing role, newly reachable (`MathBlockNode`) |
| `math-inline` | span | `$…$` inline math spans | existing, sub-typed |
| `promotion` | block | end-of-document marketing/community links section (protocol §5) | new |

**Closure rule (R-ADE-ROLE-001):** every construct the CWC protocol permits MUST map to exactly one role; every role MUST have a versioned token set; an emitted construct with no role MUST fail closed (`ADE-CLS-001`) rather than demoted. The role set is versioned with the design-engine contract — adding a role is a minor bump, removing or re-semanticizing one is a major bump (ADR + migration note, mirroring CWC §12).

### 5.1.3 External LLM Authoring-Style Coverage Matrix

External LLMs produce predictable authoring styles (and predictable edge-case habits). The ADE covers **every** permitted style deterministically at the parser/IR boundary and keeps forbidden styles fail-closed:

| External LLM authoring style | Examples in the wild | Parser normalization / IR | ADE role & design treatment |
|---|---|---|---|
| **Prose & hierarchy** | `chapter` / `section` / `appendix`, `#`…`######`, `te:`/`en:` title maps | `TitleNode` + `HeadingNode` (1–6) + `ParagraphNode` | `title` (scaled by `content_type`), `heading-1`, `subheading` (`heading-2`..`6`), `body` |
| **Bilingual Telugu + English** | Mixed Telugu/Latin prose, `language_mode: te-IN`, `font_primary_te: "Tiro Telugu"` | `lang` + script detection on spans/blocks | Script-aware leading/line-height tokens (extra room for Telugu vowel signs/conjuncts) + FA role (`body-te` / `classical-te` / `body-latin`) |
| **Pedagogical callouts** | `**Note:**`, `**Note**:`, `**Warning:**`, `**Tip:**`, `**Example 1:**`, `**Definition:**`, `**Theorem:**`, `**గమనిక:**` | Case-insensitive allowlist, colon inside or outside `**…**` → `CalloutNode(kind, title, spans)` | `callout` sub-role (`note`, `warning`, `tip`, `example`, `definition`, `theorem`) → tinted box + left accent rule + icon/label weight; non-allowlisted bold lead-ins stay `body` |
| **Definition-style lists** | `- **Term:** explanation` (LLM workaround for forbidden def lists) | `ListNode` with `list-definition-leadin` sub-type when every item opens with bold lead-in | Bold term weight + hanging indent / spacing token |
| **Assessments (all 4 kinds)** | Single (`Ans: B`), Multi (`Ans: A, C`), Numerical (`Ans: 42.5`), True/False (`A) True`, `B) False`), `A.`/`(A)`/`**A)**`/`(అ)`, `Answer:`/`సమాధానం:` | `McqNode(kind, question_number, stem, options, answers, explanation)` | `mcq` composite + per-part tokens (`mcq-stem`, `mcq-option-*`, `mcq-answer`, `mcq-explanation`) + answer-key placement policy |
| **Source attribution** | `Source: NCERT Class X, Ch. 12` under heading | `SourceAttributionNode` | `source-attribution` (smaller scale, italic/muted ink, tight `gap_after` to heading) |
| **Code & technical blocks** | ```` ```python ````, ```` ```bash ````, ```` ```sql ````, ```` ```json ````, inline `` `code` `` | `CodeBlockNode(code, language)` (separate from inline `TextSpan(code=True)`) | `code-block` (monospace box, subtle surface fill, `keep_together` for short snippets, wrap/overflow guard) |
| **Tables** | Key-value 2-col tables, numeric comparison tables, figure-fallback tables | `TableNode` (column content-type hint: numeric vs text) | `table-header` + `table-body` (zebra stripe, header rule, right-align numeric columns, proportional width hints) |
| **Figures & schematics** | `![alt](path "cap")`, `fletcher`, `vega-lite`, `python-stem`, Stable/Arena fences | `ImageNode` (with `Fig-ID`/`Alt-Text`/`Caption`) or `StemPlotNode` (no metadata block) | `figure` + `caption` (preserving `inline-svg` vs numbered figure distinction) or `stem` |
| **Mathematics** | Inline `$E=mc^2$`, block `$$…$$`, currency `\$100` / `$500` | `MathBlockNode` (`$$…$$`) vs `MathSpan(display=False)` | `math-display` (centered, vertical padding, keep-with-lead) vs `math-inline` |
| **Promotions / community links** | End-of-doc section with `[Telegram](url)`, `[YouTube](url)` one per line | `PromotionNode` (only when near doc end, ≥1 link-only list/lines, explicit promo heading; negative-controlled against References/Bibliography) | `promotion` (compact card/footer-band styling, separated from teaching prose) |
| **Forbidden / dropped Markdown** | Raw HTML, `:::` fences, `mermaid`/`tikz`, `~~strike~~`, `==hl==`, `[^1]`, `- [ ]`, `> quote`, `---` HR, `$$…$$ (eq-1)` | Ingestion/figure gates reject HTML, `:::`, and unsupported diagrams; `>`/`---`/indented code/labeled `$$` remain parser-boundary gaps | **No silent ADE styling**: forbidden syntax fails at CWC/ingestion; literal-printed extensions stay `body` |

### 5.2 Design-token resolver

Each role resolves to a **design-token set** — deterministic, versioned, offline:

```
(role, lang/script, content_type) ──► DesignTokens{
  type_scale, weight, slant, leading, gap_after_pt,
  alignment, keep_together, page_break_policy,
  colour_role (maps to CE-1.0.0 CE roles),
  accessibility_rules (bold-only emphasis → fails/augments)
}
```

- **Script & `content_type` awareness:** Token resolution accepts `lang` (e.g. `te` vs `en`, giving Telugu prose appropriate leading for vowel signs/conjuncts and honouring `font_primary_te`) and `content_type` (`chapter` | `section` | `appendix` for `title` scale) and `page_preset` (`a4` | `a5` | `letter` | `legal` | `mobile`).
- Tokens are **data, not code**: a versioned JSON/schema artifact (CWC/LCC pattern — generated schema + drift test), so a design change is a new token-set name + parity test, never a silent edit.
- **Absent tokens ⇒ legacy Typst defaults ⇒ byte-identical render** (the ADR-0015 `tok(key, legacy-fallback)` pattern; probe before consuming in `master.typ`).
- Colour mapping: ADE roles map to CE colour roles (e.g. `callout` → `danger_tint`/`danger` or `accent_tint`/`accent`; `mcq-answer` → `accent`; `code-block` → `surface_muted`), consuming `resolve_theme()` output — the ADE never invents colours (ADR-0015 rule, unchanged).

### 5.2.1 Typst + Python Dimensional, Algorithmic & Creative Design Rules

Acting as a joint **Typst v0.15 + Python typesetting council**, the engine does not assign static, disconnected numbers per role. It applies **coupled dimensional and algorithmic rules** over the *same* element properties (`type_scale`, `leading`, `gap_after_pt`, `column_widths`, `columns`, `keep_together`, `inset`, `stroke`) so every page preset (`a4`, `a5`, `letter`, `legal`, `mobile`) and every real-world user story (exam prep on a `108mm × 192mm` phone vs print A4 textbook) renders with optical balance:

1. **Modular Typographic Scale (Deterministic Ratio Engine):**
   - Sizes derive from `(base_size_pt, scale_ratio, page_preset)` snapped to a `0.25pt` grid (`round(val * 4) / 4`): e.g., `a4`/`letter` base `10.5pt` with Minor Third (`1.20`) vs `mobile` base `9.5pt` (`master.typ:131`) with Major Second (`1.125`), so `title > heading-1 > subheading (h2..h6) > body > caption/source-attribution` stays strictly monotonic without overflowing narrow `mobile` margins (`7mm`).
2. **Coupled Typographic Triangle (`Size × Measure × Leading`) & Baseline Rhythm:**
   - Leading and `gap_after_pt` are quantized to multiples/half-multiples of the body baseline (`base_leading_pt`), keeping vertical rhythm coherent across blocks and collapsing adjacent gaps via Typst `v(..., weak: true)` (`master.typ:298`).
   - **Telugu optical compensation:** When `lang == "te"` or Telugu script density is high, `leading_mult` scales (`~1.15×`) to clear stacked conjuncts and vowel signs (`ి`, `ీ`, `ు`, `ూ`) without colliding with adjacent lines.
3. **Adaptive MCQ Option Grid (`1-up` / `2-up` / `4-up` via `measure()`):**
   - *User story:* Short options like `- A) $3\,\Omega$ … - D) $24\,\Omega$` (protocol §4) waste half a page in a 1-column list on A4, while long sentence options wrap awkwardly in 2 columns.
   - *Algorithm:* Typst `measure()` (or Python width hint + Typst `layout(avail => ...)` confirmation) checks `max(option_width_pt)` against `avail.width`: if all options fit `≤ 0.22 * avail.width` on `a4`/`letter` → **4-up (`1×4` grid)**; if `≤ 0.46 * avail.width` → **2-up (`2×2` grid)**; otherwise (and always when `mobile` options exceed `0.45 * avail.width`) → **1-up (`4×1` list)** with aligned label gutters.
4. **Budgeted Keep-Together & Split-Threshold (`breakable: false` vs Page Fill):**
   - *User story:* An MCQ with a 20-line worked explanation should not force a 55% blank gap on the previous page.
   - *Algorithm:* `mcq-stem + mcq-option-* + mcq-answer` form a hard `sticky` / `breakable: false` group when total measured height ≤ `0.65 * body_height_pt`; `mcq-explanation` carries a soft `keep-with-answer` preference (`sticky` lead-in, breakable body) when the full 7-part composite would exceed the page-fill threshold. Similarly, `source-attribution` is `sticky` with its preceding heading, and `heading` / `subheading` enforce **Gestalt proximity** (`gap_before_pt >= 1.5 * gap_after_pt`) so headings sit visually closer to what they introduce.
5. **Proportional Table Column Packing (Replacing Equal `1fr`):**
   - `markdown_parser.py:543` currently sets `widths = [1.0] * col_count`. Python computes content-aware `column_widths` from each column's token lengths and type (tight, right-aligned numeric columns; wider, left-aligned prose columns; minimum header-word floor so headers never shatter mid-word), and triggers `LCC-OVF-001` / compact-scale fallback on `mobile` when `sum(min_col_widths) > avail.width`.
6. **Code-Block Measure & Overflow Guard:**
   - `code-block` checks max line length against `avail.width` (`~80 ch` on `a4` vs `~46 ch` on `mobile`) and applies a deterministic `type_scale` step-down or soft-wrap indicator (`↵`) rather than clipping off-page, with `breakable: false` for short snippets (`≤ 12` lines).
7. **Layout-Energy Coupling (`LCC §14`):**
   - Typst's `costs: (hyphenation: 100%, widow: 100%, orphan: 100%, runt: 100%)` and `linebreaks: "optimized"` (`master.typ:116-122`) work with ADE's `gap_after_pt` and `leading_mult` overrides; measured `<probe>` and `<p_bound>` positions feed directly into `layout_composition.py`'s layout-energy objective (`LCC-ENG-001`), so design-token choices never introduce orphans, collisions, or unflagged whitespace gaps.

### 5.2.2 Page Sizes, Page Geometries & Spatial Envelope (Verified Audit + ADE Rules)

Today, page sizes and margins live across three places (`master.typ:69-74,125-144`, `studio/registry.py:38-48`, and `layout_composition.py:154-157,726-728`) with two **read-verified geometry gaps** that Phase 3/4 must close cleanly:

| Preset | Trim (`mm`) | Trim (`pt`) | Current `master.typ` margins | Current usable body (`pt`) | Current `layout_composition.py` (`build_plan`) | ADE target spatial policy (opt-in) |
|---|---|---|---|---|---|---|
| `a4` (default) | `210.0 × 297.0` | `595.28 × 841.89` | `T/B: 2.5cm (70.87pt)`, `L/R: 2.8cm (79.37pt)` | `436.54 × 700.15` | `595.28pt` width, A4 margins | `base 10.5pt` (or legacy `11pt`), `~65 ch` measure, max-fig `250pt` |
| `a5` | `148.0 × 210.0` | `419.53 × 595.28` | **Gap:** inherits A4 `2.5cm/2.8cm` (`158.74pt` horiz!) | `260.79 × 453.54` (cramped!) | **Gap:** `:726` falls back to `612.0pt`! | Opt-in `a5` margins (`T/B: 16mm`, `L/R: 16mm` → `328.82 × 504.57pt` usable), `base 10.0pt`, `~50 ch`, `max-fig 180pt` |
| `letter` (`us-letter`) | `215.9 × 279.4` | `612.00 × 792.00` | inherits `2.5cm/2.8cm` | `453.26 × 650.26` | `612.0pt` width, A4 margins | `base 10.5pt`, `~68 ch`, `max-fig 230pt` |
| `legal` (`us-legal`) | `215.9 × 355.6` | `612.00 × 1008.00` | inherits `2.5cm/2.8cm` | `453.26 × 866.26` | **Gap:** `:726` uses `612pt` width, assumes A4 height | Exact `612.0 × 1008.0pt` budget, `base 10.5pt`, `max-fig 260pt` |
| `mobile` | `108.0 × 192.0` | `306.14 × 544.25` | `T/B: 8mm (22.68pt)`, `L/R: 7mm (19.84pt)` | `266.46 × 498.90` | **Gap:** `:726` uses `612pt` width + A4 margins! | Exact `306.14 × 544.25pt` + `8mm/7mm` margins, `base 9.5pt`, `1-up` MCQs, `max-fig 180pt` |
| `custom` (Studio) | user `trim_mm` | `mm → pt` | Studio margin + bleed (`3.175mm`) | `trim - margins` | Derived from `PageSetup` | Parameterized from `usable_w_pt × usable_h_pt`, never hardcoded |

**Spatial & geometric invariants enforced across ALL presets:**

1. **Single Spatial Truth (`PageGeometry`):** Python (`layout_composition.py` + ADE) and Typst (`master.typ`) derive `usable_w_pt`, `usable_h_pt`, and `max_figure_height_pt` from the same preset table (`a4`, `a5`, `letter`, `legal`, `mobile`, `custom` + `portrait`/`landscape`), eliminating the `page_w = 595.28 if a4 else 612.0` bug while keeping default-path (no ADE/LCC opt-in) renders byte-identical.
2. **Spatial Overflow & Margin Guard (`LCC-OVF-001`):** Every block (`figure`, `stem`, `table`, `code-block`, `mcq-option-*`) is checked against `usable_w_pt` and `usable_h_pt` of the active preset (not A4), with `OVERLAP_TOL_PT = 4.0pt` preserved.
3. **Unknown `page_preset` Disposition:** Arbitrary `page_preset` strings (e.g. `test_stage1_ir.py:78` `"crown_quarto_2col"`) remain valid at IR ingestion (defaulting to `a4` in legacy mode), while ADE strict spatial mode flags unrecognized presets with an explicit diagnostic rather than silently applying A4 widths to a non-A4 sheet.
4. **Proportional Spatial Budgets:** `max_figure_height_pt` (`0.36 * usable_h_pt`), MCQ keep-together budget (`0.65 * usable_h_pt`), and contour-wrap minimum side-prose width (`>= 110pt` — disabling contour wrap on narrow `mobile`/`a5` when side-prose would drop below `110pt`, falling back to standalone centered figure) all scale from `usable_w_pt` and `usable_h_pt`.

### 5.2.3 Digital vs. Print UI/UX Strategy: Bounded Gradients, Neon-Safe Accents & Studio Promotion Seam

1. **`media_target` Split (`"print" | "digital"`):**
   - `a4`, `a5`, `letter`, and `legal` default to `"print"` (photocopy-safe, PDF/A-2u archival, solid high-contrast surfaces); `mobile`, Studio web previews, and `vector_card.py` social cards default to `"digital"` (overridable).
2. **2-Stop WCAG-Audited Gradients (`"digital"` only):**
   - Emits a 2-stop `GradientSpec` (`start_colour_role`, `end_colour_role`, `angle_deg` → Typst `gradient.linear(...)`) on `PromotionNode` CTA cards and `TitleNode` hero banners (never behind body prose).
   - **Hard CE-1.0.0 gate:** `min(contrast(ink, stop1), contrast(ink, stop2)) >= 4.5`; any endpoint failing `4.5:1` fails closed.
3. **Dark-Surface Vibrant ("Neon-Safe") Accent Presets:**
   - Raw neon on white paper is forbidden (fails WCAG `4.5:1` and B/W photocopying). Vibrant OKLCH accents (electric cyan, emerald, coral) are enabled on `"digital"` via `surface_mode: "dark_vibrant"` (`#0F172A` / `#111827` surface) where both foreground text and accent clear `4.5:1` contrast via CE-1.0.0.
4. **Studio `PromotionNode` Seam & Pill-CTA Card Rules:**
   - `link_extraction.extract_links_from_manifest` and `studio/import_pipeline.py` MUST traverse `PromotionNode.links` alongside `HeadingNode`/`ParagraphNode`/`ListNode` so extracted links still flow through `classify_link` → `Marketing.candidates[]` / `Community.candidates[]` under the operator acceptance gate (`INV-024`).
   - Accepted `PromotionNode` items render as crisp bordered cards on `"print"` and as **2-column / pill-CTA cards** (`corner_radius_pt: 6.0`, platform icon + bold label + `→` + optional 2-stop gradient / `dark_vibrant` surface) on `"digital"`.

### 5.3 Design-plan artifact

A machine-readable **design plan** (JSON, JSON Schema 2020-12, generated from pydantic + drift test), computed by Python, applied through the **existing `layout_state` overrides channel** — `master.typ` is NOT forked:

```
CWC envelope → markdown_parser → IR (typed nodes) → classify_block (roles)
  → design_plan (roles → tokens → overrides) → layout_state → master.typ
  → measure/query (Typst truth) → vision_critic/convergence (verify)
```

Provenance (`engine_version`, `ade_version`, `ir_sha256`, token-set name) travels inside the plan, mirroring the LCC plan contract §3.3.

### 5.4 Failure discipline

- Unknown construct / unmappable role → fail closed with an `ADE-*` code (new taxonomy, mirroring `LCC-CLS-001`). Registered v1.0.0 codes:
  - `ADE-CLS-001` — construct has no design role (the closure rule R-ADE-ROLE-001).
  - `ADE-MCQ-001` — choice-based MCQ stem without options (options MUST be present and non-empty; numerical `Ans: 42.5` is classified `kind="numerical"` and exempt).
  - `ADE-MCQ-002` — any answer label in `answers` not among the option labels (e.g. `Ans: E` or `Ans: A, E` when only A–D exist).
  - `ADE-MCQ-003` — explanation carries math that fails to typeset.
  - `ADE-MCQ-004` — choice-based MCQ option count below the minimum (fewer than 2 options).
- Token-set absent → legacy defaults (byte-identity), never an error.
- Accessibility violation (e.g. bold-only emphasis conveying meaning, or a `strong`/`emph` flag with no textual redundancy) → audit flag, not silent pass.
- Runtime failure degrades like existing figures: bounded "design unavailable" notice; import QA verdict fails.

## 6. Phased plan and gates

### Phase 1 — Decision gate + contract skeleton (Tier 2)
- **Activities:** Commit this plan as a Scope Declaration; draft **ADR-0016** (Automatic Design Engine — semantic role layer) with the decision gate above; draft the design-role taxonomy + design-token schema (new `contracts/design-engine-1.0.0.md` + `.schema.json`, additive — **no semantic change to CWC/FA/LCC/CE**).
- **Exit gate:** ADR accepted before any code; taxonomy maps every protocol construct 1:1 with a rationale; token schema validates; negative-control plan documented (unknown role, absent token set, MCQ without options, multi-select bad label, numerical exemption).

### Phase 2 — Typed IR + role classification (Tier 2)
- **Activities:** Add optional typed nodes to `schema.py` (`TitleNode`, `CodeBlockNode`, `MathBlockNode`, `McqNode`, `CalloutNode`, `SourceAttributionNode`, `PromotionNode`) — **additive, optional, byte-compatible** (absent ⇒ current behavior); extend `classify_block` with the **expanded role set** (§5.1.2) — every protocol construct maps 1:1 to exactly one role (no `heading-2` vs `subheading` overlap), unknown fails closed (`ADE-CLS-001`); parse the MCQ convention into its **identified parts** (§5.1.1: stem, normalized options, `answers: List[str]`, explanation) in `markdown_parser.py` across single-choice, multi-select (`Ans: A, C`), numerical (`Ans: 42.5`), and Telugu labels; parse callout lead-ins (colon inside/outside bold, English + Telugu allowlist), `Source:` attributions, and end-of-doc `promotion` sections; keep the existing 8 roles untouched in behavior.
- **Exit gate:** Positive + negative controls per new node, per MCQ part, and per external LLM style — choice stem-without-options (`ADE-MCQ-001`), multi-select/single bad answer label (`ADE-MCQ-002`), malformed explanation math (`ADE-MCQ-003`), <2 options (`ADE-MCQ-004`), numerical `Ans: 42.5` accepted with 0 options, `References` section NOT misclassified as `promotion`, unknown construct (`ADE-CLS-001`), `CodeBlockNode` + `MathBlockNode` separated from `ParagraphNode`; page-group invariant test (stem + options + answer never split across a page break); full suite green; default-path byte-identity probe green (ADR-0005 `test_default_path_byte_identity` pattern).

### Phase 3 — Token resolver + design plan (Tier 2)
- **Activities:** Implement the design-token resolver `(role, lang/script, content_type, page_preset, media_target) → tokens` as a stdlib-only module (the CE-1.0.0 module pattern — lazily exported, AST-controlled), including `PageGeometry` for all 5 presets (`a4`, `a5`, `letter`, `legal`, `mobile`) + `custom` Studio trim/margins, modular typographic scale (`0.25pt` grid), Telugu optical leading compensation, Gestalt heading proximity (`gap_before >= 1.5 * gap_after`), proportional `TableNode.column_widths` calculation, `media_target` `"digital"` 2-stop WCAG-audited gradient + `dark_vibrant` ("neon-safe") presets, and `link_extraction`/`import_pipeline` traversal of `PromotionNode.links`; emit the design-plan artifact; wire `design_plan → layout_state` through the existing overrides channel.
- **Exit gate:** `plan_reproducible_bytes` control green (same inputs ⇒ same plan bytes); token-set parity test (new token-set name + parity, frozen legacy set); all 5 `page_preset` geometries (`a4`, `a5`, `letter`, `legal`, `mobile`) + `custom` verified for exact `usable_w_pt × usable_h_pt` and monotonic scale; gradient & `dark_vibrant` `4.5:1` WCAG negative control; `PromotionNode` link-extraction test; proportional table width test; drift test green.

### Phase 4 — Renderer consumption + CE mapping (Tier 2/3, probe-gated)
- **Activities:** Consume tokens in `master.typ` via `tok(key, legacy-fallback)` and `get-override(...)` (probe-gated like ADR-0015 §8.3 — pinned compiler, seeded packages); map ADE roles → CE colour roles; implement adaptive MCQ option grid (`1-up`/`2-up`/`4-up` via `measure()`), budgeted keep-together (`stem + options + answer` ≤ `0.65 * usable_h_pt`, breakable long explanation), `a5`/`mobile` contour-wrap `>= 110pt` side-prose guard, `code-block` overflow guard, and `PromotionNode` pill-CTA / 2-stop `gradient.linear(...)` rendering on `"digital"` vs solid bordered card on `"print"`.
- **Exit gate:** Byte-identity probe with tokens absent (identical SHA-256 across `a4` and `mobile`); with tokens present, measured effect across `a4`, `a5`, `letter`, `legal`, and `mobile` (short-option MCQ renders 2-up/4-up on A4/Letter and 1-up on mobile; `stem+options+answer` stay on one page group; `heading` proximity ratio holds; `a5`/`mobile` contour wrap disables cleanly when side-prose < `110pt`; `"digital"` `PromotionNode` renders pill-CTA / gradient card while `"print"` renders solid photocopy-safe card); CE parity tests green; PDF/A-2u QA unchanged.

### Phase 5 — Verification + rollout (Tier 3)
- **Activities:** Wire ADE checks into the dual channel (`typst.query` structure + pymupdf positions — the ADR-0005 "what landed where" discipline); add ADE controls to the six-stage CI; Studio surface (Page Setup) exposes token-set choice behind the operator gate.
- **Exit gate:** Every new role has a failing negative control and a passing positive control; full 688-test baseline green; evidence bundle committed (`docs/verification/design-engine-…/`); rollout note + rollback plan (delete module/contract/tests/gate — high reversibility by construction).

## 7. Cross-phase working rules

1. Active `AGENTS.md` + `repo-governance` skill v4.0 are the operating authority; `.agents-proposed` remains reference methodology (ADR-0014 partial-adoption decision intact).
2. Accepted ADRs/contracts and deterministic baselines are preserved; semantic changes to CWC/FA/LCC/CE require separate scoped review.
3. One user outcome + acceptance set per implementation PR; split unrelated work.
4. `main` stays protected; isolated branch + PR; never force-push or rewrite reviewed history.
5. Reuse existing modules/contracts before new abstractions (CE module pattern, LCC plan pattern, convergence loop).
6. Ground every API/version claim in current official docs; no invented flags or schemas.
7. Regression tests for success **and** the failure/security boundary.
8. Report observed evidence separately from author claims.
9. Human owner retains authority over merges, contract semantics, and releases.

## 8. Immediate execution order

| Order | Task | Depends on | Disposition |
|---:|---|---|---|
| 1 | Owner reviews this plan + Scope Declaration | — | Done (confirmed 2026-12-27) |
| 2 | Draft ADR-0016 (decision gate §4) | Owner approval | Done (`docs/adr-0016-automatic-design-engine.md`) |
| 3 | Draft design-role taxonomy + token schema (Phase 1 contract skeleton) | ADR-0016 | Done (`contracts/design-engine-1.0.0.md` + `.schema.json`) |
| 4 | Implement Phase 2 typed IR + classification + controls | Phase 1 gate | Done (PR #77 @ `70621c7`; `8/8` pytest, `20/20` schema, `6/6` CI) |
| 5 | Implement Phase 3 token resolver + design plan | Phase 2 gate | Done (PR #81, #83, #84, #85, #86; `6/6` CI) |
| 6 | Phase 4 renderer consumption (probe-gated) + CE mapping | Phase 3 gate | Done (PR #87 @ `d0df688`; `6/6` CI) |
| 7 | Phase 5 verification wiring + CI + evidence bundle | Phases 1–4 | Done (dual-channel + CI gate + `docs/verification/design-engine-2026-12-28/report.md`) |

## 9. Evidence references

- Wrapping protocol: `docs/uape-universal-content-wrapping-protocol.md` (CWC authoring surface, §1–§6)
- CWC contract: `contracts/content-wrapping-1.0.0.md` + `.schema.json` (ADR-0002)
- IR schema: `src/uape_layout/schema.py` (node types, span flags)
- LCC: `contracts/layout-composition-1.0.0.md` §2.1 (role mapping), §14 (layout energy), ADR-0005
- CE: `contracts/color-engine-1.0.0.md` + ADR-0015 (colour roles, token flow, byte-identity probe)
- Renderer: `master.typ` (`render-simple-block` `:176`, `render-spans` `:146`, diagnostic callout `:251+`)
- Governance: `AGENTS.md` (authority order), `.agents/skills/repo-governance/SKILL.md` v4.0
- Methodology scaffold: `.agents-proposed/` (AGENTS.md, `docs/specs/2026-12-23-universal-0-to-shipment-design.md`)
- Roadmap: `docs/superpowers/plans/2026-12-27-uape-implementation-roadmap.md`

## 10. Non-claims

- No claim that MCQ pagination grouping is enforced today — the protocol promises it; this plan makes it a typed, enforced invariant (Phase 2/4), not an assumption.
- No aesthetic-quality guarantee: design tokens are deterministic policy, not taste (the LCC §14 heuristic posture carries over).
- No new dependencies; the ADE module is stdlib-only (CE-1.0.0 pattern).
- No CMYK/PDF/X conformance claim; print path unchanged (BUILD.md §13.3 posture).
- Cross-environment byte-reproducibility of design plans is not pre-verified (ADR-0005 §8 posture — single pinned env, trigger on first reported divergence).
- No Studio control wiring is authorized by this plan — it is a recorded Phase 5 follow-up behind the operator gate.

---

Skipped / not checked: no code written or executed (planning only); no render probes run in this session; MCQ/callout parsing behavior in the live pipeline is read-verified from source only, not exercised end-to-end · Residual risk: the protocol's semantic universe currently exceeds the engine's role universe (title, subheading tiers, span emphasis, MCQ, note/callout have no design decision today); the plan closes this additively, but any contract semantic change requires separate owner-approved review.
