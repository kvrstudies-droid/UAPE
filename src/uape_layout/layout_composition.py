"""Layout Composition Engine (LCC-1.0.0).

Contract: contracts/layout-composition-1.0.0.md
Decision gate: docs/adr-0005-layout-composition.md (Option B — Python
brain + JSON layout plan + Typst introspection over the existing
convergence loop).

Division of labour (ADR-0005 §6):
  * Python composes: classification, hints, image analysis, bounded
    solver, verification driver, visual regression.
  * Typst realizes and is the source of truth: line breaking,
    pagination, ``measure``/``layout`` fit, ``query``/``locate``
    structure.  Python estimates are HINTS and never pass/fail.
  * FA owns fonts (every ``family_hint`` MUST be an FA manifest
    family); CWC owns content (this layer reads IR fields only).

Fail-closed: every failure carries an ``LCC-*`` code defined in
contract §10; the module's ``FAILURE_CODES`` MUST equal that set.
Deterministic + offline: no wall-clock fields in plans, fixed kmeans
seed, EPOCH_ZERO rendering timestamps, FA font inventory only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import typst
from kiwisolver import Solver as _KiwiSolver, Variable as _KiwiVar, strength as _kiwi_strength
from kiwisolver.exceptions import UnsatisfiableConstraint as _KiwiUnsatisfiable
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import font_assurance as fa
from .schema import (
    BaseBlock,
    DiagnosticCalloutNode,
    DocumentManifest,
    HeadingNode,
    ImageNode,
    ListNode,
    ParagraphNode,
    StemPlotNode,
    TableNode,
)

ENGINE_VERSION = "1.0.0"
LCC_VERSION = "1.0.0"
SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "contracts"
    / "layout-composition-1.0.0.schema.json"
)
CONTRACT_PATH = (
    Path(__file__).resolve().parents[2]
    / "contracts"
    / "layout-composition-1.0.0.md"
)
EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)

# Salience / analysis constants — calibrated in ADR-0005 Phase 1 probes
# (blob-TL peak_ratio 11.1, blob-BR 23.6, uniform 1.0, framed 4.8).
SALIENCY_ACTIVE_PEAK = 5.0
SALIENCY_UNIFORM_PEAK = 3.0
QUIET_BAND_FRACTION = 0.10
KMEANS_SEED = 42
KMEANS_K = 5
WCAG_AA_BODY = 4.5
MIN_FIGURE_WIDTH_PT = 120.0
MAX_IMAGE_BOX_PT = 560.0
OVERLAP_IOU = 0.25
# Word boxes from pymupdf are line-metric based (ascender/descender
# padding), not pure ink: first-line headings can read ~3.5pt above the
# margin while the ink sits inside.  4pt absorbs that padding; deliberate
# overflows in the controls are >= 15pt outside.
OVERLAP_TOL_PT = 4.0

# Role -> FA role used to pick the family hint (contract §2.1).
ROLE_TO_FA_ROLE: Dict[str, str] = {
    "heading": "display-te",
    "body": "body-te",
    "list": "body-te",
    "table": "body-te",
    "figure": "figure-latin",
    "stem": "figure-latin",
    "callout": "body-te",
    "math": "math",
    "caption": "body-latin",
}

# Soft gap-after defaults per role (contract §5.4).
GAP_AFTER_PT: Dict[str, float] = {
    "heading": 14.0,
    "body": 8.0,
    "list": 8.0,
    "table": 8.0,
    "figure": 10.0,
    "stem": 10.0,
    "callout": 10.0,
    "math": 10.0,
    "caption": 6.0,
}


class LccFailure(str, Enum):
    CLS = "LCC-CLS-001"
    MSR = "LCC-MSR-001"
    CST = "LCC-CST-001"
    OVF = "LCC-OVF-001"
    OVL = "LCC-OVL-001"
    FNT = "LCC-FNT-001"
    IMG = "LCC-IMG-001"
    DET = "LCC-DET-001"
    ACC = "LCC-ACC-001"
    SCH = "LCC-SCH-001"
    BGT = "LCC-BGT-001"
    REC = "LCC-REC-001"  # cross-channel disagreement (contract §9.4)
    ENG = "LCC-ENG-001"  # layout-energy evaluation failed (contract §14)
    PRN = "LCC-PRN-001"  # external PDF/X conversion unavailable/failed (§15.6)


#: Every failure code this contract defines (R-LCC-12.1).  The stability
#: test asserts this set equals the codes named in contract §10.
FAILURE_CODES: frozenset = frozenset(c.value for c in LccFailure)


class LccError(RuntimeError):
    """Structured, fail-closed LCC error (R-LCC-5.3 / §10)."""

    def __init__(self, code: LccFailure, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(f"{code.value}: {detail}")


# --------------------------------------------------------------------------
# Layout plan models (contract §3 — pydantic IS the schema source)
# --------------------------------------------------------------------------


class PageSetup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper: str = "a4"
    margin_top_pt: float = Field(default=70.87, ge=0)
    margin_bottom_pt: float = Field(default=70.87, ge=0)
    margin_left_pt: float = Field(default=79.37, ge=0)
    margin_right_pt: float = Field(default=79.37, ge=0)
    columns: int = Field(default=1, ge=1)

    @field_validator("columns")
    @classmethod
    def _v1_single_column(cls, v: int) -> int:
        # LCC v1 solves columns=1 only (contract §1); fail closed otherwise.
        if v != 1:
            raise ValueError("LCC v1 supports columns=1 only (LCC-CST-001)")
        return v


class TypographyDecision(BaseModel):
    """Font-aware, text-aware typography decision (hints labelled)."""

    model_config = ConfigDict(extra="forbid")

    block_id: str
    role: str
    family_hint: str
    size_pt: float = Field(gt=0)
    leading_mult: float = Field(gt=0)
    estimated_lines_hint: Optional[int] = Field(default=None, ge=0)
    estimated_height_hint_pt: Optional[float] = Field(default=None, ge=0)
    measured_height_pt: Optional[float] = Field(default=None, ge=0)
    text_chars: int = Field(default=0, ge=0)


class ImageDecision(BaseModel):
    """Image-aware decision record (contract §6)."""

    model_config = ConfigDict(extra="forbid")

    block_id: str
    native_px: Tuple[int, int]
    aspect: float = Field(gt=0)
    focal_norm: Tuple[float, float]
    quiet_zone_px: Tuple[int, int, int, int]  # L T R B
    palette_hex: List[str] = Field(min_length=1, max_length=5)
    text_color: str
    contrast_ratio: float = Field(ge=0)
    requested_pt: Tuple[float, float]
    crop_policy: str = "fit-width"
    upscale_required: bool = False
    saliency_peak_ratio: float = Field(ge=0)
    box_width_pt: float = Field(gt=0)
    box_height_pt: float = Field(gt=0)

    @field_validator("text_color")
    @classmethod
    def _hex_color(cls, v: str) -> str:
        if not (len(v) == 7 and v.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in v[1:])):
            raise ValueError(f"invalid hex color: {v!r}")
        return v.lower()

    @field_validator("palette_hex")
    @classmethod
    def _hex_palette(cls, v: List[str]) -> List[str]:
        for c in v:
            if not (len(c) == 7 and c.startswith("#")):
                raise ValueError(f"invalid palette color: {c!r}")
        return [c.lower() for c in v]

    @field_validator("crop_policy")
    @classmethod
    def _policy(cls, v: str) -> str:
        if v not in ("fit-width", "fit-box", "cover-focal"):
            raise ValueError(f"unknown crop policy: {v!r}")
        return v


class PlacementDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_id: str
    order: int = Field(ge=0)
    role: str
    width_scale: float = Field(gt=0, le=4.0)
    gap_after_pt: float = Field(ge=0)


class PaginationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_order: List[str] = Field(min_length=1)
    page_budget: Optional[int] = Field(default=None, gt=0)
    reader_break_ids: List[str] = Field(default_factory=list)


class Provenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_version: str
    lcc_version: str
    manifest_sha256: str
    ir_sha256: str
    image_sha256: Dict[str, str] = Field(default_factory=dict)


class ConstraintReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    solver: str = "kiwisolver+sequential-placement"
    hard_ok: bool
    violations: List[str] = Field(default_factory=list)
    n_variables: int = Field(ge=0)
    n_constraint_rows: int = Field(ge=0)
    # NOTE: no wall-clock here — R-LCC-10.1 requires byte-identical plans.
    # Timing is logged by tooling, never stored in the artifact.


class LayoutPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lcc_version: str = LCC_VERSION
    page_setup: PageSetup
    typography: List[TypographyDecision] = Field(min_length=1)
    images: List[ImageDecision] = Field(default_factory=list)
    placements: List[PlacementDecision] = Field(min_length=1)
    pagination: PaginationDecision
    provenance: Provenance
    constraints: ConstraintReport

    @model_validator(mode="after")
    def _consistency(self) -> "LayoutPlan":
        if self.lcc_version != LCC_VERSION:
            raise ValueError("lcc_version mismatch (LCC-SCH-001)")
        place_ids = [p.block_id for p in self.placements]
        if len(set(place_ids)) != len(place_ids):
            raise ValueError("duplicate placement ids (LCC-CST-001)")
        if self.pagination.block_order != place_ids:
            raise ValueError("block_order must match placement order (LCC-CST-001)")
        typo_ids = {t.block_id for t in self.typography}
        if typo_ids != set(place_ids):
            raise ValueError("typography/placement id mismatch (LCC-CST-001)")
        img_ids = {i.block_id for i in self.images}
        if not img_ids <= set(place_ids):
            raise ValueError("image id not placed (LCC-CST-001)")
        return self


def dump_schema() -> str:
    """JSON Schema 2020-12 for the layout plan (R-LCC-3.1)."""
    schema = LayoutPlan.model_json_schema(by_alias=True, ref_template="#/$defs/{model}")
    schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    schema["title"] = "UAPE Layout Plan (LCC-1.0.0)"
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def plan_to_bytes(plan: LayoutPlan) -> bytes:
    """Deterministic plan bytes: sorted keys, no wall clock (R-LCC-10.1)."""
    data = plan.model_dump(mode="json")
    return (json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# --------------------------------------------------------------------------
# Content classification (text-aware; contract §2.1)
# --------------------------------------------------------------------------

_ROLE_BY_TYPE: Dict[str, str] = {
    "heading": "heading",
    "paragraph": "body",
    "list": "list",
    "table": "table",
    "image": "figure",
    "stem_plot": "stem",
    "diagnostic": "callout",
}


def classify_block(block: BaseBlock) -> str:
    """IR node -> LCC role. Unknown types fail closed (LCC-CLS-001)."""
    btype = getattr(block, "type", None)
    role = _ROLE_BY_TYPE.get(str(btype))
    if role is None:
        if isinstance(block, HeadingNode):
            return "heading"
        if isinstance(block, ParagraphNode):
            return "body"
        if isinstance(block, ListNode):
            return "list"
        if isinstance(block, TableNode):
            return "table"
        if isinstance(block, ImageNode):
            return "figure"
        if isinstance(block, StemPlotNode):
            return "stem"
        if isinstance(block, DiagnosticCalloutNode):
            return "callout"
        raise LccError(LccFailure.CLS, f"unknown IR node type: {type(block).__name__}")
    return role


def primary_family(manifest: "fa.FontManifest") -> str:
    """FA primary = body-te role (same rule as font_assurance:523)."""
    for e in manifest.fonts:
        if e.role == "body-te":
            return e.family
    if manifest.fonts:
        return manifest.fonts[0].family
    raise LccError(LccFailure.FNT, "FA manifest has no fonts")


def resolve_family_hint(role: str, entries: Sequence[fa.FontEntry], primary: str) -> str:
    """Role -> FA manifest family (R-LCC-1.1). Not in manifest -> FNT-001."""
    fa_role = ROLE_TO_FA_ROLE.get(role)
    if fa_role:
        for e in entries:
            if e.role == fa_role:
                return e.family
    for e in entries:
        if e.role == "body-te":
            return e.family
    if any(e.family == primary for e in entries):
        return primary
    raise LccError(
        LccFailure.FNT,
        f"no manifest family for role {role!r} (primary {primary!r} unknown)",
    )


def _span_text(spans: Sequence[Any]) -> str:
    out: List[str] = []
    for sp in spans:
        if getattr(sp, "kind", "text") == "text":
            out.append(getattr(sp, "text", ""))
    return "".join(out)


def _block_text(block: BaseBlock) -> str:
    if isinstance(block, ParagraphNode):
        return _span_text(block.spans)
    if isinstance(block, HeadingNode):
        return _span_text(block.spans)
    if isinstance(block, ImageNode):
        return block.alt_text or ""
    if isinstance(block, DiagnosticCalloutNode):
        return f"{block.summary} {block.reader_message or ''}".strip()
    return ""


def _is_telugu(text: str) -> bool:
    return any(0x0C00 <= ord(ch) <= 0x0C7F for ch in text)


def estimate_lines_hint(text: str, size_pt: float, width_pt: float) -> Optional[int]:
    """HINT only (contract §4.1): avg advance 0.52 em, never pass/fail."""
    if not text or width_pt <= 0 or size_pt <= 0:
        return None
    chars_per_line = max(1, int(width_pt / (size_pt * 0.52)))
    return max(1, math.ceil(len(text) / chars_per_line))


# --------------------------------------------------------------------------
# Image analysis (image-aware; contract §6/§7)
# --------------------------------------------------------------------------


def _spectral_residual(gray64: np.ndarray) -> np.ndarray:
    """Hou & Zhang (2007) spectral residual on a 64x64 gray image."""
    f = np.fft.fft2(gray64.astype(np.float64))
    logspec = np.log1p(np.abs(f))
    avg = cv2.blur(logspec, (3, 3))
    residual = logspec - avg
    sal = np.abs(np.fft.ifft2(np.exp(residual + 1j * np.angle(f)))) ** 2
    sal = cv2.GaussianBlur(sal, (9, 9), 2.5)
    return sal


def _quiet_zones(gray: np.ndarray) -> Tuple[int, int, int, int]:
    """Border bands of gradient activity <= 10% of peak (contract §7.3)."""
    gy, gx = np.gradient(gray.astype(np.float64))
    act = np.sqrt(gx * gx + gy * gy)
    col = act.mean(axis=0)
    row = act.mean(axis=1)
    thr = QUIET_BAND_FRACTION * max(float(col.max()), float(row.max()), 1e-9)

    def band(v: np.ndarray) -> int:
        n = 0
        for x in v:
            if x <= thr:
                n += 1
            else:
                break
        return int(n)

    return (band(col), band(row), band(col[::-1]), band(row[::-1]))


def _wcag_luminance(rgb: Tuple[int, int, int]) -> float:
    # CE-1.0.0 (ADR-0015): single WCAG implementation in the colour
    # engine.  Parity-checked exact vs the former local formula
    # (docs/verification/color-engine-2026-12-26/report.md).  PR #73
    # review fix #1: this module's triples are 0..255 — the explicit
    # rgb255 API, never scale-guessed 0..1 coercion.
    from uape_layout.color_engine import relative_luminance_rgb255

    return relative_luminance_rgb255(tuple(int(x) for x in rgb))


def wcag_contrast(a: Tuple[int, int, int], b: Tuple[int, int, int]) -> float:
    from uape_layout.color_engine import contrast_ratio_rgb255

    return contrast_ratio_rgb255(a, b)


def _hex(rgb: Iterable[int]) -> str:
    r, g, b = (int(x) for x in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def analyze_image(path: Path, block_id: str) -> Dict[str, Any]:
    """Full image analysis (contract §6/§7). Failure -> LCC-IMG-001."""
    try:
        from PIL import Image as _PILImage

        with _PILImage.open(path) as im:
            img = np.asarray(im.convert("RGB"))
        if img.ndim != 3 or img.shape[0] < 8 or img.shape[1] < 8:
            raise LccError(LccFailure.IMG, f"image too small or bad shape: {img.shape}")
    except LccError:
        raise
    except Exception as exc:  # noqa: BLE001 — any decode failure is IMG-001
        raise LccError(LccFailure.IMG, f"unreadable image {path}: {exc}") from exc

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    g64 = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)

    sal = _spectral_residual(g64)
    mean = float(sal.mean())
    if not math.isfinite(mean) or mean <= 0:
        raise LccError(LccFailure.IMG, "non-finite saliency")
    peak_ratio = float(sal.max() / (mean + 1e-9))
    py, px = np.unravel_index(int(np.argmax(sal)), sal.shape)
    focal_s = (float(px) / 63.0, float(py) / 63.0)

    corners = cv2.goodFeaturesToTrack(g64, 25, 0.01, 8)
    if corners is not None and len(corners) > 0:
        c = corners.reshape(-1, 2).mean(axis=0)
        focal_c = (float(c[0]) / 63.0, float(c[1]) / 63.0)
    else:
        focal_c = (0.5, 0.5)

    if peak_ratio >= SALIENCY_ACTIVE_PEAK:
        focal = (
            0.7 * focal_s[0] + 0.3 * focal_c[0],
            0.7 * focal_s[1] + 0.3 * focal_c[1],
        )
    else:
        focal = focal_c

    quiet = _quiet_zones(gray)

    sm = img.reshape(-1, 3)[::4].astype(np.float32)
    cv2.setRNGSeed(KMEANS_SEED)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, centers = cv2.kmeans(
        sm, KMEANS_K, None, criteria, 3, cv2.KMEANS_PP_CENTERS
    )
    counts = np.bincount(labels.flatten(), minlength=KMEANS_K)
    order = np.argsort(-counts)
    palette = [_hex(centers[i]) for i in order]
    dominant = tuple(int(x) for x in centers[order[0]])

    on_white = wcag_contrast((255, 255, 255), dominant)
    on_black = wcag_contrast((0, 0, 0), dominant)
    if on_white >= on_black:
        text_color, ratio = "#ffffff", on_white
        # white text needs a dark dominant: prefer black text on dominant if dominant light
        if _wcag_luminance(dominant) > 0.4:
            text_color, ratio = "#000000", wcag_contrast((0, 0, 0), dominant)
    else:
        text_color, ratio = "#000000", on_black
        if _wcag_luminance(dominant) <= 0.4:
            text_color, ratio = "#ffffff", wcag_contrast((255, 255, 255), dominant)

    return {
        "block_id": block_id,
        "native_px": (int(w), int(h)),
        "aspect": float(w) / float(h),
        "focal_norm": (round(focal[0], 4), round(focal[1], 4)),
        "quiet_zone_px": quiet,
        "palette_hex": palette,
        "text_color": text_color,
        "contrast_ratio": round(float(ratio), 2),
        "saliency_peak_ratio": round(peak_ratio, 3),
    }


# --------------------------------------------------------------------------
# Solver (bounded; contract §5)
# --------------------------------------------------------------------------


def solve_image_box(
    analysis: Dict[str, Any],
    column_width_pt: float,
    requested_pt: Tuple[float, float],
    max_height_pt: float = MAX_IMAGE_BOX_PT,
) -> Tuple[float, float, int, int]:
    """Continuous image-box fit via kiwisolver (REQUIRED bounds, WEAK
    native preference). Infeasible -> LCC-CST-001 (R-LCC-5.3).

    Returns (box_w, box_h, n_variables, n_rows).
    """
    native_w_px, native_h_px = analysis["native_px"]
    native_w_pt = native_w_px * 72.0 / 96.0
    aspect = analysis["aspect"]

    s = _KiwiSolver()
    w = _KiwiVar("w")
    h = _KiwiVar("h")
    rows = 0

    if column_width_pt < MIN_FIGURE_WIDTH_PT:
        raise LccError(
            LccFailure.CST,
            f"column width {column_width_pt:.1f}pt < min figure {MIN_FIGURE_WIDTH_PT}pt",
        )
    s.addConstraint(w <= column_width_pt); rows += 1
    s.addConstraint(h <= max_height_pt); rows += 1
    s.addConstraint(w >= min(MIN_FIGURE_WIDTH_PT, column_width_pt)); rows += 1
    # Aspect equality is REQUIRED (the box must respect the image aspect).
    s.addConstraint(w - h * aspect == 0.0); rows += 1
    # No silent upscale: the box may never need more pixels than native.
    s.addConstraint(w <= native_w_pt); rows += 1
    # Soft preferences (edit variables at WEAK strength): requested size
    # first, then native width — REQUIRED bounds always win.
    pref_w = min(requested_pt[0], column_width_pt, native_w_pt)
    pref_h = min(requested_pt[1], max_height_pt, pref_w / aspect)
    s.addEditVariable(w, _kiwi_strength.weak)
    s.addEditVariable(h, _kiwi_strength.weak)
    s.suggestValue(w, pref_w); rows += 1
    s.suggestValue(h, pref_h); rows += 1

    try:
        s.updateVariables()
    except _KiwiUnsatisfiable as exc:
        raise LccError(LccFailure.CST, f"image box infeasible: {exc}") from exc
    except Exception as exc:  # noqa: BLE001 — any solver failure is CST-001
        raise LccError(LccFailure.CST, f"image box solver failed: {exc}") from exc

    bw, bh = float(w.value()), float(h.value())
    if not (math.isfinite(bw) and math.isfinite(bh)) or bw <= 0 or bh <= 0:
        raise LccError(LccFailure.CST, f"non-finite box ({bw}, {bh})")
    # Deterministic rounding to 0.01pt.
    bw, bh = round(bw, 2), round(bh, 2)
    if bw * 96.0 / 72.0 > native_w_px + 0.5:
        raise LccError(
            LccFailure.CST,
            f"box {bw}pt would upscale native {native_w_px}px",
        )
    return bw, bh, 2, rows


def solve_placements(
    blocks: Sequence[BaseBlock], roles: Dict[str, str]
) -> Tuple[List[PlacementDecision], int, int]:
    """Sequential placement in IR order (contract §5.1). O(n); records
    operation counts for the bound test (R-LCC-5.4)."""
    placements: List[PlacementDecision] = []
    rows = 0
    for i, block in enumerate(blocks):
        bid = str(block.id)
        role = roles[bid]
        placements.append(
            PlacementDecision(
                block_id=bid,
                order=i,
                role=role,
                width_scale=1.0,
                gap_after_pt=GAP_AFTER_PT.get(role, 8.0),
            )
        )
        rows += 2  # order-preservation row + gap row per block
    return placements, 2 * len(blocks), rows


# --------------------------------------------------------------------------
# Measurement probes (Typst = source of truth; contract §4)
# --------------------------------------------------------------------------


def probe_heights(
    items: Sequence[Tuple[str, str, float]],
    width_pt: float,
    *,
    package_path: Optional[Path] = None,
) -> Dict[str, float]:
    """Measure real block heights through Typst ``measure`` + query.

    items: (block_id, text, size_pt). Returns {block_id: height_pt}.
    Failure -> LCC-MSR-001 (R-LCC-1.4).
    """
    if not items:
        return {}
    lines: List[str] = [
        "#set page(width: 1000pt, height: 1000pt, margin: 0pt)",
        "#set text(font: \"Noto Sans Telugu\", size: 10pt)",
        "#context {",
        "  let out = (",
    ]
    for bid, text, size in items:
        safe = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
        safe = "".join(ch for ch in safe if ch.isprintable() or ch == " ")
        lines.append(
            f'    "{bid}": measure(width: {width_pt}pt, text(size: {size}pt)["{safe}"]).height.pt(),'
        )
    lines += [
        "  );",
        '  [#metadata(out) <lcc_heights>]',
        "}",
    ]
    src = "\n".join(lines).encode("utf-8")
    try:
        raw = typst.query(
            src,
            "<lcc_heights>",
            root=".",
            font_paths=[str(fa.FONTS_DIR)],
            ignore_system_fonts=True,
            package_path=str(package_path) if package_path else None,
        )
        payload = json.loads(raw)[0]["value"]
        heights = {str(k): float(v) for k, v in payload.items()}
        for k, v in heights.items():
            if not math.isfinite(v):
                raise LccError(LccFailure.MSR, f"non-finite height for {k}: {v}")
        return heights
    except LccError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise LccError(LccFailure.MSR, f"measure probe failed: {exc}") from exc


# --------------------------------------------------------------------------
# Plan construction
# --------------------------------------------------------------------------


def build_plan(
    manifest: DocumentManifest,
    font_manifest: fa.FontManifest,
    image_paths: Dict[str, Path],
    *,
    ir_bytes: Optional[bytes] = None,
    page_setup: Optional[PageSetup] = None,
    page_budget: Optional[int] = None,
    column_width_pt: Optional[float] = None,
) -> LayoutPlan:
    """Compose the layout plan from IR + FA manifest + image bytes.

    Fail-closed on: unknown role (CLS), family resolution (FNT),
    unreadable image (IMG), infeasible box (CST), measure probe (MSR).
    """
    page = page_setup or PageSetup()
    entries = list(font_manifest.fonts)
    primary = primary_family(font_manifest)

    blocks = list(manifest.blocks)
    if not blocks:
        raise LccError(LccFailure.CLS, "empty manifest")

    roles: Dict[str, str] = {}
    typography: List[TypographyDecision] = []
    image_sha: Dict[str, str] = {}
    images: List[ImageDecision] = []

    from uape_layout.design_engine_geometry import resolve_page_geometry

    page_w = resolve_page_geometry(page.paper).trim_w_pt
    col_w = column_width_pt or (
        page_w - page.margin_left_pt - page.margin_right_pt
    )

    for block in blocks:
        bid = str(block.id)
        role = classify_block(block)
        roles[bid] = role
        family = resolve_family_hint(role, entries, primary)
        if not any(e.family == family for e in entries):
            raise LccError(LccFailure.FNT, f"family {family!r} not in FA manifest")

        text = _block_text(block)
        if role in ("body", "heading", "list", "callout"):
            # Font-aware size: headings scale with level, body fixed 10.5pt.
            size = 10.5
            if role == "heading":
                level = int(getattr(block, "level", 1) or 1)
                size = {1: 17.0, 2: 13.5, 3: 11.5}.get(level, 11.0)
            elif role == "callout":
                size = 9.5
            if _is_telugu(text) and family == primary:
                pass  # Telugu falls back through FA families at render time
            hint_lines = estimate_lines_hint(text, size, col_w)
            hint_h = round(hint_lines * size * 1.5, 2) if hint_lines else None
            typography.append(
                TypographyDecision(
                    block_id=bid,
                    role=role,
                    family_hint=family,
                    size_pt=size,
                    leading_mult=1.5,
                    estimated_lines_hint=hint_lines,
                    estimated_height_hint_pt=hint_h,
                    text_chars=len(text),
                )
            )
        else:
            # figure/stem/math/table: measure placeholder height via box
            typography.append(
                TypographyDecision(
                    block_id=bid,
                    role=role,
                    family_hint=family,
                    size_pt=10.5,
                    leading_mult=1.5,
                    estimated_lines_hint=None,
                    text_chars=len(text),
                )
            )

        if isinstance(block, ImageNode):
            path = image_paths.get(bid)
            if path is None or not Path(path).exists():
                raise LccError(LccFailure.IMG, f"missing image bytes for block {bid}")
            image_sha[bid] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
            analysis = analyze_image(Path(path), bid)
            native_w_px = analysis["native_px"][0]
            requested_px = block.width_pt * 96.0 / 72.0
            upscale = requested_px > native_w_px + 0.5
            box_w, box_h, nvar, nrows = solve_image_box(
                analysis, col_w, (block.width_pt, block.width_pt / analysis["aspect"])
            )
            images.append(
                ImageDecision(
                    block_id=bid,
                    native_px=analysis["native_px"],
                    aspect=analysis["aspect"],
                    focal_norm=analysis["focal_norm"],
                    quiet_zone_px=analysis["quiet_zone_px"],
                    palette_hex=analysis["palette_hex"],
                    text_color=analysis["text_color"],
                    contrast_ratio=analysis["contrast_ratio"],
                    requested_pt=(round(block.width_pt, 2), round(block.width_pt / analysis["aspect"], 2)),
                    crop_policy="cover-focal" if analysis["focal_norm"] != (0.5, 0.5) else "fit-width",
                    upscale_required=upscale,
                    saliency_peak_ratio=analysis["saliency_peak_ratio"],
                    box_width_pt=box_w,
                    box_height_pt=box_h,
                )
            )

    placements, nvar_p, nrows_p = solve_placements(blocks, roles)
    ir_bytes = ir_bytes if ir_bytes is not None else manifest.model_dump_json().encode("utf-8")
    ir_sha = hashlib.sha256(ir_bytes).hexdigest()
    manifest_sha = hashlib.sha256(fa.MANIFEST_PATH.read_bytes()).hexdigest()

    n_img_vars = 2 * len(images)
    return LayoutPlan(
        page_setup=page,
        typography=typography,
        images=images,
        placements=placements,
        pagination=PaginationDecision(
            block_order=[p.block_id for p in placements],
            page_budget=page_budget,
        ),
        provenance=Provenance(
            engine_version=ENGINE_VERSION,
            lcc_version=LCC_VERSION,
            manifest_sha256=manifest_sha,
            ir_sha256=ir_sha,
            image_sha256=image_sha,
        ),
        constraints=ConstraintReport(
            hard_ok=True,
            n_variables=nvar_p + n_img_vars,
            n_constraint_rows=nrows_p + sum(
                7 for _ in images
            ),
        ),
    )


# --------------------------------------------------------------------------
# Verification: what landed where (contract §8/§9)
# --------------------------------------------------------------------------


def _iou(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    iw, ih = max(0.0, ix1 - ix0), max(0.0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def verify_positions(pdf_bytes: bytes, plan: LayoutPlan) -> List[Dict[str, str]]:
    """Positions channel (authoritative for geometry, points; R-LCC-9.1).

    Checks: margin overflow (OVF), block overlap (OVL), page budget (BGT),
    rendered font inventory vs FA manifest (FNT).
    """
    import fitz  # pymupdf

    issues: List[Dict[str, str]] = []
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise LccError(LccFailure.MSR, f"unreadable render: {exc}") from exc

    ps = plan.page_setup
    page0 = doc[0]
    pr = page0.rect
    left, top = ps.margin_left_pt, ps.margin_top_pt
    right, bottom = pr.width - ps.margin_right_pt, pr.height - ps.margin_bottom_pt

    if plan.pagination.page_budget is not None and doc.page_count > plan.pagination.page_budget:
        issues.append(
            {
                "code": LccFailure.BGT.value,
                "detail": f"{doc.page_count} pages > budget {plan.pagination.page_budget}",
            }
        )

    # Font inventory vs FA manifest (FNT).
    fam_manifest, _ = fa.load_manifest()
    fam_norm = (
        {"".join(ch for ch in e.family.lower() if ch.isalnum()) for e in fam_manifest.fonts}
        if fam_manifest
        else set()
    )
    for page in doc:
        for f in page.get_fonts():
            fname = "".join(ch for ch in (f[3] or "").lower() if ch.isalnum())
            if not fname:
                continue
            if not any(fam and fam in fname for fam in fam_norm):
                issues.append(
                    {"code": LccFailure.FNT.value, "detail": f"font not in FA inventory: {f[3]}"}
                )

    # Margin overflow (OVF) + word overlap (OVL) — word boxes are the ink
    # truth: line-boxes of headings can legitimately overhang the margin
    # by leading while the ink stays inside (R-LCC-8.1/8.2).
    for pno, page in enumerate(doc):
        words = page.get_text("words")
        boxes: List[Tuple[float, float, float, float]] = []
        for w in words:
            x0, y0, x1, y1 = (float(w[0]), float(w[1]), float(w[2]), float(w[3]))
            boxes.append((x0, y0, x1, y1))
            if (
                x0 < left - OVERLAP_TOL_PT
                or y0 < top - OVERLAP_TOL_PT
                or x1 > right + OVERLAP_TOL_PT
                or y1 > bottom + OVERLAP_TOL_PT
            ):
                issues.append(
                    {
                        "code": LccFailure.OVF.value,
                        "detail": (
                            f"page {pno + 1} word bbox "
                            f"({x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}) outside margins "
                            f"({left:.1f},{top:.1f},{right:.1f},{bottom:.1f})"
                        ),
                    }
                )
        # Pairwise overlap with a cheap bbox-intersection prefilter.
        n = len(boxes)
        for i in range(n):
            xi0, yi0, xi1, yi1 = boxes[i]
            for j in range(i + 1, n):
                xj0, yj0, xj1, yj1 = boxes[j]
                if xj0 >= xi1 or xj1 <= xi0 or yj0 >= yi1 or yj1 <= yi0:
                    continue
                v = _iou(boxes[i], boxes[j])
                if v > OVERLAP_IOU:
                    issues.append(
                        {
                            "code": LccFailure.OVL.value,
                            "detail": f"page {pno + 1} word IoU {v:.2f} > {OVERLAP_IOU}",
                        }
                    )
                    break
            if issues and issues[-1]["code"] == LccFailure.OVL.value and str(pno + 1) in issues[-1]["detail"]:
                break  # one OVL report per page is enough
    doc.close()
    return issues


def verify_structure(
    source: bytes,
    plan: LayoutPlan,
    *,
    package_path: Optional[Path] = None,
    root: str = ".",
) -> List[Dict[str, str]]:
    """Structure channel (authoritative for intent; R-LCC-9.2/9.3).

    Figure alt text (ACC) and heading/figure counts via ``typst.query``.
    """
    issues: List[Dict[str, str]] = []
    try:
        figs = json.loads(
            typst.query(
                source,
                "figure",
                root=root,
                font_paths=[str(fa.FONTS_DIR)],
                ignore_system_fonts=True,
                package_path=str(package_path) if package_path else None,
            )
        )
    except Exception as exc:  # noqa: BLE001
        raise LccError(LccFailure.MSR, f"structure query failed: {exc}") from exc

    n_images = sum(1 for i in plan.images)
    for fig in figs:
        # Alt text lives on the image function (body.alt); figure-level
        # alt is a separate (usually null) field.
        body = fig.get("body") or {}
        alt = fig.get("alt") or body.get("alt") or ""
        kind = fig.get("kind", "")
        if kind == "image" and not str(alt).strip():
            issues.append({"code": LccFailure.ACC.value, "detail": "figure image missing alt text"})
    if n_images and not figs:
        issues.append(
            {"code": LccFailure.MSR.value, "detail": "plan has images but source has no figures"}
        )
    return issues


def _reconcile_counts(structure_n: int, positions_n: int) -> List[Dict[str, str]]:
    """Shared-fact equality (contract §9.4). Disagreement = LCC-REC-001 —
    a structured defect carrying BOTH values, never a silent pass."""
    if structure_n != positions_n:
        return [
            {
                "code": LccFailure.REC.value,
                "detail": (
                    "channel disagreement: structure(typst.query image "
                    f"elements)={structure_n}, positions(pymupdf raster "
                    f"images)={positions_n}"
                ),
            }
        ]
    return []


def reconcile_channels(
    pdf_bytes: bytes,
    source: bytes,
    *,
    root: str = ".",
    package_path: Optional[Path] = None,
) -> List[Dict[str, str]]:
    """Cross-channel reconciliation (R-LCC-9.4).

    Structure channel: distinct ``image`` element sources via
    ``typst.query`` (declared intent). Positions channel: distinct raster
    images landed in the PDF (pymupdf, geometry truth). Both MUST agree;
    either channel failing to extract raises LCC-MSR-001 (a channel that
    cannot report cannot silently pass).
    """
    try:
        figs = json.loads(
            typst.query(
                source,
                "image",
                root=root,
                font_paths=[str(fa.FONTS_DIR)],
                ignore_system_fonts=True,
                package_path=str(package_path) if package_path else None,
            )
        )
    except Exception as exc:  # noqa: BLE001
        raise LccError(LccFailure.MSR, f"reconciliation structure probe failed: {exc}") from exc
    structure_sources = {str(f.get("source", f)) for f in figs}

    import fitz  # pymupdf

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise LccError(LccFailure.MSR, f"reconciliation positions probe failed: {exc}") from exc
    try:
        landed_xrefs = set()
        for page in doc:
            for img in page.get_images():
                landed_xrefs.add(img[0])
    finally:
        doc.close()

    return _reconcile_counts(len(structure_sources), len(landed_xrefs))


def verify_render(
    pdf_bytes: bytes, source: bytes, plan: LayoutPlan, *, package_path: Optional[Path] = None
) -> List[Dict[str, str]]:
    """Full verification: both channels AND their reconciliation
    (contract §8/§9). Non-empty result = fail closed — no blind one-shot
    delivery, no silent channel disagreement."""
    issues = verify_positions(pdf_bytes, plan)
    issues.extend(verify_structure(source, plan, package_path=package_path))
    issues.extend(reconcile_channels(pdf_bytes, source, package_path=package_path))
    return issues


# --------------------------------------------------------------------------
# Opt-in entry point (contract §3.6 / R-LCC-3.5)
# --------------------------------------------------------------------------


def plan_to_layout_state(plan: LayoutPlan) -> Dict[str, Any]:
    """Apply a plan through the existing ``layout_state`` channel.

    Opt-in: pass the result to ``renderer.render(layout_state=...)``.
    The state carries:
      * ``lcc_plan``  — the full plan (provenance/consumption marker);
      * ``overrides`` — per-block ``width_scale``/``leading_mult``/
        ``gap_after_pt`` (already honoured by ``master.typ:126/168/209``);
      * ``block_order`` — pagination order (``master.typ:242``).
    Absent opt-in (layout_state None/empty) leaves the default path
    byte-identical (R-LCC-3.5).
    """
    overrides: Dict[str, Dict[str, float]] = {}
    typo = {t.block_id: t for t in plan.typography}
    for p in plan.placements:
        entry: Dict[str, float] = {"width_scale": p.width_scale}
        t = typo.get(p.block_id)
        if t is not None:
            entry["leading_mult"] = t.leading_mult
        entry["gap_after_pt"] = p.gap_after_pt
        overrides[p.block_id] = entry
    return {
        "lcc_plan": plan.model_dump(mode="json"),
        "overrides": overrides,
        "block_order": list(plan.pagination.block_order),
    }


# ---------------------------------------------------------------------------
# Layout energy / objective function (contract §14, amendment A2)
# ---------------------------------------------------------------------------

#: Coordinate-alignment tolerance in points (contract §14.1).
ALIGN_TOL_PT = 0.5

#: Recorded (never learned) term weights for the total energy.
ENERGY_WEIGHTS: Dict[str, float] = {
    "alignment": 0.35,
    "overlap": 0.30,
    "spacing": 0.20,
    "balance": 0.15,
}


@dataclass(frozen=True)
class BlockBox:
    """Axis-aligned block box in points (caller-supplied coordinates)."""

    block_id: str
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class LayoutEnergy:
    """Deterministic structural score (lower is better; contract §14.1)."""

    alignment_energy: float
    overlap_ratio: float
    spacing_energy: float
    balance_energy: float
    total: float
    box_count: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _energy_boxes(
    boxes: Sequence[BlockBox],
    page_width_pt: float,
    page_height_pt: float,
) -> List[BlockBox]:
    """Validate inputs fail-closed (contract §14.2, `LCC-ENG-001`)."""
    if not boxes:
        raise LccError(LccFailure.ENG, "layout energy: no boxes supplied")
    for name, value in (("page_width_pt", page_width_pt),
                        ("page_height_pt", page_height_pt)):
        if not math.isfinite(value) or value <= 0:
            raise LccError(
                LccFailure.ENG, f"layout energy: {name} must be finite and > 0"
            )
    checked: List[BlockBox] = []
    for box in boxes:
        coords = (box.x, box.y, box.width, box.height)
        if not all(math.isfinite(c) for c in coords):
            raise LccError(
                LccFailure.ENG,
                f"layout energy: non-finite box {box.block_id!r}",
            )
        if box.width <= 0 or box.height <= 0:
            raise LccError(
                LccFailure.ENG,
                f"layout energy: non-positive box size {box.block_id!r}",
            )
        checked.append(box)
    return checked


def _pair_alignment(a: BlockBox, b: BlockBox) -> bool:
    """True when the pair shares any O'Donovan coordinate (contract §14.1)."""
    ax = (a.x, a.x + a.width / 2.0, a.x + a.width)
    bx = (b.x, b.x + b.width / 2.0, b.x + b.width)
    ay = (a.y, a.y + a.height / 2.0, a.y + a.height)
    by = (b.y, b.y + b.height / 2.0, b.y + b.height)
    if any(abs(u - v) <= ALIGN_TOL_PT for u in ax for v in bx):
        return True
    return any(abs(u - v) <= ALIGN_TOL_PT for u in ay for v in by)


