"""UAPE Automatic Design Engine (ADE-1.0.0) — Phase 3 Increment 2 Token Resolver.

Stdlib-only, pure, deterministic token resolver over typed IR blocks.
Reuses `classify_ade_block` without widening the closed role taxonomy;
unknown blocks fail closed with `ADE-CLS-001`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from uape_layout.color_engine import contrast_ratio
from uape_layout.design_engine import (
    AdeError,
    AdeFailure,
    classify_ade_block,
)
from uape_layout.design_engine_geometry import resolve_page_geometry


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


_BASE_SIZE_PT = 10.5
_PRESET_BASE_PT: Dict[str, float] = {
    "a4": 10.5,
    "letter": 10.5,
    "legal": 10.5,
    "a5": 10.0,
    "mobile": 9.5,
}

_HEADING_SCALES: Dict[int, float] = {
    1: 1.70,
    2: 1.40,
    3: 1.22,
    4: 1.12,
    5: 1.06,
    6: 1.00,
}

_TITLE_SCALES: Dict[str, float] = {
    "chapter": 2.15,
    "section": 1.90,
    "appendix": 1.90,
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


def _base_size_for_preset(page_preset: str) -> float:
    geom = resolve_page_geometry(page_preset)
    if geom.preset in _PRESET_BASE_PT:
        return _PRESET_BASE_PT[geom.preset]
    if geom.usable_w_pt < 300.0:
        return 9.5
    if geom.usable_w_pt < 360.0:
        return 10.0
    return _BASE_SIZE_PT


def validate_gestalt_proximity(tokens: DesignTokens) -> None:
    """Enforce Gestalt proximity (`gap_before_pt >= 1.5 * gap_after_pt`) on headings."""
    if tokens.role in ("heading", "subheading"):
        if tokens.gap_before_pt < 1.5 * tokens.gap_after_pt:
            raise AdeError(
                AdeFailure.CLS,
                f"Gestalt proximity violated for {tokens.role}: "
                f"gap_before_pt ({tokens.gap_before_pt}) < 1.5 * gap_after_pt ({tokens.gap_after_pt})",
            )


DEFAULT_LIGHT_PALETTE: Dict[str, str] = {
    "paper": "#FFFFFF",
    "ink": "#111827",
    "accent": "#0B57D0",
    "danger": "#C62828",
    "surface_muted": "#F3F4F6",
    "line": "#6B7280",
    "muted": "#4B5563",
}

DEFAULT_DARK_VIBRANT_PALETTE: Dict[str, str] = {
    "paper": "#0F172A",
    "ink": "#F8FAFC",
    "accent": "#38BDF8",
    "danger": "#F87171",
    "surface_muted": "#1E293B",
    "grad_start": "#0F172A",
    "grad_end": "#1E293B",
    "line": "#334155",
    "muted": "#CBD5E1",
}


def validate_digital_contrast(
    tokens: DesignTokens,
    *,
    media_target: str = "print",
    palette: Optional[Dict[str, str]] = None,
) -> None:
    """Enforce R-ADE-UI-001: print forbids gradient/dark_vibrant; digital checks 4.5:1 WCAG."""
    if media_target not in ("print", "digital"):
        raise AdeError(AdeFailure.CLS, f"invalid media_target {media_target!r}")
    if media_target == "print":
        if tokens.surface_mode != "light" or tokens.gradient is not None:
            raise AdeError(
                AdeFailure.CLS,
                f"media_target='print' forbids surface_mode={tokens.surface_mode!r} / gradient={tokens.gradient!r}",
            )
        return

    pal = palette or (
        DEFAULT_DARK_VIBRANT_PALETTE
        if tokens.surface_mode == "dark_vibrant"
        else DEFAULT_LIGHT_PALETTE
    )
    ink_hex = pal.get("ink", "#F8FAFC" if tokens.surface_mode == "dark_vibrant" else "#111827")

    if tokens.surface_mode == "dark_vibrant":
        surface_hex = pal.get("paper", "#0F172A")
        ratio = contrast_ratio(ink_hex, surface_hex)
        if ratio < 4.5:
            raise AdeError(
                AdeFailure.CLS,
                f"dark_vibrant surface contrast {ratio:.2f}:1 < 4.5:1 ({ink_hex} on {surface_hex})",
            )

    if tokens.gradient is not None:
        s1_role = tokens.gradient["start_colour_role"]
        s2_role = tokens.gradient["end_colour_role"]
        if s1_role not in pal or s2_role not in pal:
            raise AdeError(
                AdeFailure.CLS,
                f"gradient colour role missing from palette: {s1_role!r}, {s2_role!r}",
            )
        r1 = contrast_ratio(ink_hex, pal[s1_role])
        r2 = contrast_ratio(ink_hex, pal[s2_role])
        if min(r1, r2) < 4.5:
            raise AdeError(
                AdeFailure.CLS,
                f"gradient endpoint contrast {min(r1, r2):.2f}:1 < 4.5:1",
            )


def resolve_role_tokens(
    role: str,
    sub_role: Optional[str] = None,
    *,
    lang: str = "en",
    content_type: str = "section",
    page_preset: str = "a4",
    media_target: str = "print",
    palette: Optional[Dict[str, str]] = None,
) -> DesignTokens:
    """Resolve a closed `(role, sub_role)` pair into deterministic `DesignTokens`."""
    if media_target not in ("print", "digital"):
        raise AdeError(AdeFailure.CLS, f"invalid media_target {media_target!r}")
    base_pt = _base_size_for_preset(page_preset)
    leading_base = 1.15 if lang.lower().startswith("te") else 1.0

    if role == "title":
        scale = _TITLE_SCALES.get(sub_role or content_type, 1.90)
        return DesignTokens(
            role="title",
            sub_role=sub_role or content_type,
            font_size_pt=_snap_quarter_pt(base_pt * scale),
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
        tok = DesignTokens(
            role=role,
            sub_role=sub_role or f"heading-{lvl}",
            font_size_pt=_snap_quarter_pt(base_pt * scale),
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
        validate_gestalt_proximity(tok)
        return tok

    if role == "body":
        return DesignTokens(
            role="body",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.88),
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
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.92),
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
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.96),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.85),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.85),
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
            font_size_pt=_snap_quarter_pt(base_pt),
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
        if media_target == "digital":
            tok = DesignTokens(
                role="promotion",
                sub_role=sub_role,
                font_size_pt=_snap_quarter_pt(base_pt * 0.95),
                weight="regular",
                slant="normal",
                leading_mult=leading_base,
                gap_before_pt=10.0,
                gap_after_pt=8.0,
                alignment="left",
                keep_together=True,
                page_break_policy="avoid_inside",
                colour_role="accent",
                surface_mode="dark_vibrant",
                gradient={
                    "start_colour_role": "grad_start",
                    "end_colour_role": "grad_end",
                    "angle_deg": 135,
                },
                corner_radius_pt=6.0,
            )
            validate_digital_contrast(tok, media_target=media_target, palette=palette)
            return tok
        tok = DesignTokens(
            role="promotion",
            sub_role=sub_role,
            font_size_pt=_snap_quarter_pt(base_pt * 0.95),
            weight="regular",
            slant="normal",
            leading_mult=leading_base,
            gap_before_pt=10.0,
            gap_after_pt=8.0,
            alignment="left",
            keep_together=True,
            page_break_policy="avoid_inside",
            colour_role="accent",
            surface_mode="light",
            gradient=None,
            corner_radius_pt=0.0,
        )
        validate_digital_contrast(tok, media_target=media_target, palette=palette)
        return tok

    raise AdeError(AdeFailure.CLS, f"unknown design role {role!r} at token resolver")


def resolve_mcq_part_tokens(
    block: Any,
    *,
    lang: str = "en",
    page_preset: str = "a4",
) -> Dict[str, DesignTokens]:
    """Resolve per-part `DesignTokens` for a validated `McqNode`."""
    role, _ = classify_ade_block(block)
    if role != "mcq":
        raise AdeError(AdeFailure.CLS, f"expected mcq block, got {role!r}")

    base_pt = _base_size_for_preset(page_preset)
    leading_base = 1.15 if lang.lower().startswith("te") else 1.0
    parts: Dict[str, DesignTokens] = {
        "mcq-stem": DesignTokens(
            role="mcq-stem",
            sub_role=None,
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt),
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
            font_size_pt=_snap_quarter_pt(base_pt * 0.95),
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


def _cell_char_len(cell: Any) -> int:
    total = 0
    for sp in getattr(cell, "spans", []) or []:
        if getattr(sp, "kind", None) == "math":
            total += len(getattr(sp, "latex", "") or "")
        else:
            total += len(getattr(sp, "text", "") or "")
    return total


def compute_proportional_column_widths(
    headers: Sequence[Any],
    rows: Sequence[Sequence[Any]],
    *,
    col_count: Optional[int] = None,
    min_chars: float = 4.0,
) -> List[float]:
    """Compute proportional `TableNode.column_widths` from cell content lengths.

    Equal-width tables produce exact `[1.0, 1.0, ...]` weights; mixed-width
    tables produce strictly larger weights for wider columns.
    """
    n_cols = col_count if col_count is not None else max(
        len(headers), max((len(r) for r in rows), default=0)
    )
    if n_cols <= 0:
        return []
    max_lens = [min_chars] * n_cols
    for row in ([headers] if headers else []) + list(rows):
        for c_idx in range(min(n_cols, len(row))):
            clen = float(_cell_char_len(row[c_idx]))
            if clen > max_lens[c_idx]:
                max_lens[c_idx] = clen
    floor = min(max_lens)
    return [round(val / floor, 3) for val in max_lens]


def resolve_block_tokens(
    block: Any,
    *,
    content_type: str = "section",
    page_preset: str = "a4",
    media_target: str = "print",
    palette: Optional[Dict[str, str]] = None,
) -> DesignTokens:
    """Classify an IR block via `classify_ade_block` and resolve its `DesignTokens`."""
    role, sub_role = classify_ade_block(block)
    lang = str(getattr(block, "lang", "en") or "en")
    return resolve_role_tokens(
        role,
        sub_role,
        lang=lang,
        content_type=content_type,
        page_preset=page_preset,
        media_target=media_target,
        palette=palette,
    )


def resolve_document_tokens(
    blocks: Sequence[Any],
    *,
    content_type: str = "section",
    page_preset: str = "a4",
    media_target: str = "print",
    palette: Optional[Dict[str, str]] = None,
) -> List[Tuple[str, DesignTokens]]:
    """Resolve `DesignTokens` for every block in a `DocumentIR`."""
    return [
        (
            str(getattr(blk, "id", "")),
            resolve_block_tokens(
                blk,
                content_type=content_type,
                page_preset=page_preset,
                media_target=media_target,
                palette=palette,
            ),
        )
        for blk in blocks
    ]


def _canonical_ir_sha256(blocks: Sequence[Any]) -> str:
    payload = [
        blk.model_dump(mode="json") if hasattr(blk, "model_dump") else str(blk)
        for blk in blocks
    ]
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_design_plan(
    blocks: Sequence[Any],
    *,
    token_set: str = "ade-v1",
    content_type: str = "section",
    page_preset: str = "a4",
    media_target: Optional[str] = None,
    lang: str = "en",
    palette: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Build a schema-conformant, deterministic ADE-1.0.0 `DesignPlan` dict."""
    geom = resolve_page_geometry(page_preset)
    effective_media = media_target or ("digital" if geom.preset == "mobile" else "print")
    resolved = resolve_document_tokens(
        blocks,
        content_type=content_type,
        page_preset=page_preset,
        media_target=effective_media,
        palette=palette,
    )
    block_tokens = {bid: tok.to_dict() for bid, tok in resolved}
    for tok in (t for _, t in resolved):
        validate_digital_contrast(tok, media_target=effective_media, palette=palette)

    return {
        "contract": "ade",
        "ade_version": "1.0.0",
        "token_set": token_set,
        "ir_sha256": _canonical_ir_sha256(blocks),
        "content_type": content_type,
        "media_target": effective_media,
        "lang": lang,
        "geometry": geom.to_dict(),
        "block_tokens": block_tokens,
    }


def plan_reproducible_bytes(plan: Dict[str, Any]) -> bytes:
    """Serialize a `DesignPlan` deterministically (no wall clock, sorted keys)."""
    return json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("utf-8")


def design_plan_to_layout_state(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Project an ADE `DesignPlan` onto the `layout_state.overrides` channel."""
    overrides: Dict[str, Dict[str, Any]] = {}
    for bid, tok in plan.get("block_tokens", {}).items():
        overrides[bid] = {
            "leading_mult": tok["leading_mult"],
            "gap_after_pt": tok["gap_after_pt"],
            "page_break_before": tok["page_break_policy"] == "break_before",
        }
    return {
        "overrides": overrides,
        "ade_tokens": plan.get("block_tokens", {}),
        "ade_plan": {
            "contract": plan["contract"],
            "ade_version": plan["ade_version"],
            "token_set": plan["token_set"],
            "ir_sha256": plan["ir_sha256"],
            "media_target": plan["media_target"],
            "geometry": plan["geometry"],
        },
    }
