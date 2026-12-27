UNVERIFIED

# UAPE Automatic Design Engine — Semantic Role Plan

**Repository:** `kvrstudies-droid/UAPE`
**Branch:** `arena/71fec5d4-uape` (base `b4cedc9` of `main`)
**Plan status:** Ready for repository-owner review — **planning purpose only; no code is authorized by this document**
**Methodology:** `.agents-proposed/` skills (6-gate `frame · design · build · verify · ship`, ADR-before-code, weighted decision gate, evidence-over-claims, fail-closed semantics) applied to the active `repo-governance` skill v4.0
**Date:** 2026-12-27

> This plan preserves existing UAPE governance, accepted ADRs (ADR-0002/0003/0004/0005/0015), contracts (CWC, FA, LCC, CE), and engineering invariants (determinism, offline, fail-closed, byte-identity default). It does not authorize commits to `main`, contract semantic changes without separate scoped review, or any build step.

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
| **Figure / `fletcher` / `vega-lite` / `python-stem`** | `ImageNode`/`StemPlotNode` → `master.typ:213-249` | `figure` / `stem` | Caption styling is Typst default; no caption design role |
| **Math** | `MathSpan` (`schema.py:15`) → `mitex`/`mi` (`master.typ:148-152`) | `math` | No display-vs-inline size/leading policy as a role |
| **Colour** | CE-1.0.0 (`contracts/color-engine-1.0.0.md`, ADR-0015) → `sys.inputs.color_tokens` → `master.typ tok()` | CE roles (paper/ink/line/danger/…) | CE is colour-only; it has no content-role awareness — the ADE must map design roles to CE colour roles |

**Core finding:** the protocol's semantic universe is larger than the engine's role universe. The engine today understands 8 content roles (`heading, body, list, table, figure, stem, callout, math, caption` per `contracts/layout-composition-1.0.0.md:45-58`) but the protocol authoring universe includes **title, subheading tiers, span emphasis, MCQ (with its seven identified parts), note, callout, and promotions** — constructs that currently pass through with no design decision of their own. The 8-role list is not sustainable as an external-LLM authoring contract (owner directive, 2026-12-27); the plan replaces it with a protocol-complete, closed role set (§5.1.2) and decomposes the MCQ into its identified parts (§5.1.1) so Typst and Python control each part precisely.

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
| document title (front matter) | `title` | `document_title` → new `TitleNode` (optional) |
| `#`–`######` | `heading` (level-aware: `heading-1`…`heading-6` sub-roles) | `HeadingNode.level` |
| subheading | `subheading` (a `heading` with level ≥ 2, distinct typographic tier) | level policy |
| paragraph | `body` | `ParagraphNode` |
| bold / italic / code / link spans | span-level emphasis flags (`strong`, `emph`, `code`, `link`) — design tokens for weight/slant, **no new block role** | `TextSpan` |
| MCQ | `mcq` (a composite block, decomposed into its identified parts — see §5.1.1) | new `McqNode` (typed: stem, options, answer, explanation) |
| callout (`**Note:**`/`**Warning:**`) | `callout` (authored; distinct from `diagnostic`) | new `CalloutNode` (severity: note/warning/info) |
| note | `note` (a `callout` sub-role) | `CalloutNode.kind` |
| list | `list` (+ ordered/unordered sub-role) | `ListNode` |
| table | `table` (+ header/body sub-roles) | `TableNode` |
| figure (incl. fence figures) | `figure` (+ `caption`) | `ImageNode`/`StemPlotNode` |
| math | `math` (+ `math-display`/`math-inline`) | `MathSpan.display` |

### 5.1.1 MCQ: a composite block with identified parts

An MCQ is **not** one atomic block. It decomposes into **seven uniquely identified parts**, each individually addressable by Typst and Python so each can be controlled precisely:

| # | Part | Authoring form (CWC protocol §4) | Design role | Per-part controls |
|---|---|---|---|---|
| 1 | **Stem** | `[Q1.] A 12 V battery drives 2 A through a lamp. Its resistance is:` | `mcq-stem` | keep-with-options (never orphaned from its options); emphasis-safe weight; math typesetting |
| 2 | **Option 1 / A** | `- A) $3\,\Omega$` | `mcq-option` (with `mcq-option-a` variant) | label alignment (letter + content); wrap policy; minimum line length |
| 3 | **Option 2 / B** | `- B) $6\,\Omega$` | `mcq-option` (`mcq-option-b`) | same option policy; visual balance against other options |
| 4 | **Option 3 / C** | `- C) $12\,\Omega$` | `mcq-option` (`mcq-option-c`) | same option policy |
| 5 | **Option 4 / D** | `- D) $24\,\Omega$` | `mcq-option` (`mcq-option-d`) | same option policy |
| 6 | **Correct answer** | `Ans: B` | `mcq-answer` | **distinct typographic emphasis** (bold lead + accent colour role via CE-1.0.0); never mixed into the stem |
| 7 | **Explanation** | `By Ohm's law, $R = \frac{V}{I} = \frac{12}{2} = 6\,\Omega$.` | `mcq-explanation` | body weight, indented under the answer; keep-with-answer; may carry math |

