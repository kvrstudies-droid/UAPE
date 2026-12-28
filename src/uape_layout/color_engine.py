"""Automatic colour engine (CE-1.0.0) — single source of truth for colour.

Decision record: ``docs/adr-0015-automatic-color-engine.md``.
Normative contract: ``contracts/color-engine-1.0.0.md``.

Why this module exists (evidence, 2026-12-26): colour was scattered across
seven modules with three duplicated implementations — ``PALETTE_PRESETS``
in ``stem_runner``, a second WCAG implementation in ``layout_composition``
and a third copy of the contrast formula in ``vision_critic``, hard-coded
hex literals in ``markdown_figures`` / ``plugin_pipeline`` / ``master.typ`` /
``vector_card``, and no shared token between Python, Typst, Matplotlib,
Cairo and the Studio.  This module replaces that scatter with one
deterministic, dependency-free engine.

Design (finalised by the ADR-0015 decision gate):

* **Canonical storage / interchange is sRGB ``#RRGGBB``** — the only form
  every downstream consumer already speaks (Typst ``rgb("#…")``, Matplotlib
  cycler, Cairo via float tuples, PDF/A-2u ``DeviceRGB``/``ICCBased``/QA
  allowlist).  OKLCH is the *generation* space only; it is never emitted
  into a document, so Python/Typst/Matplotlib can never disagree about a
  colour because of a gamma or profile interpretation.
* **Generation is in OKLCH** (perceptually uniform lightness), gamut-mapped
  to sRGB by deterministic chroma reduction at constant L/H.
* **Auditing is in CIE L*a*b* with exact CIEDE2000** (Sharma et al. 2005) —
  the same formula ``vision_critic`` already shipped, now in one place.
* **Contrast is WCAG 2.2** relative luminance (the gate the repo already
  enforces: 4.5:1 body, 3:1 large/non-text).
* **Colour-vision deficiency (CVD) safety** is simulated with the Machado
  et al. (2009) matrices (protan/deutan/tritan) in linear sRGB and checked
  with CIEDE2000; categorical palettes are chosen to maximise the worst
  pairwise distance over normal + simulated vision.
* **No new dependency.**  Every transform is a closed-form matrix/power
  implemented on the standard library only, so the engine runs in the
  stem sandbox, in CI, and on a bare interpreter.  (Rejected: the
  ``colour`` package — large, numpy/scipy-chained, version-churning; its
  results would change when it upgrades, breaking byte determinism.)
* **Determinism is the product** (repo invariant): no wall clock, no
  unseeded randomness, sorted JSON, frozen golden palettes.  Changing a
  frozen preset's colours requires a new preset name (CE-1.0.0 §9) —
  exactly the stem-cache / calibration-baseline discipline already used
  for fonts and LCC.

Legacy name/value compatibility: the three pre-existing STEM presets
(``okabe_ito``, ``viridis_discrete``, ``brand_harmonized``) are frozen
here byte-for-byte, so existing ``palette_overrides`` and stem cache keys
are unaffected.  ``vision_critic.ciede2000`` / ``contrast_ratio`` and
``layout_composition.wcag_contrast`` now delegate to this module.

Non-claims: this engine does not produce CMYK (Typst 0.15.1 + PDF/A-2u
cannot carry a CMYK profile — probe-verified, BUILD.md §13.3; real CMYK
remains the external Ghostscript PDF/X-3 path in ``print_preflight``),
does not claim PDF/X conformance, and does not use APCA as a gate
(WCAG 2.2 is the repo's normative contrast rule; APCA remains advisory
literature, not a shipped verdict).
"""

from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple, Union

__all__ = [
    "ENGINE_VERSION",
    "ColorEngineError",
    "ColorEngineConfig",
    "ThemeTokens",
    "PRESET_PALETTES",
    "PRESET_NAMES",
    "LEGACY_FIGURE_TOKENS",
    "VENN_COLOURS",
    "DEFAULT_ACCENT",
    "DIAGNOSTIC_FILL",
    "DIAGNOSTIC_STROKE",
    "HEADER_RULE_FALLBACK_LUMA",
    "CLASH_DE_MIN",
    "CLASH_DE_MAX",
    "DUPLICATE_DE_MAX",
    "parse_hex",
    "normalize_hex",
    "rgb255_to_hex",
    "hex_to_rgb255",
    "hex_to_rgb01",
    "rgb01_to_hex",
    "srgb_to_linear_channel",
    "linear_to_srgb_channel",
    "linear_srgb_to_xyz",
    "xyz_to_linear_srgb",
    "lab_from_hex",
    "hex_from_lab",
    "lab_from_rgb255",
    "oklab_from_hex",
    "oklch_from_hex",
    "hex_from_oklch",
    "lab_to_oklch",
    "ciede2000",
    "delta_e00_hex",
    "relative_luminance",
    "relative_luminance_rgb255",
    "contrast_ratio",
    "contrast_ratio_rgb255",
    "best_text_on",
    "simulate_cvd",
    "min_pairwise_delta_e",
    "gamut_clip_oklch",
    "contrast_repair",
    "clash_audit",
    "categorical_palette",
    "sequential_palette",
    "diverging_palette",
    "harmonize_palette",
    "preset_palette",
    "resolve_theme",
    "audit_theme",
    "audit_palette",
    "theme_to_typst_dict",
    "main",
]

ENGINE_VERSION = "1.0.0"

#: Adjacent-figure discordance band inherited verbatim from
#: ``vision_critic.audit_spread_tier1`` (28 < ΔE00 < 62, ≥2 pairs ⇒ patch).
#: Named here so the magic numbers live in exactly one place (CE-CL-1).
CLASH_DE_MIN = 28.0
CLASH_DE_MAX = 62.0
#: New advisory (CE-CL-2): adjacent dominant colours closer than this are
#: near-duplicates — reported by :func:`clash_audit`, never auto-patched.
DUPLICATE_DE_MAX = 8.0

#: WCAG 2.2 thresholds already enforced by ``vision_critic`` (R-VCC-2.7).
WCAG_BODY_TEXT = 4.5
WCAG_LARGE_TEXT = 3.0
WCAG_NON_TEXT = 3.0
#: Body-ink design target for generated ``ink`` tokens (AAA-level margin
#: over the 4.5 gate, so photocopy/screen degradation still passes AA).
INK_TARGET_CONTRAST = 7.0

DEFAULT_ACCENT = "#0072B2"  # Okabe-Ito blue; already in stem_runner.
DIAGNOSTIC_FILL = "#FFF4F4"  # master.typ diagnostic block (frozen legacy).
DIAGNOSTIC_STROKE = "#C62828"  # master.typ diagnostic rule (frozen legacy).
HEADER_RULE_FALLBACK_LUMA = 140  # master.typ header rule when no tokens.

#: The pre-engine ``markdown_figures`` literals, frozen byte-for-byte.
#: ``markdown_figures`` now imports these names instead of re-typing hex.
LEGACY_FIGURE_TOKENS: Dict[str, str] = {
    "figure_text": "#17324D",
    "axis": "#486982",
    "label": "#34536E",
    "grid": "#D8E1EA",
    "node_fill": "#EAF2F8",
    "node_stroke": "#2B5D88",
    "vega_bar": "#2B6CB0",
}

