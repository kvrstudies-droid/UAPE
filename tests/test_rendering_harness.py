import json
from pathlib import Path
from xml.etree import ElementTree as ET

import matplotlib
import pymupdf
import pytest
from shapely.geometry import box

from qa_gate import run_prepress_qa_gate
from typst_renderer import TypstMasterRenderer
from uape_layout.markdown_figures import SVG_DATA_PREFIX, build_fletcher_geometry, parse_fletcher, parse_vega_lite, render_markdown_figure
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.rendering_harness import FigureLayoutError, FigureOutputError, FigureRenderError, FigureSpecError, _caption_matches, audit_pdf_figures, audit_svg, main as harness_main
from uape_layout.schema import DiagnosticCalloutNode, DocumentManifest, ImageNode, ListNode, ParagraphNode, StemPlotNode, TableNode, TextSpan
from uape_layout.stage3_processor import enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, compute_stem_cache_key, render_stem_blocks
from vector_card import CardLayoutError, CardSpec, HarfBuzzCairoCardRenderer

FENCE = "```"
GRAPH = "direction: LR\nnodes:\n - id: A\n   label: Start\n - id: B\n   label: Finish\nedges:\n - from: A\n   to: B\n   label: next\n"
CHART = '{"data":{"values":[{"period":"A","growth":7.4},{"period":"B","growth":-2}]},"mark":"bar","encoding":{"x":{"field":"period","type":"nominal","title":"Period"},"y":{"field":"growth","type":"quantitative","title":"Growth"}}}'


def _render(blocks, tmp_path: Path, policy="strict", output=None):
    root = tmp_path / "root"
    cache = tmp_path / "cache"
    manifest = DocumentManifest(doc_title="Harness", blocks=blocks)
    s2 = render_stem_blocks(manifest, root, cache, policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, root, cache)
    package = Path(__file__).resolve().parents[1] / "vendored_packages"
    renderer = TypstMasterRenderer(typst_root_dir=root, package_path=package if package.is_dir() else None, figure_policy=policy)
    return renderer.render(s3, output_pdf_path=output, collect_probes=True), s3


def test_svg_safety_rejects_active_external_and_blank_content():
    valid = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><defs><path id="p" d="M0 0h10"/></defs><use href="#p"/></svg>'
    assert audit_svg(valid).glyph_uses == 1
    for unsafe in (
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.invalid/image.png"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><use href="#missing"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect width="2" height="2"/></svg>',
        '<!DOCTYPE svg [<!ENTITY x "bad">]><svg xmlns="http://www.w3.org/2000/svg"><text>&x;</text></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><style>@import "https://example.invalid/x.css";</style></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><defs><path id="p" d="M0 0h10"/></defs></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><g style="display:none"><rect width="20" height="20"/></g></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><text></text></svg>',
    ):
        with pytest.raises(FigureOutputError):
            audit_svg(unsafe)


def test_fletcher_skip_edge_routes_around_intermediate_nodes_and_labels_stay_clear():
    code = (
        "direction: LR\nnodes:\n - id: A\n   label: Start\n - id: B\n   label: Middle\n - id: C\n   label: Finish\n"
        "edges:\n - from: A\n   to: B\n - from: B\n   to: C\n - from: A\n   to: C\n   label: skip\n"
    )
    geometry = build_fletcher_geometry(parse_fletcher(code))
    route = geometry.routes[2]
    assert route.points[1][1] < geometry.nodes["B"].y
    assert route.points[2][1] < geometry.nodes["B"].y
    assert route.arrow[1] == route.points[-1]
    assert route.label_box and route.label_box.y < geometry.nodes["B"].y
    svg, _, _ = render_markdown_figure("fletcher", code)
    assert audit_svg(svg).drawable_count >= 6


def test_fletcher_rejects_cycles_parallel_edges_and_unknown_fields():
    for code, message in (
        ("nodes:\n - id: A\n   label: A\nedges:\n - from: A\n   to: A\n", "cycle"),
        ("nodes:\n - id: A\n   label: A\n - id: B\n   label: B\nedges:\n - from: A\n   to: B\n - from: A\n   to: B\n", "Parallel"),
        ("nodes:\n - id: A\n   label: A\nstyle: unexpected\n", "Unsupported"),
    ):
        with pytest.raises(FigureSpecError, match=message):
            parse_fletcher(code)


def test_typst_preflight_rejects_labels_that_cannot_fit():
    long_label = "A" * 120
    code = GRAPH.replace("Start", long_label)
    with pytest.raises(FigureLayoutError, match="exceeds its allocated"):
        render_markdown_figure("fletcher", code)


