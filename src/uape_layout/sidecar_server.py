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
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Optional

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


class StageFolderRequest(BaseModel):
    directory: str


class ExportRequest(BaseModel):
    directory: Optional[str] = None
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


_GEOMETRY_PREFIXES = ("page.", "typography.")
_GEOMETRY_SECTIONS = frozenset({"page", "typography", "page.typography"})


def create_app(adapter: Optional[OperatorStateAdapter] = None, *, token: str,
               export_dir: Optional[Path] = None,
               on_ready: Optional[Callable[[], None]] = None,
               ui_dist: Optional[Path] = None) -> FastAPI:
    """Build the sidecar FastAPI app.  ``adapter`` defaults to a fresh
    ``OperatorStateAdapter`` (state file ``studio-state.json`` beside the cwd)."""
    adapter = adapter or OperatorStateAdapter(state_path=Path("studio-state.json"))
    adapter.load_state()
    export_dir = Path(export_dir) if export_dir is not None else SIDECAR_EXPORT_DIR
    state_lock = threading.RLock()
    preview_state: Dict[str, Any] = {"stale": False}

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        if on_ready is not None:
            on_ready()
        yield

    app = FastAPI(
        title="UAPE Desktop Sidecar",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        lifespan=_lifespan,
    )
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
    def health() -> Dict[str, Any]:
        # No state behind this route — safe without the token (liveness only).
        return {
            "status": "ok",
            "service": "uape-desktop-sidecar",
            "preview_stale": bool(preview_state["stale"]),
        }

    @app.get("/state", dependencies=[Depends(require_token)])
    def get_state() -> Dict[str, Any]:
        with state_lock:
            return adapter.state.model_dump(mode="json", by_alias=True)

    @app.post("/control", dependencies=[Depends(require_token)])
    def post_control(req: ControlRequest) -> Dict[str, Any]:
        # INV-017/020: the ONLY write gate.  Failures restore the prior state
        # inside set_control's caller contract — mirror StudioUI.write rollback.
        from uape_layout.studio.state import reset_section
        from uape_layout.studio.validation import validate_field

        with state_lock:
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
                    if req.path in _GEOMETRY_SECTIONS:
                        preview_state["stale"] = True
                else:
                    findings = validate_field(req.path, req.value)
                    errors = [f for f in findings if f.severity == "error"]
                    if errors:
                        raise ValueError(f"{errors[0].rule}: {errors[0].message}")
                    adapter.set_control(tab=req.tab, control=req.control, path=req.path, value=req.value)
                    if req.path.startswith(_GEOMETRY_PREFIXES):
                        preview_state["stale"] = True
                adapter.save_state()
            except Exception as exc:  # noqa: BLE001 — bounded rejection, state unchanged
                adapter.state = old
                raise HTTPException(status_code=400, detail=f"control rejected: {str(exc)[:160]}") from exc
            return {
                "audit_sequence": adapter.state.audit.sequence,
                "last_change": adapter.state.audit.changes[-1] if adapter.state.audit.changes else None,
                "preview_stale": bool(preview_state["stale"]),
            }

    @app.post("/reset", dependencies=[Depends(require_token)])
    def post_reset(req: ResetRequest) -> Dict[str, Any]:
        """INV-021: canonical section reset with audited reason."""
        from uape_layout.studio.state import reset_section

        with state_lock:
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
                if req.section in _GEOMETRY_SECTIONS:
                    preview_state["stale"] = True
                adapter.save_state()
            except Exception as exc:  # noqa: BLE001
                adapter.state = old
                raise HTTPException(status_code=400, detail=f"reset rejected: {str(exc)[:160]}") from exc
            return {
                "audit_sequence": adapter.state.audit.sequence,
                "last_change": adapter.state.audit.changes[-1] if adapter.state.audit.changes else None,
                "preview_stale": bool(preview_state["stale"]),
            }

    @app.post("/import/sanitize", dependencies=[Depends(require_token)])
    def import_sanitize(req: SanitizeRequest) -> Dict[str, Any]:
        from uape_layout.studio.import_pipeline import sanitize_front_matter

        entries = sanitize_front_matter(req.name, req.text)
        return {"file": req.name, "entries": [e.model_dump(mode="json") for e in entries]}

    @app.post("/import/stage-folder", dependencies=[Depends(require_token)])
    def import_stage_folder(req: StageFolderRequest) -> Dict[str, Any]:
        """Stage validated source files from an operator-selected folder (F10)."""
        from uape_layout.studio.import_pipeline import ALLOWED_FORMATS, MAX_SOURCE_SIZE

        folder_text = (req.directory or "").strip()
        if not folder_text:
            raise HTTPException(status_code=400, detail="directory must not be empty")
        folder = Path(folder_text)
        if folder.is_symlink() or not folder.is_dir():
            raise HTTPException(status_code=400, detail="selected path must be a non-symlink directory")

        staged_rows: list[Dict[str, Any]] = []
        for entry in sorted(folder.iterdir(), key=lambda p: p.name):
            if entry.is_symlink() or not entry.is_file():
                continue
            ext = entry.suffix.lower().lstrip(".")
            if ext not in ALLOWED_FORMATS:
                continue
            raw = entry.read_bytes()
            if len(raw) > MAX_SOURCE_SIZE:
                raise HTTPException(status_code=400, detail=f"source '{entry.name}' exceeds size limit")
            staged_rows.append({
                "name": entry.name,
                "format": ext,
                "path": str(entry.resolve()),
                "content": raw.decode("utf-8", errors="replace"),
            })
        if not staged_rows:
            raise HTTPException(status_code=400, detail="no supported source files found in folder")

        with state_lock:
            old = adapter.state
            try:
                existing = [dict(s) for s in adapter.state.import_.sources]
                adapter.set_control(
                    tab="import",
                    control="import.sources",
                    path="import.sources",
                    value=existing + staged_rows,
                )
                adapter.save_state()
            except Exception as exc:  # noqa: BLE001
                adapter.state = old
                raise HTTPException(status_code=400, detail=f"stage folder rejected: {str(exc)[:160]}") from exc
            return {"staged": len(staged_rows), "sources": adapter.state.import_.sources}

    @app.post("/import/run", dependencies=[Depends(require_token)])
    def import_run() -> Dict[str, Any]:
        with state_lock:
            report = adapter.run_import()
            adapter.save_state()
            return report

    @app.post("/render/preview", dependencies=[Depends(require_token)])
    def render_preview(req: RenderRequest) -> Dict[str, Any]:
        from uape_layout.studio.render import compile_typst_pdf, emit_typst_source
        import base64
        import tempfile

        with state_lock:
            try:
                out = adapter.derive(
                    document_title=adapter.state.doc_meta.title or "Untitled Document",
                    current_url=adapter.state.seo.canonical_url or "https://example.invalid/doc")
                source = emit_typst_source(adapter.state, out["resolved"])
                with tempfile.TemporaryDirectory(prefix="uape-sidecar-") as tmpdir:
                    typ_path = Path(tmpdir) / "preview.typ"
                    typ_path.write_text(source, encoding="utf-8")
                    pdf_bytes = compile_typst_pdf(typ_path, pdfa=bool(req.pdfa))
            except Exception as exc:  # noqa: BLE001 — stable 4xx instead of raw 500
                raise HTTPException(status_code=422, detail=f"preview render failed: {str(exc)[:160]}") from exc
            preview_state["stale"] = False
            return {
                "media_type": "application/pdf",
                "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii"),
                "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
                "preview_stale": False,
            }

    @app.post("/export/pdf", dependencies=[Depends(require_token)])
    def export_pdf(req: ExportRequest) -> Dict[str, Any]:
        from uape_layout.studio.render import (
            compile_typst_pdf,
            emit_typst_source,
            resolve_export_target,
        )

        with state_lock:
            req_dir = str(export_dir) if req.directory is None else req.directory
            try:
                target = resolve_export_target(req_dir, req.filename, allowed_root=export_dir)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=f"invalid export target: {str(exc)[:160]}") from exc

            try:
                out = adapter.derive(
                    document_title=adapter.state.doc_meta.title or "Untitled Document",
                    current_url=adapter.state.seo.canonical_url or "https://example.invalid/doc")
                target.parent.mkdir(parents=True, exist_ok=True)
                source = emit_typst_source(adapter.state, out["resolved"])
                typ_path = target.with_suffix(".typ")
                typ_path.write_text(source, encoding="utf-8")
                pdf_bytes = compile_typst_pdf(typ_path, pdfa=bool(req.pdfa))
                target.write_bytes(pdf_bytes)
            except Exception as exc:  # noqa: BLE001 — stable 4xx instead of raw 500
                raise HTTPException(status_code=422, detail=f"export compile failed: {str(exc)[:160]}") from exc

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

    if ui_dist is not None:
        dist_dir = Path(ui_dist)
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            from fastapi.responses import HTMLResponse
            from fastapi.staticfiles import StaticFiles

            assets_dir = dist_dir / "assets"
            if assets_dir.is_dir():
                app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="studio-ui-assets")

            raw_html = index_file.read_text(encoding="utf-8")
            bootstrap = f"<script>window.__UAPE_SIDECAR__ = {json.dumps({'baseUrl': '', 'token': token})};</script>"
            if "</head>" in raw_html:
                served_html = raw_html.replace("</head>", f"{bootstrap}</head>", 1)
            else:
                served_html = bootstrap + raw_html

            @app.get("/", include_in_schema=False)
            def serve_studio_ui() -> HTMLResponse:
                return HTMLResponse(content=served_html)

    app.state.adapter = adapter  # exposed for tests / embedding
    app.state.lock = state_lock
    app.state.preview_state = preview_state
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
    ap.add_argument("--serve-ui", action="store_true",
                    help="serve the built React UI (apps/desktop/dist) on / for standalone browser mode")
    ap.add_argument("--ui-dist", default=None,
                    help="explicit path to built React UI dist directory (implies --serve-ui)")
    args = ap.parse_args()

    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("sidecar must bind to loopback (127.0.0.1) — refusing to start")

    import socket

    family = socket.AF_INET6 if ":" in args.host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((args.host, args.port))
    sock.listen(128)
    chosen_port = int(sock.getsockname()[1])

    def _emit_ready() -> None:
        # Rust core reads the FIRST stdout line: {"event":"ready","port":...,"token":...}
        # Emitted from FastAPI lifespan startup after the socket is bound & listening.
        print(json.dumps({"event": "ready", "port": chosen_port,
                          "token": token, "state_file": args.state_file}), flush=True)

    token = args.token or secrets.token_urlsafe(32)
    adapter = OperatorStateAdapter(state_path=Path(args.state_file))
    ui_dist: Optional[Path] = None
    if args.ui_dist:
        ui_dist = Path(args.ui_dist)
    elif args.serve_ui:
        ui_dist = Path(__file__).resolve().parents[2] / "apps" / "desktop" / "dist"
    app = create_app(adapter, token=token, on_ready=_emit_ready, ui_dist=ui_dist)

    config = uvicorn.Config(app, host=args.host, port=chosen_port,
                            log_level="warning", access_log=False)
    server = uvicorn.Server(config)

    def _shutdown() -> None:
        server.should_exit = True

    if not args.no_stdin_watcher:
        watch_stdin_for_shutdown(_shutdown)

    try:
        server.run(sockets=[sock])
    finally:
        sock.close()


if __name__ == "__main__":
    main()