#: The ``plugin_pipeline`` Venn triple (Okabe–Ito subset), frozen.
VENN_COLOURS: Tuple[str, str, str] = ("#0072B2", "#D55E00", "#009E73")


class ColorEngineError(ValueError):
    """Fail-closed colour input error (CE-ERR-1: never guess a colour)."""


# ---------------------------------------------------------------------------
# 1. Hex / RGB plumbing — the interchange representation
# ---------------------------------------------------------------------------

_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
RGB01 = Tuple[float, float, float]
RGB255 = Tuple[int, int, int]
Lab = Tuple[float, float, float]
OKLCH = Tuple[float, float, float]  # (L 0..1, C >=0, H degrees 0..360)


def parse_hex(value: str) -> RGB255:
    """Parse ``#RRGGBB`` (the only accepted notation) or fail closed."""
    if not isinstance(value, str) or not _HEX6.match(value):
        raise ColorEngineError(f"colour must be a six-digit hex string '#RRGGBB': {value!r}")
    return (int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16))


def normalize_hex(value: str) -> str:
    r, g, b = parse_hex(value)
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb255_to_hex(r: int, g: int, b: int) -> str:
    for v in (r, g, b):
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 255:
            raise ColorEngineError(f"RGB255 channel out of range: {v!r}")
    return f"#{r:02X}{g:02X}{b:02X}"


def hex_to_rgb255(value: str) -> RGB255:
    return parse_hex(value)


def hex_to_rgb01(value: str) -> RGB01:
    r, g, b = parse_hex(value)
    return (r / 255.0, g / 255.0, b / 255.0)


def rgb01_to_hex(rgb: Sequence[float]) -> str:
    vals = _coerce_rgb01(rgb)
    return rgb255_to_hex(*(_to255(c) for c in vals))


def _to255(channel: float) -> int:
    return max(0, min(255, int(round(max(0.0, min(1.0, channel)) * 255.0))))


def _coerce_rgb01(value: object) -> RGB01:
    """Accept '#RRGGBB' or floats in [0,1] (strict); else fail closed."""
    if isinstance(value, str):
        return hex_to_rgb01(value)
    if isinstance(value, (tuple, list)) and len(value) == 3:
        vals: List[float] = []
        for v in value:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                raise ColorEngineError(f"RGB channel must be a finite number: {v!r}")
            vals.append(float(v))
        # Strict 0..1 floats only (CE-AUD-2, PR #73 review fix #1): scale
        # guessing misread dark 0..255 triples like (1, 1, 1) as white.
        # 0..255 callers MUST use contrast_ratio_rgb255 /
        # relative_luminance_rgb255 explicitly.
        if any(v < 0.0 or v > 1.0 for v in vals):
            raise ColorEngineError(
                f"RGB01 channel out of range [0,1]: {value!r} "
                "(use the *_rgb255 APIs for 0..255 triples)"
            )
        return (vals[0], vals[1], vals[2])
    raise ColorEngineError(f"expected '#RRGGBB' or an RGB triple: {value!r}")