def test_vega_negative_values_and_explicit_unsupported_features():
    chart = parse_vega_lite(CHART)
    assert chart.rows == [("A", 7.4), ("B", -2.0)]
    svg, _, alt = render_markdown_figure("vega-lite", CHART)
    assert audit_svg(svg).drawable_count >= 8
    assert "A: 7.4" in alt and alt.endswith("B: -2")
    with pytest.raises(FigureSpecError, match="Unsupported"):
        parse_vega_lite(CHART.replace('"mark":"bar"', '"mark":{"type":"bar","opacity":0.5}'))
    with pytest.raises(FigureSpecError, match="finite number"):
        parse_vega_lite(CHART.replace('7.4', 'true'))


def test_parser_runtime_fallback_preserves_semantic_content_without_raw_source(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise FigureRenderError("private renderer detail")

    monkeypatch.setattr("uape_layout.parsers.markdown_parser.render_markdown_figure", fail)
    md = f"{FENCE}vega-lite\n{CHART}\n{FENCE}\nFig-ID: FIG-PRIVATE\nAlt-Text: Accessible chart\nCaption: Figure 9: Data\n\nReader prose.\n"
    blocks = parse_markdown_to_ir(md)
    assert [type(block) for block in blocks] == [ParagraphNode, TableNode, DiagnosticCalloutNode, ParagraphNode]
    assert not blocks[2].reader_visible
    assert blocks[2].stderr_excerpt == "private renderer detail"
    assert blocks[1].rows[0][1].spans[0].text == "7.4"
    assert blocks[-1].spans[0].text == "Reader prose."
    output, _ = _render(blocks, tmp_path)
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Figure 9: Data" in text and "7.4" in text and "Reader prose." in text
    assert "FIG-PRIVATE" not in text and "private renderer detail" not in text and "Alt-Text" not in text
    with pytest.raises(FigureRenderError):
        parse_markdown_to_ir(md, figure_policy="strict")


def test_invalid_or_unknown_fence_can_degrade_without_exposing_source(tmp_path):
    md = f"{FENCE}mermaid\nsecret production source\n{FENCE}\nFig-ID: SECRET-ID\nCaption: Figure 8: Unavailable\n\nTail.\n"
    with pytest.raises(FigureSpecError, match="no supported renderer"):
        parse_markdown_to_ir(md)
    blocks = parse_markdown_to_ir(md, figure_policy="diagnostic")
    assert isinstance(blocks[1], DiagnosticCalloutNode) and blocks[1].reader_visible
    output, _ = _render(blocks, tmp_path)
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Figure 8: Unavailable" in text and "Figure unavailable" in text and "Tail." in text
    assert "secret production source" not in text and "SECRET-ID" not in text


def test_pdf_audit_checks_each_figure_probe_and_alt(tmp_path):
    blocks = parse_markdown_to_ir(f"{FENCE}fletcher\n{GRAPH}\n{FENCE}\nAlt-Text: Start to Finish\nCaption: Figure 1: Flow\n")
    output, stage3 = _render(blocks, tmp_path, output=tmp_path / "fig.pdf")
    assert audit_pdf_figures(output.pdf_bytes, stage3.manifest.blocks, output.block_probes) == []
    issues = audit_pdf_figures(output.pdf_bytes, stage3.manifest.blocks, [])
    assert [(issue.figure_id, issue.code) for issue in issues] == [(blocks[0].id, "missing_probe")]
    assert run_prepress_qa_gate(output.pdf_path, figure_manifest=stage3.manifest, figure_probes=output.block_probes).figure_issues == []


def test_pdf_fallback_preserves_native_semantics_and_external_id(tmp_path, monkeypatch):
    blocks = parse_markdown_to_ir(f"{FENCE}fletcher\n{GRAPH}\n{FENCE}\nFig-ID: FIG-TEST-EXTERNAL\nCaption: Figure 4: Flow\n")
    assert blocks[0].figure_id == "FIG-TEST-EXTERNAL"
    assert "Start → Finish (next)" in blocks[0].fallback_summary
    def fail(*args, **kwargs):
        from uape_layout.rendering_harness import PdfFigureIssue
        return [PdfFigureIssue(blocks[0].id, "forced", "Forced PDF failure", "FIG-TEST-EXTERNAL")]

    monkeypatch.setattr("typst_renderer.audit_pdf_figures", fail)
    output, _ = _render(blocks, tmp_path, policy="auto")
    assert output.diagnostics[0].figure_id == "FIG-TEST-EXTERNAL"
    assert not output.diagnostics[0].reader_visible
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Figure 4: Flow" in text and "Start" in text and "Finish" in text
    assert "FIG-TEST-EXTERNAL" not in text and "Forced PDF failure" not in text


def test_pdf_blank_figure_fails_closed_and_optional_fallback_preserves_previous_output(tmp_path):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><rect width="100" height="50" fill="white"/></svg>'
    block = ImageNode(id="blank", asset_rel_path=SVG_DATA_PREFIX + svg, alt_text="Blank fixture", caption="Figure 3: Blank")
    target = tmp_path / "prior.pdf"
    target.write_bytes(b"prior good file")
    with pytest.raises(FigureOutputError, match="blank_figure"):
        _render([block], tmp_path, output=target)
    assert target.read_bytes() == b"prior good file"
    output, _ = _render([block], tmp_path, policy="auto", output=target)
    assert output.pdf_bytes.startswith(b"%PDF-")
    assert output.diagnostics and output.diagnostics[0].source_id == "blank"
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Figure 3: Blank" in text and "Figure unavailable" in text


def test_batch_surfaces_chapter_diagnostics_and_can_fail_closed(tmp_path):
    from batch_orchestrator import build_archival_book

    missing = ImageNode(id="missing", asset_rel_path="assets/missing.png", alt_text="Missing", caption="Figure 5: Missing")
    manifest = DocumentManifest(blocks=[missing, ParagraphNode(id="tail", spans=[TextSpan(text="Tail")])])
    output = tmp_path / "book.pdf"
    package = Path(__file__).resolve().parents[1] / "vendored_packages"
    kwargs = dict(manifest=manifest, typst_root_dir=tmp_path / "root", cache_dir=tmp_path / "cache", output_pdf_path=output,
                  sandbox_mode="auto", max_workers=1, max_outer_passes=1, archival_pdfa=False,
                  package_path=package if package.is_dir() else None)
    result = build_archival_book(**kwargs)
    assert result.diagnostics and result.chapter_summaries[0].diagnostics
    with pymupdf.open(output) as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Figure 5: Missing" in text and "Figure unavailable" in text and "Tail" in text
    prior = output.read_bytes()
    with pytest.raises(RuntimeError, match="Figure diagnostics"):
        build_archival_book(**kwargs, raise_on_figure_diagnostics=True)
    assert output.read_bytes() == prior


def test_stem_cache_revalidates_ast_and_recovers_corrupt_artifacts(tmp_path):
    code = "import matplotlib.pyplot as plt\nplt.plot([0, 1], [0, 1])\n"
    stem = StemPlotNode(id="plot", code=code)
    cache = tmp_path / "cache"
    first = render_stem_blocks(DocumentManifest(blocks=[stem]), tmp_path / "r1", cache, policy=SandboxPolicy(mode="auto"))
    assert first.artifacts["plot"].from_cache is False
    key = compute_stem_cache_key(code)
    (cache / f"{key}.svg").write_text("broken", encoding="utf-8")
    second = render_stem_blocks(DocumentManifest(blocks=[stem]), tmp_path / "r2", cache, policy=SandboxPolicy(mode="auto"))
    assert second.artifacts["plot"].from_cache is False
    third = render_stem_blocks(DocumentManifest(blocks=[stem]), tmp_path / "r3", cache, policy=SandboxPolicy(mode="auto"))
    assert third.artifacts["plot"].from_cache is True
    bad = StemPlotNode(id="bad", code="import os")
    bad_key = compute_stem_cache_key(bad.code)
    (cache / f"{bad_key}.svg").write_bytes((cache / f"{key}.svg").read_bytes())
    (cache / f"{bad_key}_alpha.png").write_bytes((cache / f"{key}_alpha.png").read_bytes())
    rejected = render_stem_blocks(DocumentManifest(blocks=[bad]), tmp_path / "r4", cache, policy=SandboxPolicy(mode="auto"))
    assert not rejected.artifacts and "AST security policy" in rejected.diagnostics[0].summary


def test_stem_empty_axes_and_image_asset_failures_degrade(tmp_path):
    empty = StemPlotNode(id="empty", code="import matplotlib.pyplot as plt\nfig, ax = plt.subplots()\nax.set_title('Empty')\n")
    missing = ImageNode(id="missing", asset_rel_path="assets/missing.png", alt_text="Missing")
    external = ImageNode(id="external", asset_rel_path="https://example.invalid/image.png", alt_text="External")
    tail = ParagraphNode(id="tail", spans=[TextSpan(text="Tail")])
    manifest = DocumentManifest(blocks=[empty, missing, external, tail])
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    assert len(s3.diagnostics) == 3
    assert isinstance(s3.manifest.blocks[-1], ParagraphNode)
    assert all(item.reader_message == "Figure unavailable. The remaining content is retained." for item in s3.diagnostics)


def test_telugu_caption_comparison_tolerates_known_pymupdf_shaping_artifacts():
    expected = "పటం 1.2: భారతదేశ వాస్తవ GDP వృద్ధి ధోరణులు (ఆధారం: ఆర్థిక మంత్రిత్వ శాఖ, 2026)"
    extracted = "పటంం 1.2: భారతదేశ వాస్తవ GDP వృృద్ధి్ధి ధోరణుులుు (ఆధారంం: ఆర్థి్థిక మంంత్రి్రిత్వ శాఖ, 2026)"
    assert _caption_matches(expected, [extracted])
    assert not _caption_matches(expected, [extracted.replace("1.2", "1.3")])
    assert not _caption_matches("Figure 4: Flow", ["Different caption"])


def test_agent_harness_emits_json_trigger_and_svg_evidence(tmp_path, capsys):
    source = tmp_path / "fig.md"
    source.write_text(f"{FENCE}fletcher\n{GRAPH}\n{FENCE}\nFig-ID: FIG-CLI\n", encoding="utf-8")
    evidence = tmp_path / "evidence"
    report = tmp_path / "report.json"
    assert harness_main(["--markdown", str(source), "--output-dir", str(evidence), "--report", str(report)]) == 0
    result = json.loads(report.read_text())
    assert result["status"] == "pass" and result["agent_trigger"] is False
    assert result["markdown"][str(source)]["figures"][0]["figure_id"] == "FIG-CLI"
    assert list(evidence.glob("*.svg"))
    capsys.readouterr()

    source.write_text(f"{FENCE}mermaid\nsecret\n{FENCE}\nFig-ID: FIG-BAD\n", encoding="utf-8")
    assert harness_main(["--markdown", str(source), "--policy", "diagnostic", "--report", str(report)]) == 1
    result = json.loads(report.read_text())
    assert result["status"] == "fail" and result["agent_trigger"] is True
    assert result["markdown"][str(source)]["diagnostics"][0]["figure_id"] == "FIG-BAD"
    assert "agent_action" in result
    assert "secret" not in report.read_text()
    capsys.readouterr()


def test_card_overflow_font_fallback_and_atomic_output(tmp_path):
    font = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    renderer = HarfBuzzCairoCardRenderer(font)
    target = tmp_path / "card.svg"
    target.write_text("prior good file", encoding="utf-8")
    spec = CardSpec(width_pt=240, height_pt=115, margin_pt=15, font_size_pt=11, line_height_pt=15)
    obstacle = box(0, 0, 120, 70)
    with pytest.raises(CardLayoutError, match="cannot fit"):
        renderer.render_contoured_card("Title", "one two three four five six seven eight nine ten eleven twelve", target, spec=spec, obstacle_local_poly=obstacle, obstacle_origin_pt=(70, 45))
    assert target.read_text() == "prior good file"
    assert renderer.render_contoured_card("Title", "one two three four five six seven eight nine ten eleven twelve", target, spec=spec, obstacle_local_poly=obstacle, obstacle_origin_pt=(70, 45), overflow_policy="unwrapped") >= 1
    svg = ET.fromstring(target.read_bytes())
    assert svg.get("role") == "img" and svg.get("aria-label") == "Title"
    assert any(child.tag.endswith("desc") for child in svg)
    with pytest.raises(CardLayoutError, match="lacks glyphs"):
        renderer.render_contoured_card("Title", "\ue000", target)
    assert target.is_file()
    assert renderer.render_contoured_card("Title", "Body", tmp_path / "card.pdf", output_format="pdf") >= 1
    assert renderer.render_contoured_card("Title", "Body", tmp_path / "card.png", output_format="png") >= 1


def test_card_can_mix_primary_and_script_specific_fallback_fonts(tmp_path):
    from fontTools import subset
    from fontTools.ttLib import TTFont

    fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    primary = fonts / "cmr10.ttf"
    fallback = tmp_path / "greek-only.ttf"
    font = TTFont(fonts / "DejaVuSans.ttf")
    options = subset.Options()
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=[0x20, 0x03A9])
    subsetter.subset(font)
    font.save(fallback)
    renderer = HarfBuzzCairoCardRenderer(primary, [fallback])
    assert renderer._missing_glyphs(renderer.hb_font, "Ω") == ["U+03A9"]
    assert renderer.measure_text_width_pt("Latin Ω Greek", 13) > 0
    assert renderer.render_contoured_card("Latin Ω Greek", "Latin Ω Greek", tmp_path / "mixed.svg") >= 1
