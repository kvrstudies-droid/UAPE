"""Windows GUI launcher for UAPE Operator Studio (MVP 01)."""
from __future__ import annotations

import argparse
import logging
import multiprocessing
import os
import socket
import sys
from pathlib import Path
from typing import List, Optional

if not getattr(sys, "frozen", False):
    _REPO_ROOT = Path(__file__).resolve().parents[2]
    for _entry in (str(_REPO_ROOT), str(_REPO_ROOT / "src")):
        if _entry not in sys.path:
            sys.path.insert(0, _entry)

from uape_layout.resources import default_data_dir


def prepare_data_dir(app_name: str = "UAPE-Studio") -> Path:
    """Resolve and ensure the writable user data directory exists."""
    data_dir = default_data_dir(app_name)
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def _redirect_stdio_if_missing(data_dir: Path) -> None:
    """Ensure stdout/stderr are writable when running under console=False on Windows."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        log_dir = data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = (log_dir / "studio.log").open("a", encoding="utf-8", buffering=1)
    except OSError:
        log_file = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = log_file
    if sys.stderr is None:
        sys.stderr = log_file


def find_free_port(host: str = "127.0.0.1", start_port: int = 8080, max_attempts: int = 50) -> int:
    """Find an available TCP port starting at ``start_port``."""
    for port in range(start_port, start_port + max(1, max_attempts)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main(argv: Optional[List[str]] = None) -> int:
    multiprocessing.freeze_support()

    ap = argparse.ArgumentParser(description="Launch UAPE Operator Studio (MVP 01)")
    ap.add_argument("--host", default="127.0.0.1", help="Bind address (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=None, help="Port (default: first free port from 8080)")
    ap.add_argument(
        "--show",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Open default browser automatically (default: true)",
    )
    ap.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Override writable UAPE Studio data directory",
    )
    args, _extra = ap.parse_known_args(argv)

    if args.data_dir is not None:
        os.environ["UAPE_DATA_DIR"] = str(args.data_dir.expanduser().resolve())

    data_dir = prepare_data_dir("UAPE-Studio")
    _redirect_stdio_if_missing(data_dir)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    port = args.port if args.port is not None else find_free_port(args.host, start_port=8080)

    # Import studio_app only after UAPE_DATA_DIR / stdio are prepared, because
    # studio_app initializes _DATA_DIR and registers pages on import.
    import studio_app  # noqa: F401
    from nicegui import ui

    ui.run(
        host=args.host,
        port=port,
        title="UAPE Operator Studio",
        show=args.show,
        reload=False,
    )
    return 0


if __name__ in {"__main__", "__mp_main__"}:
    sys.exit(main())
