"""Shared UAPE import-to-PDF pipeline for scripts and the uape-render CLI."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from batch_orchestrator import BookBuildResult, build_archival_book, vendor_typst_packages
from qa_gate import run_prepress_qa_gate
from uape_layout.content_wrapping import validate_file, validate_text
from uape_layout.parsers import (
    IngestionContractError,
    parse_csv_to_ir,
    parse_docx_to_ir,
    parse_markdown_to_ir,
    parse_markdown_to_manifest,
    parse_xlsx_to_ir,
)
from uape_layout.rendering_harness import FigureLayoutError, FigurePolicy, FigureSpecError
from uape_layout.resources import default_data_dir
from uape_layout.schema import DocumentManifest

MD, DOCX, CSV, XLSX, JSON_ENVELOPE = ".md", ".docx", ".csv", ".xlsx", ".json"
SUPPORTED_EXTENSIONS = frozenset({MD, DOCX, CSV, XLSX, JSON_ENVELOPE})


def wrap_markdown_as_cwc_json(markdown_text: str, *, content_id: str = "stdin-stream") -> str:
    """Wrap plain Markdown text into a CWC v1.0.0 JSON envelope string."""
    envelope = {
        "contract": "cwc",
        "contract_version": "1.0.0",
        "content_id": content_id,
        "content_type": "section",
        "provenance": {
            "author": "uape-render",
            "model": "stdin-stream",
            "created_at": "1970-01-01T00:00:00Z",
        },
        "content_sha256": hashlib.sha256(markdown_text.encode("utf-8")).hexdigest(),
        "review_flags": [],
        "content": markdown_text,
    }
    return json.dumps(envelope, ensure_ascii=False)


def ingest_cwc_text(
    raw_json: str,
    *,
    source_name: str = "<stdin>",
    figure_policy: FigurePolicy = "strict",
) -> DocumentManifest:
    """Validate a CWC v1.0.0 JSON envelope string and parse it to DocumentManifest."""
    report, code = validate_text(raw_json)
    verdict = report.get("verdict", "unknown")
    if code != 0:
        print(f"CWC report for {source_name}: {json.dumps(report, indent=2)}", file=sys.stderr)
        raise SystemExit(code)
    payload = json.loads(raw_json.lstrip("\ufeff"))
    content = payload["content"]
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if digest != payload["content_sha256"]:
        raise SystemExit(f"{source_name}: content_sha256 mismatch (envelope re-edited; re-sign)")
    print(f"  {source_name}: CWC verdict={verdict} content_id={payload['content_id']}", file=sys.stderr)
    return parse_markdown_to_manifest(content, figure_policy=figure_policy)


def ingest_stdin_stream(
    raw_bytes: bytes,
    *,
    input_format: str = "auto",
    figure_policy: FigurePolicy = "strict",
) -> DocumentManifest:
    """Ingest stdin bytes (auto-detecting CWC JSON vs. plain Markdown) via CWC validation."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"<stdin>: invalid UTF-8 input — {exc}") from exc

    fmt = input_format
    if fmt == "auto":
        stripped = text.lstrip("\ufeff \t\r\n")
        fmt = "cwc" if stripped.startswith("{") else "md"

    if fmt == "md":
        if figure_policy != "strict":
            content_bytes = text.encode("utf-8")
            if len(content_bytes) > 131072:
                raise ValueError(f"content is {len(content_bytes)} bytes; max 131072")
            bad_chars = sorted(
                {
                    ch
                    for ch in text
                    if (ord(ch) <= 0x1F and ch not in "\n\t") or ord(ch) == 0xFEFF
                }
            )
            if bad_chars:
                raise ValueError(
                    "content contains forbidden control/BOM characters: "
                    + ", ".join(f"U+{ord(ch):04X}" for ch in bad_chars)
                )
            if not unicodedata.is_normalized("NFC", text):
                raise ValueError(
                    "content must be Unicode NFC (normalize with unicodedata.normalize('NFC', content))"
                )
            return parse_markdown_to_manifest(text, figure_policy=figure_policy)
        wrapped = wrap_markdown_as_cwc_json(text, content_id="stdin-stream")
        return ingest_cwc_text(wrapped, source_name="<stdin>", figure_policy=figure_policy)
    if fmt == "cwc":
        return ingest_cwc_text(text, source_name="<stdin>", figure_policy=figure_policy)
    raise ValueError(f"Unsupported stdin format {input_format!r}; expected 'auto', 'md', or 'cwc'.")


