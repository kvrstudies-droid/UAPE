import multiprocessing
import os
import pickle
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from convergence_engine import (
    ConvergenceConfig,
    ConvergenceResult,
    run_convergent_layout,
)
from typst_renderer import (
    TypstCompileOutput,
    TypstMasterRenderer,
    resolve_master_template,
)
from uape_layout.rendering_harness import FigurePolicy, figure_policy as validate_figure_policy
from uape_layout.schema import DiagnosticCalloutNode, DocumentBlock, DocumentManifest, HeadingNode, ImageNode, StemPlotNode
from uape_layout.stage3_processor import Stage3BatchResult, enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks
from vision_critic import ArtDirectionPatchSet, SpreadAuditPackage

DEFAULT_UNIVERSE_PACKAGES: Tuple[Tuple[str, str], ...] = (
    ("mitex", "0.2.8"),
    ("meander", "0.4.6"),
    ("wrap-it", "0.1.1"),
    ("hy-dro-gen", "0.1.1"),
)


@dataclass(frozen=True)
class ChapterExecutionSummary:
    chapter_id: str
    chapter_index: int
    block_count: int
    passes_executed: int
    converged: bool
    stop_reason: str
    final_badness: float
    elapsed_ms: float
    diagnostics: List[DiagnosticCalloutNode] = field(default_factory=list)
    visual_defects: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class BookBuildResult:
    output_pdf_path: Path
    final_compile: TypstCompileOutput
    merged_layout_state: Dict[str, Any]
    merged_palette_overrides: Dict[str, str]
    chapter_summaries: List[ChapterExecutionSummary]
    total_elapsed_ms: float
    diagnostics: List[DiagnosticCalloutNode] = field(default_factory=list)


# Worker-local persistent renderer keeping Typst's comemo cache and font tables warm
_WORKER_RENDERER: Optional[TypstMasterRenderer] = None
_WORKER_ROOT_DIR: Optional[Path] = None
_WORKER_CACHE_DIR: Optional[Path] = None
_WORKER_SANDBOX_MODE: str = "strict_bwrap"
_WORKER_FIGURE_POLICY: FigurePolicy = "auto"


def _init_chapter_worker(
    template_path_str: str,
    typst_root_str: str,
    cache_dir_str: str,
    font_path_strs: Optional[List[str]],
    ignore_system_fonts: bool,
    package_path_str: Optional[str],
    sandbox_mode: str,
    figure_policy: FigurePolicy = "auto",
) -> None:
    global _WORKER_RENDERER, _WORKER_ROOT_DIR, _WORKER_CACHE_DIR, _WORKER_SANDBOX_MODE, _WORKER_FIGURE_POLICY
    _WORKER_ROOT_DIR = Path(typst_root_str)
    _WORKER_CACHE_DIR = Path(cache_dir_str)
    _WORKER_SANDBOX_MODE = sandbox_mode
    _WORKER_FIGURE_POLICY = validate_figure_policy(figure_policy)
    _WORKER_RENDERER = TypstMasterRenderer(
        template_path=Path(template_path_str),
        typst_root_dir=_WORKER_ROOT_DIR,
        font_paths=None if font_path_strs is None else [Path(p) for p in font_path_strs],
        ignore_system_fonts=ignore_system_fonts,
        package_path=Path(package_path_str) if package_path_str else None,
        figure_policy=_WORKER_FIGURE_POLICY,
    )


def _worker_rerender_stem(
    current_s3: Stage3BatchResult,
    palette_overrides: Dict[str, str],
) -> Stage3BatchResult:
    if _WORKER_ROOT_DIR is None or _WORKER_CACHE_DIR is None:
        raise RuntimeError("Worker directories were not initialized.")
    policy = SandboxPolicy(mode=_WORKER_SANDBOX_MODE)  # type: ignore[arg-type]
    s2 = render_stem_blocks(
        manifest=current_s3.manifest,
        typst_root_dir=_WORKER_ROOT_DIR,
        cache_dir=_WORKER_CACHE_DIR,
        policy=policy,
        palette_overrides=palette_overrides,
    )
    return enrich_manifest_geometry(
        stage2_result=s2,
        typst_root_dir=_WORKER_ROOT_DIR,
        cache_dir=_WORKER_CACHE_DIR,
    )


