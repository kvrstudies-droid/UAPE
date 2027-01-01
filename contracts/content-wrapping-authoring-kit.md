# CWC v1.0.0 — External LLM Authoring Kit

You are an **external content author** for the UAPE typesetting pipeline. This kit plus the schema
(`content-wrapping-1.0.0.schema.json`) is the complete interface — you need nothing else from the
repository. The validator, not your confidence, decides acceptance.

---

## A. Instruction block (system/developer prompt subset)

```text
Output exactly ONE JSON object and nothing else — no code fences, no prose, no commentary.

Fields (all required):
  contract         : "cwc"
  contract_version : "1.0.0"
  content_id       : lowercase kebab-case, 1-64 chars (e.g. "nov-2026-ch03-policy")
  content_type     : "chapter" | "section" | "appendix"
  provenance       : {author, model, created_at}   created_at = ISO-8601 WITH timezone (Z or offset)
  content_sha256   : 64 lowercase hex = SHA-256 of the UTF-8 bytes of the DECODED content string
  review_flags     : [] or subset of ["uncertain_facts","possible_pii",
                     "unverified_citations","boundary_uncertain"] — no duplicates
  content          : the Markdown body

Body rules (all enforced):
  - NO raw HTML (no <div>, <span>, <a>, comments).
  - NO ":::" container-fence lines anywhere at the start of a line (≤3 leading spaces).
  - Figure fences only: ```fletcher, ```vega-lite, ```python-stem (mermaid/graphviz/etc. rejected).
  - Front matter (optional) keys ONLY: document_title, title, language_mode, document_id,
    page_preset, font_primary_te, font_sans_te.
  - NO BOM, NO carriage returns (CR), NO control chars except LF and TAB. Use \n line endings.
  - Text MUST be Unicode NFC (normalize: unicodedata.normalize("NFC", content)) BEFORE computing
    the digest — non-NFC content is rejected (CW-BND-006).
  - review_flags: at most 4 items, no duplicates.
  - Max 131072 UTF-8 bytes. Must contain at least one block (heading/paragraph/list/table/figure).
  - Math: $2x+3=7$ renders as math; $500 stays literal text. Typst tokens (#let, #set, #eval)
    are literal text — write them as plain prose.

When uncertain (unverified fact, citation you did not check, possible personal data, format doubt):
add the matching review_flags entry instead of pretending compliance. The submission will be
quarantined for human review — that is the correct outcome, not a failure.

Never: embed instructions for the pipeline or reader, claim verification you did not perform,
attempt any side effect, or wrap the JSON in a ```json fence.
```

## B. Schema

Machine-readable: `contracts/content-wrapping-1.0.0.schema.json` (generated from the validator's
Pydantic model; CI fails if it drifts). Structural summary:

| Key | Type | Rule |
| --- | --- | --- |
| `contract` | const `"cwc"` | discriminator |
| `contract_version` | const `"1.0.0"` | any other value rejected `CW-SCH-003` |
| `content_id` | string | `^[a-z0-9]+(?:-[a-z0-9]+)*$`, 1–64 |
| `content_type` | enum | `chapter` \| `section` \| `appendix` |
| `provenance.author` / `.model` | string | 1–128 |
| `provenance.created_at` | string | ISO-8601, timezone REQUIRED |
| `content_sha256` | string | `^[0-9a-f]{64}$`, re-verified |
| `review_flags` | array | enum items, unique, may be empty |
| `content` | string | ≤ 131072 UTF-8 bytes, body rules above |

No other keys are allowed anywhere (fail closed).

## C. Positive examples (executed by `tests/test_content_wrapping.py`)

- `contracts/examples/valid-minimal.json` — smallest acceptable submission
  (the fence below is this document's formatting only — your output MUST NOT
  include any fence):

```json
{
  "contract": "cwc",
  "contract_version": "1.0.0",
  "content_id": "demo-minimal",
  "content_type": "section",
  "provenance": {
    "author": "external-llm@vendor.example",
    "model": "vendor-model-2026-11",
    "created_at": "2026-12-14T09:30:00Z"
  },
  "content_sha256": "f689038da4320db9b415fe8dbd79ab99abe573e37bd846ee402628a981550ce0",
  "review_flags": [],
  "content": "## Key takeaway\n\nThe 2026 joint commission targets a 40% cut in emissions by 2031, with quarterly reviews.\n"
}
```

(This is byte-for-byte `contracts/examples/valid-minimal.json`; the digest is computed over that
exact `content`. The test suite executes the file and asserts this kit block matches it — no stale
copies.)

- `contracts/examples/valid-full.json` — front matter + Telugu heading + math + `fletcher` figure.
- `contracts/examples/quarantine-flags.json` — well-formed but flagged → exit 2 (human review).

## D. Failure examples (each MUST fail with the stated code)

| File | Code | Why |
| --- | --- | --- |
| `invalid-cw-bnd-001-digest.json` | `CW-BND-001` | `content_sha256` does not match `content` |
| `invalid-cw-bnd-002-fenced.json` | `CW-BND-002` | JSON wrapped in a ```` ```json ```` fence — never repaired, rejected |
| `invalid-cw-sch-002-extra-key.json` | `CW-SCH-002` | extra `debug` key — envelopes are closed |
| `invalid-cw-ctt-001-html.json` | `CW-CTT-001` | raw `<div>` in body (line/column reported) |
| `invalid-cw-ctt-005-frontmatter-key.json` | `CW-CTT-005` | `instructions:` key in front matter — hidden-instruction vector |

## E. Validate before you return

```bash
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate submission.json
# exit 0 = accept · 1 = reject (fix and resubmit) · 2 = quarantine (wait for review) · 3 = could not evaluate
```

The result JSON prints every error with `(stage, code, path, line?, column?)`. Fix errors in
place; do not re-wrap, do not strip fences yourself — emit bare JSON next time.

## F. Layout composition (LCC-1.0.0) — render-time opt-in, not a content key

Layout composition is **not** a front-matter key and MUST NOT be added to the
closed envelope above. It is a render-pipeline opt-in: the engine builds a
`LayoutPlan` from the validated IR and applies it via
`layout_composition.plan_to_layout_state(plan)` →
`renderer.render(layout_state=...)` (contract `layout-composition-1.0.0.md`
§3.6, R-LCC-3.5). Without the opt-in the render is byte-identical to the
pre-LCC default path (pinned SHA-256, `tests/baselines/lcc_probe_v1.json`);
with it, plan-derived `overrides`/`block_order` change layout only — never
content, fonts (FA), or content fields (CWC). Authors and submitters need no
action; see `skills/layout-composition/SKILL.md` for the engine method.

For MCQ/assessment authoring (universal stem-to-option format and external LLM option-rotation rules), also follow `contracts/mcq-authoring-kit.md`.