def layout_energy(
    boxes: Sequence[BlockBox],
    *,
    page_width_pt: float,
    page_height_pt: float,
) -> LayoutEnergy:
    """Score block boxes on alignment / overlap / spacing / balance.

    Deterministic, computed on demand, never stored in plan bytes
    (contract §14.1/R-LCC-14.4). Lower `total` is better.
    """
    boxes = _energy_boxes(boxes, page_width_pt, page_height_pt)
    n = len(boxes)

    # Alignment: fraction of pairs sharing none of the six coordinates.
    if n < 2:
        alignment = 0.0
    else:
        aligned = 0
        pairs = 0
        for i in range(n):
            for j in range(i + 1, n):
                pairs += 1
                if _pair_alignment(boxes[i], boxes[j]):
                    aligned += 1
        alignment = 1.0 - (aligned / pairs)

    # Overlap: pairwise intersection area / total box area (CAL-RAG).
    total_area = sum(b.width * b.height for b in boxes)
    overlap_area = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = boxes[i], boxes[j]
            ix = min(a.x + a.width, b.x + b.width) - max(a.x, b.x)
            iy = min(a.y + a.height, b.y + b.height) - max(a.y, b.y)
            if ix > 0 and iy > 0:
                overlap_area += ix * iy
    overlap = overlap_area / total_area

    # Spacing: variance of consecutive vertical gaps / page height^2.
    if n < 2:
        spacing = 0.0
    else:
        ordered = sorted(boxes, key=lambda b: (b.y, b.x, b.block_id))
        gaps = [
            ordered[i + 1].y - (ordered[i].y + ordered[i].height)
            for i in range(n - 1)
        ]
        mean = sum(gaps) / len(gaps)
        var = sum((g - mean) ** 2 for g in gaps) / len(gaps)
        spacing = min(1.0, max(0.0, var / (page_height_pt ** 2)))

    # Balance: area-weighted centre-of-mass x deviation from page centre.
    com_x = sum(
        (b.x + b.width / 2.0) * (b.width * b.height) for b in boxes
    ) / total_area
    balance = min(1.0, max(0.0, abs(com_x - page_width_pt / 2.0)
                           / (page_width_pt / 2.0)))

    terms = {
        "alignment": round(alignment, 6),
        "overlap": round(overlap, 6),
        "spacing": round(spacing, 6),
        "balance": round(balance, 6),
    }
    total = round(
        ENERGY_WEIGHTS["alignment"] * terms["alignment"]
        + ENERGY_WEIGHTS["overlap"] * terms["overlap"]
        + ENERGY_WEIGHTS["spacing"] * terms["spacing"]
        + ENERGY_WEIGHTS["balance"] * terms["balance"],
        6,
    )
    return LayoutEnergy(
        alignment_energy=terms["alignment"],
        overlap_ratio=terms["overlap"],
        spacing_energy=terms["spacing"],
        balance_energy=terms["balance"],
        total=total,
        box_count=n,
    )


