"""Post-render PDF line-spacing audit using PyMuPDF ``rawdict`` and ``get_pixmap``.

Deterministically measures baseline-step consistency from ``rawdict``
``origin[1]`` grouped by ``(page, block_no)`` and detects inter-line ink
overlap or tight vertical gaps from grayscale ``get_pixmap(dpi=250)``
horizontal ink-band projections.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pymupdf
from pydantic import BaseModel, ConfigDict

DEFAULT_AUDIT_DPI = 250
INK_GRAY_THRESHOLD = 235
MIN_CLEAR_GAP_PX = 2.0
FONT_SIZE_TOLERANCE_PT = 1.0
MIN_X_OVERLAP_RATIO = 0.5


class LineSpacingAudit(BaseModel):
    """Deterministic post-render line-spacing and ink-clearance metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    baseline_variance_pt: float
    mean_baseline_step_pt: float
    ink_overlap_count: int
    min_ink_gap_px: float
    tight_pairs: int
    lines_audited: int = 0
    total_text_lines: int = 0
    coverage_ratio: float = 0.0


@dataclass(frozen=True)
class _LineRecord:
    x0: float
    y0: float
    x1: float
    y1: float
    baseline_y: float
    size_pt: float


def _is_horizontal_ltr(line_dir: object) -> bool:
    if not isinstance(line_dir, (list, tuple)) or len(line_dir) != 2:
        return False
    dx, dy = float(line_dir[0]), float(line_dir[1])
    return abs(dx - 1.0) < 1e-3 and abs(dy) < 1e-3


def _extract_line_record(line: dict) -> Optional[_LineRecord]:
    if not _is_horizontal_ltr(line.get("dir")):
        return None
    bbox = line.get("bbox")
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    spans = line.get("spans") or []
    if not spans:
        return None

    size_buckets: Dict[float, List[Tuple[float, int]]] = defaultdict(list)
    for span in spans:
        origin = span.get("origin")
        size = span.get("size")
        if not isinstance(origin, (list, tuple)) or len(origin) != 2 or size is None:
            continue
        chars = span.get("chars") or []
        non_ws = sum(1 for ch in chars if str(ch.get("c", "")).strip())
        weight = non_ws if non_ws > 0 else max(1, len(chars))
        bucket_key = round(float(size), 1)
        size_buckets[bucket_key].append((float(origin[1]), weight))

    if not size_buckets:
        return None

    dominant_size = max(
        size_buckets.keys(),
        key=lambda k: (sum(w for _, w in size_buckets[k]), k),
    )
    baselines = sorted(y for y, _ in size_buckets[dominant_size])
    mid = len(baselines) // 2
    baseline_y = (
        baselines[mid]
        if len(baselines) % 2 == 1
        else 0.5 * (baselines[mid - 1] + baselines[mid])
    )

    return _LineRecord(
        x0=float(bbox[0]),
        y0=float(bbox[1]),
        x1=float(bbox[2]),
        y1=float(bbox[3]),
        baseline_y=float(baseline_y),
        size_pt=float(dominant_size),
    )


def _x_overlap_ratio(a: _LineRecord, b: _LineRecord) -> float:
    min_w = min(a.x1 - a.x0, b.x1 - b.x0)
    if min_w <= 0.0:
        return 0.0
    overlap = max(0.0, min(a.x1, b.x1) - max(a.x0, b.x0))
    return overlap / min_w


def _max_clear_gap_px(ink_rows: np.ndarray) -> float:
    if ink_rows.size == 0:
        return 0.0
    best = 0
    cur = 0
    for has_ink in ink_rows:
        if not has_ink:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0
    return float(best)


def _coalesce_visual_lines(records: List[_LineRecord]) -> List[_LineRecord]:
    """Merge justified line fragments sharing the same baseline into one visual line."""
    if not records:
        return []
    ordered = sorted(records, key=lambda r: (r.baseline_y, r.x0))
    merged: List[_LineRecord] = [ordered[0]]
    for rec in ordered[1:]:
        last = merged[-1]
        max_size = max(last.size_pt, rec.size_pt)
        if (
            abs(rec.baseline_y - last.baseline_y) <= 0.5
            and abs(rec.size_pt - last.size_pt) <= FONT_SIZE_TOLERANCE_PT
            and (rec.x0 - last.x1) <= 2.5 * max_size
        ):
            merged[-1] = _LineRecord(
                x0=min(last.x0, rec.x0),
                y0=min(last.y0, rec.y0),
                x1=max(last.x1, rec.x1),
                y1=max(last.y1, rec.y1),
                baseline_y=0.5 * (last.baseline_y + rec.baseline_y),
                size_pt=max_size,
            )
        else:
            merged.append(rec)
    return merged


