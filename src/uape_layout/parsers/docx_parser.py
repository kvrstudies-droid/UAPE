import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from uape_layout.schema import (
    DocumentIR,
    HeadingNode,
    ImageNode,
    InlineNode,
    ListNode,
    ParagraphNode,
    TableCell,
    TableNode,
    TextSpan,
)


def _id_for(prefix: str, idx: int, payload: str) -> str:
    h = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{idx:04d}_{h}"


def _extract_paragraph_spans(paragraph: Paragraph) -> List[InlineNode]:
    spans: List[InlineNode] = []
    # Map relationship IDs for external hyperlinks
    rels = paragraph.part.rels
    for child in paragraph._p:
        tag = child.tag
        if tag == qn("w:r"):
            text_parts = [t.text for t in child.findall(qn("w:t")) if t.text]
            if not text_parts:
                continue
            rPr = child.find(qn("w:rPr"))
            bold = rPr is not None and rPr.find(qn("w:b")) is not None
            italic = rPr is not None and rPr.find(qn("w:i")) is not None
            rFonts = rPr.find(qn("w:rFonts")) if rPr is not None else None
            font_ascii = rFonts.get(qn("w:ascii")) if rFonts is not None else None
            is_code = bool(font_ascii and any(k in font_ascii.lower() for k in ("courier", "consolas", "mono")))
            spans.append(
                TextSpan(
                    text="".join(text_parts),
                    bold=bold,
                    italic=italic,
                    code=is_code,
                )
            )
        elif tag == qn("w:hyperlink"):
            r_id = child.get(qn("r:id"))
            href = rels[r_id].target_ref if (r_id and r_id in rels) else None
            link_texts = [
                t.text
                for r in child.findall(qn("w:r"))
                for t in r.findall(qn("w:t"))
                if t.text
            ]
            if link_texts:
                spans.append(TextSpan(text="".join(link_texts), link=href))
    return spans


def _extract_inline_images(
    paragraph: Paragraph,
    assets_dir: Path,
    rel_prefix: str,
    counter_start: int,
    default_lang: str,
) -> List[ImageNode]:
    images: List[ImageNode] = []
    blips = paragraph._p.findall(".//" + qn("a:blip"))
    for offset, blip in enumerate(blips):
        embed_id = blip.get(qn("r:embed"))
        if not embed_id or embed_id not in paragraph.part.rels:
            continue
        image_part = paragraph.part.rels[embed_id].target_part
        blob = image_part.blob
        ext = Path(image_part.partname).suffix or ".png"
        digest = hashlib.sha256(blob).hexdigest()[:12]
        filename = f"docx_asset_{digest}{ext}"
        out_path = assets_dir / filename
        if not out_path.exists():
            out_path.write_bytes(blob)
        rel_path = f"{rel_prefix}/{filename}" if rel_prefix else filename
        images.append(
            ImageNode(
                id=_id_for("img", counter_start + offset, filename),
                lang=default_lang,
                asset_rel_path=rel_path,
                alt_text=f"Embedded figure {digest}",
            )
        )
    return images


