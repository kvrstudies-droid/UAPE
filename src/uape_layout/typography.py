"""Unified TypographyProfile model and deterministic auto-resolver.

Produces JSON-serializable settings for ``sys.inputs.typography_profile``
in ``master.typ`` without altering the default render path when omitted.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Dict, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict

TypographyPreset = Literal["auto", "telugu_book", "english_default", "compact_mobile"]
TextAlign = Literal["left", "center", "right", "justify"]
TopEdge = Literal["ascender", "cap-height", "x-height", "baseline", "bounds"]
BottomEdge = Literal["baseline", "descender", "bounds"]
TeluguEmphMode = Literal["auto", "italic", "bold", "accent"]

_NARROW_PAGE_PRESETS = frozenset({"mobile", "a6"})
_TELUGU_RANGE_START = "\u0c00"
_TELUGU_RANGE_END = "\u0c7f"


class TypographyProfile(BaseModel):
    """Opt-in document typography configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    preset: TypographyPreset = "auto"
    align: Optional[TextAlign] = None
    justify: Optional[bool] = None
    leading_em: Optional[float] = None
    spacing_em: Optional[float] = None
    first_line_indent_em: float = 0.0
    hanging_indent_em: float = 0.0
    top_edge: Optional[TopEdge] = None
    bottom_edge: Optional[BottomEdge] = None
    tracking_min_em: float = 0.0
    tracking_max_em: float = 0.0
    hyphenate: Optional[bool] = None
    tabular_tables: bool = False
    telugu_emph_mode: TeluguEmphMode = "auto"


