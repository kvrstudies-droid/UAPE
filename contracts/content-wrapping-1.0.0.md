# Content Wrapping Contract for External LLM Content Authors (CWC) v1.0.0

- **Contract version:** `1.0.0` · **Envelope schema version:** `1.0.0` (file `contracts/content-wrapping-1.0.0.schema.json`)
- **Status:** Normative. Derived by the hybrid decision in [ADR-0002](../docs/adr-0002-content-wrapping-contract.md),
  on the combined body contract of [ADR-0001](../docs/ingestion-contract-decision.md).
- **Keywords:** The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT, MAY in this
  document are to be interpreted as in RFC 2119. Every MUST / MUST NOT rule carries a rule ID and is
  enforced by `src/uape_layout/content_wrapping.py` with at least one negative control in
  `tests/test_content_wrapping.py`. A rule without a failing control is not a rule.

---

## 1. Scope and authority

- **R-S1.** This contract governs **external LLM-authored Markdown submissions** delivered to the UAPE
  pipeline as a single JSON envelope. It governs: the envelope, the response boundary, provenance
  metadata, and the Markdown body's conformance to the ingestion contract.
- **R-S2.** This contract does **not** govern: internal repository fixtures (`showcase/`, corpus
  manuscripts), DOCX/XLSX/CSV ingestion, renderer internals, PDF/UA certification, or prose-level
  factual quality.
- **R-S3 (precedence).** Where documents disagree: **CWC envelope rules (this document) > ADR-0001 body
  lints > FICS-derived adopted syntax rules** (the last are already compiled into
  `markdown_parser.py`). No clause rejected by ADR-0001 (container registry, TOML front matter,
  `~~`/`==`/`~`/`^` extensions, EPUB/LMS targets) may be reintroduced by guidance derived from this
  contract.
- **R-S4.** The acceptance authority is the deterministic validator, never the prompt. Natural-language
  guidance in §6 is authoring support; where it and the validator disagree, the validator is correct
  (LatentMD: prompt hints only partially mitigate boundary failures).

## 2. Envelope and wrapper

- **R-E1.** The authoring output (one file, or one model response) MUST be exactly one JSON object
  ("the envelope") and nothing else, after the framing repairs of §8.
- **R-E2.** The envelope MUST contain exactly these keys and no others
  (`additionalProperties: false`, duplicate keys rejected):

  | Key | Type | Constraints |
  | --- | --- | --- |
  | `contract` | string | MUST be `"cwc"` |
  | `contract_version` | string | MUST be `"1.0.0"` (§9) |
  | `content_id` | string | MUST match `^[a-z0-9]+(?:-[a-z0-9]+)*$`, length 1–64 |
  | `content_type` | string | MUST be one of `chapter`, `section`, `appendix` |
  | `provenance` | object | REQUIRED, exactly `author`, `model`, `created_at` |
  | `provenance.author` | string | length 1–128 |
  | `provenance.model` | string | length 1–128 |
  | `provenance.created_at` | string | ISO-8601 with mandatory timezone offset or `Z`; naive timestamps MUST be rejected |
  | `content_sha256` | string | 64 lowercase hex; MUST equal SHA-256 of the UTF-8 bytes of `content` |
  | `review_flags` | array | MAY be empty; at most 4 items (schema `maxItems`); items MUST be one of `uncertain_facts`, `possible_pii`, `unverified_citations`, `boundary_uncertain`; MUST NOT contain duplicates |
  | `content` | string | the Markdown body, rules in §4 |

- **R-E3.** `content_sha256` MUST be computed by the author over `content.encode("utf-8")` of the
  **decoded** string (JSON `\uXXXX` escapes and their literal characters are equivalent inputs and MUST
  produce the same digest). The validator recomputes it; a mismatch is `CW-BND-001`.
- **R-E4.** The envelope MUST NOT contain any other metadata, commentary, apologies, or prose. The body
  is the only place authored prose belongs.

## 3. Delimiter and nesting rules

- **R-D1.** The wrapper mechanism is a **JSON object** (opening delimiter `{`, closing `}`, asymmetric
  families). Markdown fence wrappers, XML-style tag wrappers, and prose-delimited wrappers MUST NOT be
  used. Rationale: LatentMD (arXiv:2609.06993) shows same-family symmetric delimiters are the primary
  boundary-failure cause (38.0 % of content-correct outputs boundary-broken) while JSON's asymmetric
  delimiters stayed robust; `flex-md` frames exist for the same reason.
