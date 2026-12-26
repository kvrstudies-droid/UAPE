"""Tests for uape_layout.cli (uape-render) stdin->stdout and multi-format rendering."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys

import pymupdf


def test_cli_stdin_markdown_to_stdout_mobile_pdf():
    md = b"---\ndocument_title: Stream Test\n---\n\n# Hello\n\nMobile stream body.\n"
    proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "--preset", "mobile", "-o", "-"],
        input=md,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    assert proc.stdout.startswith(b"%PDF-")
    doc = pymupdf.open(stream=proc.stdout, filetype="pdf")
    rect = doc[0].rect
    assert 300 <= rect.width <= 312
    assert 538 <= rect.height <= 550


def test_cli_stdin_cwc_json_and_reject_zero_stdout():
    content = "# CWC Title\n\nValid body.\n"
    env = {
        "contract": "cwc",
        "contract_version": "1.0.0",
        "content_id": "cli-test-1",
        "content_type": "section",
        "provenance": {
            "author": "test",
            "model": "test-model",
            "created_at": "2026-12-26T00:00:00Z",
        },
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "review_flags": [],
        "content": content,
    }
    proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=json.dumps(env).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    assert proc.stdout.startswith(b"%PDF-")

    bad = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=b"<div>forbidden html</div>",
        capture_output=True,
        check=False,
    )
    assert bad.returncode != 0
    assert bad.stdout == b""

    oversized = b"# Big\n\n" + (b"a" * 131073)
    bad_size = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=oversized,
        capture_output=True,
        check=False,
    )
    assert bad_size.returncode != 0
    assert bad_size.stdout == b""

    crlf = b"# Title\r\n\r\nCRLF body.\r\n"
    bad_crlf = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "-o", "-"],
        input=crlf,
        capture_output=True,
        check=False,
    )
    assert bad_crlf.returncode != 0
    assert bad_crlf.stdout == b""


def test_cli_import_dir_multiformat(tmp_path):
    imp = tmp_path / "import"
    imp.mkdir()
    (imp / "01_intro.md").write_text("# Intro\n\nMarkdown chapter.\n", encoding="utf-8")
    (imp / "02_data.csv").write_text("col_a,col_b\n1,alpha\n2,beta\n", encoding="utf-8")
    out_pdf = tmp_path / "out" / "book.pdf"

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "uape_layout.cli",
            "--import-dir",
            str(imp),
            "-o",
            str(out_pdf),
            "--title",
            "Multi Format",
        ],
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    assert out_pdf.is_file()
    pdf_bytes = out_pdf.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    full_text = "\n".join(page.get_text() for page in doc)
    assert "Markdown chapter" in full_text
    assert "alpha" in full_text


def test_cli_figure_policy_auto_degrades_and_strict_exits_1():
    md = (
        "# Diagram Test\n\n"
        "```fletcher\n"
        "direction: LR\n"
        "nodes:\n"
        "  - id: N1\n"
        "    label: Input Voltage Vin\n"
        "  - id: N2\n"
        "    label: Series Resistance R1+R2\n"
        "  - id: N3\n"
        "    label: Branch Current I\n"
        "  - id: N4\n"
        "    label: Load Resistor R2\n"
        "  - id: N5\n"
        "    label: Output Voltage Vout\n"
        "edges:\n"
        "  - from: N1\n"
        "    to: N2\n"
        "    label: Apply KVL\n"
        "  - from: N2\n"
        "    to: N3\n"
        "    label: I = Vin / Rtotal\n"
        "  - from: N3\n"
        "    to: N4\n"
        "    label: Flows into\n"
        "  - from: N4\n"
        "    to: N5\n"
        "    label: Vout = I * R2\n"
        "```\n"
        "Fig-ID: FIG-DIVIDER-01\n"
        "Alt-Text: Left-to-right flow\n"
        "Caption: Voltage divider workflow\n"
    ).encode("utf-8")

    strict_proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "--figure-policy", "strict", "-o", "-"],
        input=md,
        capture_output=True,
        check=False,
    )
    assert strict_proc.returncode == 1
    assert strict_proc.stdout == b""

    auto_proc = subprocess.run(
        [sys.executable, "-m", "uape_layout.cli", "--figure-policy", "auto", "-o", "-"],
        input=md,
        capture_output=True,
        check=False,
    )
    assert auto_proc.returncode == 0, auto_proc.stderr.decode("utf-8", errors="replace")
    assert auto_proc.stdout.startswith(b"%PDF-")

