import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.dollarmath import dollarmath_plugin

from uape_layout.markdown_figures import SVG_DATA_PREFIX, fallback_markdown_figure, figure_expected_labels, figure_semantic_summary, render_markdown_figure
from uape_layout.rendering_harness import FigurePolicy, FigureSpecError, figure_policy as validate_figure_policy, log_figure_failure, should_degrade
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentIR,
    DocumentManifest,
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


def _split_front_matter(markdown_text: str) -> Tuple[str, Dict[str, Any]]:
    lines = markdown_text.splitlines(keepends=True)
    if lines and lines[0].startswith("\ufeff"):
        lines[0] = lines[0][1:]

    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start == len(lines) or lines[start].strip() != "---":
        return markdown_text, {}

    closing = next(
        (i for i in range(start + 1, len(lines)) if lines[i].strip() in {"---", "..."}),
        None,
    )
    if closing is None:
        return markdown_text, {}

    raw_metadata = "".join(lines[start + 1 : closing])
    try:
        metadata = yaml.safe_load(raw_metadata)
    except yaml.YAMLError as exc:
        raise ValueError("Invalid Markdown YAML front matter.") from exc
    if metadata is None and not raw_metadata.strip():
        metadata = {}
    if not isinstance(metadata, dict):
        # Two Markdown horizontal rules around ordinary prose are not front matter.
        return markdown_text, {}
    return "".join(lines[closing + 1 :]), metadata


def _string_value(value: Any) -> Optional[str]:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _title_value(value: Any) -> Optional[str]:
    if isinstance(value, dict):
        for key in ("te", "en"):
            title = _string_value(value.get(key))
            if title is not None:
                return title
        return None
    return _string_value(value)


def _manifest_fields(metadata: Dict[str, Any]) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    title = _title_value(metadata.get("document_title")) or _title_value(metadata.get("title"))
    if title is not None:
        fields["doc_title"] = title

    language_mode = _string_value(metadata.get("language_mode"))
    if language_mode is not None:
        parts = language_mode.split("-")
        if parts[0].isalpha():
            fields["default_lang"] = parts[0].lower()
            for part in parts[1:]:
                if len(part) == 2 and part.isalpha():
                    fields["region"] = part.upper()
                    break

    for key in ("document_id", "page_preset", "font_primary_te", "font_sans_te"):
        value = _string_value(metadata.get(key))
        if value is not None:
            fields[key] = value
    return fields


_FIGURE_METADATA = re.compile(
    r"^\s*(?:\*\*)?(Fig-ID|Alt-Text|Caption)(?:\*\*)?\s*:(?:\*\*)?\s*(.*?)\s*$",
    re.IGNORECASE,
)


def _figure_metadata(tokens: List[Token], start: int) -> Tuple[Dict[str, str], int]:
    """Read adjacent figure metadata without consuming ordinary prose."""
    metadata: Dict[str, str] = {}
    idx = start
    while idx + 2 < len(tokens) and tokens[idx].type == "paragraph_open":
        inline = tokens[idx + 1]
        if inline.type != "inline" or tokens[idx + 2].type != "paragraph_close":
            break
        lines = (inline.content or "").splitlines()
        parsed = [_FIGURE_METADATA.match(line) for line in lines]
        if not lines or any(match is None for match in parsed):
            break
        for match in parsed:
            assert match is not None
            key = match.group(1).lower()
            value = match.group(2).strip()
            if value:
                metadata[key] = value
        idx += 3
        if {"fig-id", "alt-text", "caption"}.issubset(metadata):
            break
    return metadata, idx


def _figure_failure(
    language: str, code: str, figure_id: str, lang: str, caption: Optional[str], error: Exception,
    external_id: Optional[str] = None,
) -> DocumentIR:
    fallback = fallback_markdown_figure(language, code, figure_id, lang, caption)
    blocks: DocumentIR = []
    if fallback is not None:
        blocks.extend(fallback)
    elif caption:
        blocks.append(ParagraphNode(id=f"{figure_id}_caption", lang=lang, spans=[TextSpan(text=caption, bold=True)]))
    blocks.append(DiagnosticCalloutNode(
        id=f"diag_{figure_id}", lang=lang, source_id=figure_id, severity="error",
        summary=f"{language} figure could not be rendered.", stderr_excerpt=str(error)[:600],
        reader_visible=fallback is None, reader_message="Figure unavailable. The remaining content is retained.",
        figure_id=external_id,
    ))
    return blocks


