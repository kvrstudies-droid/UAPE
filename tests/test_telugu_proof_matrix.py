"""Automated Telugu Proof Matrix & PyMuPDF copy/search verification gate."""

from __future__ import annotations

import unicodedata

import pymupdf
import pytest

from typst_renderer import TypstMasterRenderer
from uape_layout.parsers.markdown_parser import parse_markdown_to_manifest
from uape_layout.schema import TableNode
from uape_layout.stage3_processor import Stage3BatchResult

FONT_FAMILIES = ("Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu")
PAGE_PRESETS = ("a4", "a5", "a6", "mobile", "letter")

# Expected PDF page bounds in points (width_lo, width_hi, height_lo, height_hi)
_PRESET_BOUNDS_PT = {
    "a4": (590.0, 600.0, 838.0, 846.0),
    "a5": (415.0, 425.0, 590.0, 600.0),
    "a6": (293.0, 303.0, 415.0, 425.0),
    "mobile": (300.0, 312.0, 538.0, 550.0),
    "letter": (608.0, 616.0, 788.0, 796.0),
}


def _build_proof_markdown(font_family: str, page_preset: str) -> str:
    return (
        "---\n"
        f'document_title: "తెలుగు ప్రూఫ్ ({font_family} / {page_preset})"\n'
        "language_mode: te-IN\n"
        f"page_preset: {page_preset}\n"
        f'font_primary_te: "{font_family}"\n'
        "---\n\n"
        "# తెలుగు ప్రూఫ్ మాత్రిక\n\n"
        "సంయుక్తాక్షరాలు మరియు అరుదైన అక్షరాలు: "
        "క్ష, త్ర, జ్ఞ, శ్రీ, నకారా పొల్లు (ౝ), ఴ అక్షరాలు.\n\n"
        "దీర్ఘ వాక్యాలు వరుస అంచులకు చేరినప్పుడు గుణింతపు గుర్తులు మరియు ఒత్తులు తెగిపోకుండా "
        "సరైన విరామంతో వరుస మారాలి: కీర్తి, గౌరవం, చైతన్యం, జ్ఞానం, తృప్తి, దృష్టి, నైపుణ్యం, "
        "ప్రజ్ఞ, బృందం, మౌలికం, యౌవనం, రౌద్రం, లౌకికం, వైభవం, శ్రేయస్సు, స్వాతంత్ర్యం, హృదయం, "
        "క్షేత్రస్థాయి పరిశీలన, త్రికాలజ్ఞానం, శ్రీకారము, అక్షరమాల, తెలుగు సాహిత్యం, "
        "శాస్త్రీయ విశ్లేషణ మరియు గణిత సమీకరణాల స్పష్టత.\n\n"
        "తెలుగు మరియు English 2026 మరియు 123.45\n\n"
        "తెలుగు~1~ పదం^2^ ++ముఖ్యం++ *ఇటాలిక్* **బోల్డ్**\n\n"
        "అంకెల పోలిక: ౦౧౨౩౪౫౬౭౮౯ vs 0123456789\n\n"
        "| అంశం | తెలుగు సంఖ్య | విలువ |\n"
        "| --- | --- | --- |\n"
        "| మొదటి వరుస | ౧౨౩ | 1234.50 |\n"
        "| రెండవ వరుస | ౪౫౬ | 5678.90 |\n"
        "| మూడవ వరుస | ౭౮౯ | 9012.34 |\n"
    )


