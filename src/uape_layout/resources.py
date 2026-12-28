"""Frozen-bundle resource and writable data-directory resolution.

Supports PyInstaller frozen bundles (``sys.frozen`` + ``sys._MEIPASS``),
installed wheels (``<sysconfig data>/share/uape_layout``), and source checkouts.
Writable app state (e.g., ``studio-state.json``, imports, exports) is routed to
a user-writable directory via :func:`default_data_dir` rather than ``_MEIPASS``.
"""

from __future__ import annotations

import os
import sys
import sysconfig
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running inside a frozen bundle (such as PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def bundle_root() -> Path:
    """Return the root directory containing read-only bundled assets."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass).resolve()
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def resolve_data_path(rel_path: str | Path) -> Path:
    """Resolve a bundled read-only data path relative to the bundle or repo root."""
    rel = Path(rel_path)
    if rel.is_absolute():
        return rel.resolve()

    primary = (bundle_root() / rel).resolve()
    if is_frozen():
        return primary

    if primary.exists():
        return primary

    wheel_data = (Path(sysconfig.get_path("data")) / "share" / "uape_layout" / rel).resolve()
    if wheel_data.exists():
        return wheel_data

    return primary


def default_data_dir(app_name: str = "UAPE-Studio") -> Path:
    """Return the writable application data directory.

    Precedence:
    1. ``UAPE_DATA_DIR`` environment variable (when non-empty).
    2. When frozen: ``%LOCALAPPDATA%\\<app_name>`` (or ``~/AppData/Local/<app_name>``
       on Windows), or ``$XDG_DATA_HOME/<app_name>`` / ``~/.local/share/<app_name>``
       on POSIX.
    3. Development mode: ``Path.cwd().resolve()``.
    """
    override = os.environ.get("UAPE_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()

    if is_frozen():
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return (Path(local_app_data) / app_name).resolve()
        if sys.platform == "win32":
            return (Path.home() / "AppData" / "Local" / app_name).resolve()
        xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
        if xdg_data:
            return (Path(xdg_data) / app_name).resolve()
        return (Path.home() / ".local" / "share" / app_name).resolve()

    return Path.cwd().resolve()
