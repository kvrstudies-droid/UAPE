"""A designed ingestion rejection is a clean exit 1, not an unexpected crash.

The build script documents exit 1 for ingestion/CWC rejection. Before the
fix, a container fence from a non-ingestable file escaped `main()` as an
uncaught `IngestionContractError`, which the outer handler mapped to exit 3
('unexpected error') — the build reported a crash instead of a rejection.
"""

import sys

import pytest

from scripts.build_from_import import main


def _argv(source: str, tmp_path):
    import_dir = tmp_path / "import"
    import_dir.mkdir()
    (import_dir / "bad.md").write_text(source, encoding="utf-8")
    return ["build_from_import.py", "--import-dir", str(import_dir), "--output-dir", str(tmp_path / "out")]


def test_container_fence_rejection_is_exit_1(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", _argv("::: unsupported_container {k=1}\nhello\n:::\n", tmp_path))
    with pytest.raises(SystemExit) as exc:
        main()
    message = str(exc.value)
    assert "bad.md" in message
    assert "ingestion rejected" in message


def test_figure_spec_rejection_is_exit_1(tmp_path, monkeypatch):
    source = "# Chapter\n\n```fletcher\ndirection: LR\nnodes:\n  - {id: a, label: A}\nedges:\n  - {from: a, to: a}\n```\n"
    monkeypatch.setattr(sys, "argv", _argv(source, tmp_path))
    with pytest.raises(SystemExit) as exc:
        main()
    message = str(exc.value)
    assert "bad.md" in message
    assert "ingestion rejected" in message
