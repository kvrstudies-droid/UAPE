"""uape-render CLI: stdin->stdout PDF streaming and multi-format rendering."""
from __future__ import annotations

import argparse
import contextlib
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

from uape_layout.parsers.markdown_parser import IngestionContractError
from uape_layout.pipeline import (
    collect_blocks,
    collect_blocks_from_files,
    ingest_stdin_stream,
    render_blocks_to_pdf,
)
from uape_layout.rendering_harness import FigureLayoutError, FigureSpecError


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="uape-render",
        description="Render Markdown, CWC JSON, DOCX, CSV, or XLSX into an archival PDF.",
    )
    ap.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="Input file(s) (.md, .docx, .csv, .xlsx, .json) or '-' for stdin.",
    )
    ap.add_argument(
        "--import-dir",
        type=Path,
        default=None,
        help="Directory of supported files to ingest in sorted filename order.",
    )
    ap.add_argument(
        "--format",
        dest="input_format",
        choices=["auto", "md", "cwc"],
        default="auto",
        help="Input format when reading from stdin (default: auto).",
    )
    ap.add_argument(
        "-o",
        "--output",
        default="-",
        help="Output PDF path, or '-' to stream PDF bytes to stdout (default: '-').",
    )
    ap.add_argument(
        "--preset",
        choices=["a4", "a5", "a6", "letter", "legal", "mobile"],
        default=None,
        help="Page preset override (default: front-matter value or a4).",
    )
    ap.add_argument(
        "--typography",
        choices=["auto", "telugu_book", "english_default", "compact_mobile"],
        default=None,
        help="Opt-in typography profile preset (default: none / legacy).",
    )
    ap.add_argument(
        "--title",
        default=None,
        help="Document title override.",
    )
    ap.add_argument(
        "--figure-policy",
        choices=["auto", "strict", "diagnostic"],
        default="strict",
        help="Figure failure handling policy (default: strict).",
    )
    ap.add_argument(
        "--qa-report",
        type=Path,
        default=None,
        help="Optional path to write the prepress QA report JSON.",
    )
    ap.add_argument(
        "--sandbox-mode",
        choices=["strict_bwrap", "auto", "restricted_subprocess"],
        default="auto",
        help="STEM figure sandbox mode (default: auto).",
    )
    ap.add_argument(
        "--max-workers",
        type=int,
        default=4,
        help="Maximum parallel chapter workers (default: 4).",
    )
    ap.add_argument(
        "--strict-qa",
        action="store_true",
        help="Fail QA when external tools (veraPDF/pdffonts) are unavailable.",
    )
    ap.add_argument(
        "--ade",
        action="store_true",
        help="Enable Automatic Design Engine (ADE-1.0.0) typed blocks, gradients, and Color Engine palettes.",
    )
    ap.add_argument(
        "--normalize-whitespace",
        action="store_true",
        help="Opt-in unified whitespace normalization across Markdown/IR and PDF blocks.",
    )
    ap.add_argument(
        "--mcq-mode",
        choices=["keyed", "practice", "end_key", "article_key"],
        default="keyed",
        help="MCQ rendering mode: keyed (inline), practice (blank), end_key (after last question), or article_key (per-article).",
    )
    ap.add_argument(
        "--mcq-numbering",
        choices=["auto", "continuous", "preserve"],
        default="auto",
        help="Question numbering across imported files: auto (unify to Q1..QN when duplicates exist), continuous (always Q1..QN), or preserve.",
    )
    for _band in ("header", "footer"):
        for _pos in ("left", "middle", "right"):
            ap.add_argument(
                f"--{_band}-{_pos}",
                default=None,
                help=f"Optional {_band} {_pos} slot ('Label|https://...' or 'Label', max 28 chars).",
            )
    ap.add_argument(
        "--media-target",
        choices=["print", "digital"],
        default=None,
        help="ADE media target override (default: digital for mobile, print otherwise).",
    )
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = _build_parser()
    args = ap.parse_args(argv)

    if args.import_dir is not None and args.files:
        print("error: specify either positional files or --import-dir, not both.", file=sys.stderr)
        return 1

    stream_stdout = args.output == "-"
    stdin_mode = args.import_dir is None and (not args.files or args.files == [Path("-")])

    pdf_bytes: Optional[bytes] = None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            with tempfile.TemporaryDirectory(prefix="uape_render_") as tmp_str:
                tmp_dir = Path(tmp_str)
                typst_root = (
                    tmp_dir / "typst_root"
                    if stream_stdout
                    else Path(args.output).resolve().parent / "typst_root"
                )
                assets_dir = typst_root / "assets"
                assets_dir.mkdir(parents=True, exist_ok=True)
                out_pdf = (tmp_dir / "out.pdf") if stream_stdout else Path(args.output).resolve()

                block_files: dict = {}
                extra_fields: dict = {}
                inferred_title = "UAPE Document"

                if stdin_mode:
                    raw_bytes = sys.stdin.buffer.read()
                    try:
                        manifest = ingest_stdin_stream(
                            raw_bytes,
                            input_format=args.input_format,
                            figure_policy=args.figure_policy,
                        )
                    except (IngestionContractError, FigureSpecError, FigureLayoutError, ValueError) as exc:
                        print(f"<stdin>: ingestion rejected — {exc}", file=sys.stderr)
                        return 1
                    blocks = manifest.blocks
                    inferred_title = manifest.doc_title or inferred_title
                    extra_fields = {
                        "default_lang": manifest.default_lang,
                        "document_id": manifest.document_id,
                        "page_preset": manifest.page_preset,
                        "font_primary_te": manifest.font_primary_te,
                        "font_sans_te": manifest.font_sans_te,
                    }
                elif args.import_dir is not None:
                    blocks, _, block_files = collect_blocks(
                        args.import_dir,
                        assets_dir,
                        figure_policy=args.figure_policy,
                        ade_typed=args.ade,
                    )
                else:
                    blocks, _, block_files = collect_blocks_from_files(
                        args.files,
                        assets_dir,
                        figure_policy=args.figure_policy,
                        ade_typed=args.ade,
                    )

                title = args.title if args.title is not None else inferred_title
                hf_spec = None
                if any(
                    getattr(args, f"{b}_{p}", None)
                    for b in ("header", "footer")
                    for p in ("left", "middle", "right")
                ):
                    from uape_layout.header_footer_slots import (
                        HeaderFooterBand,
                        HeaderFooterSpec,
                        parse_slot_arg,
                    )

                    hf_spec = HeaderFooterSpec(
                        header=HeaderFooterBand(
                            left=parse_slot_arg(args.header_left),
                            middle=parse_slot_arg(args.header_middle),
                            right=parse_slot_arg(args.header_right),
                        ),
                        footer=HeaderFooterBand(
                            left=parse_slot_arg(args.footer_left),
                            middle=parse_slot_arg(args.footer_middle),
                            right=parse_slot_arg(args.footer_right),
                        ),
                    )

                result, report_dict = render_blocks_to_pdf(
                    blocks,
                    out_pdf,
                    title=title,
                    page_preset=args.preset,
                    figure_policy=args.figure_policy,
                    typst_root_dir=typst_root,
                    qa_report_path=args.qa_report,
                    sandbox_mode=args.sandbox_mode,
                    max_workers=args.max_workers,
                    strict_qa=args.strict_qa,
                    block_files=block_files,
                    extra_manifest_fields=extra_fields,
                    ade=args.ade,
                    media_target=args.media_target,
                    typography_profile=args.typography,
                    normalize_whitespace=args.normalize_whitespace,
                    mcq_mode=args.mcq_mode if args.mcq_mode != "keyed" else None,
                    mcq_numbering=args.mcq_numbering,
                    header_footer=hf_spec,
                )

                if not report_dict.get("passed", False):
                    if args.strict_qa or args.figure_policy == "strict":
                        return 2
                    print("QA degraded (PDF emitted under non-strict figure policy)", file=sys.stderr)

                if stream_stdout:
                    pdf_bytes = result.output_pdf_path.read_bytes()

        if stream_stdout and pdf_bytes is not None:
            sys.stdout.buffer.write(pdf_bytes)
            sys.stdout.buffer.flush()
        return 0
    except SystemExit as exc:
        if isinstance(exc.code, int):
            return exc.code
        if exc.code:
            print(str(exc.code), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"unexpected error: {exc.__class__.__name__}: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
