import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml
from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline
from markdown_it.token import Token
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.subscript import sub_plugin
from mdit_py_plugins.superscript import superscript_plugin

from uape_layout.design_engine import validate_mcq
from uape_layout.markdown_figures import SVG_DATA_PREFIX, fallback_markdown_figure, figure_expected_labels, figure_semantic_summary, render_markdown_figure
from uape_layout.rendering_harness import FigurePolicy, FigureSpecError, figure_policy as validate_figure_policy, log_figure_failure, should_degrade
from uape_layout.schema import (
    CalloutNode,
    CodeBlockNode,
    DiagnosticCalloutNode,
    DocumentIR,
    DocumentManifest,
    HeadingNode,
    ImageNode,
    InlineNode,
    ListNode,
    MathBlockNode,
    MathSpan,
    McqNode,
    McqOption,
    ParagraphNode,
    PromotionNode,
    SourceAttributionNode,
    StemPlotNode,
    TableCell,
    TableNode,
    TextSpan,
)


class IngestionContractError(ValueError):
    """Blocking ingestion lint error with source coordinates.

    Raised for contract violations that must never degrade silently:
    raw HTML (FICS R2) and container-fence-shaped lines (FICS R11 — no
    silent raw-text fallback). Carries `line` and `column` (1-based,
    absolute in the original source including front matter).
    """

    def __init__(self, message: str, line: int, column: int) -> None:
        super().__init__(message)
        self.line = line
        self.column = column


def _deterministic_id(prefix: str, index: int, seed_text: str) -> str:
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{index:04d}_{digest}"


def _underline_rule(state: StateInline, silent: bool) -> bool:
    """Parse ++underline++ inline spans without colliding with + list markers."""
    start = state.pos
    maximum = state.posMax

    if silent:
        return False

    if start + 4 >= maximum or state.src[start : start + 2] != "++":
        return False

    state.pos = start + 2
    found = False
    while state.pos + 1 < maximum:
        if state.src[state.pos : state.pos + 2] == "++":
            found = True
            break
        state.md.inline.skipToken(state)

    if not found or state.pos == start + 2:
        state.pos = start
        return False

    content = state.src[start + 2 : state.pos]
    if not content or not content.strip():
        state.pos = start
        return False

    end = state.pos
    state.posMax = end
    state.pos = start + 2

    tok_open = state.push("underline_open", "u", 1)
    tok_open.markup = "++"

    state.md.inline.tokenize(state)

    tok_close = state.push("underline_close", "u", -1)
    tok_close.markup = "++"

    state.pos = end + 2
    state.posMax = maximum
    return True


def _underline_plugin(md: MarkdownIt) -> None:
    md.inline.ruler.after("emphasis", "underline", _underline_rule)


def _parse_inline_tokens(children: Optional[List[Token]]) -> List[InlineNode]:
    if not children:
        return []

    spans: List[InlineNode] = []
    bold = False
    italic = False
    sub = False
    is_super = False
    underline = False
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
        elif tok.type == "sub_open":
            sub = True
        elif tok.type == "sub_close":
            sub = False
        elif tok.type == "sup_open":
            is_super = True
        elif tok.type == "sup_close":
            is_super = False
        elif tok.type == "underline_open":
            underline = True
        elif tok.type == "underline_close":
            underline = False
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
                    sub=sub,
                    super=is_super,
                    underline=underline,
                    link=link_href,
                )
            )
        elif tok.type == "math_inline":
            spans.append(MathSpan(latex=tok.content.strip(), display=False))
        elif tok.type in ("softbreak", "hardbreak"):
            spans.append(
                TextSpan(
                    text=" ",
                    bold=bold,
                    italic=italic,
                    sub=sub,
                    super=is_super,
                    underline=underline,
                    link=link_href,
                )
            )
        elif tok.type == "text" and tok.content:
            spans.append(
                TextSpan(
                    text=tok.content,
                    bold=bold,
                    italic=italic,
                    sub=sub,
                    super=is_super,
                    underline=underline,
                    link=link_href,
                )
            )
    return spans


