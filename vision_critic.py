import hashlib
import io
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple, Union
from xml.etree import ElementTree as ET

import numpy as np
import pymupdf
import typst
from PIL import Image
from pydantic import BaseModel, Field

from pagination_dp import PageGeometrySpec
from uape_layout.figure_telemetry import FigureTelemetry

# --- 1. Closed-Schema Layout Patches (Safe for Tier-1 CV or Tier-2 VLM) ---


class AlignFlipPatch(BaseModel):
    op: Literal["set_align"] = "set_align"
    block_id: str
    align: Literal["left", "right", "center"]
    reason: str


class WidthScalePatch(BaseModel):
    op: Literal["scale_width"] = "scale_width"
    block_id: str
    scale_factor: float = Field(ge=0.85, le=1.08)
    reason: str


class PaletteOverridePatch(BaseModel):
    op: Literal["override_palette"] = "override_palette"
    block_id: str
    palette_preset: Literal["okabe_ito", "viridis_discrete", "brand_harmonized"]
    reason: str


class SwapBlocksPatch(BaseModel):
    op: Literal["swap_blocks"] = "swap_blocks"
    block_id_a: str
    block_id_b: str
    reason: str


ArtDirectionPatch = Union[
    AlignFlipPatch, WidthScalePatch, PaletteOverridePatch, SwapBlocksPatch
]


class ArtDirectionPatchSet(BaseModel):
    patches: List[ArtDirectionPatch] = Field(default_factory=list, max_length=6)


@dataclass(frozen=True)
class InkCollisionDefect:
    page_num: int
    figure_id: str
    colliding_words: int


@dataclass(frozen=True)
class FigureCrop:
    """Native-resolution crop of one figure probe for VLM inspection."""

    figure_id: str
    page_num: int
    png_bytes: bytes
    width_px: int
    height_px: int
    dpi: int
    rect_pt: Tuple[float, float, float, float]


@dataclass(frozen=True)
class FigureTile:
    """Full-resolution tile of a figure crop (overlap preserves context)."""

    figure_id: str
    page_num: int
    png_bytes: bytes
    width_px: int
    height_px: int
    tile_index: int
    tile_count: int


@dataclass(frozen=True)
class SpreadAuditPackage:
    spread_index: int
    page_numbers: List[int]
    png_bytes_list: List[bytes]
    figure_probes: List[Dict[str, Any]]
    # Source-aware intent: editable source + exact expected labels per figure.
    # The VLM judges the render against these, never against pixels alone.
    source_by_figure: Dict[str, str] = field(default_factory=dict)
    expected_labels: Dict[str, List[str]] = field(default_factory=dict)
    figure_intents: Dict[str, str] = field(default_factory=dict)
    # Full-resolution evidence: downscaled overview + native crops + tiles.
    overview_png_bytes_list: List[bytes] = field(default_factory=list)
    figure_crops: List[FigureCrop] = field(default_factory=list)
    figure_tiles: List[FigureTile] = field(default_factory=list)
    render_dpi: int = 300
    tile_size_px: int = 1024
    tile_overlap_px: int = 128


# --- 1b. Closed defect taxonomy and verdict schema ---------------------------
#
# Every defect carries a stable kind, a severity, and its evidence source.
# "error" fails the build; "warning" is reported but does not block. The
# taxonomy covers the full incident class: clipped/overflowing text, text
# outside containers, page-edge/safety-margin violations, colliding runs,
# missing glyphs/tofu, silent font substitution, low contrast, broken
# images, downscaling illegibility, plus diagram failures (opaque masks,
# missing labels), and the LCC integration classes (misplaced figure vs
# plan, cross-channel declaration mismatch). VCC-1.0.0 (ADR-0006):
# arrow_detached/connector_crossing/label_overlap were RETIRED — those
# conditions are native-Fletcher render rejections (FigureLayoutError),
# never critic defects; a control asserts every remaining kind has a
# constructor site in this module.

DefectKind = Literal[
    "clipped_text",
    "text_outside_container",
    "page_edge_overflow",
    "text_collision",
    "missing_glyph",
    "font_substitution",
    "low_contrast",
    "broken_image",
    "illegible_downscale",
    "opaque_mask",
    "missing_label",
    "blank_figure",
    # VCC-1.0.0 additions (ADR-0006): LCC integration classes.
    "misplaced_figure",
    "declaration_mismatch",
]

DefectSeverity = Literal["error", "warning"]
DefectSource = Literal["deterministic", "vlm", "baseline", "preflight"]


class VisualDefect(BaseModel):
    kind: DefectKind
    severity: DefectSeverity = "error"
    source: DefectSource = "deterministic"
    figure_id: Optional[str] = None
    page_num: Optional[int] = None
    message: str
    bbox_pt: Optional[List[float]] = None
    evidence: Optional[str] = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class CriticVerdict(BaseModel):
    status: Literal["pass", "warn", "fail"]
    defects: List[VisualDefect] = Field(default_factory=list)
    patches: ArtDirectionPatchSet = Field(default_factory=ArtDirectionPatchSet)
    audit_trail: List[str] = Field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump(mode="json")


# --- 2. Exact CIEDE2000 Perceptual Color Distance (Sharma et al., 2005) ---