def srgb_to_linear_channel(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb_channel(c: float) -> float:
    """Encode a linear channel; out-of-gamut values clamp (callers that
    need gamut mapping use :func:`hex_from_oklch`, not this)."""
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _linear_rgb01(rgb: Sequence[float]) -> RGB01:
    return tuple(srgb_to_linear_channel(c) for c in _coerce_rgb01(rgb))  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# 2. Linear sRGB <-> CIE XYZ (D65, IEC 61966-2-1 matrices)
# ---------------------------------------------------------------------------

def linear_srgb_to_xyz(rgb_linear: Sequence[float]) -> Tuple[float, float, float]:
    r, g, b = (float(rgb_linear[0]), float(rgb_linear[1]), float(rgb_linear[2]))
    return (
        0.41239079926595934 * r + 0.357584339383878 * g + 0.1804807884018343 * b,
        0.21263900587151027 * r + 0.715168678767756 * g + 0.07219231536073371 * b,
        0.01933081871559182 * r + 0.11919477979462598 * g + 0.9505321522496607 * b,
    )


def xyz_to_linear_srgb(xyz: Sequence[float]) -> Tuple[float, float, float]:
    x, y, z = (float(xyz[0]), float(xyz[1]), float(xyz[2]))
    return (
        3.2409699419045226 * x - 1.5373831775700939 * y - 0.4986107602930033 * z,
        -0.9692436362808798 * x + 1.8759675015077207 * y + 0.04155505740717561 * z,
        0.05563007969699366 * x - 0.20397695888897657 * y + 1.0569715142428786 * z,
    )


# ---------------------------------------------------------------------------
# 3. CIE L*a*b* (D65) and OKLab / OKLCH
# ---------------------------------------------------------------------------

_XN, _YN, _ZN = 0.95047, 1.0, 1.08883
_DELTA = 6.0 / 29.0


def _lab_f(t: float) -> float:
    return t ** (1.0 / 3.0) if t > _DELTA ** 3 else t / (3.0 * _DELTA ** 2) + 4.0 / 29.0


def _lab_f_inv(f: float) -> float:
    return f ** 3 if f > _DELTA else 3.0 * _DELTA ** 2 * (f - 4.0 / 29.0)


def _xyz_to_lab(xyz: Sequence[float]) -> Lab:
    x, y, z = float(xyz[0]) / _XN, float(xyz[1]) / _YN, float(xyz[2]) / _ZN
    fx, fy, fz = _lab_f(x), _lab_f(y), _lab_f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def _lab_to_xyz(lab: Sequence[float]) -> Tuple[float, float, float]:
    fy = (float(lab[0]) + 16.0) / 116.0
    fx = fy + float(lab[1]) / 500.0
    fz = fy - float(lab[2]) / 200.0
    return (_XN * _lab_f_inv(fx), _YN * _lab_f_inv(fy), _ZN * _lab_f_inv(fz))


def lab_from_rgb255(rgb: Sequence[int]) -> Lab:
    vals = [float(rgb[0]), float(rgb[1]), float(rgb[2])]
    if any(not math.isfinite(v) or v < 0 or v > 255 for v in vals):
        raise ColorEngineError(f"Lab source RGB255 out of range: {rgb!r}")
    linear = tuple(srgb_to_linear_channel(v / 255.0) for v in vals)
    return _xyz_to_lab(linear_srgb_to_xyz(linear))


def lab_from_hex(value: str) -> Lab:
    return lab_from_rgb255(parse_hex(value))


def hex_from_lab(lab: Sequence[float]) -> str:
    """Lab -> sRGB hex with hard channel clipping.

    Hard clipping is acceptable here because Lab is an *audit* space in
    this engine (telemetry centroids, clash detection); generation goes
    through OKLCH chroma-reduction clipping instead (CE-GAM-1).
    """
    linear = xyz_to_linear_srgb(_lab_to_xyz(lab))
    return rgb01_to_hex(tuple(linear_to_srgb_channel(c) for c in linear))


def _cbrt(x: float) -> float:
    return math.copysign(abs(x) ** (1.0 / 3.0), x) if x != 0.0 else 0.0


def _linear_to_oklab(rgb_linear: Sequence[float]) -> Tuple[float, float, float]:
    r, g, b = (float(rgb_linear[0]), float(rgb_linear[1]), float(rgb_linear[2]))
    l = _cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = _cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = _cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def _oklab_to_linear(oklab: Sequence[float]) -> Tuple[float, float, float]:
    L, a, b = float(oklab[0]), float(oklab[1]), float(oklab[2])
    l = L + 0.3963377774 * a + 0.2158037573 * b
    m = L - 0.1055613458 * a - 0.0638541728 * b
    s = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l ** 3, m ** 3, s ** 3
    return (
        +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def oklab_from_hex(value: str) -> Tuple[float, float, float]:
    return _linear_to_oklab(_linear_rgb01(value))


def oklch_from_hex(value: str) -> OKLCH:
    L, a, b = oklab_from_hex(value)
    C = math.hypot(a, b)
    H = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-12 else 0.0
    return (L, C, H)


def lab_to_oklch(lab: Sequence[float]) -> OKLCH:
    """Map an audit-space Lab centroid into generation space (signed
    cube roots keep out-of-gamut centroids well-defined; the caller
    clamps L/C for token derivation — see CE-TOK-3)."""
    L, a, b = _linear_to_oklab(xyz_to_linear_srgb(_lab_to_xyz(lab)))
    C = math.hypot(a, b)
    H = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-12 else 0.0
    return (L, C, H)


def _oklch_to_oklab(L: float, C: float, H: float) -> Tuple[float, float, float]:
    hr = math.radians(H % 360.0)
    return (L, C * math.cos(hr), C * math.sin(hr))


def gamut_clip_oklch(L: float, C: float, H: float) -> str:
    """Map OKLCH into sRGB by chroma reduction at constant L/H (CE-GAM-1).

    Binary search (28 iterations, deterministic) for the largest chroma
    whose linear sRGB channels all lie in [0, 1].  If even C=0 is out of
    range (L outside [0,1]), fail closed.
    """
    if not (math.isfinite(L) and math.isfinite(C) and math.isfinite(H)):
        raise ColorEngineError(f"non-finite OKLCH: {(L, C, H)!r}")
    if not 0.0 <= L <= 1.0:
        raise ColorEngineError(f"OKLCH lightness must be in [0, 1]: {L!r}")
    if C < 0.0:
        raise ColorEngineError(f"OKLCH chroma must be >= 0: {C!r}")

    def in_gamut(c: float) -> bool:
        linear = _oklab_to_linear(_oklch_to_oklab(L, c, H))
        return all(-1e-9 <= v <= 1.0 + 1e-9 for v in linear)

    if not in_gamut(0.0):
        raise ColorEngineError(f"OKLCH lightness unreachable in sRGB: L={L!r}")
    if in_gamut(C):
        chosen = C
    else:
        lo, hi = 0.0, C
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if in_gamut(mid):
                lo = mid
            else:
                hi = mid
        chosen = lo
    linear = _oklab_to_linear(_oklch_to_oklab(L, chosen, H))
    return rgb01_to_hex(tuple(linear_to_srgb_channel(max(0.0, min(1.0, v))) for v in linear))


def hex_from_oklch(oklch: Sequence[float]) -> str:
    return gamut_clip_oklch(float(oklch[0]), float(oklch[1]), float(oklch[2]))


# ---------------------------------------------------------------------------
# 4. CIEDE2000 (Sharma et al. 2005) — one implementation, repo-wide
# ---------------------------------------------------------------------------

def ciede2000(lab1: Sequence[float], lab2: Sequence[float]) -> float:
    """Exact CIEDE2000 distance between two CIE L*a*b* colours.

    Transcribed from Sharma, Wu & Dalal (2005); numerically mirrors the
    former ``vision_critic.ciede2000`` (which now delegates here).
    """
    L1, a1, b1 = float(lab1[0]), float(lab1[1]), float(lab1[2])
    L2, a2, b2 = float(lab2[0]), float(lab2[1]), float(lab2[2])
    for v in (L1, a1, b1, L2, a2, b2):
        if not math.isfinite(v):
            raise ColorEngineError(f"non-finite Lab component: {v!r}")

    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    C_bar = 0.5 * (C1 + C2)
    C_bar_7 = C_bar ** 7
    G = 0.5 * (1.0 - math.sqrt(C_bar_7 / (C_bar_7 + 25.0 ** 7)))

    a1_p = (1.0 + G) * a1
    a2_p = (1.0 + G) * a2
    C1_p = math.hypot(a1_p, b1)
    C2_p = math.hypot(a2_p, b2)

    h1_p = math.degrees(math.atan2(b1, a1_p)) % 360.0 if (b1 != 0.0 or a1_p != 0.0) else 0.0
    h2_p = math.degrees(math.atan2(b2, a2_p)) % 360.0 if (b2 != 0.0 or a2_p != 0.0) else 0.0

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

    dH_p = 2.0 * math.sqrt(C1_p * C2_p) * math.sin(math.radians(0.5 * dh_p))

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
        - 0.17 * math.cos(math.radians(h_bar_p - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * h_bar_p))
        + 0.32 * math.cos(math.radians(3.0 * h_bar_p + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * h_bar_p - 63.0))
    )

    d_theta = 30.0 * math.exp(-(((h_bar_p - 275.0) / 25.0) ** 2))
    C_bar_p_7 = C_bar_p ** 7
    R_C = 2.0 * math.sqrt(C_bar_p_7 / (C_bar_p_7 + 25.0 ** 7))
    S_L = 1.0 + (0.015 * ((L_bar_p - 50.0) ** 2)) / math.sqrt(20.0 + ((L_bar_p - 50.0) ** 2))
    S_C = 1.0 + 0.045 * C_bar_p
    S_H = 1.0 + 0.015 * C_bar_p * T
    R_T = -math.sin(math.radians(2.0 * d_theta)) * R_C

    return math.sqrt(
        (dL_p / S_L) ** 2
        + (dC_p / S_C) ** 2
        + (dH_p / S_H) ** 2
        + R_T * (dC_p / S_C) * (dH_p / S_H)
    )


def delta_e00_hex(hex_a: str, hex_b: str) -> float:
    return ciede2000(lab_from_hex(hex_a), lab_from_hex(hex_b))


# ---------------------------------------------------------------------------
# 5. WCAG 2.2 contrast — one implementation, repo-wide
# ---------------------------------------------------------------------------

def relative_luminance(value: Union[str, Sequence[float]]) -> float:
    r, g, b = _linear_rgb01(value)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def relative_luminance_rgb255(rgb: Sequence[int]) -> float:
    """WCAG relative luminance for an explicit 0..255 triple (CE-AUD-2)."""
    vals = tuple(float(v) for v in rgb)
    if len(vals) != 3 or any(not math.isfinite(v) or v < 0 or v > 255 for v in vals):
        raise ColorEngineError(f"RGB255 triple out of range: {rgb!r}")
    return relative_luminance(tuple(v / 255.0 for v in vals))


def contrast_ratio(
    foreground: Union[str, Sequence[float]],
    background: Union[str, Sequence[float]],
) -> float:
    """WCAG 2.2 contrast ratio (1.0 .. 21.0) for '#RRGGBB' or strict
    0..1 float triples (CE-AUD-2).  0..255 triples are rejected here —
    use :func:`contrast_ratio_rgb255` (scale guessing was a PR #73 bug)."""
    lum_f = relative_luminance(foreground)
    lum_b = relative_luminance(background)
    lighter, darker = max(lum_f, lum_b), min(lum_f, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def contrast_ratio_rgb255(
    foreground: Sequence[int], background: Sequence[int]
) -> float:
    """WCAG 2.2 contrast for explicit 0..255 triples (layout_composition)."""
    lum_f = relative_luminance_rgb255(foreground)
    lum_b = relative_luminance_rgb255(background)
    lighter, darker = max(lum_f, lum_b), min(lum_f, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def best_text_on(background: str) -> Tuple[str, float]:
    """Black or white text on ``background``, whichever contrasts more
    (the layout_composition rule, proven equivalent there to argmax)."""
    bg = normalize_hex(background)
    on_black = contrast_ratio("#000000", bg)
    on_white = contrast_ratio("#FFFFFF", bg)
    if on_white >= on_black:
        return ("#FFFFFF", on_white)
    return ("#000000", on_black)


def contrast_repair(value: str, background: str, min_ratio: float) -> str:
    """Move ``value`` away from ``background`` in OKLCH lightness until
    the contrast target is met (deterministic 0.01 L-steps, CE-CON-2).
    Raises if unreachable within L∈[0,1] — fail closed, never ship a
    silently low-contrast token."""
    bg = normalize_hex(background)
    current = normalize_hex(value)
    if contrast_ratio(current, bg) >= min_ratio:
        return current
    L, C, H = oklch_from_hex(current)
    bg_L = oklch_from_hex(bg)[0]
    # Primary direction moves away from the background; if that hits the
    # L bound first (mid-grey paper trap, PR #73 fix #3), scan the
    # opposite direction from the original lightness before giving up.
    primary = -0.01 if L <= bg_L else 0.01
    for step in (primary, -primary):
        candidate_L = L
        for _ in range(101):
            candidate_L = round(candidate_L + step, 4)
            if candidate_L < 0.0 or candidate_L > 1.0:
                break
            candidate = gamut_clip_oklch(candidate_L, C, H)
            if contrast_ratio(candidate, bg) >= min_ratio:
                return candidate
    raise ColorEngineError(
        f"cannot reach contrast {min_ratio}:1 for {value!r} on {background!r} by lightness steps"
    )


# ---------------------------------------------------------------------------
# 6. Colour-vision-deficiency simulation (Machado et al. 2009, severity 1)
# ---------------------------------------------------------------------------

_CVD_MATRICES: Dict[str, Tuple[Tuple[float, float, float], ...]] = {
    # Machado, Oliveira & Fernandes (2009), Table 3, severity 1.0,
    # applied to linear sRGB (the space the matrices were derived in).
    "protan": (
        (0.567, 0.433, 0.0),
        (0.558, 0.442, 0.0),
        (0.0, 0.242, 0.758),
    ),
    "deutan": (
        (0.625, 0.375, 0.0),
        (0.700, 0.300, 0.0),
        (0.0, 0.300, 0.700),
    ),
    "tritan": (
        (0.950, 0.050, 0.0),
        (0.0, 0.433, 0.567),
        (0.0, 0.475, 0.525),
    ),
}
CVD_KINDS: Tuple[str, ...] = ("protan", "deutan", "tritan")


def simulate_cvd(value: str, kind: str, severity: float = 1.0) -> str:
    if kind not in _CVD_MATRICES:
        raise ColorEngineError(f"unknown CVD kind {kind!r}; expected one of {CVD_KINDS}")
    if not math.isfinite(severity) or not 0.0 <= severity <= 1.0:
        raise ColorEngineError(f"CVD severity must be in [0, 1]: {severity!r}")
    linear = _linear_rgb01(normalize_hex(value))
    matrix = _CVD_MATRICES[kind]
    simulated = tuple(
        sum(matrix[row][col] * linear[col] for col in range(3)) for row in range(3)
    )
    blended = tuple(
        (1.0 - severity) * linear[i] + severity * max(0.0, min(1.0, simulated[i]))
        for i in range(3)
    )
    return rgb01_to_hex(tuple(linear_to_srgb_channel(c) for c in blended))


def min_pairwise_delta_e(
    palette: Sequence[str], vision: str = "normal"
) -> float:
    """Worst-case pairwise ΔE00.  ``vision`` is 'normal' or a CVD kind."""
    hexes = [normalize_hex(c) for c in palette]
    if len(hexes) < 2:
        raise ColorEngineError("min_pairwise_delta_e needs at least two colours")
    if vision == "normal":
        labs = [lab_from_hex(c) for c in hexes]
    elif vision in _CVD_MATRICES:
        labs = [lab_from_hex(simulate_cvd(c, vision)) for c in hexes]
    else:
        raise ColorEngineError(f"unknown vision {vision!r}")
    best = math.inf
    for i in range(len(labs)):
        for j in range(i + 1, len(labs)):
            best = min(best, ciede2000(labs[i], labs[j]))
    return round(best, 4)


def audit_palette(palette: Sequence[str], paper: str = "#FFFFFF") -> Dict[str, object]:
    """Deterministic palette audit: CVD/clash/grayscale facts, no verdict
    prose.  Callers gate on the numbers (CE-AUD-1)."""
    hexes = [normalize_hex(c) for c in palette]
    if not hexes:
        raise ColorEngineError("audit_palette needs at least one colour")
    luminances = [round(relative_luminance(c), 4) for c in hexes]
    grayscale_ordered = all(
        luminances[i] < luminances[i + 1] for i in range(len(luminances) - 1)
    ) if len(luminances) > 1 else True
    grayscale_decreasing = all(
        luminances[i] > luminances[i + 1] for i in range(len(luminances) - 1)
    ) if len(luminances) > 1 else False
    # Advisory only (R-CE-PRN-3, PR #73 fix #6): highly saturated sRGB
    # colours are likely to clip in CMYK print.  This is a chroma
    # heuristic, NOT FOGRA39/SWOP gamut proofing — the repo ships no
    # CMYK ICC profile; real proofing goes through print_preflight with
    # an operator-supplied profile.  Nothing here emits cmyk().
    cmyk_risk = [c for c in hexes if oklch_from_hex(c)[1] >= 0.18]
    if len(hexes) == 1:
        # No pairs exist; report nulls rather than fabricating a minimum.
        mins: Dict[str, object] = {
            "min_delta_e_normal": None, "min_delta_e_protan": None,
            "min_delta_e_deutan": None, "min_delta_e_tritan": None,
        }
    else:
        mins = {
            "min_delta_e_normal": min_pairwise_delta_e(hexes, "normal"),
            "min_delta_e_protan": min_pairwise_delta_e(hexes, "protan"),
            "min_delta_e_deutan": min_pairwise_delta_e(hexes, "deutan"),
            "min_delta_e_tritan": min_pairwise_delta_e(hexes, "tritan"),
        }
    return {
        "palette": hexes,
        "n": len(hexes),
        **mins,
        "min_contrast_on_paper": round(min(contrast_ratio(c, paper) for c in hexes), 4),
        "luminances": luminances,
        "grayscale_strictly_increasing": grayscale_ordered,
        "grayscale_strictly_decreasing": grayscale_decreasing,
        "cmyk_gamut_risk_advisory": cmyk_risk,
    }


# ---------------------------------------------------------------------------
# 7. Adjacent-figure clash audit (consumes figure_telemetry Lab centroids)
# ---------------------------------------------------------------------------

def clash_audit(
    centers_a: Sequence[Sequence[float]],
    centers_b: Sequence[Sequence[float]],
) -> Dict[str, object]:
    """Pairwise ΔE00 between two figures' dominant Lab centroids.

    ``is_clash`` reproduces the shipped vision_critic rule exactly
    (≥2 pairs in (28, 62) ⇒ PaletteOverridePatch).  Near-duplicate pairs
    (ΔE00 < 8) are reported advisorially and never patch (CE-CL-2).
    """
    clash_pairs: List[List[object]] = []
    duplicate_pairs: List[List[object]] = []
    for i, ca in enumerate(centers_a):
        for j, cb in enumerate(centers_b):
            de = ciede2000(ca, cb)
            if CLASH_DE_MIN < de < CLASH_DE_MAX:
                clash_pairs.append([i, j, round(de, 4)])
            if de < DUPLICATE_DE_MAX:
                duplicate_pairs.append([i, j, round(de, 4)])
    return {
        "clash_count": len(clash_pairs),
        "clash_pairs": clash_pairs,
        "is_clash": len(clash_pairs) >= 2,
        "duplicate_count": len(duplicate_pairs),
        "duplicate_pairs": duplicate_pairs,
    }


# ---------------------------------------------------------------------------
# 8. Automatic palette generation (CE-GEN-*)
# ---------------------------------------------------------------------------

def _validate_n(n: int, lo: int, hi: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or not lo <= n <= hi:
        raise ColorEngineError(f"palette size must be an integer in [{lo}, {hi}]: {n!r}")
    return n


def _vision_labs(hexes: Sequence[str]) -> Dict[str, List[Lab]]:
    """Lab coordinates per vision used by the categorical objective."""
    return {
        "normal": [lab_from_hex(c) for c in hexes],
        "protan": [lab_from_hex(simulate_cvd(c, "protan")) for c in hexes],
        "deutan": [lab_from_hex(simulate_cvd(c, "deutan")) for c in hexes],
    }


def _pair_matrix(labs: Sequence[Lab]) -> List[List[float]]:
    n = len(labs)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            matrix[i][j] = matrix[j][i] = ciede2000(labs[i], labs[j])
    return matrix


def categorical_palette(
    n: int = 8, paper: str = "#FFFFFF", hue_offset: float = 18.0
) -> List[str]:
    """Generate an n-colour categorical palette (CE-GEN-1).

    OKLCH hue wheel (even hues, fixed lightness bands, fixed chroma),
    gamut-mapped, then two deterministic coordinate-descent passes over
    hue (±3°, ±6°) and lightness (±0.04) maximising the worst-case
    ΔE00 over normal/protan/deutan vision, followed by per-colour
    contrast repair to the WCAG non-text floor on ``paper``.  No
    randomness: same (n, paper, offset) ⇒ same hexes on every machine.
    Frozen presets in §9 are this function's output, parity-tested;
    live calls support arbitrary n in [1, 12] (n=1 is a single repaired
    swatch — there are no pairs to optimise).

    Performance (PR #73 fix #5): trial moves change one swatch, so Lab
    coordinates, pairwise ΔE matrices and contrasts are maintained
    incrementally — a trial recomputes only the pairs involving the
    moved index (bit-identical scores: min-selection over identical
    float values, order-free).  Frozen-preset parity tests guard this.
    """
    _validate_n(n, 1, 12)
    paper_hex = normalize_hex(paper)
    if not math.isfinite(hue_offset):
        raise ColorEngineError(f"hue_offset must be finite: {hue_offset!r}")
    lightness_bands = (0.60, 0.50, 0.68, 0.44)
    chroma = 0.15
    if n == 1:
        single = gamut_clip_oklch(0.60, chroma, hue_offset % 360.0)
        return [contrast_repair(single, paper_hex, WCAG_NON_TEXT)]

    def score_from(mins: Dict[str, float], weakest: float) -> float:
        score = min(mins.values())
        if weakest < WCAG_NON_TEXT:
            score -= (WCAG_NON_TEXT - weakest) * 10.0
        return score

    def descend(start_offset: float) -> Tuple[List[str], float]:
        hues = [(start_offset + i * 360.0 / n) % 360.0 for i in range(n)]
        lightness = [lightness_bands[i % len(lightness_bands)] for i in range(n)]
        hexes = [gamut_clip_oklch(lightness[i], chroma, hues[i]) for i in range(n)]
        labs = _vision_labs(hexes)
        pairs = {v: _pair_matrix(labs_v) for v, labs_v in labs.items()}
        contrasts = [contrast_ratio(c, paper_hex) for c in hexes]

        def vision_min(v: str) -> float:
            m = pairs[v]
            return min(m[i][j] for i in range(n) for j in range(i + 1, n))

        cur_mins = {v: vision_min(v) for v in labs}
        cur_score = score_from(cur_mins, min(contrasts))
        for _pass in range(2):
            improved = False
            for i in range(n):
                trials: List[Tuple[float, float]] = []
                for delta in (-6.0, -3.0, 3.0, 6.0):
                    trials.append(((hues[i] + delta) % 360.0, lightness[i]))
                for dL in (-0.04, 0.04):
                    trials.append((hues[i], max(0.35, min(0.72, lightness[i] + dL))))
                for trial_hue, trial_light in trials:
                    trial_hex = gamut_clip_oklch(trial_light, chroma, trial_hue)
                    trial_labs = {
                        "normal": lab_from_hex(trial_hex),
                        "protan": lab_from_hex(simulate_cvd(trial_hex, "protan")),
                        "deutan": lab_from_hex(simulate_cvd(trial_hex, "deutan")),
                    }
                    trial_mins: Dict[str, float] = {}
                    trial_pair_vals: Dict[str, List[float]] = {}
                    for v in labs:
                        m = pairs[v]
                        others = min(
                            (m[j][k] for j in range(n) for k in range(j + 1, n)
                             if j != i and k != i),
                            default=math.inf,
                        )
                        vals = [
                            ciede2000(trial_labs[v], labs[v][j]) if j != i else 0.0
                            for j in range(n)
                        ]
                        trial_pair_vals[v] = vals
                        trial_mins[v] = min(
                            others,
                            min((vals[j] for j in range(n) if j != i), default=math.inf),
                        )
                    trial_contrast = contrast_ratio(trial_hex, paper_hex)
                    weakest = min(
                        min((contrasts[j] for j in range(n) if j != i), default=math.inf),
                        trial_contrast,
                    )
                    trial_score = score_from(trial_mins, weakest)
                    if trial_score > cur_score + 1e-9:
                        hues[i], lightness[i], hexes[i] = trial_hue, trial_light, trial_hex
                        contrasts[i] = trial_contrast
                        for v in labs:
                            labs[v][i] = trial_labs[v]
                            for j in range(n):
                                if j != i:
                                    pairs[v][i][j] = pairs[v][j][i] = trial_pair_vals[v][j]
                        cur_mins, cur_score = trial_mins, trial_score
                        improved = True
            if not improved:
                break
        return hexes, cur_score

    # Multi-start (fixed offsets, no randomness): even-hue starts are
    # strong local minima at n>=8, so five deterministic starts are
    # descended and the best worst-case score wins (CE-GEN-1).
    best_palette: Optional[List[str]] = None
    best_score = -math.inf
    for start in (hue_offset, hue_offset + 30.0, hue_offset + 70.0,
                  hue_offset + 115.0, hue_offset + 170.0):
        candidate, score = descend(start % 360.0)
        if score > best_score + 1e-9:
            best_palette, best_score = candidate, score
    assert best_palette is not None
    # Final role-floor repair: every categorical fill must clear the
    # WCAG non-text floor on the paper it will sit on (CE-GEN-1).
    return [contrast_repair(c, paper_hex, WCAG_NON_TEXT) for c in best_palette]


def sequential_palette(
    n: int = 6, direction: str = "dark_to_light", hue_start: float = 290.0,
    hue_end: float = 45.0, paper: str = "#FFFFFF",
) -> List[str]:
    """Generate a sequential palette (CE-GEN-2): monotonic OKLCH lightness
    with a blue→teal→green→yellow hue drift (the viridis family shape,
    generated — not copied), chroma tapered at the ends.
    ``direction='light_to_dark'`` returns the exact reverse.

    Paper-aware (PR #73 fix #6): on light paper (default) the ramp runs
    L 0.16 → 0.88 (dark→light, frozen legacy behaviour).  On dark paper
    (L < 0.5) the ramp instead runs L 0.88 → 0.38 with the hue drift
    reversed, so the low end never sits invisibly on the paper; the
    ramp is then strictly luminance-*decreasing*, which ``audit_theme``
    accepts as the dark-paper form of grayscale monotonicity.  The
    encoding order is the list order — legends must match it."""
    _validate_n(n, 2, 12)
    if direction not in ("dark_to_light", "light_to_dark"):
        raise ColorEngineError(f"unknown sequential direction: {direction!r}")
    paper_L = oklch_from_hex(normalize_hex(paper))[0]
    out: List[str] = []
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        C = 0.16 * (0.35 + 0.65 * math.sin(math.pi * (0.15 + 0.7 * t)))
        if paper_L >= 0.5:
            L = 0.16 + t * (0.88 - 0.16)
            H = hue_start + (hue_end - hue_start) * t
        else:
            L = 0.88 - t * (0.88 - 0.38)
            H = hue_end + (hue_start - hue_end) * t
        out.append(gamut_clip_oklch(L, C, H))
    return list(reversed(out)) if direction == "light_to_dark" else out


def diverging_palette(
    n: int = 7,
    accent_hue: float = 210.0,
    paper: str = "#FFFFFF",
) -> List[str]:
    """Generate an odd-n diverging palette (CE-GEN-3) around a neutral
    paper-tinted centre; arms sit at accent_hue and accent_hue+180°,
    lightness stepping out in equal OKLCH increments."""
    _validate_n(n, 3, 11)
    if n % 2 == 0:
        raise ColorEngineError(f"diverging palette size must be odd: {n!r}")
    if not math.isfinite(accent_hue):
        raise ColorEngineError(f"accent_hue must be finite: {accent_hue!r}")
    paper_hex = normalize_hex(paper)
    _pl, _pc, paper_hue = oklch_from_hex(paper_hex)
    half = n // 2
    centre = gamut_clip_oklch(0.95, 0.015, paper_hue)
    cols: List[str] = []
    for k in range(half, 0, -1):
        t = k / half
        cols.append(
            gamut_clip_oklch(0.95 - 0.48 * t, 0.03 + 0.11 * t, accent_hue + 180.0)
        )
    cols.append(centre)
    for k in range(1, half + 1):
        t = k / half
        cols.append(gamut_clip_oklch(0.95 - 0.48 * t, 0.03 + 0.11 * t, accent_hue))
    return cols


def harmonize_palette(palette: Sequence[str], accent: str) -> List[str]:
    """Pull every colour's hue 65% of the way toward the accent hue and
    clamp chroma into [0.08, 0.18], preserving each colour's lightness
    ordering (CE-GEN-4 — the automatic successor to hand-picked
    'brand_harmonized'; the legacy frozen preset is untouched)."""
    accent_hue = oklch_from_hex(normalize_hex(accent))[2]
    out: List[str] = []
    for value in palette:
        L, C, H = oklch_from_hex(normalize_hex(value))
        delta = ((accent_hue - H + 180.0) % 360.0) - 180.0
        new_hue = (H + 0.65 * delta) % 360.0
        new_chroma = max(0.08, min(0.18, C))
        out.append(gamut_clip_oklch(L, new_chroma, new_hue))
    return out


# ---------------------------------------------------------------------------
# 9. Preset registry — legacy presets frozen byte-for-byte (CE-PRE-1)
# ---------------------------------------------------------------------------

# Frozen 2026-12-26 from stem_runner.PALETTE_PRESETS (values identical, so
# stem cache keys and existing palette_overrides are unaffected).  Any
# future colour change to a preset REQUIRES a new preset name.
_LEGACY_PRESETS: Dict[str, List[str]] = {
    "okabe_ito": [
        "#E69F00", "#56B4E9", "#009E73", "#F0E442",
        "#0072B2", "#D55E00", "#CC79A7", "#000000",
    ],
    "viridis_discrete": [
        "#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725",
    ],
    "brand_harmonized": [
        "#1B365D", "#008080", "#D95F02", "#7570B3", "#66A61E", "#E7298A",
    ],
}

# Generated presets, frozen as literals from the CE-GEN generators
# (2026-12-26) and parity-tested: regenerating categorical_palette(8) /
# sequential_palette(6) / diverging_palette(7, accent_hue=<DEFAULT_ACCENT
# hue>) must reproduce these lists exactly.  Literals (not import-time
# generation) keep module import instant and the values auditable in diff.
_UAPE_CATEGORICAL_8: List[str] = [
    "#3F8827", "#007463", "#009BC1", "#3049A4",
    "#9F62BF", "#A3345E", "#E37545", "#5A4400",
]
_UAPE_SEQUENTIAL_6: List[str] = [
    "#100030", "#00324F", "#006260", "#389437", "#C6A72B", "#FFCAB3",
]
_UAPE_DIVERGING_7: List[str] = [
    "#834C00", "#B57B41", "#D9B28E", "#F2EEE3", "#96C0E3", "#4D90C3", "#006096",
]

PRESET_PALETTES: Dict[str, List[str]] = {
    **{k: list(v) for k, v in _LEGACY_PRESETS.items()},
    "uape_categorical": list(_UAPE_CATEGORICAL_8),
    "uape_sequential": list(_UAPE_SEQUENTIAL_6),
    "uape_diverging": list(_UAPE_DIVERGING_7),
}
PRESET_NAMES: Tuple[str, ...] = tuple(PRESET_PALETTES.keys())
#: Names the closed-schema Tier-1/VLM palette patch may emit.  The three
#: legacy names keep their meaning; new names are additive (CE-PRE-2).
PATCHABLE_PRESETS: Tuple[str, ...] = (
    "okabe_ito",
    "viridis_discrete",
    "brand_harmonized",
    "uape_categorical",
    "uape_sequential",
)

_PRESET_ACCENTS: Dict[str, str] = {
    "okabe_ito": "#0072B2",
    "viridis_discrete": "#440154",
    "brand_harmonized": "#1B365D",
    "uape_categorical": DEFAULT_ACCENT,
    "uape_sequential": DEFAULT_ACCENT,
    "uape_diverging": DEFAULT_ACCENT,
    "auto": DEFAULT_ACCENT,
}


def preset_palette(name: str, n: Optional[int] = None, paper: str = "#FFFFFF") -> List[str]:
    """Resolve a preset name to hexes (CE-PRE-1).

    ``n=None`` returns the frozen preset.  ``n`` truncates, or — when the
    frozen preset is shorter — extends deterministically from the
    CE-GEN-1 generator continuation, so short legacy presets still serve
    larger figures.  ``'auto'`` is the generated categorical palette.
    """
    if name == "auto":
        return categorical_palette(n if n is not None else 8, paper=paper)
    if name not in PRESET_PALETTES:
        raise ColorEngineError(
            f"unknown palette preset {name!r}; expected one of {PRESET_NAMES + ('auto',)}"
        )
    frozen = PRESET_PALETTES[name]
    if n is None:
        return list(frozen)
    _validate_n(n, 1, 12)
    if n <= len(frozen):
        return list(frozen[:n])
    generated = categorical_palette(n, paper=paper)
    return list(frozen) + generated[len(frozen):]


# ---------------------------------------------------------------------------
# 10. Automatic document theme (CE-TOK-*)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ColorEngineConfig:
    """Inputs to :func:`resolve_theme`.  All fields optional; the default
    config is the byte-identical legacy appearance (CE-TOK-5)."""

    preset: str = "auto"
    n_categorical: int = 6
    paper: str = "#FFFFFF"
    ink: Optional[str] = None
    accent: Optional[str] = None
    dominant_lab: Optional[Sequence[float]] = None

    def __post_init__(self) -> None:
        if self.preset != "auto" and self.preset not in PRESET_PALETTES:
            raise ColorEngineError(
                f"unknown preset {self.preset!r}; expected 'auto' or one of {PRESET_NAMES}"
            )
        _validate_n(self.n_categorical, 1, 12)
        normalize_hex(self.paper)
        if self.ink is not None:
            normalize_hex(self.ink)
        if self.accent is not None:
            normalize_hex(self.accent)
        if self.dominant_lab is not None:
            vals = tuple(float(v) for v in self.dominant_lab)
            if len(vals) != 3 or any(not math.isfinite(v) for v in vals):
                raise ColorEngineError(f"dominant_lab must be three finite numbers: {self.dominant_lab!r}")
            object.__setattr__(self, "dominant_lab", vals)

    def to_dict(self) -> Dict[str, object]:
        d = asdict(self)
        if self.dominant_lab is not None:
            d["dominant_lab"] = [round(float(v), 4) for v in self.dominant_lab]
        return d


@dataclass(frozen=True)
class ThemeTokens:
    """Resolved document theme — every value '#RRGGBB' (CE-TOK-1)."""

    engine_version: str
    preset: str
    paper: str
    ink: str
    accent: str
    accent_ink: str
    muted: str
    line: str
    tint: str
    danger: str
    danger_tint: str
    danger_ink: str
    categorical: List[str] = field(default_factory=list)
    sequential: List[str] = field(default_factory=list)
    diverging: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "engine_version": self.engine_version,
            "preset": self.preset,
            "paper": self.paper,
            "ink": self.ink,
            "accent": self.accent,
            "accent_ink": self.accent_ink,
            "muted": self.muted,
            "line": self.line,
            "tint": self.tint,
            "danger": self.danger,
            "danger_tint": self.danger_tint,
            "danger_ink": self.danger_ink,
            "categorical": list(self.categorical),
            "sequential": list(self.sequential),
            "diverging": list(self.diverging),
        }

    def to_typst_dict(self) -> Dict[str, str]:
        """Scalar tokens only, for ``sys.inputs.color_tokens`` (master.typ
        reads these keys; palette lists ship via the STEM/figure paths)."""
        return {
            "paper": self.paper,
            "ink": self.ink,
            "accent": self.accent,
            "accent_ink": self.accent_ink,
            "muted": self.muted,
            "line": self.line,
            "tint": self.tint,
            "danger": self.danger,
            "danger_tint": self.danger_tint,
            "danger_ink": self.danger_ink,
        }

    def cairo_rgb(self, token: str) -> RGB01:
        value = getattr(self, token, None)
        if not isinstance(value, str):
            raise ColorEngineError(f"unknown scalar colour token: {token!r}")
        return hex_to_rgb01(value)


def _derive_accent(config: ColorEngineConfig) -> str:
    if config.accent is not None:
        return normalize_hex(config.accent)
    if config.dominant_lab is not None:
        _L, C, H = lab_to_oklch(config.dominant_lab)
        if C >= 0.02:  # chromatic centroid: derive, clamped (CE-TOK-3)
            L = max(0.42, min(0.55, _L if _L > 0 else 0.48))
            return gamut_clip_oklch(L, max(0.09, min(0.20, C)), H)
    return _PRESET_ACCENTS[config.preset]


def _ensure_background_contrast(bg_hex: str, fg_hex: str, min_ratio: float) -> str:
    """Step a background token's lightness away from the foreground ink
    until ``fg on bg`` clears ``min_ratio`` (PR #73 fix #2: tint /
    danger_tint must stay legible under the theme ink on BOTH papers).
    Raises if unreachable — a tint that cannot carry ink must not ship."""
    bg = normalize_hex(bg_hex)
    fg = normalize_hex(fg_hex)
    if contrast_ratio(fg, bg) >= min_ratio:
        return bg
    L, C, H = oklch_from_hex(bg)
    fg_L = oklch_from_hex(fg)[0]
    step = 0.02 if L >= fg_L else -0.02
    candidate_L = L
    for _ in range(60):
        candidate_L = round(candidate_L + step, 4)
        if candidate_L < 0.0 or candidate_L > 1.0:
            break
        candidate = gamut_clip_oklch(candidate_L, C, H)
        if contrast_ratio(fg, candidate) >= min_ratio:
            return candidate
    raise ColorEngineError(
        f"background {bg_hex!r} cannot reach {min_ratio}:1 under ink {fg_hex!r}"
    )


def resolve_theme(config: Optional[ColorEngineConfig] = None) -> ThemeTokens:
    """Resolve a complete, audited document theme automatically (CE-TOK-*).

    Automatic does not mean magical: the accent is either explicit, or
    derived from the first/chromatic dominant Lab centroid (Stage-3
    telemetry, clamped for print), or the frozen default.  Every scalar
    token is then contrast-repaired to its role floor.  Same config ⇒
    same tokens on every machine (no wall clock, no randomness).
    """
    cfg = config or ColorEngineConfig()
    paper = normalize_hex(cfg.paper)
    paper_L, _pc, paper_H = oklch_from_hex(paper)
    light_paper = paper_L >= 0.5

    accent_raw = _derive_accent(cfg)
    accent = contrast_repair(accent_raw, paper, WCAG_NON_TEXT)
    accent_hue = oklch_from_hex(accent)[2]

    if cfg.ink is not None:
        ink = contrast_repair(normalize_hex(cfg.ink), paper, WCAG_BODY_TEXT)
    else:
        ink_L = 0.17 if light_paper else 0.92
        ink_raw = gamut_clip_oklch(ink_L, 0.02, accent_hue)
        ink = contrast_repair(ink_raw, paper, INK_TARGET_CONTRAST)

    # Muted = ink stepped toward paper in lightness, repaired to AA body.
    ink_L2, ink_C, ink_H = oklch_from_hex(ink)
    muted_L = ink_L2 + (paper_L - ink_L2) * 0.45
    muted_raw = gamut_clip_oklch(max(0.0, min(1.0, muted_L)), ink_C, ink_H)
    muted = contrast_repair(muted_raw, paper, WCAG_BODY_TEXT)

    line_L = 0.78 if light_paper else 0.35
    # Near-achromatic paper has a numerically unstable hue; neutrals then
    # take the accent hue at tiny chroma (still visibly neutral).
    neutral_hue = paper_H if _pc >= 0.02 else accent_hue
    line = gamut_clip_oklch(line_L, 0.01, neutral_hue)

    tint_L = 0.96 if light_paper else 0.22
    tint_raw = gamut_clip_oklch(tint_L, 0.025, accent_hue)
    tint = _ensure_background_contrast(tint_raw, ink, WCAG_BODY_TEXT)

    accent_ink, _r = best_text_on(accent)
    danger_ink, _r2 = best_text_on(DIAGNOSTIC_STROKE)
    _dl, _dc, danger_hue = oklch_from_hex(DIAGNOSTIC_STROKE)
    # PR #73 fix #2: danger_tint follows the paper polarity (was a
    # hardcoded light L=0.96 — illegible under light ink on dark paper).
    danger_tint_L = 0.96 if light_paper else 0.22
    danger_tint_raw = gamut_clip_oklch(danger_tint_L, 0.03, danger_hue)
    danger_tint = _ensure_background_contrast(danger_tint_raw, ink, WCAG_BODY_TEXT)

    if cfg.preset == "viridis_discrete":
        sequential = preset_palette("viridis_discrete")
    elif cfg.preset == "uape_sequential":
        # Paper-adapted ramp (frozen preset stays the light-paper form).
        sequential = sequential_palette(6, paper=paper)
    else:
        sequential = sequential_palette(6, paper=paper)

    return ThemeTokens(
        engine_version=ENGINE_VERSION,
        preset=cfg.preset,
        paper=paper,
        ink=ink,
        accent=accent,
        accent_ink=accent_ink,
        muted=muted,
        line=line,
        tint=tint,
        danger=DIAGNOSTIC_STROKE,
        danger_tint=danger_tint,
        danger_ink=danger_ink,
        categorical=preset_palette(cfg.preset, n=cfg.n_categorical, paper=paper),
        sequential=sequential,
        diverging=diverging_palette(7, accent_hue=accent_hue, paper=paper),
    )


def audit_theme(tokens: ThemeTokens) -> Dict[str, object]:
    """Role-floor audit of a resolved theme (CE-AUD-2).  Returns facts +
    a fail-closed ``errors`` list; empty errors = theme may ship."""
    errors: List[str] = []
    report: Dict[str, object] = {
        "engine_version": tokens.engine_version,
        "preset": tokens.preset,
        "ink_on_paper": round(contrast_ratio(tokens.ink, tokens.paper), 4),
        "accent_on_paper": round(contrast_ratio(tokens.accent, tokens.paper), 4),
        "accent_ink_on_accent": round(contrast_ratio(tokens.accent_ink, tokens.accent), 4),
        "muted_on_paper": round(contrast_ratio(tokens.muted, tokens.paper), 4),
        "danger_ink_on_danger": round(contrast_ratio(tokens.danger_ink, tokens.danger), 4),
        "ink_on_tint": round(contrast_ratio(tokens.ink, tokens.tint), 4),
        "ink_on_danger_tint": round(contrast_ratio(tokens.ink, tokens.danger_tint), 4),
        "categorical": audit_palette(tokens.categorical, tokens.paper),
        "sequential": audit_palette(tokens.sequential, tokens.paper),
        "diverging": audit_palette(tokens.diverging, tokens.paper),
    }
    if float(report["ink_on_paper"]) < WCAG_BODY_TEXT:  # type: ignore[arg-type]
        errors.append("ink_on_paper below WCAG 4.5:1")
    if float(report["accent_on_paper"]) < WCAG_NON_TEXT:  # type: ignore[arg-type]
        errors.append("accent_on_paper below WCAG non-text 3:1")
    if float(report["accent_ink_on_accent"]) < WCAG_BODY_TEXT:  # type: ignore[arg-type]
        errors.append("accent_ink_on_accent below WCAG 4.5:1")
    if float(report["muted_on_paper"]) < WCAG_BODY_TEXT:  # type: ignore[arg-type]
        errors.append("muted_on_paper below WCAG 4.5:1")
    if float(report["ink_on_tint"]) < WCAG_BODY_TEXT:  # type: ignore[arg-type]
        errors.append("ink_on_tint below WCAG 4.5:1")
    if float(report["ink_on_danger_tint"]) < WCAG_BODY_TEXT:  # type: ignore[arg-type]
        errors.append("ink_on_danger_tint below WCAG 4.5:1")
    seq_audit = report["sequential"]
    assert isinstance(seq_audit, dict)
    if not (seq_audit["grayscale_strictly_increasing"] or seq_audit["grayscale_strictly_decreasing"]):
        errors.append("sequential palette is not strictly monotonic in luminance")
    report["errors"] = errors
    report["ok"] = not errors
    return report


def theme_to_typst_dict(tokens: ThemeTokens) -> Dict[str, str]:
    return tokens.to_typst_dict()


# ---------------------------------------------------------------------------
# 11. CLI — mirrors font_assurance / layout_composition `check` convention
# ---------------------------------------------------------------------------

def _check() -> int:
    tokens = resolve_theme()
    report = audit_theme(tokens)
    print(json.dumps({"tokens": tokens.to_dict(), "audit": report}, indent=2, sort_keys=True))
    if not report["ok"]:
        print("CE check: FAIL", file=sys.stderr)
        return 1
    print("CE check: PASS")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args or args[0] == "check":
        try:
            return _check()
        except ColorEngineError as exc:
            print(f"CE check: FAIL ({exc})", file=sys.stderr)
            return 1
    if args[0] == "theme":
        print(json.dumps(resolve_theme().to_dict(), indent=2, sort_keys=True))
        return 0
    if args[0] == "palette":
        if len(args) < 2:
            print("usage: python -m uape_layout.color_engine palette <preset> [n]", file=sys.stderr)
            return 2
        n = int(args[2]) if len(args) > 2 else None
        try:
            print(json.dumps(preset_palette(args[1], n=n)))
        except (ColorEngineError, ValueError) as exc:
            print(f"CE palette: FAIL ({exc})", file=sys.stderr)
            return 1
        return 0
    print(f"unknown subcommand: {args[0]!r} (expected check|theme|palette)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
