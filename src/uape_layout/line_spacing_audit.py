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


def audit_rendered_line_spacing(
    pdf_bytes: bytes,
    *,
    expected_step_pt: Optional[float] = None,
    expected_size_pt: Optional[float] = None,
    dpi: int = DEFAULT_AUDIT_DPI,
) -> LineSpacingAudit:
    """Audit baseline-step variance and horizontal ink-band clearance on ``pdf_bytes``."""
    if dpi <= 0:
        raise ValueError(f"dpi must be positive, got {dpi}")

    scale = dpi / 72.0
    step_candidates: List[Tuple[float, float, bool]] = []
    pair_measurements: List[Tuple[float, float, float, bool]] = []
    gaps_px: List[float] = []
    ink_overlap_count = 0

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        for page in doc:
            raw = page.get_text("rawdict")
            table_bboxes: List[Tuple[float, float, float, float]] = []
            if hasattr(page, "find_tables"):
                finder = page.find_tables()
                table_bboxes = [
                    (float(t.bbox[0]), float(t.bbox[1]), float(t.bbox[2]), float(t.bbox[3]))
                    for t in getattr(finder, "tables", ())
                ]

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

            if len(page_lines) < 2:
                continue

            page_lines.sort(key=lambda item: (item[1].baseline_y, item[1].x0))
            page_pairs: List[Tuple[int, int, _LineRecord, _LineRecord]] = []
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
                    max_cross_block = (
                        max(3.1 * max_size, 1.15 * expected_step_pt)
                        if expected_step_pt is not None
                        else 3.1 * max_size
                    )
                    if prev_block != curr_block and step > max_cross_block:
                        continue
                    if _pair_overlaps_table(prev, curr, table_bboxes):
                        continue
                    page_pairs.append((prev_block, curr_block, prev, curr))
                    break

            if not page_pairs:
                continue

            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()
            _mask_vector_rules(page, img, scale)

            for prev_block, curr_block, prev, curr in page_pairs:
                step = curr.baseline_y - prev.baseline_y
                max_size = max(prev.size_pt, curr.size_pt)
                is_intra_block = prev_block == curr_block
                step_candidates.append((step, max_size, is_intra_block))

                px0 = max(0, int(np.floor(min(prev.x0, curr.x0) * scale)))
                px1 = min(pix.width, int(np.ceil(max(prev.x1, curr.x1) * scale)))
                py0 = max(0, int(np.floor(prev.baseline_y * scale)))
                py1 = min(pix.height, int(np.ceil(curr.baseline_y * scale)))

                if px1 <= px0 or py1 <= py0:
                    continue

                strip = img[py0:py1, px0:px1]
                ink_rows = np.any(strip < INK_GRAY_THRESHOLD, axis=1)
                gap_px = _max_clear_gap_px(ink_rows)
                gaps_px.append(gap_px)

                is_overlap = gap_px <= 0.0
                if is_overlap:
                    ink_overlap_count += 1
                pair_measurements.append((step, max_size, gap_px, is_overlap))
    finally:
        doc.close()

    buckets: Dict[float, List[Tuple[float, float, bool]]] = defaultdict(list)
    for s, sz, is_intra in step_candidates:
        buckets[round(sz, 1)].append((s, sz, is_intra))

    if expected_size_pt is not None:
        target_size: Optional[float] = float(expected_size_pt)
    elif buckets:
        target_size = max(buckets.keys(), key=lambda b: (len(buckets[b]), b))
    else:
        target_size = None

    tight_pairs = 0
    for step, max_size, gap_px, is_overlap in pair_measurements:
        matches_body_size = (
            target_size is not None
            and abs(max_size - target_size) <= FONT_SIZE_TOLERANCE_PT
        )
        is_tight = gap_px < MIN_CLEAR_GAP_PX or (
            expected_step_pt is not None
            and matches_body_size
            and step < (expected_step_pt - 0.5)
        )
        if is_overlap or is_tight:
            tight_pairs += 1

    bucket_steps: Dict[float, List[float]] = {}
    for size_bucket, items in buckets.items():
        bucket_min = min(s for s, _, _ in items)
        if (
            expected_step_pt is not None
            and target_size is not None
            and abs(size_bucket - target_size) <= FONT_SIZE_TOLERANCE_PT
        ):
            anchor_step = max(expected_step_pt, bucket_min)
        else:
            anchor_step = bucket_min
        kept = [
            s
            for s, sz, is_intra in items
            if is_intra or s <= anchor_step + 0.12 * sz
        ]
        if kept:
            bucket_steps[size_bucket] = kept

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

    return LineSpacingAudit(
        baseline_variance_pt=variance,
        mean_baseline_step_pt=mean_step,
        ink_overlap_count=ink_overlap_count,
        min_ink_gap_px=min_gap,
        tight_pairs=tight_pairs,
    )