def _parse_word_table(table: Table, block_idx: int, default_lang: str) -> Optional[TableNode]:
    """
    Deduplicates merged Word cells using _tc grid coordinates (top, bottom, left, right)
    to recover exact rowspan and colspan values without duplicating shadow cells.
    """
    seen_origins: Set[Tuple[int, int]] = set()
    parsed_rows: List[List[TableCell]] = []
    max_cols = 0

    for r_idx, row in enumerate(table.rows):
        row_cells: List[TableCell] = []
        col_cursor = 0
        for cell in row.cells:
            tc = cell._tc
            top = int(tc.top)
            bottom = int(tc.bottom)
            left = int(tc.left)
            right = int(tc.right)
            origin = (top, left)
            if origin in seen_origins:
                continue
            seen_origins.add(origin)

            rowspan = max(1, bottom - top)
            colspan = max(1, right - left)
            col_cursor = max(col_cursor + colspan, right)

            cell_spans: List[InlineNode] = []
            for p in cell.paragraphs:
                cell_spans.extend(_extract_paragraph_spans(p))
            row_cells.append(
                TableCell(
                    spans=cell_spans or [TextSpan(text=cell.text.strip())],
                    colspan=colspan,
                    rowspan=rowspan,
                    is_header=(r_idx == 0),
                )
            )
        if row_cells:
            parsed_rows.append(row_cells)
            max_cols = max(max_cols, col_cursor)

    if not parsed_rows or max_cols == 0:
        return None

    headers = parsed_rows[0]
    body_rows = parsed_rows[1:]
    return TableNode(
        id=_id_for("tbl", block_idx, f"docx_tbl_{len(parsed_rows)}x{max_cols}"),
        lang=default_lang,
        headers=headers,
        rows=body_rows,
        column_widths=[1.0] * max_cols,
    )


def parse_docx_to_ir(
    docx_path: Path,
    assets_dir: Path,
    rel_prefix: str = "assets",
    default_lang: str = "en",
) -> DocumentIR:
    """
    Walks a Word (.docx) document body in exact structural order, extracting
    headings, paragraphs, lists, embedded images, and merged tables.
    """
    assets_dir.mkdir(parents=True, exist_ok=True)
    doc = Document(str(docx_path))
    blocks: DocumentIR = []
    block_idx = 0

    # Buffer consecutive list paragraphs into a single ListNode
    pending_list_items: List[List[InlineNode]] = []
    pending_list_ordered: bool = False

    def flush_list() -> None:
        nonlocal pending_list_items, block_idx
        if pending_list_items:
            seed = "".join(
                s.text for item in pending_list_items for s in item if isinstance(s, TextSpan)
            )
            blocks.append(
                ListNode(
                    id=_id_for("lst", block_idx, seed),
                    lang=default_lang,
                    ordered=pending_list_ordered,
                    items=pending_list_items,
                )
            )
            block_idx += 1
            pending_list_items = []

    para_map: Dict[object, Paragraph] = {p._p: p for p in doc.paragraphs}
    table_map: Dict[object, Table] = {t._tbl: t for t in doc.tables}

    for child in doc.element.body:
        if child in para_map:
            p = para_map[child]
            # 1. Extract any embedded images inside this paragraph
            embedded_imgs = _extract_inline_images(
                p, assets_dir, rel_prefix, block_idx, default_lang
            )
            if embedded_imgs:
                flush_list()
                blocks.extend(embedded_imgs)
                block_idx += len(embedded_imgs)

            style_name = (p.style.name if p.style else "") or ""
            spans = _extract_paragraph_spans(p)
            if not spans:
                continue

            # 2. Headings
            if style_name.startswith("Heading "):
                flush_list()
                try:
                    lvl = min(6, max(1, int(style_name.split(" ", 1)[1])))
                except ValueError:
                    lvl = 1
                blocks.append(
                    HeadingNode(
                        id=_id_for("hdg", block_idx, p.text),
                        lang=default_lang,
                        level=lvl,
                        spans=spans,
                    )
                )
                block_idx += 1
            # 3. List Paragraphs
            elif "List" in style_name or p._p.find(".//" + qn("w:numPr")) is not None:
                is_ordered = "Number" in style_name
                if pending_list_items and pending_list_ordered != is_ordered:
                    flush_list()
                pending_list_ordered = is_ordered
                pending_list_items.append(spans)
            # 4. Standard Body Paragraphs
            else:
                flush_list()
                blocks.append(
                    ParagraphNode(
                        id=_id_for("par", block_idx, p.text),
                        lang=default_lang,
                        spans=spans,
                    )
                )
                block_idx += 1

        elif child in table_map:
            flush_list()
            tbl_node = _parse_word_table(table_map[child], block_idx, default_lang)
            if tbl_node is not None:
                blocks.append(tbl_node)
                block_idx += 1

    flush_list()
    return blocks
