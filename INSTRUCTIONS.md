# UAPE — Simple Operating Instructions

Verified working on 2026-12-18: **317 tests passed, 0 failed** (1 documented skip on
hosts without Bubblewrap), font-assurance gate PASS, CWC schema byte-identical,
all example envelopes accept. For full project detail see `README.md`; for agent
rules see `AGENTS.md`; for design decisions see `docs/adr-*.md`.

---

## 1. One-time setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

Native tools used by the strict gates (install with your OS package manager):

| Tool | Used by | If missing |
| :--- | :--- | :--- |
| `bubblewrap` + `prlimit` | Stage 2 real sandbox | sandbox falls back to `ulimit` subprocess (strict test skips locally; CI enforces it) |
| `pdffonts` (poppler) | Stage 6 QA font audit | QA gate reports `tool_unavailable`, PyMuPDF fallback |
| `veraPDF` + Java 21 | Stage 6 PDF/A-2u strict QA | QA gate reports `tool_unavailable` |
| Cairo dev headers (`libcairo2-dev` + `pkg-config`) | Stage 4B `vector_card.py` (pycairo) | `pip install pycairo` cannot build |
| Network to `packages.typst.org` **or** a pre-seeded Typst package cache | Stage 4A compiles (`mitex`, `meander`, `wrap-it`, `hy-dro-gen`, `sheetwise`) | Typst compile fails with "failed to download package" |

Offline/air-gapped builds: run `vendor_typst_packages(...)` once on a connected
host and ship the copied `@preview/` folder with the build, or pre-seed
`~/.cache/typst/packages/preview/<name>/<version>/`.

## 2. Verify everything (acceptance gates)

Run from the repository root. All must pass before claiming any change works:

```bash
# 1. Full test suite (all six stages)
PYTHONPATH=src:. .venv/bin/python -m pytest -q

# 2. Font assurance (FA-1.0.0) — must print "FA gate: PASS", exit 0
PYTHONPATH=src:. .venv/bin/python -m uape_layout.font_assurance check

# 3. Content wrapping schema drift check (must be byte-identical)
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping dump-schema > /tmp/cwc-schema.json
diff -u contracts/content-wrapping-1.0.0.schema.json /tmp/cwc-schema.json

# 4. Content example envelopes must all accept
for f in contracts/examples/valid-*.json; do
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate "$f"
done

# 5. Pre-commit fast feedback (same checks CI runs)
pre-commit run --all-files
```

CI (`Six-Stage Verification Gate`) runs the same gates on every push and adds
strict-tools mode (`UAPE_REQUIRE_STRICT_TOOLS=1`) with real Bubblewrap,
veraPDF 1.30.3 (checksum-pinned) and Poppler. **A green CI run is the
authoritative "everything is fine" signal.**

## 3. Everyday tasks

### Ingest real content and render a digital PDF (import folder)

Drop content files into `import/` (`.md`, `.docx`, `.csv`, `.xlsx`, or a CWC
`.json` envelope), then:

```bash
PYTHONPATH=src:. .venv/bin/python scripts/build_from_import.py \
    --import-dir import --output-dir output --title "My Volume"
# → output/book.pdf (digital PDF/A-2u) + output/qa_report.json
# exit 0 ok · 1 ingestion/CWC rejected · 2 QA failed
```

Files are processed in sorted filename order; `#` headings become chapters.
Run twice → byte-identical PDF. Details and the unattended hot-folder recipe:
`import/README.md` and BUILD.md §8B.

### Validate an LLM content envelope (CWC v1.0.0)

```bash
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate submission.json
# exit 0 accept · 1 reject (fix it) · 2 quarantine (wait for review) · 3 could-not-evaluate
```

Authoring guide: `contracts/content-wrapping-authoring-kit.md` — deliver exactly
one bare JSON object, no fences, no prose around it.

### Build a full multi-chapter book (PDF/A-2u)

```python
from batch_orchestrator import build_archival_book
result = build_archival_book(manifest, ...)   # Stages 1-6 end to end
```

Or start from Markdown with `uape_layout.parsers.parse_markdown_to_ir`, then
run the pipeline stages in order (Stage 1 IR → 2 STEM figures → 3 contours →
4 render → 5 convergence → 6 assembly + QA).

### Optimize one chapter (closed-loop)

```python
from convergence_engine import run_convergent_layout
result = run_convergent_layout(renderer, stage3_result, config, ...)
```

### Prepress / archival QA on a finished PDF

```python
from qa_gate import run_prepress_qa_gate
report = run_prepress_qa_gate("book.pdf", strict_external_tools=True)
```

### Render a single-page vector card (Stage 4B)

```python
from vector_card import HarfBuzzCairoCardRenderer
renderer.render_contoured_card(...)
```

### Figure incident harness

```bash
PYTHONPATH=src:. .venv/bin/python -m uape_layout.rendering_harness --help
```

## 4. Rules that keep the project healthy

1. **Never** claim "contract updated" without pytest + schema-drift + CLI evidence (AGENTS.md).
2. Fonts: only OFL-1.1 licensed fonts in `fonts/manifest.json`; run the font gate after any font change.
3. PDF claims: archival standard is PDF/A-2u only — verified with veraPDF evidence; PDF/UA and PDF/X are non-claims (see `docs/zero-budget-feature-matrix.md`).
4. Changing layout composition (LCC): read `contracts/layout-composition-1.0.0.md` + `docs/adr-0005-layout-composition.md` first; no plan without the schema.
5. Deferred features have named reopening triggers (feature matrix §4) — don't re-litigate dispositions without new evidence.
6. Working tree hygiene: generated PDFs/artifacts stay out of git (`.gitignore`); large evidence goes to `evidence/` per the existing layout.

## 5. Where things live

| Path | What |
| :--- | :--- |
| `contracts/` | Normative contracts: CWC, font assurance, layout composition, vision critic |
| `docs/` | ADRs 0001…0013 (ADR-0001 = `ingestion-contract-decision.md`; **no ADR-0009** — numbering gap, see `adr-0011`:7) |
| `docs/zero-budget-feature-matrix.md` | Feature scores, hard limits, deferred items |
| `src/uape_layout/` | Stages 1-3, font assurance, preflights, harness |
| root `*.py` | Stages 4-6 modules (renderer, critics, orchestrator, QA) |
| `master.typ` | Zero-injection Typst v0.15 master template |
| `fonts/` | Vendored OFL fonts + `manifest.json` provenance |
| `tests/` | 318 tests across all six stages + contract/fuzz/parity suites |
| `evidence/` | ADR evidence bundles |
| `showcase/` | Showcase manuscript + built PDF |
| `import/` | Content drop folder (hot folder) — real files in, PDF out |
| `scripts/build_from_import.py` | Import-folder driver: Stage 1–6 book build + QA gate |
