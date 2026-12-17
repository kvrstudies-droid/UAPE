from pathlib import Path

import openpyxl
import pytest
from docx import Document

from uape_layout.parsers import (
    IngestionContractError,
    parse_csv_to_ir,
    parse_docx_to_ir,
    parse_markdown_to_ir,
    parse_markdown_to_manifest,
    parse_xlsx_to_ir,
)
from uape_layout.schema import (
    DocumentManifest,
    HeadingNode,
    MathSpan,
    ParagraphNode,
    StemPlotNode,
    TableNode,
    TextSpan,
)


def test_markdown_ir_and_injection_safety() -> None:
    fence = "`" * 3
    md = (
        "# Electromagnetic Wave Propagation\n\n"
        "Consider Maxwell's relation $\\nabla \\times \\mathbf{E} = -\\frac{\\partial \\mathbf{B}}{\\partial t}$ "
        "and literal Typst symbols #box[test] @ref $100.\n\n"
        f"{fence}python-stem\n"
        "import numpy as np\n"
        "import matplotlib.pyplot as plt\n"
        "x = np.linspace(0, 10, 200)\n"
        "plt.plot(x, np.sin(x))\n"
        f"{fence}\n\n"
        "| Parameter | Symbol | Unit |\n"
        "| :--- | :--- | :--- |\n"
        "| Permittivity | $\\varepsilon_0$ | F/m |\n"
    )
    blocks = parse_markdown_to_ir(md)
    assert isinstance(blocks[0], HeadingNode)
    assert blocks[0].level == 1

    assert isinstance(blocks[1], ParagraphNode)
    math_spans = [s for s in blocks[1].spans if isinstance(s, MathSpan)]
    text_spans = [s for s in blocks[1].spans if isinstance(s, TextSpan)]
    assert len(math_spans) == 1
    assert "\\nabla" in math_spans[0].latex
    # Confirm Typst control characters remain literal data strings
    joined_text = "".join(s.text for s in text_spans)
    assert "#box[test] @ref" in joined_text

    assert isinstance(blocks[2], StemPlotNode)
    assert "plt.plot(x, np.sin(x))" in blocks[2].code

    assert isinstance(blocks[3], TableNode)
    assert len(blocks[3].headers) == 3
    assert len(blocks[3].rows) == 1

    # Round-trip JSON determinism
    manifest = DocumentManifest(doc_title="Physics Notes", blocks=blocks)
    json_a = manifest.model_dump_json(indent=2)
    json_b = DocumentManifest.model_validate_json(json_a).model_dump_json(indent=2)
    assert json_a == json_b


def test_markdown_front_matter_manifest_fields() -> None:
    md = (
        '---\n'
        'kvr_contract_version: "2.2"\n'
        'document_id: "KVR-2026-CA-NOV"\n'
        'document_title:\n'
        '  te: "తెలుగు శీర్షిక"\n'
        '  en: "English title"\n'
        'language_mode: "te-IN-strict"\n'
        'page_preset: "crown_quarto_2col"\n'
        'font_primary_te: "Noto Serif Telugu"\n'
        'font_sans_te: "Noto Sans Telugu"\n'
        'edition_line: "not a manifest field"\n'
        '---\n\n'
        '# Body\n\nA paragraph.\n'
    )
    manifest = parse_markdown_to_manifest(md)
    assert manifest.schema_version == "1.0.0"
    assert manifest.doc_title == "తెలుగు శీర్షిక"
    assert manifest.default_lang == "te"
    assert manifest.region == "IN"
    assert manifest.document_id == "KVR-2026-CA-NOV"
    assert manifest.page_preset == "crown_quarto_2col"
    assert manifest.font_primary_te == "Noto Serif Telugu"
    assert manifest.font_sans_te == "Noto Sans Telugu"
    assert len(manifest.blocks) == 2
    assert isinstance(manifest.blocks[0], HeadingNode)
    assert manifest.blocks[0].spans == [TextSpan(text="Body")]
    assert isinstance(manifest.blocks[1], ParagraphNode)
    assert manifest.blocks[1].spans == [TextSpan(text="A paragraph.")]
    assert all(block.lang == "te" for block in manifest.blocks)
    assert "kvr_contract_version" not in manifest.model_dump()
    assert "edition_line" not in manifest.model_dump()
    assert DocumentManifest.model_validate_json(manifest.model_dump_json()) == manifest


