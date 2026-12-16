from pathlib import Path

import openpyxl
import pytest
from docx import Document

from uape_layout.parsers import (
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
