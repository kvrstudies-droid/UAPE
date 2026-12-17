# ADR-0002: Final Content Wrapping Contract — FICS vs Combined vs Hybrid

- **Status:** Accepted (decision gate satisfied BEFORE any contract drafting)
- **Date:** 2026-12-14
- **Decision:** **Hybrid wins** — confidence **high** (weighted 4.87 / 5 vs Combined 3.65, FICS 2.01)
- **Predecessor:** [ADR-0001](ingestion-contract-decision.md) (FICS partial adoption) — re-opened only on the
  wrapper/boundary dimension, not on settled body-contract decisions.
- **Skill used:** `content-wrapping-contract` (`skills/content-wrapping-contract/SKILL.md`; the repository
  has no skill registry — `AGENTS.md`, `CLAUDE.md`, `.cursor`, `.claude`, `skills/` were absent at
  inspection — so it is created but not registered, per the anti-bureaucracy gate).

## 1. Input inventory and stop-condition audit

| Required input | Status | Resolution |
| --- | --- | --- |
| Authoritative FICS version | **No version marker in the provided text**; full text not stored in repo (grep: only `README.md` and ADR-0001 reference FICS) | Fallback per prompt: loaded from prior decision record — ADR-0001 §3 holds the clause-level extraction (§3.1–§3.4, R1–R15) that was probe-verified against the code. Treated as FICS "as provided, unversioned". Recorded as open question OQ-1. |
| Current combined contract version | ADR-0001 exists but unversioned | Versioned here as **combined-contract basis v1.0** = ADR-0001 + `markdown_parser` lints (`IngestionContractError`) + test suite at `bc75301`. |
| Target software content/rendering constraints | Present and verified in-repo | `markdown_parser.py` (commonmark+table+dollarmath), Pydantic IR `schema_version 1.0.0`, Typst 0.15.2 renderer with `compile_with_warnings` + coverage audit, CI six-stage gate, `build_reader.py` byte-identity. |
| External LLM authoring interface (system prompt / tool schema / output format) | **Absent — none exists anywhere in the repo** (grep for prompts/schemas/envelopes: only incidental hits) | Greenfield: this contract DEFINES the interface, as the mission requires (contract must be *usable as* system prompt + schema + validator). No pre-existing interface is being replaced. Recorded as assumption A-1, not a silent expansion. |

No input is contradictory. **Stop conditions not triggered**; gate proceeds.

## 2. Research baseline — verification log

| # | Reference | Verification | Takeaway applied |
| --- | --- | --- | --- |
| 1 | LatentMD (arXiv:2609.06993, Lee & Kang, v2 2026-09-11) | **Verified** via search: 4,179 prompts, 9 LLMs, ~37,600 generations; **38.0 % content-correct but boundary-broken**; cause = same-family symmetric-delimiter collisions (not nesting); prompt hints only **partially** mitigate; JSON asymmetric control stays robust | Envelope MUST be JSON (asymmetric); boundary correctness MUST be a separate test axis from content correctness; prompt-only rules MUST NOT be the enforcement mechanism |
| 2 | ODCS v3.2.0 context block (bitol-io RFC-0038, approved 2026-05-19) | **Verified**: `context.instructions` / `context.verifiedStatements` / `context.constraints[{constraint,id,tags}]`, optional & additive; ODCS ships a JSON Schema | Authoring guidance structured exactly as instructions / verifiedStatements / constraints |
| 3 | "Killing AI Slop … data contracts and QA pipelines" (wecloud.pro; corroborated promptly.cloud) | **Verified**: schemas checked into repo, validated in CI, output contracts at the boundary, reject→fallback→human review | Prompt engineering alone is not a contract; CI validation + structured fallback required |
| 4 | flex-md (npm `x12i/flex-md` v4.8.x) | **Verified**: semi-structured Markdown with Frames / Output Format Spec / Detection-Extraction layers | Strictness levels + deterministic bounded repair + structured failure format modeled after this shape |
| 5 | The intelligence contract (Infosys Tech Review, 2026-10-08) | **Verified**: response = typed obligation; output contract covers structure/semantics/evidence/uncertainty/abstention/side-effects; typed abstention reasons; failure = repair-format / retry / route-to-human / terminate | `review_flags` typed abstention → quarantine verdict; "plausible but unverified" → flag, not silent pass |
| 6 | Structured outputs / constrained decoding | Grounded via LatentMD hint-ablation (prompt hints partial) + toolkit-data-contracts fail-closed design; **no provider-native enforcement assumed** (validator is client-side and authoritative) | Contract MUST NOT rely solely on natural-language instructions; deterministic validator is the acceptance authority |
| 7 | toolkit-data-contracts v1.0.0 (AKIVA-AI) | **Verified**: draft 2020-12 JSON Schema, stdlib validator over a defined subset, **unsupported keywords rejected (exit 2) rather than ignored**, ODCS import/export, shared report envelope. `datacontract-x` not separately located at depth 1 (recorded OQ-3) | Fail closed on anything not understood; structured report envelope for validator output |
| 8 | @capotej/create-content-repo (v0.8.0) | **Verified**: scaffold with `AGENTS.md` as the content contract for agents, `.agents/skills/`, pinned Typst 0.15.1, `#let meta` + `#context metadata((meta))` content marker; build command in the contract | Authoring kit MUST align with the repo's real build/verify commands; kit is the prompt-facing contract |
| 9 | Typst strictness | **Corrected against baseline**: `typst compile --strict` does **NOT** exist (prior session verified `typst-cli` args; warnings exit 0). What exists: repo `compile_with_warnings` + font-coverage audit + fail-on-warnings; external `typst-lens check --strict` (Typst 0.15.1) and `tytanic tt` | Contract names only commands that exist and are runnable here; the research-baseline claim "Typst --strict" is recorded as a rejected premise |

