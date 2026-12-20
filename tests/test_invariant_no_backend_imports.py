"""INV-001 regression pin — shapely/ortools are never imported into the compiler.

The release gate (``scripts/build_release_manifest.py``, check
``INV-001-compiler-no-shapely-ortools``) machine-checks this on the built
artifact in a clean venv.  This test pins the same invariant in the regular
suite so a future ``uape_layout/__init__.py`` (or compiler-module) change
cannot silently re-introduce the eager import chain that violated INV-001 on
2026-12-19 (PEP 562 lazy exports replaced it — see the ``__init__`` docstring).

The check runs in a fresh interpreter with the arena backends INSTALLED and
AVAILABLE: if merely importing the compiler graph pulls ``shapely`` or
``ortools`` into ``sys.modules``, the test fails.  Importing them *on purpose*
(vision-geometry tooling in its own tool process) remains legal — the second
test asserts the lazy exports still resolve, keeping backward compatibility.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Compiler-side import graph — mirrors the release gate's INV-001 fixture
# (scripts/build_release_manifest.py) one import per line.
COMPILER_IMPORTS = [
    "uape_layout",
    "uape_layout.markdown_figures",
    "uape_layout.plugin_pipeline",
    "uape_layout.stem_runner",
    "uape_layout.rendering_harness",
    "uape_layout.figure_ir",
    "uape_layout.renderer_registry",
    "uape_layout.schema",
    "uape_layout.ast_guard",
]

PROBE = """
import sys
imports = {imports!r}
for mod in imports:
    __import__(mod)
bad = sorted(
    m for m in sys.modules
    if m in ("shapely", "ortools")
    or m.startswith("shapely.")
    or m.startswith("ortools.")
)
print("INV001-BAD:" + ",".join(bad))
raise SystemExit(1 if bad else 0)
"""


def _run_probe(body: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    child_path = [p for p in sys.path if p]
    env["PYTHONPATH"] = os.pathsep.join(child_path)
    return subprocess.run(
        [sys.executable, "-c", body],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
        timeout=180,
    )


def test_compiler_import_graph_never_pulls_arena_backends() -> None:
    """INV-001: importing every compiler module leaves shapely/ortools out of sys.modules."""
    probe = PROBE.format(imports=COMPILER_IMPORTS)
    res = _run_probe(probe)
    assert res.returncode == 0, (
        "INV-001 VIOLATED: the compiler import graph pulled arena backends into "
        f"sys.modules.\nstdout: {res.stdout}\nstderr: {res.stderr}"
    )
    assert "INV001-BAD:" in res.stdout


def test_lazy_exports_still_resolve_on_demand() -> None:
    """Backward compat: the PEP 562 lazy exports resolve when explicitly requested."""
    probe = """
from uape_layout import (
    ContourExtractionEngine,
    Stage3BatchResult,
    enrich_manifest_geometry,
    render_stem_blocks,
)
assert ContourExtractionEngine is not None
assert Stage3BatchResult is not None
assert callable(enrich_manifest_geometry)
assert callable(render_stem_blocks)
print("LAZY-OK")
"""
    res = _run_probe(probe)
    assert res.returncode == 0, (
        f"lazy exports failed to resolve:\nstdout: {res.stdout}\nstderr: {res.stderr}"
    )
    assert "LAZY-OK" in res.stdout
