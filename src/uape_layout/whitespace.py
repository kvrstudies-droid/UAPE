"""Unified whitespace normalization, margin-collapsing, and PDF audit engine.

Grounded in:
- W3C CSS Text Module Level 3 (§4.1 White Space Processing Rules)
- Unicode UAX #14 / #29 (preserves Indic ZWJ U+200D, ZWNJ U+200C, NBSP U+00A0)
- CommonMark 0.31.2 (preserves code/math/YAML and 2-space hard line breaks)
- Typst ``block(above, below, sticky)`` and ``v(..., weak: true)`` collapsing
"""

from __future__ import annotations

import re
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict

from uape_layout.design_engine_geometry import CONTOUR_MIN_SIDE_PROSE_PT, PageGeometry

from uape_layout.schema import (
    BaseBlock,
    CalloutNode,
    CodeBlockNode,
    HeadingNode,
    InlineNode,
    ListNode,
    MathBlockNode,
    MathSpan,
    McqNode,
    McqOption,
    ParagraphNode,
    PromotionNode,
    SourceAttributionNode,
    TableCell,
    TableNode,
    TextSpan,
    TitleNode,
)

# Unicode separators to collapse to ASCII space in prose (CSS Text 3 §4.1).
# Excludes U+00A0 (NBSP), U+200C (ZWNJ), and U+200D (ZWJ).
_EXOTIC_SPACE_RE = re.compile(r"[\u2000-\u200a\u202f\u205f\u3000]")
_STRAY_INVISIBLE_RE = re.compile(r"\ufeff")
_HORIZONTAL_RUN_RE = re.compile(r"[ \t]+")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_INLINE_PROTECTED_RE = re.compile(r"((?<!\\)`+[^`]*(?<!\\)`+|(?<!\\)\$[^$\n]+(?<!\\)\$)")
_DOUBLE_SPACE_LEAK_RE = re.compile(r"[^\s] {2,}[^\s]")
_LIST_ITEM_RE = re.compile(r"^(?:[-*+]|\d{1,9}[.)])[ \t]")
_MONO_FONT_RE = re.compile(r"(?:mono|courier|consolas|code)", re.IGNORECASE)

# Default (above_pt, below_pt) per block role for Typst weak-spacing collapsing.
ROLE_VERTICAL_ENVELOPE_PT: Dict[str, Tuple[float, float]] = {
    "title": (0.0, 14.0),
    "heading": (14.0, 6.0),
    "paragraph": (6.0, 8.0),
    "list": (6.0, 8.0),
    "table": (10.0, 10.0),
    "image": (10.0, 10.0),
    "stem_plot": (10.0, 10.0),
    "callout": (8.0, 10.0),
    "mcq": (10.0, 10.0),
    "code_block": (8.0, 10.0),
    "math_block": (8.0, 10.0),
    "diagnostic": (8.0, 10.0),
    "source_attribution": (4.0, 8.0),
    "promotion": (10.0, 8.0),
}
_STICKY_ROLES = frozenset({"heading", "title"})
_TIGHT_FOLLOW_ROLES = frozenset({"callout", "table", "image", "stem_plot", "mcq", "code_block", "math_block"})