**Why this decomposition is mandatory (owner directive, 2026-12-27):**

1. **Each part is unique and individually identified.** Treating an MCQ as one blob means Typst and Python cannot address the stem, an option, the answer, or the explanation separately. Only with the parts typed can the engine apply *precise* control: the stem must never be split from its options across a page break, each option keeps its letter-label alignment, the answer gets its own emphasis, and the explanation nests under it.
2. **The parts are enforceable invariants, not style.** The protocol already promises "pagination keeps the question, its options, and its answer in one page group" — that promise is only assertable if the parser emits typed parts. A page-group invariant over an atomic block is unverifiable.
3. **Option labels are data.** Option letters (`A`–`D`) are semantic identifiers — the answer key references them. They must be parsed as fields (not buried in the option text) so the answer `Ans: B` resolves against a real option letter, and so the engine can validate that the answer letter exists among the options.
4. **Determinism and negative controls.** Each part carries its own failure mode: stem without options (`ADE-MCQ-001`), answer letter not among the options (`ADE-MCQ-002`), explanation referencing math that fails (`ADE-MCQ-003`). A single atomic node cannot express these.

**IR representation:** `McqNode` carries `stem` (spans), `options: List[McqOption]` (each `{label: "A", content: spans}`), `answer: str` (the option letter), and `explanation: List[spans]` (optional). The parser derives `mcq-option-a`…`-d` from the option labels at classification time; an MCQ with a different option count (e.g. 3 options) stays valid — the labels, not the count, are the identity.

### 5.1.2 The expanded role set and why the 8-role list is not sustainable

The current 8-role list (`heading, body, list, table, figure, stem, callout, math, caption`) is **not sustainable as the contract for external LLM authoring** — the owner's directive is accepted as a design requirement, with the reasoning below.

**Why 8 roles fail an external-LLM authoring surface:**

1. **Semantic loss at the boundary.** An external LLM following the CWC protocol can *write* a title, a subheading, an MCQ, a note, or a callout — constructs the 8-role list cannot name. The author is forced to emit semantics the engine has no role for, and the engine is forced to demote or ignore them. A contract the author can satisfy but the engine cannot honor is not a contract.
2. **The protocol and the role list disagree.** The protocol defines constructs (title, subheading tiers, MCQ with identified parts, note/callout) that have no corresponding role. Every such construct is a silent semantic gap — the document *parses* but the intended design never happens.
3. **Role granularity, not role count, is the real requirement.** The issue is not merely "8 is too few" — it is that the role set must cover **every construct the protocol permits an author to emit**, and must be closed (fail-closed on anything outside it). A sustainable list is one where: for every construct in the protocol, there is exactly one role; for every role, there is a token set; and anything else fails closed with a named code.
4. **Authoring-style stability.** External LLMs converge on a stable style when the role vocabulary is stable, explicit, and machine-checked. An ambiguous or incomplete role list produces divergent authoring styles (different MCQ formatting, inconsistent callout phrasing) that the engine then cannot normalize deterministically.

**The expanded, protocol-complete role set (v1.0.0):**

| Role | Block/span | Covers (protocol) | Status |
|---|---|---|---|
| `title` | block | document title (front matter `document_title`) | new |
| `heading` (+ `heading-1`…`heading-6` sub-roles) | block | `#`–`######`, never skipping levels | existing, level-aware |
| `subheading` | block | heading level ≥ 2 (a distinct typographic tier, not a body heading) | new |
| `body` | block | plain paragraphs | existing |
| `strong` / `emph` / `code` / `link` | span-level | `**bold**`, `*italic*`, `` `inline code` ``, `[label](url)` | new (span emphasis flags, not block roles) |
| `list` (+ `list-ordered`/`list-unordered`) | block | `-` and `1.` items | existing, sub-typed |
| `table` (+ `table-header`/`table-body`) | block | GFM pipe tables | existing, sub-typed |
| `mcq` (+ the 7 part-roles §5.1.1) | composite block | `[Q1.]` stem, options A–D, `Ans:`, explanation | new |
| `callout` (+ `note`/`warning`/`info` sub-roles) | block | `**Note:**`, `**Warning:**` bold lead-ins | new (authored; distinct from pipeline `diagnostic`) |
| `figure` (+ `caption`) | block | images and fence figures | existing, sub-typed |
| `stem` | block | `python-stem` plots | existing |
| `math` (+ `math-display`/`math-inline`) | span | `$…$` / `$$…$$` | existing, sub-typed |
| `promotion` | block | marketing/community links section (protocol §5) | new |

**Closure rule (R-ADE-ROLE-001):** every construct the CWC protocol permits MUST map to exactly one role; every role MUST have a versioned token set; an emitted construct with no role MUST fail closed (`ADE-CLS-001`) rather than demoted. The role set is versioned with the design-engine contract — adding a role is a minor bump, removing or re-semanticizing one is a major bump (ADR + migration note, mirroring CWC §12).

### 5.2 Design-token resolver

Each role resolves to a **design-token set** — deterministic, versioned, offline:

