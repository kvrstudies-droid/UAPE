"""Wave 4 operational readiness tests: /health, /ready, structured JSON logging, audit rotation, and AuthN posture."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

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

    with pytest.raises(ValueError, match="max_entries"):
        rotate_audit_changes(state, max_entries=0)
    with pytest.raises(ValueError, match="max_entries"):
        rotate_audit_changes(state, max_entries=-1)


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

    archive = tmp_path / "studio-state-audit-archive.jsonl"
    assert archive.exists()
    archived_rows = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert [r["sequence"] for r in archived_rows] == [1, 2, 3]


def test_save_state_failure_does_not_drop_in_memory_audit_entries(tmp_path: Path, monkeypatch) -> None:
    state_file = tmp_path / "studio-state.json"
    adapter = OperatorStateAdapter(state_path=state_file, max_audit_changes=2)
    state = StudioState()
    for i in range(4):
        state = apply_change(
            state,
            tab="seo",
            control="seo.description",
            path="seo.description",
            value=f"err-{i}",
        )
    adapter.state = state

    import os

    def _boom(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", _boom)
    with pytest.raises(OSError, match="disk full"):
        adapter.save_state()

    # In-memory state must remain unrotated after failed save.
    assert len(adapter.state.audit.changes) == 4


def test_log_event_emits_structured_json_and_protects_reserved_keys(caplog) -> None:
    import studio_app

    with caplog.at_level(logging.INFO, logger="uape.studio"):
        payload = studio_app.log_event(
            "studio_test_event",
            level="BOGUS",
            tab="preview",
            ok=True,
            ts="spoofed",
        )

    assert payload["event"] == "studio_test_event"
    assert payload["level"] == "INFO"
    assert payload["ts"] != "spoofed"
    assert payload["tab"] == "preview"
    assert payload["ok"] is True
    assert caplog.records
    parsed = json.loads(caplog.records[-1].getMessage())
    assert parsed["event"] == "studio_test_event"
    assert parsed["level"] == "INFO"


def test_check_readiness_reports_all_checks_and_fails_on_missing_dir(tmp_path: Path) -> None:
    import studio_app

    exp = tmp_path / "exports"
    imp = tmp_path / "imports"
    exp.mkdir()
    imp.mkdir()
    ok, detail = studio_app.check_readiness(exp, imp)
    assert ok is True
    assert detail["typst"] is True
    assert detail["fonts_dir"] is True
    assert detail["export_dir_writable"] is True
    assert detail["import_dir_writable"] is True

    # Read-only probe must not auto-create missing dirs and must report False.
    missing = tmp_path / "does-not-exist"
    ok_missing, detail_missing = studio_app.check_readiness(missing, imp)
    assert ok_missing is False
    assert detail_missing["export_dir_writable"] is False
    assert not missing.exists()


def test_health_and_ready_routes_behavior(tmp_path: Path, monkeypatch) -> None:
    import studio_app

    routes = {getattr(r, "path", None): r for r in studio_app.app.routes}
    assert "/health" in routes
    assert "/ready" in routes

    assert routes["/health"].endpoint() == {"status": "ok", "service": "uape-operator-studio"}

    ready_ep = routes["/ready"].endpoint
    exp = tmp_path / "exports"
    imp = tmp_path / "imports"
    exp.mkdir()
    imp.mkdir()
    monkeypatch.setitem(ready_ep.__globals__, "EXPORT_DIR", exp)
    monkeypatch.setitem(ready_ep.__globals__, "IMPORT_DIR", imp)
    resp_ok = ready_ep()
    assert resp_ok.status_code == 200
    assert json.loads(resp_ok.body)["status"] == "ready"

    monkeypatch.setitem(ready_ep.__globals__, "EXPORT_DIR", tmp_path / "missing")
    resp_bad = ready_ep()
    assert resp_bad.status_code == 503
    assert json.loads(resp_bad.body)["status"] == "not_ready"


def test_authn_warning_helper_flags_non_loopback_binds() -> None:
    import studio_app

    assert studio_app.is_non_loopback_host("0.0.0.0") is True
    assert studio_app.is_non_loopback_host("::") is True
    assert studio_app.is_non_loopback_host("") is True
    assert studio_app.is_non_loopback_host("127.0.0.1") is False
    assert studio_app.is_non_loopback_host("::1") is False
    assert studio_app.is_non_loopback_host("localhost") is False
    assert "reverse proxy" in studio_app.AUTHN_NOTICE.lower()
