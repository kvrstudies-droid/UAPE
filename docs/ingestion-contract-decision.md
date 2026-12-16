# ADR-0001: Formal Ingestion Contract Specification (FICS) — Partial Adoption

- **Status:** Accepted (decision gate passed with evidence; implementation limited to the adopted subset)
- **Date:** 2026-12-14
- **Decision:** **Partially adopt** — confidence **high**
- **Scope:** Markdown ingestion boundary (`src/uape_layout/parsers/markdown_parser.py`) only.
  All other ingestion boundaries (docx, xlsx, csv) are unchanged.
- **Skill used:** `ingestion-contract-adoption` (defined in Appendix A; the repository has no
  skill registry — `AGENTS.md`, `.cursor`, `skills/` are absent — so the skill is recorded here
  rather than registered, per the anti-bureaucracy gate).

## 1. Decision summary

FICS is a **document-markup conformance spec** (inline syntax, math/currency lexer,
`:::` container grammar, a 10-container registry), not an ODCS-style data-pipeline
contract. Against this repository it scores **4.22 / 5 (current contract) vs 1.96 / 5
(FICS as a whole)** on the weighted matrix below. Most of FICS §3.2 is **already
conformant** via `dollarmath_plugin(allow_space=False, allow_digits=True)`
(`markdown_parser.py:213`), and FICS §3.1's escaping requirements are **already
satisfied structurally** by the JSON-data-flow emitter (`master.typ:71-97`) and pinned
by `tests/test_stage1_ir.py:25`. FICS §3.4's registry **conflicts with this repository
on three counts**: it supports `graphviz` (explicitly in the repo's unsupported set,
`markdown_parser.py:202`), omits the repo's flagship `fletcher`/`vega-lite` figures, and
its container names do not match the production manuscript's actual dialect
(`::: syllabus_mapping {...}` — which also violates FICS's "colons immediately
followed by name" fence rule because of the space). Its cross-branch compilation
targets (EPUB, LMS, Operator Review Hub) do not exist in this repository.

Two FICS requirements, however, expose **demonstrated failures in current behavior** and
are adopted: (a) raw HTML is currently **silently dropped** — an entire `<div>` block
including its text vanishes, and `<a href>` loses its href — and FICS §3.1's
line/column blocking lint fixes that; (b) `:::`-shaped lines are currently rendered as
**literal paragraph text** (silent raw-text fallback, explicitly forbidden by FICS
§3.3), which would silently misrender the production manuscript's 46 container fences.
Both lints are corpus-verified zero-impact (neither the showcase nor any test fixture
contains raw HTML or `:::` lines).

## 2. Current-state ingestion contract map (Phase 0)

| Boundary | Contract representation | Validation | Evidence |
| --- | --- | --- | --- |
| Markdown → IR | `markdown-it-py` ("commonmark" + table + dollarmath) → Pydantic IR nodes | Parse-time: `ValueError` on bad YAML front matter; `FigureSpecError` on unsupported diagram language; figure policy `strict/auto/diagnostic` | `src/uape_layout/parsers/markdown_parser.py:83-110` (front matter), `:205-426` (body loop), `:213` (math config), `:308` (unsupported language), `:429/:444` (entry points) |
| Inline contract | `_parse_inline_tokens` (`:35-83`): strong/em/link/code/math/text; **no `html_inline` branch → silent drop** | none for HTML | probes: `<div>` block dropped entirely; `<a href>` href lost; stray `<` stays text |
| Block contract | heading `:224`, paragraph `:242`, math `:274`, fence `:288`, list `:~345`, table `:379`; **`html_block` falls through `:425` → silent drop**; `:::`-lines → literal paragraph | none | probes recorded in §4 |
| Math/currency | `dollarmath_plugin(allow_space=False, allow_digits=True)` = Pandoc `tex_math_dollars` rules | covered by injection test for `$100.` literal | `markdown_parser.py:213`, `tests/test_stage1_ir.py:25-67` |
| Front matter | YAML (`---` … `---`), `yaml.safe_load`, non-dict → treated as no front matter | `ValueError("Invalid Markdown YAML front matter.")` | `markdown_parser.py:83-110`, tests `:68-165` (7 front-matter tests) |
| Word (.docx) → IR | structural walk → Pydantic nodes; merged-table dedup | test-pinned | `docx_parser.py:155`, `tests/test_stage1_ir.py:167` |
| CSV/XLSX → IR | polars/openpyxl → `TableNode`; null → `""`; p95 column widths `[4,48]` | test-pinned | `tabular_parser.py:11-63`, `tests/test_stage1_ir.py:198` |
| Canonical IR | Pydantic `DocumentManifest`, `schema_version: Literal["1.0.0"]` (`schema.py:118-119`), byte-identical JSON round-trip | Pydantic at construction | `tests/test_stage1_ir.py:55-66` |
| Emitter escaping | IR strings → `sys.inputs.ir_json` → `master.typ:6` → `[#span.text]` (`master.typ:71-97`) — data, never re-parsed as markup | injection test pins `#box[test] @ref` literal | `master.typ:6,71-97`, `tests/test_stage1_ir.py:25` |
| Render-time gates | SVG safety audit (XXE/external refs), PDF figure probe audit, prepress QA, visual critic | `FigureOutputError`, QA report, diagnostics callouts (reader-safe text) | `rendering_harness.py:279-351`, `qa_gate.py`, `docs/rendering-safeguards.md` "Policy matrix" |
| Idempotency | SHA-256 deterministic block IDs (`markdown_parser.py:31-33`), content-addressed STEM/telemetry caches, byte-identical rebuilds | `tests/test_stage6_batch.py` | test evidence |
| CI | `pytest -v` (96 tests) + figure-harness artifact | `.github/workflows/ci.yml` | — |
| **Absent** | agent instructions (`AGENTS.md`/`CLAUDE.md`/`.cursor`), skill registry, ADRs (this is the first), pre-commit, YAML/JSON-Schema contracts, PII handling, quarantine (except figure diagnostics), ownership/SLA metadata | — | repo listing |

## 3. FICS requirement traceability matrix (Phase 1)

| # | FICS clause (MUST-level) | Current repository behavior | Gap / overlap / conflict | Evidence | Risk | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | §3.1 inline whitelist: bold, italic, ~~strike~~, `==highlight==`, `H~2~O`, `x^2^`, `<kbd>` (attrs forbidden) | bold/italic/code/links supported; strike/highlight/sub/sup render as **literal text**; `<kbd>` tags silently dropped | partial overlap; **0 corpus usage** of any unsupported form | probes; corpus grep = 0 in both files | low either way | **Reject** (no demand; literal fallback is visible to authors) |
| R2 | §3.1 all other raw HTML → **blocking lint with line and column** | `html_block` silently dropped **including text**; `html_inline` tags silently dropped (href lost) | **GAP — demonstrated silent data loss** | probes: `<div>x</div>` → only `After.` remains; `<a href>` → plain text | data loss on any future HTML input | **Adopt** |
| R3 | §3.1 reserved chars unescaped in IR; escaped by each emitter | IR carries strings; Typst emitter embeds data (`[#span.text]`), never re-parses markup — no escaping needed or performed | overlap — **conformant structurally** | `master.typ:71-97` | double-escaping if adopted literally | **Adopt as documented conformance only** (no code change) |
| R4 | §3.1 `#let`/`#set`/`#eval` are literal text | literal `TextSpan`; test pins `#box[test] @ref` | overlap — **conformant and tested** | `tests/test_stage1_ir.py:25` | — | **No change**; pin `#eval` in new vectors |
| R5 | §3.2 single-pass O(n) scanner, no look-around regex (Rust regex incompatibility) | markdown-it dollarmath plugin scans tokens; Python target | overlap / **unverifiable & irrelevant claim** (no Rust component) | `markdown_parser.py:213` | none | **No change** (non-claim: O(n) not independently verified) |
| R6 | §3.2 Pandoc inline math rules (open `$` not followed by ws; close `$` not preceded by ws, not followed by digit; `\$` literal) | `allow_space=False, allow_digits=True` implements exactly these rules | **overlap — already conformant** | probes: `$ x+1 $` literal, `$x+1 $5` literal, `\$500` → `$500` | regressions unpinned | **No change**; add pinning tests |
| R7 | §3.2 digit-leading math is math; isolated/multi-currency is text | `$2x+3=7$`/`$105$`/`$0.5m$` → math; `$500` → text; `$100 and $200` → text (auto, no manual `\$` needed) | **overlap — already conformant (better than FICS: no author escaping required)** | probes in §5 | regressions unpinned | **No change**; add pinning tests |
| R8 | §3.2 `$$` standalone lines; **automatic equation numbers + cross-ref anchors in IR** | block math parsed (`:274-283`); **no numbering/anchors** | gap = new feature, not a contract defect; 0 corpus demand | `MathSpan` has no number/anchor field | — | **Defer** (feature; revisit on requirement) |
| R9 | §3.3 fence syntax: 3+ colons **immediately** followed by lowercase name + `{k="v"}` | no container parsing; `:::callout` → literal paragraph | gap; **corpus conflicts**: manuscript uses `::: name` **with a space** | `november_2026_current_affairs_master_manuscript.md:21` (`::: syllabus_mapping {…}`) | adopting as-normative rejects the corpus | **Reject syntax as normative** |
| R10 | §3.3 nesting ≤3 with colon-count ordering; unclosed fence fails at EOF | none; 0 corpus nesting | gap, no demand | corpus grep | machinery cost | **Reject** (revisit with a real container feature) |
| R11 | §3.3 unknown containers **fail fast with line/column; no silent raw-text fallback** | `:::` lines silently become literal paragraphs; the manuscript's 46 fences would misrender silently | **GAP — demonstrated silent misrendering** | probe `:::callout{…}` → `ParagraphNode[':::callout…']`; manuscript grep = 46 | silent semantic loss | **Adopt the principle** (lint all `:::`-fence-shaped lines; no registry — see R15) |
| R12 | §3.3 `|||`, `||`, `+++` ignored inside code/math | dividers are plain text in **all** contexts (vacuously satisfied) | overlap (vacuous) | probe | — | **No change** |
| R13 | §3.3 `+++` column splitter; line-1 `+++` rejected unless **TOML** front matter | `+++` plain text; front matter is **YAML** `---` with tests | **conflict** (TOML vs tested YAML) | `markdown_parser.py:83-110` + 7 tests | breaks tested contract | **Reject** |
| R14 | §3.3 block math lexed before slot splitting | no slots exist | vacuous until containers exist | — | — | **Reject with R10** |
| R15 | §3.4 registry of 10 containers (mcq/checkpoint/callout/objectives/summary/glossary/columns/media/promo/render) with PDF/EPUB/LMS compilation | none of the 10 exist; **EPUB/LMS emitters do not exist**; `graphviz` is in FICS `:::render` but in the repo's unsupported set (`:202`); `fletcher`/`vega-lite` absent from FICS; corpus registry is a **different set** (`syllabus_mapping`, `current_affairs_item`, `statistic_callout`, `cause_effect_chain`, `comparison_pair`, `learning_objectives`, `prerequisites_block`) | **direct conflict ×3 + nonexistent targets** | `markdown_parser.py:202`; manuscript grep; repo grep for epub/lms/showybox/qr/cetz = 0 | building 2 nonexistent emitters; rejecting the real corpus | **Reject** |
| — | ODCS-style YAML contract + published JSON Schema driving CI and runtime | contract is code-first Pydantic (`schema_version: Literal["1.0.0"]`), single in-repo consumer, JSON round-trip tested; CI runs the suite that enforces it | adding YAML+JSON Schema = second source of truth with zero external consumers | `schema.py:118`, `tests/test_stage1_ir.py:55` | doc drift, no benefit | **Reject** (anti-bureaucracy gate: does not reduce uncertainty) |

## 4. Weighted decision matrix (Phase 2)

Weights sum to 100. Scores 1–5. "Current" = existing contract as mapped in §2.

| Dimension | W | Current | FICS (as a whole) | Note |
| --- | --- | --- | --- | --- |
| Coverage & precision | 12 | 3.5 | 2.5 | FICS precise on inline/fence but corpus-incompatible, figure-blind, docx/tabular-blind |
| Schema expressiveness | 8 | 4.5 | 1.5 | Pydantic IR + version vs undefined "Canonical IR" |
| Testability & falsifiability | 12 | 4.5 | 2.0 | 96 tests incl. negative controls vs normative prose, no vectors, unverifiable Rust claim |
| Validation at contract-time and runtime | 8 | 4.5 | 2.0 | parse → render → prepress → critic vs parse-lint only |
| Versioning & evolution | 8 | 4.0 | 1.0 | `schema_version` vs no version/evolution policy |
| Backward/forward compatibility | 10 | 4.5 | 2.0 | byte-identical rebuilds vs corpus-breaking fences |
| Error taxonomy & quarantine | 10 | 4.5 | 2.0 | strict/auto/diagnostic + reader-safe diagnostics vs binary blocking |
| Idempotency & replay | 4 | 4.0 | 1.0 | deterministic IDs, content-addressed caches vs silent |
| Provenance & observability | 4 | 3.5 | 1.5 | QA/harness/audit trails vs line/col only |
| Security & privacy | 4 | 4.0 | 3.0 | SVG XXE audit + sandbox + injection test vs HTML ban/`#eval` literal (good, narrow) |
| Developer experience | 4 | 3.5 | 3.5 | tie: precise diagnostics vs graded fallbacks |
| Agent legibility & harness | 4 | 4.0 | 2.5 | harness CLI + JSON reports vs no harness projection |
| Migration cost & TCO | 12 | 5.0 | 1.5 | 0 migration vs 10 containers × 3 emitters (2 nonexistent) |
| **Weighted total** | **100** | **4.22** | **1.96** | **FICS as a whole is not materially better** |

**Red-team summary (what FICS misses that the repo handles correctly):** the declarative
figure system (`fletcher`/`vega-lite`/`python-stem` fences with strict/auto/diagnostic
degradation, SVG/PDF audits, agent harness), the docx/xlsx/csv boundaries, the Pydantic
IR contract with versioned JSON round-trip, YAML front matter, reader-safe diagnostic
substitution (no raw source/stderr to readers), sandboxed STEM execution, and
deterministic byte-identical builds. FICS specifies none of these and its registry
actively conflicts with two of them.

## 4a. Decision

**Partially adopt.**

**Adopted (implemented):**
1. **R2** — raw HTML (block and inline, including comments) is a blocking ingestion
   error with line and column. Deviation from FICS: stricter — comments also rejected,
   because silently stripping them would violate the same no-silent-fallback principle.
2. **R11 (principle)** — any top-level line shaped like a container fence
   (`^ {0,3}:::`) is a blocking ingestion error with line and column. No FICS registry,
   no fence grammar, no nesting rules: unknown means *all* container fences fail until a
   registry matching the actual corpus dialect is designed.
3. **R6/R7/R4 conformance pinning** — tests that freeze the already-conformant
   math/currency/escaping behavior, each with a negative control.

**Rejected:** R1, R9 (as normative syntax), R10, R13 (TOML front matter), R14, R15
(container registry + EPUB/LMS compilation), ODCS YAML/JSON-Schema layer.

**Deferred:** R8 (equation numbering + cross-reference anchors) — a feature request with
no current requirement, not a contract defect.

**What would change the decision:** a real requirement to author any of the ten FICS
containers (or the manuscript's eight) end-to-end; an EPUB or LMS emitter; a second,
external consumer of the IR that cannot import the Pydantic schema.

## 5. Migration & rollback (Phase 3)

- **Strategy:** single-step, no dual validation needed — the adopted surface is two
  fail-fast lints plus pinning tests; no representation change, no schema change, no
  emitter change. All verified inputs (showcase, fixtures, tests) contain zero raw HTML
  and zero `:::` lines, so there is nothing to migrate.
- **Compatibility:** preserved for every input the repository actually builds. The one
  deliberate behavior change: inputs containing raw HTML or `:::` fences now raise
  `IngestionContractError` instead of silently losing content — the master manuscript
  (`november_2026_current_affairs_master_manuscript.md`, 46 fences, not referenced by
  any code) will fail fast until a corpus-matching container registry is designed; a
  tripwire test pins this.
- **Rollback:** revert the parser commit; lints are additive raises with no data
  dependencies.

## 6. Verification commands (Phase 5)

```bash
python -m pytest -q                      # full suite, incl. new contract tests
python .cache/showcase/build_reader.py   # showcase rebuild must stay byte-identical
grep -rn "<div\|:::" tests/fixtures/    # fixtures stay lint-clean
```

Negative controls (each must fail on a known-bad payload): raw HTML block, raw HTML
inline, `:::` fence line, plus positive controls proving every FICS §3.2 math/currency
vector keeps its current conformance.

## 7. Non-claims

- Not a PDF/UA, EPUB, or LMS conformance claim; those emitters do not exist here.
- Not an ODCS/data-contract adoption; no YAML contract or JSON Schema was introduced.
- O(n) lexer behavior (R5) is not independently verified and is irrelevant to the
  Python runtime.
- The lints are document-level and unconditional; they do not participate in the
  figure `strict/auto/diagnostic` policy matrix.
- This ADR does not certify the manuscript's container dialect; it only guarantees it
  will no longer be silently misrendered.

## Appendix A — Skill: `ingestion-contract-adoption`

- **Inputs:** spec text (MUST/SHOULD/MAY extraction), repo ingestion map with file:line
  evidence, corpus probes (measured behavior, not assumed), test inventory, CI config.
- **Decision matrix:** the weighted table in §4 (13 dimensions, weights sum 100);
  component-level adopt/reject per traceability row — a spec is adopted only where the
  row shows a *gap* (not overlap) and the corpus shows *zero or migratable* impact.
- **Migration plan template:** representation change? → dual validation needed? →
  corpus impact probe → expand/migrate/contract steps → rollback = revert commit.
- **Validation commands:** `pytest -q`, production rebuild (byte-identity), fixture
  greps, negative-control payload runs.
- **Exit criteria:** decision record written; every adopted rule has a positive test
  and a negative control; full suite green; production artifact unchanged; no stale
  references (grep).
- **Non-claims:** no certification of emitters that do not exist; no claim that
  rejected clauses are *wrong* — only that they are not demonstrably better *here*.
