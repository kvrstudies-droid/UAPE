import json
import logging
import shutil
import sysconfig
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import typst

logger = logging.getLogger(__name__)

from uape_layout.font_assurance import _resolve_fonts_dir, load_manifest
from uape_layout.font_metrics import measure_shaped_span_em
from uape_layout.line_spacing_audit import audit_rendered_line_spacing
from uape_layout.rendering_harness import FigureOutputError, FigurePolicy, audit_pdf_figures, figure_fallback_blocks, figure_policy as validate_figure_policy, log_figure_failure
from uape_layout.schema import DiagnosticCalloutNode, DocumentManifest, ImageNode, StemPlotNode
from uape_layout.stage3_processor import Stage3BatchResult
from uape_layout.typography import (
    _DENSE_TELUGU_CONJUNCT_RE,
    _iter_manifest_texts,
    count_dense_telugu_conjuncts,
    manifest_has_telugu,
    resolve_typography_profile,
)
from uape_layout.typst_preflight import audit_text_font_coverage, audit_typst_warnings, manifest_texts

EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)


def _measure_manifest_shaped_span_em(manifest: DocumentManifest) -> Optional[float]:
    """Tier 1 pre-render uharfbuzz shaping of dense Telugu conjuncts in ``manifest``."""
    conjuncts = sorted(
        {
            match
            for text in _iter_manifest_texts(manifest)
            for match in _DENSE_TELUGU_CONJUNCT_RE.findall(text)
        }
    )
    if not conjuncts:
        return None
    fonts_dir = _resolve_fonts_dir()
    font_manifest, issues = load_manifest(fonts_dir / "manifest.json")
    if font_manifest is None or issues:
        return None

    active_families = {
        fam
        for fam in (
            manifest.font_primary_te,
            manifest.font_sans_te,
            None if (manifest.font_primary_te or manifest.font_sans_te) else "Noto Sans Telugu",
        )
        if fam
    }
    max_span: Optional[float] = None
    for entry in font_manifest.fonts:
        if entry.family not in active_families:
            continue
        ttf_path = fonts_dir / entry.file
        if not ttf_path.is_file():
            continue
        span = measure_shaped_span_em(ttf_path, conjuncts)
        if span is not None:
            max_span = span if max_span is None else max(max_span, span)
    return max_span


def resolve_master_template(template_path: Optional[Path] = None) -> Path:
    """Resolve an explicit template or the bundled wheel/checkout default."""
    if template_path is not None:
        return Path(template_path).resolve()

    from uape_layout.resources import is_frozen, resolve_data_path

    if is_frozen():
        candidates: tuple[Path, ...] = (resolve_data_path("master.typ"),)
    else:
        candidates = (
            resolve_data_path("master.typ"),
            Path(__file__).resolve().parent / "master.typ",
            Path(sysconfig.get_path("data")) / "share" / "uape_layout" / "master.typ",
        )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Bundled master.typ not found; pass template_path explicitly or reinstall the wheel."
    )


@dataclass(frozen=True)
class TypstCompileOutput:
    pdf_bytes: bytes
    pdf_path: Optional[Path]
    block_probes: List[Dict[str, Any]]
    paragraph_bounds: List[Dict[str, Any]]
    diagnostics: List[DiagnosticCalloutNode] = field(default_factory=list)
    compile_passes: int = 1
    line_spacing_audit: Optional[Dict[str, Any]] = None
    whitespace_audit: Optional[Dict[str, Any]] = None