def _run_single_chapter_task(
    chapter_index: int,
    chapter_id: str,
    chapter_manifest_json: str,
    config_dict: Dict[str, Any],
    vlm_critic_fn: Optional[Callable[[SpreadAuditPackage], ArtDirectionPatchSet]] = None,
) -> Tuple[int, Dict[str, Any], Dict[str, str], ChapterExecutionSummary]:
    if _WORKER_RENDERER is None or _WORKER_ROOT_DIR is None or _WORKER_CACHE_DIR is None:
        raise RuntimeError("Worker TypstMasterRenderer was not initialized.")

    t0 = time.perf_counter()
    ch_manifest = DocumentManifest.model_validate_json(chapter_manifest_json)
    policy = SandboxPolicy(mode=_WORKER_SANDBOX_MODE)  # type: ignore[arg-type]

    s2 = render_stem_blocks(
        manifest=ch_manifest,
        typst_root_dir=_WORKER_ROOT_DIR,
        cache_dir=_WORKER_CACHE_DIR,
        policy=policy,
    )
    s3 = enrich_manifest_geometry(
        stage2_result=s2,
        typst_root_dir=_WORKER_ROOT_DIR,
        cache_dir=_WORKER_CACHE_DIR,
    )

    from pagination_dp import PageGeometrySpec
    from uape_layout.design_engine_geometry import resolve_page_geometry

    geom = resolve_page_geometry(ch_manifest.page_preset or "a4")
    geom_spec = PageGeometrySpec(
        page_width_pt=geom.trim_w_pt,
        page_height_pt=geom.trim_h_pt,
        margin_top_pt=geom.margin_top_pt,
        margin_bottom_pt=geom.margin_bottom_pt,
        margin_left_pt=geom.margin_left_pt,
        margin_right_pt=geom.margin_right_pt,
    )

    conv_cfg = ConvergenceConfig(
        max_outer_passes=int(config_dict.get("max_outer_passes", 4)),
        min_lines_per_side=int(config_dict.get("min_lines_per_side", 2)),
        min_last_line_ratio=float(config_dict.get("min_last_line_ratio", 0.22)),
        vlm_render_dpi=int(config_dict.get("vlm_render_dpi", 300)),
        geometry=geom_spec,
        color_tokens=config_dict.get("color_tokens"),  # CE-1.0.0 (ADR-0015)
        typography_profile=config_dict.get("typography_profile"),
    )

    conv: ConvergenceResult = run_convergent_layout(
        renderer=_WORKER_RENDERER,
        stage3_result=s3,
        config=conv_cfg,
        vlm_critic_fn=vlm_critic_fn,
        rerender_stem_fn=_worker_rerender_stem,
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    final_badness = conv.badness_history[-1] if conv.badness_history else 0.0
    diagnostics = list(s3.diagnostics)
    for diag in [*conv.final_output.diagnostics, *(block for block in s3.manifest.blocks if isinstance(block, DiagnosticCalloutNode))]:
        if all(item.id != diag.id for item in diagnostics):
            diagnostics.append(diag)
    summary = ChapterExecutionSummary(
        chapter_id=chapter_id,
        chapter_index=chapter_index,
        block_count=len(ch_manifest.blocks),
        passes_executed=conv.passes_executed,
        converged=conv.converged,
        stop_reason=conv.stop_reason,
        final_badness=final_badness,
        elapsed_ms=elapsed_ms,
        diagnostics=diagnostics,
        visual_defects=[d.model_dump(mode="json") for d in conv.visual_defects],
    )
    return chapter_index, conv.layout_state, conv.palette_overrides, summary


def partition_manifest_into_chapters(
    manifest: DocumentManifest,
    split_heading_level: int = 1,
) -> List[Tuple[str, DocumentManifest]]:
    """
    Splits `manifest` into independent chapter sub-manifests whenever a HeadingNode
    with `level <= split_heading_level` is encountered (after the first block).
    """
    if not manifest.blocks:
        return [("ch_000", manifest)]

    chapters: List[Tuple[str, DocumentManifest]] = []
    current_blocks: List[DocumentBlock] = []
    ch_idx = 0

    for block in manifest.blocks:
        if (
            isinstance(block, HeadingNode)
            and block.level <= split_heading_level
            and len(current_blocks) > 0
        ):
            ch_id = f"ch_{ch_idx:03d}"
            chapters.append(
                (
                    ch_id,
                    manifest.model_copy(update={"blocks": current_blocks}),
                )
            )
            ch_idx += 1
            current_blocks = [block]
        else:
            current_blocks.append(block)

    if current_blocks:
        ch_id = f"ch_{ch_idx:03d}"
        chapters.append(
            (
                ch_id,
                manifest.model_copy(update={"blocks": current_blocks}),
            )
        )

    return chapters


def _locate_host_typst_package_cache() -> Optional[Path]:
    """
    Locates the bundled or platform's default Typst package cache directory if present.
    """
    from uape_layout.resources import is_frozen, resolve_data_path

    candidates: List[Path] = []
    if is_frozen():
        candidates.append(resolve_data_path("vendor_typst_packages"))
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.append(Path(local_app) / "typst" / "packages")
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Caches" / "typst" / "packages")
    else:
        xdg_cache = os.environ.get("XDG_CACHE_HOME")
        if xdg_cache:
            candidates.append(Path(xdg_cache) / "typst" / "packages")
        candidates.append(Path.home() / ".cache" / "typst" / "packages")
    if not is_frozen():
        candidates.append(resolve_data_path("vendor_typst_packages"))

    for cand in candidates:
        if cand.is_dir():
            return cand
    return None


def vendor_typst_packages(
    target_package_dir: Path,
    packages: Sequence[Tuple[str, str]] = DEFAULT_UNIVERSE_PACKAGES,
    source_package_dir: Optional[Path] = None,
) -> Dict[str, Path]:
    """
    Copies pinned @preview/<name>:<version> Typst Universe packages from the host
    cache into `target_package_dir/preview/<name>/<version>` so offline air-gapped
    compilations succeed via `package_path=target_package_dir`.
    """
    target_root = target_package_dir.resolve()
    src_root = source_package_dir.resolve() if source_package_dir else _locate_host_typst_package_cache()
    vendored: Dict[str, Path] = {}

    for pkg_name, pkg_version in packages:
        dest = target_root / "preview" / pkg_name / pkg_version
        if dest.is_dir():
            vendored[f"{pkg_name}:{pkg_version}"] = dest
            continue
        if src_root is not None:
            src = src_root / "preview" / pkg_name / pkg_version
            if src.is_dir():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(src, dest)
                vendored[f"{pkg_name}:{pkg_version}"] = dest

    return vendored


def build_archival_book(
    manifest: DocumentManifest,
    template_path: Optional[Path] = None,
    typst_root_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    output_pdf_path: Optional[Path] = None,
    font_paths: Optional[List[Path]] = None,
    ignore_system_fonts: bool = True,
    package_path: Optional[Path] = None,
    sandbox_mode: str = "strict_bwrap",
    max_workers: int = 4,
    max_outer_passes: int = 4,
    split_heading_level: int = 1,
    archival_pdfa: bool = True,
    vlm_critic_fn: Optional[Callable[[SpreadAuditPackage], ArtDirectionPatchSet]] = None,
    figure_policy: FigurePolicy = "auto",
    raise_on_figure_diagnostics: bool = False,
    color_tokens: Optional[Any] = None,
    layout_state: Optional[Dict[str, Any]] = None,
    typography_profile: Optional[Any] = None,
    mcq_mode: Optional[str] = None,
    header_footer: Optional[Any] = None,
) -> BookBuildResult:
    """
    Executes the full Stage 1 -> Stage 6 production build pipeline:
      1. Partitions `manifest` at chapter boundaries.
      2. Optimizes each chapter in parallel using persistent TypstMasterRenderer
         workers (Stages 2, 3, 4A, and 5).
      3. Merges converged per-chapter `layout_state` and `palette_overrides`,
         inserting clean chapter page breaks for chapters >= 1 so intra-chapter
         pagination remains invariant.
      4. Runs one final book-wide archival PDF/A-2u compilation pass.
    Omit template_path to resolve master.typ from the checkout or installed wheel.
    Omitted working paths default to output/typst_root, .cache/uape and
    output/final_book.pdf relative to the caller's working directory.
    """
    t_start = time.perf_counter()
    figure_policy = validate_figure_policy(figure_policy)
    tpl_path = resolve_master_template(template_path)
    root_dir = Path(typst_root_dir if typst_root_dir is not None else "output/typst_root").resolve()
    c_dir = Path(cache_dir if cache_dir is not None else ".cache/uape").resolve()
    out_pdf = Path(output_pdf_path if output_pdf_path is not None else "output/final_book.pdf").resolve()
    root_dir.mkdir(parents=True, exist_ok=True)
    c_dir.mkdir(parents=True, exist_ok=True)

    chapters = partition_manifest_into_chapters(manifest, split_heading_level=split_heading_level)
    # None means "renderer default" (vendored fonts/ inventory); an explicit
    # list — including empty — is passed through verbatim (R-FA-7.2).
    font_strs = None if font_paths is None else [str(p.resolve()) for p in font_paths]
    pkg_str = str(package_path.resolve()) if package_path else None
    # CE-1.0.0: normalize once so chapter workers (spawned, picklable
    # dict) and the final book-wide render share identical tokens.
    _book_color_tokens: Optional[Dict[str, str]] = None
    if color_tokens is not None:
        from uape_layout.color_engine import ThemeTokens as _CeThemeTokens

        if isinstance(color_tokens, _CeThemeTokens):
            _book_color_tokens = color_tokens.to_typst_dict()
        elif isinstance(color_tokens, dict):
            _book_color_tokens = {str(k): str(v) for k, v in color_tokens.items()}
        else:
            raise ValueError(
                f"color_tokens must be ThemeTokens or dict, got {type(color_tokens).__name__}"
            )
    _book_typography_profile: Optional[Any] = typography_profile
    if _book_typography_profile is not None:
        from uape_layout.typography import TypographyProfile as _TypographyProfile

        if isinstance(_book_typography_profile, _TypographyProfile):
            _book_typography_profile = _book_typography_profile.model_dump(mode="json")
    cfg_dict = {
        "max_outer_passes": max_outer_passes,
        "min_lines_per_side": 2,
        "min_last_line_ratio": 0.22,
        "vlm_render_dpi": 300,
        "color_tokens": _book_color_tokens,
        "typography_profile": _book_typography_profile,
    }

    chapter_outputs: Dict[int, Tuple[Dict[str, Any], Dict[str, str], ChapterExecutionSummary]] = {}

    if len(chapters) <= 1 or max_workers <= 1:
        _init_chapter_worker(
            str(tpl_path),
            str(root_dir),
            str(c_dir),
            font_strs,
            ignore_system_fonts,
            pkg_str,
            sandbox_mode,
            figure_policy,
        )
        for idx, (ch_id, ch_manifest) in enumerate(chapters):
            res_tuple = _run_single_chapter_task(
                idx,
                ch_id,
                ch_manifest.model_dump_json(),
                cfg_dict,
                vlm_critic_fn,
            )
            chapter_outputs[idx] = (res_tuple[1], res_tuple[2], res_tuple[3])
    else:
        worker_count = min(max_workers, len(chapters))
        if vlm_critic_fn is not None:
            try:
                pickle.dumps(vlm_critic_fn)
            except (AttributeError, TypeError, pickle.PicklingError) as exc:
                raise ValueError(
                    "Parallel chapter workers require a picklable vlm_critic_fn; "
                    "use a module-level callable or max_workers=1."
                ) from exc
        # Spawn fresh interpreters: fork can inherit locked native Typst/BLAS state
        # after a prior compilation in the parent process.
        with ProcessPoolExecutor(
            max_workers=worker_count,
            mp_context=multiprocessing.get_context("spawn"),
            initializer=_init_chapter_worker,
            initargs=(
                str(tpl_path),
                str(root_dir),
                str(c_dir),
                font_strs,
                ignore_system_fonts,
                pkg_str,
                sandbox_mode,
                figure_policy,
            ),
        ) as pool:
            futures = [
                pool.submit(
                    _run_single_chapter_task,
                    idx,
                    ch_id,
                    ch_manifest.model_dump_json(),
                    cfg_dict,
                    vlm_critic_fn,
                )
                for idx, (ch_id, ch_manifest) in enumerate(chapters)
            ]
            for fut in as_completed(futures):
                c_idx, l_state, p_ov, summ = fut.result()
                chapter_outputs[c_idx] = (l_state, p_ov, summ)

    # Merge converged per-chapter states in strict chapter order
    merged_overrides: Dict[str, Dict[str, Any]] = {}
    merged_block_order: List[str] = []
    merged_palettes: Dict[str, str] = {}
    summaries: List[ChapterExecutionSummary] = []
    chapter_diagnostics: List[DiagnosticCalloutNode] = []

    for idx in range(len(chapters)):
        l_state, p_ov, summ = chapter_outputs[idx]
        summaries.append(summ)
        for diag in summ.diagnostics:
            if all(item.id != diag.id for item in chapter_diagnostics):
                chapter_diagnostics.append(diag)
        ch_overrides = l_state.get("overrides", {})
        for bid, ov in ch_overrides.items():
            merged_overrides[str(bid)] = dict(ov)
        merged_palettes.update(p_ov)

        ch_order = [str(bid) for bid in l_state.get("block_order", [])]
        if idx > 0 and ch_order:
            # Start each subsequent chapter on a clean page so chapter-local DP breaks hold
            merged_overrides.setdefault(ch_order[0], {})["page_break_before"] = True
        merged_block_order.extend(ch_order)

    if layout_state:
        for bid, ov in (layout_state.get("overrides") or {}).items():
            merged_overrides.setdefault(str(bid), {}).update(dict(ov))
    merged_layout_state: Dict[str, Any] = {
        "overrides": merged_overrides,
        "block_order": merged_block_order,
    }
    if layout_state:
        for k, v in layout_state.items():
            if k not in ("overrides", "block_order"):
                merged_layout_state[k] = v

    # Final book-wide Stage 2 + Stage 3 asset refresh (applying any converged palette overrides)
    policy = SandboxPolicy(mode=sandbox_mode)  # type: ignore[arg-type]
    final_s2 = render_stem_blocks(
        manifest=manifest,
        typst_root_dir=root_dir,
        cache_dir=c_dir,
        policy=policy,
        palette_overrides=merged_palettes,
    )
    final_s3 = enrich_manifest_geometry(
        stage2_result=final_s2,
        typst_root_dir=root_dir,
        cache_dir=c_dir,
    )

    diagnostics = list(final_s3.diagnostics)
    for diag in chapter_diagnostics:
        if all(item.id != diag.id for item in diagnostics):
            diagnostics.append(diag)
    for block in final_s3.manifest.blocks:
        if isinstance(block, DiagnosticCalloutNode) and all(item.id != block.id for item in diagnostics):
            diagnostics.append(block)
    if raise_on_figure_diagnostics and diagnostics:
        raise RuntimeError("Figure diagnostics were produced: " + "; ".join(item.summary for item in diagnostics))

    final_renderer = TypstMasterRenderer(
        template_path=tpl_path,
        typst_root_dir=root_dir,
        font_paths=font_paths,
        ignore_system_fonts=ignore_system_fonts,
        package_path=package_path,
        figure_policy="strict" if raise_on_figure_diagnostics else figure_policy,
    )
    final_compile = final_renderer.render(
        stage3_result=final_s3,
        output_pdf_path=out_pdf,
        layout_state=merged_layout_state,
        archival_pdfa=archival_pdfa,
        collect_probes=any(isinstance(block, (ImageNode, StemPlotNode)) for block in final_s3.manifest.blocks),
        color_tokens=_book_color_tokens,
        typography_profile=_book_typography_profile,
        mcq_mode=mcq_mode,
        header_footer=header_footer,
    )

    for diag in final_compile.diagnostics:
        if all(item.id != diag.id for item in diagnostics):
            diagnostics.append(diag)
    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    return BookBuildResult(
        output_pdf_path=out_pdf,
        final_compile=final_compile,
        merged_layout_state=merged_layout_state,
        merged_palette_overrides=merged_palettes,
        chapter_summaries=summaries,
        total_elapsed_ms=total_ms,
        diagnostics=diagnostics,
    )
