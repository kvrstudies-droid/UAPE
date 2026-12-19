from __future__ import annotations

import os
from pathlib import Path

import pytest
import pymupdf

from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.rendering_harness import audit_svg
from uape_layout.schema import DiagnosticCalloutNode, ImageNode
from uape_layout.stem_domain_renderers import render_rdkit, render_schemdraw


def test_schemdraw_safe_yaml_svg_and_repeatability() -> None:
    pytest.importorskip("schemdraw")
    source = "direction: right\nelements:\n  - type: resistor\n    label: R1\n  - type: capacitor\n    label: C1\n"
    first, alt = render_schemdraw(source)
    second, _ = render_schemdraw(source)
    assert audit_svg(first).drawable_count > 0
    assert first == second
    assert "R1" in alt and "C1" in alt


@pytest.mark.parametrize(
    "kind",
    ["resistor", "capacitor", "inductor", "battery", "source_v", "diode", "led", "ground", "lamp", "switch", "line"],
)
def test_schemdraw_component_allowlist_renders(kind: str) -> None:
    pytest.importorskip("schemdraw")
    svg, _ = render_schemdraw(f"elements:\n  - type: {kind}\n")
    assert audit_svg(svg).drawable_count > 0


def test_schemdraw_rejects_unknown_component_and_fields() -> None:
    pytest.importorskip("schemdraw")
    with pytest.raises(ValueError, match="Unsupported schemdraw element"):
        render_schemdraw("elements:\n  - type: arbitrary\n")
    with pytest.raises(ValueError, match="only type and optional label"):
        render_schemdraw("elements:\n  - type: resistor\n    code: print(1)\n")


def test_rdkit_svg_and_invalid_smiles() -> None:
    pytest.importorskip("rdkit")
    svg, alt = render_rdkit("F/C=C/F")
    assert audit_svg(svg).drawable_count > 0
    assert "F/C=C/F" in alt
    with pytest.raises(ValueError, match="could not parse"):
        render_rdkit("not a smiles")


def test_domain_fences_require_and_preserve_exact_placeholder_slot() -> None:
    pytest.importorskip("rdkit")
    markdown = (
        "```rdkit\nCCO\n```\n"
        "Fig-ID: CHEM-001\nAlt-Text: Ball-and-stick depiction of ethanol.\n"
        "Caption: Ethanol\nSlot-Width-pt: 240\nSlot-Height-pt: 160\n"
    )
    block = parse_markdown_to_ir(markdown)[0]
    assert isinstance(block, ImageNode)
    assert block.width_pt == 240
    assert block.height_pt == 160
    with pytest.raises(ValueError, match="require Slot-Width-pt and Slot-Height-pt"):
        parse_markdown_to_ir(
            "```rdkit\nCCO\n```\nFig-ID: CHEM-002\nAlt-Text: Ethanol molecule.\nCaption: Ethanol\n"
        )


def test_failed_domain_renderer_keeps_exact_dimension_placeholder(monkeypatch: pytest.MonkeyPatch) -> None:
    import uape_layout.parsers.markdown_parser as parser

    def fail(*args, **kwargs):
        raise RuntimeError("renderer implementation detail must not be printed")

    monkeypatch.setattr(parser, "render_approved_domain_figure", fail)
    markdown = (
        "```rdkit\nCCO\n```\nFig-ID: CHEM-003\nAlt-Text: Ethanol molecule.\n"
        "Caption: Ethanol\nSlot-Width-pt: 240\nSlot-Height-pt: 160\n"
    )
    blocks = parser.parse_markdown_to_ir(markdown)
    diagnostic = next(block for block in blocks if isinstance(block, DiagnosticCalloutNode))
    assert diagnostic.pending_manual_insertion is True
    assert (diagnostic.slot_width_pt, diagnostic.slot_height_pt) == (240, 160)
    assert diagnostic.preserved_alt_text == "Ethanol molecule."
    assert "renderer implementation detail" not in diagnostic.reader_message


def test_placeholder_compiles_with_visible_pending_label_and_declared_slot(tmp_path: Path) -> None:
    package_root = os.environ.get("UAPE_TYPST_PACKAGE_PATH")
    if not package_root:
        pytest.skip("set UAPE_TYPST_PACKAGE_PATH to a provisioned offline Typst package snapshot")
    from typst_renderer import TypstMasterRenderer
    from uape_layout.schema import DiagnosticCalloutNode, DocumentManifest
    from uape_layout.stage3_processor import Stage3BatchResult

    diagnostic = DiagnosticCalloutNode(
        id="diag-CHEM-004", source_id="CHEM-004", summary="render failed",
        stderr_excerpt="private detail", reader_message="Figure unavailable.",
        figure_id="CHEM-004", slot_width_pt=240, slot_height_pt=160,
        preserved_alt_text="Ethanol molecule.", pending_manual_insertion=True,
    )
    stage3 = Stage3BatchResult(DocumentManifest(doc_title="fallback", blocks=[diagnostic]), {}, {}, [diagnostic])
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root", package_path=Path(package_root), check_font_coverage=False
    )
    result = renderer.render(stage3, collect_probes=False)
    with pymupdf.open(stream=result.pdf_bytes, filetype="pdf") as document:
        text = document[0].get_text()
        assert "FIGURE PENDING" in text
        assert "MANUAL INSERTION" in text
        assert "CHEM-004" in text
        assert "private detail" not in text


def test_lilaq_uses_local_pinned_package_snapshot_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from uape_layout.stem_domain_renderers import render_lilaq

    package_root = os.environ.get("UAPE_TYPST_PACKAGE_PATH")
    if not package_root:
        pytest.skip("set UAPE_TYPST_PACKAGE_PATH to a provisioned offline Typst package snapshot")
    svg, alt = render_lilaq(
        "title: Sample\nxlabel: Time (s)\nylabel: Value\nseries:\n  - label: Trial\n    x: [0, 1, 2]\n    y: [0, 1, 4]\n",
        300,
        180,
    )
    assert audit_svg(svg).drawable_count > 0
    assert "Trial" in alt and "Time (s)" in alt
    md = (
        "```lilaq\ntitle: Sample\nxlabel: Time (s)\nylabel: Value\nseries:\n"
        "  - label: Trial\n    x: [0, 1, 2]\n    y: [0, 1, 4]\n```\n"
        "Fig-ID: PLOT-001\nAlt-Text: Trial rises over time.\nCaption: Trial data\n"
        "Slot-Width-pt: 300\nSlot-Height-pt: 180\n"
    )
    image = parse_markdown_to_ir(md)[0]
    assert isinstance(image, ImageNode)
    assert (image.width_pt, image.height_pt) == (300, 180)
    assert image.alt_text == "Trial rises over time."
    monkeypatch.delenv("UAPE_TYPST_PACKAGE_PATH", raising=False)
    with pytest.raises(RuntimeError, match="local Lilaq 0.6.0 package snapshot is missing"):
        from uape_layout.stem_domain_renderers import render_lilaq
        render_lilaq(
            "series:\n  - x: [0, 1]\n    y: [0, 1]\n", 300, 180, package_path=Path("/tmp/nonexistent-lilaq")
        )