def ciede2000(
    lab1: Sequence[float],
    lab2: Sequence[float],
) -> float:
    """
    Computes exact CIEDE2000 perceptual color difference between two CIE L*a*b*
    colors where L in [0, 100] and a, b in [-128, 127].
    """
    L1, a1, b1 = float(lab1[0]), float(lab1[1]), float(lab1[2])
    L2, a2, b2 = float(lab2[0]), float(lab2[1]), float(lab2[2])

    C1 = float(np.hypot(a1, b1))
    C2 = float(np.hypot(a2, b2))
    C_bar = 0.5 * (C1 + C2)
    C_bar_7 = C_bar ** 7
    G = 0.5 * (1.0 - float(np.sqrt(C_bar_7 / (C_bar_7 + (25.0 ** 7)))))

    a1_p = (1.0 + G) * a1
    a2_p = (1.0 + G) * a2
    C1_p = float(np.hypot(a1_p, b1))
    C2_p = float(np.hypot(a2_p, b2))

    h1_p = float(np.degrees(np.arctan2(b1, a1_p)) % 360.0) if (b1 != 0.0 or a1_p != 0.0) else 0.0
    h2_p = float(np.degrees(np.arctan2(b2, a2_p)) % 360.0) if (b2 != 0.0 or a2_p != 0.0) else 0.0

    dL_p = L2 - L1
    dC_p = C2_p - C1_p

    if C1_p * C2_p == 0.0:
        dh_p = 0.0
    elif abs(h2_p - h1_p) <= 180.0:
        dh_p = h2_p - h1_p
    elif (h2_p - h1_p) > 180.0:
        dh_p = (h2_p - h1_p) - 360.0
    else:
        dh_p = (h2_p - h1_p) + 360.0

    dH_p = 2.0 * float(np.sqrt(C1_p * C2_p)) * float(np.sin(np.radians(0.5 * dh_p)))

    L_bar_p = 0.5 * (L1 + L2)
    C_bar_p = 0.5 * (C1_p + C2_p)

    if C1_p * C2_p == 0.0:
        h_bar_p = h1_p + h2_p
    elif abs(h1_p - h2_p) <= 180.0:
        h_bar_p = 0.5 * (h1_p + h2_p)
    elif (h1_p + h2_p) < 360.0:
        h_bar_p = 0.5 * (h1_p + h2_p + 360.0)
    else:
        h_bar_p = 0.5 * (h1_p + h2_p - 360.0)

    T = (
        1.0
        - 0.17 * float(np.cos(np.radians(h_bar_p - 30.0)))
        + 0.24 * float(np.cos(np.radians(2.0 * h_bar_p)))
        + 0.32 * float(np.cos(np.radians(3.0 * h_bar_p + 6.0)))
        - 0.20 * float(np.cos(np.radians(4.0 * h_bar_p - 63.0)))
    )

    d_theta = 30.0 * float(np.exp(-(((h_bar_p - 275.0) / 25.0) ** 2)))
    C_bar_p_7 = C_bar_p ** 7
    R_C = 2.0 * float(np.sqrt(C_bar_p_7 / (C_bar_p_7 + (25.0 ** 7))))
    S_L = 1.0 + (0.015 * ((L_bar_p - 50.0) ** 2)) / float(np.sqrt(20.0 + ((L_bar_p - 50.0) ** 2)))
    S_C = 1.0 + 0.045 * C_bar_p
    S_H = 1.0 + 0.015 * C_bar_p * T
    R_T = -float(np.sin(np.radians(2.0 * d_theta))) * R_C

    return float(
        np.sqrt(
            (dL_p / S_L) ** 2
            + (dC_p / S_C) ** 2
            + (dH_p / S_H) ** 2
            + R_T * (dC_p / S_C) * (dH_p / S_H)
        )
    )


# --- 3. Tier-1 Deterministic Visual & Geometric Critics ---


def audit_ink_collisions(
    pdf_bytes: bytes,
    figure_probes: List[Dict[str, Any]],
    inset_tolerance_pt: float = 2.0,
) -> List[InkCollisionDefect]:
    """
    Verifies via PyMuPDF word bounding boxes that non-contoured standalone
    figures do not overlap body text words on the same page.
    """
    standalone_figs = [
        pr
        for pr in figure_probes
        if pr.get("kind") in ("image", "stem_plot")
        and pr.get("wrap_mode") not in ("contour", "rectangular")
    ]
    if not standalone_figs:
        return []

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    defects: List[InkCollisionDefect] = []
    try:
        total_pages = len(doc)
        for fig in standalone_figs:
            p_num = int(fig.get("page", 1))
            if p_num < 1 or p_num > total_pages:
                continue
            fx0 = float(fig.get("x", 0.0)) + inset_tolerance_pt
            fy0 = float(fig.get("y", 0.0)) + inset_tolerance_pt
            fx1 = fx0 + max(0.0, float(fig.get("width_pt", 0.0)) - 2.0 * inset_tolerance_pt)
            caption_h = max(0.0, float(fig.get("caption_height_pt", 0.0)))
            fy1 = fy0 + max(
                0.0,
                float(fig.get("height_pt", 0.0)) - 2.0 * inset_tolerance_pt - caption_h,
            )
            fig_rect = pymupdf.Rect(fx0, fy0, fx1, fy1)
            if fig_rect.is_empty:
                continue

            words = doc[p_num - 1].get_text("words")
            hits = 0
            for w in words:
                w_rect = pymupdf.Rect(float(w[0]), float(w[1]), float(w[2]), float(w[3]))
                if fig_rect.intersects(w_rect):
                    hits += 1
            if hits > 0:
                defects.append(
                    InkCollisionDefect(
                        page_num=p_num,
                        figure_id=str(fig["id"]),
                        colliding_words=hits,
                    )
                )
    finally:
        doc.close()

    return defects


def audit_spread_tier1(
    page_numbers: List[int],
    geom: PageGeometrySpec,
    figure_probes: List[Dict[str, Any]],
    figure_telemetry: Dict[str, FigureTelemetry],
) -> ArtDirectionPatchSet:
    """
    Deterministic Tier-1 critic operating on Stage 3 cached FigureTelemetry and
    Stage 4 probe coordinates (zero pixel rasterization required):
      1. Portrait gaze orientation vs. Recto/Verso spine parity.
      2. Adjacent chart chromatic clash detection via CIEDE2000.
    """
    patches: List[ArtDirectionPatch] = []
    mid_x = 0.5 * geom.page_width_pt

    # 1. Portrait Gaze vs. Spine/Trim Parity
    for fpr in figure_probes:
        bid = str(fpr["id"])
        telem = figure_telemetry.get(bid)
        if telem is None or telem.gaze_x is None:
            continue

        pg = int(fpr.get("page", page_numbers[0] if page_numbers else 1))
        is_recto = (pg % 2 == 1)  # Odd = right-hand page (spine left); Even = left-hand (spine right)
        fig_x = float(fpr.get("x", geom.margin_left_pt))
        fig_w = float(fpr.get("width_pt", 0.0))
        x_center = fig_x + 0.5 * fig_w
        align = str(fpr.get("align", "right"))

        in_right_half = (x_center > mid_x) or (align == "right")
        if is_recto and in_right_half and telem.gaze_x > 0.15:
            patches.append(
                AlignFlipPatch(
                    block_id=bid,
                    align="left",
                    reason="Recto right-side portrait gazes off outer trim; aligning left directs gaze inward.",
                )
            )
        elif (not is_recto) and (not in_right_half) and telem.gaze_x < -0.15:
            patches.append(
                AlignFlipPatch(
                    block_id=bid,
                    align="right",
                    reason="Verso left-side portrait gazes off outer trim; aligning right directs gaze inward.",
                )
            )

    # 2. Adjacent Figure Chromatic Clash Detection (CIEDE2000)
    chromatic_figs: List[Tuple[str, str, List[Tuple[float, float, float]]]] = []
    for fpr in figure_probes:
        bid = str(fpr["id"])
        kind = str(fpr.get("kind", ""))
        telem = figure_telemetry.get(bid)
        if telem is not None and telem.dominant_lab_centers:
            chromatic_figs.append((bid, kind, telem.dominant_lab_centers))

    for i in range(len(chromatic_figs) - 1):
        _, _, centers_a = chromatic_figs[i]
        bid_b, kind_b, centers_b = chromatic_figs[i + 1]
        if kind_b != "stem_plot":
            continue
        clashes = 0
        for ca in centers_a:
            for cb in centers_b:
                de = ciede2000(ca, cb)
                if 28.0 < de < 62.0:
                    clashes += 1
        if clashes >= 2:
            patches.append(
                PaletteOverridePatch(
                    block_id=bid_b,
                    palette_preset="okabe_ito",
                    reason=f"Detected {clashes} discordant CIEDE2000 color pairs against adjacent figure.",
                )
            )

    return ArtDirectionPatchSet(patches=patches[:6])