class TypstMasterRenderer:
    """
    Wraps typst.Compiler (typst >= 0.15.2) to render Stage3BatchResult via master.typ.
    Stages master.typ inside typst_root_dir, passes serialized JSON via sys_inputs,
    queries <probe> and <p_bound> markers against the memoized compilation state,
    and optionally emits ISO 19005-2 PDF/A-2u output.
    """

    def __init__(
        self,
        template_path: Optional[Path] = None,
        typst_root_dir: Optional[Path] = None,
        font_paths: Optional[List[Path]] = None,
        ignore_system_fonts: bool = True,
        package_path: Optional[Path] = None,
        figure_policy: FigurePolicy = "strict",
        fail_on_warnings: bool = True,
        check_font_coverage: bool = True,
    ) -> None:
        from uape_layout.font_assurance import FONTS_DIR

        self.figure_policy = validate_figure_policy(figure_policy)
        # Typst exits 0 on warnings; fail closed so unknown-font and other
        # warnings cannot ship silently (there is no --strict/deny-warnings
        # flag in the pinned compiler; warnings are enforced here).
        self.fail_on_warnings = fail_on_warnings
        self.check_font_coverage = check_font_coverage
        # FA-1.0.0 R-FA-7.1/7.2: default to the vendored font inventory plus
        # matplotlib's bundled DejaVu (the manifest's figure_latin source) and
        # ignore OS fonts so builds are machine-independent. An explicit
        # font_paths (including []) is honored verbatim — negative controls
        # rely on passing an empty list.
        if font_paths is None:
            import matplotlib

            candidates = [FONTS_DIR, Path(matplotlib.get_data_path()) / "fonts" / "ttf"]
            effective_font_paths = [p for p in candidates if p.exists()]
        else:
            effective_font_paths = font_paths
        self.font_paths = [Path(p).resolve() for p in effective_font_paths]
        self.ignore_system_fonts = ignore_system_fonts
        self.template_path = resolve_master_template(template_path)
        self.typst_root = Path(typst_root_dir if typst_root_dir is not None else "output/typst_root").resolve()
        self.typst_root.mkdir(parents=True, exist_ok=True)

        self.staged_template = self.typst_root / "master.typ"
        if self.template_path != self.staged_template:
            shutil.copy2(self.template_path, self.staged_template)

        self.compiler = typst.Compiler(
            root=str(self.typst_root),
            font_paths=[str(p.resolve()) for p in self.font_paths],
            ignore_system_fonts=ignore_system_fonts,
            package_path=str(package_path.resolve()) if package_path else None,
            package_cache_path=str(package_path.resolve()) if package_path else None,
        )

    def render(
        self,
        stage3_result: Stage3BatchResult,
        output_pdf_path: Optional[Path] = None,
        layout_state: Optional[Dict[str, Any]] = None,
        archival_pdfa: bool = False,
        collect_probes: bool = True,
        figure_policy: Optional[FigurePolicy] = None,
        color_tokens: Optional[Any] = None,
        typography_profile: Optional[Any] = None,
        proof_mode: bool = False,
        normalize_whitespace: bool = False,
        mcq_mode: Optional[str] = None,
        header_footer: Optional[Any] = None,
    ) -> TypstCompileOutput:
        policy = validate_figure_policy(figure_policy) if figure_policy is not None else self.figure_policy
        manifest: DocumentManifest = stage3_result.manifest
        if normalize_whitespace:
            from uape_layout.whitespace import normalize_ir_whitespace

            manifest = manifest.model_copy(
                update={"blocks": normalize_ir_whitespace(manifest.blocks)}
            )
        sys_inputs: Dict[str, str] = {
            "ir_json": manifest.model_dump_json(),
            "doc_title": manifest.doc_title,
            "layout_state": json.dumps(layout_state, ensure_ascii=False)
            if layout_state is not None
            else "",
        }
        if header_footer is not None:
            from uape_layout.header_footer_slots import HeaderFooterSpec

            hf_obj = (
                header_footer
                if isinstance(header_footer, HeaderFooterSpec)
                else HeaderFooterSpec.model_validate(header_footer)
            )
            sys_inputs["header_footer"] = json.dumps(
                hf_obj.to_typst_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
        if mcq_mode in ("practice", "end_key", "article_key"):
            sys_inputs["mcq_mode"] = mcq_mode
        elif mcq_mode is not None and mcq_mode != "keyed":
            raise ValueError(f"Unknown mcq_mode {mcq_mode!r}; expected 'keyed', 'practice', 'end_key', or 'article_key'")
        has_te = manifest_has_telugu(manifest) if typography_profile is not None else False
        conjunct_count = (
            count_dense_telugu_conjuncts(manifest)
            if typography_profile is not None
            else 0
        )
        shaped_override = (
            _measure_manifest_shaped_span_em(manifest)
            if (typography_profile is not None and has_te and conjunct_count > 0)
            else None
        )
        page_preset = (manifest.page_preset or "").strip().lower()
        has_ade = bool(layout_state and layout_state.get("ade_plan") is not None)
        body_pt = (
            9.5
            if page_preset in ("a6", "mobile")
            else (10.0 if (page_preset == "a5" and has_ade) else 11.0)
        )
        resolved_typography = resolve_typography_profile(
            typography_profile,
            default_lang=manifest.default_lang,
            page_preset=manifest.page_preset,
            has_telugu=has_te,
            font_primary_te=manifest.font_primary_te,
            font_sans_te=manifest.font_sans_te,
            body_size_pt=body_pt,
            shaped_span_override_em=shaped_override,
        )
        if resolved_typography is not None:
            sys_inputs["typography_profile"] = json.dumps(
                resolved_typography, sort_keys=True, separators=(",", ":")
            )
        # CE-1.0.0 (ADR-0015): colour tokens are opt-in, exactly like
        # layout_state.  When color_tokens is None no sys_input is added
        # and master.typ uses its frozen legacy literals — the default
        # render stays byte-identical.  When supplied (ThemeTokens or a
        # plain dict of '#RRGGBB' scalars) values are engine-validated
        # here and fail closed before any compile.
        if color_tokens is not None:
            from uape_layout.color_engine import (
                ColorEngineError,
                ThemeTokens,
                audit_theme,
                normalize_hex,
            )

            if isinstance(color_tokens, ThemeTokens):
                # CE-1.0.0 (PR #73 fix #2): a structured theme must pass
                # the engine audit (incl. ink-on-tint legibility on both
                # papers) before it may reach the template.  Plain dicts
                # are the caller's responsibility (hex-validated below).
                audit = audit_theme(color_tokens)
                if not audit["ok"]:
                    raise FigureOutputError(
                        f"color_tokens theme failed CE audit: {audit['errors']}"
                    )
                token_dict = color_tokens.to_typst_dict()
            elif isinstance(color_tokens, dict):
                token_dict = dict(color_tokens)
            else:
                raise FigureOutputError(
                    f"color_tokens must be ThemeTokens or dict, got {type(color_tokens).__name__}"
                )
            try:
                token_dict = {str(k): normalize_hex(str(v)) for k, v in token_dict.items()}
            except ColorEngineError as exc:
                raise FigureOutputError(f"invalid color_tokens: {exc}") from exc
            sys_inputs["color_tokens"] = json.dumps(token_dict, sort_keys=True, separators=(",", ":"))

        compile_kwargs: Dict[str, Any] = {
            "input": str(self.staged_template),
            "format": "pdf",
            "sys_inputs": sys_inputs,
            "timestamp": EPOCH_ZERO,
        }
        if archival_pdfa:
            compile_kwargs["pdf_standards"] = ["a-2u"]

        if self.check_font_coverage:
            coverage_issues = audit_text_font_coverage(
                manifest_texts(manifest.blocks),
                self.font_paths,
                self.ignore_system_fonts,
            )
            coverage_errors = [issue for issue in coverage_issues if issue.severity == "error"]
            if coverage_errors:
                raise FigureOutputError(
                    "Font coverage preflight failed: "
                    + "; ".join(f"{issue.code}: {issue.detail}" for issue in coverage_errors)
                )

        if resolved_typography is not None:
            leading_explicit = bool(resolved_typography.get("leading_explicit", False))
            metrics_audit = resolved_typography.get("metrics_audit") or {}
            seed_margin = float(metrics_audit.get("seed_em", 0.0)) - float(
                metrics_audit.get("collision_leading_em", 0.0)
            )
            is_telugu = resolved_typography.get("preset") == "telugu_book" or (
                resolved_typography.get("preset") != "english_default" and has_te
            )
            run_tier2 = bool(
                proof_mode
                or (
                    not leading_explicit
                    and is_telugu
                    and (conjunct_count > 0 or seed_margin < 0.18)
                )
            )
        else:
            leading_explicit = False
            run_tier2 = False

        compile_passes = 0
        line_spacing_audit_dict: Optional[Dict[str, Any]] = None
        if not run_tier2:
            pdf_bytes, warnings = self.compiler.compile_with_warnings(**compile_kwargs)
            compile_passes = 1
            warning_issues = audit_typst_warnings(warnings)
            if self.fail_on_warnings and warning_issues:
                raise FigureOutputError(
                    "Typst preflight failed: "
                    + "; ".join(f"{issue.code}: {issue.detail}" for issue in warning_issues)
                )
        else:
            assert resolved_typography is not None
            initial_leading = float(resolved_typography["leading_em"])
            max_leading = round(min(1.45, initial_leading + 0.20), 4)
            spacing_audit = None
            for pass_idx in range(3):
                sys_inputs["typography_profile"] = json.dumps(
                    resolved_typography, sort_keys=True, separators=(",", ":")
                )
                pdf_bytes, warnings = self.compiler.compile_with_warnings(**compile_kwargs)
                compile_passes = pass_idx + 1
                warning_issues = audit_typst_warnings(warnings)
                if self.fail_on_warnings and warning_issues:
                    raise FigureOutputError(
                        "Typst preflight failed: "
                        + "; ".join(f"{issue.code}: {issue.detail}" for issue in warning_issues)
                    )
                hhea_span_em = float(resolved_typography["metrics_audit"]["hhea_span_em"])
                expected_step_pt = (
                    hhea_span_em + float(resolved_typography["leading_em"])
                ) * body_pt
                spacing_audit = audit_rendered_line_spacing(
                    pdf_bytes,
                    expected_step_pt=expected_step_pt,
                    expected_size_pt=body_pt,
                    include_pixmap=proof_mode,
                )
                line_spacing_audit_dict = spacing_audit.model_dump()
                if spacing_audit.ink_overlap_count == 0 and spacing_audit.tight_pairs == 0:
                    break
                if leading_explicit or pass_idx >= 2:
                    break
                current_leading = float(resolved_typography["leading_em"])
                next_leading = round(current_leading + 0.05, 4)
                if next_leading > max_leading or next_leading <= current_leading:
                    break
                resolved_typography = {**resolved_typography, "leading_em": next_leading}

            if spacing_audit is not None and (
                spacing_audit.ink_overlap_count > 0
                or spacing_audit.tight_pairs > 0
                or spacing_audit.baseline_variance_pt >= 0.5
            ):
                logger.warning(
                    "Tier 2 line-spacing convergence exited after %d pass(es) with "
                    "ink_overlap_count=%d, tight_pairs=%d, baseline_variance_pt=%.4f "
                    "(leading_em=%.4f, leading_explicit=%s)",
                    compile_passes,
                    spacing_audit.ink_overlap_count,
                    spacing_audit.tight_pairs,
                    spacing_audit.baseline_variance_pt,
                    float(resolved_typography["leading_em"]),
                    leading_explicit,
                )

        has_figures = any(isinstance(block, (ImageNode, StemPlotNode)) for block in manifest.blocks)
        block_probes: List[Dict[str, Any]] = []
        paragraph_bounds: List[Dict[str, Any]] = []
        if collect_probes or has_figures:
            raw_probes = self.compiler.query(selector="<probe>", field="value")
            block_probes = json.loads(raw_probes)
        if has_figures:
            issues = audit_pdf_figures(pdf_bytes, manifest.blocks, block_probes)
            if issues:
                error = FigureOutputError("; ".join(f"{issue.external_id or issue.figure_id}: {issue.code}: {issue.detail}" for issue in issues))
                if policy == "strict":
                    raise error
                failed = {issue.figure_id for issue in issues}
                replacements: Dict[str, List[Any]] = {}
                diagnostics = list(stage3_result.diagnostics)
                for block in manifest.blocks:
                    if block.id not in failed:
                        continue
                    if not isinstance(block, (ImageNode, StemPlotNode)):
                        continue
                    log_figure_failure("typst", block.id, error)
                    diag = DiagnosticCalloutNode(
                        id=f"diag_{block.id}", lang=block.lang, source_id=block.id,
                        summary="Figure failed final PDF verification.", stderr_excerpt=str(error)[:600],
                        reader_message="Figure unavailable. The remaining content is retained.",
                    )
                    replacement, diag = figure_fallback_blocks(block, diag)
                    diagnostics.append(diag)
                    replacements[block.id] = replacement
                if not replacements:
                    raise error
                blocks = [item for block in manifest.blocks for item in (replacements.get(block.id) or [block])]
                fallback_manifest = manifest.model_copy(update={"blocks": blocks})
                fallback_layout = None
                if layout_state is not None and layout_state.get("block_order") is not None:
                    order = [new.id for bid in layout_state["block_order"] for new in (replacements.get(bid) or [next((b for b in manifest.blocks if b.id == bid), None)]) if new is not None]
                    fallback_layout = {**layout_state, "block_order": order}
                return self.render(
                    replace(stage3_result, manifest=fallback_manifest, diagnostics=diagnostics),
                    output_pdf_path=output_pdf_path, layout_state=fallback_layout if fallback_layout is not None else layout_state,
                    archival_pdfa=archival_pdfa, collect_probes=collect_probes, figure_policy="strict",
                    color_tokens=color_tokens, typography_profile=typography_profile,
                    proof_mode=proof_mode,
                    normalize_whitespace=normalize_whitespace,
                    mcq_mode=mcq_mode,
                    header_footer=header_footer,
                )
        if collect_probes:
            raw_bounds = self.compiler.query(selector="<p_bound>", field="value")
            paragraph_bounds = json.loads(raw_bounds)

        ws_audit: Optional[Dict[str, Any]] = None
        if normalize_whitespace:
            from uape_layout.whitespace import audit_pdf_whitespace

            ws_audit = audit_pdf_whitespace(pdf_bytes).model_dump()

        written_path: Optional[Path] = None
        if output_pdf_path is not None:
            written_path = output_pdf_path.resolve()
            written_path.parent.mkdir(parents=True, exist_ok=True)
            written_path.write_bytes(pdf_bytes)

        return TypstCompileOutput(
            pdf_bytes=pdf_bytes,
            pdf_path=written_path,
            block_probes=block_probes if collect_probes else [],
            paragraph_bounds=paragraph_bounds,
            diagnostics=list(stage3_result.diagnostics),
            compile_passes=compile_passes,
            line_spacing_audit=line_spacing_audit_dict,
            whitespace_audit=ws_audit,
        )
