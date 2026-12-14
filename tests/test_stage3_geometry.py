from pathlib import Path

import cv2
import numpy as np
from shapely.geometry import Polygon

from uape_layout.contour_engine import ContourExtractionEngine
from uape_layout.figure_telemetry import extract_and_cache_telemetry
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentManifest,
    ImageNode,
    StemPlotNode,
)
from uape_layout.stage3_processor import enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks


def test_contour_origin_normalization_and_disconnected_legend_union(tmp_path: Path) -> None:
    # Create a 300x300 RGBA PNG with a circle on the left and a disconnected legend box on the right
    rgba = np.zeros((300, 300, 4), dtype=np.uint8)
    cv2.circle(rgba, center=(90, 150), radius=50, color=(20, 90, 200, 255), thickness=-1)
    cv2.rectangle(rgba, pt1=(220, 40), pt2=(270, 90), color=(220, 60, 20, 255), thickness=-1)
    png_path = tmp_path / "multi_component_alpha.png"
    cv2.imwrite(str(png_path), rgba)

    engine = ContourExtractionEngine(grid_resolution=20)
    res = engine.extract_contour_data(
        image_alpha_path=png_path,
        placed_width_pt=150.0,
        padding_pt=10.0,
        max_vertices=64,
    )

    assert res.padded_width_pt == 170.0
    assert res.padded_height_pt == 170.0
    assert len(res.polygon_points) - 1 <= 64
    assert len(res.occupancy_grid) == 20
    assert len(res.occupancy_grid[0]) == 20

    # Verify zero negative coordinates after origin translation
    for x, y in res.polygon_points:
        assert 0.0 <= x <= res.padded_width_pt
        assert 0.0 <= y <= res.padded_height_pt

    # Verify both the left circle (col ~5) and disconnected right legend (col ~16) are marked occupied
    assert res.occupancy_grid[10][5] is True
    assert res.occupancy_grid[4][16] is True
    # Bottom-right corner far from both components must remain free
    assert res.occupancy_grid[18][18] is False


def test_scanline_1d_shadow_prevents_sloped_edge_collision() -> None:
    # Right-leaning triangle: x=20 at y=0, widening to x=80 at y=20
    triangle = Polygon([(0.0, 0.0), (20.0, 0.0), (80.0, 20.0), (0.0, 20.0)])
    intervals = ContourExtractionEngine.compute_scanline_intervals(
        obstacle_poly=triangle,
        col_x_start=0.0,
        col_x_end=200.0,
        y_top=0.0,
        line_height=20.0,
        min_segment_pt=10.0,
    )
    # Free segment must start at x=80.0 (widest intrusion in [0, 20]), not x=20.0
    assert intervals == [(80.0, 200.0)]


def test_vertical_contour_slicing_for_tall_figures() -> None:
    tall_poly = Polygon([(10.0, 10.0), (90.0, 10.0), (90.0, 230.0), (10.0, 230.0)])
    engine = ContourExtractionEngine(grid_resolution=10)
    slices = engine.slice_contour_vertically(
        polygon_pt=tall_poly,
        padded_width_pt=100.0,
        padded_height_pt=240.0,
        max_slice_height_pt=100.0,
    )
    assert len(slices) == 3
    assert [s.slice_height_pt for s in slices] == [100.0, 100.0, 40.0]
    assert all(len(s.occupancy_grid) == 10 for s in slices)


def test_stage2_to_stage3_end_to_end_enrichment_and_telemetry_cache(tmp_path: Path) -> None:
    stem_contour = StemPlotNode(
        id="stm_contour",
        width_pt=200.0,
        padding_pt=8.0,
        wrap_mode="contour",
        code="import matplotlib.pyplot as plt\nfig, ax = plt.subplots(figsize=(3, 2))\nax.plot([0, 1], [0, 1], color='#D55E00', linewidth=4)\n",
    )
    stem_rect = StemPlotNode(
        id="stm_rect",
        width_pt=180.0,
        padding_pt=6.0,
        wrap_mode="rectangular",
        code="import matplotlib.pyplot as plt\nfig, ax = plt.subplots(figsize=(3, 2))\nax.bar(['A', 'B'], [3, 5], color='#0072B2')\n",
    )
    # Standalone RGB image asset
    img_path = tmp_path / "root" / "assets" / "sample.png"
    img_path.parent.mkdir(parents=True, exist_ok=True)
    bgr = np.full((120, 160, 3), (220, 110, 20), dtype=np.uint8)
    cv2.imwrite(str(img_path), bgr)
    img_node = ImageNode(id="img_01", asset_rel_path="assets/sample.png", alt_text="Sample")

    manifest = DocumentManifest(blocks=[stem_contour, stem_rect, img_node])
    cache_dir = tmp_path / "cache"
    root_dir = tmp_path / "root"

    s2 = render_stem_blocks(manifest, root_dir, cache_dir, policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, root_dir, cache_dir)

    b0 = s3.manifest.blocks[0]
    assert isinstance(b0, StemPlotNode)
    assert b0.padded_width_pt == 216.0
    assert b0.padded_height_pt is not None and b0.padded_height_pt > 16.0
    assert b0.polygon_points is not None and len(b0.polygon_points) >= 4
    assert b0.occupancy_grid is not None and len(b0.occupancy_grid) == 28
    assert "stm_contour" in s3.polygons_pt

    b1 = s3.manifest.blocks[1]
    assert isinstance(b1, StemPlotNode)
    assert b1.padded_width_pt == 192.0
    assert b1.polygon_points is None
    assert b1.occupancy_grid is None

    assert "stm_contour" in s3.figure_telemetry
    assert len(s3.figure_telemetry["stm_contour"].dominant_lab_centers) >= 1
    assert "img_01" in s3.figure_telemetry

    # Confirm telemetry cache hit on second call
    cached_telem = extract_and_cache_telemetry(img_path, cache_dir)
    assert cached_telem.from_cache is True


def test_blank_alpha_png_degrades_gracefully_to_diagnostic(tmp_path: Path) -> None:
    blank_png = tmp_path / "blank.png"
    cv2.imwrite(str(blank_png), np.zeros((100, 100, 4), dtype=np.uint8))

    from uape_layout.stem_runner import Stage2BatchResult, StemArtifactRecord

    stem = StemPlotNode(id="stm_blank", code="pass", wrap_mode="contour")
    s2 = Stage2BatchResult(
        manifest=DocumentManifest(blocks=[stem]),
        artifacts={
            "stm_blank": StemArtifactRecord(
                block_id="stm_blank",
                cache_key="deadbeef",
                svg_rel_path="assets/stem/stm_blank.svg",
                svg_abs_path=tmp_path / "stm_blank.svg",
                alpha_png_path=blank_png,
                from_cache=False,
                elapsed_ms=1.0,
            )
        },
        diagnostics=[],
    )
    s3 = enrich_manifest_geometry(s2, tmp_path, tmp_path / "cache")
    assert len(s3.diagnostics) == 1
    assert isinstance(s3.manifest.blocks[0], DiagnosticCalloutNode)
