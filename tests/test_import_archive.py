"""Regression checks for collision-safe import archival."""

import pytest

from scripts.build_from_import import archive_ingested


def test_archive_refuses_existing_destination(tmp_path):
    source = tmp_path / "chapter.md"
    source.write_text("new", encoding="utf-8")
    done = tmp_path / "processed"
    done.mkdir()
    old = done / source.name
    old.write_text("old", encoding="utf-8")
    with pytest.raises(FileExistsError):
        archive_ingested([source], done)
    assert source.read_text(encoding="utf-8") == "new"
    assert old.read_text(encoding="utf-8") == "old"


def test_archive_moves_consumed_file(tmp_path):
    source = tmp_path / "chapter.md"
    source.write_text("contents", encoding="utf-8")
    done = tmp_path / "processed"
    archive_ingested([source], done)
    assert not source.exists()
    assert (done / source.name).read_text(encoding="utf-8") == "contents"