@pytest.mark.parametrize("font_family", FONT_FAMILIES)
@pytest.mark.parametrize("page_preset", PAGE_PRESETS)
def test_telugu_proof_matrix_compiles_embeds_and_extracts(
    tmp_path, font_family: str, page_preset: str
) -> None:
    md = _build_proof_markdown(font_family, page_preset)
    manifest = parse_markdown_to_manifest(md)
    assert manifest.default_lang == "te"
    assert manifest.page_preset == page_preset
    assert manifest.font_primary_te == font_family
    assert any(isinstance(block, TableNode) for block in manifest.blocks)

    s3 = Stage3BatchResult(
        manifest=manifest,
        polygons_pt={},
        figure_telemetry={},
        diagnostics=[],
    )
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "typst_root",
        ignore_system_fonts=True,
        fail_on_warnings=True,
    )
    out = renderer.render(
        s3,
        typography_profile="auto",
        archival_pdfa=True,
        proof_mode=True,
    )
    assert out.pdf_bytes.startswith(b"%PDF-")
    assert 1 <= out.compile_passes <= 3, (font_family, page_preset, out.compile_passes)
    assert out.line_spacing_audit is not None, (font_family, page_preset)
    assert out.line_spacing_audit["mean_baseline_step_pt"] > 0, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )
    assert out.line_spacing_audit["baseline_variance_pt"] < 0.5, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )
    assert out.line_spacing_audit["ink_overlap_count"] == 0, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )
    assert out.line_spacing_audit["tight_pairs"] == 0, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )
    assert out.line_spacing_audit["lines_audited"] > 0, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )
    assert out.line_spacing_audit["coverage_ratio"] >= 0.70, (
        font_family,
        page_preset,
        out.line_spacing_audit,
    )

    doc = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")
    assert len(doc) >= 1

    # Verify page preset dimensions took effect
    rect = doc[0].rect
    w_lo, w_hi, h_lo, h_hi = _PRESET_BOUNDS_PT[page_preset]
    assert w_lo <= rect.width <= w_hi, (page_preset, rect.width)
    assert h_lo <= rect.height <= h_hi, (page_preset, rect.height)

    # Verify embedded fonts include the requested Telugu family (and Tiro Italic)
    page_fonts = doc.get_page_fonts(0)
    assert page_fonts, f"No embedded fonts on page 0 for {font_family}/{page_preset}"
    font_names = [str(entry[3]) for entry in page_fonts]
    expected_ps_token = font_family.replace(" ", "")
    assert any(expected_ps_token in name for name in font_names), (
        font_family,
        page_preset,
        font_names,
    )
    if font_family == "Tiro Telugu":
        assert any("TiroTelugu-Italic" in name for name in font_names), (
            page_preset,
            font_names,
        )

    # PyMuPDF Unicode text extraction (NFC) & search across all pages (guards Typst #4225)
    full_text = unicodedata.normalize(
        "NFC", "\n".join(page.get_text("text") for page in doc)
    )
    for needle in ("English", "2026", "123.45", "తెలుగు", "మరియు"):
        assert unicodedata.normalize("NFC", needle) in full_text, (
            f"Missing {needle!r} in extracted text for {font_family}/{page_preset}"
        )
        total_hits = sum(len(page.search_for(needle)) for page in doc)
        assert total_hits > 0, (
            f"PyMuPDF search_for({needle!r}) returned 0 hits for {font_family}/{page_preset}"
        )


def test_long_telugu_pagination_and_mixed_inline_spans_matrix(tmp_path) -> None:
    """Multi-page Telugu+English pagination with ~sub~, ^super^, ++underline++, and tables."""
    para = (
        "సంయుక్తాక్షరాలు ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప మరియు English~1~ "
        "సూత్రం^2^ ++ముఖ్యమైన అంశం++ **బోల్డ్** *ఇటాలిక్* కలయికతో "
        "దీర్ఘ పేరాగ్రాఫ్‌లు బహుళ పేజీలలో ఎటువంటి అక్షరాల తాకిడి లేకుండా "
        "సమానమైన వరుస అంతరంతో ముద్రించబడాలి. "
    ) * 4
    md = (
        "---\n"
        'document_title: "దీర్ఘ పేజీల పరీక్ష"\n'
        "language_mode: te-IN\n"
        "page_preset: a6\n"
        'font_primary_te: "Tiro Telugu"\n'
        "---\n\n"
        "# బహుళ పేజీల తెలుగు ప్రూఫ్\n\n"
        + "\n\n".join(para for _ in range(5))
    )
    manifest = parse_markdown_to_manifest(md)
    s3 = Stage3BatchResult(
        manifest=manifest,
        polygons_pt={},
        figure_telemetry={},
        diagnostics=[],
    )
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "typst_root",
        ignore_system_fonts=True,
        fail_on_warnings=True,
    )
    out = renderer.render(s3, typography_profile="auto", proof_mode=True)
    doc = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")
    assert len(doc) >= 2
    assert out.line_spacing_audit is not None
    assert out.line_spacing_audit["coverage_ratio"] >= 0.80
    assert out.line_spacing_audit["baseline_variance_pt"] < 0.5
    assert out.line_spacing_audit["ink_overlap_count"] == 0
    assert out.line_spacing_audit["tight_pairs"] == 0
    assert 1 <= out.compile_passes <= 3
