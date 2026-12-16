import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import pymupdf

from line_split_auditor import (
    audit_paragraph_splits,
    detect_split_defects,
    extract_canonical_paragraph_texts,
)
from pagination_dp import (
    PageGeometrySpec,
    find_reader_group_breaks,
    find_redundant_reader_breaks,
    merge_pagination_and_split_overrides,
    probes_to_block_metrics,
    schedule_contour_backfill,
    solve_global_pagination,
)
from typst_renderer import TypstCompileOutput, TypstMasterRenderer
from uape_layout.schema import StemPlotNode
from uape_layout.stage3_processor import Stage3BatchResult
from vision_critic import (
    AlignFlipPatch,
    ArtDirectionPatchSet,
    PaletteOverridePatch,
    SpreadAuditPackage,
    SwapBlocksPatch,
    WidthScalePatch,
    audit_ink_collisions,
    audit_spread_tier1,
    validate_patch_set,
)


@dataclass(frozen=True)
class ConvergenceConfig:
    max_outer_passes: int = 8
    min_lines_per_side: int = 2
    min_last_line_ratio: float = 0.22
    vlm_render_dpi: int = 108
    geometry: PageGeometrySpec = PageGeometrySpec()


@dataclass
class ConvergenceResult:
    final_output: TypstCompileOutput
    layout_state: Dict[str, Any]
    palette_overrides: Dict[str, str]
    passes_executed: int
    converged: bool
    stop_reason: str
    badness_history: List[float] = field(default_factory=list)


def _state_fingerprint(
    layout_state: Dict[str, Any],
    palette_overrides: Dict[str, str],
) -> str:
    payload = json.dumps(
        {"layout_state": layout_state, "palette_overrides": palette_overrides},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _apply_patch_set(
    patch_set: ArtDirectionPatchSet,
    overrides: Dict[str, Dict[str, Any]],
    palette_overrides: Dict[str, str],
    block_order: List[str],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str], List[str]]:
    next_ov = {k: dict(v) for k, v in overrides.items()}
    next_pal = dict(palette_overrides)
    next_order = list(block_order)

    for patch in patch_set.patches:
        if isinstance(patch, AlignFlipPatch):
            next_ov.setdefault(patch.block_id, {})["align"] = patch.align
        elif isinstance(patch, WidthScalePatch):
            next_ov.setdefault(patch.block_id, {})["width_scale"] = patch.scale_factor
        elif isinstance(patch, PaletteOverridePatch):
            next_pal[patch.block_id] = patch.palette_preset
        elif isinstance(patch, SwapBlocksPatch):
            if patch.block_id_a in next_order and patch.block_id_b in next_order:
                ia = next_order.index(patch.block_id_a)
                ib = next_order.index(patch.block_id_b)
                next_order[ia], next_order[ib] = next_order[ib], next_order[ia]

    return next_ov, next_pal, next_order