def test_markdown_front_matter_stripped_by_list_api() -> None:
    body = "# Real heading\n\n- one\n- two\n\n| A | B |\n| --- | --- |\n| x | y |\n"
    md = '---\nlanguage_mode: te-IN-strict\ndocument_id: example\n---\n\n' + body
    blocks = parse_markdown_to_ir(md)
    assert blocks == parse_markdown_to_ir(body)
    assert [block.type for block in blocks] == ["heading", "list", "table"]
    assert all(block.lang == "en" for block in blocks)
    assert all(block.lang == "fr" for block in parse_markdown_to_ir(md, default_lang="fr"))
    assert parse_markdown_to_manifest(md).blocks == parse_markdown_to_ir(body, "te")
    assert parse_markdown_to_manifest(md, default_lang="fr").blocks == parse_markdown_to_ir(body, "fr")


@pytest.mark.parametrize(
    ("metadata", "expected_title"),
    [
        ('document_title:\n  te: ""\n  en: "English fallback"', "English fallback"),
        ('document_title:\n  en: "English only"', "English only"),
        ('title: "Scalar showcase title"', "Scalar showcase title"),
        ('title:\n  te: "తెలుగు"\n  en: "English"', "తెలుగు"),
        ('document_title: "Scalar document title"', "Scalar document title"),
        ('document_id: no-title', "Untitled Document"),
    ],
)
def test_markdown_front_matter_title_fallbacks(metadata: str, expected_title: str) -> None:
    manifest = parse_markdown_to_manifest(f"---\n{metadata}\n---\n\n# Body\n")
    assert manifest.doc_title == expected_title
    assert manifest.default_lang == "en"
    assert manifest.region == "US"
    assert manifest.document_id == ("no-title" if metadata == "document_id: no-title" else None)
    assert manifest.page_preset is None
    assert manifest.font_primary_te is None
    assert manifest.font_sans_te is None


def test_markdown_without_front_matter_is_unchanged() -> None:
    body = "# Heading\n\nText $x$ and **bold**.\n\n---\n\n- one\n"
    manifest = parse_markdown_to_manifest(body)
    assert manifest == DocumentManifest(blocks=parse_markdown_to_ir(body))
    assert [block.type for block in manifest.blocks] == ["heading", "paragraph", "list"]
    assert manifest.doc_title == "Untitled Document"
    assert manifest.default_lang == "en"
    assert manifest.region == "US"
    assert manifest.blocks == parse_markdown_to_ir(body, "en")
    assert parse_markdown_to_ir("---\n\n# Markdown heading\n\n---\n") == parse_markdown_to_ir(
        "# Markdown heading\n"
    )


def test_markdown_front_matter_delimiters_and_empty_mapping() -> None:
    assert parse_markdown_to_ir("---\n---\n# Body\n") == parse_markdown_to_ir("# Body\n")
    manifest = parse_markdown_to_manifest('\ufeff\r\n---\r\ntitle: CRLF\r\n...\r\n# Body\r\n')
    assert manifest.doc_title == "CRLF"
    assert [block.type for block in manifest.blocks] == ["heading"]
    assert parse_markdown_to_ir("---\n\n# Unclosed Markdown heading\n") == parse_markdown_to_ir(
        "# Unclosed Markdown heading\n"
    )


def test_markdown_invalid_front_matter_reports_yaml_error() -> None:
    with pytest.raises(ValueError, match="Invalid Markdown YAML front matter"):
        parse_markdown_to_manifest("---\ntitle: [broken\n---\n# Body\n")