def validate_patch_set(
    patch_set: ArtDirectionPatchSet,
    valid_block_ids: set[str],
    stem_block_ids: set[str],
) -> ArtDirectionPatchSet:
    """
    Deterministic acceptance gate verifying that every proposed CV or VLM patch
    targets an existing IR block ID and respects safe typographic bounds.
    """
    accepted: List[ArtDirectionPatch] = []
    for p in patch_set.patches:
        if isinstance(p, SwapBlocksPatch):
            if p.block_id_a in valid_block_ids and p.block_id_b in valid_block_ids:
                accepted.append(p)
        elif isinstance(p, PaletteOverridePatch):
            if p.block_id in stem_block_ids:
                accepted.append(p)
        elif isinstance(p, WidthScalePatch):
            if p.block_id in valid_block_ids and 0.85 <= p.scale_factor <= 1.08:
                accepted.append(p)
        elif isinstance(p, AlignFlipPatch):
            if p.block_id in valid_block_ids:
                accepted.append(p)
    return ArtDirectionPatchSet(patches=accepted[:6])


# --- 4. Deterministic PDF geometry critic (source-aware, full resolution) ---
#
# The Tier-1 ink-collision audit above only checks body words against
# standalone figure rectangles. It cannot see inside a figure: overlapping
# labels, opaque masks, detached arrowheads, clipped text, tofu, silent
# font substitution, low contrast, or illegible downscaling all pass it.
# The audits below inspect the rendered PDF's own text spans, drawings, and
# images at native resolution, and verify expected labels from the source.


def _normal_text(text: str) -> str:
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return " ".join(text.split())


def _telugu_key(text: str) -> str:
    # PyMuPDF can emit duplicated Telugu vowel signs/bases from complex
    # shaping; compare the base-letter skeleton (mirrors rendering_harness).
    text = "".join(
        ch for ch in unicodedata.normalize("NFC", text)
        if unicodedata.category(ch) not in {"Cf", "Mn", "Mc", "Me"}
    )
    text = re.sub(r"([\u0c00-\u0c7f])\1+", r"\1", text)
    return " ".join(text.split())


def _text_matches(expected: str, candidates: Sequence[str]) -> bool:
    expected_normal = _normal_text(expected)
    if not expected_normal:
        return True
    if any(expected_normal in _normal_text(candidate) for candidate in candidates):
        return True
    if not any("\u0c00" <= ch <= "\u0c7f" for ch in expected):
        return False
    from difflib import SequenceMatcher

    expected_key = _telugu_key(expected)
    anchors = re.findall(r"[A-Za-z0-9]+(?:[.\-–][A-Za-z0-9]+)*", expected)
    for candidate in candidates:
        candidate_key = _telugu_key(candidate)
        if not all(anchor.casefold() in candidate_key.casefold() for anchor in anchors):
            continue
        if expected_key in candidate_key or SequenceMatcher(
            None, expected_key, candidate_key, autojunk=False
        ).ratio() >= 0.90:
            return True
    return False


