import re
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

import pymupdf
import pytest

from pagination_dp import BlockMetric, PageGeometrySpec, PagePlan, find_reader_group_breaks, find_redundant_reader_breaks, merge_pagination_and_split_overrides, probes_to_block_metrics, solve_global_pagination
from typst_renderer import TypstMasterRenderer
from uape_layout.markdown_figures import SVG_DATA_PREFIX
from uape_layout.parsers import parse_markdown_to_ir, parse_markdown_to_manifest
from uape_layout.schema import DocumentManifest, HeadingNode, ImageNode, ListNode, ParagraphNode, TextSpan
from uape_layout.stage3_processor import enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks
from vision_critic import audit_ink_collisions

FENCE = "```"


def _render(blocks, tmp_path: Path):
    manifest = DocumentManifest(doc_title="Figure test", blocks=blocks)
    root = tmp_path / "typst_root"
    cache = tmp_path / "cache"
    stage2 = render_stem_blocks(manifest, root, cache, policy=SandboxPolicy(mode="auto"))
    stage3 = enrich_manifest_geometry(stage2, root, cache)
    package_path = Path(__file__).resolve().parents[1] / "vendored_packages"
    renderer = TypstMasterRenderer(
        typst_root_dir=root, package_path=package_path if package_path.is_dir() else None
    )
    return renderer.render(stage3, collect_probes=True)


def test_fletcher_fence_is_an_inline_vector_image_with_metadata(tmp_path: Path) -> None:
    md = (
        f"{FENCE}fletcher\n"
        "direction: LR\n"
        "nodes:\n"
        "  - id: A\n    label: Start\n"
        "  - id: B\n    label: Finish\n"
        "edges:\n"
        "  - from: A\n    to: B\n    label: next\n"
        f"{FENCE}\n"
        "Fig-ID: FIG-TEST-01\n"
        "Alt-Text: Start flows to Finish\n"
        "Caption: Figure 1: Start to Finish\n"
    )
    blocks = parse_markdown_to_ir(md)
    assert len(blocks) == 1
    figure = blocks[0]
    assert isinstance(figure, ImageNode)
    assert figure.asset_rel_path.startswith(SVG_DATA_PREFIX)
    assert "<svg" in figure.asset_rel_path
    assert figure.alt_text == "Start flows to Finish"
    assert figure.caption == "Figure 1: Start to Finish"
    assert figure.id == parse_markdown_to_ir(md)[0].id
    assert figure.id != parse_markdown_to_ir(md.replace("FIG-TEST-01", "FIG-TEST-02"))[0].id

    output = _render(blocks, tmp_path)
    assert audit_ink_collisions(output.pdf_bytes, output.block_probes) == []
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        assert len(doc) == 1
        assert len(doc[0].get_drawings()) > 5
        assert doc[0].get_text().count("Figure 1:") == 1
        assert "FIG-TEST-01" not in doc[0].get_text()
        assert "Fig-ID" not in doc[0].get_text()
        assert "Alt-Text" not in doc[0].get_text()
        assert "Start flows to Finish" not in doc[0].get_text()
        assert "direction: LR" not in doc[0].get_text()


def test_figure_metadata_is_hidden_but_following_reader_prose_is_preserved() -> None:
    md = (
        f"{FENCE}fletcher\ndirection: LR\nnodes:\n  - id: A\n    label: Start\n{FENCE}\n"
        "**Fig-ID:** FIG-READER-01\n\n"
        "**Alt-Text:** Accessible description\n\n"
        "**Caption:** Figure 1: Reader caption\n\n"
        "This paragraph is for the reader.\n"
    )
    blocks = parse_markdown_to_ir(md)
    assert len(blocks) == 2
    figure, prose = blocks
    assert isinstance(figure, ImageNode)
    assert figure.alt_text == "Accessible description"
    assert figure.caption == "Figure 1: Reader caption"
    assert isinstance(prose, ParagraphNode)
    assert [span.text for span in prose.spans if isinstance(span, TextSpan)] == ["This paragraph is for the reader."]


