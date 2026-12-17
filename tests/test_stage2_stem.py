# tests/test_stage2_stem.py
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentManifest,
    ParagraphNode,
    StemPlotNode,
)
from uape_layout.stem_runner import (
    SandboxEnvironmentError,
    SandboxPolicy,
    render_stem_blocks,
)

FENCE = "`" * 3


def test_deterministic_byte_identical_svg_and_png(tmp_path: Path) -> None:
    md = (
        "# Signal Plot\n\n"
        f"{FENCE}python-stem\n"
        "import numpy as np\n"
        "import matplotlib.pyplot as plt\n\n"
        "x = np.linspace(0, 2 * np.pi, 100)\n"
        "y = np.sin(x) + 0.05 * np.random.randn(100)\n"
        "fig, ax = plt.subplots(figsize=(4, 2.5))\n"
        'ax.plot(x, y, label="Noisy Sine")\n'
        'ax.set_title("Deterministic Waveform")\n'
        "ax.legend()\n"
        "plt.show()\n"
        'plt.close("all")\n'
        f"{FENCE}\n"
    )
    manifest = DocumentManifest(doc_title="Test", blocks=parse_markdown_to_ir(md))
    policy = SandboxPolicy(mode="auto")

    res1 = render_stem_blocks(
        manifest=manifest,
        typst_root_dir=tmp_path / "run1_root",
        cache_dir=tmp_path / "run1_cache",
        policy=policy,
    )
    res2 = render_stem_blocks(
        manifest=manifest,
        typst_root_dir=tmp_path / "run2_root",
        cache_dir=tmp_path / "run2_cache",
        policy=policy,
    )

    assert len(res1.artifacts) == 1
    assert len(res1.diagnostics) == 0

    art1 = next(iter(res1.artifacts.values()))
    art2 = next(iter(res2.artifacts.values()))

    assert art1.from_cache is False
    assert art2.from_cache is False
    assert art1.svg_rel_path.startswith("assets/stem/")
    assert art1.svg_abs_path.read_bytes() == art2.svg_abs_path.read_bytes()
    assert art1.alpha_png_path.read_bytes() == art2.alpha_png_path.read_bytes()

    png_bytes = art1.alpha_png_path.read_bytes()
    assert png_bytes[:8] == b"\x89PNG\r\n\x1a\n"


def test_cache_hit_and_palette_override_key_separation(tmp_path: Path) -> None:
    stem = StemPlotNode(
        id="stm_0001_abcd1234",
        code="import matplotlib.pyplot as plt\nplt.plot([0, 1], [1, 2])\n",
    )
    manifest = DocumentManifest(blocks=[stem])
    policy = SandboxPolicy(mode="auto")
    cache_dir = tmp_path / "shared_cache"

    first = render_stem_blocks(manifest, tmp_path / "r1", cache_dir, policy=policy)
    assert first.artifacts[stem.id].from_cache is False

    second = render_stem_blocks(manifest, tmp_path / "r2", cache_dir, policy=policy)
    assert second.artifacts[stem.id].from_cache is True

    overridden = render_stem_blocks(
        manifest,
        tmp_path / "r3",
        cache_dir,
        policy=policy,
        palette_overrides={stem.id: "okabe_ito"},
    )
    assert overridden.artifacts[stem.id].from_cache is False
    assert overridden.artifacts[stem.id].cache_key != first.artifacts[stem.id].cache_key


def test_non_halting_resilience_on_ast_and_runtime_errors(tmp_path: Path) -> None:
    forbidden = StemPlotNode(
        id="stm_bad_import",
        code="import os\nimport matplotlib.pyplot as plt\nplt.plot([1, 2])\n",
    )
    empty_fig = StemPlotNode(
        id="stm_empty",
        code="import matplotlib.pyplot as plt\nfig = plt.figure()\n",
    )
    good = StemPlotNode(
        id="stm_good",
        code="import matplotlib.pyplot as plt\nplt.plot([0, 1], [0, 1])\n",
    )
    para = ParagraphNode(id="par_tail", spans=[])

    manifest = DocumentManifest(blocks=[forbidden, empty_fig, good, para])
    res = render_stem_blocks(
        manifest,
        tmp_path / "root",
        tmp_path / "cache",
        policy=SandboxPolicy(mode="auto"),
    )

    assert len(res.diagnostics) == 2
    assert isinstance(res.manifest.blocks[0], DiagnosticCalloutNode)
    assert "AST security policy" in res.manifest.blocks[0].summary
    assert isinstance(res.manifest.blocks[1], DiagnosticCalloutNode)
    assert isinstance(res.manifest.blocks[2], StemPlotNode)
    assert res.manifest.blocks[2].svg_rel_path == "assets/stem/stm_good.svg"
    assert isinstance(res.manifest.blocks[3], ParagraphNode)