def test_docx_merged_table_deduplication(tmp_path: Path) -> None:
    docx_file = tmp_path / "merged.docx"
    doc = Document()
    doc.add_heading("Results Summary", level=2)
    tbl = doc.add_table(rows=3, cols=3)
    # Merge top-left 2 columns in header
    tbl.cell(0, 0).merge(tbl.cell(0, 1))
    tbl.cell(0, 0).text = "Merged Header"
    tbl.cell(0, 2).text = "Score"
    # Merge vertically in column 0 across rows 1 and 2
    tbl.cell(1, 0).merge(tbl.cell(2, 0))
    tbl.cell(1, 0).text = "Group A"
    tbl.cell(1, 1).text = "Trial 1"
    tbl.cell(1, 2).text = "98.5"
    tbl.cell(2, 1).text = "Trial 2"
    tbl.cell(2, 2).text = "99.1"
    doc.save(str(docx_file))

    blocks = parse_docx_to_ir(docx_file, tmp_path / "assets")
    assert isinstance(blocks[0], HeadingNode)
    assert blocks[0].level == 2
    assert isinstance(blocks[1], TableNode)
    t = blocks[1]
    assert len(t.headers) == 2
    assert t.headers[0].colspan == 2
    assert len(t.rows[0]) == 3
    assert t.rows[0][0].rowspan == 2
    # Shadow cell (2, 0) must not be duplicated into row 2
    assert len(t.rows[1]) == 2


def test_tabular_column_width_normalization(tmp_path: Path) -> None:
    xlsx_file = tmp_path / "metrics.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Benchmarks"
    ws.append(["ID", "Description"])
    ws.append(["01", "Deterministic Typst and Python pipeline benchmark row"])
    wb.save(str(xlsx_file))

    xlsx_tables = parse_xlsx_to_ir(xlsx_file)
    assert len(xlsx_tables) == 1
    assert xlsx_tables[0].column_widths[0] == 1.0
    assert xlsx_tables[0].column_widths[1] > 5.0

    csv_file = tmp_path / "metrics.csv"
    csv_file.write_text("ID,Description\n01,Short note\n", encoding="utf-8")
    csv_tables = parse_csv_to_ir(csv_file)
    assert len(csv_tables) == 1
    assert csv_tables[0].column_widths[1] >= csv_tables[0].column_widths[0]


def test_raw_html_is_rejected_with_coordinates() -> None:
    """FICS R2: raw HTML is a blocking lint error, never silent data loss."""
    # Positive: block-level HTML (previously the whole block, text included,
    # vanished silently).
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_ir("<div class=\"x\">payload</div>\n\nAfter.")
    assert excinfo.value.line == 1
    assert excinfo.value.column == 1
    assert "Raw HTML" in str(excinfo.value)

    # Positive: inline HTML carries line AND column (tag offset in content).
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_ir("Hello <a href=\"x\">y</a> end.")
    assert excinfo.value.line == 1
    assert excinfo.value.column == 7

    # Positive: coordinates survive a multi-line document.
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_ir("First line.\n\nSecond <b>bold</b>.")
    assert excinfo.value.line == 3
    assert excinfo.value.column == 8

    # Positive: coordinates are absolute across YAML front matter.
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_manifest("---\ntitle: T\n---\n\n<div>x</div>")
    assert excinfo.value.line == 5

    # Positive: HTML comments are rejected too (no silent stripping).
    with pytest.raises(IngestionContractError):
        parse_markdown_to_ir("Hello <!-- secret --> world.")

    # Negative control: a known-good document parses, including a stray `<`
    # that is not a tag, and the surrounding text is preserved.
    blocks = parse_markdown_to_ir("If a < b then c.\n\nClean paragraph.")
    assert len(blocks) == 2
    joined = "".join(s.text for b in blocks if isinstance(b, ParagraphNode) for s in b.spans)
    assert "a < b" in joined


