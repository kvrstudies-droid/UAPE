"""UAPE Automatic Design Engine (ADE-1.0.0) — Phase 3 Increment 3 PageGeometry.

Single authoritative spatial source of truth (`R-ADE-GEO-001`) across Python
and Typst for `a4`, `a5`, `letter`, `legal`, `mobile`, and `custom` Studio trim.
Stdlib-only, deterministic, fail-closed on unknown presets or invalid margins.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple

from uape_layout.design_engine import AdeError, AdeFailure

MM_TO_PT: float = 72.0 / 25.4
CONTOUR_MIN_SIDE_PROSE_PT: float = 110.0


@dataclass(frozen=True)
class PageGeometry:
    preset: str
    orientation: str
    trim_w_pt: float
    trim_h_pt: float
    margin_top_pt: float
    margin_bottom_pt: float
    margin_left_pt: float
    margin_right_pt: float
    usable_w_pt: float
    usable_h_pt: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def max_figure_height_pt(self) -> float:
        return round(0.36 * self.usable_h_pt, 2)

    @property
    def mcq_keep_together_budget_pt(self) -> float:
        return round(0.65 * self.usable_h_pt, 2)

    def allows_contour_wrap(
        self,
        figure_w_pt: float,
        *,
        min_side_prose_pt: float = CONTOUR_MIN_SIDE_PROSE_PT,
    ) -> bool:
        return (self.usable_w_pt - figure_w_pt) >= min_side_prose_pt


# Exact R-ADE-GEO-001 preset table:
# (trim_w_pt, trim_h_pt, margin_top_pt, margin_bottom_pt, margin_left_pt, margin_right_pt)
_PRESET_SPECS_PT: Dict[str, Tuple[float, float, float, float, float, float]] = {
    "a4": (595.28, 841.89, 70.87, 70.87, 79.37, 79.37),
    "a5": (419.53, 595.28, 45.35, 45.35, 45.35, 45.35),
    "a6": (297.64, 419.53, 28.35, 28.35, 25.51, 25.51),
    "letter": (612.00, 792.00, 70.87, 70.87, 79.37, 79.37),
    "legal": (612.00, 1008.00, 70.87, 70.87, 79.37, 79.37),
    "mobile": (306.14, 544.25, 22.68, 22.68, 19.84, 19.84),
}


_PRESET_ALIASES: Dict[str, str] = {
    "us-letter": "letter",
    "us-legal": "legal",
}


def resolve_page_geometry(
    preset: str = "a4",
    *,
    orientation: str = "portrait",
    custom_trim_mm: Optional[Tuple[float, float]] = None,
    custom_margins_mm: Optional[Tuple[float, float, float, float]] = None,
) -> PageGeometry:
    """Return the authoritative `PageGeometry` for a preset or `custom` Studio trim."""
    raw_key = (preset or "a4").strip().lower()
    key = _PRESET_ALIASES.get(raw_key, raw_key)
    orient = (orientation or "portrait").strip().lower()
    if orient not in ("portrait", "landscape"):
        raise AdeError(AdeFailure.CLS, f"invalid orientation {orientation!r}")

    if key == "custom":
        if custom_trim_mm is None:
            raise AdeError(AdeFailure.CLS, "custom preset requires custom_trim_mm=(w_mm, h_mm)")
        w_mm, h_mm = custom_trim_mm
        if w_mm <= 0 or h_mm <= 0:
            raise AdeError(AdeFailure.CLS, f"custom trim must be positive, got {custom_trim_mm!r}")
        m_top_mm, m_bot_mm, m_left_mm, m_right_mm = custom_margins_mm or (20.0, 20.0, 20.0, 20.0)
        trim_w = round(w_mm * MM_TO_PT, 2)
        trim_h = round(h_mm * MM_TO_PT, 2)
        m_top = round(m_top_mm * MM_TO_PT, 2)
        m_bot = round(m_bot_mm * MM_TO_PT, 2)
        m_left = round(m_left_mm * MM_TO_PT, 2)
        m_right = round(m_right_mm * MM_TO_PT, 2)
    elif key in _PRESET_SPECS_PT:
        trim_w, trim_h, m_top, m_bot, m_left, m_right = _PRESET_SPECS_PT[key]
    else:
        raise AdeError(AdeFailure.CLS, f"unknown page_preset {preset!r}")

    if orient == "landscape":
        trim_w, trim_h = trim_h, trim_w

    usable_w = round(trim_w - m_left - m_right, 2)
    usable_h = round(trim_h - m_top - m_bot, 2)
    if usable_w <= 0 or usable_h <= 0:
        raise AdeError(
            AdeFailure.CLS,
            f"margins leave non-positive usable box ({usable_w}x{usable_h}pt) for {key!r}",
        )

    return PageGeometry(
        preset=key,
        orientation=orient,
        trim_w_pt=trim_w,
        trim_h_pt=trim_h,
        margin_top_pt=m_top,
        margin_bottom_pt=m_bot,
        margin_left_pt=m_left,
        margin_right_pt=m_right,
        usable_w_pt=usable_w,
        usable_h_pt=usable_h,
    )
