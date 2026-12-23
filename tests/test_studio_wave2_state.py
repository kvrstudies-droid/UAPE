"""Wave 2 state-integrity, persistence, upload-streaming, and reordering TDD tests."""
from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.import_pipeline import MAX_SOURCE_SIZE


def test_save_state_is_atomic_via_os_replace(tmp_path: Path) -> None:
    state_path = tmp_path / "studio-state.json"
    adapter = OperatorStateAdapter(state_path=state_path)
    adapter.save_state()
    original_text = state_path.read_text(encoding="utf-8")

    # Verify os.replace is invoked for atomic rename.
    with patch("os.replace", wraps=os.replace) as mock_replace:
        adapter.set_control(tab="page_setup", control="page.media", path="page.media", value="a5")
        adapter.save_state()
        assert mock_replace.called

    assert json.loads(state_path.read_text(encoding="utf-8"))["page"]["media"] == "a5"

    # Simulate crash during os.replace: prior valid file remains untouched & no temp file leaks.
    pre_fail = state_path.read_text(encoding="utf-8")
    adapter.set_control(tab="page_setup", control="page.media", path="page.media", value="letter")
    with patch("os.replace", side_effect=OSError("disk full")):
        with pytest.raises(OSError, match="disk full"):
            adapter.save_state()
    assert state_path.read_text(encoding="utf-8") == pre_fail
    assert original_text != pre_fail
    assert list(tmp_path.glob("*.tmp*")) == []


def test_reimport_preserves_operator_decisions_and_utm_edits(tmp_path: Path) -> None:
    adapter = OperatorStateAdapter(state_path=tmp_path / "s.json")
    extracted = [
        {"href": "https://example.org/offer", "anchor_text": "Get Offer", "rel": "", "position": "cta"},
        {"href": "https://discord.gg/uape", "anchor_text": "Join Discord", "rel": "", "position": "footer"},
    ]
    adapter.ingest_extraction(extracted)
    assert len(adapter.state.marketing.candidates) == 1
    assert len(adapter.state.community.candidates) == 1

    # Operator makes explicit decisions & edits.
    adapter.set_control(tab="marketing", control="marketing.candidates[].state",
                        path="marketing.candidates.0.state", value="accepted")
    adapter.set_control(tab="marketing", control="marketing.candidates[].utm.source",
                        path="marketing.candidates.0.utm.source", value="newsletter")
    adapter.set_control(tab="marketing", control="marketing.candidates[].funnel_stage",
                        path="marketing.candidates.0.funnel_stage", value="intent")
    adapter.set_control(tab="community", control="community.candidates[].state",
                        path="community.candidates.0.state", value="rejected")
    adapter.set_control(tab="community", control="community.candidates[].platform",
                        path="community.candidates.0.platform", value="discord")
    adapter.set_control(tab="community", control="community.candidates[].label",
                        path="community.candidates.0.label", value="UAPE Community")

    # Re-import with same links + one brand-new link.
    adapter.ingest_extraction(extracted + [
        {"href": "https://example.org/new-landing", "anchor_text": "New Offer", "rel": "", "position": "cta"},
    ])
    m_by_href = {c.href: c for c in adapter.state.marketing.candidates}
    c_by_href = {c.href: c for c in adapter.state.community.candidates}

    assert m_by_href["https://example.org/offer"].state == "accepted"
    assert m_by_href["https://example.org/offer"].utm.source == "newsletter"
    assert m_by_href["https://example.org/offer"].funnel_stage == "intent"
    assert m_by_href["https://example.org/new-landing"].state == "candidate"

    assert c_by_href["https://discord.gg/uape"].state == "rejected"
    assert c_by_href["https://discord.gg/uape"].platform == "discord"
    assert c_by_href["https://discord.gg/uape"].label == "UAPE Community"


