# `import/` — content drop folder (hot folder)

Drop **real content files** here, then run the driver to render a digital
PDF/A-2u book. This is the standard ingestion point for the pipeline — the
publishing-industry "hot folder" pattern: files land in a watched inbox, a
downstream process picks them up, applies fixed rules, and files the output.

## Supported formats (processed in **sorted filename order**)

| Extension | Stage 1 parser | Notes |
| :--- | :--- | :--- |
| `.md` | `parse_markdown_to_ir` | CommonMark + `$...$`/`$$...$$` math · `~~~python-stem` figure fences · raw HTML and `:::` fences **fail fast** (ADR-0001) |
| `.docx` | `parse_docx_to_ir` | OOXML headings/lists/merged tables; embedded images extracted to `output/typst_root/assets/` |
| `.csv` | `parse_csv_to_ir` | Becomes a table node |
| `.xlsx` | `parse_xlsx_to_ir` | First sheet (or `sheet_name`) becomes a table node |
| `.json` | CWC v1.0.0 envelope | **Governed LLM content**: must pass `python -m uape_layout.content_wrapping validate` (structure + `content_sha256` are verified by the validator); the envelope's `content` is then parsed as Markdown |

## Build

```bash
PYTHONPATH=src:. .venv/bin/python scripts/build_from_import.py \
    --import-dir import --output-dir output --title "My Volume"
```

Outputs: `output/book.pdf` (digital PDF/A-2u) and `output/qa_report.json`
(prepress gate). Exit 0 = success, 1 = ingestion/CWC rejection, 2 = QA failed,
3 = unexpected error. Run twice with identical inputs → byte-identical PDF
(determinism is a gate, not a hope). Use `--archive` to move **the consumed
sources only** to `import/processed/` after a successful build (recommended
for unattended runs; files dropped mid-build simply stay for the next run,
and `processed/` is gitignored — a local backup, never tracked).

## Conventions

- **Prefix filenames** (`01-`, `02-`, …) — ordering is filename order, and the
  document's chapter boundaries are its level-1 (`#`) headings.
- Level-1 headings start chapters: each becomes an independently optimized
  chapter, reassembled with clean page breaks.
- Keep this folder to *inputs only*; all generated artifacts belong in
  `output/` (gitignored). Sources archived via `--archive` land in
  `import/processed/`.
- Optional auto-ingest (unattended hot folder): `watchmedo shell-command
  --patterns='*.md;*.docx;*.csv;*.xlsx;*.json' --command='python
  scripts/build_from_import.py --archive' .` (requires `pip install watchdog`;
  see BUILD.md §8B.5 for caveats — never point source and output at the same
  directory).