def _ingest_cwc_envelope(path: Path, *, figure_policy: FigurePolicy = "auto"):
    """Governed LLM content path: validate (structure + digest), then parse."""
    report, code = validate_file(path)
    verdict = report.get("verdict", "unknown")
    if code != 0:
        print(f"CWC report for {path.name}: {json.dumps(report, indent=2)}", file=sys.stderr)
        raise SystemExit(code if code in (1, 2, 3) else 1)
    payload = json.loads(path.read_text(encoding="utf-8"))
    content = payload["content"]
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if digest != payload["content_sha256"]:
        raise SystemExit(f"{path.name}: content_sha256 mismatch (envelope re-edited; re-sign)")
    print(f"  {path.name}: CWC verdict={verdict} content_id={payload['content_id']}")
    return parse_markdown_to_ir(content, figure_policy=figure_policy)


def collect_blocks_from_files(
    files: Sequence[Path],
    assets_dir: Path,
    *,
    figure_policy: FigurePolicy = "auto",
    ade_typed: bool = False,
) -> tuple[list, list, dict]:
    """Ingest an explicit sequence of supported files into IR blocks."""
    blocks: list = []
    ingested: list = []
    block_files: dict[str, set] = {}
    assets_dir.mkdir(parents=True, exist_ok=True)

    for path in files:
        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise SystemExit(f"{path.name}: unsupported extension {ext!r} (expected .md/.docx/.csv/.xlsx/.json)")
        print(f"ingest {path.name}")
        try:
            if ext == MD:
                file_blocks = parse_markdown_to_ir(
                    path.read_text(encoding="utf-8"),
                    figure_policy=figure_policy,
                    ade_typed=ade_typed,
                )
            elif ext == DOCX:
                file_blocks = parse_docx_to_ir(path, assets_dir=assets_dir, rel_prefix="assets")
            elif ext == CSV:
                file_blocks = parse_csv_to_ir(path)
            elif ext == XLSX:
                file_blocks = parse_xlsx_to_ir(path)
            elif ext == JSON_ENVELOPE:
                file_blocks = _ingest_cwc_envelope(path, figure_policy=figure_policy)
            else:
                raise SystemExit(f"{path.name}: unsupported extension {ext!r}")
        except (IngestionContractError, FigureSpecError, FigureLayoutError, ValueError) as exc:
            raise SystemExit(f"{path.name}: ingestion rejected — {exc}") from exc

        for block in file_blocks:
            block_files.setdefault(block.id, set()).add(path.name)
        blocks.extend(file_blocks)
        ingested.append(path)
    return blocks, ingested, block_files


def collect_blocks(
    import_dir: Path,
    assets_dir: Path,
    *,
    figure_policy: FigurePolicy = "auto",
    ade_typed: bool = False,
) -> tuple[list, list, dict]:
    """Scan `import_dir` in sorted filename order and ingest all supported files."""
    files = sorted(
        p
        for p in import_dir.iterdir()
        if p.is_file()
        and p.suffix.lower() in SUPPORTED_EXTENSIONS
        and p.name.lower() != "readme.md"
        and not p.name.startswith(".")
    )
    if not files:
        raise SystemExit(f"no ingestible files in {import_dir} (expected .md/.docx/.csv/.xlsx/.json)")
    return collect_blocks_from_files(files, assets_dir, figure_policy=figure_policy, ade_typed=ade_typed)


def _diagnostic_file_names(d, block_files: dict) -> list[str]:
    """Best-effort association of a diagnostic to its import source file."""
    for key in (d.id, d.source_id, d.figure_id):
        if key is None:
            continue
        names = block_files.get(key)
        if not names and isinstance(key, str) and key.startswith("diag_"):
            names = block_files.get(key[len("diag_") :])
        if names:
            return sorted(names)
    return []


def _figure_issue(d, file_names: list[str]) -> str:
    figure = d.figure_id or d.source_id or d.id
    if file_names:
        return f"figure not rendered: {', '.join(file_names)} :: figure {figure}: {d.summary} {d.stderr_excerpt}"
    return f"figure not rendered: figure {figure}: {d.summary} {d.stderr_excerpt}"


