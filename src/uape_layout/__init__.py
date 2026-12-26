"""UAPE layout engine public API.

INV-001 (2026-12-19): shapely/ortools are never imported into the compiler
process.  The first-party vision-geometry tooling (``contour_engine``,
``stage3_processor``) uses shapely as a geometry library inside its own tool
processes; its exports are therefore loaded **lazily** via PEP 562 module
``__getattr__`` so that ``import uape_layout`` — and every compiler module —
keeps ``shapely``/``ortools`` out of ``sys.modules`` (wheel import audit).
The release gate machine-checks this invariant (INV-001).
"""

from uape_layout.figure_telemetry import (
    FigureTelemetry,
    estimate_portrait_gaze_x,
    extract_and_cache_telemetry,
    extract_dominant_chromatic_lab,
)
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentBlock,
    DocumentIR,
    DocumentManifest,
    HeadingNode,
    ImageNode,
    InlineNode,
    ListNode,
    MathSpan,
    ParagraphNode,
    StemPlotNode,
    TableCell,
    TableNode,
    TextSpan,
)
from uape_layout.stem_runner import (
    SandboxEnvironmentError,
    SandboxPolicy,
    Stage2BatchResult,
    StemArtifactRecord,
    compute_stem_cache_key,
    render_stem_blocks,
)

_LAZY_EXPORTS = {
    # CE-1.0.0 colour engine (ADR-0015): stdlib-only module, loaded lazily
    # like the vision tooling so `import uape_layout` stays unchanged.
    "ColorEngineConfig": "uape_layout.color_engine",
    "ColorEngineError": "uape_layout.color_engine",
    "ThemeTokens": "uape_layout.color_engine",
    "preset_palette": "uape_layout.color_engine",
    "resolve_theme": "uape_layout.color_engine",
    # vision-geometry tooling (shapely in ITS OWN tool process only; INV-001)
    "ContourExtractionEngine": "uape_layout.contour_engine",
    "ContourExtractionError": "uape_layout.contour_engine",
    "ContourVerticalSlice": "uape_layout.contour_engine",
    "ExtractedContourResult": "uape_layout.contour_engine",
    "rasterize_occupancy_grid": "uape_layout.contour_engine",
    "Stage3BatchResult": "uape_layout.stage3_processor",
    "enrich_manifest_geometry": "uape_layout.stage3_processor",
}

__all__ = [
    "ColorEngineConfig",
    "ColorEngineError",
    "ThemeTokens",
    "preset_palette",
    "resolve_theme",
    "ContourExtractionEngine",
    "ContourExtractionError",
    "ContourVerticalSlice",
    "DiagnosticCalloutNode",
    "DocumentBlock",
    "DocumentIR",
    "DocumentManifest",
    "ExtractedContourResult",
    "FigureTelemetry",
    "HeadingNode",
    "ImageNode",
    "InlineNode",
    "ListNode",
    "MathSpan",
    "ParagraphNode",
    "SandboxEnvironmentError",
    "SandboxPolicy",
    "Stage2BatchResult",
    "Stage3BatchResult",
    "StemArtifactRecord",
    "StemPlotNode",
    "TableCell",
    "TableNode",
    "TextSpan",
    "compute_stem_cache_key",
    "enrich_manifest_geometry",
    "estimate_portrait_gaze_x",
    "extract_and_cache_telemetry",
    "extract_dominant_chromatic_lab",
    "rasterize_occupancy_grid",
    "render_stem_blocks",
]


def __getattr__(name: str):
    if name in _LAZY_EXPORTS:
        import importlib

        module = importlib.import_module(_LAZY_EXPORTS[name])
        value = getattr(module, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | set(_LAZY_EXPORTS))
