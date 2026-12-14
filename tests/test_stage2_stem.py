# tests/test_stage2_stem.py
from pathlib import Path
import shutil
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
    md = "\n".join(
        [
            "# Signal Plot",
            "",
            f"{FENCE}python-stem",
            "import numpy as np",
            "import matplotlib.pyplot as plt",
            "",
            "x = np.linspace(0, 2 * np.pi, 100)",
            "y = np.sin(x) + 0.05 * np.random.randn(100)",
            "fig, ax = plt.subplots(figsize=(4, 2.5))",
            'ax.plot(x, y, label="Noisy Sine")',
            'ax.set_title("Deterministic Waveform")',
            "ax.legend()",
            "plt.show()",
            'plt.close("all")',
            FENCE,
            "",
        ]
    )
    manifest = DocumentManifest(doc_title="Test", blocks=parse_markdown_to_ir(md))
    policy = SandboxPolicy(mode="restricted_subprocess")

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
    policy = SandboxPolicy(mode="restricted_subprocess")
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
    assert (
        overridden.artifacts[stem.id].cache_key
        != first.artifacts[stem.id].cache_key
    )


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
        policy=SandboxPolicy(mode="restricted_subprocess"),
    )

    assert len(res.diagnostics) == 2
    assert isinstance(res.manifest.blocks[0], DiagnosticCalloutNode)
    assert "AST security policy" in res.manifest.blocks[0].summary
    assert isinstance(res.manifest.blocks[1], DiagnosticCalloutNode)
    assert isinstance(res.manifest.blocks[2], StemPlotNode)
    assert res.manifest.blocks[2].svg_rel_path == "assets/stem/stm_good.svg"
    assert isinstance(res.manifest.blocks[3], ParagraphNode)


def test_strict_bwrap_fails_closed_when_unavailable(tmp_path: Path) -> None:
    if shutil.which("bwrap") and shutil.which("prlimit"):
        pytest.skip("Host provides bwrap and prlimit.")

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
            policy=SandboxPolicy(
                mode="strict_bwrap",
                fail_closed_to_diagnostic=False,
            ),
        )
