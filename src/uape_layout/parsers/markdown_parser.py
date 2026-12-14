import hashlib
from typing import List, Optional

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.dollarmath import dollarmath_plugin

from uape_layout.schema import (
    DocumentIR,
    HeadingNode,
    ImageNode,
    InlineNode,
    ListNode,
    MathSpan,
    ParagraphNode,
    StemPlotNode,
    TableCell,
    TableNode,
    TextSpan,
)


def _deterministic_id(prefix: str, index: int, seed_text: str) -> str:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{index:04d}_{digest}"


def _parse_inline_tokens(children: Optional[List[Token]]) -> List[InlineNode]:
    if not children:
        return []

    spans: List[InlineNode] = []
    bold = False
    italic = False
    link_href: Optional[str] = None

    for tok in children:
        if tok.type == "strong_open":
            bold = True
        elif tok.type == "strong_close":
            bold = False
        elif tok.type == "em_open":
            italic = True
        elif tok.type == "em_close":
            italic = False
        elif tok.type == "link_open":
            link_href = str(tok.attrGet("href") or "")
        elif tok.type == "link_close":
            link_href = None
        elif tok.type == "code_inline":
            spans.append(
                TextSpan(
                    text=tok.content,
                    bold=bold,
                    italic=italic,
                    code=True,
                    link=link_href,
                )
            )
        elif tok.type == "math_inline":
            spans.append(MathSpan(latex=tok.content.strip(), display=False))
        elif tok.type in ("softbreak", "hardbreak"):
            spans.append(TextSpan(text=" ", bold=bold, italic=italic, link=link_href))
        elif tok.type == "text" and tok.content:
            spans.append(
                TextSpan(
                    text=tok.content,
                    bold=bold,
                    italic=italic,
                    link=link_href,
                )
            )
    return spans


def parse_markdown_to_ir(markdown_text: str, default_lang: str = "en") -> DocumentIR:
    """
    Parses CommonMark + tables + dollarmath ($...$ / $$...$$) into a validated
    DocumentIR list. Fenced blocks tagged `python-stem` become StemPlotNode.
    """
    md = (
        MarkdownIt("commonmark")
        .enable("table")
        .use(dollarmath_plugin, allow_space=False, allow_digits=True)
    )
    tokens = md.parse(markdown_text)
    blocks: DocumentIR = []
    idx = 0
    block_counter = 0

    while idx < len(tokens):
        tok = tokens[idx]

        # 1. Headings
        if tok.type == "heading_open":
            level = int(tok.tag[1])
            inline_tok = tokens[idx + 1]
            spans = _parse_inline_tokens(inline_tok.children)
            raw = inline_tok.content or f"h{level}"
            blocks.append(
                HeadingNode(
                    id=_deterministic_id("hdg", block_counter, raw),
                    lang=default_lang,
                    level=level,
                    spans=spans or [TextSpan(text="")],
                )
            )
            block_counter += 1
            idx += 3
            continue

        # 2. Paragraphs (promote standalone image paragraphs to ImageNode)
        if tok.type == "paragraph_open":
            inline_tok = tokens[idx + 1]
            children = inline_tok.children or []
            if len(children) == 1 and children[0].type == "image":
                img_tok = children[0]
                src = str(img_tok.attrGet("src") or "")
                alt = img_tok.content or str(img_tok.attrGet("alt") or "Figure")
                title = img_tok.attrGet("title")
                blocks.append(
                    ImageNode(
                        id=_deterministic_id("img", block_counter, src),
                        lang=default_lang,
                        asset_rel_path=src,
                        alt_text=alt,
                        caption=str(title) if title else None,
                    )
                )
            else:
                spans = _parse_inline_tokens(children)
                if spans:
                    blocks.append(
                        ParagraphNode(
                            id=_deterministic_id("par", block_counter, inline_tok.content),
                            lang=default_lang,
                            spans=spans,
                        )
                    )
            block_counter += 1
            idx += 3
            continue

        # 3. Display Math Block ($$...$$)
        if tok.type == "math_block":
            latex = tok.content.strip()
            blocks.append(
                ParagraphNode(
                    id=_deterministic_id("mth", block_counter, latex),
                    lang=default_lang,
                    spans=[MathSpan(latex=latex, display=True)],
                )
            )
            block_counter += 1
            idx += 1
            continue

        # 4. Fenced Code Blocks (`python-stem` vs standard code)
        if tok.type == "fence":
            lang_info = (tok.info or "").strip().lower()
            code_body = tok.content.rstrip("\n")
            if lang_info == "python-stem":
                blocks.append(
                    StemPlotNode(
                        id=_deterministic_id("stm", block_counter, code_body),
                        lang=default_lang,
                        code=code_body,
                    )
                )
            else:
                blocks.append(
                    ParagraphNode(
                        id=_deterministic_id("cod", block_counter, code_body),
                        lang=default_lang,
                        spans=[TextSpan(text=code_body, code=True)],
                    )
                )
            block_counter += 1
            idx += 1
            continue

        # 5. Bullet & Ordered Lists
        if tok.type in ("bullet_list_open", "ordered_list_open"):
            ordered = tok.type == "ordered_list_open"
            close_type = "ordered_list_close" if ordered else "bullet_list_close"
            items: List[List[InlineNode]] = []
            idx += 1
            while idx < len(tokens) and tokens[idx].type != close_type:
                if tokens[idx].type == "inline":
                    item_spans = _parse_inline_tokens(tokens[idx].children)
                    if item_spans:
                        items.append(item_spans)
                idx += 1
            if items:
                seed = "".join(
                    s.text if isinstance(s, TextSpan) else s.latex
                    for it in items
                    for s in it
                )
                blocks.append(
                    ListNode(
                        id=_deterministic_id("lst", block_counter, seed),
                        lang=default_lang,
                        ordered=ordered,
                        items=items,
                    )
                )
                block_counter += 1
            idx += 1
            continue

        # 6. Tables
        if tok.type == "table_open":
            headers: List[TableCell] = []
            rows: List[List[TableCell]] = []
            in_head = False
            current_row: List[TableCell] = []
            idx += 1
            while idx < len(tokens) and tokens[idx].type != "table_close":
                t = tokens[idx]
                if t.type == "thead_open":
                    in_head = True
                elif t.type == "thead_close":
                    in_head = False
                elif t.type == "tr_open":
                    current_row = []
                elif t.type == "tr_close":
                    if in_head:
                        headers = current_row
                    else:
                        rows.append(current_row)
                elif t.type == "inline":
                    cell_spans = _parse_inline_tokens(t.children)
                    current_row.append(
                        TableCell(
                            spans=cell_spans or [TextSpan(text="")],
                            is_header=in_head,
                        )
                    )
                idx += 1

            col_count = max(len(headers), max((len(r) for r in rows), default=0))
            if col_count > 0:
                widths = [1.0] * col_count
                blocks.append(
                    TableNode(
                        id=_deterministic_id("tbl", block_counter, f"cols:{col_count}:rows:{len(rows)}"),
                        lang=default_lang,
                        headers=headers,
                        rows=rows,
                        column_widths=widths,
                    )
                )
                block_counter += 1
            idx += 1
            continue

        idx += 1

    return blocks