def _mask_rect_px(img: np.ndarray, rect: pymupdf.Rect, scale: float) -> None:
    h, w = img.shape
    px0 = max(0, int(np.floor(rect.x0 * scale)) - 1)
    py0 = max(0, int(np.floor(rect.y0 * scale)) - 1)
    px1 = min(w, int(np.ceil(rect.x1 * scale)) + 1)
    py1 = min(h, int(np.ceil(rect.y1 * scale)) + 1)
    if px1 > px0 and py1 > py0:
        img[py0:py1, px0:px1] = 255


def _mask_vector_rules(page: pymupdf.Page, img: np.ndarray, scale: float) -> None:
    """Mask thin vector border/rule strokes so table rules are not counted as glyph ink."""
    for drawing in page.get_drawings():
        stroke_w = float(drawing.get("width") or 1.0)
        pad = max(1.5, stroke_w * 0.75)
        draw_type = drawing.get("type", "")
        d_rect = drawing.get("rect")
        if isinstance(d_rect, pymupdf.Rect) and (d_rect.width <= 3.0 or d_rect.height <= 3.0):
            padded = pymupdf.Rect(
                d_rect.x0 - pad, d_rect.y0 - pad, d_rect.x1 + pad, d_rect.y1 + pad
            )
            _mask_rect_px(img, padded, scale)
            continue
        for item in drawing.get("items") or ():
            if not item:
                continue
            kind = item[0]
            if kind == "l" and len(item) >= 3:
                p1, p2 = item[1], item[2]
                r = pymupdf.Rect(
                    min(p1.x, p2.x) - pad,
                    min(p1.y, p2.y) - pad,
                    max(p1.x, p2.x) + pad,
                    max(p1.y, p2.y) + pad,
                )
                if r.width <= 3.0 + 2 * pad or r.height <= 3.0 + 2 * pad:
                    _mask_rect_px(img, r, scale)
            elif kind == "re" and len(item) >= 2:
                r = item[1]
                if not isinstance(r, pymupdf.Rect):
                    continue
                if r.width <= 3.0 or r.height <= 3.0:
                    padded = pymupdf.Rect(
                        r.x0 - pad, r.y0 - pad, r.x1 + pad, r.y1 + pad
                    )
                    _mask_rect_px(img, padded, scale)
                elif draw_type in ("s", "fs"):
                    # Mask the four thin stroked edges of a table/callout box.
                    _mask_rect_px(img, pymupdf.Rect(r.x0 - pad, r.y0 - pad, r.x1 + pad, r.y0 + pad), scale)
                    _mask_rect_px(img, pymupdf.Rect(r.x0 - pad, r.y1 - pad, r.x1 + pad, r.y1 + pad), scale)
                    _mask_rect_px(img, pymupdf.Rect(r.x0 - pad, r.y0 - pad, r.x0 + pad, r.y1 + pad), scale)
                    _mask_rect_px(img, pymupdf.Rect(r.x1 - pad, r.y0 - pad, r.x1 + pad, r.y1 + pad), scale)


def _pair_overlaps_table(
    prev: _LineRecord,
    curr: _LineRecord,
    table_bboxes: Sequence[Tuple[float, float, float, float]],
) -> bool:
    px0 = min(prev.x0, curr.x0)
    px1 = max(prev.x1, curr.x1)
    py0 = prev.y0
    py1 = curr.y1
    for tx0, ty0, tx1, ty1 in table_bboxes:
        if px1 > tx0 and px0 < tx1 and py1 > ty0 and py0 < ty1:
            return True
    return False


