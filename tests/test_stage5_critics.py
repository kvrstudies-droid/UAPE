from pathlib import Path
from typing import Dict, List

from convergence_engine import ConvergenceConfig, run_convergent_layout
from line_split_auditor import (
    audit_paragraph_splits,
    detect_split_defects,
    extract_canonical_paragraph_texts,
)
from pagination_dp import BlockMetric, PageGeometrySpec, solve_global_pagination
from typst_renderer import TypstMasterRenderer
from uape_layout.figure_telemetry import FigureTelemetry
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import DocumentManifest
from uape_layout.stage3_processor import Stage3BatchResult, enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks
from vision_critic import (
    AlignFlipPatch,
    PaletteOverridePatch,
    audit_spread_tier1,
    ciede2000,
)


def test_ciede2000_reference_and_tier1_spread_critics() -> None:
    # Identical CIE L*a*b* colors yield exact 0.0 distance
    assert ciede2000((50.0, 20.0, -30.0), (50.0, 20.0, -30.0)) == 0.0
    # Distinct hues yield positive perceptual distance
    de_diff = ciede2000((55.0, 60.0, 45.0), (55.0, -45.0, 40.0))
    assert 30.0 < de_diff < 90.0

    geom = PageGeometrySpec()
    # Recto page (page 1, odd): portrait on right half gazing right (+0.45) must flip to left
    portrait_probe = {
        "id": "img_portrait",
        "kind": "image",
        "page": 1,
        "x": 340.0,
        "y": 100.0,
        "width_pt": 160.0,
        "height_pt": 200.0,
        "align": "right",
    }
    chart_a = {"id": "stm_a", "kind": "stem_plot", "page": 1, "x": 80.0, "y": 320.0, "width_pt": 200.0}
    chart_b = {"id": "stm_b", "kind": "stem_plot", "page": 1, "x": 300.0, "y": 320.0, "width_pt": 200.0}

    telemetry: Dict[str, FigureTelemetry] = {
        "img_portrait": FigureTelemetry(
            asset_sha256="h1",
            intrinsic_width_px=400,
            intrinsic_height_px=500,
            has_alpha=False,
            dominant_lab_centers=[],
            gaze_x=0.45,
        ),
        "stm_a": FigureTelemetry(
            asset_sha256="h2",
            intrinsic_width_px=600,
            intrinsic_height_px=400,
            has_alpha=True,
            dominant_lab_centers=[(58.0, 52.0, 40.0), (62.0, 48.0, -35.0)],
            gaze_x=None,
        ),
        "stm_b": FigureTelemetry(
            asset_sha256="h3",
            intrinsic_width_px=600,
            intrinsic_height_px=400,
            has_alpha=True,
            dominant_lab_centers=[(58.0, 15.0, 55.0), (62.0, 5.0, -50.0)],
            gaze_x=None,
        ),
    }

    patch_set = audit_spread_tier1(
        page_numbers=[1],
        geom=geom,
        figure_probes=[portrait_probe, chart_a, chart_b],
        figure_telemetry=telemetry,
    )
    assert any(
        isinstance(p, AlignFlipPatch) and p.block_id == "img_portrait" and p.align == "left"
        for p in patch_set.patches
    )
    assert any(
        isinstance(p, PaletteOverridePatch) and p.block_id == "stm_b"
        for p in patch_set.patches
    )


def test_dp_paginator_prevents_orphan_headings() -> None:
    blocks: List[BlockMetric] = [
        BlockMetric(id="par_1", kind="paragraph", height_pt=320.0, is_prose=True),
        BlockMetric(id="par_2", kind="paragraph", height_pt=300.0, is_prose=True),
        BlockMetric(id="hdg_2", kind="heading", height_pt=36.0, is_prose=False),
        BlockMetric(id="par_3", kind="paragraph", height_pt=280.0, is_prose=True),
    ]
    plans, badness = solve_global_pagination(blocks, page_height_pt=700.0)
    assert badness < 1000.0
    # Heading hdg_2 must never sit as the final block of page 1
    for p in plans[:-1]:
        assert blocks[p.end_idx - 1].kind != "heading"


def test_closed_loop_convergence_and_line_split_auditor(tmp_path: Path) -> None:
    long_sentence = (
        "Deterministic programmatic typesetting combines HarfBuzz glyph shaping, "
        "Knuth-Plass paragraph breaking, and shortest-path pagination across multi-page "
        "technical publications without manual desktop intervention. "
    )
    md = "# Chapter One\n\n" + "\n\n".join(
        [f"Paragraph {i}: " + (long_sentence * 5) for i in range(1, 9)]
    )
    manifest = DocumentManifest(doc_title="Convergence Test", blocks=parse_markdown_to_ir(md))
    root_dir = tmp_path / "typst_root"
    cache_dir = tmp_path / "cache"

    s2 = render_stem_blocks(manifest, root_dir, cache_dir, policy=SandboxPolicy(mode="auto"))
    s3: Stage3BatchResult = enrich_manifest_geometry(s2, root_dir, cache_dir)

    template_src = Path(__file__).resolve().parents[1] / "master.typ"
    renderer = TypstMasterRenderer(template_path=template_src, typst_root_dir=root_dir)

    conv = run_convergent_layout(
        renderer=renderer,
        stage3_result=s3,
        config=ConvergenceConfig(max_outer_passes=6),
    )
    assert conv.converged is True
    assert conv.stop_reason == "fixed_point_reached"
    assert 1 <= conv.passes_executed <= 6
    assert len(conv.badness_history) == conv.passes_executed

    ir_texts = extract_canonical_paragraph_texts(s3.manifest)
    split_map = audit_paragraph_splits(
        pdf_bytes=conv.final_output.pdf_bytes,
        paragraph_bounds=conv.final_output.paragraph_bounds,
        ir_paragraphs=ir_texts,
    )
    assert len(split_map) == 8
    assert all(sum(metrics.lines_per_page.values()) == 12 for metrics in split_map.values())
    for block_id, metrics in split_map.items():
        assert all(0 < offset < len(ir_texts[block_id]) for offset in metrics.split_char_offsets)
    _ = detect_split_defects(split_map)
