"""Typed validation matrix (P2, INV-040) — every input has a NAMED rule with an
i18n message key; rules run on change and on blur; errors name the field and the
fix (message text lives in :mod:`uape_layout.studio.i18n`).

Security model (OWASP): parse -> validate -> re-serialize.  Free text never
reaches Typst source (INV-037): lengths go through :mod:`uape_layout.studio.units`,
enums through registry allowlists.  Validation is NOT sanitization — sanitization
happens at parse time (units) and at the enum boundary (here); this module then
validates the TYPED values and cross-field rules.

Findings: ``{"path", "rule", "message_key", "severity"}`` — severity ``error``
blocks the write (UI fail-closed) or export; ``warning`` informs but never blocks.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from .registry import LANG_SCRIPTS, MEDIA, NUMBERING_FORMATS, TRIM_DEFAULTS_MM, template_ids
from .units import Length, LengthError, parse_length, parse_multiplier

ERROR = "error"
WARNING = "warning"


@dataclass(frozen=True)
class Finding:
    path: str
    rule: str
    message_key: str
    severity: str = ERROR

    def as_dict(self) -> Dict[str, str]:
        return {"path": self.path, "rule": self.rule,
                "message_key": self.message_key, "severity": self.severity}


def _msg(rule: str) -> str:
    return f"studio.page_setup.errors.{rule}.error"


def _mm(value: Dict[str, Any]) -> float:
    return Length(value=float(value["value"]), unit=str(value["unit"])).mm()


# --------------------------------------------------------------------
# Sanitization at the enum/string boundary (allowlists only)
# --------------------------------------------------------------------
def sanitize_enum(value: Any, allowed: Tuple[str, ...], path: str) -> str:
    v = str(value).strip().lower()
    if v not in allowed:
        raise ValueError(f"{path}: {v!r} not in closed set {allowed}")
    return v


def sanitize_length(value: Any) -> Dict[str, Any]:
    """Parse -> typed; the ONLY way a length enters state (INV-037)."""
    ln = parse_length(value) if not isinstance(value, dict) else Length(
        value=float(value["value"]), unit=str(value["unit"]))
    if ln.unit not in ("mm", "cm", "in", "pt"):
        raise LengthError("length.unit", ln.unit)
    return {"value": ln.value, "unit": ln.unit}


# --------------------------------------------------------------------
# Field-level rules (single input)
# --------------------------------------------------------------------
def validate_field(path: str, value: Any) -> List[Finding]:
    """Named rules for one field.  Empty list = valid."""
    out: List[Finding] = []

    def err(rule: str) -> None:
        out.append(Finding(path, rule, _msg(rule), ERROR))

    def warn(rule: str) -> None:
        out.append(Finding(path, rule, _msg(rule), WARNING))

    try:
        if path.endswith(("margin.top", "margin.bottom", "margin.inside", "margin.outside",
                          "margin.gutter", "bleed.top", "bleed.bottom", "bleed.inside",
                          "bleed.outside", "trim.width", "trim.height", "font.size")):
            ln = Length(value=float(value["value"]), unit=str(value["unit"]))
            mm = ln.mm()
            if path.startswith("page.bleed") and not (0.0 <= mm <= 20.0):
                err("bleed_range")
            if path.startswith("page.margin") and mm < 0:
                err("margin_range" if path != "page.margin.gutter" else "gutter_range")
            if path.startswith("page.trim") and mm <= 0:
                err("margin_range")
            if path == "typography.font.size" and not (6.0 * 25.4 / 72 <= mm <= 72.0 * 25.4 / 72):
                err("font_size_range")
        elif path == "page.columns":
            if int(value) not in (1, 2, 3):
                err("columns_range")
        elif path == "page.numbering.start":
            if int(value) < 0:
                err("numbering_start_range")
        elif path == "typography.line_spacing":
            v = parse_multiplier(value)
            if not (0.8 <= v <= 3.0):
                err("line_spacing_range")
        elif path in ("typography.lang", "typography.lang_extras"):
            langs = value if isinstance(value, list) else [value]
            for lang in langs:
                if str(lang) not in LANG_SCRIPTS:
                    err("lang_iso")
        elif path == "page.media":
            sanitize_enum(value, MEDIA, path)
        elif path == "page.numbering.format":
            sanitize_enum(value, NUMBERING_FORMATS, path)
        elif path == "template.id":
            if str(value) not in template_ids():
                err("template_missing")
    except (LengthError, ValueError, KeyError, TypeError) as exc:
        code = getattr(exc, "code", None)
        err(code if code in (
            "length.empty", "length.format", "length.unit", "length.nonfinite",
            "multiplier.empty", "multiplier.format", "multiplier.nonfinite") else "required")
    return out


# --------------------------------------------------------------------
# Cross-field rules (the validation matrix)
# --------------------------------------------------------------------
def validate_page_setup(state: Any) -> List[Finding]:
    """Full matrix against the page/typography/template slice."""
    out: List[Finding] = []
    p = state.page
    t = state.typography

    def err(path: str, rule: str) -> None:
        out.append(Finding(path, rule, _msg(rule), ERROR))

    def warn(path: str, rule: str) -> None:
        out.append(Finding(path, rule, _msg(rule), WARNING))

    media_w, media_h = TRIM_DEFAULTS_MM.get(p.media, TRIM_DEFAULTS_MM["custom"])
    if p.orientation == "landscape":
        media_w, media_h = media_h, media_w
    trim_w = _mm(p.trim.width.model_dump())
    trim_h = _mm(p.trim.height.model_dump())

    # trim <= media
    if trim_w > media_w + 1e-6 or trim_h > media_h + 1e-6:
        err("page.trim", "trim_le_media")

    # bleed 0..20mm (per side)
    for side in ("top", "bottom", "inside", "outside"):
        mm = _mm(getattr(p.bleed, side).model_dump())
        if not (0.0 <= mm <= 20.0):
            err(f"page.bleed.{side}", "bleed_range")

    # margin 0..min(trim_w, trim_h)/2  and  margin+bleed fits the page
    limit = min(trim_w, trim_h) / 2
    for side in ("top", "bottom", "inside", "outside"):
        mm = _mm(getattr(p.margin, side).model_dump())
        if mm < 0 or mm > limit + 1e-6:
            err(f"page.margin.{side}", "margin_range")
    horiz = (_mm(p.margin.inside.model_dump()) + _mm(p.margin.outside.model_dump())
             + _mm(p.margin.gutter.model_dump()))
    vert = _mm(p.margin.top.model_dump()) + _mm(p.margin.bottom.model_dump())
    if horiz > trim_w + 1e-6 or vert > trim_h + 1e-6:
        err("page.margin", "margin_range")

    # gutter >= 0 (warn if > margin.inside)
    gutter = _mm(p.margin.gutter.model_dump())
    inside = _mm(p.margin.inside.model_dump())
    if gutter < 0:
        err("page.margin.gutter", "gutter_range")
    elif gutter > inside:
        warn("page.margin.gutter", "gutter_gt_margin")

    if p.columns not in (1, 2, 3):
        err("page.columns", "columns_range")
    if p.numbering.start < 0:
        err("page.numbering.start", "numbering_start_range")
    if p.numbering.format not in NUMBERING_FORMATS:
        err("page.numbering.format", "required")

    size_mm = _mm(t.font.size.model_dump())
    if not (6.0 * 25.4 / 72 <= size_mm <= 72.0 * 25.4 / 72):
        err("typography.font.size", "font_size_range")
    if not (0.8 <= float(t.line_spacing) <= 3.0):
        err("typography.line_spacing", "line_spacing_range")
    for lang in [t.lang, *t.lang_extras]:
        if str(lang) not in LANG_SCRIPTS:
            err("typography.lang", "lang_iso")

    if state.template.id not in template_ids():
        err("template.id", "template_missing")
    return out


def export_blockers(findings: List[Finding]) -> List[Finding]:
    """Errors block export; warnings never do (candidate-state discipline)."""
    return [f for f in findings if f.severity == ERROR]


# --------------------------------------------------------------------
# INV-040: every input has NAMED rules with resolvable message keys.
# --------------------------------------------------------------------
NAMED_RULES: Dict[str, List[str]] = {
    "page.media": ["media_enum"],
    "page.trim.width": ["length_parse", "trim_le_media"],
    "page.trim.height": ["length_parse", "trim_le_media"],
    "page.orientation": ["orientation_enum"],
    "page.bleed_preset": ["bleed_preset_enum"],
    "page.bleed.top": ["length_parse", "bleed_range"],
    "page.bleed.bottom": ["length_parse", "bleed_range"],
    "page.bleed.inside": ["length_parse", "bleed_range"],
    "page.bleed.outside": ["length_parse", "bleed_range"],
    "page.margin.top": ["length_parse", "margin_range"],
    "page.margin.bottom": ["length_parse", "margin_range"],
    "page.margin.inside": ["length_parse", "margin_range"],
    "page.margin.outside": ["length_parse", "margin_range"],
    "page.margin.gutter": ["length_parse", "gutter_range", "gutter_gt_margin"],
    "page.margin.sides_locked": ["boolean"],
    "page.columns": ["columns_range"],
    "page.facing": ["boolean"],
    "page.numbering.format": ["numbering_format_enum"],
    "page.numbering.start": ["numbering_start_range"],
    "page.unit_display": ["unit_display_enum"],
    "typography.font.family": ["font_registry"],
    "typography.font.size": ["length_parse", "font_size_range"],
    "typography.line_spacing": ["multiplier_parse", "line_spacing_range"],
    "typography.lang": ["lang_iso"],
    "typography.lang_extras": ["lang_iso", "lang_script_coverage"],
    "typography.font_stack": ["font_registry", "lang_script_coverage"],
    "template.id": ["template_missing"],
}

RULE_MESSAGES: Dict[str, str] = {
    "media_enum": "studio.page_setup.errors.required.error",
    "length_parse": "studio.page_setup.errors.length_format.error",
    "trim_le_media": "studio.page_setup.errors.trim_le_media.error",
    "orientation_enum": "studio.page_setup.errors.required.error",
    "bleed_preset_enum": "studio.page_setup.errors.required.error",
    "bleed_range": "studio.page_setup.errors.bleed_range.error",
    "margin_range": "studio.page_setup.errors.margin_range.error",
    "gutter_range": "studio.page_setup.errors.gutter_range.error",
    "gutter_gt_margin": "studio.page_setup.errors.gutter_gt_margin.error",
    "boolean": "studio.page_setup.errors.required.error",
    "columns_range": "studio.page_setup.errors.columns_range.error",
    "numbering_format_enum": "studio.page_setup.errors.required.error",
    "numbering_start_range": "studio.page_setup.errors.numbering_start_range.error",
    "unit_display_enum": "studio.page_setup.errors.required.error",
    "font_registry": "studio.page_setup.errors.template_missing.error",
    "font_size_range": "studio.page_setup.errors.font_size_range.error",
    "multiplier_parse": "studio.page_setup.errors.multiplier_format.error",
    "line_spacing_range": "studio.page_setup.errors.line_spacing_range.error",
    "lang_iso": "studio.page_setup.errors.lang_iso.error",
    "lang_script_coverage": "studio.page_setup.errors.lang_script_coverage.error",
    "template_missing": "studio.page_setup.errors.template_missing.error",
}


def named_rule_problems() -> List[str]:
    """INV-040 machine check (empty = PASS): every page_setup input carries named
    rules and every rule's message resolves in the locale dictionary."""
    from .i18n import EN

    problems: List[str] = []
    for path, rules in NAMED_RULES.items():
        if not rules:
            problems.append(f"{path}: no named rules")
        for rule in rules:
            key = RULE_MESSAGES.get(rule)
            if not key or key not in EN:
                problems.append(f"{path}: rule {rule!r} has no resolvable message")
    return problems