@pytest.mark.parametrize("missing_tool", ["bwrap", "prlimit"])
def test_strict_bwrap_fails_closed_when_unavailable(tmp_path: Path, monkeypatch, missing_tool: str) -> None:
    real_which = shutil.which
    monkeypatch.setattr(shutil, "which", lambda name: None if name == missing_tool else real_which(name))

    stem = StemPlotNode(
        id="stm_strict",
        code="import matplotlib.pyplot as plt\nplt.plot([1, 2])\n",
    )
    manifest = DocumentManifest(blocks=[stem])

    with pytest.raises(SandboxEnvironmentError):
        render_stem_blocks(
            manifest,
            tmp_path / "root",
            tmp_path / "cache",
            policy=SandboxPolicy(mode="strict_bwrap", fail_closed_to_diagnostic=False),
        )

    result = render_stem_blocks(
        manifest,
        tmp_path / "root",
        tmp_path / "cache",
        policy=SandboxPolicy(mode="strict_bwrap"),
    )
    assert not result.artifacts
    assert len(result.diagnostics) == 1
    assert isinstance(result.manifest.blocks[0], DiagnosticCalloutNode)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux /bin/sh and ulimit fallback")
@pytest.mark.parametrize("missing_tool", ["bwrap", "prlimit"])
def test_auto_fallback_is_restricted_and_non_equivalent(tmp_path: Path, monkeypatch, missing_tool: str) -> None:
    real_which = shutil.which
    real_run = subprocess.run
    commands = []
    monkeypatch.setattr(shutil, "which", lambda name: None if name == missing_tool else real_which(name))

    def record_run(cmd, *args, **kwargs):
        commands.append(cmd)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", record_run)
    manifest = DocumentManifest(
        blocks=[
            StemPlotNode(id="allowed", code="import matplotlib.pyplot as plt\nplt.plot([0, 1])"),
            StemPlotNode(id="forbidden", code="import os"),
        ]
    )
    result = render_stem_blocks(
        manifest,
        tmp_path / "root",
        tmp_path / "cache",
        policy=SandboxPolicy(mode="auto"),
    )
    assert set(result.artifacts) == {"allowed"}
    assert len(result.diagnostics) == 1
    assert isinstance(result.manifest.blocks[1], DiagnosticCalloutNode)
    assert commands and commands[0][0] == "/bin/sh"
    assert "ulimit -t" in commands[0][2]
    assert not any(cmd[0] == "bwrap" for cmd in commands)


@pytest.mark.skipif(
    sys.platform != "linux" and os.environ.get("UAPE_REQUIRE_STRICT_TOOLS") != "1",
    reason="Bubblewrap is Linux-only",
)
def test_strict_bwrap_executes_real_sandbox(tmp_path: Path, monkeypatch) -> None:
    if sys.platform != "linux":
        pytest.fail("Strict CI requires Linux Bubblewrap; provisioning failed.")
    bwrap = shutil.which("bwrap")
    if not bwrap:
        sibling = Path(sys.executable).with_name("bwrap")
        if sibling.is_file() and os.access(sibling, os.X_OK):
            bwrap = str(sibling)
    if not bwrap or not shutil.which("prlimit"):
        if os.environ.get("UAPE_REQUIRE_STRICT_TOOLS") == "1":
            pytest.fail("Strict CI requires bwrap and prlimit; provisioning failed.")
        pytest.skip(
            "bwrap/prlimit not provisioned on this host "
            "(environment-conditional, not a product defect: CI provisions bubblewrap "
            "and runs this test with UAPE_REQUIRE_STRICT_TOOLS=1 — see "
            "AGENTS.md 'Decisions already recorded' and ADR-0002 closure record)"
        )

    monkeypatch.setenv("PATH", str(Path(bwrap).parent) + os.pathsep + os.environ.get("PATH", ""))
    real_run = subprocess.run
    commands = []

    def record_run(cmd, *args, **kwargs):
        commands.append(cmd)
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", record_run)
    with tempfile.TemporaryDirectory(prefix="uape_bwrap_host_", dir="/tmp") as host_dir:
        sentinel = Path(host_dir) / "sentinel.npy"
        np.save(sentinel, np.array([1, 2]))
        code = (
            "import numpy as np\n"
            "import matplotlib.pyplot as plt\n"
            "try:\n"
            f"    np.load({str(sentinel)!r})\n"
            "except FileNotFoundError:\n"
            "    pass\n"
            "else:\n"
            "    raise RuntimeError('host sentinel unexpectedly visible')\n"
            "plt.plot([0, 1])\n"
        )
        stem = StemPlotNode(id="real_bwrap", code=code)
        result = render_stem_blocks(
            DocumentManifest(blocks=[stem]),
            tmp_path / "root",
            tmp_path / "cache",
            policy=SandboxPolicy(mode="strict_bwrap", fail_closed_to_diagnostic=False),
        )
    assert not result.diagnostics
    artifact = result.artifacts[stem.id]
    assert artifact.svg_abs_path.read_bytes().startswith(b"<?xml")
    assert artifact.alpha_png_path.read_bytes().startswith(b"\x89PNG")
    assert commands and commands[0][0] == "bwrap"
    assert "--unshare-all" in commands[0]
    assert "--die-with-parent" in commands[0]
    assert "--ro-bind" in commands[0] and "/usr" in commands[0]
    assert "--tmpfs" in commands[0] and "/tmp" in commands[0]
    assert "--bind" in commands[0] and "/work" in commands[0]
    assert "prlimit" in commands[0] and "--cpu=5" in commands[0]
