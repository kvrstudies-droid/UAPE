from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List
from urllib.parse import unquote, urlsplit

from shapely.geometry import Polygon, box

from uape_layout.contour_engine import ContourExtractionEngine, ContourExtractionError
from uape_layout.figure_telemetry import FigureTelemetry, extract_and_cache_telemetry
from uape_layout.rendering_harness import FigureOutputError, audit_svg, figure_fallback_blocks
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentBlock,
    DocumentManifest,
    ImageNode,
    StemPlotNode,
)
from uape_layout.stem_runner import Stage2BatchResult


@dataclass
class Stage3BatchResult:
    manifest: DocumentManifest
    polygons_pt: Dict[str, Polygon]
    figure_telemetry: Dict[str, FigureTelemetry]
    diagnostics: List[DiagnosticCalloutNode]


def enrich_manifest_geometry(
    stage2_result: Stage2BatchResult,
    typst_root_dir: Path,
    cache_dir: Path,
    grid_resolution: int = 28,
    max_vertices: int = 64,
) -> Stage3BatchResult:
    """
    Consumes Stage2BatchResult and computes:
      1. Origin-normalized contour polygons (pt) and NxN occupancy grids for
         contour-wrapped StemPlotNode blocks.
      2. Exact padded typographic dimensions (padded_width_pt, padded_height_pt)
         for all StemPlotNode blocks.
      3. Cached intrinsic figure telemetry (CIE L*a*b* centroids and portrait
         gaze_x) for both StemPlotNode and ImageNode blocks.
    """
    typst_root = typst_root_dir.resolve()
    cache_root = cache_dir.resolve()
    contour_engine = ContourExtractionEngine(grid_resolution=grid_resolution)

    updated_blocks: List[DocumentBlock] = []
    polygons_pt: Dict[str, Polygon] = {}
    telemetry_map: Dict[str, FigureTelemetry] = {}
    diagnostics: List[DiagnosticCalloutNode] = list(stage2_result.diagnostics)

    for block in stage2_result.manifest.blocks:
        if isinstance(block, StemPlotNode):
            artifact = stage2_result.artifacts.get(block.id)
            if artifact is None or not artifact.alpha_png_path.exists():
                diag = DiagnosticCalloutNode(
                    id=f"diag_{block.id}",
                    lang=block.lang,
                    source_id=block.id,
                    severity="error",
                    summary="Missing Stage 2 alpha raster artifact for Stage 3 geometry extraction.",
                    stderr_excerpt=f"No alpha PNG found for block '{block.id}'.",
                    reader_message="Figure unavailable. The remaining content is retained.",
                )
                fallback, diag = figure_fallback_blocks(block, diag)
                diagnostics.append(diag)
                updated_blocks.extend(fallback)
                continue

            try:
                telem = extract_and_cache_telemetry(
                    image_path=artifact.alpha_png_path,
                    cache_dir=cache_root,
                    detect_portrait_gaze=False,
                )
                telemetry_map[block.id] = telem

                if block.wrap_mode == "contour":
                    extracted = contour_engine.extract_contour_data(
                        image_alpha_path=artifact.alpha_png_path,
                        placed_width_pt=block.width_pt,
                        padding_pt=block.padding_pt,
                        max_vertices=max_vertices,
                    )
                    polygons_pt[block.id] = extracted.polygon_pt
                    updated_node = block.model_copy(
                        update={
                            "padded_width_pt": extracted.padded_width_pt,
                            "padded_height_pt": extracted.padded_height_pt,
                            "polygon_points": extracted.polygon_points,
                            "occupancy_grid": extracted.occupancy_grid,
                        }
                    )
                    updated_blocks.append(updated_node)
                else:
                    eff_pad = block.padding_pt if block.wrap_mode == "rectangular" else 0.0
                    pad_w, pad_h = contour_engine.measure_raster_pt_bounds(
                        image_path=artifact.alpha_png_path,
                        placed_width_pt=block.width_pt,
                        padding_pt=eff_pad,
                    )
                    polygons_pt[block.id] = box(0.0, 0.0, pad_w, pad_h)
                    updated_node = block.model_copy(
                        update={
                            "padded_width_pt": pad_w,
                            "padded_height_pt": pad_h,
                            "polygon_points": None,
                            "occupancy_grid": None,
                        }
                    )
                    updated_blocks.append(updated_node)
            except ContourExtractionError as exc:
                diag = DiagnosticCalloutNode(
                    id=f"diag_{block.id}",
                    lang=block.lang,
                    source_id=block.id,
                    severity="error",
                    summary="STEM figure contour extraction failed; diagnostic block substituted.",
                    stderr_excerpt=str(exc)[:600],
                    reader_message="Figure unavailable. The remaining content is retained.",
                )
                fallback, diag = figure_fallback_blocks(block, diag)
                diagnostics.append(diag)
                updated_blocks.extend(fallback)

        elif isinstance(block, ImageNode):
            # Inline SVGs are vector; external raster assets retain telemetry.
            # Missing, unsafe, or unreadable assets degrade without aborting the book.
            try:
                if block.asset_rel_path.startswith("data:"):
                    if not block.asset_rel_path.startswith("data:image/svg+xml,"):
                        raise FigureOutputError("Only inline SVG data assets are supported; stage raster assets as local files.")
                    raw = block.asset_rel_path.split(",", 1)[1]
                    audit_svg(raw if raw.lstrip().startswith("<") else unquote(raw))
                else:
                    parsed = urlsplit(block.asset_rel_path)
                    if parsed.scheme or parsed.netloc:
                        raise FigureOutputError("External image URLs are unsupported; stage the asset locally.")
                    asset_abs = (typst_root / block.asset_rel_path).resolve()
                    if not asset_abs.is_relative_to(typst_root):
                        raise FigureOutputError("Image path escapes the Typst root.")
                    if not asset_abs.is_file():
                        raise FigureOutputError("Image asset does not exist in the Typst root.")
                    suffix = asset_abs.suffix.lower()
                    if suffix == ".svg":
                        audit_svg(asset_abs.read_bytes())
                    elif suffix == ".pdf":
                        if not asset_abs.read_bytes().startswith(b"%PDF-"):
                            raise FigureOutputError("Image asset is not a valid PDF.")
                    elif suffix in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
                        telem = extract_and_cache_telemetry(
                            image_path=asset_abs,
                            cache_dir=cache_root,
                            detect_portrait_gaze=True,
                        )
                        telemetry_map[block.id] = telem
                    else:
                        raise FigureOutputError(f"Unsupported image asset extension {suffix!r}.")
                updated_blocks.append(block)
            except (FigureOutputError, OSError, ValueError) as exc:
                diag = DiagnosticCalloutNode(
                    id=f"diag_{block.id}", lang=block.lang, source_id=block.id,
                    severity="error", summary="Image asset validation failed.", stderr_excerpt=str(exc)[:600],
                    reader_message="Figure unavailable. The remaining content is retained.",
                )
                fallback, diag = figure_fallback_blocks(block, diag)
                diagnostics.append(diag)
                updated_blocks.extend(fallback)

        else:
            updated_blocks.append(block)

    updated_manifest = stage2_result.manifest.model_copy(update={"blocks": updated_blocks})
    return Stage3BatchResult(
        manifest=updated_manifest,
        polygons_pt=polygons_pt,
        figure_telemetry=telemetry_map,
        diagnostics=diagnostics,
    )