class _NoAliasSafeLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects aliases (`*anchor`).

    Alias expansion is the billion-laughs vector: a tiny front-matter block
    can expand to gigabytes. Corpus front matter uses no anchors (grep-verified),
    so rejecting them is zero-impact and makes front-matter parsing a bounded
    operation for both the pipeline and the CWC validator (CWC R-B1).
    """

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.error.YAMLError(
                "YAML aliases/anchors are not permitted in front matter"
            )
        return super().compose_node(parent, index)


def _front_matter_loader(raw_metadata: str) -> Any:
    try:
        return yaml.load(raw_metadata, Loader=_NoAliasSafeLoader)
    except RecursionError as exc:
        # Deeply nested YAML must fail as invalid front matter, not crash
        # the caller with an interpreter-level RecursionError.
        raise ValueError("Invalid Markdown YAML front matter.") from exc


def _split_front_matter(markdown_text: str) -> Tuple[str, Dict[str, Any], int]:
    lines = markdown_text.splitlines(keepends=True)
    if lines and lines[0].startswith("\ufeff"):
        lines[0] = lines[0][1:]

    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start == len(lines) or lines[start].strip() != "---":
        return markdown_text, {}, 0

    closing = next(
        (i for i in range(start + 1, len(lines)) if lines[i].strip() in {"---", "..."}),
        None,
    )
    if closing is None:
        return markdown_text, {}, 0

    raw_metadata = "".join(lines[start + 1 : closing])
    try:
        metadata = _front_matter_loader(raw_metadata)
    except yaml.YAMLError as exc:
        raise ValueError("Invalid Markdown YAML front matter.") from exc
    if metadata is None and not raw_metadata.strip():
        metadata = {}
    if not isinstance(metadata, dict):
        # Two Markdown horizontal rules around ordinary prose are not front matter.
        return markdown_text, {}, 0
    # Third element: lines of front matter consumed, so lint coordinates stay
    # absolute in the original source.
    return "".join(lines[closing + 1 :]), metadata, closing + 1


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

_LEGACY_FIGURE_LANGUAGES = {"fletcher", "vega-lite"}


def _registry_figure_languages() -> set:
    """Fence names the renderer registry knows (any channel).

    Renderer availability is never hard-coded: the registry is the single
    source of truth.  If the registry cannot load (broken install), only the
    CWC-baseline legacy dialects remain — plugin fences fail closed as plain
    code blocks rather than guessing availability.
    """
    try:
        from uape_layout.renderer_registry import default_registry

        return set(default_registry().fence_index())
    except Exception:  # pragma: no cover - broken install path
        return set()

_CONTAINER_FENCE_RE = re.compile(r"( {0,3}):::")


def _lint_ingestion_contract(
    tokens: Sequence[Token], markdown_text: str, line_offset: int = 0
) -> None:
    """Blocking ingestion lint (contract-time validation).

    Two rules, both fail-fast with absolute line/column coordinates:

    * **Raw HTML** (FICS R2): `html_block` and `html_inline` tokens are
      rejected. The previous behavior silently dropped them — an entire
      `<div>` block (including its text) and `<a href>` targets vanished —
      which is data loss, not degradation. Comments are rejected too:
      silently stripping them would violate the same no-silent-fallback
      principle.
    * **Container fences** (FICS R11): a top-level paragraph starting with
      `:::` (at most 3 leading spaces) is rejected instead of rendering as
      literal raw text. No container registry is active, so *all* such
      fences fail until one matching the corpus dialect is designed.

    Coordinates are absolute: `line_offset` restores lines consumed by YAML
    front matter. Inline coordinates are derived from the parent inline
    token's map plus the offset of the offending tag within its content.
    """
    lines = markdown_text.splitlines()
    for tok in tokens:
        if tok.type == "html_block":
            line = (tok.map[0] if tok.map else 0) + 1 + line_offset
            stripped = (tok.content or "").strip()
            snippet = stripped.splitlines()[0][:60] if stripped else ""
            raise IngestionContractError(
                f"Raw HTML is not permitted by the ingestion contract "
                f"(line {line}, column 1): {snippet!r}",
                line=line,
                column=1,
            )
        if tok.type == "paragraph_open" and tok.map:
            src_idx = tok.map[0]
            src_line = lines[src_idx] if 0 <= src_idx < len(lines) else ""
            fence = _CONTAINER_FENCE_RE.match(src_line)
            if fence:
                line = src_idx + 1 + line_offset
                column = len(fence.group(1)) + 1
                raise IngestionContractError(
                    f"Unsupported container fence (line {line}, column {column}): "
                    f"{src_line.strip()[:60]!r} — no container registry is active; "
                    "container syntax fails fast instead of rendering as raw text",
                    line=line,
                    column=column,
                )
        if tok.type == "inline" and tok.children:
            for child in tok.children:
                if child.type != "html_inline":
                    continue
                base_line = (tok.map[0] if tok.map else 0) + 1 + line_offset
                content = tok.content or ""
                offset = content.find(child.content)
                if offset < 0:
                    offset = 0
                before = content[:offset]
                line = base_line + before.count("\n")
                column = len(before.rsplit("\n", 1)[-1]) + 1
                raise IngestionContractError(
                    f"Raw HTML is not permitted by the ingestion contract "
                    f"(line {line}, column {column}): {child.content[:60]!r}",
                    line=line,
                    column=column,
                )


def _parse_markdown_body_to_ir(
    markdown_text: str, default_lang: str, figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
    line_offset: int = 0,
    ade_typed: bool = False,
) -> DocumentIR:
    policy = validate_figure_policy(figure_policy)
    md = (
        MarkdownIt("commonmark")
        .enable("table")
        .use(dollarmath_plugin, allow_space=False, allow_digits=True)
        .use(sub_plugin)
        .use(superscript_plugin)
        .use(_underline_plugin)
    )
    tokens = md.parse(markdown_text)
    _lint_ingestion_contract(tokens, markdown_text, line_offset)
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
            if ade_typed:
                blocks.append(
                    MathBlockNode(
                        id=_deterministic_id("mth", block_counter, latex),
                        lang=default_lang,
                        latex=latex,
                    )
                )
            else:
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
            if lang_info in _LEGACY_FIGURE_LANGUAGES | _UNSUPPORTED_DIAGRAM_LANGUAGES | _registry_figure_languages():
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
            if ade_typed:
                blocks.append(
                    CodeBlockNode(
                        id=_deterministic_id("cod", block_counter, code_body),
                        lang=default_lang,
                        code=code_body,
                        language=lang_info or None,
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
                if ade_typed:
                    from uape_layout.design_engine_tokens import compute_proportional_column_widths

                    widths = compute_proportional_column_widths(headers, rows, col_count=col_count)
                else:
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

    if ade_typed:
        return _ade_postprocess_blocks(blocks, default_lang)
    return blocks


_CALLOUT_KINDS: Dict[str, str] = {
    "note": "note",
    "warning": "warning",
    "caution": "warning",
    "important": "warning",
    "info": "info",
    "tip": "tip",
    "hint": "tip",
    "example": "example",
    "definition": "definition",
    "theorem": "theorem",
    "గమనిక": "note",
    "హెచ్చరిక": "warning",
    "ఉదాహరణ": "example",
}

_CALLOUT_LEAD_RE = re.compile(
    r"^\s*(note|warning|caution|important|info|tip|hint|example|definition|theorem|గమనిక|హెచ్చరిక|ఉదాహరణ)(?:\s+\d+)?\s*:?\s*$",
    re.IGNORECASE,
)
_SOURCE_RE = re.compile(r"^\s*Source\s*:\s*(.+)$", re.IGNORECASE)
_MCQ_STEM_RE = re.compile(
    r"^\s*\[(Q\d+)\.(?:\s*\|\s*([a-z0-9_=-]+(?:\s*,\s*[a-z0-9_=-]+)*))?\]\s*(.*)$",
    re.IGNORECASE,
)
_MCQ_OPT_RE = re.compile(
    r"^\s*(?:\(([A-Za-z0-9\u0C05-\u0C14]+)\)|([A-Za-z0-9\u0C05-\u0C14]+)[).])\s*(.*)$"
)
_MCQ_PARA_OPT_RE = re.compile(
    r"^\s*(?:\(([A-Za-z0-9\u0C05-\u0C14]+)\)|([A-Za-z0-9\u0C05-\u0C14]+)\))\s*(.*)$"
)
_MCQ_ANS_RE = re.compile(
    r"^\s*(?:Ans|Answer|Correct\s+Answer|సరైన\s+సమాధానం|సమాధానం)\s*:\s*(.+)$",
    re.IGNORECASE,
)
_MCQ_EXPL_RE = re.compile(r"^\s*(?:Explanation|Solution|వివరణ)\s*:\s*(.*)$", re.IGNORECASE)
_NUMERIC_ANS_RE = re.compile(r"^[-+]?\d+(?:\.\d+)?$")
_NUMERIC_RANGE_RE = re.compile(
    r"^\s*([-+]?\d+(?:\.\d+)?)\s*(?:\.\.|to|-)\s*([-+]?\d+(?:\.\d+)?)(?:\s+([^\s]+))?\s*$"
)
_NUMERIC_PM_RE = re.compile(
    r"^\s*([-+]?\d+(?:\.\d+)?)\s*(?:\+/-|±)\s*([-+]?\d+(?:\.\d+)?)(?:\s+([^\s]+))?\s*$"
)
_MCQ_STMT_RE = re.compile(
    r"^\s*(Assertion\s*\(A\)|Reason\s*\(R\)|Statement\s+(?:I+|V|X|\d+)|[IVX]+|[0-9]+)\s*[:.]\s*(.+)$",
    re.IGNORECASE,
)
_MCQ_STIMULUS_RE = re.compile(
    r"^\s*(Passage|Case|Stimulus|Trend|Diagram)\s*:\s*(.+)$",
    re.IGNORECASE,
)
_MCQ_BOWTIE_RE = re.compile(
    r"^\s*(Condition|Actions|Parameters)\s*:\s*(.+)$",
    re.IGNORECASE,
)
_MCQ_SEQ_HDR_RE = re.compile(
    r"^\s*(Order|Sequence|Chronology|Word\s*Bank|Options\s*Bank)\s*:\s*(.*)$",
    re.IGNORECASE,
)
_MCQ_NEG_STEM_RE = re.compile(r"\b(?:NOT|EXCEPT|INCORRECT|FALSE)\b")
_MCQ_SELECT_N_RE = re.compile(r"\bselect\s+(?:any\s+|exactly\s+)?(\d+)\b", re.IGNORECASE)
_MCQ_DROPDOWN_RE = re.compile(r"\{\{([^}|]+\|[^}]+)\}\}")
_MCQ_BLANK_RE = re.compile(r"(\{\{blank\}\}|_{4,})")
_MCQ_HIGHLIGHT_RE = re.compile(r"==([^=]+)==")
_PROMO_HEADING_KEYWORDS = (
    "follow",
    "subscribe",
    "community",
    "updates",
    "telegram",
    "whatsapp",
    "youtube",
    "newsletter",
    "promotion",
    "promotions",
    "offers",
    "join us",
)
_BIB_HEADING_KEYWORDS = (
    "references",
    "bibliography",
    "further reading",
    "citations",
    "sources",
)


def _spans_plain_text(spans: Sequence[InlineNode]) -> str:
    parts: List[str] = []
    for s in spans:
        if isinstance(s, TextSpan):
            parts.append(s.text)
        else:
            parts.append(f"${s.latex}$")
    return "".join(parts)


def _strip_prefix_from_spans(spans: Sequence[InlineNode], char_count: int) -> List[InlineNode]:
    remaining = char_count
    out: List[InlineNode] = []
    for s in spans:
        if remaining <= 0:
            out.append(s)
            continue
        if isinstance(s, TextSpan):
            if len(s.text) <= remaining:
                remaining -= len(s.text)
            else:
                out.append(
                    TextSpan(
                        text=s.text[remaining:].lstrip() if remaining > 0 else s.text,
                        bold=s.bold,
                        italic=s.italic,
                        code=s.code,
                        sub=s.sub,
                        super=s.super,
                        underline=s.underline,
                        link=s.link,
                    )
                )
                remaining = 0
        else:
            out.append(s)
            remaining = 0
    return out


def _match_callout(spans: Sequence[InlineNode]) -> Optional[Tuple[str, str, List[InlineNode]]]:
    if not spans:
        return None
    first = spans[0]
    if not (isinstance(first, TextSpan) and first.bold):
        return None
    m = _CALLOUT_LEAD_RE.match(first.text)
    if not m:
        return None
    has_colon_in_bold = ":" in first.text
    rest = list(spans[1:])
    if not has_colon_in_bold:
        if not rest or not isinstance(rest[0], TextSpan) or not rest[0].text.lstrip().startswith(":"):
            return None
        colon_idx = rest[0].text.find(":")
        rest = _strip_prefix_from_spans(rest, colon_idx + 1)
    elif rest and isinstance(rest[0], TextSpan) and rest[0].text.startswith(" "):
        rest[0] = TextSpan(
            text=rest[0].text.lstrip(),
            bold=rest[0].bold,
            italic=rest[0].italic,
            code=rest[0].code,
            sub=rest[0].sub,
            super=rest[0].super,
            underline=rest[0].underline,
            link=rest[0].link,
        )
    raw_kind = m.group(1).lower()
    kind = _CALLOUT_KINDS.get(raw_kind, "note")
    title = first.text.strip().rstrip(":").strip()
    return kind, title, rest or [TextSpan(text="")]


def _parse_mcq_options(lst: ListNode) -> List[McqOption]:
    options: List[McqOption] = []
    for idx_opt, item_spans in enumerate(lst.items):
        plain = _spans_plain_text(item_spans)
        m = _MCQ_OPT_RE.match(plain)
        if m:
            label = (m.group(1) or m.group(2) or "").strip()
            prefix_len = len(m.group(0)) - len(m.group(3))
            content = _strip_prefix_from_spans(item_spans, prefix_len)
            options.append(McqOption(label=label, content=content or [TextSpan(text="")]))
        elif lst.ordered:
            options.append(McqOption(label=str(idx_opt + 1), content=list(item_spans)))
    return options


def _ade_postprocess_blocks(blocks: DocumentIR, default_lang: str) -> DocumentIR:
    out: DocumentIR = []
    i = 0
    n = len(blocks)

    while i < n:
        blk = blocks[i]

        # 1. Source attribution directly under a HeadingNode
        if (
            isinstance(blk, ParagraphNode)
            and out
            and isinstance(out[-1], HeadingNode)
            and _SOURCE_RE.match(_spans_plain_text(blk.spans))
        ):
            m = _SOURCE_RE.match(_spans_plain_text(blk.spans))
            assert m is not None
            prefix_len = len(m.group(0)) - len(m.group(1))
            out.append(
                SourceAttributionNode(
                    id=blk.id.replace("par_", "src_", 1),
                    lang=blk.lang,
                    spans=_strip_prefix_from_spans(blk.spans, prefix_len) or [TextSpan(text=m.group(1))],
                )
            )
            i += 1
            continue

        # 2. MCQ composite block ([Q<n>.] or [Q<n>. | typology])
        if isinstance(blk, ParagraphNode):
            stem_plain = _spans_plain_text(blk.spans)
            m_stem = _MCQ_STEM_RE.match(stem_plain)
            if m_stem:
                from uape_layout.mcq_typologies import get_typology_spec, resolve_legacy_kind

                q_num = m_stem.group(1)
                raw_tags = (m_stem.group(2) or "").strip()
                stem_body_plain = m_stem.group(3)
                prefix_len = len(m_stem.group(0)) - len(stem_body_plain)
                stem_spans = _strip_prefix_from_spans(blk.spans, prefix_len) or [TextSpan(text=stem_body_plain)]

                explicit_typology: Optional[str] = None
                explicit_spec: Dict[str, Any] = {}
                if raw_tags:
                    for tag in [t.strip().lower() for t in raw_tags.split(",") if t.strip()]:
                        if "=" in tag:
                            k, v = tag.split("=", 1)
                            k, v = k.strip(), v.strip()
                            if k == "typology":
                                explicit_typology = v
                            elif k == "select_n" and v.isdigit():
                                explicit_spec["select_n"] = int(v)
                                explicit_typology = explicit_typology or "select_n"
                            elif k == "unit":
                                explicit_spec["unit"] = v
                            elif k == "stimulus":
                                explicit_spec["stimulus_mode"] = v
                        else:
                            explicit_typology = tag

                j = i + 1
                statements: List[Dict[str, str]] = []
                bowtie_data: Dict[str, List[str]] = {}
                sequence_items: List[str] = []
                word_bank: List[str] = []
                left_items: List[str] = []
                right_items: List[str] = []
                matrix_headers: List[str] = []
                matrix_rows: List[List[str]] = []
                stimulus_info: Optional[Dict[str, Any]] = None
                stem_blocks: List[Dict[str, Any]] = []

                def _has_later_options(idx_start: int) -> bool:
                    k = idx_start
                    while k < n:
                        cand = blocks[k]
                        if isinstance(cand, ListNode):
                            return bool(_parse_mcq_options(cand))
                        if isinstance(cand, ParagraphNode):
                            c_plain = _spans_plain_text(cand.spans).strip()
                            if _MCQ_PARA_OPT_RE.match(c_plain):
                                return True
                            if _MCQ_STEM_RE.match(c_plain) or _MCQ_ANS_RE.match(c_plain) or _SOURCE_RE.match(c_plain):
                                return False
                            k += 1
                            continue
                        if isinstance(cand, (TableNode, ImageNode)):
                            k += 1
                            continue
                        return False
                    return False

                # Universal stem-to-option rule: consume all stem blocks until the first option, Ans:, next [Q<n>.], heading, or source.
                while j < n:
                    nxt = blocks[j]
                    if isinstance(nxt, ParagraphNode):
                        p_plain = _spans_plain_text(nxt.spans).strip()
                        if (
                            _MCQ_STEM_RE.match(p_plain)
                            or _MCQ_ANS_RE.match(p_plain)
                            or _MCQ_PARA_OPT_RE.match(p_plain)
                            or _SOURCE_RE.match(p_plain)
                            or _match_callout(nxt.spans)
                        ):
                            break
                        m_stim = _MCQ_STIMULUS_RE.match(p_plain)
                        if m_stim:
                            stim_prefix = len(m_stim.group(0)) - len(m_stim.group(2))
                            stim_spans = _strip_prefix_from_spans(nxt.spans, stim_prefix) or [TextSpan(text=m_stim.group(2).strip())]
                            stimulus_info = {
                                "mode": explicit_spec.pop("stimulus_mode", m_stim.group(1).lower()),
                                "body": m_stim.group(2).strip(),
                                "spans": [s.model_dump() for s in stim_spans],
                            }
                            j += 1
                            continue
                        m_bt = _MCQ_BOWTIE_RE.match(p_plain)
                        if m_bt:
                            slot = m_bt.group(1).lower()
                            vals = [x.strip() for x in m_bt.group(2).split(";") if x.strip()]
                            if len(vals) == 1 and "," in vals[0]:
                                vals = [x.strip() for x in vals[0].split(",") if x.strip()]
                            bowtie_data[slot] = vals
                            j += 1
                            continue
                        m_seq = _MCQ_SEQ_HDR_RE.match(p_plain)
                        if m_seq:
                            hdr_kind = m_seq.group(1).lower()
                            inline_vals = [x.strip() for x in m_seq.group(2).split(",") if x.strip()]
                            if "bank" in hdr_kind:
                                word_bank.extend(inline_vals)
                            else:
                                sequence_items.extend(inline_vals)
                            j += 1
                            if j < n and isinstance(blocks[j], ListNode) and not _parse_mcq_options(blocks[j]):
                                list_vals = [_spans_plain_text(it).strip() for it in blocks[j].items]
                                if "bank" in hdr_kind:
                                    word_bank.extend(list_vals)
                                else:
                                    sequence_items.extend(list_vals)
                                j += 1
                            continue
                        m_stmt = _MCQ_STMT_RE.match(p_plain)
                        if m_stmt:
                            stmt_prefix = len(m_stmt.group(0)) - len(m_stmt.group(2))
                            stmt_spans = _strip_prefix_from_spans(nxt.spans, stmt_prefix) or [TextSpan(text=m_stmt.group(2).strip())]
                            statements.append({
                                "label": m_stmt.group(1).strip(),
                                "text": m_stmt.group(2).strip(),
                                "spans": [s.model_dump() for s in stmt_spans],
                            })
                            j += 1
                            continue
                        # General stem paragraph (e.g. subject line, passage, question prompt, series)
                        stem_blocks.append({
                            "type": "paragraph",
                            "spans": [s.model_dump() for s in nxt.spans],
                        })
                        j += 1
                        continue
                    elif isinstance(nxt, TableNode):
                        def _cell_text(cell: Any) -> str:
                            if hasattr(cell, "spans"):
                                return _spans_plain_text(cell.spans).strip()
                            return str(cell).strip()

                        if len(nxt.headers) == 2 and not stem_blocks:
                            left_items = [_cell_text(r[0]) if len(r) > 0 else "" for r in nxt.rows]
                            right_items = [_cell_text(r[1]) if len(r) > 1 else "" for r in nxt.rows]
                            matrix_headers = [_cell_text(h) for h in nxt.headers]
                        elif explicit_typology in ("multiple_tf", "matrix_match", "matrix_choice", "matrix_response", "multi_response_group"):
                            matrix_headers = [_cell_text(h) for h in nxt.headers]
                            matrix_rows = [[_cell_text(c) for c in r] for r in nxt.rows]
                        else:
                            stem_blocks.append({
                                "type": "table",
                                "headers": [_cell_text(h) for h in nxt.headers],
                                "rows": [[_cell_text(c) for c in r] for r in nxt.rows],
                            })
                        j += 1
                        continue
                    elif isinstance(nxt, ListNode):
                        if (
                            explicit_typology in ("multi_statement", "complex_k", "multiple_tf")
                            and not statements
                            and _has_later_options(j + 1)
                        ):
                            statements = [
                                {"label": str(idx_s + 1), "text": _spans_plain_text(it).strip()}
                                for idx_s, it in enumerate(nxt.items)
                            ]
                            j += 1
                            continue
                        # If this list is followed by the real options (e.g. 1..4 statements before A..D options), treat as stem list
                        if nxt.ordered and _has_later_options(j + 1):
                            stem_blocks.append({
                                "type": "list",
                                "ordered": True,
                                "items": [[s.model_dump() for s in it] for it in nxt.items],
                            })
                            j += 1
                            continue
                        parsed_peek = _parse_mcq_options(nxt)
                        if parsed_peek:
                            break
                        if explicit_typology in ("order_sequence", "associate_pair") and not sequence_items:
                            sequence_items = [_spans_plain_text(it).strip() for it in nxt.items]
                            j += 1
                            continue
                        if explicit_typology in ("multi_statement", "complex_k", "multiple_tf") and not statements:
                            statements = [
                                {"label": str(idx_s + 1), "text": _spans_plain_text(it).strip()}
                                for idx_s, it in enumerate(nxt.items)
                            ]
                            j += 1
                            continue
                        stem_blocks.append({
                            "type": "list",
                            "ordered": bool(nxt.ordered),
                            "items": [[s.model_dump() for s in it] for it in nxt.items],
                        })
                        j += 1
                        continue
                    elif isinstance(nxt, ImageNode) and _has_later_options(j + 1):
                        stem_blocks.append({
                            "type": "image",
                            "asset_rel_path": nxt.asset_rel_path,
                            "caption": nxt.caption,
                            "width_pt": float(nxt.width_pt),
                        })
                        j += 1
                        continue
                    else:
                        break

                options: List[McqOption] = []
                if j < n and isinstance(blocks[j], ListNode):
                    parsed_opts = _parse_mcq_options(blocks[j])
                    if parsed_opts:
                        options = parsed_opts
                        j += 1
                elif j < n and isinstance(blocks[j], ParagraphNode):
                    while j < n and isinstance(blocks[j], ParagraphNode):
                        opt_plain = _spans_plain_text(blocks[j].spans)
                        m_opt = _MCQ_PARA_OPT_RE.match(opt_plain)
                        if not m_opt:
                            break
                        # Check if a single ParagraphNode contains multiple options separated by softbreaks (TextSpan(' '))
                        blk_spans = list(blocks[j].spans)
                        split_groups: List[List[InlineNode]] = [[]]
                        for idx_sp, sp in enumerate(blk_spans):
                            if (
                                getattr(sp, "kind", None) == "text"
                                and sp.text == " "
                                and idx_sp + 1 < len(blk_spans)
                                and getattr(blk_spans[idx_sp + 1], "kind", None) == "text"
                                and _MCQ_PARA_OPT_RE.match(blk_spans[idx_sp + 1].text)
                                and split_groups[-1]
                            ):
                                split_groups.append([])
                                continue
                            split_groups[-1].append(sp)

                        for grp_spans in split_groups:
                            grp_plain = _spans_plain_text(grp_spans)
                            m_grp = _MCQ_PARA_OPT_RE.match(grp_plain)
                            if m_grp:
                                label = (m_grp.group(1) or m_grp.group(2) or "").strip()
                                opt_prefix = len(m_grp.group(0)) - len(m_grp.group(3))
                                opt_spans = _strip_prefix_from_spans(grp_spans, opt_prefix) or [TextSpan(text=m_grp.group(3).strip())]
                                options.append(McqOption(label=label, content=opt_spans))
                        j += 1

                answers: List[str] = []
                if j < n and isinstance(blocks[j], ParagraphNode):
                    ans_plain = _spans_plain_text(blocks[j].spans)
                    m_ans = _MCQ_ANS_RE.match(ans_plain)
                    if m_ans:
                        raw_ans = m_ans.group(1).strip()
                        if options:
                            opt_label_map = {o.label.strip().upper(): o.label.strip() for o in options if o.label.strip()}
                            m_single_dec = re.match(
                                r"^\s*(?:\(([A-Za-z0-9\u0C05-\u0C14]+)\)|([A-Za-z0-9\u0C05-\u0C14]+)[).](?:\s+.*)?)\s*$",
                                raw_ans,
                            )
                            if m_single_dec:
                                cand_lbl = (m_single_dec.group(1) or m_single_dec.group(2) or "").strip()
                                if cand_lbl.upper() in opt_label_map:
                                    answers = [opt_label_map[cand_lbl.upper()]]
                            if not answers:
                                norm_answers: List[str] = []
                                for tok in [a.strip() for a in raw_ans.split(",") if a.strip()]:
                                    m_tok = re.match(
                                        r"^\s*(?:\(([A-Za-z0-9\u0C05-\u0C14]+)\)|([A-Za-z0-9\u0C05-\u0C14]+)[).](?:\s+.*)?)\s*$",
                                        tok,
                                    )
                                    if m_tok:
                                        lbl = (m_tok.group(1) or m_tok.group(2) or "").strip()
                                        if lbl.upper() in opt_label_map:
                                            norm_answers.append(opt_label_map[lbl.upper()])
                                            continue
                                    norm_answers.append(tok)
                                answers = norm_answers
                        else:
                            answers = [raw_ans]
                        j += 1

                explanation: List[List[InlineNode]] = []
                while j < n and answers:
                    exp_blk = blocks[j]
                    if isinstance(exp_blk, ParagraphNode):
                        exp_plain = _spans_plain_text(exp_blk.spans)
                        is_other_construct = bool(
                            _MCQ_STEM_RE.match(exp_plain)
                            or _MCQ_ANS_RE.match(exp_plain)
                            or _MCQ_PARA_OPT_RE.match(exp_plain)
                            or _SOURCE_RE.match(exp_plain)
                            or _match_callout(exp_blk.spans)
                        )
                        if is_other_construct:
                            break
                        m_exp = _MCQ_EXPL_RE.match(exp_plain)
                        if m_exp:
                            exp_prefix = len(m_exp.group(0)) - len(m_exp.group(1))
                            exp_spans = _strip_prefix_from_spans(exp_blk.spans, exp_prefix)
                            if exp_spans:
                                explanation.append(exp_spans)
                            elif m_exp.group(1).strip():
                                explanation.append([TextSpan(text=m_exp.group(1).strip())])
                        else:
                            explanation.append(list(exp_blk.spans))
                        j += 1
                    elif isinstance(exp_blk, ListNode) and explanation:
                        for idx_it, it in enumerate(exp_blk.items):
                            prefix = f"{idx_it + 1}. " if exp_blk.ordered else "• "
                            explanation.append([TextSpan(text=prefix), *list(it)])
                        j += 1
                    else:
                        break

                # Build structured spec only when typology features are present
                spec: Dict[str, Any] = dict(explicit_spec)
                if stem_blocks:
                    spec["stem_blocks"] = stem_blocks
                if stimulus_info:
                    spec["stimulus"] = stimulus_info
                if statements:
                    spec["statements"] = statements
                if bowtie_data:
                    spec["bowtie"] = bowtie_data
                if sequence_items:
                    spec["sequence_items"] = sequence_items
                if word_bank:
                    spec["word_bank"] = word_bank
                if left_items or right_items:
                    spec["left_items"] = left_items
                    spec["right_items"] = right_items
                    if matrix_headers:
                        spec["matrix_headers"] = matrix_headers
                elif matrix_rows:
                    spec["matrix_headers"] = matrix_headers
                    spec["matrix_rows"] = matrix_rows

                dropdowns = _MCQ_DROPDOWN_RE.findall(stem_body_plain)
                blanks = _MCQ_BLANK_RE.findall(stem_body_plain)
                highlights = _MCQ_HIGHLIGHT_RE.findall(stem_body_plain)
                if dropdowns:
                    spec["dropdowns"] = [[o.strip() for o in d.split("|")] for d in dropdowns]
                if blanks:
                    spec["blanks"] = len(blanks)
                if highlights:
                    spec["highlights"] = highlights

                if dropdowns or blanks or highlights:
                    formatted_spans: List[InlineNode] = []
                    for sp in stem_spans:
                        if getattr(sp, "kind", None) == "text":
                            txt = sp.text
                            txt = _MCQ_BLANK_RE.sub("________", txt)
                            txt = _MCQ_DROPDOWN_RE.sub(
                                lambda m: "[" + " / ".join(o.strip() for o in m.group(1).split("|")) + "]",
                                txt,
                            )
                            parts = _MCQ_HIGHLIGHT_RE.split(txt)
                            if len(parts) > 1:
                                for idx_p, part in enumerate(parts):
                                    if not part:
                                        continue
                                    if idx_p % 2 == 1:
                                        formatted_spans.append(sp.model_copy(update={"text": part, "bold": True, "underline": True}))
                                    else:
                                        formatted_spans.append(sp.model_copy(update={"text": part}))
                            else:
                                formatted_spans.append(sp.model_copy(update={"text": txt}))
                        else:
                            formatted_spans.append(sp)
                    stem_spans = formatted_spans

                # Detect numerical range / tolerance
                if not options and len(answers) == 1:
                    m_rng = _NUMERIC_RANGE_RE.match(answers[0])
                    m_pm = _NUMERIC_PM_RE.match(answers[0])
                    if m_rng:
                        spec["num_min"] = float(m_rng.group(1))
                        spec["num_max"] = float(m_rng.group(2))
                        if m_rng.group(3):
                            spec["unit"] = m_rng.group(3)
                    elif m_pm:
                        center, tol = float(m_pm.group(1)), float(m_pm.group(2))
                        spec["num_min"] = round(center - tol, 6)
                        spec["num_max"] = round(center + tol, 6)
                        if m_pm.group(3):
                            spec["unit"] = m_pm.group(3)

                # Detect Select-N or Negative-Stem cues
                m_seln = _MCQ_SELECT_N_RE.search(stem_body_plain)
                if m_seln and "select_n" not in spec:
                    spec["select_n"] = int(m_seln.group(1))
                if _MCQ_NEG_STEM_RE.search(stem_body_plain):
                    spec["negative_cue"] = True

                # Infer typology if not explicitly tagged (leave None for classic single/multi/numerical)
                typology = explicit_typology
                if typology is None:
                    if bowtie_data:
                        typology = "bowtie"
                    elif "num_min" in spec and "num_max" in spec:
                        typology = "numerical_range"
                    elif dropdowns:
                        typology = "cloze_dropdown"
                    elif blanks:
                        typology = "cloze_blank"
                    elif highlights:
                        typology = "highlight_text"
                    elif sequence_items:
                        typology = "order_sequence"
                    elif left_items and right_items:
                        typology = "match_list"
                    elif matrix_rows:
                        typology = "matrix_match"
                    elif statements:
                        labels_low = " ".join(s["label"].lower() for s in statements)
                        if "assertion" in labels_low and "reason" in labels_low:
                            typology = "assertion_reason"
                        elif len(statements) == 2:
                            typology = "statement_pair"
                        else:
                            typology = "multi_statement"
                    elif "select_n" in spec and options:
                        typology = "select_n"
                    elif spec.get("negative_cue") and options:
                        typology = "negative_stem"

                if typology is not None:
                    tspec = get_typology_spec(typology)
                    if tspec is not None:
                        spec.setdefault("family", tspec.family)
                        spec.setdefault("display_label", tspec.display_label)
                    mcq_kind = resolve_legacy_kind(typology)
                else:
                    if not options and len(answers) == 1 and _NUMERIC_ANS_RE.match(answers[0]):
                        mcq_kind = "numerical"
                    elif len(answers) > 1:
                        mcq_kind = "multi"
                    else:
                        mcq_kind = "single"

                mcq_node = McqNode(
                    id=blk.id.replace("par_", "mcq_", 1),
                    lang=blk.lang,
                    kind=mcq_kind,
                    question_number=q_num,
                    stem=stem_spans,
                    options=options,
                    answers=answers,
                    explanation=explanation,
                    typology=typology,
                    spec=spec or None,
                )
                validate_mcq(mcq_node)
                out.append(mcq_node)
                i = j
                continue

        # 3. Authored Callout (**Note:**, **Warning:**, **Tip:**, **గమనిక:**, etc.)
        if isinstance(blk, ParagraphNode):
            callout_match = _match_callout(blk.spans)
            if callout_match is not None:
                c_kind, c_title, c_spans = callout_match
                out.append(
                    CalloutNode(
                        id=blk.id.replace("par_", "cal_", 1),
                        lang=blk.lang,
                        kind=c_kind,  # type: ignore[arg-type]
                        title=c_title,
                        spans=c_spans,
                    )
                )
                i += 1
                continue

        # 4. End-of-document Promotion section (explicitly excluding References/Bibliography)
        if isinstance(blk, HeadingNode) and i + 1 < n:
            hdg_text = _spans_plain_text(blk.spans).strip()
            hdg_lower = hdg_text.lower()
            is_bib = any(kw in hdg_lower for kw in _BIB_HEADING_KEYWORDS)
            is_promo = any(kw in hdg_lower for kw in _PROMO_HEADING_KEYWORDS)
            if is_promo and not is_bib:
                j = i + 1
                promo_items: List[List[InlineNode]] = []
                while j < n:
                    cand = blocks[j]
                    if isinstance(cand, ListNode):
                        if any(isinstance(sp, TextSpan) and bool(sp.link) for it in cand.items for sp in it):
                            promo_items.extend([list(it) for it in cand.items])
                            j += 1
                            continue
                        break
                    if isinstance(cand, ParagraphNode):
                        if any(isinstance(sp, TextSpan) and bool(sp.link) for sp in cand.spans):
                            promo_items.append(list(cand.spans))
                            j += 1
                            continue
                        break
                    break
                if promo_items and j == n:
                    out.append(
                        PromotionNode(
                            id=blk.id.replace("hdg_", "prm_", 1),
                            lang=blk.lang,
                            heading=hdg_text,
                            links=promo_items,
                        )
                    )
                    i = j
                    continue

        out.append(blk)
        i += 1

    return out


def parse_markdown_to_ir(
    markdown_text: str, default_lang: str = "en", figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
    ade_typed: bool = False,
    normalize_whitespace: bool = False,
) -> DocumentIR:
    """Parse Markdown to blocks, stripping front matter and preserving the list API.

    `python-stem` fences become StemPlotNode; `fletcher` and `vega-lite` fences
    become inline SVG ImageNode assets. Pass figure_font_paths for non-system fonts.
    `auto` degrades runtime errors; `strict` raises all errors; `diagnostic` also
    degrades malformed/unsupported input without exposing raw source to readers.
    Pass `ade_typed=True` to opt into ADE-1.0.0 typed nodes (Phase 2).

    Document-level contract lints always block regardless of figure policy:
    raw HTML and `:::` container-fence lines raise `IngestionContractError`
    with absolute line/column coordinates (no silent raw-text fallback).
    """
    source = markdown_text
    if normalize_whitespace:
        from uape_layout.whitespace import normalize_markdown_whitespace

        source = normalize_markdown_whitespace(source)
    body, _, line_offset = _split_front_matter(source)
    blocks = _parse_markdown_body_to_ir(
        body, default_lang, figure_font_paths, figure_policy,
        line_offset=line_offset, ade_typed=ade_typed,
    )
    if normalize_whitespace:
        from uape_layout.whitespace import normalize_ir_whitespace

        blocks = normalize_ir_whitespace(blocks)
    return blocks


def parse_markdown_to_manifest(
    markdown_text: str,
    default_lang: Optional[str] = None,
    figure_font_paths: Optional[Sequence[Path]] = None,
    figure_policy: FigurePolicy = "auto",
    ade_typed: bool = False,
    normalize_whitespace: bool = False,
) -> DocumentManifest:
    """Parse Markdown and leading YAML metadata into a validated DocumentManifest.

    `figure_font_paths` supplies fonts for declarative SVG labels; it may also
    be configured with the UAPE_FONT_PATHS environment variable.
    Pass `ade_typed=True` to opt into ADE-1.0.0 typed nodes (Phase 2).

    Document-level contract lints always block regardless of figure policy:
    raw HTML and `:::` container-fence lines raise `IngestionContractError`
    with absolute line/column coordinates (no silent raw-text fallback).
    """
    source = markdown_text
    if normalize_whitespace:
        from uape_layout.whitespace import normalize_markdown_whitespace

        source = normalize_markdown_whitespace(source)
    body, metadata, line_offset = _split_front_matter(source)
    fields = _manifest_fields(metadata)
    if default_lang is not None:
        fields["default_lang"] = default_lang
    blocks = _parse_markdown_body_to_ir(
        body, fields.get("default_lang", "en"), figure_font_paths, figure_policy,
        line_offset=line_offset, ade_typed=ade_typed,
    )
    if normalize_whitespace:
        from uape_layout.whitespace import normalize_ir_whitespace

        blocks = normalize_ir_whitespace(blocks)
    return DocumentManifest(blocks=blocks, **fields)
