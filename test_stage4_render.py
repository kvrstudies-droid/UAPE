from pathlib import Path
import matplotlib
from shapely.geometry import Polygon

try:
    from uape_layout.contour_engine import ContourExtractionEngine
    from uape_layout.parsers import parse_markdown_to_ir
    from uape_layout.schema import DocumentManifest, ParagraphNode, StemPlotNode, TextSpan
    from uape_layout.stage3_processor import enrich_manifest_geometry
    from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks
    from uape_layout.typst_renderer import TypstMasterRenderer
    from uape_layout.vector_card import CardSpec, HarfBuzzCairoCardRenderer
except ImportError:
    from contour_engine import ContourExtractionEngine
    from markdown_parser import parse_markdown_to_ir
    from schema import DocumentManifest, ParagraphNode, StemPlotNode, TextSpan
    from stage3_processor import enrich_manifest_geometry
    from stem_runner import SandboxPolicy, render_stem_blocks
    from typst_renderer import TypstMasterRenderer
    from vector_card import CardSpec, HarfBuzzCairoCardRenderer

FENCE = "`" * 3


def _find_bundled_ttf() -> Path:
    mpl_fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    assert mpl_fonts.is_file(), f"Bundled DejaVuSans.ttf not found at {mpl_fonts}"
    return mpl_fonts


def test_stage4a_typst_zero_injection_and_probes(tmp_path: Path) -> None:
    md = (
        "# Electromagnetic Wave Analysis\n\n"
        "Literal Typst characters #box[unsafe] @citation $100 and inline math "
        "$E = \\hbar \\omega$ must render without syntax errors.\n\n"
        f"{FENCE}python-stem\n"
        "import numpy as np\n"
        "import matplotlib.pyplot as plt\n\n"
        "t = np.linspace(0, 6.28, 120)\n"
        "fig, ax = plt.subplots(figsize=(3.2, 2.2))\n"
        "ax.plot(t, np.cos(t), color='#0072B2', linewidth=3)\n"
        f"{FENCE}\n\n"
        "This trailing narrative paragraph flows alongside the contoured STEM visualization "
        "using meander grid boundaries and emits exact start and end boundary probes for Stage 5.\n\n"
        "| Metric | Value |\n"
        "| :--- | :--- |\n"
        "| Frequency | 2.4 GHz |\n"
    )
    blocks = parse_markdown_to_ir(md)
    manifest = DocumentManifest(doc_title="Stage 4A Verification", blocks=blocks)
    root_dir = tmp_path / "typst_root"
    cache_dir = tmp_path / "cache"

    s2 = render_stem_blocks(manifest, root_dir, cache_dir, policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, root_dir, cache_dir)

    template_src = Path(__file__).resolve().parent / "master.typ"
    renderer = TypstMasterRenderer(template_path=template_src, typst_root_dir=root_dir)
    out_pdf = tmp_path / "out_stage4a.pdf"

    res = renderer.render(
        stage3_result=s3,
        output_pdf_path=out_pdf,
        archival_pdfa=True,
        collect_probes=True,
    )

    assert out_pdf.is_file()
    assert res.pdf_bytes.startswith(b"%PDF-")
    assert len(res.block_probes) >= 4
    # Paragraph block emits matching start and end <p_bound> markers
    edges = {b["edge"] for b in res.paragraph_bounds}
    assert edges == {"start", "end"}


def test_stage4a_layout_state_overrides_apply_cleanly(tmp_path: Path) -> None:
    p1 = ParagraphNode(id="par_a", spans=[TextSpan(text="First paragraph block.")])
    p2 = ParagraphNode(id="par_b", spans=[TextSpan(text="Second paragraph block.")])
    manifest = DocumentManifest(doc_title="Override Test", blocks=[p1, p2])

    root_dir = tmp_path / "typst_root"
    cache_dir = tmp_path / "cache"
    s2 = render_stem_blocks(manifest, root_dir, cache_dir, policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, root_dir, cache_dir)

    template_src = Path(__file__).resolve().parent / "master.typ"
    renderer = TypstMasterRenderer(template_path=template_src, typst_root_dir=root_dir)

    layout_state = {
        "block_order": ["par_b", "par_a"],
        "overrides": {
            "par_a": {"page_break_before": True, "leading_mult": 1.05},
        },
    }
    res = renderer.render(stage3_result=s3, layout_state=layout_state, collect_probes=True)
    by_id = {pr["id"]: pr for pr in res.block_probes}
    assert by_id["par_b"]["page"] == 1
    assert by_id["par_a"]["page"] == 2


def test_stage4b_harfbuzz_cairo_contoured_card(tmp_path: Path) -> None:
    ttf_path = _find_bundled_ttf()
    card_renderer = HarfBuzzCairoCardRenderer(font_path=ttf_path)

    # Diamond obstacle in the center of the card forcing multi-interval scanline splits
    diamond = Polygon([(60.0, 0.0), (120.0, 60.0), (60.0, 120.0), (0.0, 60.0)])
    svg_out = tmp_path / "card.svg"
    pdf_out = tmp_path / "card.pdf"

    sample_copy = (
        "HarfBuzz shapes OpenType ligatures and kerning pairs while Stage 3 scanline "
        "intervals partition each horizontal line band around arbitrary polygons without "
        "glyph overlap across sloped edges."
    )
    lines_svg = card_renderer.render_contoured_card(
        title="Vector Composition Card",
        body_text=sample_copy,
        output_path=svg_out,
        output_format="svg",
        spec=CardSpec(width_pt=540.0, height_pt=260.0),
        obstacle_local_poly=diamond,
        obstacle_origin_pt=(210.0, 75.0),
    )
    lines_pdf = card_renderer.render_contoured_card(
        title="Vector Composition Card",
        body_text=sample_copy,
        output_path=pdf_out,
        output_format="pdf",
        spec=CardSpec(width_pt=540.0, height_pt=260.0),
        obstacle_local_poly=diamond,
        obstacle_origin_pt=(210.0, 75.0),
    )

    assert svg_out.is_file() and b"<svg" in svg_out.read_bytes()
    assert pdf_out.is_file() and pdf_out.read_bytes().startswith(b"%PDF-")
    assert lines_svg >= 3 and lines_svg == lines_pdf
