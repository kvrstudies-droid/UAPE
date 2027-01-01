"""Tests for unified whitespace normalization, margin collapsing, and PDF audit."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st
import pytest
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
from uape_layout.design_engine_geometry import resolve_page_geometry
from uape_layout.whitespace import (
    BlockPlacementInput,
    audit_pdf_whitespace,
    collapse_block_gaps,
    normalize_inline_spans,
    normalize_ir_whitespace,
    normalize_markdown_whitespace,
    normalize_prose_text,
    plan_remaining_whitespace,
)


def test_normalize_prose_text_preserves_telugu_joiners_and_nbsp() -> None:
    # Preserves ZWJ (\u200d), ZWNJ (\u200c), ZWSP (\u200b, UAX #14), and NBSP (\u00a0); strips BOM (\ufeff)
    raw = "తెలుగు\u200dక్ష  మరియు\u200cపదం\u00a012\u00a0V\u200bbreak\u2003\t\ufeffend"
    assert normalize_prose_text(raw) == "తెలుగు\u200dక్ష మరియు\u200cపదం\u00a012\u00a0V\u200bbreak end"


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


def test_plan_remaining_whitespace_forward_and_reverse_orchestration() -> None:
    geo = resolve_page_geometry("a4")
    # 1) Trailing 15pt spill across 10 paragraphs -> gap slack pulls it back onto page 1.
    blocks = [
        BlockPlacementInput(
            block_id=f"p{i}",
            role="paragraph",
            height_pt=62.0,
            width_pt=geo.usable_w_pt,
            breakable=True,
        )
        for i in range(10)
    ] + [
        BlockPlacementInput(
            block_id="p_last",
            role="paragraph",
            height_pt=14.0,
            width_pt=geo.usable_w_pt,
            breakable=True,
        )
    ]
    plan = plan_remaining_whitespace(blocks, geo)
    assert len(plan.pages) == 2
    assert plan.trailing_spill_pt == 14.0
    assert 0.65 <= plan.recommended_gap_scale < 1.0

    # 2) Unbreakable table leaving >25% void + narrow image eligible for contour wrap.
    mixed = [
        BlockPlacementInput(
            block_id="img1",
            role="image",
            height_pt=180.0,
            width_pt=220.0,
            breakable=False,
        ),
        BlockPlacementInput(
            block_id="p_mid",
            role="paragraph",
            height_pt=220.0,
            width_pt=geo.usable_w_pt,
            breakable=True,
        ),
        BlockPlacementInput(
            block_id="tbl1",
            role="table",
            height_pt=350.0,
            width_pt=geo.usable_w_pt,
            breakable=False,
        ),
    ]
    mixed_plan = plan_remaining_whitespace(mixed, geo)
    assert "img1" in mixed_plan.contour_wrap_candidates
    assert "tbl1" in mixed_plan.split_candidates
    assert mixed_plan.pages[0].triggered_by_unbreakable_block == "tbl1"


def test_truth_mode_edge_cases_nested_list_void_fill_and_sticky_heading() -> None:
    # 1) Nested list indentation is preserved (CommonMark 0.31.2)
    nested = "- Parent\n    - Nested   child\n        - Deep   child\n"
    assert normalize_markdown_whitespace(nested) == "- Parent\n    - Nested child\n        - Deep child\n"

    # 2) Header + 550pt void + Footer reports true occupied fill_ratio (< 0.10), not span_h
    void_pdf = typst.compile(
        b'#set page(paper: "a4", margin: 20mm)\nHeader line\n#v(550pt)\nFooter line\n',
        font_paths=["fonts"],
        ignore_system_fonts=True,
    )
    void_audit = audit_pdf_whitespace(void_pdf)
    assert void_audit.page_fill_ratios[0] < 0.10
    assert any(p == 1 and g > 500.0 for p, g in void_audit.excessive_voids)

    # 3) Sticky heading moves to page 2 with its following block when the pair doesn't fit
    geo = resolve_page_geometry("a4")
    sticky_blocks = [
        BlockPlacementInput(block_id="p1", role="paragraph", height_pt=geo.usable_h_pt - 50.0, width_pt=geo.usable_w_pt),
        BlockPlacementInput(block_id="h2", role="heading", height_pt=24.0, width_pt=geo.usable_w_pt),
        BlockPlacementInput(block_id="p2", role="paragraph", height_pt=80.0, width_pt=geo.usable_w_pt),
    ]
    sticky_plan = plan_remaining_whitespace(sticky_blocks, geo)
    assert len(sticky_plan.pages) == 2
    assert sticky_plan.pages[0].remaining_h_pt == 36.0


def test_escaped_currency_indented_code_and_empty_paragraph_handling() -> None:
    md = "Price is \\$100   and   \\$200.\n\n    x   =   1\n    y   =   2\n"
    norm_md = normalize_markdown_whitespace(md)
    assert "Price is \\$100 and \\$200.\n" in norm_md
    assert "    x   =   1\n    y   =   2\n" in norm_md

    blocks = [
        ParagraphNode(id="empty_p", spans=[TextSpan(text="   \t  ")]),
        ParagraphNode(id="real_p", spans=[TextSpan(text="  Keep   me  ")]),
    ]
    norm_ir = normalize_ir_whitespace(blocks)
    assert [b.id for b in norm_ir] == ["real_p"]
    assert norm_ir[0].spans[0].text == "Keep me"


def test_audit_pdf_whitespace_ignores_monospace_code_blocks_and_validates_inputs() -> None:
    pdf_with_code = typst.compile(
        b'#set page(paper: "a4", margin: 20mm)\n'
        b'#set text(font: "Noto Serif Telugu", size: 11pt)\n'
        b'Prose paragraph with normal spacing.\n\n'
        b'#raw("def   foo():\\n    return   1", block: true)\n',
        font_paths=["fonts"],
        ignore_system_fonts=True,
    )
    audit = audit_pdf_whitespace(pdf_with_code)
    assert audit.double_space_leaks == 0
    assert audit.stray_invisible_chars == 0

    geo = resolve_page_geometry("a4")
    with pytest.raises(ValueError, match="negative dimensions"):
        plan_remaining_whitespace(
            [BlockPlacementInput(block_id="bad", role="paragraph", height_pt=-1.0, width_pt=100.0)],
            geo,
        )


@settings(max_examples=40)
@given(
    raw=st.text(
        alphabet=st.sampled_from(
            list("abcxyz \t\n\r#$`~^+-|0123456789అఆఇఈకగచజతదనపమయరలవశషసహ\u0c4d\u0c3f\u0c41\u200d\u200c\u200b\u00a0\u2003\ufeff")
        ),
        min_size=0,
        max_size=120,
    )
)
def test_whitespace_normalization_is_idempotent_and_preserves_telugu_joiners(raw: str) -> None:
    p1 = normalize_prose_text(raw)
    p2 = normalize_prose_text(p1)
    assert p1 == p2
    assert "\ufeff" not in p1
    for ch in ("\u200d", "\u200c", "\u200b", "\u00a0"):
        assert raw.count(ch) == p1.count(ch)

    m1 = normalize_markdown_whitespace(raw)
    m2 = normalize_markdown_whitespace(m1)
    assert m1 == m2


def test_opt_in_whitespace_integration_across_parser_renderer_and_cli(tmp_path) -> None:
    import subprocess
    import sys

    from typst_renderer import TypstMasterRenderer
    from uape_layout.parsers.markdown_parser import parse_markdown_to_manifest
    from uape_layout.stage3_processor import Stage3BatchResult

    md = (
        "---\n"
        'document_title: "Whitespace Integration"\n'
        "language_mode: te-IN\n"
        "---\n\n\n\n"
        "# శీర్షిక   \n\n\n"
        "తెలుగు\u200dక్ష   మరియు   English\ufeff   పాఠ్యం.\n\n\n"
        "```python\n"
        "x   =   1\n"
        "```\n"
    )
    manifest = parse_markdown_to_manifest(md, normalize_whitespace=True)
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        ignore_system_fonts=True,
        fail_on_warnings=True,
    )
    s3 = Stage3BatchResult(manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[])
    out = renderer.render(s3, normalize_whitespace=True)
    assert out.pdf_bytes.startswith(b"%PDF-")
    assert out.whitespace_audit is not None
    assert out.whitespace_audit["double_space_leaks"] == 0
    assert out.whitespace_audit["stray_invisible_chars"] == 0

    default_out = renderer.render(s3, normalize_whitespace=False)
    assert default_out.whitespace_audit is None

    cli_md = md.replace("\ufeff", "")
    proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "--normalize-whitespace", "-o", "-"],
        input=cli_md.encode("utf-8"),
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    assert proc.stdout.startswith(b"%PDF-")




