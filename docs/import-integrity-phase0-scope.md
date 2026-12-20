# Phase 0 — Scope confirmation (Front-End Operator Controls & Import Integrity)

Date: 2026-12-19 · Branch `arena/b2f3179e-uape` · Format: question | answer | evidence | impact

| question | answer | evidence (claim \| source \| verified) | impact |
|---|---|---|---|
| **Q2a: Does a front-end studio exist? If not, build one or backend-only?** | **No studio exists. Delivery is BACKEND-ONLY.** Building a web studio is OUT of scope (it appears in no deliverable). | No UI/web framework code or dependency anywhere: claim \| grep sweep for flask/fastapi/streamlit/gradio/textual/socketio/http.server/dashboard over `src/ tests/ docs/ contracts/ pyproject.toml README.md` \| verified (0 real hits). Single console script `uape-figure-harness` \| `pyproject.toml` + release-gate `entry-points` check \| verified. ADR-0001 states FICS cross-branch targets "EPUB, LMS, **Operator Review Hub**" **do not exist in this repository** \| `docs/ingestion-contract-decision.md` §1 \| verified. Mission deliverables list = report, 4 PRs, invariants, harness tests, migration, attribution surface, CI green, baseline — no studio item \| mission spec \| verified. | Operator controls (accept/reject/reorder/enable) ship as **CLI + persisted state + audit records**; the "link attribution surface" is **document-level output** (defined in PR-B, may render empty). PR-D "header/footer tabs" = **document furniture** (data-driven schema consumed at compile), not UI tabs. A web studio would be a separate scope change. |
| **Q2b: Single-import or multi-import today?** | **Single-import.** One source document (md/docx/csv/xlsx, or one CWC envelope body) → one `DocumentManifest` → one output document. | `DocumentManifest` has no `sources[]`; one `document_id`; `schema_version: Literal["1.0.0"]` \| `src/uape_layout/schema.py:118-126` \| verified. Parsers are 1:1: `parse_markdown_to_manifest`, `parse_docx_to_ir`, `parse_csv_to_ir`, `parse_xlsx_to_ir` each take ONE source \| `src/uape_layout/parsers/*.py` signatures \| verified. Batch = chapter partition of ONE manifest (`partition_manifest_into_chapters(manifest: DocumentManifest, ...)`) + merged layout state — parallelism, not assembly \| `batch_orchestrator.py:177` \| verified. CWC Envelope = one content unit (`content_id`, one `content` body) with its own `provenance` {author, model, created_at}; contract defines no multi-envelope assembly \| `src/uape_layout/content_wrapping.py:104-124`, `contracts/content-wrapping-1.0.0.md`, examples = single-envelope files \| verified. README "Multi-Source Ingestion" = format multiplicity (md/docx/csv/xlsx) \| `README.md` §2 \| verified. | **Provenance is ADDITIVE, not a schema change**: per-element `source_id` tagging + import-state sidecar; optional fields with safe defaults; existing manifests parse unchanged; `schema_version` stays `1.0.0` (additive-minor per CWC versioning clause, `contracts/content-wrapping-1.0.0.md:283`). The hard stop "multi-import schema change breaks single-import manifest" does not trigger. |

**STOP-GATE decision: PROCEED.** Neither answer is unknown; both are evidenced above. No hard stop applies.

## Naming surface located (PR-A foundation)

| claim | source | verified |
|---|---|---|
| Figure declared names enter via fence metadata `fig-id` (plus `caption`, `alt-text`) | `src/uape_layout/parsers/markdown_parser.py:436-438` (`_figure_metadata`, `metadata.get("fig-id")`) | OBSERVED |
| Block IDs are deterministic `f"{prefix}_{index:04d}_{sha256(seed)[:8]}"` (`_deterministic_id`) | `markdown_parser.py:44-46` | OBSERVED |
| `ImageNode.figure_id` carries the raw declared name (uniqueness NOT enforced today → collisions possible) | `markdown_parser.py:462` (`figure_id=external_id`), `schema.py:72` | OBSERVED |
| Deterministic stem IDs `stm_{n:04d}_{hash8}` keyed by code body | `markdown_parser.py:426-431` | OBSERVED |

## Invariant mapping (to be machine-checked in the release gate)

| invariant | statement | machine check (planned) |
|---|---|---|
| INV-006 | No silent deletion: every rename (collision suffix), duplicate, or removal has a recorded resolution | scan import state: every divergence source-name→canonical-name has a `ResolutionRecord`; no source figure absent from output without a `removal` record |
| INV-007 | Candidate state mandatory: no extracted link / merged duplicate / renamed figure / nav entry appears in a published surface without operator acceptance | published-surface entries all carry `accepted` records; `candidate` records never appear in published output |
| INV-008 | Extraction is parse-time sanitization only: scheme allowlist (http/https/mailto/tel), zero network calls | extraction output schemes ⊆ allowlist; test runs with network-guarded socket (AST denylist + runtime block) |
| INV-009 | Canonical-ID stability: same import → same canonical IDs → same anchors → same TOC | re-import determinism test: two runs → byte-identical canonical map + records (+ anchors after PR-C) |
| INV-010 | Operator finalization persists across re-imports; state machine transitions are valid (imported→candidate→accepted/rejected→published/archived); legacy state explicit, never auto-accepted | state round-trip across re-import; transition validator; migration fixtures carry explicit legacy status |
