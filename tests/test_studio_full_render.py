"""Task 4 tests: Studio MVP 01 multi-format import (.docx, .csv, .xlsx) and
full document PDF rendering via uape_layout.pipeline."""
from __future__ import annotations

from pathlib import Path

import docx
import openpyxl
import pymupdf

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.import_pipeline import ALLOWED_FORMATS, validate_source
from uape_layout.studio.state import apply_change


def test_studio_accepts_docx_csv_xlsx(tmp_path: Path) -> None:
    for ext in ("docx", "csv", "xlsx"):
        assert ext in ALLOWED_FORMATS

    doc_path = tmp_path / "sample.docx"
    d = docx.Document()
    d.add_heading("Sample Docx", level=1)
    d.add_paragraph("Body paragraph.")
    d.save(doc_path)
    norm, rejections = validate_source({"name": "sample.docx", "data": doc_path.read_bytes()})
    assert norm is not None and rejections == []

    norm_csv, rej_csv = validate_source({"name": "data.csv", "content": "a,b\n1,2\n"})
    assert norm_csv is not None and rej_csv == []

    xlsx_path = tmp_path / "table.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Metric", "Value"])
    ws.append(["Latency", "12ms"])
    wb.save(xlsx_path)
    norm_xlsx, rej_xlsx = validate_source({"name": "table.xlsx", "data": xlsx_path.read_bytes()})
    assert norm_xlsx is not None and rej_xlsx == []

    bad_docx, rej_bad = validate_source({"name": "corrupt.docx", "content": "not-a-zip"})
    assert bad_docx is None and rej_bad


def test_studio_full_render_mobile_pdf_from_md_and_csv(tmp_path: Path) -> None:
    import studio_app

    md_path = tmp_path / "chapter.md"
    md_path.write_text("# Mobile Render Test\n\nHello from Studio markdown.\n", encoding="utf-8")
    csv_path = tmp_path / "metrics.csv"
    csv_path.write_text("Item,Score\nAlpha,99\n", encoding="utf-8")

    adapter = OperatorStateAdapter(state_path=tmp_path / "studio-state.json")
    adapter.state = apply_change(
        adapter.state,
        tab="page_setup",
        control="page.media",
        path="page.media",
        value="mobile",
    )
    adapter.state = apply_change(
        adapter.state,
        tab="doc_meta",
        control="doc_meta.title",
        path="doc_meta.title",
        value="Mobile Studio Book",
    )
    adapter.state = apply_change(
        adapter.state,
        tab="import",
        control="import.sources",
        path="import.sources",
        value=[
            {"name": "chapter.md", "path": str(md_path)},
            {"name": "metrics.csv", "path": str(csv_path)},
        ],
    )

    out = adapter.derive(
        document_title=adapter.state.doc_meta.title,
        current_url="https://example.invalid/doc",
    )
    out_pdf = tmp_path / "mobile-export.pdf"
    pdf_bytes, qa_report = studio_app.render_studio_document_pdf(
        adapter.state,
        out["resolved"],
        out_pdf,
    )
    assert out_pdf.exists()
    assert (tmp_path / "qa_report.json").is_file()
    import json as _json
    qa_disk = _json.loads((tmp_path / "qa_report.json").read_text(encoding="utf-8"))
    assert "passed" in qa_disk and "issues" in qa_disk
    assert pdf_bytes.startswith(b"%PDF-")
    assert qa_report is not None

    with pymupdf.open(out_pdf) as doc:
        assert doc.page_count >= 1
        rect = doc[0].rect
        # Mobile preset is 108mm x 192mm (~306pt x 544pt)
        assert abs(rect.width - 306.14) < 10.0
        assert abs(rect.height - 544.25) < 10.0
        full_text = "\n".join(page.get_text() for page in doc)
        assert "Hello from Studio markdown." in full_text
        assert "Alpha" in full_text


def test_studio_invalid_imported_content_raises_value_error_not_system_exit(tmp_path: Path) -> None:
    import pytest
    import studio_app

    bad_md = tmp_path / "bad.md"
    bad_md.write_text("# Bad\n\n<script>alert(1)</script>\n", encoding="utf-8")

    adapter = OperatorStateAdapter(state_path=tmp_path / "studio-state.json")
    adapter.state = apply_change(
        adapter.state,
        tab="import",
        control="import.sources",
        path="import.sources",
        value=[{"name": "bad.md", "path": str(bad_md)}],
    )
    out = adapter.derive(
        document_title="Bad Import",
        current_url="https://example.invalid/doc",
    )
    with pytest.raises(ValueError):
        studio_app.render_studio_document_pdf(
            adapter.state,
            out["resolved"],
            tmp_path / "rejected.pdf",
        )


def test_studio_metadata_only_fallback_when_no_content_files(tmp_path: Path) -> None:
    import studio_app

    adapter = OperatorStateAdapter(state_path=tmp_path / "studio-state.json")
    adapter.state = apply_change(
        adapter.state,
        tab="doc_meta",
        control="doc_meta.title",
        path="doc_meta.title",
        value="Metadata Only Fallback",
    )
    out = adapter.derive(
        document_title=adapter.state.doc_meta.title,
        current_url="https://example.invalid/doc",
    )
    out_pdf = tmp_path / "fallback.pdf"
    pdf_bytes, qa_report = studio_app.render_studio_document_pdf(
        adapter.state,
        out["resolved"],
        out_pdf,
    )
    assert out_pdf.exists()
    assert pdf_bytes.startswith(b"%PDF-")
    assert qa_report is None


def test_studio_uses_default_data_dir(monkeypatch, tmp_path: Path) -> None:
    import importlib
    import studio_app

    monkeypatch.setenv("UAPE_DATA_DIR", str(tmp_path / "studio-data"))
    reloaded = importlib.reload(studio_app)
    try:
        expected_root = (tmp_path / "studio-data").resolve()
        assert reloaded.EXPORT_DIR == expected_root / "studio-exports"
        assert reloaded.IMPORT_DIR == expected_root / ".cache" / "studio-imports"
        ui_inst = reloaded.StudioUI()
        assert ui_inst.adapter.state_path == expected_root / "studio-state.json"
    finally:
        monkeypatch.delenv("UAPE_DATA_DIR", raising=False)
        importlib.reload(studio_app)
