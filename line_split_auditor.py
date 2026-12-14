import unicodedata
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

import pymupdf

from uape_layout.schema import DocumentManifest, MathSpan, ParagraphNode, TextSpan


@dataclass(frozen=True)
class ParagraphSplitMetrics:
    block_id: str
    page_start: int
    page_end: int
    lines_per_page: Dict[int, int]
    split_char_offsets: List[int]
    last_line_fill_ratio: float


@dataclass(frozen=True)
class SplitDefect:
    block_id: str
    defect_type: str  # "orphan_lines" | "widow_lines" | "short_runt"
    page_num: int
    observed_value: float


def extract_canonical_paragraph_texts(manifest: DocumentManifest) -> Dict[str, str]:
    """
    Extracts normalized plain-text strings for every ParagraphNode in `manifest`
    to align rendered PDF glyph lines back to canonical IR character offsets.
    """
    texts: Dict[str, str] = {}
    for block in manifest.blocks:
        if not isinstance(block, ParagraphNode):
            continue
        parts: List[str] = []
        for span in block.spans:
            if isinstance(span, TextSpan):
                parts.append(span.text)
            elif isinstance(span, MathSpan):
                parts.append(" ")
        normalized = " ".join("".join(parts).split())
        texts[block.id] = normalized
    return texts


def _normalize_rendered_line(text: str) -> str:
    # Decompose ligatures (fi, fl, ffi) and strip soft hyphens inserted by Typst
    cleaned = unicodedata.normalize("NFKC", text).replace("\u00ad", "")
    return " ".join(cleaned.split())


def audit_paragraph_splits(
    pdf_bytes: bytes,
    paragraph_bounds: List[Dict[str, Any]],
    ir_paragraphs: Dict[str, str],
    col_width_pt: float = 436.54,
    body_top_pt: float = 70.87,
) -> Dict[str, ParagraphSplitMetrics]:
    """
    Inspects in-memory `pdf_bytes` via PyMuPDF using two-point <p_bound>
    start/end coordinates emitted by master.typ, recovering exact per-page
    line counts, IR character page-split offsets, and last-line fill ratios.
    """
    bounds_by_id: Dict[str, Dict[str, Any]] = {}
    for entry in paragraph_bounds:
        bid = str(entry["id"])
        edge = str(entry["edge"])
        bounds_by_id.setdefault(bid, {})[edge] = entry

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    results: Dict[str, ParagraphSplitMetrics] = {}

    try:
        total_pages = len(doc)
        for bid, canonical_text in ir_paragraphs.items():
            pair = bounds_by_id.get(bid)
            if not pair or "start" not in pair or "end" not in pair:
                continue

            p_start = max(1, min(total_pages, int(pair["start"]["page"])))
            y_start = float(pair["start"]["y"])
            p_end = max(p_start, min(total_pages, int(pair["end"]["page"])))
            y_end = float(pair["end"]["y"])

            lines_per_page: Dict[int, int] = {}
            split_offsets: List[int] = []
            cursor = 0
            last_line_width = col_width_pt

            for p_num in range(p_start, p_end + 1):
                page = doc[p_num - 1]
                raw = page.get_text("rawdict", flags=pymupdf.TEXTFLAGS_TEXT)
                page_lines: List[Tuple[float, float, str]] = []

                for blk in raw.get("blocks", []):
                    for line in blk.get("lines", []):
                        x0, y0, x1, y1 = line["bbox"]
                        y_mid = 0.5 * (float(y0) + float(y1))
                        if p_num == p_start and y_mid < (y_start - 2.0):
                            continue
                        if p_num > p_start and y_mid < (body_top_pt - 2.0):
                            continue
                        if p_num == p_end and y_mid > (y_end + 2.0):
                            continue
                        line_txt = "".join(
                            ch["c"]
                            for sp in line.get("spans", [])
                            for ch in sp.get("chars", [])
                        )
                        if line_txt.strip():
                            page_lines.append((float(y0), float(x1) - float(x0), line_txt))

                page_lines.sort(key=lambda item: item[0])
                lines_per_page[p_num] = len(page_lines)

                for _, line_w, line_txt in page_lines:
                    last_line_width = line_w
                    norm_line = _normalize_rendered_line(line_txt)
                    probe = norm_line
                    if probe:
                        found = canonical_text.find(probe, cursor)
                        if found == -1 and probe.endswith("-"):
                            probe = probe[:-1]
                            found = canonical_text.find(probe, cursor)
                        if found != -1:
                            cursor = found + len(probe)
                        else:
                            cursor = min(len(canonical_text), cursor + len(probe))

                if p_num < p_end:
                    split_offsets.append(cursor)

            total_lines = sum(lines_per_page.values())
            fill_ratio = (
                1.0
                if total_lines <= 1
                else round(min(1.0, last_line_width / max(1.0, col_width_pt)), 3)
            )
            results[bid] = ParagraphSplitMetrics(
                block_id=bid,
                page_start=p_start,
                page_end=p_end,
                lines_per_page=lines_per_page,
                split_char_offsets=split_offsets,
                last_line_fill_ratio=fill_ratio,
            )
    finally:
        doc.close()

    return results


def detect_split_defects(
    metrics: Dict[str, ParagraphSplitMetrics],
    min_lines_per_side: int = 2,
    min_last_line_ratio: float = 0.22,
) -> List[SplitDefect]:
    """
    Identifies multi-line orphan/widow splits (< min_lines_per_side lines on
    either side of a page break) and short trailing paragraph runts.
    """
    defects: List[SplitDefect] = []
    for bid, m in metrics.items():
        total_lines = sum(m.lines_per_page.values())
        if m.page_end > m.page_start and total_lines >= (2 * min_lines_per_side):
            first_lines = m.lines_per_page.get(m.page_start, 0)
            last_lines = m.lines_per_page.get(m.page_end, 0)
            if 0 < first_lines < min_lines_per_side:
                defects.append(
                    SplitDefect(
                        block_id=bid,
                        defect_type="orphan_lines",
                        page_num=m.page_start,
                        observed_value=float(first_lines),
                    )
                )
            if 0 < last_lines < min_lines_per_side:
                defects.append(
                    SplitDefect(
                        block_id=bid,
                        defect_type="widow_lines",
                        page_num=m.page_end,
                        observed_value=float(last_lines),
                    )
                )

        if total_lines >= 2 and m.last_line_fill_ratio < min_last_line_ratio:
            defects.append(
                SplitDefect(
                    block_id=bid,
                    defect_type="short_runt",
                    page_num=m.page_end,
                    observed_value=m.last_line_fill_ratio,
                )
            )
    return defects