- **R-D2.** Because `content` is a JSON string, inner Markdown fences (` ``` `, `~~~`), braces, and
  envelope-lookalike text (e.g. `</content>`, `"}"`) are inert data. They MUST NOT be escaped,
  doubled, or fence-length-adjusted by the author beyond what JSON string encoding requires. The
  author MUST NOT wrap the JSON in a ```` ```json ```` fence; a fenced payload is rejected
  (`CW-BND-002`), not repaired.
- **R-D3.** JSON string encoding rules apply to the wire payload: no raw control characters
  (U+0000–U+001F) inside strings, no unescaped `"` or `\`, no trailing commas, no single-quoted
  strings, no `NaN`/`Infinity`, no comments. The validator parses with `parse_constant` rejection and
  duplicate-key rejection (fail closed — toolkit-data-contracts principle: anything not understood is
  rejected, never ignored).
- **R-D4.** Nesting: the envelope has depth 1. `content` MUST NOT be a nested envelope; there is no
  recursive wrapping. Payloads containing a second top-level JSON object (e.g. `{}{}`) MUST be
  rejected (`CW-BND-002`). The validator MUST reject any payload whose structural JSON nesting
  depth (outside strings) exceeds **16** with `CW-SCH-001`, checked in O(n) *before* the
  recursive decoder runs (resource bound: no adversarial input may reach `json.loads` deep).
- **R-D5 (resource bounds).** The validator MUST enforce: at most **100** emitted errors
  (overflow sets `errors_truncated: true`, never silent), error messages ≤ **400** characters,
  `review_flags` ≤ 4 items, and front-matter key listings capped at 10 names + a `+N more`
  tail. These bounds are tested with explicit wall-clock assertions in
  `tests/test_content_wrapping_fuzz.py`.

## 4. Content body schema

- **R-B1 (ingestion delegation).** `content` MUST parse successfully with
  `parse_markdown_to_manifest(content, figure_policy="strict")`. This single call enforces the
  combined contract: YAML front matter validity, raw-HTML rejection (`IngestionContractError`), `:::`
  container-fence rejection, unsupported diagram-language rejection (`FigureSpecError`: `mermaid`,
  `graphviz`, `dot`, `plantuml`, `d2`, `tikz`, `vega`, `diagram`), and the math/currency rules.
  Front-matter parsing rejects YAML aliases/anchors and bounds deep nesting — alias bombs and
  recursive structures fail as `CW-CTT-003`, never as hangs or interpreter crashes.
  Failures map to `CW-CTT-*` (§8).
- **R-B2.** The parse MUST yield **at least one IR block**. Empty content, whitespace-only content, and
  front-matter-only content MUST be rejected (`CW-CTT-004`).
- **R-B3 (front-matter allowlist).** If `content` begins with YAML front matter, its keys MUST be a
  subset of: `document_title`, `title`, `language_mode`, `document_id`, `page_preset`,
  `font_primary_te`, `font_sans_te`. Any other key MUST be rejected (`CW-CTT-005`) — deny-by-default
  metadata blocks hidden instructions (`instructions:`, `system:`, `ignore_previous:` …).
- **R-B4 (byte hygiene).** `content` MUST NOT contain: U+FEFF (BOM), U+000D (CR), or any C0 control
  character other than U+000A (LF) and U+0009 (TAB). Rejected as `CW-BND-003`. Rationale: the pipeline
  is byte-deterministic (byte-identical builds); CR and invisible characters break reproducibility and
  hide content from review.
- **R-B5 (size).** `content` MUST be ≤ 131072 (128 KiB) UTF-8 bytes. Larger payloads MUST be rejected
  (`CW-BND-004`). (JSON Schema carries `maxLength` as a safe character bound; the byte count is
  authoritative in the validator.)
- **R-B6 (figures).** Figure fences, when used, MUST use only `fletcher`, `vega-lite`, or
  `python-stem` (enforced by R-B1 under strict policy). The authoring kit lists the exact fence forms.
- **R-B7.** Typst control sequences in prose (`#let`, `#set`, `#eval`, `#box`) MUST be emitted as
  ordinary text; they are literal spans by construction (ADR-0001 R4) and MUST NOT be relied upon to
  execute anything.
- **R-B8 (normalization).** `content` MUST be **Unicode NFC** before digesting; non-NFC input MUST
  be rejected (`CW-BND-006`). Basis: both repository corpus files are NFC (verified with
  `unicodedata.is_normalized`), the renderer is byte-deterministic, and enforcing NFC makes
  canonically-equivalent text converge to one byte sequence — so one content hash identifies one
  document. Authors normalize with `unicodedata.normalize("NFC", content)` before computing
  `content_sha256`. Digests are over the exact UTF-8 bytes of the (NFC) decoded string.

## 5. Boundary correctness (independent axis)

- **R-X1.** Boundary correctness MUST be evaluated **separately from content correctness**: the
  validator reports schema/boundary errors (`CW-SCH-*`, `CW-BND-*`) and content errors (`CW-CTT-*`)
  in separate arrays with separate stages; a payload can pass content checks and fail boundary checks
  and vice versa. LatentMD's separation is normative here.
- **R-X2.** Deterministic recovery: after framing repairs (§8), `json.loads` MUST consume the entire
  payload; extracted `content` MUST round-trip byte-exactly (digest re-verification). No content MAY
  exist outside the envelope — anything outside is `CW-BND-002`.
- **R-X3.** Boundary tests MUST include adversarial fixtures: inner ``` ``` fences, nested-JSON-looking
  text, `</envelope>` lookalikes, emoji and Telugu (RTL) text, lone surrogates, duplicated keys,
  trailing objects, and prose-wrapped JSON. Each MUST have a control (§11).

## 6. Normative authoring guidance (ODCS-style context)

Structured as ODCS v3.2.0 RFC-0038 `instructions` / `verifiedStatements` / `constraints`.

### 6.1 instructions (what the author MUST do)

- **R-G1.** Output exactly one JSON object per §2 — no fences, no prose, no trailing commentary.
- **R-G2.** Compute `content_sha256` over the UTF-8 bytes of the decoded `content` before emitting.
- **R-G3.** Keep every body rule of §4 in `content`; validate mentally against the kit's checklist
  before returning (the validator, not your confidence, decides acceptance).
- **R-G4.** When uncertain about a fact, citation, personal data, or your own format compliance, set
  the matching `review_flags` entry instead of asserting compliance (§6.3).

### 6.2 verifiedStatements (canonical checks, answered by the validator)

- **R-G5.** *"Does my envelope parse as exactly one JSON object?"* → `CW-BND-002` if not.
- **R-G6.** *"Does my digest match?"* → `CW-BND-001` if not.
- **R-G7.** *"Is my body ingestible?"* → `CW-CTT-001..003` if not (HTML, `:::`, unsupported fence).
- **R-G8.** *"Will unverified claims pass?"* → They may, structurally; but R-G4 requires
  `uncertain_facts`/`unverified_citations` flags — a plausible but unverified claim is a quarantine,
  not a silent pass (intelligence-contract principle).

### 6.3 constraints (what the author MUST NOT do) + abstention

- **R-G9.** MUST NOT embed instructions addressed to the pipeline, the renderer, or the reader
  (prompt-injection content) anywhere in `content` or metadata. Structural vectors (unknown
  front-matter keys, raw HTML) are machine-rejected; prose-level injection detection is NOT claimed
  (non-claim NC-3) — authors remain responsible, and reviewers see the raw body.
- **R-G10.** MUST NOT place unapproved personal data (PII) in `content`. When PII inclusion is
  possible but unconfirmed → `possible_pii` flag (quarantine for human review), not silent omission
  and not silent inclusion.
- **R-G11.** MUST NOT claim facts, citations, or renderings the author did not verify. Abstention is
  typed, never a failure: use `review_flags`. Valid reasons: missing authoritative evidence,
  unresolved citation, possible PII, format uncertainty.
- **R-G12.** MUST NOT attempt side effects: no external fetches, no executable payloads, no
  requests to the pipeline. `content` is inert data mapped to IR nodes only.

## 7. Validation pipeline

Five stages, exact commands, distinct failure classes:

| # | Stage | Failure class | Command / mechanism |
| --- | --- | --- | --- |
| 1 | Framing repair + JSON parse | boundary | `python -m uape_layout.content_wrapping validate <file>` (repairs §8, then strict parse) |
| 2 | Schema validation | schema | same command — Pydantic model (`extra="forbid"`, version const) emitting the checked-in JSON Schema |
| 3 | Boundary invariants | boundary | same command — digest, byte hygiene, size, single-object round-trip |
| 4 | Content/ingestion validation | semantic | same command — `parse_markdown_to_manifest(..., figure_policy="strict")` + front-matter allowlist |
| 5 | Renderer preflight (content entering a build) | compile | `python .cache/showcase/build_reader.py` (exit 0, byte-identity) and the CI gate `python -m pytest -q` (`.github/workflows/ci.yml`). Optional external: `typst-lens check --strict`. **`typst compile --strict` does not exist and MUST NOT be cited** (ADR-0002 §2 row 9). |

- **R-V1.** Stages 1–4 run in one invocation; stage 1–2 failure short-circuits (payload unusable);
  stage 3 failure still runs stage 4 so the report is complete, but the verdict stays `reject`.
- **R-V2.** Exit codes: `0` accept, `1` reject, `2` quarantine (review_flags non-empty, no errors),
  `3` validator internal error (fail closed — never 0).
- **R-V3.** The validator MUST emit a result envelope: `{contract: "cwc-result", contract_version,
  verdict, content_id?, errors: [{code, stage, path?, message, line?, column?}], repairs: [...],
  content_sha256?, body_blocks?, review_flags?, errors_truncated?}` — errors ordered by
  `(stage, code, path)` for determinism; `review_flags` is echoed (sorted, deduplicated) on
  quarantine so the reviewer sees why review was requested; `errors_truncated: true` appears when
  more than 100 errors existed (the first 100 after sorting are emitted — never a silent cut).
- **R-V4.** Acceptance for repository CI: `python -m pytest -q` must pass, which includes
  `tests/test_content_wrapping.py` (positive examples, negative controls, schema-drift check).

## 8. Failure taxonomy and repair

- **R-F1.** Codes, stages, and verdicts:

  | Prefix | Stage | Examples | Verdict |
  | --- | --- | --- | --- |
  | `CW-SCH-*` | schema | `CW-SCH-001` not-a-single-object after repair · `CW-SCH-002` field/type/enum/extra-key violation · `CW-SCH-003` unsupported `contract_version` · `CW-SCH-004` duplicate key or `NaN`/`Infinity` | reject |
  | `CW-BND-*` | boundary | `CW-BND-001` digest mismatch · `CW-BND-002` content outside envelope / fenced-or-prose-wrapped payload · `CW-BND-003` byte-hygiene (BOM/CR/C0) · `CW-BND-004` size > 128 KiB · `CW-BND-005` encoding failure (lone surrogate / non-UTF-8) · `CW-BND-006` content not Unicode NFC | reject |
  | `CW-CTT-*` | content | `CW-CTT-001` ingestion lint (HTML / `:::` / line-col from `IngestionContractError`) · `CW-CTT-002` figure/spec error · `CW-CTT-003` unparseable content structure (invalid YAML front matter, YAML aliases, structural recursion) · `CW-CTT-004` zero IR blocks · `CW-CTT-005` front-matter key not allowlisted | reject |
  | `CW-RND-*` | render (stage 5; **reserved** — never emitted by this validator; build gates report their own findings, which map here) | `CW-RND-001` Typst compile warning/error · `CW-RND-002` figure audit error · `CW-RND-003` visual defects remain | reject (build) |
  | flags | quarantine | `review_flags` non-empty with zero errors | quarantine |

- **R-F2.** Deterministic repairs are **framing-only** and MUST be applied in order, each recorded in
  `repairs`: (1) `bom_stripped` — remove one leading U+FEFF of the payload; (2) `whitespace_trimmed` —
  trim leading/trailing whitespace. **No other repair exists.** `content` is never auto-edited (the
  digest pins it). Fenced or prose-wrapped JSON MUST NOT be silently unwrapped — strict stance per
  ADR-0002 §5 (boundary stays hard).
- **R-F3.** Fallback behavior: `reject` → the pipeline MUST NOT ingest; the author receives the result
  envelope and MAY resubmit once corrected (no automatic retry loop is defined by this contract).
  `quarantine` → the pipeline MUST route to human review and MUST NOT auto-publish. `accept` →
  proceed to build gates (stage 5). **Silent degradation MUST NOT occur at any stage.**
- **R-F4.** Error messages MUST be deterministic (same input → same output) and MUST NOT echo raw
  content beyond a 60-character snippet of the offending construct.

## 9. Versioning and compatibility

- **R-X-V1.** `contract_version` uses semver. This validator supports exactly `{"1.0.0"}`; any other
  value (`"1.1.0"`, `"2.0.0"`, absent) → `CW-SCH-003`, reject (fail closed; toolkit-data-contracts
  precedent). Additive evolution ships as a new MINOR with the validator update in the same release;
  MAJOR bumps are breaking and require an ADR + migration note.
- **R-X-V2.** The JSON Schema file is **generated from the Pydantic model** and checked in;
  `tests/test_content_wrapping.py` fails if the file drifts from `dump-schema` output. Stale wrapper
  rules are grepped out in verification (§11).
- **R-X-V3.** Deprecation: no clause is deprecated at 1.0.0. Future deprecations MUST be listed in
  this file with a removal MAJOR version and must keep accepting old payloads for at least one MINOR
  release after announcement.
- **R-X-V4.** Downstream compatibility: `content` extracted by this validator MUST produce an
  identical `DocumentManifest` whether parsed through the envelope path or directly (tested). The
  IR `schema_version` remains `1.0.0` (ADR-0001); this contract does not change it.

## 10. Security and provenance

- **R-P1.** `provenance` (author, model, tz-aware timestamp) is REQUIRED; `content_sha256` is REQUIRED
  and re-verified — provenance and content hash are recorded in the result envelope on accept.
- **R-P2.** Hidden instructions are rejected structurally: front-matter allowlist (R-B3), envelope
  `extra=forbid`, no metadata beyond §2.
- **R-P3.** PII: no automated PII detector is claimed (NC-4); the enforceable path is R-G10
  (`possible_pii` → quarantine) plus human review of raw bodies.
- **R-P4.** Prompt injection: structural vectors machine-rejected (R-B3, R-B1 HTML ban, R-B7 literal
  Typst spans); prose-level detection is a non-claim (NC-3). Content executes nothing (R-G12).

## 11. Conformance and tests

- **R-T1.** Every MUST/MUST NOT rule in §2–§4, §8–§10 has ≥1 negative control and ≥1 positive control
  in `tests/test_content_wrapping.py`; boundary fixtures per R-X3 are mandatory.
- **R-T2.** Positive examples in the authoring kit MUST be executed by the test suite (no stale
  examples); failure examples MUST fail with their stated codes.
- **R-T3.** Acceptance commands (all MUST pass before "contract finalised" may be claimed):

  ```bash
  PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_content_wrapping.py -q   # conformance + traceability matrix
  PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_content_wrapping_fuzz.py -q  # fuzz + resource bounds
  PYTHONPATH=src:. .venv/bin/python -m pytest -q                                  # full suite
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate <f>  # CLI, exit 0/1/2/3
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping dump-schema   # schema sync
  python .cache/showcase/build_reader.py                                          # renderer, exit 0 + byte identity
  ```

  The traceability matrix `contracts/content-wrapping-1.0.0.traceability.csv` maps every numbered
  clause to its normative line and enforcing tests; `test_traceability_matrix_is_enforced` fails if
  the contract and matrix drift apart in either direction.

## 12. Migration and compatibility note

- **Existing internal corpus/fixtures:** unchanged and out of scope (R-S2). No envelope is required for
  files this repository authors itself; they continue to feed `parse_markdown_to_manifest` directly.
- **Existing downstream consumers:** none (greenfield). Consumers that later ingest envelopes MUST
  call the validator and branch on `verdict`; they MUST NOT parse envelopes ad hoc.
- **External LLM authors:** the only migration is adopting the authoring kit; there is no prior
  authoring interface to migrate from (ADR-0002 A-1).
- **Rollback:** delete `contracts/content-wrapping-1.0.0*`, `src/uape_layout/content_wrapping.py`,
  `tests/test_content_wrapping.py`; nothing else references them (grep-verified).

## 13. Open questions and non-claims

- **OQ-1:** FICS has no version marker in the provided text; if a versioned FICS later ships an
  envelope spec, reopen ADR-0002 (change trigger recorded there).
- **OQ-2:** Whether external authors will need `content_type` values beyond
  `chapter|section|appendix` (e.g. `figure_set`) — additive MINOR change when demanded.
- **OQ-3:** `datacontract-x` could not be located at search depth 1; not relied upon.
- **OQ-4:** Quarantine routing (who reviews, SLA) is an operational decision outside this contract.
- **NC-1:** No PDF/UA, EPUB, LMS, or ODCS-publishing certification.
- **NC-2:** No claim that JSON envelopes make authors *correct* — only that the boundary is
  unambiguous and testable (LatentMD measured the boundary axis, not content quality).
- **NC-3:** No prose-level prompt-injection detection.
- **NC-4:** No automated PII detection.
- **NC-5:** No provider-native structured-output enforcement is assumed or required; the validator is
  client-side and authoritative.
- **NC-6:** Stage-5 renderer preflight for arbitrary external content requires a configured build
  (fonts, figures); this contract names the commands but does not vendor a minimal Typst compile of
  arbitrary envelopes.
- **NC-7:** Resource bounds (depth 16, 100 errors, 400-char messages, wall-clock assertions) are
  tested engineering bounds with generous margins — they are not real-time SLAs or proof against
  all future complexity attacks; re-audit when the envelope grows.
