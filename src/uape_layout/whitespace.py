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
_STRAY_INVISIBLE_RE = re.compile(r"[\u200b\ufeff]")
_HORIZONTAL_RUN_RE = re.compile(r"[ \t]+")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_INLINE_PROTECTED_RE = re.compile(r"(`+[^`]*`+|\$[^$\n]+\$)")
_DOUBLE_SPACE_LEAK_RE = re.compile(r"[^\s] {2,}[^\s]")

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
    """Normalize horizontal whitespace in prose while preserving ZWJ/ZWNJ/NBSP."""
    if not text:
        return ""
    cleaned = _STRAY_INVISIBLE_RE.sub("", text)
    cleaned = _EXOTIC_SPACE_RE.sub(" ", cleaned)
    cleaned = _HORIZONTAL_RUN_RE.sub(" ", cleaned)
    return cleaned


def _normalize_markdown_prose_line(line: str) -> str:
    """Normalize one prose line while preserving ```code```, ``$math$``, and 2-space breaks."""
    stripped = line.rstrip(" \t")
    if not stripped:
        return ""
    is_heading_or_table = bool(re.match(r"^ {0,3}#{1,6}(?:[ \t]|$)", stripped)) or stripped.startswith("|")
    hard_break = line.endswith("  ") and not is_heading_or_table

    parts: List[str] = []
    pos = 0
    for match in _INLINE_PROTECTED_RE.finditer(stripped):
        if match.start() > pos:
            parts.append(normalize_prose_text(stripped[pos : match.start()]))
        parts.append(match.group(0))
        pos = match.end()
    if pos < len(stripped):
        parts.append(normalize_prose_text(stripped[pos:]))

    normalized = "".join(parts)
    if hard_break:
        normalized = normalized.rstrip(" \t") + "  "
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
            if stripped.startswith(fence_marker[0] * len(fence_marker)) and stripped == fence_marker[0] * len(stripped):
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
        out.append(_normalize_markdown_prose_line(line))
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
            result.append(block.model_copy(update={"spans": normalize_inline_spans(block.spans)}))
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
            page_h = float(usable_height_pt) if usable_height_pt else max(1.0, float(page.rect.height) * 0.80)
            text_dict = page.get_text("dict")
            boxes: List[Tuple[float, float]] = []
            for blk in text_dict.get("blocks", []):
                bbox = blk.get("bbox")
                if not bbox:
                    continue
                y0, y1 = float(bbox[1]), float(bbox[3])
                if y1 > y0:
                    boxes.append((y0, y1))

            if boxes:
                boxes.sort(key=lambda b: (b[0], b[1]))
                span_h = max(y1 for _, y1 in boxes) - min(y0 for y0, _ in boxes)
                fill = round(min(1.0, max(0.0, span_h / page_h)), 4)
                for i in range(1, len(boxes)):
                    gap = boxes[i][0] - boxes[i - 1][1]
                    if gap > void_threshold_pt:
                        excessive_voids.append((pno + 1, round(gap, 2)))
            else:
                fill = 0.0

            page_fill_ratios.append(fill)
            if page_count > 1 and pno < page_count - 1 and fill < 0.30:
                underfull_pages.append(pno + 1)

            plain = page.get_text("text")
            stray_invisible_chars += len(_STRAY_INVISIBLE_RE.findall(plain))
            for line_text in plain.splitlines():
                double_space_leaks += len(_DOUBLE_SPACE_LEAK_RE.findall(line_text))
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