class WhitespaceAudit(BaseModel):
    """Post-render PDF whitespace and page-fill audit."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_count: int
    page_fill_ratios: List[float]
    trailing_sparse_page: bool
    underfull_pages: List[int]
    excessive_voids: List[Tuple[int, float]]
    double_space_leaks: int
    stray_invisible_chars: int


def normalize_prose_text(text: str) -> str:
    """Normalize horizontal whitespace in prose while preserving ZWJ/ZWNJ/ZWSP/NBSP."""
    if not text:
        return ""
    cleaned = _STRAY_INVISIBLE_RE.sub("", text)
    cleaned = _EXOTIC_SPACE_RE.sub(" ", cleaned)
    cleaned = _HORIZONTAL_RUN_RE.sub(" ", cleaned)
    return cleaned


def _normalize_markdown_prose_line(line: str) -> str:
    """Normalize one prose line while preserving indentation, code/math, and 2-space breaks."""
    rstripped = line.rstrip(" \t")
    if not rstripped:
        return ""
    leading_len = len(rstripped) - len(rstripped.lstrip(" \t"))
    indent = rstripped[:leading_len]
    body = rstripped[leading_len:]

    # CommonMark §4.4: 4+ space / tab indented non-list lines may be indented code blocks.
    if (indent.startswith("\t") or len(indent.expandtabs(4)) >= 4) and not _LIST_ITEM_RE.match(body):
        return line

    is_heading_or_table = bool(re.match(r"^#{1,6}(?:[ \t]|$)", body)) or body.startswith("|")
    hard_break = line.endswith("  ") and not is_heading_or_table

    parts: List[str] = [indent]
    pos = 0
    for match in _INLINE_PROTECTED_RE.finditer(body):
        if match.start() > pos:
            parts.append(normalize_prose_text(body[pos : match.start()]))
        parts.append(match.group(0))
        pos = match.end()
    if pos < len(body):
        parts.append(normalize_prose_text(body[pos:]))

    normalized = "".join(parts)
    if hard_break:
        normalized = normalized.rstrip(" \t") + "  "
    else:
        normalized = normalized.rstrip(" \t")
    return normalized


def normalize_markdown_whitespace(markdown_text: str) -> str:
    """Normalize Markdown source whitespace without mutating YAML, code, or math blocks."""
    text = markdown_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    out: List[str] = []
    i = 0
    n = len(lines)

    # Preserve leading YAML front-matter verbatim.
    if n >= 3 and lines[0].strip() == "---":
        out.append(lines[0])
        i = 1
        while i < n:
            out.append(lines[i])
            if lines[i].strip() in ("---", "..."):
                i += 1
                break
            i += 1

    fence_marker: Optional[str] = None
    in_math_block = False
    blank_run = 0

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if fence_marker is not None:
            out.append(line)
            fchar = fence_marker[0]
            if (
                re.match(rf"^ {{0,3}}{re.escape(fchar)}{{{len(fence_marker)},}}[ \t]*$", line)
            ):
                fence_marker = None
            i += 1
            continue

        if in_math_block:
            out.append(line)
            if stripped == "$$":
                in_math_block = False
            i += 1
            continue

        fence_match = _FENCE_OPEN_RE.match(line)
        if fence_match:
            fence_marker = fence_match.group(1)
            blank_run = 0
            out.append(line)
            i += 1
            continue

        if stripped == "$$":
            in_math_block = True
            blank_run = 0
            out.append(line)
            i += 1
            continue

        if not stripped:
            blank_run += 1
            if blank_run == 1 and out and out[-1] != "":
                out.append("")
            i += 1
            continue

        blank_run = 0
        norm_line = _normalize_markdown_prose_line(line)
        if not norm_line:
            blank_run = 1
            if out and out[-1] != "":
                out.append("")
        else:
            out.append(norm_line)
        i += 1

    while out and out[-1] == "":
        out.pop()
    return "\n".join(out) + ("\n" if out else "")


def normalize_inline_spans(spans: Sequence[InlineNode]) -> List[InlineNode]:
    """Apply CSS Text 3 span-boundary whitespace collapsing to ``InlineNode``s."""
    if not spans:
        return []

    normalized: List[InlineNode] = []
    prev_ended_with_space = True  # Trim leading space at block start.

    for node in spans:
        if isinstance(node, MathSpan):
            normalized.append(node)
            prev_ended_with_space = False
            continue
        if node.code:
            normalized.append(node)
            prev_ended_with_space = False
            continue

        txt = normalize_prose_text(node.text)
        if prev_ended_with_space and txt.startswith(" "):
            txt = txt.lstrip(" ")
        if not txt:
            continue
        prev_ended_with_space = txt.endswith(" ")
        normalized.append(node.model_copy(update={"text": txt}))

    # Trim trailing space at block end.
    for idx in range(len(normalized) - 1, -1, -1):
        node = normalized[idx]
        if isinstance(node, TextSpan) and not node.code:
            trimmed = node.text.rstrip(" ")
            if trimmed != node.text:
                if trimmed:
                    normalized[idx] = node.model_copy(update={"text": trimmed})
                else:
                    normalized.pop(idx)
                    continue
        break

    if not normalized and spans:
        first = spans[0]
        if isinstance(first, TextSpan):
            return [first.model_copy(update={"text": ""})]
        return [first]
    return normalized


def normalize_ir_whitespace(blocks: Sequence[BaseBlock]) -> List[BaseBlock]:
    """Normalize inline whitespace across all IR blocks while keeping code/math verbatim."""
    result: List[BaseBlock] = []
    for block in blocks:
        if isinstance(block, (CodeBlockNode, MathBlockNode)):
            result.append(block)
        elif isinstance(block, (ParagraphNode, HeadingNode, TitleNode, CalloutNode, SourceAttributionNode)):
            norm_spans = normalize_inline_spans(block.spans)
            if (
                isinstance(block, ParagraphNode)
                and len(norm_spans) == 1
                and isinstance(norm_spans[0], TextSpan)
                and norm_spans[0].text == ""
            ):
                continue
            result.append(block.model_copy(update={"spans": norm_spans}))
        elif isinstance(block, ListNode):
            result.append(
                block.model_copy(update={"items": [normalize_inline_spans(item) for item in block.items]})
            )
        elif isinstance(block, TableNode):
            headers = [
                TableCell(
                    spans=normalize_inline_spans(c.spans),
                    colspan=c.colspan,
                    rowspan=c.rowspan,
                    is_header=c.is_header,
                )
                for c in block.headers
            ]
            rows = [
                [
                    TableCell(
                        spans=normalize_inline_spans(c.spans),
                        colspan=c.colspan,
                        rowspan=c.rowspan,
                        is_header=c.is_header,
                    )
                    for c in row
                ]
                for row in block.rows
            ]
            result.append(block.model_copy(update={"headers": headers, "rows": rows}))
        elif isinstance(block, McqNode):
            options = [
                McqOption(label=opt.label, content=normalize_inline_spans(opt.content))
                for opt in block.options
            ]
            explanation = [normalize_inline_spans(exp) for exp in block.explanation]
            result.append(
                block.model_copy(
                    update={
                        "stem": normalize_inline_spans(block.stem),
                        "options": options,
                        "explanation": explanation,
                    }
                )
            )
        elif isinstance(block, PromotionNode):
            result.append(
                block.model_copy(update={"links": [normalize_inline_spans(lnk) for lnk in block.links]})
            )
        else:
            result.append(block)
    return result


def collapse_block_gaps(
    roles: Sequence[str],
    *,
    gap_overrides_pt: Optional[Mapping[str, float]] = None,
) -> List[float]:
    """Compute CSS/Typst weak-collapsed vertical gaps after each block in ``roles``."""
    if not roles:
        return []
    overrides = gap_overrides_pt or {}
    gaps: List[float] = []
    last_idx = len(roles) - 1
    for i, role in enumerate(roles):
        if i == last_idx:
            gaps.append(0.0)
            continue
        next_role = roles[i + 1]
        _, default_below = ROLE_VERTICAL_ENVELOPE_PT.get(role, (6.0, 8.0))
        next_above, _ = ROLE_VERTICAL_ENVELOPE_PT.get(next_role, (6.0, 8.0))
        below = float(overrides.get(role, default_below))
        collapsed = max(below, next_above)
        if role in _STICKY_ROLES and next_role in _TIGHT_FOLLOW_ROLES:
            collapsed = round(collapsed * 0.65, 2)
        gaps.append(round(max(0.0, collapsed), 2))
    return gaps


def audit_pdf_whitespace(
    pdf_bytes: bytes,
    *,
    body_size_pt: float = 11.0,
    usable_height_pt: Optional[float] = None,
    top_margin_pt: float = 0.0,
    bottom_margin_pt: float = 0.0,
) -> WhitespaceAudit:
    """Audit rendered PDF pages for sparse trailing pages, excessive voids, and space leaks."""
    import pymupdf

    if body_size_pt <= 0:
        raise ValueError(f"body_size_pt must be positive, got {body_size_pt}")

    void_threshold_pt = 4.5 * body_size_pt
    page_fill_ratios: List[float] = []
    underfull_pages: List[int] = []
    excessive_voids: List[Tuple[int, float]] = []
    double_space_leaks = 0
    stray_invisible_chars = 0

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        page_count = len(doc)
        for pno, page in enumerate(doc):
            rect_h = float(page.rect.height)
            page_h = float(usable_height_pt) if usable_height_pt else max(1.0, rect_h * 0.80)
            y_lo = float(top_margin_pt)
            y_hi = rect_h - float(bottom_margin_pt) if bottom_margin_pt > 0 else rect_h
            text_dict = page.get_text("dict")
            boxes: List[Tuple[float, float]] = []
            for blk in text_dict.get("blocks", []):
                bbox = blk.get("bbox")
                if not bbox:
                    continue
                y0, y1 = float(bbox[1]), float(bbox[3])
                if y1 <= y_lo or y0 >= y_hi:
                    continue
                if y1 > y0:
                    boxes.append((y0, y1))
                if blk.get("type") == 0:
                    for line in blk.get("lines", []):
                        prose_parts: List[str] = []
                        for span in line.get("spans", []):
                            stext = str(span.get("text", ""))
                            stray_invisible_chars += len(_STRAY_INVISIBLE_RE.findall(stext))
                            if not _MONO_FONT_RE.search(str(span.get("font", ""))):
                                prose_parts.append(stext)
                        joined_line = "".join(prose_parts)
                        if joined_line:
                            double_space_leaks += len(_DOUBLE_SPACE_LEAK_RE.findall(joined_line))

            if boxes:
                boxes.sort(key=lambda b: (b[0], b[1]))
                merged: List[Tuple[float, float]] = [boxes[0]]
                for y0, y1 in boxes[1:]:
                    prev_y0, prev_y1 = merged[-1]
                    if y0 <= prev_y1:
                        merged[-1] = (prev_y0, max(prev_y1, y1))
                    else:
                        gap = y0 - prev_y1
                        if gap > void_threshold_pt:
                            excessive_voids.append((pno + 1, round(gap, 2)))
                        merged.append((y0, y1))
                occupied_h = sum(y1 - y0 for y0, y1 in merged)
                fill = round(min(1.0, max(0.0, occupied_h / page_h)), 4)
            else:
                fill = 0.0

            page_fill_ratios.append(fill)
            if page_count > 1 and pno < page_count - 1 and fill < 0.30:
                underfull_pages.append(pno + 1)
    finally:
        doc.close()

    trailing_sparse_page = bool(page_count > 1 and page_fill_ratios and page_fill_ratios[-1] < 0.12)
    return WhitespaceAudit(
        page_count=page_count,
        page_fill_ratios=page_fill_ratios,
        trailing_sparse_page=trailing_sparse_page,
        underfull_pages=underfull_pages,
        excessive_voids=excessive_voids,
        double_space_leaks=double_space_leaks,
        stray_invisible_chars=stray_invisible_chars,
    )


class BlockPlacementInput(BaseModel):
    """Measured block geometry entering the forward/reverse whitespace planner."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    block_id: str
    role: str
    height_pt: float
    width_pt: float
    breakable: bool = True


