"""A figure that falls back to text must fail the import build's QA verdict (#47)."""

import json
import sys

from scripts.build_from_import import main


def test_unrendered_figure_fails_qa(tmp_path, monkeypatch):
    source = tmp_path / "import" / "chapter.md"
    source.parent.mkdir()
    nodes = "".join(f"  - {{id: n{i}, label: N{i}}}\n" for i in range(14))
    edges = "".join(f"  - {{from: n{i}, to: n{i + 1}}}\n" for i in range(13))
    source.write_text(f"# Chapter\n\n```fletcher\nnodes:\n{nodes}edges:\n{edges}```\n", encoding="utf-8")
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "build_from_import.py", "--import-dir", str(source.parent), "--output-dir", str(out), "--archive",
    ])

    assert main() == 2
    report = json.loads((out / "qa_report.json").read_text(encoding="utf-8"))
    assert report["passed"] is False
    assert any(issue.startswith("figure not rendered") for issue in report["issues"])
    # the QA issue must name the import source file and the figure (#53)
    assert any("chapter.md" in issue and "figure img_" in issue for issue in report["issues"])
    assert source.exists()  # a failed build must not archive its sources


def test_qa_issue_names_the_failing_file(tmp_path, monkeypatch):
    """The issue must name the failing file, not the sibling that ingested fine."""
    good = tmp_path / "import" / "good.md"
    good.parent.mkdir()
    good.write_text("# Good\n\nsome text\n", encoding="utf-8")
    bad = tmp_path / "import" / "bad.md"
    nodes = "".join(f"  - {{id: n{i}, label: N{i}}}\n" for i in range(14))
    edges = "".join(f"  - {{from: n{i}, to: n{i + 1}}}\n" for i in range(13))
    bad.write_text(f"# Bad\n\n```fletcher\nnodes:\n{nodes}edges:\n{edges}```\n", encoding="utf-8")
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "build_from_import.py", "--import-dir", str(good.parent), "--output-dir", str(out),
    ])

    assert main() == 2
    report = json.loads((out / "qa_report.json").read_text(encoding="utf-8"))
    failing = [issue for issue in report["issues"] if issue.startswith("figure not rendered")]
    assert failing, "expected at least one figure issue"
    for issue in failing:
        assert "bad.md" in issue, issue
        assert "good.md" not in issue, issue


def test_arena_disabled_figure_degrades_to_a_named_qa_issue(tmp_path, monkeypatch):
    """#52: valid content for a default-disabled arena renderer degrades to a
    named QA issue (exit 2, PDF still written) — never an unexpected crash
    (exit 3, the reported bug) nor an ingestion rejection (exit 1). With
    UAPE_ENABLE_ARENA=1 the same fence renders for real."""
    source = tmp_path / "import" / "arena.md"
    source.parent.mkdir()
    source.write_text(
        "# Chapter\n\n```lilaq\nseries:\n  - {label: s, points: [[0, 0], [1, 1]]}\n```\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", [
        "build_from_import.py", "--import-dir", str(source.parent), "--output-dir", str(out),
    ])
    monkeypatch.delenv("UAPE_ENABLE_ARENA", raising=False)

    assert main() == 2

    report = json.loads((out / "qa_report.json").read_text(encoding="utf-8"))
    assert report["passed"] is False
    assert any(
        "arena.md" in issue and "figure img_" in issue and "disabled by default" in issue
        for issue in report["issues"]
    )
    assert (out / "book.pdf").is_file()
