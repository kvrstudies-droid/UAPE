from pathlib import Path

import openpyxl
from docx import Document

from uape_layout.parsers import (
    parse_csv_to_ir,
    parse_docx_to_ir,
    parse_markdown_to_ir,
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