def rank_layout_candidates(
    candidates: Dict[str, Sequence[BlockBox]],
    *,
    page_width_pt: float,
    page_height_pt: float,
) -> List[str]:
    """Order candidate ids best-first: (round(total, 9), id) — R-LCC-14.3."""
    if not candidates:
        raise LccError(LccFailure.ENG, "layout energy: no candidates supplied")
    scored: List[Tuple[float, str]] = []
    for candidate_id in sorted(candidates):
        energy = layout_energy(
            candidates[candidate_id],
            page_width_pt=page_width_pt,
            page_height_pt=page_height_pt,
        )
        scored.append((round(energy.total, 9), candidate_id))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [candidate_id for _, candidate_id in scored]


# --------------------------------------------------------------------------
# Baseline provenance gate (contract §8.1b / R-LCC-11.3)
# --------------------------------------------------------------------------

BASELINE_DIR = Path(__file__).resolve().parents[2] / "tests" / "baselines"
BASELINE_MANIFEST = BASELINE_DIR / "lcc_probe_v1.json"
CALIBRATION_DIR = BASELINE_DIR / "lcc_calibration"
CALIBRATION_MANIFEST = CALIBRATION_DIR / "calibration.json"

#: Constants that MUST match both the baseline manifest and calibration
#: manifest (anti-drift: change here requires an explicit manifest update
#: carrying a reason).
_CALIBRATION_CONSTANTS: Dict[str, Any] = {
    "SALIENCY_ACTIVE_PEAK": SALIENCY_ACTIVE_PEAK,
    "SALIENCY_UNIFORM_PEAK": SALIENCY_UNIFORM_PEAK,
    "QUIET_BAND_FRACTION": QUIET_BAND_FRACTION,
    "KMEANS_SEED": KMEANS_SEED,
    "KMEANS_K": KMEANS_K,
    "WCAG_AA_BODY": WCAG_AA_BODY,
    "OVERLAP_IOU": OVERLAP_IOU,
    "OVERLAP_TOL_PT": OVERLAP_TOL_PT,
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_baseline_manifest(manifest_path: Path = BASELINE_MANIFEST) -> List[str]:
    """Recompute provenance; return error strings (empty = pass).

    Fails closed on: missing manifest, empty ``reason``, probe-source or
    baseline-image hash drift, calibration-constant drift, engine/LCC
    version drift (R-LCC-11.3). A silent baseline regeneration is
    impossible: the image hash is pinned and updates require a reason.
    """
    errors: List[str] = []
    if not manifest_path.exists():
        return [f"LCC-SCH-001: baseline manifest missing: {manifest_path}"]
    try:
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"LCC-SCH-001: baseline manifest unreadable: {exc}"]

    if not str(m.get("reason", "")).strip():
        errors.append("LCC-SCH-001: baseline manifest requires a non-empty 'reason'")

    probe = manifest_path.parent / m.get("probe_source", {}).get("path", "")
    if not probe.exists():
        errors.append(f"LCC-SCH-001: probe source missing: {probe}")
    elif _sha256(probe) != m.get("probe_source", {}).get("sha256"):
        errors.append(
            "LCC-SCH-001: probe source hash drift — update the manifest with a "
            "reason or revert the probe (silent baseline change)"
        )

    img = manifest_path.parent / m.get("baseline_image", {}).get("path", "")
    if not img.exists():
        errors.append(f"LCC-SCH-001: baseline image missing: {img}")
    elif _sha256(img) != m.get("baseline_image", {}).get("sha256"):
        errors.append(
            "LCC-SCH-001: baseline image hash drift — regeneration requires a "
            "manifest update with a reason"
        )

    for k, v in _CALIBRATION_CONSTANTS.items():
        if m.get("calibration", {}).get(k) != v:
            errors.append(
                f"LCC-SCH-001: calibration constant drift: manifest {k}="
                f"{m.get('calibration', {}).get(k)!r} vs module {v!r}"
            )

    if m.get("engine_version") != ENGINE_VERSION or m.get("lcc_version") != LCC_VERSION:
        errors.append("LCC-SCH-001: engine/LCC version drift in baseline manifest")

    cal = manifest_path.parent / "lcc_calibration" / "calibration.json"
    if cal.exists():
        try:
            cm = json.loads(cal.read_text(encoding="utf-8"))
            for k, v in _CALIBRATION_CONSTANTS.items():
                if cm.get("calibration_constants", {}).get(k) != v:
                    errors.append(
                        f"LCC-SCH-001: calibration manifest constant drift: {k}"
                    )
            if not str(cm.get("reason", "")).strip():
                errors.append("LCC-SCH-001: calibration manifest requires 'reason'")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"LCC-SCH-001: calibration manifest unreadable: {exc}")
    else:
        errors.append(f"LCC-SCH-001: calibration manifest missing: {cal}")

    return errors


