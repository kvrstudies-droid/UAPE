"""UAPE Automatic Design Engine (ADE-1.0.0) — Phase 3 Increment 2 Token Resolver.

Stdlib-only, pure, deterministic token resolver over typed IR blocks.
Reuses `classify_ade_block` without widening the closed role taxonomy;
unknown blocks fail closed with `ADE-CLS-001`.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from uape_layout.design_engine import (
    AdeError,
    AdeFailure,
    classify_ade_block,
)


def _snap_quarter_pt(value: float) -> float:
    return round(value * 4.0) / 4.0


@dataclass(frozen=True)
class DesignTokens:
    role: str
    sub_role: Optional[str]
    font_size_pt: float
    weight: str
    slant: str
    leading_mult: float
    gap_before_pt: float
    gap_after_pt: float
    alignment: str
    keep_together: bool
    page_break_policy: str
    colour_role: str
    surface_mode: str = "light"
    gradient: Optional[Dict[str, Any]] = None
    corner_radius_pt: float = 0.0
    accessibility_rules: Tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["accessibility_rules"] = list(self.accessibility_rules)
        return d


# Base token table (10.5pt A4 reference; modular scaling & PageGeometry land in Inc 3/4)
_BASE_SIZE_PT = 10.5
_HEADING_SCALES: Dict[int, float] = {
    1: 1.728,  # 18.0pt
    2: 1.440,  # 15.0pt
    3: 1.200,  # 12.5pt
    4: 1.100,  # 11.5pt
    5: 1.050,  # 11.0pt
    6: 1.000,  # 10.5pt
}

_TITLE_SCALES: Dict[str, float] = {
    "chapter": 2.074,   # 21.75pt
    "section": 1.728,   # 18.0pt
    "appendix": 1.728,  # 18.0pt
}

_CALLOUT_COLOUR_ROLES: Dict[str, str] = {
    "note": "accent",
    "info": "accent",
    "tip": "accent",
    "warning": "danger",
    "example": "surface_muted",
    "definition": "accent",
    "theorem": "accent",
    "diagnostic": "danger",
}


def resolve_role_tokens(
    role: str,
    sub_role: Optional[str] = None,
    *,
    lang: str = "en",
    content_type: str = "section",
) -> DesignTokens:
    """Resolve a closed `(role, sub_role)` pair into deterministic `DesignTokens`."""
    leading_base = 1.15 if lang.lower().startswith("te") else 1.0

    if role == "title":
        scale = _TITLE_SCALES.get(sub_role or content_type, 1.728)
        return DesignTokens(
            role="title",
            sub_role=sub_role or content_type,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * scale),
            weight="bold",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=0.0,
            gap_after_pt=16.0,
            alignment="left",
            keep_together=True,
            page_break_policy="sticky_with_next",
            colour_role="ink",
        )

    if role in ("heading", "subheading"):
        lvl = 1
        if sub_role and sub_role.startswith("heading-"):
            try:
                lvl = int(sub_role.split("-", 1)[1])
            except ValueError:
                lvl = 1
        scale = _HEADING_SCALES.get(lvl, 1.0)
        gap_after = 10.0 if lvl == 1 else 6.0
        gap_before = _snap_quarter_pt(gap_after * 1.5)
        return DesignTokens(
            role=role,
            sub_role=sub_role or f"heading-{lvl}",
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * scale),
            weight="bold",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=gap_before,
            gap_after_pt=gap_after,
            alignment="left",
            keep_together=True,
            page_break_policy="sticky_with_next",
            colour_role="ink",
        )

    if role == "body":
        return DesignTokens(
            role="body",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=0.0,
            gap_after_pt=8.0,
            alignment="justify",
            keep_together=False,
            page_break_policy="auto",
            colour_role="ink",
        )

    if role == "code-block":
        return DesignTokens(
            role="code-block",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.88),
            weight="regular",
            slant="normal",
            leading_mult=1.0,
            gap_before_pt=6.0,
            gap_after_pt=8.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="surface_muted",
            corner_radius_pt=3.0,
        )

    if role == "list":
        return DesignTokens(
            role="list",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=2.0,
            gap_after_pt=8.0,
            alignment="left",
            keep_together=False,
            page_break_policy="auto",
            colour_role="ink",
        )

    if role == "table":
        return DesignTokens(
            role="table",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.92),
            weight="regular",
            slant="normal",
            leading_mult=1.0,
            gap_before_pt=6.0,
            gap_after_pt=10.0,
            alignment="left",
            keep_together=False,
            page_break_policy="auto",
            colour_role="line",
        )

    if role == "mcq":
        return DesignTokens(
            role="mcq",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=8.0,
            gap_after_pt=10.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="ink",
        )

    if role == "callout":
        c_role = _CALLOUT_COLOUR_ROLES.get(sub_role or "note", "accent")
        return DesignTokens(
            role="callout",
            sub_role=sub_role or "note",
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.96),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=6.0,
            gap_after_pt=10.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role=c_role,
            corner_radius_pt=3.0,
            accessibility_rules=("non_colour_label_required",),
        )

    if role == "source-attribution":
        return DesignTokens(
            role="source-attribution",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.85),
            weight="regular",
            slant="italic",
            leading_mult=leading_base,
            gap_before_pt=0.0,
            gap_after_pt=6.0,
            alignment="left",
            keep_together=True,
            page_break_policy="sticky_with_prev",
            colour_role="muted",
        )

    if role in ("figure", "stem"):
        return DesignTokens(
            role=role,
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.85),
            weight="regular",
            slant="normal",
            leading_mult=1.0,
            gap_before_pt=6.0,
            gap_after_pt=10.0,
            alignment="center",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="ink",
        )

    if role in ("math-display", "math-inline"):
        return DesignTokens(
            role=role,
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="regular",
            slant="normal",
            leading_mult=1.0,
            gap_before_pt=6.0 if role == "math-display" else 0.0,
            gap_after_pt=8.0 if role == "math-display" else 0.0,
            alignment="center" if role == "math-display" else "left",
            keep_together=True,
            page_break_policy="avoid_inside" if role == "math-display" else "auto",
            colour_role="ink",
        )

    if role == "promotion":
        return DesignTokens(
            role="promotion",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.95),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=10.0,
            gap_after_pt=8.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="accent",
            corner_radius_pt=6.0,
        )

    raise AdeError(AdeFailure.CLS, f"unknown design role {role!r} at token resolver")


def resolve_mcq_part_tokens(
    block: Any,
    *,
    lang: str = "en",
) -> Dict[str, DesignTokens]:
    """Resolve per-part `DesignTokens` for a validated `McqNode`."""
    role, _ = classify_ade_block(block)
    if role != "mcq":
        raise AdeError(AdeFailure.CLS, f"expected mcq block, got {role!r}")

    leading_base = 1.15 if lang.lower().startswith("te") else 1.0
    parts: Dict[str, DesignTokens] = {
        "mcq-stem": DesignTokens(
            role="mcq-stem",
            sub_role=None,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="medium",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=8.0,
            gap_after_pt=4.0,
            alignment="left",
            keep_together=True,
            page_break_policy="sticky_with_next",
            colour_role="ink",
        ),
        "mcq-answer": DesignTokens(
            role="mcq-answer",
            sub_role=None,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="bold",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=4.0,
            gap_after_pt=4.0,
            alignment="left",
            keep_together=True,
            page_break_policy="sticky_with_prev",
            colour_role="accent",
            accessibility_rules=("non_colour_label_required",),
        ),
    }

    for opt in getattr(block, "options", []) or []:
        label = str(getattr(opt, "label", "")).strip().lower()
        key = f"mcq-option-{label}" if label else "mcq-option"
        parts[key] = DesignTokens(
            role="mcq-option",
            sub_role=key,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=2.0,
            gap_after_pt=2.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="ink",
        )

    if getattr(block, "explanation", None):
        parts["mcq-explanation"] = DesignTokens(
            role="mcq-explanation",
            sub_role=None,
            font_size_pt=_snap_quarter_pt(_BASE_SIZE_PT * 0.95),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=4.0,
            gap_after_pt=8.0,
            alignment="left",
            keep_together=False,
            page_break_policy="sticky_with_prev",
            colour_role="ink",
        )

    return parts


def resolve_block_tokens(
    block: Any,
    *,
    content_type: str = "section",
) -> DesignTokens:
    """Classify an IR block via `classify_ade_block` and resolve its `DesignTokens`."""
    role, sub_role = classify_ade_block(block)
    lang = str(getattr(block, "lang", "en") or "en")
    return resolve_role_tokens(role, sub_role, lang=lang, content_type=content_type)


def resolve_document_tokens(
    blocks: Sequence[Any],
    *,
    content_type: str = "section",
) -> List[Tuple[str, DesignTokens]]:
    """Resolve `DesignTokens` for every block in a `DocumentIR`."""
    return [
        (str(getattr(blk, "id", "")), resolve_block_tokens(blk, content_type=content_type))
        for blk in blocks
    ]