def run_convergent_layout(
    renderer: TypstMasterRenderer,
    stage3_result: Stage3BatchResult,
    config: Optional[ConvergenceConfig] = None,
    vlm_critic_fn: Optional[Callable[[SpreadAuditPackage], ArtDirectionPatchSet]] = None,
    rerender_stem_fn: Optional[Callable[[Stage3BatchResult, Dict[str, str]], Stage3BatchResult]] = None,
) -> ConvergenceResult:
    """
    Executes the externalized K-pass Probe -> Optimize -> Verify fixed-point loop
    using TypstMasterRenderer, PyMuPDF line-split auditing, shortest-path DP
    pagination, contour backfill scheduling, and Tier-1/Tier-2 visual critics.
    Bypasses Typst's internal 5-pass ceiling with SHA-256 cycle detection.
    """
    cfg = config or ConvergenceConfig()
    active_s3 = stage3_result
    manifest_dicts = [b.model_dump() for b in active_s3.manifest.blocks]
    valid_ids = {str(b["id"]) for b in manifest_dicts}
    stem_ids = {b.id for b in active_s3.manifest.blocks if isinstance(b, StemPlotNode)}
    ir_paragraphs = extract_canonical_paragraph_texts(active_s3.manifest)

    layout_state: Dict[str, Any] = {
        "overrides": {},
        "block_order": [str(b["id"]) for b in manifest_dicts],
    }
    palette_overrides: Dict[str, str] = {}

    seen_hashes: Set[str] = {_state_fingerprint(layout_state, palette_overrides)}
    reader_break_ids: Set[str] = set()
    badness_history: List[float] = []

    best_output: Optional[TypstCompileOutput] = None
    best_state: Dict[str, Any] = layout_state
    best_palettes: Dict[str, str] = palette_overrides
    best_badness = float("inf")

    converged = False
    stop_reason = "max_outer_passes_reached"
    passes_executed = 0

    for pass_idx in range(cfg.max_outer_passes):
        passes_executed = pass_idx + 1
        compile_out = renderer.render(
            stage3_result=active_s3,
            layout_state=layout_state,
            archival_pdfa=False,
            collect_probes=True,
        )

        # 1. Sub-paragraph line-split & multi-line widow/orphan audit
        split_metrics = audit_paragraph_splits(
            pdf_bytes=compile_out.pdf_bytes,
            paragraph_bounds=compile_out.paragraph_bounds,
            ir_paragraphs=ir_paragraphs,
            col_width_pt=cfg.geometry.body_width_pt,
            body_top_pt=cfg.geometry.margin_top_pt,
        )
        split_defects = detect_split_defects(
            metrics=split_metrics,
            min_lines_per_side=cfg.min_lines_per_side,
            min_last_line_ratio=cfg.min_last_line_ratio,
        )

        # 2. Shortest-path DP chapter pagination cost & plan
        block_metrics = probes_to_block_metrics(compile_out.block_probes, active_s3.manifest.blocks)
        page_plans, dp_badness = solve_global_pagination(
            blocks=block_metrics,
            page_height_pt=cfg.geometry.body_height_pt,
        )
        reader_breaks = find_reader_group_breaks(
            active_s3.manifest.blocks, compile_out.block_probes, cfg.geometry
        )

        # 3. Tier-1 deterministic ink-collision & spread visual critics
        ink_defects = audit_ink_collisions(
            pdf_bytes=compile_out.pdf_bytes,
            figure_probes=compile_out.block_probes,
        )

        total_badness = round(
            dp_badness
            + 500.0 * len(split_defects)
            + 500.0 * len(reader_breaks)
            + 2000.0 * sum(d.colliding_words for d in ink_defects),
            3,
        )
        badness_history.append(total_badness)

        if total_badness < best_badness:
            best_badness = total_badness
            best_output = compile_out
            best_state = {
                "overrides": {k: dict(v) for k, v in layout_state["overrides"].items()},
                "block_order": list(layout_state["block_order"]),
            }
            best_palettes = dict(palette_overrides)

        # Group probes by page to evaluate facing spreads
        probes_by_page: Dict[int, List[Dict[str, Any]]] = {}
        probes_by_id: Dict[str, Dict[str, Any]] = {}
        for pr in compile_out.block_probes:
            pg = int(pr.get("page", 1))
            probes_by_page.setdefault(pg, []).append(pr)
            probes_by_id[str(pr["id"])] = pr

        max_page = max(probes_by_page.keys(), default=1)
        spreads: List[List[int]] = [[1]] if max_page >= 1 else []
        for p in range(2, max_page + 1, 2):
            spreads.append([p, p + 1] if p + 1 <= max_page else [p])

        next_overrides = {k: dict(v) for k, v in layout_state["overrides"].items()}
        next_palettes = dict(palette_overrides)
        next_order = list(layout_state["block_order"])

        # Apply Tier-1 spread critics & optional Tier-2 VLM critic on complex spreads
        pdf_doc = pymupdf.open(stream=compile_out.pdf_bytes, filetype="pdf") if vlm_critic_fn else None
        try:
            for s_idx, page_nums in enumerate(spreads):
                spread_figs = [
                    pr
                    for p in page_nums
                    for pr in probes_by_page.get(p, [])
                    if pr.get("kind") in ("stem_plot", "image")
                ]
                t1_patches = audit_spread_tier1(
                    page_numbers=page_nums,
                    geom=cfg.geometry,
                    figure_probes=spread_figs,
                    figure_telemetry=active_s3.figure_telemetry,
                )
                valid_t1 = validate_patch_set(t1_patches, valid_ids, stem_ids)
                next_overrides, next_palettes, next_order = _apply_patch_set(
                    valid_t1, next_overrides, next_palettes, next_order
                )

                is_complex = len(spread_figs) >= 2 or any(
                    f.get("wrap_mode") == "contour" for f in spread_figs
                )
                if is_complex and vlm_critic_fn is not None and pdf_doc is not None:
                    pngs = [
                        pdf_doc[p - 1].get_pixmap(dpi=cfg.vlm_render_dpi, alpha=False).tobytes("png")
                        for p in page_nums
                        if 1 <= p <= len(pdf_doc)
                    ]
                    pkg = SpreadAuditPackage(
                        spread_index=s_idx,
                        page_numbers=page_nums,
                        png_bytes_list=pngs,
                        figure_probes=spread_figs,
                    )
                    raw_vlm_patches = vlm_critic_fn(pkg)
                    valid_vlm = validate_patch_set(raw_vlm_patches, valid_ids, stem_ids)
                    next_overrides, next_palettes, next_order = _apply_patch_set(
                        valid_vlm, next_overrides, next_palettes, next_order
                    )
        finally:
            if pdf_doc is not None:
                pdf_doc.close()

        # 4. Cross-page contour backfill scheduling
        backfilled_order = schedule_contour_backfill(
            manifest_blocks=manifest_dicts,
            current_order=next_order,
            probes_by_id=probes_by_id,
            geom=cfg.geometry,
        )
        if backfilled_order is not None:
            next_order = backfilled_order

        # 5. Merge DP pagination & split-defect repairs
        next_overrides = merge_pagination_and_split_overrides(
            existing_overrides=next_overrides,
            blocks=block_metrics,
            page_plans=page_plans,
            split_defects=split_defects,
        )
        for block_id in reader_breaks:
            if not next_overrides.get(block_id, {}).get("page_break_before"):
                reader_break_ids.add(block_id)
            next_overrides.setdefault(block_id, {})["page_break_before"] = True
        split_break_ids = {d.block_id for d in split_defects if d.defect_type == "orphan_lines"}
        for block_id in find_redundant_reader_breaks(
            active_s3.manifest.blocks, compile_out.block_probes, cfg.geometry, sorted(reader_break_ids)
        ):
            if block_id in split_break_ids:
                continue
            next_overrides.setdefault(block_id, {}).pop("page_break_before", None)
            reader_break_ids.discard(block_id)

        # If a chart palette was overridden and a rerender hook was supplied, refresh Stage 2/3 assets
        if next_palettes != palette_overrides and rerender_stem_fn is not None:
            active_s3 = rerender_stem_fn(active_s3, next_palettes)

        next_state = {
            "overrides": next_overrides,
            "block_order": next_order,
        }
        fp = _state_fingerprint(next_state, next_palettes)
        prev_fp = _state_fingerprint(layout_state, palette_overrides)

        if fp == prev_fp:
            converged = True
            stop_reason = "fixed_point_reached"
            layout_state = next_state
            palette_overrides = next_palettes
            break

        if fp in seen_hashes:
            converged = True
            stop_reason = "cycle_detected_best_state_selected"
            break

        seen_hashes.add(fp)
        layout_state = next_state
        palette_overrides = next_palettes

    assert best_output is not None
    return ConvergenceResult(
        final_output=best_output,
        layout_state=best_state,
        palette_overrides=best_palettes,
        passes_executed=passes_executed,
        converged=converged,
        stop_reason=stop_reason,
        badness_history=badness_history,
    )