# --------------------------------------------------------------------------
# Determinism helpers (contract §10)
# --------------------------------------------------------------------------


def render_probe_deterministic(source: bytes, *, font_paths: Optional[List[str]] = None) -> bytes:
    """Two EPOCH_ZERO renders MUST be byte-identical (R-LCC-10.3)."""
    kw: Dict[str, Any] = {
        "format": "pdf",
        "font_paths": font_paths or [str(fa.FONTS_DIR)],
        "ignore_system_fonts": True,
        "timestamp": EPOCH_ZERO,
    }
    a = typst.compile(source, **kw)
    b = typst.compile(source, **kw)
    if a != b:
        raise LccError(LccFailure.DET, "two identical renders differ")
    return a


# --------------------------------------------------------------------------
# CLI: plan / check (contract §12)
# --------------------------------------------------------------------------


def cmd_check(argv: Optional[Sequence[str]] = None) -> int:
    """Gate: schema drift, failure-code set vs contract §10, model sanity.

    LCC-SCH-001 on drift; exits 1 on any failure (fail closed).
    """
    errors: List[str] = []

    # 1. Schema drift (R-LCC-3.1).
    generated = dump_schema()
    if not SCHEMA_PATH.exists():
        errors.append(f"LCC-SCH-001: schema file missing: {SCHEMA_PATH}")
    else:
        on_disk = SCHEMA_PATH.read_text(encoding="utf-8")
        if on_disk != generated:
            errors.append(
                "LCC-SCH-001: schema drift between pydantic model and "
                "contracts/layout-composition-1.0.0.schema.json"
            )

    # 2. Failure codes vs contract (R-LCC-12.1).
    contract = CONTRACT_PATH.read_text(encoding="utf-8") if CONTRACT_PATH.exists() else ""
    for code in sorted(FAILURE_CODES):
        if code not in contract:
            errors.append(f"LCC-SCH-001: code {code} missing from contract §10")
    import re

    named = set(re.findall(r"LCC-[A-Z]{3}-\d{3}", contract))
    extra = named - set(FAILURE_CODES)
    if extra:
        errors.append(f"LCC-SCH-001: contract names undefined codes: {sorted(extra)}")

    # 3. Version consistency (contract §13).
    if LCC_VERSION not in contract:
        errors.append(f"LCC-SCH-001: contract missing version {LCC_VERSION}")

    # 4. Baseline provenance (R-LCC-11.3) — silent regeneration fails here.
    errors.extend(verify_baseline_manifest())

    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    print(f"LCC check PASS (schema fresh, {len(FAILURE_CODES)} codes, version {LCC_VERSION})")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="layout_composition",
        description="LCC-1.0.0 layout composition engine (ADR-0005 Option B)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="schema/code/version gate (LCC-SCH-001)")
    p = sub.add_parser("schema", help="print the JSON Schema (2020-12)")
    p.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.cmd == "check":
        return cmd_check()
    text = dump_schema()
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
