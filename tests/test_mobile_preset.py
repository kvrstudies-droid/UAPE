"""Tests for the mobile (108x192mm) page preset across master.typ and Studio."""
from __future__ import annotations

import hashlib
import pymupdf
import pytest

from typst_renderer import TypstMasterRenderer
from uape_layout.schema import DocumentManifest, HeadingNode, ParagraphNode, TextSpan
from uape_layout.stage3_processor import Stage3BatchResult
from uape_layout.studio.registry import PAPER_DIMS_MM, PAPERS, TRIM_DEFAULTS_MM
from uape_layout.studio.render import emit_typst_source
from uape_layout.studio.state import StudioState
from uape_layout.studio.validation import export_blockers, validate_page_setup

_RESOLVED_MIN = {
    "doc_meta.title": "T",
    "doc_meta.authors": [],
    "doc_meta.date": "",
    "doc_meta.keywords": [],
    "seo.description": "",
}


def _stage3(manifest: DocumentManifest) -> Stage3BatchResult:
    return Stage3BatchResult(
        manifest=manifest,
        polygons_pt={},
        figure_telemetry={},
        diagnostics=[],
    )


def test_mobile_in_studio_registry_and_emit_typst(tmp_path):
    from uape_layout.studio.render import compile_typst_pdf, pdf_boxes

    assert "mobile" in PAPERS
    assert PAPER_DIMS_MM["mobile"] == (108.0, 192.0)
    assert TRIM_DEFAULTS_MM["mobile"] == (108.0, 192.0)

    st = StudioState()
    st.page.media = "mobile"
    src = emit_typst_source(st, _RESOLVED_MIN)
    assert "width: 108mm" in src and "height: 192mm" in src
    assert 'paper: "mobile"' not in src
    assert pdf_boxes(st)["mediabox_mm"] == [108.0, 192.0]

    typ_file = tmp_path / "mobile.typ"
    typ_file.write_text(src, encoding="utf-8")
    pdf_bytes = compile_typst_pdf(typ_file)
    rect = pymupdf.open(stream=pdf_bytes, filetype="pdf")[0].rect
    assert 300 <= rect.width <= 312
    assert 538 <= rect.height <= 550


def test_master_typ_mobile_dimensions_and_a4_unchanged(tmp_path):
    blocks = [
        HeadingNode(id="h1", level=1, spans=[TextSpan(text="Hello")]),
        ParagraphNode(id="p1", spans=[TextSpan(text="World")]),
    ]
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")

    m_mob = DocumentManifest(doc_title="T", page_preset="mobile", blocks=blocks)
    out_mob = renderer.render(_stage3(m_mob), output_pdf_path=tmp_path / "mob.pdf")
    doc = pymupdf.open(stream=out_mob.pdf_bytes, filetype="pdf")
    rect = doc[0].rect
    assert 300 <= rect.width <= 312  # ~108mm = 306.14pt
    assert 538 <= rect.height <= 550  # ~192mm = 544.25pt

    # Check body text font size is 9.5pt on mobile
    spans = [
        s
        for blk in doc[0].get_text("dict")["blocks"]
        for line in blk.get("lines", [])
        for s in line.get("spans", [])
        if "World" in s.get("text", "")
    ]
    assert spans and abs(spans[0]["size"] - 9.5) < 0.2

    # Default (None) and explicit "a4" must render byte-identically
    m_none = DocumentManifest(doc_title="T", page_preset=None, blocks=blocks)
    m_a4 = DocumentManifest(doc_title="T", page_preset="a4", blocks=blocks)
    out_none = renderer.render(_stage3(m_none), output_pdf_path=tmp_path / "none.pdf")
    out_a4 = renderer.render(_stage3(m_a4), output_pdf_path=tmp_path / "a4.pdf")
    assert hashlib.sha256(out_none.pdf_bytes).hexdigest() == hashlib.sha256(out_a4.pdf_bytes).hexdigest()

    a4_rect = pymupdf.open(stream=out_a4.pdf_bytes, filetype="pdf")[0].rect
    assert 590 <= a4_rect.width <= 600
    assert 838 <= a4_rect.height <= 846


