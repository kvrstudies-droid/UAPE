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
from uape_layout.schema import ImageNode, StemPlotNode
from uape_layout.stage3_processor import Stage3BatchResult
from vision_critic import (
    AlignFlipPatch,
    ArtDirectionPatchSet,
    PaletteOverridePatch,
    SpreadAuditPackage,
    SwapBlocksPatch,
    VisualDefect,
    WidthScalePatch,
    audit_figure_fidelity,
    audit_ink_collisions,
    audit_pdf_text_geometry,
    audit_spread_tier1,
    audit_svg_masks,
    build_spread_audit_package,
    package_fingerprint,
    validate_patch_set,
)


@dataclass(frozen=True)
class ConvergenceConfig:
    max_outer_passes: int = 8
    min_lines_per_side: int = 2
    min_last_line_ratio: float = 0.22
    # Full-resolution evidence for the VLM. The old 108 DPI downscale made
    # 8pt labels ~12px and hid the incident class; 300 DPI is the floor.
    vlm_render_dpi: int = 300
    geometry: PageGeometrySpec = PageGeometrySpec()
    # CE-1.0.0 (ADR-0015): optional document colour tokens forwarded to
    # every renderer.render() in the K-pass loop.  None (default) keeps
    # the legacy master.typ literals — byte-identical default path.
    color_tokens: Optional[Any] = field(default=None, compare=False, hash=False)
    typography_profile: Optional[Any] = field(default=None, compare=False, hash=False)


@dataclass
class ConvergenceResult:
    final_output: TypstCompileOutput
    layout_state: Dict[str, Any]
    palette_overrides: Dict[str, str]
    passes_executed: int
    converged: bool
    stop_reason: str
    badness_history: List[float] = field(default_factory=list)
    visual_defects: List[VisualDefect] = field(default_factory=list)
    audit_trail: List[Dict[str, Any]] = field(default_factory=list)


def _state_fingerprint(
    layout_state: Dict[str, Any],
    palette_overrides: Dict[str, str],
    color_tokens: Optional[Any] = None,
    typography_profile: Optional[Any] = None,
) -> str:
    payload_obj: Dict[str, Any] = {
        "layout_state": layout_state,
        "palette_overrides": palette_overrides,
    }
    if color_tokens is not None:  # CE-1.0.0: tokens are part of render state
        payload_obj["color_tokens"] = color_tokens
    if typography_profile is not None:
        payload_obj["typography_profile"] = typography_profile
    payload = json.dumps(payload_obj, sort_keys=True)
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


