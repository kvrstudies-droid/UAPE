import os
import shutil
from pathlib import Path

import openpyxl
import pymupdf
import typst
from docx import Document

from batch_orchestrator import (
    build_archival_book,
    partition_manifest_into_chapters,
    vendor_typst_packages,
)
from qa_gate import run_prepress_qa_gate
from uape_layout.parsers import parse_docx_to_ir, parse_markdown_to_ir, parse_xlsx_to_ir
from uape_layout.schema import DocumentManifest
from vision_critic import ArtDirectionPatchSet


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


def test_qa_reports_verapdf_provenance(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("UAPE_VERAPDF_PROVENANCE", raising=False)
    report = run_prepress_qa_gate(tmp_path / "missing.pdf")
    assert report.verapdf_provenance == "third-party mirror, upstream checksum unverified"

    monkeypatch.setenv("UAPE_VERAPDF_PROVENANCE", "official installer; upstream checksum unverified")
    report = run_prepress_qa_gate(tmp_path / "missing.pdf")
    assert report.verapdf_provenance == "official installer; upstream checksum unverified"


def test_strict_qa_requires_external_tools(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "qa.typ"
    source.write_text('#set document(title: "QA")\n= QA\nHello.\n', encoding="utf-8")
    pdf = tmp_path / "qa.pdf"
    pdf.write_bytes(typst.compile(str(source), format="pdf", pdf_standards=["a-2u"]))

    real_which = shutil.which
    monkeypatch.setattr(
        shutil, "which", lambda name: None if name in {"pdffonts", "verapdf"} else real_which(name)
    )
    strict = run_prepress_qa_gate(pdf, strict_external_tools=True)
    assert strict.passed is False
    assert strict.verapdf_status == "tool_unavailable"
    assert strict.verapdf_provenance == os.environ.get(
        "UAPE_VERAPDF_PROVENANCE", "third-party mirror, upstream checksum unverified"
    )
    assert strict.issues == [
        "Mandatory external tool 'pdffonts' not found on PATH.",
        "Mandatory external tool 'verapdf' not found on PATH.",
    ]

    non_strict = run_prepress_qa_gate(pdf, strict_external_tools=False)
    assert non_strict.passed is True
    assert non_strict.verapdf_status == "tool_unavailable"
    assert non_strict.fonts_all_embedded and non_strict.fonts_all_unicode_mapped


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

    template_src = Path(__file__).resolve().parents[1] / "master.typ"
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
        typst_root_dir=tmp_path / "typst_root_run_2",
        cache_dir=tmp_path / "cache_run_2",
        output_pdf_path=out_pdf_2,
        package_path=pkg_dir,
        sandbox_mode="auto",
        max_workers=1,
        max_outer_passes=4,
        archival_pdfa=True,
    )

    out_pdf_3 = tmp_path / "book_run_3.pdf"
    build_3 = build_archival_book(
        manifest=full_manifest,
        template_path=template_src,
        typst_root_dir=root_dir,
        cache_dir=cache_dir,
        output_pdf_path=out_pdf_3,
        package_path=pkg_dir,
        sandbox_mode="auto",
        max_workers=1,
        max_outer_passes=4,
        archival_pdfa=True,
    )

    assert out_pdf_1.is_file()
    assert out_pdf_1.read_bytes() == out_pdf_2.read_bytes() == out_pdf_3.read_bytes()
    assert len(build_1.chapter_summaries) == 2
    assert all(s.converged for s in build_1.chapter_summaries)
    assert all(s.converged for s in build_2.chapter_summaries)
    assert all(s.converged for s in build_3.chapter_summaries)

    # 4. Generate golden reference PNGs from Run 1 and verify Run 2 via Prepress QA Gate
    golden_dir = tmp_path / "golden_pages"
    golden_dir.mkdir(parents=True, exist_ok=True)
    ref_doc = pymupdf.open(str(out_pdf_1))
    try:
        text = "\n".join(page.get_text() for page in ref_doc)
        assert "Harmonic Oscillators" in text
        assert "Empirical Measurements" in text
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

    if os.environ.get("UAPE_REQUIRE_STRICT_TOOLS") == "1" or (
        shutil.which("pdffonts") and shutil.which("verapdf")
    ):
        strict = run_prepress_qa_gate(out_pdf_2, strict_external_tools=True)
        assert strict.passed is True, (
            f"strict QA issues={strict.issues} verapdf_status={strict.verapdf_status} "
            f"verapdf_detail={getattr(strict, 'verapdf_detail', None)} "
            f"provenance={strict.verapdf_provenance}"
        )
        assert strict.verapdf_status == "compliant", f"verapdf issues={strict.issues}"
        assert strict.verapdf_provenance == os.environ.get(
            "UAPE_VERAPDF_PROVENANCE", "third-party mirror, upstream checksum unverified"
        )


def test_parallel_chapter_workers_are_picklable(tmp_path: Path) -> None:
    manifest = DocumentManifest(
        doc_title="Parallel Chapters",
        blocks=parse_markdown_to_ir("# First\n\nFirst chapter.\n\n# Second\n\nSecond chapter."),
    )
    output = tmp_path / "parallel.pdf"
    result = build_archival_book(
        manifest=manifest,
        template_path=Path(__file__).resolve().parents[1] / "master.typ",
        typst_root_dir=tmp_path / "typst_root",
        cache_dir=tmp_path / "cache",
        output_pdf_path=output,
        sandbox_mode="auto",
        max_workers=2,
        archival_pdfa=True,
    )
    assert len(result.chapter_summaries) == 2
    assert all(summary.converged for summary in result.chapter_summaries)
    with pymupdf.open(str(output)) as doc:
        assert len(doc) == 2
        assert "Second chapter" in doc[1].get_text()


def _record_vlm_spread(marker: Path, package) -> "ArtDirectionPatchSet":
    assert package.png_bytes_list
    assert all(data.startswith(b"\x89PNG") for data in package.png_bytes_list)
    marker.write_text(str(package.figure_probes[0]["id"]))
    return ArtDirectionPatchSet()


def test_parallel_chapters_forward_picklable_vlm_critic(tmp_path: Path) -> None:
    from functools import partial

    from uape_layout.schema import StemPlotNode

    blocks = parse_markdown_to_ir("# First\n\nFirst chapter.\n\n# Second\n\nSecond chapter.")
    blocks.insert(2, StemPlotNode(id="plot_vlm", code="import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.plot([0, 1], [0, 1])"))
    marker = tmp_path / "vlm_called.txt"
    result = build_archival_book(
        manifest=DocumentManifest(doc_title="VLM Parallel", blocks=blocks),
        template_path=Path(__file__).resolve().parents[1] / "master.typ",
        typst_root_dir=tmp_path / "typst_root",
        cache_dir=tmp_path / "cache",
        output_pdf_path=tmp_path / "parallel_vlm.pdf",
        sandbox_mode="auto",
        max_workers=2,
        vlm_critic_fn=partial(_record_vlm_spread, marker),
    )
    assert marker.read_text() == "plot_vlm"
    assert all(summary.converged for summary in result.chapter_summaries)

    import pytest

    def unpicklable_critic(package):
        return ArtDirectionPatchSet()

    with pytest.raises(ValueError, match="picklable vlm_critic_fn"):
        build_archival_book(
            manifest=DocumentManifest(doc_title="VLM Parallel", blocks=blocks),
            template_path=Path(__file__).resolve().parents[1] / "master.typ",
            typst_root_dir=tmp_path / "typst_root",
            cache_dir=tmp_path / "cache",
            output_pdf_path=tmp_path / "parallel_vlm.pdf",
            sandbox_mode="auto",
            max_workers=2,
            vlm_critic_fn=unpicklable_critic,
        )