def test_master_typ_other_paper_presets(tmp_path):
    blocks = [ParagraphNode(id="p1", spans=[TextSpan(text="Preset check")])]
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")

    for preset, (w_lo, w_hi, h_lo, h_hi) in (
        ("a5", (415, 425, 590, 600)),
        ("letter", (608, 616, 788, 796)),
        ("legal", (608, 616, 1004, 1012)),
    ):
        m = DocumentManifest(doc_title="T", page_preset=preset, blocks=blocks)
        out = renderer.render(_stage3(m))
        rect = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")[0].rect
        assert w_lo <= rect.width <= w_hi, (preset, rect.width)
        assert h_lo <= rect.height <= h_hi, (preset, rect.height)


def test_studio_apply_mobile_media_preset_updates_trim_margins_and_font(tmp_path):
    pytest.importorskip("nicegui")
    from studio_app import StudioUI
    from uape_layout.studio.adapter import OperatorStateAdapter

    studio = StudioUI(adapter=OperatorStateAdapter(state_path=tmp_path / "state.json"))
    before_seq = studio.state.audit.sequence
    studio.write("page_setup", "page.media", "page.media", "mobile")
    studio.apply_media_preset("mobile")

    st = studio.state
    assert st.page.media == "mobile"
    assert st.page.trim.width.value == 108.0 and st.page.trim.width.unit == "mm"
    assert st.page.trim.height.value == 192.0 and st.page.trim.height.unit == "mm"
    assert st.page.margin.top.value == 8.0 and st.page.margin.top.unit == "mm"
    assert st.page.margin.bottom.value == 8.0 and st.page.margin.bottom.unit == "mm"
    assert st.page.margin.inside.value == 7.0 and st.page.margin.inside.unit == "mm"
    assert st.page.margin.outside.value == 7.0 and st.page.margin.outside.unit == "mm"
    assert st.page.margin.gutter.value == 0.0 and st.page.margin.gutter.unit == "mm"
    assert st.typography.font.size.value == 9.5 and st.typography.font.size.unit == "pt"
    assert export_blockers(validate_page_setup(st)) == []
    # Every write went through the audited state layer (INV-020)
    assert st.audit.sequence > before_seq


def test_mobile_header_footer_not_clipped_and_wide_svg_auto_resizes(tmp_path):
    """Mobile header stays inside y>=0, footer renders, and wide inline SVG clamps to mobile usable width."""
    from uape_layout.schema import ImageNode

    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 120"><rect width="420" height="120" fill="#eee"/></svg>'
    blocks = [
        HeadingNode(id="h1", level=1, spans=[TextSpan(text="Page One")]),
        ParagraphNode(id="p1", spans=[TextSpan(text="Body " * 500)]),
        ImageNode(
            id="img_wide",
            asset_rel_path=f"data:image/svg+xml,{svg}",
            alt_text="Wide diagram",
            caption="Figure 1: Wide",
            width_pt=420.0,
        ),
        ParagraphNode(id="p2", spans=[TextSpan(text="Tail " * 500)]),
    ]
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")
    m = DocumentManifest(doc_title="Mobile Doc", page_preset="mobile", blocks=blocks)
    out = renderer.render(_stage3(m), output_pdf_path=tmp_path / "mob_fig.pdf")
    doc = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")
    assert len(doc) >= 2
    for i, pg in enumerate(doc):
        text_blocks = [b for b in pg.get_text("blocks") if b[4].strip()]
        assert text_blocks, f"empty page {i+1}"
        min_y0 = min(b[1] for b in text_blocks)
        assert min_y0 >= 0.0, f"header clipped above page {i+1}: min_y0={min_y0}"
        full_txt = pg.get_text("text")
        assert f"Page {i+1} of {len(doc)}" in full_txt

    probe = next(p for p in out.block_probes if p["id"] == "img_wide")
    assert probe["width_pt"] <= probe["available_width_pt"] + 0.5

