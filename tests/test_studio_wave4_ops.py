"""Wave 4 operational readiness tests: /health, /ready, structured JSON logging, audit rotation, and AuthN posture."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.state import StudioState, apply_change, rotate_audit_changes


def test_rotate_audit_changes_keeps_newest_and_preserves_sequence() -> None:
    state = StudioState()
    for i in range(12):
        state = apply_change(
            state,
            tab="seo",
            control="seo.description",
            path="seo.description",
            value=f"desc-{i}",
        )
    assert state.audit.sequence == 12
    assert len(state.audit.changes) == 12

    rotated, evicted = rotate_audit_changes(state, max_entries=5)
    assert rotated.audit.sequence == 12
    assert len(rotated.audit.changes) == 5
    assert len(evicted) == 7
    assert [c["sequence"] for c in rotated.audit.changes] == [8, 9, 10, 11, 12]
    assert [c["sequence"] for c in evicted] == [1, 2, 3, 4, 5, 6, 7]


def test_save_state_rotates_and_archives_evicted_audit_entries(tmp_path: Path) -> None:
    state_file = tmp_path / "studio-state.json"
    adapter = OperatorStateAdapter(state_path=state_file, max_audit_changes=3)
    state = StudioState()
    for i in range(6):
        state = apply_change(
            state,
            tab="seo",
            control="seo.description",
            path="seo.description",
            value=f"d-{i}",
        )
    adapter.save_state(state)

    saved = json.loads(state_file.read_text(encoding="utf-8"))
    assert saved["audit"]["sequence"] == 6
    assert len(saved["audit"]["changes"]) == 3
    assert [c["sequence"] for c in saved["audit"]["changes"]] == [4, 5, 6]

    archive = tmp_path / "studio-audit-archive.jsonl"
    assert archive.exists()
    archived_rows = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert [r["sequence"] for r in archived_rows] == [1, 2, 3]


def test_log_event_emits_structured_json(caplog) -> None:
    import studio_app

    with caplog.at_level(logging.INFO, logger="uape.studio"):
        payload = studio_app.log_event("studio_test_event", tab="preview", ok=True)

    assert payload["event"] == "studio_test_event"
    assert payload["tab"] == "preview"
    assert payload["ok"] is True
    assert "ts" in payload
    assert caplog.records
    parsed = json.loads(caplog.records[-1].getMessage())
    assert parsed["event"] == "studio_test_event"
    assert parsed["tab"] == "preview"


def test_check_readiness_reports_all_checks(tmp_path: Path) -> None:
    import studio_app

    ok, detail = studio_app.check_readiness(tmp_path / "exports", tmp_path / "imports")
    assert ok is True
    assert detail["typst"] is True
    assert detail["fonts_dir"] is True
    assert detail["export_dir_writable"] is True
    assert detail["import_dir_writable"] is True


def test_health_and_ready_routes_registered() -> None:
    import studio_app

    paths = {getattr(r, "path", None) for r in studio_app.app.routes}
    assert "/health" in paths
    assert "/ready" in paths


def test_authn_warning_helper_flags_non_loopback_binds() -> None:
    import studio_app

    assert studio_app.is_non_loopback_host("0.0.0.0") is True
    assert studio_app.is_non_loopback_host("::") is True
    assert studio_app.is_non_loopback_host("127.0.0.1") is False
    assert studio_app.is_non_loopback_host("localhost") is False
    assert "reverse proxy" in studio_app.AUTHN_NOTICE.lower()