def _srgb_to_linear(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def contrast_ratio(foreground: Tuple[float, float, float], background: Tuple[float, float, float]) -> float:
    """WCAG 2.2 relative-luminance contrast ratio (1.0 .. 21.0)."""

    def luminance(rgb: Tuple[float, float, float]) -> float:
        r, g, b = (_srgb_to_linear(channel) for channel in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _span_color_rgb(color_int: int) -> Tuple[float, float, float]:
    return (
        ((color_int >> 16) & 0xFF) / 255.0,
        ((color_int >> 8) & 0xFF) / 255.0,
        (color_int & 0xFF) / 255.0,
    )


def _is_telugu(text: str) -> bool:
    return any("\u0c00" <= ch <= "\u0c7f" for ch in text)


def is_font_substitution(text: str, font_name: str) -> bool:
    """True when a script run is set in a font that cannot cover it.

    DejaVu Sans is Typst's embedded fallback and has no Telugu glyphs; a
    Telugu run in DejaVu (or any non-Telugu font) is silent substitution.
    """
    if not _is_telugu(text):
        return False
    lowered = font_name.lower()
    return "telugu" not in lowered and "noto" not in lowered


def _centered_probe_x(probe: Dict[str, Any]) -> float:
    """Probe x adjusted the way master.typ places non-contour figures.

    Compiler probes report the column's left edge as ``x``; the figure image
    itself is centered in the available width (the same adjustment
    ``audit_pdf_figures`` applies). Label extraction clips and fidelity
    crops must use the real image box or they read/truncate the wrong region.
    Only explicit ``available_width_pt`` triggers the shift so synthetic
    probes without layout context keep their literal coordinates.
    """
    try:
        x = float(probe.get("x", 0.0))
        width = float(probe.get("width_pt", 0.0))
        available = probe.get("available_width_pt")
    except (TypeError, ValueError):
        return float(probe.get("x", 0.0) or 0.0)
    if available is None:
        return x
    try:
        available_f = float(available)
    except (TypeError, ValueError):
        return x
    kind = str(probe.get("kind", "")).lower()
    wrap = str(probe.get("wrap_mode", "none")).lower()
    if available_f > width + 1 and (kind == "image" or wrap == "none"):
        x += (available_f - width) / 2.0
    return x


def _figure_rect(probe: Dict[str, Any]) -> Optional[pymupdf.Rect]:
    try:
        x = _centered_probe_x(probe)
        y = float(probe.get("y", 0.0))
        width = float(probe.get("width_pt", 0.0))
        height = float(probe.get("height_pt", 0.0))
        caption_h = float(probe.get("caption_height_pt", 0.0))
    except (TypeError, ValueError):
        return None
    if width <= 0 or height <= 0:
        return None
    content_h = max(1.0, height - caption_h)
    return pymupdf.Rect(x, y, x + width, y + content_h)


def _caption_rect(probe: Dict[str, Any]) -> Optional[pymupdf.Rect]:
    try:
        x = _centered_probe_x(probe)
        y = float(probe.get("y", 0.0))
        width = float(probe.get("width_pt", 0.0))
        height = float(probe.get("height_pt", 0.0))
        caption_h = float(probe.get("caption_height_pt", 0.0))
    except (TypeError, ValueError):
        return None
    if width <= 0 or height <= 0:
        return None
    if caption_h <= 0:
        return pymupdf.Rect(x, y + height - 20.0, x + width, y + height + 6.0)
    return pymupdf.Rect(x - 1.0, y + max(0.0, height - caption_h - 3.0), x + width + 1.0, y + height + 6.0)


def _page_spans(page: pymupdf.Page) -> List[Dict[str, Any]]:
    spans: List[Dict[str, Any]] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                if span.get("text", "").strip():
                    spans.append(span)
    return spans


def _intersection_area(a: pymupdf.Rect, b: pymupdf.Rect) -> float:
    inter = a & b
    if inter.is_empty:
        return 0.0
    return max(0.0, inter.width) * max(0.0, inter.height)


def audit_pdf_text_geometry(
    pdf_bytes: bytes,
    figure_probes: Sequence[Dict[str, Any]],
    expected_labels: Optional[Dict[str, List[str]]] = None,
    *,
    safety_margin_pt: float = 6.0,
    dpi: int = 300,
    min_text_px: float = 12.0,
) -> List[VisualDefect]:
    """Deterministic, source-aware audit of the rendered PDF.

    Checks, per page and per figure probe: page-edge/safety-margin
    violations, text outside its figure container, colliding text runs,
    missing glyphs (U+FFFD), silent font substitution, low contrast
    (WCAG 4.5:1 / 3:1 for large text), blank/broken figures, missing
    expected labels, and downscaling illegibility at ``dpi``.
    """
    expected_labels = expected_labels or {}
    defects: List[VisualDefect] = []
    # Compiler probes cover every block (headings, paragraphs, figures);
    # only figure-like probes get per-figure checks (container/blank/labels).
    figure_kinds = {"image", "stem_plot", "figure"}
    probes = [
        p for p in figure_probes if str(p.get("kind", "image")).lower() in figure_kinds
    ]
    probes_by_page: Dict[int, List[Dict[str, Any]]] = {}
    for probe in probes:
        try:
            probes_by_page.setdefault(int(probe.get("page", 1)), []).append(probe)
        except (TypeError, ValueError):
            continue

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num in range(1, len(doc) + 1):
            page = doc[page_num - 1]
            page_rect = page.rect
            spans = _page_spans(page)
            page_probes = probes_by_page.get(page_num, [])
            fig_rects: List[Tuple[str, pymupdf.Rect]] = []
            for probe in page_probes:
                rect = _figure_rect(probe)
                if rect is not None:
                    fig_rects.append((str(probe.get("id", "")), rect))

            # --- Page edge / safety margin ---------------------------------
            for span in spans:
                bbox = pymupdf.Rect(span["bbox"])
                if (
                    bbox.x0 < safety_margin_pt
                    or bbox.y0 < safety_margin_pt
                    or bbox.x1 > page_rect.width - safety_margin_pt
                    or bbox.y1 > page_rect.height - safety_margin_pt
                ):
                    defects.append(
                        VisualDefect(
                            kind="page_edge_overflow",
                            severity="error",
                            page_num=page_num,
                            message=(
                                f"Text {span['text'][:40]!r} crosses the "
                                f"{safety_margin_pt:g}pt safety margin or page edge."
                            ),
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=span["text"][:120],
                        )
                    )

            # --- Colliding text runs ---------------------------------------
            # Telugu (and other complex-script) bboxes routinely overlap by
            # 1-2pt: ascent/descent bands touch across lines, and PyMuPDF's
            # duplicated-cluster extraction inflates span boxes. That is bbox
            # padding, not ink. A real text-on-text collision (stacked
            # labels, collapsed leading) overlaps substantially in BOTH
            # dimensions, so require a minimum overlap on each axis rather
            # than area alone.
            min_overlap = 2.0
            rects = [(span, pymupdf.Rect(span["bbox"])) for span in spans]
            for i in range(len(rects)):
                span_a, rect_a = rects[i]
                for j in range(i + 1, len(rects)):
                    span_b, rect_b = rects[j]
                    inter = rect_a & rect_b
                    if inter.is_empty:
                        continue
                    if inter.width < min_overlap or inter.height < min_overlap:
                        continue
                    figure_id = next(
                        (fid for fid, frect in fig_rects if frect.intersects(rect_a)),
                        None,
                    )
                    defects.append(
                        VisualDefect(
                            kind="text_collision",
                            severity="error",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=(
                                f"Text runs {span_a['text'][:24]!r} and "
                                f"{span_b['text'][:24]!r} overlap by "
                                f"{inter.width:.1f}x{inter.height:.1f}pt."
                            ),
                            bbox_pt=[rect_a.x0, rect_a.y0, rect_a.x1, rect_a.y1],
                            evidence=f"{span_a['text'][:60]} | {span_b['text'][:60]}",
                        )
                    )

            # --- Per-span glyph / substitution / contrast / legibility -----
            for span in spans:
                text = span["text"]
                bbox = pymupdf.Rect(span["bbox"])
                figure_id = next(
                    (fid for fid, frect in fig_rects if frect.intersects(bbox)),
                    None,
                )
                # Tofu appears as U+FFFD in some extractors and as NUL
                # (".notdef" slots) when pymupdf maps glyphs a font lacks
                # (VCC-1.0.0: both are missing-glyph evidence).
                if "\ufffd" in text or "\x00" in text:
                    defects.append(
                        VisualDefect(
                            kind="missing_glyph",
                            severity="error",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=f"Replacement/tofu glyph in {text[:40]!r}.",
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=text[:120],
                        )
                    )
                if is_font_substitution(text, str(span.get("font", ""))):
                    defects.append(
                        VisualDefect(
                            kind="font_substitution",
                            severity="error",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=(
                                f"Telugu text set in {span.get('font', 'unknown')!r}, "
                                "which has no Telugu glyphs (silent substitution)."
                            ),
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=text[:120],
                        )
                    )
                size = float(span.get("size", 0.0))
                ratio = contrast_ratio(_span_color_rgb(int(span.get("color", 0))), (1.0, 1.0, 1.0))
                threshold = 3.0 if size >= 18.0 else 4.5
                if ratio < threshold:
                    defects.append(
                        VisualDefect(
                            kind="low_contrast",
                            severity="warning",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=(
                                f"Text {text[:32]!r} contrast {ratio:.2f}:1 is below "
                                f"the WCAG {threshold}:1 minimum at {size:g}pt."
                            ),
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=text[:120],
                        )
                    )
                if size > 0 and size * dpi / 72.0 < min_text_px:
                    defects.append(
                        VisualDefect(
                            kind="illegible_downscale",
                            severity="warning",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=(
                                f"Text {text[:32]!r} is {size:g}pt "
                                f"({size * dpi / 72.0:.1f}px at {dpi} DPI), "
                                f"below the {min_text_px:g}px legibility floor."
                            ),
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=text[:120],
                        )
                    )

            # --- Per-figure container / blank / expected-label checks ------
            drawings = page.get_drawings()
            images = page.get_image_info()
            for probe in page_probes:
                figure_id = str(probe.get("id", ""))
                rect = _figure_rect(probe)
                if rect is None:
                    continue
                # Text whose center is inside the figure but whose box
                # escapes it is clipped or outside its container. Contour
                # probe rects include the wrapped-text footprint, so a line
                # box may straddle the top edge by its ascender depth: only
                # flag when a substantial share of the box lies outside.
                for span in spans:
                    bbox = pymupdf.Rect(span["bbox"])
                    center = pymupdf.Point((bbox.x0 + bbox.x1) / 2.0, (bbox.y0 + bbox.y1) / 2.0)
                    if not rect.contains(center) or rect.contains(bbox):
                        continue
                    area = max(1e-6, bbox.width * bbox.height)
                    outside = 1.0 - (_intersection_area(bbox, rect) / area)
                    if outside <= 0.4:
                        # VCC-1.0.0 clipped_text: a LEFT/RIGHT escape of a
                        # center-inside span is genuine horizontal clipping
                        # only beyond line-box bearing noise (measured: STEM
                        # wrapped labels overhang their probe rect by ~2pt
                        # with no ink cut) — require >=4pt, about one glyph
                        # width lost. Top/bottom straddles within 40% stay
                        # benign: ascender/descender depth (contour note).
                        left_escape = max(0.0, rect.x0 - bbox.x0)
                        right_escape = max(0.0, bbox.x1 - rect.x1)
                        if left_escape >= 4.0 or right_escape >= 4.0:
                            edge = "left" if left_escape >= 4.0 else "right"
                            defects.append(
                                VisualDefect(
                                    kind="clipped_text",
                                    severity="error",
                                    figure_id=figure_id,
                                    page_num=page_num,
                                    message=(
                                        f"Text {span['text'][:40]!r} is clipped at "
                                        f"the {edge} edge of figure {figure_id!r} "
                                        f"({max(left_escape, right_escape):.1f}pt "
                                        f"outside, {outside:.0%} of the box)."
                                    ),
                                    bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                                    evidence=span["text"][:120],
                                )
                            )
                        continue
                    defects.append(
                        VisualDefect(
                            kind="text_outside_container",
                            severity="error",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=(
                                f"Text {span['text'][:40]!r} escapes figure "
                                f"{figure_id!r} bounds ({outside:.0%} outside)."
                            ),
                            bbox_pt=[bbox.x0, bbox.y0, bbox.x1, bbox.y1],
                            evidence=span["text"][:120],
                        )
                    )
                visible = [
                    d for d in drawings
                    if _padded_drawing_rect(d).intersects(rect)
                    and (
                        _color_visible(d.get("color")) or _color_visible(d.get("fill"))
                    )
                ]
                raster = [im for im in images if pymupdf.Rect(im["bbox"]).intersects(rect)]
                if not visible and not raster:
                    defects.append(
                        VisualDefect(
                            kind="blank_figure",
                            severity="error",
                            figure_id=figure_id,
                            page_num=page_num,
                            message=f"Figure {figure_id!r} has no visible vector ink or raster image.",
                            bbox_pt=[rect.x0, rect.y0, rect.x1, rect.y1],
                        )
                    )
                labels = expected_labels.get(figure_id, [])
                if labels:
                    # Verify against the FULL figure box (content + caption),
                    # centered like master.typ places the image, with 1pt of
                    # horizontal slack so a line ending at the right edge is
                    # not truncated by the clip. SVG-internal labels are
                    # pathified by Typst and are not extractable as PDF text,
                    # so callers pass only text that should appear as real
                    # PDF text (captions, body labels). Internal vector
                    # labels are covered by the renderer's label-lane
                    # geometry, the source mask audit, the figure-fidelity
                    # check, and the VLM/baseline gates.
                    x_adj = _centered_probe_x(probe)
                    full_rect = pymupdf.Rect(
                        x_adj - 1.0,
                        float(probe.get("y", rect.y0)),
                        x_adj + float(probe.get("width_pt", 0.0)) + 1.0,
                        float(probe.get("y", 0.0)) + float(probe.get("height_pt", 0.0)) + 2.0,
                    )
                    candidates = [
                        str(block[4])
                        for block in page.get_text("blocks", clip=full_rect)
                        if len(block) > 4
                    ]
                    for label in labels:
                        if label and not _text_matches(label, candidates):
                            defects.append(
                                VisualDefect(
                                    kind="missing_label",
                                    severity="error",
                                    figure_id=figure_id,
                                    page_num=page_num,
                                    message=(
                                        f"Expected label {label[:48]!r} for figure "
                                        f"{figure_id!r} is absent from the render "
                                        "(clipped, overlapped, or tofu)."
                                    ),
                                    bbox_pt=[rect.x0, rect.y0, rect.x1, rect.y1],
                                    evidence=label[:160],
                                )
                            )
    return defects


def _color_visible(color: Any) -> bool:
    if color is None:
        return False
    if isinstance(color, (float, int)):
        return float(color) < 0.98
    if isinstance(color, (tuple, list)) and color:
        return any(float(value) < 0.98 for value in color)
    return False


def _padded_drawing_rect(drawing: Dict[str, Any], pad: float = 0.75) -> pymupdf.Rect:
    """Drawing rect padded so axis-aligned strokes still intersect.

    PyMuPDF reports a horizontal/vertical line's bbox with zero height/width
    and treats such rects as empty; without padding a figure whose only ink
    is an axis-aligned stroke looks blank.
    """
    rect = pymupdf.Rect(drawing["rect"])
    if rect.y0 == rect.y1:
        rect.y0 -= pad
        rect.y1 += pad
    if rect.x0 == rect.x1:
        rect.x0 -= pad
        rect.x1 += pad
    return rect


# --- 5. SVG source audit (opaque masks, the FIG-CANOV-01 signature) --------

_WHITE_FILLS = {"#fff", "#ffffff", "white", "rgb(255,255,255)", "rgb(255, 255, 255)"}
_PATH_TOKEN_RE = re.compile(r"([MLHVZmlhvzCQcq])|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")


def _parse_transform(transform: Optional[str]) -> Tuple[float, float]:
    if not transform:
        return 0.0, 0.0
    match = re.search(r"translate\(\s*(-?\d+(?:\.\d+)?)[ ,]+(-?\d+(?:\.\d+)?)\s*\)", transform)
    if not match:
        return 0.0, 0.0
    return float(match.group(1)), float(match.group(2))


def _path_bbox(d: str, transform: Optional[str]) -> Optional[Tuple[float, float, float, float]]:
    """Approximate bbox of an SVG path (handles M/L/H/V/Z/C/Q, abs+rel)."""
    tx, ty = _parse_transform(transform)
    tokens = _PATH_TOKEN_RE.findall(d or "")
    points: List[Tuple[float, float]] = []
    current = (0.0, 0.0)
    start = (0.0, 0.0)
    command = ""
    numbers: List[float] = []
    index = 0

    def flush(cmd: str, nums: List[float]) -> None:
        nonlocal current, start
        if not nums:
            return
        relative = cmd.islower()
        upper = cmd.upper()
        pairs = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
        if upper == "M":
            for k, (x, y) in enumerate(pairs):
                point = (current[0] + x, current[1] + y) if relative else (x, y)
                points.append(point)
                current = point
                if k == 0:
                    start = point
        elif upper == "L":
            for x, y in pairs:
                point = (current[0] + x, current[1] + y) if relative else (x, y)
                points.append(point)
                current = point
        elif upper == "H":
            for x in nums:
                point = (current[0] + x if relative else x, current[1])
                points.append(point)
                current = point
        elif upper == "V":
            for y in nums:
                point = (current[0], current[1] + y if relative else y)
                points.append(point)
                current = point
        elif upper in ("C", "Q"):
            step = 6 if upper == "C" else 4
            for i in range(0, len(nums) - step + 1, step):
                chunk = nums[i : i + step]
                end = (chunk[-2], chunk[-1])
                point = (current[0] + end[0], current[1] + end[1]) if relative else end
                points.append(point)
                current = point
        elif upper == "Z":
            points.append(start)
            current = start

    for letter, number in tokens:
        if letter:
            flush(command, numbers)
            command = letter
            numbers = []
            if command.upper() == "Z":
                flush(command, numbers)
                command = ""
        elif number:
            numbers.append(float(number))
        index += 1
    flush(command, numbers)
    if not points:
        return None
    xs = [p[0] + tx for p in points]
    ys = [p[1] + ty for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def audit_svg_masks(svg: str | bytes, figure_id: Optional[str] = None) -> List[VisualDefect]:
    """Flag opaque white fills that erase connectors (FIG-CANOV-01).

    The incident renderer drew four small white rectangles over the
    connectors to "clean up" edge labels, erasing the lines beneath them.
    A legitimate background is one full-canvas white fill; any additional
    white fill smaller than the canvas is an opaque mask.
    """
    data = svg.encode("utf-8") if isinstance(svg, str) else svg
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    viewbox = root.get("viewBox")
    canvas: Optional[Tuple[float, float, float, float]] = None
    if viewbox:
        parts = re.split(r"[\s,]+", viewbox.strip())
        if len(parts) == 4:
            try:
                x0, y0, w, h = map(float, parts)
                canvas = (x0, y0, x0 + w, y0 + h)
            except ValueError:
                canvas = None
    canvas_area = (
        (canvas[2] - canvas[0]) * (canvas[3] - canvas[1]) if canvas else None
    )
    defects: List[VisualDefect] = []
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].lower()
        if tag not in {"rect", "path", "polygon", "ellipse", "circle"}:
            continue
        fill = (element.get("fill") or "").strip().lower()
        style = element.get("style") or ""
        if not fill:
            match = re.search(r"fill\s*:\s*([^;]+)", style, re.IGNORECASE)
            fill = match.group(1).strip().lower() if match else ""
        if fill not in _WHITE_FILLS:
            continue
        bbox: Optional[Tuple[float, float, float, float]] = None
        if tag == "rect":
            try:
                x = float(element.get("x", 0))
                y = float(element.get("y", 0))
                w = float(element.get("width", 0))
                h = float(element.get("height", 0))
                bbox = (x, y, x + w, y + h)
            except (TypeError, ValueError):
                bbox = None
        elif tag == "path":
            bbox = _path_bbox(element.get("d", ""), element.get("transform"))
        if bbox is None:
            continue
        area = max(0.0, bbox[2] - bbox[0]) * max(0.0, bbox[3] - bbox[1])
        if canvas_area and area >= 0.9 * canvas_area:
            continue  # full-canvas background, legitimate
        defects.append(
            VisualDefect(
                kind="opaque_mask",
                severity="error",
                figure_id=figure_id,
                message=(
                    f"Opaque white {tag} ({area:.0f}pt²) can erase connectors "
                    "beneath it; labels must use dedicated lanes, not masks."
                ),
                bbox_pt=list(bbox),
            )
        )
    return defects


# --- 5b. Figure fidelity: source SVG vs rendered PDF crop --------------------
#
# Typst pathifies SVG text on embed, so internal labels are not extractable
# as PDF text. The deterministic substitute: re-render the editable source
# SVG with the same engine and compare it against the figure's crop in the
# delivered PDF. A label erased by a mask, clipped at embed time, or scaled
# out of its box makes the crop diverge from the source render.


def render_svg_source_png(
    svg_text: str,
    width_pt: float,
    height_pt: float,
    dpi: int = 300,
) -> Optional[Image.Image]:
    """Rasterize an SVG standalone through Typst at ``dpi``."""
    import tempfile

    from uape_layout.visual_regression import render_pdf_pages

    with tempfile.TemporaryDirectory(prefix="uape-svg-fidelity-") as tmp:
        root = Path(tmp)
        (root / "figure.svg").write_text(svg_text, encoding="utf-8")
        width_pt = max(1.0, float(width_pt))
        height_pt = max(1.0, float(height_pt))
        # width:100% mirrors the book's width-driven embed; probe heights are
        # measured from that embed, so the standalone render matches its scale.
        source = (
            f"#set page(width: {width_pt}pt, height: {height_pt}pt, margin: 0pt)\n"
            '#image("figure.svg", width: 100%)'
        )
        try:
            pdf_bytes = typst.compile(source.encode("utf-8"), root=str(root), format="pdf")
        except Exception:
            return None
        images = render_pdf_pages(pdf_bytes, dpi)
    return images[0] if images else None


def audit_figure_fidelity(
    pdf_bytes: bytes,
    figure_probes: Sequence[Dict[str, Any]],
    source_by_figure: Dict[str, str],
    *,
    dpi: int = 300,
    error_ssim: float = 0.90,
    warn_ssim: float = 0.97,
) -> List[VisualDefect]:
    """Compare each non-contour SVG figure's source render with its PDF crop."""
    from uape_layout.visual_regression import global_ssim, render_pdf_pages

    defects: List[VisualDefect] = []
    for probe in figure_probes:
        figure_id = str(probe.get("id", ""))
        source = source_by_figure.get(figure_id, "")
        if not source.lstrip().startswith("<svg"):
            continue
        if str(probe.get("wrap_mode", "none")) == "contour":
            # Contour probes include the wrapped-text footprint, so the crop
            # is not the figure box; source comparison is not well-defined.
            continue
        rect = _figure_rect(probe)
        if rect is None:
            continue
        content_w = float(probe.get("width_pt", 0.0))
        content_h = max(1.0, rect.height)
        source_png = render_svg_source_png(source, content_w, content_h, dpi=dpi)
        if source_png is None:
            defects.append(
                VisualDefect(
                    kind="broken_image",
                    severity="warning",
                    figure_id=figure_id,
                    page_num=int(probe.get("page", 1)),
                    message=f"Could not re-render source SVG for figure {figure_id!r}.",
                )
            )
            continue
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
            page_num = int(probe.get("page", 1))
            if page_num < 1 or page_num > len(doc):
                continue
            page = doc[page_num - 1]
            pix = page.get_pixmap(dpi=dpi, alpha=False, clip=rect)
            crop = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        if crop.size != source_png.size:
            source_png = source_png.resize(crop.size, Image.LANCZOS)
        ssim = global_ssim(source_png, crop)
        if ssim < error_ssim:
            defects.append(
                VisualDefect(
                    kind="broken_image",
                    severity="error",
                    figure_id=figure_id,
                    page_num=page_num,
                    message=(
                        f"Figure {figure_id!r} render diverges from its source "
                        f"SVG (SSIM {ssim:.3f} < {error_ssim}); labels may be "
                        "clipped, masked, or dropped at embed time."
                    ),
                    evidence=f"ssim={ssim:.4f}",
                    confidence=0.9,
                )
            )
        elif ssim < warn_ssim:
            defects.append(
                VisualDefect(
                    kind="broken_image",
                    severity="warning",
                    figure_id=figure_id,
                    page_num=page_num,
                    message=(
                        f"Figure {figure_id!r} render differs from source SVG "
                        f"(SSIM {ssim:.3f} < {warn_ssim})."
                    ),
                    evidence=f"ssim={ssim:.4f}",
                    confidence=0.7,
                )
            )
    return defects


# --- 6. Full-resolution VLM audit package -----------------------------------

def _png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _downscale(image: Image.Image, max_px: int = 1024) -> Image.Image:
    width, height = image.size
    scale = min(1.0, max_px / max(width, height))
    if scale >= 1.0:
        return image
    return image.resize((max(1, int(width * scale)), max(1, int(height * scale))), Image.LANCZOS)


def _tile_windows(
    width: int, height: int, tile: int, overlap: int
) -> List[Tuple[int, int, int, int]]:
    step = max(1, tile - overlap)
    windows: List[Tuple[int, int, int, int]] = []
    y = 0
    while y < height:
        x = 0
        while x < width:
            windows.append((x, y, min(width, x + tile), min(height, y + tile)))
            if x + tile >= width:
                break
            x += step
        if y + tile >= height:
            break
        y += step
    return windows


def build_spread_audit_package(
    pdf_bytes: bytes,
    page_numbers: Sequence[int],
    figure_probes: Sequence[Dict[str, Any]],
    *,
    spread_index: int = 0,
    dpi: int = 300,
    source_by_figure: Optional[Dict[str, str]] = None,
    expected_labels: Optional[Dict[str, List[str]]] = None,
    figure_intents: Optional[Dict[str, str]] = None,
    tile_size_px: int = 1024,
    tile_overlap_px: int = 128,
    crop_padding_pt: float = 6.0,
) -> SpreadAuditPackage:
    """Build the VLM package: overview + native crops + full-res tiles.

    Full pages are rendered at ``dpi`` (default 300, not the old 108 DPI
    downscale that made 8pt labels ~12px). Each figure probe is additionally
    cropped at native resolution and split into overlapping tiles, so the
    VLM sees both the spread context and every label at full fidelity.
    """
    source_by_figure = dict(source_by_figure or {})
    expected_labels = dict(expected_labels or {})
    figure_intents = dict(figure_intents or {})
    probes = list(figure_probes)
    full_pages: List[bytes] = []
    overviews: List[bytes] = []
    crops: List[FigureCrop] = []
    tiles: List[FigureTile] = []
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num in page_numbers:
            if page_num < 1 or page_num > len(doc):
                continue
            page = doc[page_num - 1]
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            full = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            full_pages.append(_png_bytes(full))
            overviews.append(_png_bytes(_downscale(full)))
            for probe in probes:
                if int(probe.get("page", 1)) != page_num:
                    continue
                rect = _figure_rect(probe)
                if rect is None:
                    continue
                clip = pymupdf.Rect(
                    max(0.0, rect.x0 - crop_padding_pt),
                    max(0.0, rect.y0 - crop_padding_pt),
                    min(page.rect.width, rect.x1 + crop_padding_pt),
                    min(page.rect.height, rect.y1 + crop_padding_pt),
                )
                crop_pix = page.get_pixmap(dpi=dpi, alpha=False, clip=clip)
                crop = Image.frombytes("RGB", (crop_pix.width, crop_pix.height), crop_pix.samples)
                figure_id = str(probe.get("id", ""))
                crops.append(
                    FigureCrop(
                        figure_id=figure_id,
                        page_num=page_num,
                        png_bytes=_png_bytes(crop),
                        width_px=crop.size[0],
                        height_px=crop.size[1],
                        dpi=dpi,
                        rect_pt=(rect.x0, rect.y0, rect.x1, rect.y1),
                    )
                )
                windows = _tile_windows(crop.size[0], crop.size[1], tile_size_px, tile_overlap_px)
                for idx, (x0, y0, x1, y1) in enumerate(windows):
                    tile_img = crop.crop((x0, y0, x1, y1))
                    tiles.append(
                        FigureTile(
                            figure_id=figure_id,
                            page_num=page_num,
                            png_bytes=_png_bytes(tile_img),
                            width_px=tile_img.size[0],
                            height_px=tile_img.size[1],
                            tile_index=idx,
                            tile_count=len(windows),
                        )
                    )
    return SpreadAuditPackage(
        spread_index=spread_index,
        page_numbers=list(page_numbers),
        png_bytes_list=full_pages,
        figure_probes=probes,
        source_by_figure=source_by_figure,
        expected_labels=expected_labels,
        figure_intents=figure_intents,
        overview_png_bytes_list=overviews,
        figure_crops=crops,
        figure_tiles=tiles,
        render_dpi=dpi,
        tile_size_px=tile_size_px,
        tile_overlap_px=tile_overlap_px,
    )


def verdict_from_defects(
    defects: Sequence[VisualDefect],
    patches: Optional[ArtDirectionPatchSet] = None,
    audit_trail: Optional[Sequence[str]] = None,
) -> CriticVerdict:
    """Collapse defects into a pass/warn/fail verdict."""
    defects = list(defects)
    if any(d.severity == "error" for d in defects):
        status: Literal["pass", "warn", "fail"] = "fail"
    elif defects:
        status = "warn"
    else:
        status = "pass"
    return CriticVerdict(
        status=status,
        defects=defects,
        patches=patches or ArtDirectionPatchSet(),
        audit_trail=list(audit_trail or []),
    )


def audit_document_channels(
    pdf_bytes: bytes,
    source: bytes,
    figure_probes: Sequence[Dict[str, Any]],
    *,
    plan: Any = None,
    expected_labels: Optional[Dict[str, List[str]]] = None,
    package_path: Optional[Path] = None,
    root: str = ".",
    safety_margin_pt: float = 6.0,
    dpi: int = 300,
    min_text_px: float = 12.0,
) -> List[VisualDefect]:
    """VCC-1.0.0 entry point: BOTH what-landed-where channels, reconciled.

    - pymupdf channel: ``audit_pdf_text_geometry`` (positions/geometry).
    - query channel: ``typst.query`` image-element sources, reconciled
      against landed raster images per LCC-1.0.0 §9.4 — a disagreement
      surfaces here as ``declaration_mismatch`` (evidence
      ``LCC-REC-001``), never a silent pass.
    - optional ``LayoutPlan``: per-image intent (``box_width_pt``) vs the
      landed probe rect → ``misplaced_figure``.

    Returns the combined defect list; wrap with ``verdict_from_defects``.
    """
    defects: List[VisualDefect] = list(
        audit_pdf_text_geometry(
            pdf_bytes=pdf_bytes,
            figure_probes=figure_probes,
            expected_labels=expected_labels,
            safety_margin_pt=safety_margin_pt,
            dpi=dpi,
            min_text_px=min_text_px,
        )
    )

    # Query-vs-pymupdf reconciliation (LCC-REC pattern, contract §9.4).
    from uape_layout import layout_composition as lcc

    for issue in lcc.reconcile_channels(
        pdf_bytes, source, root=root, package_path=package_path
    ):
        defects.append(
            VisualDefect(
                kind="declaration_mismatch",
                severity="error",
                source="deterministic",
                page_num=None,
                message=issue["detail"],
                evidence=issue.get("code", "LCC-REC-001"),
                confidence=1.0,
            )
        )

    # Plan intent vs landed geometry (LCC plan consumption).
    if plan is not None:
        probes_by_id = {
            str(p.get("id", "")): p for p in figure_probes
        }
        for img in getattr(plan, "images", []) or []:
            probe = probes_by_id.get(img.block_id)
            if probe is None:
                continue
            rect = _figure_rect(probe)
            if rect is None:
                continue
            landed_w = float(rect.width)
            intent_w = float(img.box_width_pt)
            if abs(landed_w - intent_w) > 2.0:
                defects.append(
                    VisualDefect(
                        kind="misplaced_figure",
                        severity="error",
                        source="deterministic",
                        figure_id=img.block_id,
                        page_num=int(probe.get("page", 1) or 1),
                        message=(
                            f"Figure {img.block_id!r} landed {landed_w:.1f}pt wide "
                            f"vs plan intent {intent_w:.1f}pt "
                            f"({abs(landed_w - intent_w):.1f}pt off)."
                        ),
                        bbox_pt=[rect.x0, rect.y0, rect.x1, rect.y1],
                        evidence="layout-plan",
                        confidence=1.0,
                    )
                )
    return defects


def package_fingerprint(package: SpreadAuditPackage) -> str:
    """Stable hash of the evidence a VLM verdict was based on."""
    digest = hashlib.sha256()
    digest.update(str(package.page_numbers).encode())
    for png in package.png_bytes_list:
        digest.update(png)
    for crop in package.figure_crops:
        digest.update(crop.figure_id.encode())
        digest.update(crop.png_bytes)
    for figure_id in sorted(package.source_by_figure):
        digest.update(figure_id.encode())
        digest.update(package.source_by_figure[figure_id].encode("utf-8", errors="replace"))
    return digest.hexdigest()