def render_blocks_to_pdf(
    blocks: list,
    output_pdf_path: Path,
    *,
    title: str,
    page_preset: Optional[str] = None,
    figure_policy: str = "strict",
    typst_root_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    qa_report_path: Optional[Path] = None,
    sandbox_mode: str = "auto",
    max_workers: int = 4,
    strict_qa: bool = False,
    block_files: Optional[dict] = None,
    extra_manifest_fields: Optional[Dict[str, Any]] = None,
    ade: bool = False,
    media_target: Optional[str] = None,
    typography_profile: Optional[str] = None,
    normalize_whitespace: bool = False,
    mcq_mode: Optional[str] = None,
    mcq_numbering: str = "auto",
    header_footer: Optional[Any] = None,
) -> tuple[BookBuildResult, dict]:
    """Build an archival PDF from IR blocks and run the prepress QA gate."""
    out_pdf = Path(output_pdf_path).resolve()
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    root_dir = Path(typst_root_dir).resolve() if typst_root_dir is not None else (out_pdf.parent / "typst_root").resolve()
    root_dir.mkdir(parents=True, exist_ok=True)
    c_dir = Path(cache_dir).resolve() if cache_dir is not None else (default_data_dir() / ".cache" / "uape").resolve()
    c_dir.mkdir(parents=True, exist_ok=True)

    effective_blocks = list(blocks)
    do_continuous = mcq_numbering == "continuous"
    if mcq_numbering == "auto":
        q_nums = [
            str(getattr(blk, "question_number", "")).strip().upper()
            for blk in effective_blocks
            if getattr(blk, "type", None) == "mcq"
        ]
        if len(q_nums) != len(set(q_nums)):
            do_continuous = True
    if do_continuous:
        q_counter = 0
        renumbered = []
        for blk in effective_blocks:
            if getattr(blk, "type", None) == "mcq":
                q_counter += 1
                renumbered.append(blk.model_copy(update={"question_number": f"Q{q_counter}"}))
            else:
                renumbered.append(blk)
        effective_blocks = renumbered
    if normalize_whitespace:
        from uape_layout.whitespace import normalize_ir_whitespace

        effective_blocks = normalize_ir_whitespace(effective_blocks)

    manifest_kwargs: Dict[str, Any] = dict(extra_manifest_fields or {})
    manifest_kwargs["doc_title"] = title
    manifest_kwargs["blocks"] = effective_blocks
    if page_preset is not None:
        manifest_kwargs["page_preset"] = page_preset

    manifest = DocumentManifest(**manifest_kwargs)
    print(f"manifest: title={manifest.doc_title!r} blocks={len(manifest.blocks)}")

    ade_layout_state: Optional[Dict[str, Any]] = None
    effective_palette: Optional[Dict[str, str]] = None
    if ade:
        from uape_layout.design_engine_tokens import (
            DEFAULT_DARK_VIBRANT_PALETTE,
            DEFAULT_LIGHT_PALETTE,
            build_design_plan,
            design_plan_to_layout_state,
        )

        effective_media = media_target or ("digital" if manifest.page_preset == "mobile" else "print")
        effective_palette = (
            dict(DEFAULT_DARK_VIBRANT_PALETTE)
            if effective_media == "digital"
            else dict(DEFAULT_LIGHT_PALETTE)
        )
        ade_plan = build_design_plan(
            manifest.blocks,
            page_preset=manifest.page_preset,
            media_target=effective_media,
            lang=manifest.default_lang,
            palette=effective_palette,
        )
        ade_layout_state = design_plan_to_layout_state(ade_plan)

    vendored_dir = root_dir.parent / "vendored_packages"
    vendored = vendor_typst_packages(vendored_dir)
    pkg_dir = vendored_dir if vendored else None

    result = build_archival_book(
        manifest=manifest,
        typst_root_dir=root_dir,
        cache_dir=c_dir,
        output_pdf_path=out_pdf,
        package_path=pkg_dir,
        sandbox_mode=sandbox_mode,
        max_workers=max_workers,
        max_outer_passes=4,
        archival_pdfa=True,
        figure_policy=figure_policy,  # type: ignore[arg-type]
        layout_state=ade_layout_state,
        color_tokens=effective_palette,
        typography_profile=typography_profile,
        mcq_mode=mcq_mode,
        header_footer=header_footer,
    )
    pdf = result.output_pdf_path
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    print(f"built {pdf} sha256={digest} chapters={len(result.chapter_summaries)}")

    report = run_prepress_qa_gate(pdf, strict_external_tools=strict_qa)
    degraded = [d for d in result.diagnostics if d.severity == "error"]
    if degraded:
        file_map = block_files or {}
        report = dataclasses.replace(
            report,
            passed=False,
            issues=[
                *report.issues,
                *(_figure_issue(d, _diagnostic_file_names(d, file_map)) for d in degraded),
            ],
        )

    report_dict = dataclasses.asdict(report)
    if qa_report_path is not None:
        qa_path = Path(qa_report_path).resolve()
        qa_path.parent.mkdir(parents=True, exist_ok=True)
        qa_path.write_text(json.dumps(report_dict, indent=2, default=str), encoding="utf-8")
        print(
            f"QA passed={report.passed} pages={report.page_count} "
            f"verapdf={report.verapdf_status} fonts_embedded={report.fonts_all_embedded} -> {qa_path}"
        )
    else:
        print(
            f"QA passed={report.passed} pages={report.page_count} "
            f"verapdf={report.verapdf_status} fonts_embedded={report.fonts_all_embedded}"
        )
    for issue in report.issues:
        print(f"  QA issue: {issue}")

    return result, report_dict
