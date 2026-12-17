# AGENTS.md — repository instructions for agents

This file is the content/working contract for AI agents in this repository
(the repo had none before CWC; see ADR-0002). Humans: see `README.md`.

## Authority order (when documents disagree)

1. **CWC v1.0.0** — `contracts/content-wrapping-1.0.0.md` (external LLM content envelopes)
2. **ADR-0001** — `docs/ingestion-contract-decision.md` (markdown ingestion lints; FICS partial adoption)
3. **ADR-0002** — `docs/adr-0002-content-wrapping-contract.md` (decision gate, citation audit, open questions)
4. FICS-derived syntax rules (already compiled into `src/uape_layout/parsers/markdown_parser.py`)

## If you are authoring content for this pipeline

- Read **`contracts/content-wrapping-authoring-kit.md`** first — it is the complete
  external-author interface (instruction block, field table, executed examples,
  failure examples). You do not need the rest of this repository.
- Deliver **exactly one bare JSON object** (no fences, no prose around it).
- Validate before returning:

  ```bash
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate submission.json
  # exit 0 accept · 1 reject (fix) · 2 quarantine (wait for review) · 3 could-not-evaluate
  ```

- Machine schema: `contracts/content-wrapping-1.0.0.schema.json`
  (generated — never hand-edit; regenerate with `dump-schema`).

## If you are changing the contract, validator, or tests

- Numbered clauses live in the contract; the machine-checkable mapping is
  `contracts/content-wrapping-1.0.0.traceability.csv`.
  After any contract edit or test rename, regenerate and re-verify:

  ```bash
  PATH="$PWD/.venv/bin:$PATH" .venv/bin/python contracts/generate_traceability.py
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest \
      tests/test_content_wrapping.py tests/test_content_wrapping_fuzz.py -q
  ```

- Acceptance gates (all MUST pass):

  ```bash
  PATH="$PWD/.venv/bin:$PATH" PKG_CONFIG_PATH="$PWD/.cache/rendering-deps/prefix/lib/pkgconfig" \
    LD_LIBRARY_PATH="$PWD/.cache/rendering-deps/prefix/lib" PYTHONPATH=src:. \
    .venv/bin/python -m pytest -q                     # full suite
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python .cache/showcase/build_reader.py  # renderer: exit 0 + byte-identical PDF
  ```

- Pre-push fast feedback: `pre-commit run --all-files`
  (config `.pre-commit-config.yaml`; CI enforces the same gates).
- Never claim "contract updated" without the pytest + schema-drift + CLI
  evidence above.

## Decisions already recorded (do not re-litigate without new evidence)

- **Skill registration:** `skills/content-wrapping-contract/SKILL.md` was created
  but deliberately **not registered** — this repository has no skill registry
  (`AGENTS.md`, `CLAUDE.md`, `.cursor/`, `skills/` did not exist before this
  work). Creating a registry for one skill would be untested infrastructure;
  the skill file is the reusable method and is referenced here instead.
  Revisit if a second repository-local skill appears.
- **Deferred operational gaps** (accepted-with-owner-deferred, triggers in
  ADR-0002): quarantine queue ownership/SLA; `content_id` → file mapping for
  envelope-consuming builds.
- **Environment-conditional skip:** `tests/test_stage2_stem.py` skips locally
  when `bwrap` is absent; CI provisions bubblewrap and runs it with
  `UAPE_REQUIRE_STRICT_TOOLS=1` (hard-fails if provisioning breaks).