def test_container_fence_lines_fail_fast() -> None:
    """FICS R11: no silent raw-text fallback for `:::` fence-shaped lines."""
    # Positive: top-level fence fails fast with coordinates.
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_ir(":::callout{type=\"note\"}\nBody.\n:::")
    assert excinfo.value.line == 1
    assert excinfo.value.column == 1
    assert "container fence" in str(excinfo.value)

    # Positive: up to 3 leading spaces still count as a fence (column moves).
    with pytest.raises(IngestionContractError) as excinfo:
        parse_markdown_to_ir("Para.\n\n  ::: columns\n")
    assert excinfo.value.line == 3
    assert excinfo.value.column == 3

    # Corpus tripwire: the master manuscript's real container dialect must
    # fail loudly instead of silently rendering as literal `:::` text.
    manuscript = Path(__file__).resolve().parents[1] / "november_2026_current_affairs_master_manuscript.md"
    if manuscript.is_file():
        with pytest.raises(IngestionContractError) as excinfo:
            parse_markdown_to_manifest(manuscript.read_text(encoding="utf-8"))
        assert excinfo.value.line == 21
        assert excinfo.value.column == 1

    # Negative controls: `:::` in prose/code/quotes/lists is not a fence.
    assert len(parse_markdown_to_ir("See ::: the notes.")) == 1
    assert len(parse_markdown_to_ir("> quoted ::: text")) == 1
    assert len(parse_markdown_to_ir("- item one\n- item two")) == 1
    assert len(parse_markdown_to_ir("```\n::: callout\n```\n\nAfter.")) == 2
    # 4-space indent is an indented code block, not a fence: no lint error.
    assert len(parse_markdown_to_ir("    ::: not-a-fence\n\nAfter.")) == 1


def test_math_and_currency_contract_vectors() -> None:
    """FICS §3.2 (R6/R7): Pandoc tex_math_dollars vectors stay conformant.

    These pin behavior that already exists via
    `dollarmath_plugin(allow_space=False, allow_digits=True)`; each vector is
    a positive test of the spec rule and a negative control against
    regressing into wrong math/currency classification.
    """
    def spans(md: str):
        blocks = parse_markdown_to_ir(md)
        assert len(blocks) == 1 and isinstance(blocks[0], ParagraphNode)
        return blocks[0].spans

    # R7: math whose body starts with digits parses as math.
    for body in ("2x+3=7", "105", "0.5m"):
        got = spans(f"Solve ${body}$ now.")
        assert any(isinstance(s, MathSpan) and s.latex == body for s in got), body

    # R6/R7: isolated and multi-currency stay plain text without escaping.
    got = spans("The budget is $500 today.")
    assert not any(isinstance(s, MathSpan) for s in got)
    assert "$500" in "".join(s.text for s in got if isinstance(s, TextSpan))

    got = spans("Pay $100 and $200 today.")
    assert not any(isinstance(s, MathSpan) for s in got)
    assert "$100" in "".join(s.text for s in got if isinstance(s, TextSpan))

    # R6: opening/closing whitespace rules.
    got = spans("Bad $ x+1 $ math.")
    assert not any(isinstance(s, MathSpan) for s in got)

    # R6: closing $ followed by an ASCII digit is not a close.
    got = spans("Weird $x+1 $5 end.")
    assert not any(isinstance(s, MathSpan) for s in got)

    # R6: escaped \$ is a literal dollar.
    got = spans("Costs \\$500 and more.")
    assert not any(isinstance(s, MathSpan) for s in got)
    assert "$500" in "".join(s.text for s in got if isinstance(s, TextSpan))

    # Mixed currency then real math in one paragraph.
    got = spans("Price $50, then $x+1$ later.")
    assert any(isinstance(s, MathSpan) and s.latex == "x+1" for s in got)
    assert "$50" in "".join(s.text for s in got if isinstance(s, TextSpan))


def test_typst_control_sequences_remain_literal() -> None:
    """FICS R4: #let/#set/#eval in source prose is literal text, not code."""
    blocks = parse_markdown_to_ir(
        "Use #let x = 1 and #set text(fill: red) with care.\n\n"
        "Never call #eval(\"1+1\") from prose."
    )
    joined = "".join(
        s.text for b in blocks if isinstance(b, ParagraphNode) for s in b.spans
        if isinstance(s, TextSpan)
    )
    assert "#let x = 1" in joined
    assert "#set text(fill: red)" in joined
    assert '#eval("1+1")' in joined
