"""Typed length / multiplier values — parse -> validate -> re-serialize.

INV-037 foundation: operator text NEVER reaches Typst source.  Free-text input
is parsed here into a closed ``(value, unit)`` model; emitters re-serialize from
the typed values only.  Allowlist units (OWASP): no denylist filtering.

Error codes are stable identifiers; :mod:`uape_layout.studio.i18n` maps them to
operator-facing message keys (INV-040: every input rule has a named message).
"""
from __future__ import annotations

import math
import re
from typing import Tuple

from pydantic import BaseModel, Field

UNITS: Tuple[str, ...] = ("mm", "cm", "in", "pt")  # closed set, lowercase
UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0}

_ALIASES = {"mm": "mm", "cm": "cm", "in": "in", "pt": "pt",
            "inch": "in", "inches": "in"}

_LENGTH_RE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*([a-zA-Z]*)\s*$")


class LengthError(ValueError):
    """Named validation failure (code is the i18n message key suffix)."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class Length(BaseModel):
    """One typed length: finite number + unit from the closed set."""

    value: float = 0.0
    unit: str = "mm"

    def mm(self) -> float:
        return self.value * UNIT_MM[self.unit]

    def text(self) -> str:
        return format_length(self)


def parse_length(text: object, *, default_unit: str = "mm") -> Length:
    """Parse ``"2.5cm"`` / ``"30"`` / ``"3.175mm"`` -> :class:`Length`.

    Raises :class:`LengthError` with codes:
    ``length.empty`` | ``length.format`` | ``length.unit`` | ``length.nonfinite``.
    """
    if text is None:
        raise LengthError("length.empty")
    if isinstance(text, Length):
        return text
    s = str(text).strip()
    if not s:
        raise LengthError("length.empty")
    m = _LENGTH_RE.match(s)
    if not m:
        raise LengthError("length.format", s)
    try:
        value = float(m.group(1))
    except ValueError:
        raise LengthError("length.format", s) from None
    unit_raw = m.group(2).lower()
    if unit_raw:
        if unit_raw not in _ALIASES:
            raise LengthError("length.unit", m.group(2))
        unit = _ALIASES[unit_raw]
    else:
        unit = default_unit
        if unit not in UNITS:
            raise LengthError("length.unit", str(unit))
    if not math.isfinite(value):
        raise LengthError("length.nonfinite", s)
    return Length(value=value, unit=unit)


def format_length(length: Length) -> str:
    """Canonical re-serialization: ``Length(2.5, "cm")`` -> ``"2.5cm"``."""
    v = length.value
    if v == int(v):
        return f"{int(v)}{length.unit}"
    return f"{repr(round(v, 6))}{length.unit}"


def length_from_mm(value_mm: float, unit: str = "mm") -> Length:
    if unit not in UNITS:
        raise LengthError("length.unit", str(unit))
    return Length(value=round(value_mm / UNIT_MM[unit], 6), unit=unit)


def parse_multiplier(text: object) -> float:
    """Parse a unitless multiplier (e.g. line spacing ``"1.4"``).

    Raises ``multiplier.empty`` | ``multiplier.format`` | ``multiplier.nonfinite``.
    Range checks live in :mod:`uape_layout.studio.validation`.
    """
    if text is None:
        raise LengthError("multiplier.empty")
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        value = float(text)
    else:
        s = str(text).strip()
        if not s:
            raise LengthError("multiplier.empty")
        try:
            value = float(s)
        except ValueError:
            raise LengthError("multiplier.format", s) from None
    if not math.isfinite(value):
        raise LengthError("multiplier.nonfinite", str(text))
    return value


class Multiplier(BaseModel):
    """Typed unitless multiplier (line spacing)."""

    value: float = 1.0