def _get(obj: Any, attr: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(attr, default)
    return getattr(obj, attr, default)


def _has_telugu_chars(value: Any) -> bool:
    return isinstance(value, str) and any(
        _TELUGU_RANGE_START <= ch <= _TELUGU_RANGE_END for ch in value
    )


def _spans_have_telugu(spans: Any) -> bool:
    if not isinstance(spans, Sequence) or isinstance(spans, (str, bytes)):
        return False
    for span in spans:
        if _has_telugu_chars(_get(span, "text")):
            return True
        if _has_telugu_chars(_get(span, "latex")):
            return True
    return False


def _nested_spans_have_telugu(groups: Any) -> bool:
    if not isinstance(groups, Sequence) or isinstance(groups, (str, bytes)):
        return False
    for group in groups:
        if _spans_have_telugu(group):
            return True
    return False


def manifest_has_telugu(manifest: Any) -> bool:
    """Return True if a manifest declares or contains Telugu script/metadata."""
    if manifest is None:
        return False

    default_lang = _get(manifest, "default_lang")
    if isinstance(default_lang, str) and default_lang.lower().startswith("te"):
        return True

    if _get(manifest, "font_primary_te") or _get(manifest, "font_sans_te"):
        return True

    if _has_telugu_chars(_get(manifest, "doc_title")):
        return True

    blocks = _get(manifest, "blocks") or ()
    for block in blocks:
        for text_attr in (
            "caption",
            "alt_text",
            "fallback_summary",
            "title",
            "heading",
            "summary",
            "reader_message",
            "code",
        ):
            if _has_telugu_chars(_get(block, text_attr)):
                return True

        expected_labels = _get(block, "expected_labels")
        if isinstance(expected_labels, Sequence) and not isinstance(
            expected_labels, (str, bytes)
        ):
            if any(_has_telugu_chars(lbl) for lbl in expected_labels):
                return True

        if _spans_have_telugu(_get(block, "spans")):
            return True
        if _spans_have_telugu(_get(block, "stem")):
            return True
        if _nested_spans_have_telugu(_get(block, "items")):
            return True
        if _nested_spans_have_telugu(_get(block, "links")):
            return True
        if _nested_spans_have_telugu(_get(block, "explanation")):
            return True

        headers = _get(block, "headers")
        if isinstance(headers, Sequence) and not isinstance(headers, (str, bytes)):
            for cell in headers:
                if _spans_have_telugu(_get(cell, "spans")):
                    return True

        rows = _get(block, "rows")
        if isinstance(rows, Sequence) and not isinstance(rows, (str, bytes)):
            for row in rows:
                if isinstance(row, Sequence) and not isinstance(row, (str, bytes)):
                    for cell in row:
                        if _spans_have_telugu(_get(cell, "spans")):
                            return True

        options = _get(block, "options")
        if isinstance(options, Sequence) and not isinstance(options, (str, bytes)):
            for opt in options:
                if _has_telugu_chars(_get(opt, "label")):
                    return True
                if _spans_have_telugu(_get(opt, "content")):
                    return True

    return False


def _coerce_profile(
    profile: Union[TypographyProfile, Dict[str, Any], str],
) -> TypographyProfile:
    if isinstance(profile, TypographyProfile):
        return profile
    if isinstance(profile, str):
        return TypographyProfile(preset=profile)  # type: ignore[arg-type]
    if isinstance(profile, Mapping):
        return TypographyProfile.model_validate(dict(profile))
    raise TypeError(f"Unsupported typography profile type: {type(profile).__name__}")


def resolve_typography_profile(
    profile: Optional[Union[TypographyProfile, Dict[str, Any], str]],
    *,
    default_lang: str = "en",
    page_preset: Optional[str] = None,
    has_telugu: bool = False,
    font_primary_te: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Resolve an opt-in typography profile into a flat deterministic JSON dict."""
    if profile is None:
        return None

    model = _coerce_profile(profile)
    is_telugu = bool(
        has_telugu
        or (isinstance(default_lang, str) and default_lang.lower().startswith("te"))
        or font_primary_te
    )
    is_narrow = page_preset in _NARROW_PAGE_PRESETS
    tiro_italic = font_primary_te == "Tiro Telugu"

    if model.preset == "auto":
        if is_telugu:
            base: Dict[str, Any] = {
                "align": "left",
                "justify": not is_narrow,
                "leading_em": 0.90,
                "spacing_em": 1.35,
                "top_edge": "bounds",
                "bottom_edge": "bounds",
                "tracking_min_em": -0.01,
                "tracking_max_em": 0.02,
                "hyphenate": False,
                "tabular_tables": True,
                "telugu_emph_mode": "italic" if tiro_italic else "bold",
            }
        else:
            base = {
                "align": "left",
                "justify": not is_narrow,
                "leading_em": 0.72,
                "spacing_em": 1.25,
                "top_edge": "ascender",
                "bottom_edge": "descender",
                "tracking_min_em": 0.0,
                "tracking_max_em": 0.0,
                "hyphenate": True,
                "tabular_tables": True,
                "telugu_emph_mode": "italic",
            }
    elif model.preset == "telugu_book":
        base = {
            "align": "left",
            "justify": True,
            "leading_em": 0.90,
            "spacing_em": 1.35,
            "top_edge": "bounds",
            "bottom_edge": "bounds",
            "tracking_min_em": -0.01,
            "tracking_max_em": 0.02,
            "hyphenate": False,
            "tabular_tables": True,
            "telugu_emph_mode": "italic" if tiro_italic else "bold",
        }
    elif model.preset == "english_default":
        base = {
            "align": "left",
            "justify": True,
            "leading_em": 0.72,
            "spacing_em": 1.25,
            "top_edge": "ascender",
            "bottom_edge": "descender",
            "tracking_min_em": 0.0,
            "tracking_max_em": 0.0,
            "hyphenate": True,
            "tabular_tables": True,
            "telugu_emph_mode": "italic",
        }
    else:  # "compact_mobile"
        if is_telugu:
            base = {
                "align": "left",
                "justify": False,
                "leading_em": 0.85,
                "spacing_em": 1.20,
                "top_edge": "bounds",
                "bottom_edge": "bounds",
                "tracking_min_em": -0.01,
                "tracking_max_em": 0.02,
                "hyphenate": False,
                "tabular_tables": True,
                "telugu_emph_mode": "italic" if tiro_italic else "bold",
            }
        else:
            base = {
                "align": "left",
                "justify": False,
                "leading_em": 0.68,
                "spacing_em": 1.10,
                "top_edge": "ascender",
                "bottom_edge": "descender",
                "tracking_min_em": 0.0,
                "tracking_max_em": 0.0,
                "hyphenate": False,
                "tabular_tables": True,
                "telugu_emph_mode": "italic",
            }

    fields_set = model.model_fields_set
    return {
        "preset": model.preset,
        "align": model.align if model.align is not None else base["align"],
        "justify": bool(model.justify) if model.justify is not None else bool(base["justify"]),
        "leading_em": float(model.leading_em) if model.leading_em is not None else float(base["leading_em"]),
        "spacing_em": float(model.spacing_em) if model.spacing_em is not None else float(base["spacing_em"]),
        "first_line_indent_em": float(model.first_line_indent_em),
        "hanging_indent_em": float(model.hanging_indent_em),
        "top_edge": model.top_edge if model.top_edge is not None else base["top_edge"],
        "bottom_edge": model.bottom_edge if model.bottom_edge is not None else base["bottom_edge"],
        "tracking_min_em": (
            float(model.tracking_min_em)
            if "tracking_min_em" in fields_set
            else float(base["tracking_min_em"])
        ),
        "tracking_max_em": (
            float(model.tracking_max_em)
            if "tracking_max_em" in fields_set
            else float(base["tracking_max_em"])
        ),
        "hyphenate": bool(model.hyphenate) if model.hyphenate is not None else bool(base["hyphenate"]),
        "tabular_tables": (
            bool(model.tabular_tables)
            if "tabular_tables" in fields_set
            else bool(base["tabular_tables"])
        ),
        "telugu_emph_mode": (
            model.telugu_emph_mode
            if model.telugu_emph_mode != "auto"
            else base["telugu_emph_mode"]
        ),
    }