def _extract_horizontal_rules(page: Any) -> List[Tuple[float, float, float]]:
    """Return ``(y, x0, x1)`` for horizontal vector rules/borders on ``page``."""
    rules: List[Tuple[float, float, float]] = []
    for drawing in page.get_drawings():
        d_rect = drawing.get("rect")
        if d_rect is not None:
            rx0, ry0, rx1, ry1 = float(d_rect.x0), float(d_rect.y0), float(d_rect.x1), float(d_rect.y1)
            if (ry1 - ry0) <= 3.0 and (rx1 - rx0) >= 10.0:
                rules.append((0.5 * (ry0 + ry1), rx0, rx1))
        for item in drawing.get("items", ()):
            if not item:
                continue
            op = item[0]
            if op == "l" and len(item) >= 3:
                p1, p2 = item[1], item[2]
                if abs(float(p1.y) - float(p2.y)) <= 1.5 and abs(float(p2.x) - float(p1.x)) >= 10.0:
                    rules.append((0.5 * (float(p1.y) + float(p2.y)), min(float(p1.x), float(p2.x)), max(float(p1.x), float(p2.x))))
            elif op == "re" and len(item) >= 2:
                r = item[1]
                rx0, ry0, rx1, ry1 = float(r.x0), float(r.y0), float(r.x1), float(r.y1)
                if (rx1 - rx0) >= 10.0:
                    rules.append((ry0, rx0, rx1))
                    rules.append((ry1, rx0, rx1))
    return rules


def _has_rule_between(
    prev: _LineRecord,
    curr: _LineRecord,
    rules: Sequence[Tuple[float, float, float]],
) -> bool:
    lx0 = min(prev.x0, curr.x0)
    lx1 = max(prev.x1, curr.x1)
    for ry, rx0, rx1 in rules:
        if prev.baseline_y < ry < curr.baseline_y and min(lx1, rx1) > max(lx0, rx0):
            return True
    return False


