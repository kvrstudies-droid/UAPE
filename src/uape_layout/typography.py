"""Unified TypographyProfile model and deterministic auto-resolver.

Produces JSON-serializable settings for ``sys.inputs.typography_profile``
in ``master.typ`` without altering the default render path when omitted.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict

from uape_layout.design_engine_geometry import resolve_page_geometry
from uape_layout.font_metrics import FontVerticalMetrics, aggregate_document_metrics

TypographyPreset = Literal["auto", "telugu_book", "english_default", "compact_mobile"]
TextAlign = Literal["left", "center", "right", "justify"]
TopEdge = Literal["ascender", "cap-height", "x-height", "baseline", "bounds"]
BottomEdge = Literal["baseline", "descender", "bounds"]
TeluguEmphMode = Literal["auto", "italic", "bold", "accent"]

_NARROW_PAGE_PRESETS = frozenset({"mobile", "a6"})
_DEFAULT_BODY_SIZE_PT: Dict[str, float] = {
    "mobile": 9.5,
    "a6": 9.5,
}
_TELUGU_RANGE_START = "\u0c00"
_TELUGU_RANGE_END = "\u0c7f"

# Telugu orthographic cluster patterns with U+0C4D virama stacking or
# multiple dependent vowel-sign combinations.
_TELUGU_CONSONANT_CLS = r"\u0C15-\u0C39\u0C58-\u0C5A"
_TELUGU_VOWEL_SIGN_CLS = r"\u0C3E-\u0C4C\u0C55\u0C56\u0C62\u0C63"
_TELUGU_MARK_CLS = r"\u0C00-\u0C04"
_DENSE_TELUGU_CONJUNCT_RE = re.compile(
    rf"(?:[{_TELUGU_CONSONANT_CLS}]\u0C4D)+[{_TELUGU_CONSONANT_CLS}]"
    rf"[{_TELUGU_VOWEL_SIGN_CLS}{_TELUGU_MARK_CLS}]*"
    rf"|"
    rf"[{_TELUGU_CONSONANT_CLS}][{_TELUGU_VOWEL_SIGN_CLS}]{{2,}}[{_TELUGU_MARK_CLS}]*"
)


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

    @property
    def leading_explicit(self) -> bool:
        """Return True when the caller explicitly pinned ``leading_em``."""
        return self.leading_em is not None


def _get(obj: Any, attr: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(attr, default)
    return getattr(obj, attr, default)


def _has_telugu_chars(value: Any) -> bool:
    return isinstance(value, str) and any(
        _TELUGU_RANGE_START <= ch <= _TELUGU_RANGE_END for ch in value
    )


def _iter_span_texts(spans: Any) -> Iterator[str]:
    if not isinstance(spans, Sequence) or isinstance(spans, (str, bytes)):
        return
    for span in spans:
        text = _get(span, "text")
        if isinstance(text, str):
            yield text
        latex = _get(span, "latex")
        if isinstance(latex, str):
            yield latex


def _iter_nested_span_texts(groups: Any) -> Iterator[str]:
    if not isinstance(groups, Sequence) or isinstance(groups, (str, bytes)):
        return
    for group in groups:
        yield from _iter_span_texts(group)


def _iter_manifest_texts(manifest: Any) -> Iterator[str]:
    if manifest is None:
        return
    if isinstance(manifest, str):
        yield manifest
        return

    doc_title = _get(manifest, "doc_title")
    if isinstance(doc_title, str):
        yield doc_title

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
            val = _get(block, text_attr)
            if isinstance(val, str):
                yield val

        expected_labels = _get(block, "expected_labels")
        if isinstance(expected_labels, Sequence) and not isinstance(
            expected_labels, (str, bytes)
        ):
            for lbl in expected_labels:
                if isinstance(lbl, str):
                    yield lbl

        yield from _iter_span_texts(_get(block, "spans"))
        yield from _iter_span_texts(_get(block, "stem"))
        yield from _iter_nested_span_texts(_get(block, "items"))
        yield from _iter_nested_span_texts(_get(block, "links"))
        yield from _iter_nested_span_texts(_get(block, "explanation"))

        headers = _get(block, "headers")
        if isinstance(headers, Sequence) and not isinstance(headers, (str, bytes)):
            for cell in headers:
                yield from _iter_span_texts(_get(cell, "spans"))

        rows = _get(block, "rows")
        if isinstance(rows, Sequence) and not isinstance(rows, (str, bytes)):
            for row in rows:
                if isinstance(row, Sequence) and not isinstance(row, (str, bytes)):
                    for cell in row:
                        yield from _iter_span_texts(_get(cell, "spans"))

        options = _get(block, "options")
        if isinstance(options, Sequence) and not isinstance(options, (str, bytes)):
            for opt in options:
                lbl = _get(opt, "label")
                if isinstance(lbl, str):
                    yield lbl
                yield from _iter_span_texts(_get(opt, "content"))


def manifest_has_telugu(manifest: Any) -> bool:
    """Return True if a manifest declares or contains Telugu script/metadata."""
    if manifest is None:
        return False

    default_lang = _get(manifest, "default_lang")
    if isinstance(default_lang, str) and default_lang.lower().startswith("te"):
        return True

    if _get(manifest, "font_primary_te") or _get(manifest, "font_sans_te"):
        return True

    return any(_has_telugu_chars(text) for text in _iter_manifest_texts(manifest))


def count_dense_telugu_conjuncts(manifest: Any) -> int:
    """Count Telugu syllables with U+0C4D virama stacking or multi-vowel-sign combinations."""
    if manifest is None:
        return 0
    return sum(
        len(_DENSE_TELUGU_CONJUNCT_RE.findall(text))
        for text in _iter_manifest_texts(manifest)
    )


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


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _compute_seed_and_audit(
    *,
    is_telugu: bool,
    page_preset: str,
    font_primary_te: Optional[str],
    font_sans_te: Optional[str],
    body_size_pt: Optional[float],
    usable_w_pt: Optional[float],
    shaped_span_override_em: Optional[float],
) -> tuple[float, Dict[str, float]]:
    families: List[str] = ["Libertinus Serif"]
    if is_telugu:
        if font_primary_te:
            families.append(font_primary_te)
        if font_sans_te:
            families.append(font_sans_te)
        if not font_primary_te and not font_sans_te:
            families.append("Noto Sans Telugu")

    metrics: FontVerticalMetrics = aggregate_document_metrics(families)
    resolved_usable_w = (
        float(usable_w_pt)
        if usable_w_pt is not None
        else resolve_page_geometry(page_preset).usable_w_pt
    )
    resolved_body_pt = (
        float(body_size_pt)
        if body_size_pt is not None
        else _DEFAULT_BODY_SIZE_PT.get(page_preset, 11.0)
    )

    hhea_span_em = round(metrics.hhea_span_em, 4)
    glyph_span_em = round(metrics.glyph_span_em, 4)
    shaped_span_em = round(
        max(metrics.shaped_span_em, shaped_span_override_em)
        if shaped_span_override_em is not None
        else metrics.shaped_span_em,
        4,
    )
    effective_glyph_span = max(glyph_span_em, shaped_span_em)
    collision_leading = max(0.0, effective_glyph_span - hhea_span_em + 0.10)
    adv_em = (
        metrics.akshara_advance_em
        if (is_telugu and metrics.akshara_advance_em > 0.0)
        else metrics.avg_advance_em
    )
    measure_ch = resolved_usable_w / (adv_em * resolved_body_pt)
    if is_telugu:
        delta_measure = _clamp((measure_ch - 60.0) * 0.0012, -0.03, 0.06)
        readability = 0.78 + delta_measure
    else:
        delta_measure = _clamp((measure_ch - 66.0) * 0.0010, -0.03, 0.05)
        readability = 0.65 + delta_measure

    seed_em = round(_clamp(max(collision_leading, readability), 0.62, 1.20), 4)
    top_overflow_em = round(max(0.0, metrics.shaped_ymax_em - metrics.hhea_asc_em), 4)
    bottom_overflow_em = round(max(0.0, metrics.hhea_desc_em - metrics.shaped_ymin_em), 4)
    audit: Dict[str, float] = {
        "hhea_span_em": hhea_span_em,
        "glyph_span_em": glyph_span_em,
        "shaped_span_em": shaped_span_em,
        "top_overflow_em": top_overflow_em,
        "bottom_overflow_em": bottom_overflow_em,
        "collision_leading_em": round(collision_leading, 4),
        "measure_ch": round(measure_ch, 4),
        "delta_measure_em": round(delta_measure, 4),
        "readability_em": round(readability, 4),
        "seed_em": seed_em,
    }
    return seed_em, audit


def resolve_typography_profile(
    profile: Optional[Union[TypographyProfile, Dict[str, Any], str]],
    *,
    default_lang: str = "en",
    page_preset: Optional[str] = None,
    has_telugu: bool = False,
    font_primary_te: Optional[str] = None,
    font_sans_te: Optional[str] = None,
    body_size_pt: Optional[float] = None,
    usable_w_pt: Optional[float] = None,
    shaped_span_override_em: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    """Resolve an opt-in typography profile into a flat deterministic JSON dict."""
    if profile is None:
        return None

    model = _coerce_profile(profile)
    is_telugu = bool(
        has_telugu
        or (isinstance(default_lang, str) and default_lang.lower().startswith("te"))
        or font_primary_te
        or font_sans_te
    )
    if model.preset == "telugu_book":
        effective_telugu = True
    elif model.preset == "english_default":
        effective_telugu = False
    else:
        effective_telugu = is_telugu

    effective_page = (
        page_preset or ("mobile" if model.preset == "compact_mobile" else "a4")
    ).strip().lower()
    is_narrow = effective_page in _NARROW_PAGE_PRESETS
    tiro_italic = font_primary_te == "Tiro Telugu"

    seed_em, metrics_audit = _compute_seed_and_audit(
        is_telugu=effective_telugu,
        page_preset=effective_page,
        font_primary_te=font_primary_te,
        font_sans_te=font_sans_te,
        body_size_pt=body_size_pt,
        usable_w_pt=usable_w_pt,
        shaped_span_override_em=shaped_span_override_em,
    )

    if model.preset == "auto":
        if effective_telugu:
            base: Dict[str, Any] = {
                "align": "left",
                "justify": not is_narrow,
                "leading_em": seed_em,
                "spacing_em": 1.35,
                "top_edge": "ascender",
                "bottom_edge": "descender",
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
                "leading_em": seed_em,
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
            "leading_em": seed_em,
            "spacing_em": 1.35,
            "top_edge": "ascender",
            "bottom_edge": "descender",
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
            "leading_em": seed_em,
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
        if effective_telugu:
            base = {
                "align": "left",
                "justify": False,
                "leading_em": seed_em,
                "spacing_em": 1.20,
                "top_edge": "ascender",
                "bottom_edge": "descender",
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
                "leading_em": seed_em,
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
        "leading_explicit": bool(model.leading_explicit),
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
        "metrics_audit": metrics_audit,
    }