def test_fletcher_branch_labels_do_not_cover_connectors_or_each_other() -> None:
    md = (
        f"{FENCE}fletcher\n"
        "direction: LR\n"
        "nodes:\n"
        "  - id: A\n    label: Start\n"
        "  - id: B\n    label: Top\n"
        "  - id: C\n    label: Bottom\n"
        "  - id: D\n    label: Finish\n"
        "edges:\n"
        "  - from: A\n    to: B\n    label: up\n"
        "  - from: A\n    to: C\n    label: down\n"
        "  - from: B\n    to: D\n    label: act\n"
        "  - from: C\n    to: D\n    label: act\n"
        f"{FENCE}\n"
    )
    figure = parse_markdown_to_ir(md)[0]
    assert isinstance(figure, ImageNode)
    svg = ET.fromstring(unquote(figure.asset_rel_path.split(",", 1)[1]))
    edge_paths = [
        child for child in svg
        if child.tag.endswith("path") and child.get("stroke") == "#486982"
    ]
    assert len(edge_paths) == 8  # Four connectors and four arrowheads.
    arrowheads = [path.get("d") for path in edge_paths if "l 6 3.5l -6 3.5" in path.get("d", "")]
    assert len(arrowheads) == 4
    tips = set()
    for path in arrowheads:
        values = [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", path)]
        _, _, x, y, dx, dy, _, _ = values
        tips.add((x + dx, y + dy))
    # y values are relative to the cropped canvas (empty top band removed).
    assert tips == {(170, 34), (170, 94), (333, 54), (333, 74)}

    labels = []
    for child in svg:
        if not child.tag.endswith("g") or not any(item.get("fill") == "#34536e" for item in child.iter()):
            continue
        match = re.fullmatch(r"translate\(([-\d.]+) ([-\d.]+)\)", child.get("transform", ""))
        assert match
        labels.append(tuple(float(value) for value in match.groups()))
    assert labels == [(118, 8), (118, 96), (281, 8), (281, 96)]
    assert labels[2][1] + 24 < labels[3][1]  # The two 'act' labels must never overlap.
    assert [
        child.get("d") for child in svg
        if child.tag.endswith("path") and child.get("fill") == "#ffffff"
    ] == ["M 0 0v 128h 450v -128Z "]  # Only the page; no opaque label masks.


def test_fletcher_dependency_can_still_skip_a_layer() -> None:
    md = (
        f"{FENCE}fletcher\n"
        "direction: LR\nnodes:\n"
        "  - id: A\n    label: Start\n"
        "  - id: B\n    label: Middle\n"
        "  - id: C\n    label: Finish\n"
        "edges:\n  - from: A\n    to: B\n  - from: B\n    to: C\n"
        "  - from: A\n    to: C\n    label: skip\n"
        f"{FENCE}\n"
    )
    figure = parse_markdown_to_ir(md)[0]
    assert isinstance(figure, ImageNode)
    svg = ET.fromstring(unquote(figure.asset_rel_path.split(",", 1)[1]))
    assert sum(
        child.tag.endswith("path") and child.get("stroke") == "#486982" for child in svg
    ) == 6


def test_vega_lite_fence_renders_bar_chart_from_values(tmp_path: Path) -> None:
    md = (
        f"{FENCE}vega-lite\n"
        '{"$schema":"https://vega.github.io/schema/vega-lite/v5.json",'
        '"width":240,"height":150,"data":{"values":[{"period":"A","growth":7.4},'
        '{"period":"B","growth":7.8}]},"mark":{"type":"bar","cornerRadiusTopLeft":3,'
        '"cornerRadiusTopRight":3},"encoding":{"x":{"field":"period","type":"nominal",'
        '"title":"Period"},"y":{"field":"growth","type":"quantitative","title":"Growth (%)"}}}\n'
        f"{FENCE}\n"
        "Alt-Text: Growth by period\nCaption: Figure 2: Growth\n"
    )
    manifest = parse_markdown_to_manifest(md)
    figure = manifest.blocks[0]
    assert isinstance(figure, ImageNode)
    assert figure.asset_rel_path.startswith(SVG_DATA_PREFIX)
    assert figure.width_pt == 360
    assert figure.alt_text == "Growth by period"
    assert figure.caption == "Figure 2: Growth"

    output = _render(manifest.blocks, tmp_path)
    assert audit_ink_collisions(output.pdf_bytes, output.block_probes) == []
    with pymupdf.open(stream=output.pdf_bytes, filetype="pdf") as doc:
        assert len(doc) == 1
        assert len(doc[0].get_drawings()) > 8
        assert doc[0].get_text().count("Figure 2:") == 1
        assert "Growth by period" not in doc[0].get_text()
        assert "Alt-Text" not in doc[0].get_text()
        assert '"mark"' not in doc[0].get_text()
        assert "vega.github.io" not in doc[0].get_text()


def test_invalid_declarative_figure_reports_exact_failure() -> None:
    with pytest.raises(ValueError, match="references an unknown node"):
        parse_markdown_to_ir(
            f"{FENCE}fletcher\ndirection: LR\nnodes:\n  - id: A\n    label: A\n"
            f"edges:\n  - from: A\n    to: missing\n{FENCE}\n"
        )
    with pytest.raises(ValueError, match="supported mark: bar"):
        parse_markdown_to_ir(f'{FENCE}vega-lite\n{{"mark":"line"}}\n{FENCE}\n')


def test_reader_group_breaks_keep_questions_and_heading_metadata_together() -> None:
    blocks = [
        HeadingNode(id="section", level=2, spans=[TextSpan(text="Section")]),
        HeadingNode(id="item", level=3, spans=[TextSpan(text="Item")]),
        ParagraphNode(id="source", spans=[TextSpan(text="Source: Example")]),
        ParagraphNode(id="body", spans=[TextSpan(text="Reader-facing body")]),
        ParagraphNode(id="q", spans=[TextSpan(text="[Q1.] Question")]),
        ListNode(id="options", items=[[TextSpan(text="A")], [TextSpan(text="B")]]),
        ParagraphNode(id="answer", spans=[TextSpan(text="Ans: A")]),
    ]
    probes = [
        {"id": "section", "page": 1, "y": 650, "height_pt": 18},
        {"id": "item", "page": 1, "y": 680, "height_pt": 18},
        {"id": "source", "page": 1, "y": 710, "height_pt": 15},
        {"id": "body", "page": 2, "y": 80, "height_pt": 35},
        {"id": "q", "page": 2, "y": 650, "height_pt": 20},
        {"id": "options", "page": 3, "y": 80, "height_pt": 60},
        {"id": "answer", "page": 3, "y": 160, "height_pt": 20},
    ]
    assert find_reader_group_breaks(blocks, probes, PageGeometrySpec()) == ["section", "q"]

    # The same groups do not force an extra page when they already fit together.
    for probe in probes[1:4]:
        probe["page"] = 1
    for probe in probes[5:]:
        probe["page"] = 2
    assert find_reader_group_breaks(blocks, probes, PageGeometrySpec()) == []


def test_redundant_reader_break_is_released_when_previous_page_has_room() -> None:
    blocks = [
        ParagraphNode(id="prior", spans=[TextSpan(text="Previous content")]),
        ParagraphNode(id="q", spans=[TextSpan(text="[Q1.] Question")]),
        ListNode(id="options", items=[[TextSpan(text="A")]]),
    ]
    probes = [
        {"id": "prior", "page": 1, "y": 650, "height_pt": 30},
        {"id": "q", "page": 2, "y": 70.87, "height_pt": 20},
        {"id": "options", "page": 2, "y": 100, "height_pt": 20},
    ]
    assert find_redundant_reader_breaks(blocks, probes, PageGeometrySpec(), ["q"]) == ["q"]
    probes[0]["y"] = 740
    assert find_redundant_reader_breaks(blocks, probes, PageGeometrySpec(), ["q"]) == []


def test_reader_group_breaks_do_not_force_oversized_groups() -> None:
    blocks = [
        ParagraphNode(id="q", spans=[TextSpan(text="[Q1.] Question")]),
        ListNode(id="options", items=[[TextSpan(text="A")]]),
    ]
    probes = [
        {"id": "q", "page": 1, "y": 650, "height_pt": 20},
        {"id": "options", "page": 2, "y": 80, "height_pt": 700},
    ]
    assert find_reader_group_breaks(blocks, probes, PageGeometrySpec()) == []


def test_question_prompts_keep_with_next_and_dp_does_not_force_arbitrary_breaks() -> None:
    blocks = [
        ParagraphNode(id="intro", spans=[TextSpan(text="Introduction")]),
        ParagraphNode(id="question", spans=[TextSpan(text="[Q5.] Consider the following:")]),
        ParagraphNode(id="statements", spans=[TextSpan(text="Statements:")]),
        ListNode(id="items", items=[[TextSpan(text="A")], [TextSpan(text="B")]]),
        ParagraphNode(id="answer", spans=[TextSpan(text="Ans: A")]),
    ]
    probes = [
        {"id": "intro", "kind": "paragraph", "height_pt": 320},
        {"id": "question", "kind": "paragraph", "height_pt": 20},
        {"id": "statements", "kind": "paragraph", "height_pt": 15},
        {"id": "items", "kind": "list", "height_pt": 300},
        {"id": "answer", "kind": "paragraph", "height_pt": 40},
    ]
    metrics = probes_to_block_metrics(probes, blocks)
    assert metrics[1].keep_with_next
    assert metrics[2].keep_with_next
    plans, _ = solve_global_pagination(metrics, page_height_pt=700)
    assert all(plan.end_idx not in (2, 3) for plan in plans[:-1])

    ordinary = [BlockMetric("a", "paragraph", 300, True), BlockMetric("b", "paragraph", 300, True)]
    overrides = merge_pagination_and_split_overrides({}, ordinary, [PagePlan(0, 1, 10, 1), PagePlan(1, 2, 10, 1)], [])
    assert not overrides.get("b", {}).get("page_break_before")