```
role ──► DesignTokens{
  type_scale, weight, slant, leading, gap_after_pt,
  alignment, keep_together, page_break_policy,
  colour_role (maps to CE-1.0.0 CE roles),
  accessibility_rules (bold-only emphasis → fails/augments)
}
```

- Tokens are **data, not code**: a versioned JSON/schema artifact (CWC/LCC pattern — generated schema + drift test), so a design change is a new token-set name + parity test, never a silent edit.
- **Absent tokens ⇒ legacy Typst defaults ⇒ byte-identical render** (the ADR-0015 `tok(key, legacy-fallback)` pattern; probe before consuming in `master.typ`).
- Colour mapping: ADE roles map to CE colour roles (e.g. `callout` → `danger_tint`/`danger`; `mcq-answer` → `accent`), consuming `resolve_theme()` output — the ADE never invents colours (ADR-0015 rule, unchanged).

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
  - `ADE-MCQ-001` — MCQ stem without options (options MUST be present and non-empty).
  - `ADE-MCQ-002` — answer letter not among the option labels (e.g. `Ans: E` when only A–D exist).
  - `ADE-MCQ-003` — explanation carries math that fails to typeset.
  - `ADE-MCQ-004` — option count below the minimum (fewer than 2 options).
- Token-set absent → legacy defaults (byte-identity), never an error.
- Accessibility violation (e.g. bold-only emphasis conveying meaning, or a `strong`/`emph` flag with no textual redundancy) → audit flag, not silent pass.
- Runtime failure degrades like existing figures: bounded "design unavailable" notice; import QA verdict fails.

## 6. Phased plan and gates

### Phase 1 — Decision gate + contract skeleton (Tier 2)
- **Activities:** Commit this plan as a Scope Declaration; draft **ADR-0016** (Automatic Design Engine — semantic role layer) with the decision gate above; draft the design-role taxonomy + design-token schema (new `contracts/design-engine-1.0.0.md` + `.schema.json`, additive — **no semantic change to CWC/FA/LCC/CE**).
- **Exit gate:** ADR accepted before any code; taxonomy maps every protocol construct 1:1 with a rationale; token schema validates; negative-control plan documented (unknown role, absent token set, MCQ without options).

### Phase 2 — Typed IR + role classification (Tier 2)
- **Activities:** Add optional typed nodes to `schema.py` (`TitleNode`, `McqNode`, `CalloutNode`) — **additive, optional, byte-compatible** (absent ⇒ current behavior); extend `classify_block` with the **expanded role set** (§5.1.2) — every protocol construct maps to exactly one role, unknown fails closed (`ADE-CLS-001`); parse the MCQ convention into its **seven identified parts** (§5.1.1: stem, options A–D, answer, explanation) in `markdown_parser.py`, with option letters as parsed fields so the answer key resolves against real options; parse callout lead-ins and the promotion-links section; keep the existing 8 roles untouched in behavior.
- **Exit gate:** Positive + negative controls per new node and per MCQ part — stem-without-options (`ADE-MCQ-001`), answer-letter-not-among-options (`ADE-MCQ-002`), malformed explanation math (`ADE-MCQ-003`), unknown construct (`ADE-CLS-001`); page-group invariant test (stem + options + answer never split across a page break); full suite green; default-path byte-identity probe green (ADR-0005 `test_default_path_byte_identity` pattern).

### Phase 3 — Token resolver + design plan (Tier 2)
- **Activities:** Implement the design-token resolver (role → tokens) as a stdlib-only module (the CE-1.0.0 module pattern — lazily exported, AST-controlled); emit the design-plan artifact; wire `design_plan → layout_state` through the existing overrides channel.
- **Exit gate:** `plan_reproducible_bytes` control green (same inputs ⇒ same plan bytes); token-set parity test (new token-set name + parity, frozen legacy set); drift test green.

### Phase 4 — Renderer consumption + CE mapping (Tier 2/3, probe-gated)
- **Activities:** Consume tokens in `master.typ` via `tok(key, legacy-fallback)` (probe-gated like ADR-0015 §8.3 — pinned compiler, seeded packages); map ADE roles → CE colour roles; MCQ keep-together via the pagination group policy the protocol already promises.
- **Exit gate:** Byte-identity probe with tokens absent (identical SHA-256); with tokens present, measured effect (e.g. MCQ stem/option/answer on one page group); CE parity tests green; PDF/A-2u QA unchanged.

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
| 1 | Owner reviews this plan + Scope Declaration | — | Ready for review |
| 2 | Draft ADR-0016 (decision gate §4) | Owner approval | Not started |
| 3 | Draft design-role taxonomy + token schema (Phase 1 contract skeleton) | ADR-0016 | Not started |
| 4 | Implement Phase 2 typed IR + classification + controls | Phase 1 gate | Not started |
| 5 | Implement Phase 3 token resolver + design plan | Phase 2 gate | Not started |
| 6 | Phase 4 renderer consumption (probe-gated) + CE mapping | Phase 3 gate | Not started |
| 7 | Phase 5 verification wiring + CI + evidence bundle | Phases 1–4 | Not started |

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