_UNSUPPORTED_DIAGRAM_LANGUAGES = {"mermaid", "graphviz", "dot", "plantuml", "d2", "tikz", "vega", "diagram"}


def _parse_markdown_body_to_ir(
    markdown_text: str, default_lang: str, figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
) -> DocumentIR:
    policy = validate_figure_policy(figure_policy)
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

        # 4. Fenced Code Blocks (`python-stem`, declarative figures, standard code)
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
                block_counter += 1
                idx += 1
                continue
            if lang_info in {"fletcher", "vega-lite"} | _UNSUPPORTED_DIAGRAM_LANGUAGES:
                metadata, next_idx = _figure_metadata(tokens, idx + 1)
                external_id = metadata.get("fig-id")
                figure_id = _deterministic_id("img", block_counter, external_id or code_body)
                try:
                    if lang_info in _UNSUPPORTED_DIAGRAM_LANGUAGES:
                        raise FigureSpecError(f"Markdown diagram language {lang_info!r} has no supported renderer; use fletcher or vega-lite.")
                    svg, width_pt, derived_alt = render_markdown_figure(
                        lang_info, code_body, font_paths=figure_font_paths
                    )
                except Exception as exc:
                    if not should_degrade(exc, policy):
                        raise
                    log_figure_failure(lang_info, external_id or figure_id, exc)
                    blocks.extend(_figure_failure(lang_info, code_body, figure_id, default_lang, metadata.get("caption"), exc, external_id))
                else:
                    blocks.append(
                        ImageNode(
                            id=figure_id,
                            lang=default_lang,
                            asset_rel_path=SVG_DATA_PREFIX + svg,
                            alt_text=metadata.get("alt-text") or derived_alt,
                            caption=metadata.get("caption"),
                            width_pt=width_pt,
                            fallback_summary=figure_semantic_summary(lang_info, code_body),
                            figure_id=external_id,
                            expected_labels=figure_expected_labels(lang_info, code_body),
                        )
                    )
                block_counter += 1
                # Fig-ID seeds the internal node ID; Alt-Text is passed to the
                # image for accessibility. Neither is reader-facing prose. The
                # caption alone is rendered visibly by Typst.
                idx = next_idx
                continue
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


def parse_markdown_to_ir(
    markdown_text: str, default_lang: str = "en", figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
) -> DocumentIR:
    """Parse Markdown to blocks, stripping front matter and preserving the list API.

    `python-stem` fences become StemPlotNode; `fletcher` and `vega-lite` fences
    become inline SVG ImageNode assets. Pass figure_font_paths for non-system fonts.
    `auto` degrades runtime errors; `strict` raises all errors; `diagnostic` also
    degrades malformed/unsupported input without exposing raw source to readers.
    """
    body, _ = _split_front_matter(markdown_text)
    return _parse_markdown_body_to_ir(body, default_lang, figure_font_paths, figure_policy)


def parse_markdown_to_manifest(
    markdown_text: str,
    default_lang: Optional[str] = None,
    figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
) -> DocumentManifest:
    """Parse Markdown and leading YAML metadata into a validated DocumentManifest.

    `figure_font_paths` supplies fonts for declarative SVG labels; it may also
    be configured with the UAPE_FONT_PATHS environment variable.
    """
    body, metadata = _split_front_matter(markdown_text)
    fields = _manifest_fields(metadata)
    if default_lang is not None:
        fields["default_lang"] = default_lang
    blocks = _parse_markdown_body_to_ir(body, fields.get("default_lang", "en"), figure_font_paths, figure_policy)
    return DocumentManifest(blocks=blocks, **fields)
