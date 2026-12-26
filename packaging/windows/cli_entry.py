"""PyInstaller entry script for uape-render.exe (Windows console CLI)."""
from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    _REPO_ROOT = Path(__file__).resolve().parents[2]
    for _entry in (str(_REPO_ROOT), str(_REPO_ROOT / "src")):
        if _entry not in sys.path:
            sys.path.insert(0, _entry)

from uape_layout.cli import main

if __name__ in {"__main__", "__mp_main__"}:
    multiprocessing.freeze_support()
    sys.exit(main())