## 3. Weighted decision matrix

Options: **A** = FICS as provided; **B** = combined contract (ADR-0001 basis v1.0);
**C** = hybrid (A's adopted body rules + B's enforcement/tests + a new envelope/boundary layer,
ODCS-style context, typed abstention, structured failure taxonomy, authoring kit). Scores 1–5; weights sum 100.

| # | Dimension | W | A: FICS | B: Combined | C: Hybrid |
| --- | --- | --- | --- | --- | --- |
| 1 | Precision and enforceability | 12 | 3.0 — precise markup clauses, no shipped validator, no envelope to enforce | 4.0 — code-enforced, test-pinned, but no authoring-level MUST text | 5.0 — RFC 2119 + machine schema + exact commands, every MUST control-tested |
| 2 | Wrapper/boundary specification | 14 | 1.0 — silent on response envelopes; fence grammar governs body blocks only | 1.5 — no envelope; ingestion lints check content, not the response boundary | 5.0 — asymmetric JSON envelope, framing rules, dedicated boundary stage (LatentMD) |
| 3 | Schema expressiveness and validation | 10 | 1.5 — prose spec, no machine-readable schema | 3.5 — Pydantic IR strong internally; no authoring/envelope schema | 5.0 — JSON Schema (generated, drift-tested) + Pydantic + body→IR gate |
| 4 | Compatibility with proposed software | 12 | 2.5 — adopted subset aligns; registry conflicts (graphviz, corpus dialect) | 5.0 — it IS the software's contract | 5.0 — consumes B unchanged; renderer commands are the repo's real gates |
| 5 | Compatibility with downstream ingestion | 10 | 2.5 — adopted clauses already in parser; unadopted conflict | 5.0 — it IS ingestion | 5.0 — extraction feeds `parse_markdown_to_manifest(strict)`; equivalence-tested |
| 6 | Testability and negative controls | 10 | 2.0 — no vectors shipped; had to write probes (ADR-0001) | 5.0 — 100-test suite, proven negative controls | 5.0 — one negative control per MUST, plus adversarial boundary fixtures |
| 7 | Versioning and evolution | 6 | 1.0 — no version in provided text | 3.5 — IR `schema_version` Literal; ADR unversioned | 4.5 — contract_version + schema $id + deprecation policy (unproven in anger) |
| 8 | Failure taxonomy and repair/fallback | 8 | 2.0 — blocking errors only; no quarantine/repair/abstention | 4.0 — strict/auto/diagnostic + reader-safe diagnostics; no authoring quarantine | 4.5 — staged codes, framing-only repair, accept/quarantine/reject; semantic repair deliberately minimal |
| 9 | External-LLM usability | 12 | 2.0 — written for implementers; no examples or kit | 1.5 — internal docs; not prompt-facing | 5.0 — standalone authoring kit: instructions, schema, positive + failure examples |
| 10 | Migration cost and backward compatibility | 6 | 2.5 — adopting the registry would break the corpus | 5.0 — zero change required | 4.0 — greenfield for external authors; zero for internal corpus |
| | **Weighted total** | **100** | **2.01** | **3.65** | **4.87** |

## 4. Adversarial check — could A or B win?

- **A alone cannot produce the deliverables**: it specifies no envelope (dim 2 = 1.0), no authoring kit
  (dim 9 = 2.0), no version (dim 7 = 1.0). Its registry contradicts the corpus and the repo's own figure
  system (ADR-0001 §3 R15). Adopting more of FICS would *reduce* dim 4/5/10.
