#!/usr/bin/env python3
"""build_from_import.py — ingest real content files from an import folder and
render a digital PDF/A-2u book through the full UAPE Stage 1-6 pipeline.

Supported drop-in formats (processed in sorted filename order for determinism):

  *.md                       Stage 1 Markdown ingestion (contract lints apply)
  *.docx                     Stage 1 OOXML ingestion (embedded images extracted)
  *.csv, *.xlsx              Stage 1 tabular ingestion
  *.json                     CWC v1.0.0 envelope (governed LLM content): must
                             pass `python -m uape_layout.content_wrapping
                             validate` (structure + content_sha256 verified by
                             the validator) before its `content` is parsed.

Usage:
  PYTHONPATH=src:. python scripts/build_from_import.py \
      --import-dir import --output-dir output --title "My Volume"

Outputs (under --output-dir, all gitignored):
  book.pdf        digital PDF/A-2u book (archival, Unicode-mapped text)
  qa_report.json  prepress QA gate report (fonts, colorspaces, verapdf status);
                  any figure that could not be rendered fails it (the PDF is
                  still written, with fallback text in the figure's place)

Exit codes: 0 success (QA passed) · 1 ingestion/CWC rejection · 2 QA failed ·
3 unexpected error (any uncaught exception during the build).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from uape_layout.pipeline import (
    CSV,
    DOCX,
    JSON_ENVELOPE,
    MD,
    XLSX,
    _diagnostic_file_names,
    _figure_issue,
    _ingest_cwc_envelope,
    collect_blocks,
    render_blocks_to_pdf,
)

__all__ = [
    "MD",
    "DOCX",
    "CSV",
    "XLSX",
    "JSON_ENVELOPE",
    "_ingest_cwc_envelope",
    "collect_blocks",
    "_diagnostic_file_names",
    "_figure_issue",
    "archive_ingested",
    "main",
]


def archive_ingested(ingested: list[Path], done: Path) -> None:
    """Archive without replacing an existing file, even under concurrent runs.

    The archive is inside the import directory, so linking stays on the same
    filesystem. If linking is unsupported, fail without removing the source.
    """
    done.mkdir(exist_ok=True)
    for path in ingested:
        destination = done / path.name
        os.link(path, destination, follow_symlinks=False)  # atomic, fails if present
        path.unlink()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--import-dir", type=Path, default=Path("import"))
    ap.add_argument("--output-dir", type=Path, default=Path("output"))
    ap.add_argument("--title", default="UAPE Import Build")
    ap.add_argument("--sandbox-mode", default="auto", choices=["strict_bwrap", "auto", "restricted_subprocess"],
                    help="'strict_bwrap' is the production default; 'auto' suits dev hosts without bwrap")
    ap.add_argument("--max-workers", type=int, default=4)
    ap.add_argument("--strict-qa", action="store_true",
                    help="fail QA when pdffonts/veraPDF are unavailable (production)")
    ap.add_argument("--archive", action="store_true",
                    help="move processed sources to <import-dir>/processed/ after success")
    args = ap.parse_args()

    out = args.output_dir
    typst_root = out / "typst_root"
    assets_dir = typst_root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    blocks, ingested, block_files = collect_blocks(args.import_dir, assets_dir, figure_policy="auto")
    qa_path = out / "qa_report.json"
    _, report = render_blocks_to_pdf(
        blocks,
        out / "book.pdf",
        title=args.title,
        figure_policy="auto",
        typst_root_dir=typst_root,
        cache_dir=Path(".cache/uape"),
        qa_report_path=qa_path,
        sandbox_mode=args.sandbox_mode,
        max_workers=args.max_workers,
        strict_qa=args.strict_qa,
        block_files=block_files,
    )

    if args.archive and report["passed"]:
        done = args.import_dir / "processed"
        archive_ingested(ingested, done)
        print(f"archived {len(ingested)} consumed sources -> {done}")

    return 0 if report["passed"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # exit-code contract: 3 = unexpected error
        print(f"unexpected error: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        sys.exit(3)
