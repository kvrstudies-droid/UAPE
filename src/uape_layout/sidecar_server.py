"""UAPE desktop sidecar (Track B) — thin local HTTP wrapper around the
EXISTING Python engine.  No business logic lives here: every endpoint
delegates to the same modules the NiceGUI studio uses, so both frontends
share one authoritative state + validation core (INV-017/020 preserved).

Contract (docs/audits/2026-12-26-builder-instructions-glm-5.3-flash.md §B2):

* bound strictly to 127.0.0.1:<ephemeral port>; a per-launch bearer token
  gates every state-bearing route.  When Rust does not pass ``--token``,
  the sidecar generates one and prints a single JSON ``ready`` line on
  stdout (``{"event": "ready", "port": ..., "token": ...}``) for the
  Tauri core to read — the token is never hardcoded in JS.
* ``GET  /state``           -> ``OperatorStateAdapter.state`` (canonical JSON)
* ``POST /control``         -> ``OperatorStateAdapter.set_control`` (the ONLY
                               write gate — INV-017/020)
* ``POST /import/sanitize`` -> Tier-1 front-matter sanitization
                               (``uape_layout.studio.import_pipeline``)
* ``POST /import/run``      -> ``OperatorStateAdapter.run_import``
* ``POST /render/preview``  -> ``emit_typst_source`` + ``compile_typst_pdf``
* ``POST /export/pdf``      -> compile + evidence receipt under EXPORT_DIR
* process cleanup: the sidecar watches ``stdin``; EOF or a ``shutdown``
  line makes uvicorn exit cleanly, so closing the Tauri window
  terminates the (PyInstaller) child process tree on Windows instead of
  relying on ``process.kill()`` on a bootloader PID.

Run:  PYTHONPATH=src:. python -m uape_layout.sidecar_server
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.state import StudioState

SIDECAR_EXPORT_DIR = Path("studio-exports")

# The NiceGUI studio binds the OS webview; the dev server runs on 5173.
# Everything else (arbitrary websites) must not reach the sidecar.
_ALLOWED_ORIGINS = (
    "tauri://localhost",
    "http://tauri.localhost",
    "https://tauri.localhost",
    "http://localhost:5173",
)


class ControlRequest(BaseModel):
    tab: str
    control: str
    path: str
    value: Any = None


RESETTABLE_SECTIONS = frozenset({
    "page", "typography", "page.typography", "header", "footer",
    "seo", "social", "schema", "doc_meta", "marketing", "community",
})


class ResetRequest(BaseModel):
    tab: str
    section: str
    reason: str = "operator_reset"


class SanitizeRequest(BaseModel):
    name: str = "source"
    text: str


class ExportRequest(BaseModel):
    directory: str = str(SIDECAR_EXPORT_DIR)
    filename: str = "export.pdf"
    pdfa: bool = False


class RenderRequest(BaseModel):
    pdfa: bool = False


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _out_idempotency_key(state: StudioState) -> str:
    return "idem-" + hashlib.sha256(state.canonical_json().encode()).hexdigest()[:16]


def _evidence_path_for(export_dir: Path, idempotency_key: str) -> Path:
    return export_dir / f"evidence-{idempotency_key}.json"


def create_app(adapter: Optional[OperatorStateAdapter] = None, *, token: str,
               export_dir: Optional[Path] = None) -> FastAPI:
    """Build the sidecar FastAPI app.  ``adapter`` defaults to a fresh
    ``OperatorStateAdapter`` (state file ``studio-state.json`` beside the cwd)."""
    adapter = adapter or OperatorStateAdapter(state_path=Path("studio-state.json"))
    adapter.load_state()
    export_dir = Path(export_dir) if export_dir is not None else SIDECAR_EXPORT_DIR

    app = FastAPI(title="UAPE Desktop Sidecar", version="0.1.0", docs_url=None, redoc_url=None)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(_ALLOWED_ORIGINS),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def require_token(authorization: str = Header(default="")) -> None:
        expected = f"Bearer {token}"
        if not secrets.compare_digest(authorization or "", expected):
            raise HTTPException(status_code=401, detail="invalid or missing bearer token")

    @app.get("/health")
    def health() -> Dict[str, str]:
        # No state behind this route — safe without the token (liveness only).
        return {"status": "ok", "service": "uape-desktop-sidecar"}

    @app.get("/state", dependencies=[Depends(require_token)])
    def get_state() -> Dict[str, Any]:
        return adapter.state.model_dump(mode="json", by_alias=True)

    @app.post("/control", dependencies=[Depends(require_token)])
    def post_control(req: ControlRequest) -> Dict[str, Any]:
        # INV-017/020: the ONLY write gate.  Failures restore the prior state
        # inside set_control's caller contract — mirror StudioUI.write rollback.
        from uape_layout.studio.state import reset_section

        old = adapter.state
        try:
            if isinstance(req.value, dict) and "_reset" in req.value:
                if req.value != {"_reset": True} or req.path not in RESETTABLE_SECTIONS:
                    raise ValueError(f"invalid reset request for section {req.path!r}")
                adapter.state = reset_section(
                    adapter.state,
                    tab=req.tab,
                    section=req.path,
                    reason="operator_reset",
                )
            else:
                adapter.set_control(tab=req.tab, control=req.control, path=req.path, value=req.value)
            adapter.save_state()
        except Exception as exc:  # noqa: BLE001 — bounded rejection, state unchanged
            adapter.state = old
            raise HTTPException(status_code=400, detail=f"control rejected: {str(exc)[:160]}") from exc
        return {
            "audit_sequence": adapter.state.audit.sequence,
            "last_change": adapter.state.audit.changes[-1] if adapter.state.audit.changes else None,
        }

    @app.post("/reset", dependencies=[Depends(require_token)])
    def post_reset(req: ResetRequest) -> Dict[str, Any]:
        """INV-021: canonical section reset with audited reason."""
        from uape_layout.studio.state import reset_section

        old = adapter.state
        try:
            if req.section not in RESETTABLE_SECTIONS or not (req.reason or "").strip():
                raise ValueError(f"invalid reset section {req.section!r}")
            adapter.state = reset_section(
                adapter.state,
                tab=req.tab,
                section=req.section,
                reason=req.reason.strip(),
            )
            adapter.save_state()
        except Exception as exc:  # noqa: BLE001
            adapter.state = old
            raise HTTPException(status_code=400, detail=f"reset rejected: {str(exc)[:160]}") from exc
        return {
            "audit_sequence": adapter.state.audit.sequence,
            "last_change": adapter.state.audit.changes[-1] if adapter.state.audit.changes else None,
        }

    @app.post("/import/sanitize", dependencies=[Depends(require_token)])
    def import_sanitize(req: SanitizeRequest) -> Dict[str, Any]:
        from uape_layout.studio.import_pipeline import sanitize_front_matter

        entries = sanitize_front_matter(req.name, req.text)
        return {"file": req.name, "entries": [e.model_dump(mode="json") for e in entries]}

    @app.post("/import/run", dependencies=[Depends(require_token)])
    def import_run() -> Dict[str, Any]:
        report = adapter.run_import()
        adapter.save_state()
        return report

    @app.post("/render/preview", dependencies=[Depends(require_token)])
    def render_preview(req: RenderRequest) -> Dict[str, Any]:
        from uape_layout.studio.render import compile_typst_pdf, emit_typst_source

        out = adapter.derive(
            document_title=adapter.state.doc_meta.title or "Untitled Document",
            current_url=adapter.state.seo.canonical_url or "https://example.invalid/doc")
        source = emit_typst_source(adapter.state, out["resolved"])
        import tempfile

        with tempfile.TemporaryDirectory(prefix="uape-sidecar-") as tmpdir:
            typ_path = Path(tmpdir) / "preview.typ"
            typ_path.write_text(source, encoding="utf-8")
            pdf_bytes = compile_typst_pdf(typ_path, pdfa=bool(req.pdfa))
        import base64

        return {
            "media_type": "application/pdf",
            "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii"),
            "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        }

    @app.post("/export/pdf", dependencies=[Depends(require_token)])
    def export_pdf(req: ExportRequest) -> Dict[str, Any]:
        from uape_layout.studio.render import (
            compile_typst_pdf,
            emit_typst_source,
            resolve_export_target,
        )

        out = adapter.derive(
            document_title=adapter.state.doc_meta.title or "Untitled Document",
            current_url=adapter.state.seo.canonical_url or "https://example.invalid/doc")
        target = resolve_export_target(req.directory, req.filename, allowed_root=export_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        source = emit_typst_source(adapter.state, out["resolved"])
        typ_path = target.with_suffix(".typ")
        typ_path.write_text(source, encoding="utf-8")
        pdf_bytes = compile_typst_pdf(typ_path, pdfa=bool(req.pdfa))
        target.write_bytes(pdf_bytes)
        idem_key = _out_idempotency_key(adapter.state)
        payload = {
            "export_format": "pdfa-2u" if req.pdfa else "pdf",
            "artifact": str(target),
            "artifact_sha256": _sha256_file(target),
            "idempotency_key": idem_key,
            "resolved_metadata": out["resolved"],
            "boxes": _pdf_boxes(adapter.state),
            "state": "draft",  # backend-owned; never advanced by the UI/sidecar
        }
        evidence_file = _evidence_path_for(target.parent, idem_key)
        evidence_file.write_text(_json_dumps(payload), encoding="utf-8")
        return payload

    app.state.adapter = adapter  # exposed for tests / embedding
    return app


def _pdf_boxes(state: StudioState) -> Dict[str, Any]:
    """MediaBox/TrimBox/BleedBox in mm from typed state (same computation as
    ``uape_layout.studio.render.pdf_boxes`` — kept import-sidecar-local so the
    sidecar stays nicegui-free)."""
    from .studio.registry import TRIM_DEFAULTS_MM

    p = state.page
    mw, mh = TRIM_DEFAULTS_MM.get(p.media, TRIM_DEFAULTS_MM["custom"])
    if p.media == "custom":
        mw, mh = p.trim.width.mm(), p.trim.height.mm()
    if p.orientation == "landscape":
        mw, mh = mh, mw
    tw, th = p.trim.width.mm(), p.trim.height.mm()
    return {
        "mediabox_mm": [round(mw, 4), round(mh, 4)],
        "trimbox_mm": [round(tw, 4), round(th, 4)],
        "bleedbox_mm": [round(tw + p.bleed.inside.mm() + p.bleed.outside.mm(), 4),
                        round(th + p.bleed.top.mm() + p.bleed.bottom.mm(), 4)],
    }


def watch_stdin_for_shutdown(on_shutdown, stream=None) -> threading.Thread:
    """Watch ``stdin`` for EOF or a ``shutdown`` line (Track B §B2 process
    cleanup: closing the Tauri window closes stdin -> uvicorn exits cleanly
    instead of relying on ``process.kill()`` on a PyInstaller bootloader PID)."""
    def _watch() -> None:
        nonlocal stream
        stream = stream if stream is not None else sys.stdin
        try:
            for line in stream:
                if "shutdown" in (line or "").strip().lower():
                    break
        except (OSError, ValueError):
            pass
        on_shutdown()
    thread = threading.Thread(target=_watch, name="uape-sidecar-stdin", daemon=True)
    thread.start()
    return thread


def main() -> None:
    import uvicorn

    ap = argparse.ArgumentParser(description="UAPE desktop sidecar (Track B)")
    ap.add_argument("--host", default="127.0.0.1",
                    help="bind address — MUST stay loopback (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=0,
                    help="port; 0 picks a free ephemeral port (default 0)")
    ap.add_argument("--token", default=None,
                    help="bearer token; when omitted one is generated and printed "
                         "on stdout as a JSON ready line for the Tauri core")
    ap.add_argument("--state-file", default="studio-state.json")
    ap.add_argument("--no-stdin-watcher", action="store_true",
                    help="disable the stdin shutdown watcher (test harnesses)")
    args = ap.parse_args()

    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("sidecar must bind to loopback (127.0.0.1) — refusing to start")

    token = args.token or secrets.token_urlsafe(32)
    adapter = OperatorStateAdapter(state_path=Path(args.state_file))
    app = create_app(adapter, token=token)

    import socket

    if args.port == 0:
        # Reserve an ephemeral port now so the ready line can name it (uvicorn
        # would otherwise keep config.port at 0 and Rust could not connect).
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            chosen_port = int(sock.getsockname()[1])
    else:
        chosen_port = args.port

    config = uvicorn.Config(app, host=args.host, port=chosen_port,
                            log_level="warning", access_log=False)
    server = uvicorn.Server(config)

    def _shutdown() -> None:
        server.should_exit = True

    if not args.no_stdin_watcher:
        watch_stdin_for_shutdown(_shutdown)

    # Rust core reads the FIRST stdout line: {"event":"ready","port":...,"token":...}
    print(json.dumps({"event": "ready", "port": chosen_port,
                      "token": token, "state_file": args.state_file}), flush=True)
    server.run()


if __name__ == "__main__":
    main()