def _figure_intent(
    stage3_result: Stage3BatchResult,
) -> Tuple[Dict[str, str], Dict[str, List[str]], Dict[str, str], Dict[str, List[str]]]:
    """Editable source, expected labels, intent, and PDF-text labels per figure.

    ``expected_labels`` (all source labels incl. internal vector labels) feeds
    the VLM package, which sees pixels. ``pdf_text_labels`` (captions only)
    feeds the deterministic PDF audit: Typst pathifies SVG-internal labels on
    embed, so they are not extractable as PDF text and must not be asserted
    there — they are covered by the renderer's label-lane geometry, the
    source mask audit, the figure-fidelity check, and VLM/baseline gates.
    """
    from urllib.parse import unquote

    source_by_figure: Dict[str, str] = {}
    expected_labels: Dict[str, List[str]] = {}
    figure_intents: Dict[str, str] = {}
    pdf_text_labels: Dict[str, List[str]] = {}
    for block in stage3_result.manifest.blocks:
        if isinstance(block, ImageNode):
            asset = block.asset_rel_path
            if asset.startswith("data:image/svg+xml,"):
                raw = asset.split(",", 1)[1]
                source_by_figure[block.id] = raw if raw.lstrip().startswith("<") else unquote(raw)
            else:
                source_by_figure[block.id] = asset
            labels = list(block.expected_labels)
            if block.caption:
                labels.append(block.caption)
            expected_labels[block.id] = labels
            if block.caption:
                pdf_text_labels[block.id] = [block.caption]
            intent_parts = [block.alt_text]
            if block.caption:
                intent_parts.append(f"Caption: {block.caption}")
            if block.fallback_summary:
                intent_parts.append(block.fallback_summary)
            figure_intents[block.id] = ". ".join(part for part in intent_parts if part)
        elif isinstance(block, StemPlotNode):
            source_by_figure[block.id] = block.code
            labels = []
            if block.caption:
                labels.append(block.caption)
            expected_labels[block.id] = labels
            if block.caption:
                pdf_text_labels[block.id] = [block.caption]
            figure_intents[block.id] = block.alt_text
    return source_by_figure, expected_labels, figure_intents, pdf_text_labels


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
    # CE-1.0.0: normalize ThemeTokens -> plain dict once, so every pass
    # (and the state fingerprint) sees identical serializable tokens.
    color_tokens = cfg.color_tokens
    if color_tokens is not None and not isinstance(color_tokens, dict):
        from uape_layout.color_engine import ThemeTokens as _CeThemeTokens

        if isinstance(color_tokens, _CeThemeTokens):
            color_tokens = color_tokens.to_typst_dict()
        else:
            raise ValueError(
                f"color_tokens must be ThemeTokens or dict, got {type(color_tokens).__name__}"
            )
    typography_profile = cfg.typography_profile
    if typography_profile is not None:
        from uape_layout.typography import TypographyProfile as _TypographyProfile

        if isinstance(typography_profile, _TypographyProfile):
            typography_profile = typography_profile.model_dump(mode="json")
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

    seen_hashes: Set[str] = {
        _state_fingerprint(layout_state, palette_overrides, color_tokens, typography_profile)
    }
    reader_break_ids: Set[str] = set()
    badness_history: List[float] = []

    best_output: Optional[TypstCompileOutput] = None
    best_state: Dict[str, Any] = layout_state
    best_palettes: Dict[str, str] = palette_overrides
    best_badness = float("inf")
    best_defects: List[VisualDefect] = []
    audit_trail: List[Dict[str, Any]] = []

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
            color_tokens=color_tokens,
            typography_profile=typography_profile,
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

        # 3b. Source-aware deterministic visual critic (the incident class):
        # clipped/overflowing text, container/page-edge violations, colliding
        # runs, tofu, silent substitution, low contrast, broken/blank
        # figures, missing caption text, downscale illegibility, opaque
        # masks, and source-vs-render figure fidelity.
        source_by_figure, expected_labels, figure_intents, pdf_text_labels = _figure_intent(active_s3)
        visual_defects = audit_pdf_text_geometry(
            pdf_bytes=compile_out.pdf_bytes,
            figure_probes=compile_out.block_probes,
            expected_labels=pdf_text_labels,
            dpi=cfg.vlm_render_dpi,
        )
        for figure_id, svg_text in source_by_figure.items():
            if svg_text.lstrip().startswith("<svg"):
                visual_defects.extend(audit_svg_masks(svg_text, figure_id=figure_id))
        visual_defects.extend(
            audit_figure_fidelity(
                pdf_bytes=compile_out.pdf_bytes,
                figure_probes=compile_out.block_probes,
                source_by_figure=source_by_figure,
                dpi=cfg.vlm_render_dpi,
            )
        )
        error_defects = [d for d in visual_defects if d.severity == "error"]
        warning_defects = [d for d in visual_defects if d.severity == "warning"]

        page_fill: Dict[int, float] = {}
        for pr in compile_out.block_probes:
            pg = int(pr.get("page", 1))
            page_fill[pg] = page_fill.get(pg, 0.0) + float(pr.get("height_pt", 0.0))
        max_pg_seen = max(page_fill.keys(), default=1)
        sparse_pages = sum(
            1 for pg in range(1, max_pg_seen)
            if page_fill.get(pg, 0.0) < 0.25 * cfg.geometry.body_height_pt
        )

        total_badness = round(
            dp_badness
            + 500.0 * len(split_defects)
            + 500.0 * len(reader_breaks)
            + 1000.0 * sparse_pages
            + 2000.0 * sum(d.colliding_words for d in ink_defects)
            + 5000.0 * len(error_defects)
            + 500.0 * len(warning_defects),
            3,
        )
        badness_history.append(total_badness)
        audit_trail.append(
            {
                "pass": pass_idx + 1,
                "badness": total_badness,
                "ink_collisions": sum(d.colliding_words for d in ink_defects),
                "visual_errors": len(error_defects),
                "visual_warnings": len(warning_defects),
                "defects": [d.model_dump(mode="json") for d in visual_defects],
            }
        )

        if total_badness < best_badness:
            best_badness = total_badness
            best_output = compile_out
            best_state = {
                "overrides": {k: dict(v) for k, v in layout_state["overrides"].items()},
                "block_order": list(layout_state["block_order"]),
            }
            best_palettes = dict(palette_overrides)
            best_defects = list(visual_defects)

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

        # Apply Tier-1 spread critics & optional Tier-2 VLM critic.
        # The VLM runs on every spread that contains a figure (not only
        # "complex" ones): a single-figure spread was exactly the incident
        # blind spot. The package carries editable source + expected labels
        # + full-resolution crops/tiles, never a lone 108 DPI downscale.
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

            if spread_figs and vlm_critic_fn is not None:
                pkg = build_spread_audit_package(
                    pdf_bytes=compile_out.pdf_bytes,
                    page_numbers=page_nums,
                    figure_probes=spread_figs,
                    spread_index=s_idx,
                    dpi=cfg.vlm_render_dpi,
                    source_by_figure=source_by_figure,
                    expected_labels=expected_labels,
                    figure_intents=figure_intents,
                )
                audit_trail.append(
                    {
                        "pass": pass_idx + 1,
                        "spread": s_idx,
                        "vlm_package_fingerprint": package_fingerprint(pkg),
                        "crops": len(pkg.figure_crops),
                        "tiles": len(pkg.figure_tiles),
                        "dpi": pkg.render_dpi,
                    }
                )
                raw_vlm_patches = vlm_critic_fn(pkg)
                valid_vlm = validate_patch_set(raw_vlm_patches, valid_ids, stem_ids)
                next_overrides, next_palettes, next_order = _apply_patch_set(
                    valid_vlm, next_overrides, next_palettes, next_order
                )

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

        # Clear any page_break_before that leaves the preceding page mostly empty (<25% body height used)
        page_used: Dict[int, float] = {}
        for pr in compile_out.block_probes:
            pg = int(pr["page"])
            page_used[pg] = page_used.get(pg, 0.0) + float(pr["height_pt"])
        min_page_fill = 0.25 * cfg.geometry.body_height_pt
        for pr in compile_out.block_probes:
            pg = int(pr["page"])
            bid = str(pr["id"])
            if pg > 1 and next_overrides.get(bid, {}).get("page_break_before"):
                if page_used.get(pg - 1, 0.0) < min_page_fill:
                    next_overrides[bid].pop("page_break_before", None)
                    reader_break_ids.discard(bid)

        # If a chart palette was overridden and a rerender hook was supplied, refresh Stage 2/3 assets
        if next_palettes != palette_overrides and rerender_stem_fn is not None:
            active_s3 = rerender_stem_fn(active_s3, next_palettes)

        next_state = {
            "overrides": next_overrides,
            "block_order": next_order,
        }
        fp = _state_fingerprint(next_state, next_palettes, color_tokens, typography_profile)
        prev_fp = _state_fingerprint(layout_state, palette_overrides, color_tokens, typography_profile)

        if fp == prev_fp:
            # A fixed point with error defects is not convergence: the
            # renderer (not the layout patches) owns the repair, so report
            # the defects instead of claiming success.
            if error_defects:
                converged = False
                stop_reason = "visual_defects_remain"
            else:
                converged = True
                stop_reason = "fixed_point_reached"
            layout_state = next_state
            palette_overrides = next_palettes
            break

        if fp in seen_hashes:
            converged = not error_defects
            stop_reason = (
                "visual_defects_remain" if error_defects else "cycle_detected_best_state_selected"
            )
            break

        seen_hashes.add(fp)
        layout_state = next_state
        palette_overrides = next_palettes

    assert best_output is not None
    if best_defects and any(d.severity == "error" for d in best_defects):
        converged = False
        if stop_reason in ("fixed_point_reached", "cycle_detected_best_state_selected"):
            stop_reason = "visual_defects_remain"
    return ConvergenceResult(
        final_output=best_output,
        layout_state=best_state,
        palette_overrides=best_palettes,
        passes_executed=passes_executed,
        converged=converged,
        stop_reason=stop_reason,
        badness_history=badness_history,
        visual_defects=best_defects,
        audit_trail=audit_trail,
    )
