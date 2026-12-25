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
import dataclasses
import hashlib
import json
import os
import sys
from pathlib import Path

from batch_orchestrator import build_archival_book, vendor_typst_packages
from qa_gate import run_prepress_qa_gate
from uape_layout.content_wrapping import validate_file
from uape_layout.parsers import (
    IngestionContractError,
    parse_csv_to_ir,
    parse_docx_to_ir,
    parse_markdown_to_ir,
    parse_xlsx_to_ir,
)
from uape_layout.rendering_harness import FigureSpecError
from uape_layout.schema import DocumentManifest

MD, DOCX, CSV, XLSX, JSON_ENVELOPE = ".md", ".docx", ".csv", ".xlsx", ".json"


def _ingest_cwc_envelope(path: Path):
    """Governed LLM content path: validate (structure + digest), then parse."""
    report, code = validate_file(path)
    verdict = report.get("verdict", "unknown")
    if code != 0:
        print(f"CWC report for {path.name}: {json.dumps(report, indent=2)}", file=sys.stderr)
        raise SystemExit(1)
    payload = json.loads(path.read_text(encoding="utf-8"))
    content = payload["content"]
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if digest != payload["content_sha256"]:  # belt-and-braces; validator already checks
        raise SystemExit(f"{path.name}: content_sha256 mismatch (envelope re-edited; re-sign)")
    print(f"  {path.name}: CWC verdict={verdict} content_id={payload['content_id']}")
    return parse_markdown_to_ir(content)


def collect_blocks(import_dir: Path, assets_dir: Path) -> tuple[list, list, dict]:
    blocks: list = []
    ingested: list = []
    # block id -> set of import-source filenames it came from; diagnostics are
    # matched by id so QA issues can name the file a figure came from.
    block_files: dict[str, set] = {}
    files = sorted(
        p for p in import_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in {MD, DOCX, CSV, XLSX, JSON_ENVELOPE}
        and p.name.lower() != "readme.md"
        and not p.name.startswith(".")
    )
    if not files:
        raise SystemExit(f"no ingestible files in {import_dir} (expected .md/.docx/.csv/.xlsx/.json)")
    for path in files:
        ext = path.suffix.lower()
        print(f"ingest {path.name}")
        try:
            if ext == MD:
                file_blocks = parse_markdown_to_ir(path.read_text(encoding="utf-8"))
            elif ext == DOCX:
                file_blocks = parse_docx_to_ir(path, assets_dir=assets_dir, rel_prefix="assets")
            elif ext == CSV:
                file_blocks = parse_csv_to_ir(path)
            elif ext == XLSX:
                file_blocks = parse_xlsx_to_ir(path)
            elif ext == JSON_ENVELOPE:
                file_blocks = _ingest_cwc_envelope(path)
        except (IngestionContractError, FigureSpecError, ValueError) as exc:
            # Designed rejection (ingestion contract), not an unexpected crash:
            # exit 1 with the file named, per the documented exit-code contract.
            raise SystemExit(f"{path.name}: ingestion rejected — {exc}")
        for block in file_blocks:
            block_files.setdefault(block.id, set()).add(path.name)
        blocks.extend(file_blocks)
        ingested.append(path)  # only files actually consumed (hot-folder race safety)
    return blocks, ingested, block_files


def _diagnostic_file_names(d, block_files: dict) -> list[str]:
    """Best-effort association of a diagnostic to its import source file."""
    for key in (d.id, d.source_id, d.figure_id):
        if key is None:
            continue
        names = block_files.get(key)
        # Stage 3/stemming diagnostics carry the figure's id, not the block id
        # (diag_<figure_id>); accept the wrapped id when its core is mapped.
        if not names and isinstance(key, str) and key.startswith("diag_"):
            names = block_files.get(key[len("diag_"):])
        if names:
            return sorted(names)
    return []


def _figure_issue(d, file_names: list[str]) -> str:
    figure = d.figure_id or d.source_id or d.id
    if file_names:
        return f"figure not rendered: {', '.join(file_names)} :: figure {figure}: {d.summary} {d.stderr_excerpt}"
    return f"figure not rendered: figure {figure}: {d.summary} {d.stderr_excerpt}"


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

    blocks, ingested, block_files = collect_blocks(args.import_dir, assets_dir)
    manifest = DocumentManifest(doc_title=args.title, blocks=blocks)
    print(f"manifest: title={manifest.doc_title!r} blocks={len(manifest.blocks)}")

    vendored_dir = out / "vendored_packages"
    vendored = vendor_typst_packages(vendored_dir)
    pkg_dir = vendored_dir if vendored else None

    result = build_archival_book(
        manifest=manifest,
        typst_root_dir=typst_root,
        cache_dir=Path(".cache/uape"),
        output_pdf_path=out / "book.pdf",
        package_path=pkg_dir,
        sandbox_mode=args.sandbox_mode,
        max_workers=args.max_workers,
        max_outer_passes=4,
        archival_pdfa=True,
    )
    pdf = result.output_pdf_path
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    print(f"built {pdf} sha256={digest} chapters={len(result.chapter_summaries)}")

    report = run_prepress_qa_gate(pdf, strict_external_tools=args.strict_qa)
    # A figure replaced by fallback text must not count as a clean build, even
    # when no notice is printed for the reader.
    degraded = [d for d in result.diagnostics if d.severity == "error"]
    if degraded:
        report = dataclasses.replace(report, passed=False, issues=[
            *report.issues,
            *(_figure_issue(d, _diagnostic_file_names(d, block_files)) for d in degraded),
        ])
    qa_path = out / "qa_report.json"
    qa_path.write_text(json.dumps(dataclasses.asdict(report), indent=2, default=str), encoding="utf-8")
    print(f"QA passed={report.passed} pages={report.page_count} "
          f"verapdf={report.verapdf_status} fonts_embedded={report.fonts_all_embedded} -> {qa_path}")
    for issue in report.issues:
        print(f"  QA issue: {issue}")

    if args.archive and report.passed:
        done = args.import_dir / "processed"
        archive_ingested(ingested, done)
        print(f"archived {len(ingested)} consumed sources -> {done}")

    return 0 if report.passed else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # exit-code contract: 3 = unexpected error
        print(f"unexpected error: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        sys.exit(3)
