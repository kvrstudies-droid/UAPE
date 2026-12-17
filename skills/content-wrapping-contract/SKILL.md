---
name: content-wrapping-contract
description: Decide, design, and validate a content-wrapping contract between external LLM authors and an ingestion/rendering pipeline (envelope, boundary, body, failure taxonomy).
---

# Skill: content-wrapping-contract

Reusable method used to produce ADR-0002 + CWC v1.0.0 (UAPE). Use whenever an external LLM must
deliver content into a repo pipeline and the question "what contract wins?" must be answered with
evidence rather than taste.

## Inputs (all required; stop and name gaps if missing)

1. The candidate specs (e.g. FICS text + repo combined contract) **with versions**; if unversioned,
   record that and fall back to the last decision record's clause extraction.
2. Repo ingestion/rendering constraints with file:line evidence (parser config, schema version,
   renderer gates, CI commands).
3. The existing authoring interface (system prompt / tool schema / output format) — or an explicit
   greenfield statement that none exists.
4. Research baseline citations, each verified by search; refute claims you cannot verify (e.g.
   `typst compile --strict` does not exist).

## Decision matrix (weights sum 100; scores 1–5)

Dimensions: precision/enforceability (12) · wrapper/boundary spec (14) · schema expressiveness (10) ·
compat with proposed software (12) · compat with downstream ingestion (10) · testability/negative
controls (10) · versioning (6) · failure taxonomy/repair (8) · external-LLM usability (12) ·
migration/backward compat (6).

Adversarial check after scoring: can the runner-up actually produce every required deliverable?
If not, say why in one paragraph; if the hybrid wins, list every merged component and its source.

## Contract template (12 sections)

1 Scope & authority (precedence chain) · 2 Envelope (closed field table) · 3 Delimiter/nesting rules
(asymmetric wrapper; LatentMD rationale) · 4 Content body schema (delegate to repo parser + byte
hygiene + size + allowlists) · 5 Boundary correctness (separate axis, round-trip, digest) ·
6 Authoring guidance (ODCS instructions/verifiedStatements/constraints + typed abstention) ·
7 Validation pipeline (exact commands per stage; only commands that exist) · 8 Failure taxonomy
(stage-prefixed codes; framing-only repair; reject/quarantine/accept; no silent degradation) ·
9 Versioning (semver, fail-closed on unknown version, generated schema + drift test) ·
10 Security & provenance (tz-aware provenance, allowlisted metadata, non-claims for prose-level
detection) · 11 Conformance tests (positive + negative control per MUST; adversarial boundary
fixtures) · 12 Migration + open questions + non-claims.

## Validation commands

```bash
PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_content_wrapping.py -q   # conformance
PYTHONPATH=src:. .venv/bin/python -m pytest -q                                  # full suite
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate <f>  # 0/1/2/3
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping dump-schema   # schema sync
python .cache/showcase/build_reader.py                                          # renderer gate
grep -rn "```json\|strip_fence\|typst compile --strict" contracts/ src/uape_layout/content_wrapping.py  # stale-rule sweep
```

## Exit criteria

- Decision gate committed BEFORE any contract file exists (separate commit).
- Every MUST/MUST NOT has ≥1 failing negative control and ≥1 passing positive control.
- Schema file == generated schema (drift test green); kit examples executed by tests.
- Full suite green; renderer gate unchanged/byte-identical when no parser was touched.
- grep shows no stale wrapper rules or refuted premises.

## Non-claims

No prose-level prompt-injection detection · no automated PII detection · no provider-native
structured-output dependency · no PDF/UA/EPUB/LMS certification · JSON envelopes make the boundary
unambiguous, not the content correct · quarantine routing/SLA is operational, outside the contract.