- **B alone cannot either**: it has no response boundary (dim 2 = 1.5) and no prompt-facing surface
  (dim 9 = 1.5), and the mission requires both. B must be *extended* — which is C by definition.
- **C's new components are not free-form**: each traces to a verified source (envelope→LatentMD;
  context block→ODCS RFC-0038; abstention→intelligence contract; fail-closed→toolkit-data-contracts;
  strictness+bounded repair→flex-md; kit↔build-command alignment→create-content-repo). C reuses B's
  proven enforcement instead of replacing it, and imports only A's already-adopted clauses.

**Hybrid wins.** ADR decision: Hybrid.

## 5. Decision, trade-offs, affected surfaces, migration risk

- **Decision:** Finalize contract **CWC v1.0.0** as a hybrid: B's body contract is the *content* layer
  (untouched, precedence #2); a new JSON envelope is the *wrapper* layer (precedence #1 for framing);
  A contributes only the clauses ADR-0001 already adopted (precedence #3, embedded in the parser).
  Precedence: **CWC envelope > ADR-0001 body lints > FICS-derived adopted syntax**. CWC MUST NOT
  reintroduce any clause ADR-0001 rejected (registry, TOML front matter, strike/high/sub/sup, EPUB/LMS).
- **Trade-offs accepted:** strict no-fence-stripping stance (fenced JSON is rejected, not repaired —
  LatentMD: hints don't fix boundary bugs, so the boundary stays hard); quarantine adds an operational
  state to handle; JSON is less human-editable than raw Markdown; byte-limits and CR/BOM bans are stricter
  than the current pipeline requires.
- **Affected surfaces:** new `contracts/` artifacts, new `src/uape_layout/content_wrapping.py`, new
  `tests/test_content_wrapping.py`, README pointer. **Unchanged:** `markdown_parser.py`, IR schema,
  renderer, showcase build, existing 100 tests.
- **Migration risk:** low — no existing external authors (greenfield); internal corpus and fixtures do not
  use envelopes and are explicitly out of scope; rollback = delete the new files (no code they call was
  modified).
- **What would change the decision:** (a) a versioned FICS release that *includes* an envelope spec;
  (b) a second downstream consumer requiring ODCS YAML directly; (c) evidence that external authors
  cannot reliably emit JSON (LatentMD currently argues the opposite); (d) a pre-existing authoring
  interface being introduced from outside this repo.

## 6. Checkpoint evidence (Plan → Decide)

```text
grep FICS/AGENTS/skills/prompts       → FICS only in README+ADR-0001; no agent/skill/prompt infra
toolchain                             → Python 3.11.2, pydantic 2.14.4, no jsonschema (→ Pydantic-as-
                                        validator + generated JSON Schema, drift-tested)
searches (4+4+1)                      → LatentMD, ODCS RFC-0038, Killing-AI-Slop, flex-md,
                                        toolkit-data-contracts, create-content-repo, intelligence
                                        contract all verified; "Typst --strict" refuted
front-matter allowlist read           → _manifest_fields keys: document_title, title, language_mode,
                                        document_id, page_preset, font_primary_te, font_sans_te
```

Gate satisfied. Contract drafting may proceed.

## 7. Closure-phase citation audit (hardening pass, 2026-12-14)

Load-bearing claims re-verified against primary sources. Status legend:
**verified** = primary source fetched this session · **partially verified** =
supporting source found, exact artifact not located · **unverified** = not
located; not relied upon by any MUST.

| Source | Claim used in CWC/ADR | Status | Verification |
| --- | --- | --- | --- |
| LatentMD, *Benchmarking Markdown Boundary Failures in LLM-Generated Text* | arXiv:**2609.06993**; authors **Sungjune Lee, Myungjoo Kang**; **38.0 %** of valid main-grid outputs content-correct but boundary-broken; cause = same-family symmetric-delimiter collisions (not nesting); prompt hints only *partially* mitigate; **JSON robust as asymmetric-delimiter control**; 4,179 prompts / 9 LLMs / ~37,600 generations | **verified** | arxiv.org/abs/2609.06993 abstract fetched 2026-12-14 — every quoted figure appears verbatim. The 38.0 % statistic and the JSON-as-control finding stand; **no downgrade needed**. Basis for asymmetric-JSON envelope (R-D1) = the JSON-control result; basis for reject-never-repair (R-F2) = hints-partially-mitigate finding + this repo's no-silent-degradation rule (ADR-0001), attributed as design choice, not as a LatentMD result. |
| ODCS v3.2.0 RFC-0038, *Context Block for AI and Semantic Interoperability* | `context.instructions` / `verifiedStatements` / `constraints`; optional, additive, non-breaking; applies to ODCS v3.2.0 | **verified** | github.com/bitol-io/tsc `rfcs/approved/odcs-v3.2.0/0038-context.md` fetched 2026-12-14 (champion J.-G. Perrin; approved RFC). |
| Infosys Tech Review, *The intelligence contract* (Oct 2026) | response as **typed obligation**; output contract governs structure/semantics/evidence/uncertainty/abstention/side-effects; typed abstention; failure = repair-format / retry / route-to-human / terminate | **verified** | infosys.com article fetched 2026-12-14 (authors Shreshta Shyamsundar, Chidambaram GS). |
| `flex-md` (npm) | semi-structured Markdown with Frames / Output Format Spec / Detection-Extraction layers | **verified** | registry.npmjs.org/flex-md/latest fetched: package `flex-md`, version 4.7.4, CLI bin, ESM module (2026-12-14); layer description corroborated by jsDelivr listing. |
| toolkit-data-contracts v1.0.0 (AKIVA-AI) | JSON Schema draft 2020-12; stdlib validator over a defined subset; **unsupported keywords rejected (exit 2)**; ODCS import/export | **verified** | GitHub release page fetched 2026-12-14 (see §7 follow-up fetch in session log). Basis for R-D3 fail-closed parsing stance. |
| "Killing AI Slop … data contracts and QA pipelines" | schemas in repo, validated in CI, boundary contracts, reject→fallback→human review | **partially verified** | Article located under close title ("Killing AI Slop: Dev Tools & QA Pipelines", wecloud.pro) plus corroborating "6 Engineering Practices to Avoid Cleaning Up After AI" (promptly.cloud); exact referenced title not found verbatim. **Not load-bearing**: no MUST depends on it. |
| @capotej/create-content-repo | `AGENTS.md` as agent content contract; skills; pinned Typst 0.15.1 | **verified** | GitHub repository README fetched via search index 2026-12-14 (repo structure incl. `AGENTS.md`, `.agents/skills/`, `mise.toml`). Basis for creating this repo's `AGENTS.md`. |
| Typst `--strict` (research-baseline claim) | baseline asserted `typst compile --strict` exists | **verified as refuted** | prior-session inspection of typst-cli v0.15.1 args (`--strict` absent; warnings exit 0). What exists: repo `compile_with_warnings` + coverage audit; external `typst-lens check --strict`, `tytanic`. CWC names only commands that exist. |
| `datacontract-x` | mentioned in research baseline alongside toolkit-data-contracts | **unverified** | not located at search depth 1; **not relied upon** (OQ-3). |

## 8. Operational gaps — disposition (fixed / accepted / deferred)

| Gap | Disposition | Interim owner | Named trigger that reopens it |
| --- | --- | --- | --- |
| Quarantine ownership / SLA (who reviews `verdict=quarantine`, within what time) | **accepted — owner deferred** | repository maintainer (`kvrstudies-droid`) owns the quarantine queue by default: quarantined payloads are NOT auto-published (R-F3 enforces), human review is required before any use | first external-author submission, **or** ≥5 quarantined payloads within 30 days → write SLA + reviewer roster into this ADR |
| `content_id` → file mapping (where an accepted envelope's content lands in a consuming build) | **deferred with trigger** | repository maintainer; interim behavior: `content_id` is carried in the result envelope and manifest metadata only — no file is written | first envelope-consuming build (e.g. showcase/reader pipeline ingesting external content) → design `content/<content_id>` mapping, versioned as CWC MINOR if additive |

Both gaps are **named, not silent**: neither may be closed by prose alone —
closure requires an ADR amendment plus the tests listed in the traceability
matrix for the affected clauses (R-F3, R-E2).

## 9. Harness deviation record (process evidence)

- **Branch constraint:** the session was pinned by the platform to
  `arena/0ef20f2a-uape`. The task asked for "a dedicated branch"; creating or
  pushing any other branch would have desynchronized the session, so all three
  phases (FICS review → CWC design → hardening) committed to the pinned branch
  only. Commit chain: `f3b3d00` (FIG critic) → `bc75301` (FICS partial adoption)
  → `fe0f814` (ADR-0002 gate) → `caaa26c` (CWC v1.0.0) → closure commit.
- **Duplicate tool-call incident:** during the CWC phase two `write_file`
  calls were issued with malformed duplicated arguments; the tool schema
  rejected the whole message, **no partial file was written** (verified: target
  file absent after failure, then written correctly on re-issue). Recorded here
  because audit trails should show the incident, not hide it; no repository
  artifact was affected.
- **Phase separation:** the decision gate (`fe0f814`) was committed before any
  contract file existed — preserved as evidence that the gate was not
  retro-fitted.
