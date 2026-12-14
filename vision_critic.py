from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Literal, Optional, Sequence, Tuple, Union
import numpy as np
import pymupdf
from pydantic import BaseModel, Field

try:
    from uape_layout.figure_telemetry import FigureTelemetry
    from uape_layout.pagination_dp import PageGeometrySpec
except ImportError:
    from figure_telemetry import FigureTelemetry
    from pagination_dp import PageGeometrySpec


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
class SpreadAuditPackage:
    spread_index: int
    page_numbers: List[int]
    png_bytes_list: List[bytes]
    figure_probes: List[Dict[str, Any]]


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
            fy1 = fy0 + max(0.0, float(fig.get("height_pt", 0.0)) - 2.0 * inset_tolerance_pt)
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
