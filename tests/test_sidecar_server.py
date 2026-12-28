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


def test_f4_export_omitted_directory_uses_custom_root_and_rejects_traversal(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F4: omitted directory resolves against configured export_dir; traversal -> 400; compile failure -> 422."""
    resp = client.post("/export/pdf", headers=AUTH, json={"filename": "custom.pdf"})
    assert resp.status_code == 200
    expected_target = (tmp_path / "exports" / "custom.pdf").resolve()
    assert Path(resp.json()["artifact"]).resolve() == expected_target
    assert expected_target.exists()

    bad_dir = client.post("/export/pdf", headers=AUTH, json={"directory": "/etc", "filename": "evil.pdf"})
    assert bad_dir.status_code == 400

    bad_name = client.post("/export/pdf", headers=AUTH, json={"filename": "../evil.pdf"})
    assert bad_name.status_code == 400

    import uape_layout.studio.render as studio_render

    def _boom(*_a, **_kw):
        raise RuntimeError("typst compile boom")

    monkeypatch.setattr(studio_render, "compile_typst_pdf", _boom)
    fail_compile = client.post("/export/pdf", headers=AUTH, json={"filename": "fail.pdf"})
    assert fail_compile.status_code == 422


def test_f5_readiness_on_lifespan_and_tauri_state(tmp_path: Path) -> None:
    """F5: on_ready fires via FastAPI lifespan; Rust persists SidecarReadyState + get_sidecar_ready."""
    events: list[str] = []
    adapter = OperatorStateAdapter(state_path=tmp_path / "state.json")
    app = create_app(adapter, token=TOKEN, export_dir=tmp_path / "exports", on_ready=lambda: events.append("ready"))
    with TestClient(app) as tc:
        assert events == ["ready"]
        assert tc.get("/health").status_code == 200

    root = Path(__file__).resolve().parent.parent
    main_rs = (root / "apps/desktop/src-tauri/src/main.rs").read_text(encoding="utf-8")
    assert "SidecarReadyState" in main_rs
    assert "fn get_sidecar_ready" in main_rs
    app_tsx = (root / "apps/desktop/src/App.tsx").read_text(encoding="utf-8")
    assert 'invoke<SidecarReadyPayload | null>("get_sidecar_ready")' in app_tsx


def test_f6_lifecycle_idempotent_shutdown_and_least_privilege_capabilities() -> None:
    """F6: capabilities exclude shell spawn/stdin/kill; Rust takes/drops CommandChild once."""
    import json

    root = Path(__file__).resolve().parent.parent
    caps = json.loads((root / "apps/desktop/src-tauri/capabilities/default.json").read_text(encoding="utf-8"))
    perms = set(caps.get("permissions", []))
    assert not (perms & {"shell:allow-spawn", "shell:allow-stdin-write", "shell:allow-kill"})

    main_rs = (root / "apps/desktop/src-tauri/src/main.rs").read_text(encoding="utf-8")
    assert "guard.take()" in main_rs
    assert "drop(child)" in main_rs


def test_f7_no_token_persisted_in_localstorage() -> None:
    """F7: bearer token stays in memory only — never written to localStorage."""
    root = Path(__file__).resolve().parent.parent
    api_ts = (root / "apps/desktop/src/lib/api.ts").read_text(encoding="utf-8")
    assert "localStorage" not in api_ts


def test_f8_thread_safe_writes_validation_parity_and_preview_stale(client: TestClient) -> None:
    """F8: concurrent writes serialized, validate_field rejects invalid values pre-mutation, preview_stale tracks geometry."""
    from concurrent.futures import ThreadPoolExecutor

    # Validation parity: bleed > 20mm rejected before mutation
    bad = client.post(
        "/control",
        headers=AUTH,
        json={"tab": "page_setup", "control": "page.bleed.top", "path": "page.bleed.top",
              "value": {"value": 25.0, "unit": "mm"}},
    )
    assert bad.status_code == 400
    assert client.get("/state", headers=AUTH).json()["page"]["bleed"]["top"]["value"] != 25.0

    # Geometry change marks preview stale; render/preview clears it
    ok = client.post(
        "/control",
        headers=AUTH,
        json={"tab": "page_setup", "control": "page.columns", "path": "page.columns", "value": 2},
    )
    assert ok.status_code == 200
    assert ok.json()["preview_stale"] is True
    assert client.get("/health").json()["preview_stale"] is True

    rendered = client.post("/render/preview", headers=AUTH, json={"pdfa": False})
    assert rendered.status_code == 200
    assert rendered.json()["preview_stale"] is False
    assert client.get("/health").json()["preview_stale"] is False

    # Concurrent writes: all 8 updates serialize cleanly and advance audit sequence by 8
    before_seq = client.get("/state", headers=AUTH).json()["audit"]["sequence"]

    def _write(i: int) -> int:
        r = client.post(
            "/control",
            headers=AUTH,
            json={"tab": "seo", "control": "seo.title", "path": "seo.title", "value": f"Title {i}"},
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_write, range(8)))
    assert all(s == 200 for s in statuses)
    after_seq = client.get("/state", headers=AUTH).json()["audit"]["sequence"]
    assert after_seq == before_seq + 8


def test_f10_stage_folder_and_desktop_ui_invariants(client: TestClient, tmp_path: Path) -> None:
    """F10: /import/stage-folder stages validated files; UI has PDF.js cleanup, unique IDs, and error handling."""
    folder = tmp_path / "book_src"
    folder.mkdir()
    (folder / "ch1.md").write_text("# Chapter 1\n\nBody.\n", encoding="utf-8")
    (folder / "ignored.exe").write_bytes(b"MZ")

    ok = client.post("/import/stage-folder", headers=AUTH, json={"directory": str(folder)})
    assert ok.status_code == 200
    assert ok.json()["staged"] == 1
    assert ok.json()["sources"][0]["name"] == "ch1.md"

    bad = client.post("/import/stage-folder", headers=AUTH, json={"directory": str(tmp_path / "missing")})
    assert bad.status_code == 400

    root = Path(__file__).resolve().parent.parent
    preview_tsx = (root / "apps/desktop/src/components/PreviewPane.tsx").read_text(encoding="utf-8")
    assert "renderTask?.cancel()" in preview_tsx
    assert "activeDoc.destroy()" in preview_tsx
    assert "clearCanvas" in preview_tsx
    assert "rendered ?" in preview_tsx

    links_tsx = (root / "apps/desktop/src/features/LinksNavigation.tsx").read_text(encoding="utf-8")
    assert 'id="mhref"' not in links_tsx
    assert 'id={`${kind}-href`}' in links_tsx

    import_tsx = (root / "apps/desktop/src/features/ImportAndFix.tsx").read_text(encoding="utf-8")
    assert "api.stageFolder(selected)" in import_tsx
    assert "<!-- staged folder:" not in import_tsx