class PageSpaceSnapshot(BaseModel):
    """Forward used height and reverse remaining whitespace per page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_number: int
    used_h_pt: float
    remaining_h_pt: float
    fill_ratio: float
    triggered_by_unbreakable_block: Optional[str] = None


class WhitespaceOrchestrationPlan(BaseModel):
    """Deterministic adjustments derived from the reverse remaining-space pass."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pages: List[PageSpaceSnapshot]
    trailing_spill_pt: float
    recommended_gap_scale: float
    split_candidates: List[str]
    contour_wrap_candidates: List[str]


def plan_remaining_whitespace(
    blocks: Sequence[BlockPlacementInput],
    geometry: PageGeometry,
    *,
    gap_overrides_pt: Optional[Mapping[str, float]] = None,
) -> WhitespaceOrchestrationPlan:
    """Run forward placement + reverse remaining-whitespace orchestration.

    Forward pass tracks content entering each page; reverse pass inspects
    remaining free height/width to eliminate trailing sparse pages,
    page-bottom voids before unbreakable blocks, and beside-figure strips.
    """
    if not blocks:
        return WhitespaceOrchestrationPlan(
            pages=[],
            trailing_spill_pt=0.0,
            recommended_gap_scale=1.0,
            split_candidates=[],
            contour_wrap_candidates=[],
        )

    usable_h = float(geometry.usable_h_pt)
    usable_w = float(geometry.usable_w_pt)
    if usable_h <= 0 or usable_w <= 0:
        raise ValueError(f"PageGeometry usable dimensions must be positive, got ({usable_w}, {usable_h})")
    for blk in blocks:
        if blk.height_pt < 0 or blk.width_pt < 0:
            raise ValueError(f"Block {blk.block_id!r} has negative dimensions ({blk.width_pt}, {blk.height_pt})")
    gaps = collapse_block_gaps([b.role for b in blocks], gap_overrides_pt=gap_overrides_pt)

    pages: List[PageSpaceSnapshot] = []
    split_candidates: List[str] = []
    contour_wrap_candidates: List[str] = []

    cursor_y = 0.0
    page_no = 1

    for idx, blk in enumerate(blocks):
        if blk.role in ("image", "stem_plot") and (usable_w - blk.width_pt) >= CONTOUR_MIN_SIDE_PROSE_PT:
            contour_wrap_candidates.append(blk.block_id)

        blk_h = min(float(blk.height_pt), usable_h) if blk.height_pt > 0 else 0.0
        gap_after = gaps[idx]
        sticky_needs = blk_h
        if blk.role in _STICKY_ROLES and idx + 1 < len(blocks):
            next_h = min(float(blocks[idx + 1].height_pt), usable_h) if blocks[idx + 1].height_pt > 0 else 0.0
            sticky_needs = blk_h + gap_after + next_h

        if cursor_y > 0.0 and (cursor_y + sticky_needs) > usable_h:
            rem = round(max(0.0, usable_h - cursor_y), 2)
            fill = round(min(1.0, cursor_y / usable_h), 4)
            trigger = blk.block_id if not blk.breakable else None
            pages.append(
                PageSpaceSnapshot(
                    page_number=page_no,
                    used_h_pt=round(cursor_y, 2),
                    remaining_h_pt=rem,
                    fill_ratio=fill,
                    triggered_by_unbreakable_block=trigger,
                )
            )
            if (not blk.breakable) and rem > 0.25 * usable_h and blk.role in ("table", "callout", "mcq"):
                split_candidates.append(blk.block_id)
            page_no += 1
            cursor_y = 0.0

        cursor_y += blk_h
        if cursor_y + gap_after <= usable_h:
            cursor_y += gap_after

    pages.append(
        PageSpaceSnapshot(
            page_number=page_no,
            used_h_pt=round(cursor_y, 2),
            remaining_h_pt=round(max(0.0, usable_h - cursor_y), 2),
            fill_ratio=round(min(1.0, cursor_y / usable_h), 4),
            triggered_by_unbreakable_block=None,
        )
    )

    trailing_spill_pt = 0.0
    recommended_gap_scale = 1.0
    if len(pages) > 1 and pages[-1].fill_ratio < 0.12:
        trailing_spill_pt = pages[-1].used_h_pt
        total_gap_slack = sum(max(0.0, g - max(4.0, g * 0.65)) for g in gaps[:-1])
        total_gaps = sum(gaps[:-1])
        if total_gaps > 0.0 and total_gap_slack >= trailing_spill_pt:
            needed_reduction = trailing_spill_pt / total_gaps
            recommended_gap_scale = round(max(0.65, 1.0 - needed_reduction - 0.02), 3)

    return WhitespaceOrchestrationPlan(
        pages=pages,
        trailing_spill_pt=round(trailing_spill_pt, 2),
        recommended_gap_scale=recommended_gap_scale,
        split_candidates=split_candidates,
        contour_wrap_candidates=contour_wrap_candidates,
    )
