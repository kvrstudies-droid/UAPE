from pathlib import Path
from docx import Document
import openpyxl
import pymupdf

from batch_orchestrator import (
    build_archival_book,
    partition_manifest_into_chapters,
    vendor_typst_packages,
)
from docx_parser import parse_docx_to_ir
from markdown_parser import parse_markdown_to_ir
from qa_gate import run_prepress_qa_gate
from schema import DocumentManifest
from tabular_parser import parse_xlsx_to_ir


def test_chapter_partitioning_and_qa_missing_file(tmp_path: Path) -> None:
    md_text = "\n".join(
        [
            "# Chapter 1: Introduction",
            "",
            "Opening paragraph for the first chapter.",
            "",
            "## Section 1.1: Subsection",
            "",
            "Level-2 headings remain inside Chapter 1.",
            "",
            "# Chapter 2: Methods",
            "",
            "Level-1 heading starts Chapter 2.",
        ]
    )
    manifest = DocumentManifest(
        doc_title="Partition Check",
        blocks=parse_markdown_to_ir(md_text),
    )
    chapters = partition_manifest_into_chapters(manifest, split_heading_level=1)
    assert [cid for cid, _ in chapters] == ["ch_000", "ch_001"]
    assert len(chapters[0][1].blocks) == 4
    assert len(chapters[1][1].blocks) == 2

    missing_report = run_prepress_qa_gate(tmp_path / "does_not_exist.pdf")
    assert missing_report.passed is False
    assert missing_report.page_count == 0


def test_full_stage1_to_stage6_end_to_end_book_build(tmp_path: Path) -> None:
    root_dir = tmp_path / "typst_root"
    cache_dir = tmp_path / "cache"
    assets_dir = root_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # 1. Stage 1A: Multi-chapter Markdown with LaTeX math and contoured STEM plot
    # Uses CommonMark tilde fences (~~~) so embedded code fences remain unambiguous
    md_text = "\n".join(
        [
            "# Chapter 1: Harmonic Oscillators",
            "",
            "The damped harmonic oscillator obeys $m \\ddot{x} + c \\dot{x} + k x = 0$ "
            "with natural frequency $\\omega_0 = \\sqrt{k/m}$.",
            "",
            "~~~python-stem",
            "import numpy as np",
            "import matplotlib.pyplot as plt",
            "",
            "t = np.linspace(0, 8, 250)",
            "y = np.exp(-0.35 * t) * np.cos(2.5 * t)",
            "fig, ax = plt.subplots(figsize=(3.4, 2.2))",
            "ax.plot(t, y, color='#0072B2', linewidth=2.5, label='Underdamped')",
            "ax.set_title('Transient Response')",
            "ax.legend()",
            "~~~",
            "",
            "This narrative paragraph flows alongside the contoured STEM response curve "
            "while Typst applies optimal paragraph breaking and hyphenation across the column.",
            "",
            "# Chapter 2: Empirical Measurements & Tables",
            "",
            "Subsequent chapters are partitioned at Level-1 headings, optimized "
            "independently, and reassembled with deterministic page breaks.",
        ]
    )
    md_blocks = parse_markdown_to_ir(md_text)

    # 2. Stage 1B: Word (.docx) block ingestion
    docx_file = tmp_path / "notes.docx"
    doc = Document()
    doc.add_paragraph("Appended laboratory observations imported directly from OOXML.")
    doc.save(str(docx_file))
    docx_blocks = parse_docx_to_ir(docx_file, assets_dir=assets_dir, rel_prefix="assets")

    # 3. Stage 1C: Excel (.xlsx) tabular ingestion
    xlsx_file = tmp_path / "telemetry.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Trials"
    ws.append(["Trial", "Damping Ratio", "Settling Time (s)"])
    ws.append(["T-01", "0.14", "4.82"])
    ws.append(["T-02", "0.28", "2.41"])
    wb.save(str(xlsx_file))
    xlsx_blocks = parse_xlsx_to_ir(xlsx_file)

    full_manifest = DocumentManifest(
        doc_title="UAPE End-to-End Verification Volume",
        blocks=[*md_blocks, *docx_blocks, *xlsx_blocks],
    )

    vendored_dir = tmp_path / "vendored_packages"
    vendored = vendor_typst_packages(vendored_dir)
    pkg_dir = vendored_dir if vendored else None

    template_src = Path(__file__).resolve().parent / "master.typ"
    out_pdf_1 = tmp_path / "book_run_1.pdf"
    out_pdf_2 = tmp_path / "book_run_2.pdf"

    build_1 = build_archival_book(
        manifest=full_manifest,
        template_path=template_src,
        typst_root_dir=root_dir,
        cache_dir=cache_dir,
        output_pdf_path=out_pdf_1,
        package_path=pkg_dir,
        sandbox_mode="auto",
        max_workers=1,
        max_outer_passes=4,
        archival_pdfa=True,
    )

    build_2 = build_archival_book(
        manifest=full_manifest,
        template_path=template_src,
        typst_root_dir=root_dir,
        cache_dir=cache_dir,
        output_pdf_path=out_pdf_2,
        package_path=pkg_dir,
        sandbox_mode="auto",
        max_workers=1,
        max_outer_passes=4,
        archival_pdfa=True,
    )

    assert out_pdf_1.is_file()
    assert out_pdf_1.read_bytes() == out_pdf_2.read_bytes()
    assert len(build_1.chapter_summaries) == 2
    assert all(s.converged for s in build_1.chapter_summaries)

    # 4. Generate golden reference PNGs from Run 1 and verify Run 2 via Prepress QA Gate
    golden_dir = tmp_path / "golden_pages"
    golden_dir.mkdir(parents=True, exist_ok=True)
    ref_doc = pymupdf.open(str(out_pdf_1))
    try:
        for p_idx in range(1, len(ref_doc) + 1):
            pix = ref_doc[p_idx - 1].get_pixmap(dpi=150, alpha=False)
            pix.save(str(golden_dir / f"golden_page-{p_idx:03d}.png"))
    finally:
        ref_doc.close()

    qa_report = run_prepress_qa_gate(
        pdf_path=out_pdf_2,
        golden_png_dir=golden_dir,
        strict_external_tools=False,
    )
    assert qa_report.passed is True
    assert qa_report.page_count >= 2
    assert qa_report.fonts_all_embedded is True
    assert qa_report.fonts_all_unicode_mapped is True
    assert qa_report.unauthorized_colorspaces == []
    assert qa_report.max_visual_mae == 0.0