def test_stage_uploaded_source_streams_to_disk_and_enforces_size_cap(tmp_path: Path) -> None:
    import studio_app

    entry = studio_app.stage_uploaded_source("notes.md", b"# Hello\n", import_dir=tmp_path)
    assert "data_b64" not in entry
    assert entry["name"] == "notes.md"
    staged_path = Path(entry["path"])
    assert staged_path.is_file()
    assert staged_path.read_bytes() == b"# Hello\n"
    assert staged_path.resolve().is_relative_to(tmp_path.resolve())

    # Oversized payload rejected before writing.
    with pytest.raises(ValueError, match="exceeds"):
        studio_app.stage_uploaded_source("huge.md", b"x" * (MAX_SOURCE_SIZE + 1), import_dir=tmp_path)

    # Path traversal sanitized to safe basename.
    safe_entry = studio_app.stage_uploaded_source("../../evil.md", b"safe", import_dir=tmp_path)
    assert ".." not in safe_entry["name"]
    assert Path(safe_entry["path"]).resolve().is_relative_to(tmp_path.resolve())


def test_swap_candidate_order_swaps_and_normalizes_indices() -> None:
    import studio_app

    rows = [
        {"id": "m1", "href": "https://a.example", "order": 10},
        {"id": "m2", "href": "https://b.example", "order": 20},
        {"id": "m3", "href": "https://c.example", "order": 30},
    ]
    moved_down = studio_app.swap_candidate_order(rows, 0, "down")
    assert [r["id"] for r in moved_down] == ["m2", "m1", "m3"]
    assert [r["order"] for r in moved_down] == [0, 1, 2]

    moved_up = studio_app.swap_candidate_order(moved_down, 2, "up")
    assert [r["id"] for r in moved_up] == ["m2", "m3", "m1"]
    assert [r["order"] for r in moved_up] == [0, 1, 2]

    # Boundary no-ops still normalize order cleanly.
    at_top = studio_app.swap_candidate_order(rows, 0, "up")
    assert [r["id"] for r in at_top] == ["m1", "m2", "m3"]
    assert [r["order"] for r in at_top] == [0, 1, 2]


def test_reimport_avoids_id_collisions_and_preserves_order(tmp_path: Path) -> None:
    adapter = OperatorStateAdapter(state_path=tmp_path / "s.json")
    adapter.ingest_extraction([
        {"href": "https://example.org/first", "anchor_text": "Offer 1", "rel": "", "position": "cta"},
        {"href": "https://example.org/second", "anchor_text": "Offer 2", "rel": "", "position": "cta"},
    ])
    # Swap so second comes before first (orders 0, 1) and mark second accepted.
    swapped = [c.model_dump(mode="json") for c in adapter.state.marketing.candidates]
    swapped[0], swapped[1] = swapped[1], swapped[0]
    for pos, row in enumerate(swapped):
        row["order"] = pos
    adapter.set_control(tab="marketing", control="marketing.candidates", path="marketing.candidates", value=swapped)

    # Re-import with a brand-new link inserted at index 1 + duplicate href.
    adapter.ingest_extraction([
        {"href": "https://example.org/first", "anchor_text": "Offer 1", "rel": "", "position": "cta"},
        {"href": "https://example.org/new", "anchor_text": "New Offer", "rel": "", "position": "cta"},
        {"href": "https://example.org/second", "anchor_text": "Offer 2", "rel": "", "position": "cta"},
        {"href": "https://example.org/second", "anchor_text": "Offer 2 dup", "rel": "", "position": "cta"},
    ])
    cands = adapter.state.marketing.candidates
    ids = [c.id for c in cands]
    assert len(ids) == len(set(ids)), f"duplicate IDs detected: {ids}"
    # Visual list order respects preserved order (second before first) and normalizes 0..N-1.
    assert [c.href for c in cands[:2]] == ["https://example.org/second", "https://example.org/first"]
    assert [c.order for c in cands] == list(range(len(cands)))


def test_stage_uploaded_source_rejects_symlinked_import_dir(tmp_path: Path) -> None:
    import studio_app

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    link_dir = tmp_path / "linked"
    link_dir.symlink_to(real_dir)
    with pytest.raises(ValueError, match="symlink"):
        studio_app.stage_uploaded_source("notes.md", b"hi", import_dir=link_dir)


def test_read_upload_bounded_stops_at_max_plus_one() -> None:
    import asyncio
    import io
    import studio_app

    class _SyncFile:
        def __init__(self, data: bytes) -> None:
            self.content = io.BytesIO(data)

    oversized = _SyncFile(b"a" * (MAX_SOURCE_SIZE + 100))
    got = asyncio.run(studio_app.read_upload_bounded(oversized))
    assert len(got) == MAX_SOURCE_SIZE + 1