def audit_rendered_line_spacing(
    pdf_bytes: bytes,
    *,
    expected_step_pt: Optional[float] = None,
    expected_size_pt: Optional[float] = None,
    dpi: int = DEFAULT_AUDIT_DPI,
    include_pixmap: bool = True,
) -> LineSpacingAudit:
    """Audit baseline-step variance and (optionally) horizontal ink-band clearance."""
    if dpi <= 0:
        raise ValueError(f"dpi must be positive, got {dpi}")

    scale = dpi / 72.0
    step_candidates: List[Tuple[float, float, bool]] = []
    pair_measurements: List[Tuple[float, float, Optional[float], bool, bool]] = []
    gaps_px: List[float] = []
    ink_overlap_count = 0
    total_text_lines = 0
    audited_line_keys: set[Tuple[int, float, float]] = set()

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        for page_idx, page in enumerate(doc):
            raw = page.get_text("rawdict")
            h_rules = _extract_horizontal_rules(page)
            page_lines: List[Tuple[int, _LineRecord]] = []
            for block in raw.get("blocks", []):
                if block.get("type") != 0:
                    continue
                block_no = int(block.get("number", -1))
                block_records: List[_LineRecord] = []
                for line in block.get("lines", []):
                    rec = _extract_line_record(line)
                    if rec is not None:
                        block_records.append(rec)
                for vis_line in _coalesce_visual_lines(block_records):
                    page_lines.append((block_no, vis_line))

            total_text_lines += len(page_lines)
            if len(page_lines) < 2:
                continue

            page_lines.sort(key=lambda item: (item[1].baseline_y, item[1].x0))
            page_pairs: List[Tuple[int, int, _LineRecord, _LineRecord, bool]] = []
            for idx in range(1, len(page_lines)):
                curr_block, curr = page_lines[idx]
                for prev_idx in range(idx - 1, -1, -1):
                    prev_block, prev = page_lines[prev_idx]
                    step = curr.baseline_y - prev.baseline_y
                    max_size = max(prev.size_pt, curr.size_pt)
                    if step < 0.8 * max_size:
                        continue
                    if abs(curr.size_pt - prev.size_pt) > FONT_SIZE_TOLERANCE_PT:
                        continue
                    if _x_overlap_ratio(prev, curr) <= MIN_X_OVERLAP_RATIO:
                        continue
                    max_column_step = (
                        max(3.1 * max_size, 1.15 * expected_step_pt)
                        if expected_step_pt is not None
                        else 3.1 * max_size
                    )
                    if step > max_column_step:
                        continue
                    crosses_rule = _has_rule_between(prev, curr, h_rules)
                    page_pairs.append((prev_block, curr_block, prev, curr, crosses_rule))
                    audited_line_keys.add((page_idx, round(prev.baseline_y, 2), round(prev.x0, 2)))
                    audited_line_keys.add((page_idx, round(curr.baseline_y, 2), round(curr.x0, 2)))
                    break

            if not page_pairs:
                continue

            img = None
            pix_width = 0
            pix_height = 0
            if include_pixmap:
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
                pix_width = pix.width
                pix_height = pix.height
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix_height, pix_width).copy()
                _mask_vector_rules(page, img, scale)

            for prev_block, curr_block, prev, curr, crosses_rule in page_pairs:
                step = curr.baseline_y - prev.baseline_y
                max_size = max(prev.size_pt, curr.size_pt)
                is_intra_block = prev_block == curr_block
                if not crosses_rule:
                    step_candidates.append((step, max_size, is_intra_block))

                gap_px: Optional[float] = None
                is_overlap = False
                if img is not None:
                    px0 = max(0, int(np.floor(min(prev.x0, curr.x0) * scale)))
                    px1 = min(pix_width, int(np.ceil(max(prev.x1, curr.x1) * scale)))
                    py0 = max(0, int(np.floor(prev.baseline_y * scale)))
                    py1 = min(pix_height, int(np.ceil(curr.baseline_y * scale)))

                    if px1 > px0 and py1 > py0:
                        strip = img[py0:py1, px0:px1]
                        ink_rows = np.any(strip < INK_GRAY_THRESHOLD, axis=1)
                        gap_px = _max_clear_gap_px(ink_rows)
                        gaps_px.append(gap_px)
                        is_overlap = gap_px <= 0.0
                        if is_overlap:
                            ink_overlap_count += 1

                pair_measurements.append((step, max_size, gap_px, is_overlap, crosses_rule))
    finally:
        doc.close()

    buckets: Dict[float, List[Tuple[float, bool]]] = defaultdict(list)
    for s, sz, is_intra in step_candidates:
        buckets[round(sz, 1)].append((s, is_intra))

    if expected_size_pt is not None:
        target_size: Optional[float] = float(expected_size_pt)
    elif buckets:
        target_size = max(buckets.keys(), key=lambda b: (len(buckets[b]), b))
    else:
        target_size = None

    tight_pairs = 0
    for step, max_size, gap_px, is_overlap, crosses_rule in pair_measurements:
        matches_body_size = (
            target_size is not None
            and abs(max_size - target_size) <= FONT_SIZE_TOLERANCE_PT
        )
        is_tight = (gap_px is not None and gap_px < MIN_CLEAR_GAP_PX) or (
            not crosses_rule
            and expected_step_pt is not None
            and matches_body_size
            and step < (expected_step_pt - 0.5)
        )
        if is_overlap or is_tight:
            tight_pairs += 1

    # Non-circular intra-paragraph clustering via 0.5pt histogram mode per size bucket.
    bucket_steps: Dict[float, List[float]] = {}
    for size_bucket, items in buckets.items():
        if len(items) == 1:
            bucket_steps[size_bucket] = [s for s, _ in items]
            continue
        hist: Dict[float, int] = defaultdict(int)
        for s, _ in items:
            hist[round(s * 2.0) / 2.0] += 1
        intra_mode = max(hist.keys(), key=lambda b: (hist[b], -b))
        kept = [s for s, is_intra in items if is_intra or abs(s - intra_mode) <= 1.2]
        bucket_steps[size_bucket] = kept if kept else [s for s, _ in items]

    if bucket_steps:
        matching_buckets = [
            b
            for b in bucket_steps
            if target_size is not None and abs(b - target_size) <= FONT_SIZE_TOLERANCE_PT
        ]
        if matching_buckets:
            primary_bucket = max(matching_buckets, key=lambda b: (len(bucket_steps[b]), b))
        else:
            primary_bucket = max(bucket_steps.keys(), key=lambda b: (len(bucket_steps[b]), b))

        primary_arr = np.asarray(bucket_steps[primary_bucket], dtype=np.float64)
        mean_step = round(float(np.mean(primary_arr)), 4)
        variance = round(
            max(
                float(np.var(np.asarray(steps, dtype=np.float64)))
                for steps in bucket_steps.values()
            ),
            4,
        )
    else:
        mean_step = 0.0
        variance = 0.0

    min_gap = round(float(min(gaps_px)), 4) if gaps_px else 0.0
    lines_audited = len(audited_line_keys)
    coverage_ratio = round(lines_audited / total_text_lines, 4) if total_text_lines > 0 else 0.0

    return LineSpacingAudit(
        baseline_variance_pt=variance,
        mean_baseline_step_pt=mean_step,
        ink_overlap_count=ink_overlap_count,
        min_ink_gap_px=min_gap,
        tight_pairs=tight_pairs,
        lines_audited=lines_audited,
        total_text_lines=total_text_lines,
        coverage_ratio=coverage_ratio,
    )
