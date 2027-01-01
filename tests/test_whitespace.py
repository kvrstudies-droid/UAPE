"""Tests for unified whitespace normalization, margin collapsing, and PDF audit."""

from __future__ import annotations

import typst

from uape_layout.parsers.markdown_parser import parse_markdown_to_ir
from uape_layout.schema import (
    CalloutNode,
    CodeBlockNode,
    HeadingNode,
    MathBlockNode,
    MathSpan,
    McqNode,
    McqOption,
    ParagraphNode,
    TableCell,
    TableNode,
    TextSpan,
)
from uape_layout.whitespace import (
    audit_pdf_whitespace,
    collapse_block_gaps,
    normalize_inline_spans,
    normalize_ir_whitespace,
    normalize_markdown_whitespace,
    normalize_prose_text,
)


def test_normalize_prose_text_preserves_telugu_joiners_and_nbsp() -> None:
    # Preserves ZWJ (\u200d), ZWNJ (\u200c), and NBSP (\u00a0)
    raw = "తెలుగు\u200dక్ష  మరియు\u200cపదం\u00a012\u00a0V\u2003\t\u200b\ufeffend"
    assert normalize_prose_text(raw) == "తెలుగు\u200dక్ష మరియు\u200cపదం\u00a012\u00a0V end"


def test_normalize_markdown_whitespace_protects_yaml_code_math_and_hard_breaks() -> None:
    src = (
        "---\r\n"
        'document_title: "Test   Title"\r\n'
        "---\r\n\r\n\r\n"
        "# Heading   \n\n\n\n"
        "First   line  \n"
        "Second line with `a   b` and $x   +   y$ and trailing space. \n\n\n"
        "```python\n"
        "x   =   1\n\n\n"
        "y = 2\n"
        "```\n\n\n"
        "$$\n"
        "a   +   b\n\n\n"
        "c\n"
        "$$\n\n\n"
    )
    out = normalize_markdown_whitespace(src)
    assert 'document_title: "Test   Title"' in out
    assert "# Heading\n\n" in out
    assert "First line  \n" in out
    assert "Second line with `a   b` and $x   +   y$ and trailing space.\n" in out
    assert "```python\nx   =   1\n\n\ny = 2\n```" in out
    assert "$$\na   +   b\n\n\nc\n$$" in out
    assert "\n\n\n# Heading" not in out


def test_normalize_inline_spans_collapses_boundaries_and_trims_edges() -> None:
    spans = [
        TextSpan(text="  Hello   "),
        TextSpan(text="  world  ", bold=True),
        TextSpan(text="  code  here  ", code=True),
        MathSpan(latex="a  +  b"),
        TextSpan(text="  end.   "),
    ]
    norm = normalize_inline_spans(spans)
    assert [s.text if isinstance(s, TextSpan) else s.latex for s in norm] == [
        "Hello ",
        "world ",
        "  code  here  ",
        "a  +  b",
        " end.",
    ]


def test_normalize_ir_whitespace_preserves_code_and_math_blocks() -> None:
    blocks = [
        HeadingNode(id="h1", spans=[TextSpan(text="  Title   Here  ")], level=1),
        ParagraphNode(id="p1", spans=[TextSpan(text="  One  "), TextSpan(text="  two  ")]),
        CodeBlockNode(id="c1", code="def f():\n\n\n    return   1\n", language="python"),
        MathBlockNode(id="m1", latex="x   =   1"),
        CalloutNode(id="cal1", kind="note", spans=[TextSpan(text="  Note   body  ")]),
        TableNode(
            id="t1",
            headers=[TableCell(spans=[TextSpan(text="  Col   A  ")], is_header=True)],
            rows=[[TableCell(spans=[TextSpan(text="  Val   1  ")])]],
            column_widths=[1.0],
        ),
        McqNode(
            id="q1",
            question_number="1",
            stem=[TextSpan(text="  Question   stem?  ")],
            options=[McqOption(label="A", content=[TextSpan(text="  Opt   A  ")])],
            answers=["A"],
            explanation=[[TextSpan(text="  Because   yes.  ")]],
        ),
    ]
    norm = normalize_ir_whitespace(blocks)
    assert norm[0].spans[0].text == "Title Here"
    assert [s.text for s in norm[1].spans] == ["One ", "two"]
    assert norm[2].code == "def f():\n\n\n    return   1\n"
    assert norm[3].latex == "x   =   1"
    assert norm[4].spans[0].text == "Note body"
    assert norm[5].headers[0].spans[0].text == "Col A"
    assert norm[5].rows[0][0].spans[0].text == "Val 1"
    assert norm[6].stem[0].text == "Question stem?"
    assert norm[6].options[0].content[0].text == "Opt A"
    assert norm[6].explanation[0][0].text == "Because yes."


def test_normalize_markdown_roundtrip_parses_cleanly() -> None:
    raw = "#  Hello   World\n\n\n\nFirst   paragraph.\n\n\n-   Item  1\n-   Item  2\n\n"
    blocks = normalize_ir_whitespace(parse_markdown_to_ir(normalize_markdown_whitespace(raw)))
    assert len(blocks) == 3
    assert blocks[0].spans[0].text == "Hello World"
    assert blocks[1].spans[0].text == "First paragraph."


def test_collapse_block_gaps_applies_margin_collapsing_and_sticky_tightening() -> None:
    gaps = collapse_block_gaps(["heading", "callout", "paragraph", "table", "paragraph"])
    # heading->callout: max(6.0, 8.0) * 0.65 = 5.2
    # callout->paragraph: max(10.0, 6.0) = 10.0
    # paragraph->table: max(8.0, 10.0) = 10.0
    # trailing paragraph: 0.0
    assert gaps == [5.2, 10.0, 10.0, 10.0, 0.0]
    assert collapse_block_gaps([]) == []


def test_audit_pdf_whitespace_detects_trailing_sparse_page_and_voids() -> None:
    clean_pdf = typst.compile(
        b'#set page(paper: "a6", margin: 12pt)\n' + b"#lorem(30)\n\n" * 4,
        font_paths=["fonts"],
        ignore_system_fonts=True,
    )
    clean_audit = audit_pdf_whitespace(clean_pdf)
    assert clean_audit.trailing_sparse_page is False
    assert clean_audit.excessive_voids == []
    assert clean_audit.stray_invisible_chars == 0
    assert clean_audit.double_space_leaks == 0

    sparse_pdf = typst.compile(
        b'#set page(paper: "a4", margin: 20mm)\n'
        b"#lorem(40)\n#v(80pt)\n#lorem(20)\n#pagebreak()\nOrphan line.\n",
        font_paths=["fonts"],
        ignore_system_fonts=True,
    )
    sparse_audit = audit_pdf_whitespace(sparse_pdf)
    assert sparse_audit.page_count == 2
    assert sparse_audit.trailing_sparse_page is True
    assert 1 in sparse_audit.underfull_pages
    assert any(page == 1 and gap > 49.5 for page, gap in sparse_audit.excessive_voids)
