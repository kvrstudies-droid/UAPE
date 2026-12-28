"""Track B §B2 controls — the desktop sidecar wraps EXISTING engine modules
(no business logic re-implemented in TS or Rust), keeps the bearer-token
gate, rolls back rejected writes, and exits cleanly on stdin EOF/shutdown
(the Windows PyInstaller process-tree cleanup contract)."""
from __future__ import annotations

import base64
import io
import os
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from uape_layout.sidecar_server import create_app, watch_stdin_for_shutdown
from uape_layout.studio.adapter import OperatorStateAdapter

TOKEN = "test-token-0123456789abcdef"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    adapter = OperatorStateAdapter(state_path=tmp_path / "state.json")
    app = create_app(adapter, token=TOKEN, export_dir=tmp_path / "exports")
    return TestClient(app)


def test_health_open_but_state_token_gated(client: TestClient) -> None:
    assert client.get("/health").status_code == 200  # liveness only, no state
    assert client.get("/state").status_code == 401
    assert client.get("/state", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get("/state", headers=AUTH)
    assert ok.status_code == 200
    assert ok.json()["schema_version"] == "2.0.0"


def test_control_goes_through_the_single_write_gate(client: TestClient) -> None:
    before = client.get("/state", headers=AUTH).json()["audit"]["sequence"]
    resp = client.post("/control", headers=AUTH,
                       json={"tab": "page_setup", "control": "page.media",
                             "path": "page.media", "value": "a5"})
    assert resp.status_code == 200
    assert resp.json()["audit_sequence"] == before + 1  # audited (INV-020)
    assert client.get("/state", headers=AUTH).json()["page"]["media"] == "a5"


def test_control_rejects_invalid_value_and_rolls_back(client: TestClient) -> None:
    resp = client.post("/control", headers=AUTH,
                       json={"tab": "page_setup", "control": "page.columns",
                             "path": "page.columns", "value": {"bad": "shape"}})
    assert resp.status_code == 400
    state = client.get("/state", headers=AUTH).json()
    assert state["page"]["columns"] == 1  # unchanged (rollback inside the gate)


def test_import_sanitize_wraps_front_matter_tier1(client: TestClient) -> None:
    resp = client.post("/import/sanitize", headers=AUTH,
                       json={"name": "doc.md", "text": "---\nunknown_key: 1\n---\n\n# Hi"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["file"] == "doc.md"
    assert isinstance(body["entries"], list)


def test_import_run_reports_pipeline(client: TestClient) -> None:
    resp = client.post("/import/run", headers=AUTH)
    assert resp.status_code == 200
    assert "status" in resp.json()  # full per-source report (steps 1-9)


def test_render_preview_returns_pdf_bytes(client: TestClient) -> None:
    resp = client.post("/render/preview", headers=AUTH, json={"pdfa": False})
    assert resp.status_code == 200
    pdf = base64.b64decode(resp.json()["pdf_base64"])
    assert pdf.startswith(b"%PDF-")


def test_export_pdf_writes_artifact_and_evidence(client: TestClient, tmp_path: Path) -> None:
    resp = client.post("/export/pdf", headers=AUTH,
                       json={"directory": str(tmp_path / "exports"), "filename": "out.pdf"})
    assert resp.status_code == 200
    payload = resp.json()
    artifact = Path(payload["artifact"])
    assert artifact.exists() and artifact.read_bytes().startswith(b"%PDF-")
    assert payload["state"] == "draft"  # backend-owned, never advanced
    evidence = artifact.parent / f"evidence-{payload['idempotency_key']}.json"
    assert evidence.exists()


def _pipe_stream():
    r, w = os.pipe()
    return os.fdopen(r, "r"), w


def test_stdin_shutdown_triggers_on_keyword_and_on_eof() -> None:
    # keyword path
    read_end, writer = _pipe_stream()
    done = threading.Event()
    watch_stdin_for_shutdown(done.set, stream=read_end)
    os.write(writer, b"INFO boot ok\n")
    time.sleep(0.3)
    assert not done.is_set()          # a normal log line does NOT shut down
    os.write(writer, b"shutdown now\n")
    assert done.wait(timeout=2.0)     # keyword triggers clean exit
    os.close(writer)
    read_end.close()
    # EOF path (Rust closed stdin -> window closed)
    read_end2, writer2 = _pipe_stream()
    done2 = threading.Event()
    watch_stdin_for_shutdown(done2.set, stream=read_end2)
    os.close(writer2)
    assert done2.wait(timeout=2.0)
    read_end2.close()


def test_f1_get_state_matches_desktop_dto_keys(client: TestClient) -> None:
    """F1: GET /state serializes 'import' and 'doc_meta.title' (matching api.ts)."""
    body = client.get("/state", headers=AUTH).json()
    assert "import" in body and "import_" not in body
    assert "doc_meta" in body and "title" in body["doc_meta"]
    assert "doc_title" not in body
    assert "sources" in body["import"] and "validation" in body["import"]


def test_f2_reset_routes_through_reset_section_and_rejects_malformed(client: TestClient) -> None:
    """F2: both POST /reset and POST /control {_reset: True} restore defaults & audit."""
    client.post("/control", headers=AUTH,
                json={"tab": "page_setup", "control": "page.media", "path": "page.media", "value": "a5"})
    assert client.get("/state", headers=AUTH).json()["page"]["media"] == "a5"

    r_ctrl = client.post("/control", headers=AUTH,
                         json={"tab": "page_setup", "control": "page", "path": "page", "value": {"_reset": True}})
    assert r_ctrl.status_code == 200
    assert r_ctrl.json()["last_change"]["control"] == "reset.page"
    assert client.get("/state", headers=AUTH).json()["page"]["media"] == "a4"

    client.post("/control", headers=AUTH,
                json={"tab": "page_setup", "control": "page.media", "path": "page.media", "value": "letter"})
    r_ep = client.post("/reset", headers=AUTH,
                       json={"tab": "page_setup", "section": "page", "reason": "wave1_test"})
    assert r_ep.status_code == 200
    assert r_ep.json()["last_change"]["reason"] == "wave1_test"
    assert client.get("/state", headers=AUTH).json()["page"]["media"] == "a4"

    # Negative: malformed _reset and unknown section fail closed with 400
    bad1 = client.post("/control", headers=AUTH,
                       json={"tab": "page_setup", "control": "page", "path": "page", "value": {"_reset": "yes"}})
    assert bad1.status_code == 400
    bad2 = client.post("/reset", headers=AUTH,
                       json={"tab": "page_setup", "section": "nonexistent", "reason": "bad"})
    assert bad2.status_code == 400


def test_f3_no_fake_placeholder_in_tauri_binaries() -> None:
    """F3: apps/desktop/src-tauri/binaries must never contain a non-executable stub."""
    import subprocess
    import sys

    proc = subprocess.run(
        [sys.executable, "scripts/build_desktop_sidecar.py", "--check"],
        cwd=str(Path(__file__).resolve().parent.parent),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
