"""What a reader sees in a built-in ``python-stem`` figure.

The checks read the finished SVG back: glyph outlines are decoded from the
drawn paths and counted by font, so the tests can disagree with the
renderer's own geometry. A missing glyph shows up here as one repeated
``Last Resort`` box outline shared by every uncovered character.
"""
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from uape_layout.font_assurance import FONTS_DIR
from uape_layout.schema import DocumentManifest, StemPlotNode
from uape_layout.stem_runner import SandboxPolicy, compute_stem_cache_key, render_stem_blocks


def _render(code, tmp_path, name="chart"):
    node = StemPlotNode(id=f"stm_{name}", code=code)
    result = render_stem_blocks(
        DocumentManifest(blocks=[node]),
        tmp_path / f"{name}_root",
        tmp_path / f"{name}_cache",
        policy=SandboxPolicy(mode="auto"),
    )
    return node, result


def _glyph_defs(svg: bytes):
    """(glyph id, outline) for every font glyph definition in the SVG."""
    root = ET.fromstring(svg)
    return [
        (child.get("id"), child.get("d") or "")
        for element in root.iter() if element.tag.endswith("defs")
        for child in element
        if child.tag.endswith("path") and child.get("id")
    ]


TELUGU_CODE = (
    "import matplotlib.pyplot as plt\n"
    "plt.plot([0, 1, 2], [3, 1, 2])\n"
    "plt.title('ఆంధ్రప్రదేశ్ ఫలితాలు')\n"
    "plt.xlabel('శాతం (%)')\n"
    "plt.xticks([0, 1, 2], ['అ', 'బ', 'స'])\n"
)


def test_telugu_labels_render_with_real_glyphs(tmp_path):
    """Telugu text draws from Noto Sans Telugu, never the shared .notdef box."""
    node, result = _render(TELUGU_CODE, tmp_path, "telugu")
    assert result.diagnostics == []
    glyphs = _glyph_defs(result.artifacts[node.id].svg_abs_path.read_bytes())
    prefixes = Counter(glyph_id.rsplit("-", 1)[0] for glyph_id, _ in glyphs)
    assert not any(prefix.startswith("LastResort") for prefix in prefixes)
    assert any(prefix.startswith("NotoSansTelugu") for prefix in prefixes)
    assert len({outline for _, outline in glyphs}) >= 20


def test_latin_labels_still_render_from_dejavu(tmp_path):
    code = TELUGU_CODE.replace("ఆంధ్రప్రదేశ్ ఫలితాలు", "Andhra Pradesh Results").replace(
        "శాతం (%)", "Percent (%)"
    ).replace("['అ', 'బ', 'స']", "['A', 'B', 'C']")
    node, result = _render(code, tmp_path, "latin")
    assert result.diagnostics == []
    glyphs = _glyph_defs(result.artifacts[node.id].svg_abs_path.read_bytes())
    prefixes = Counter(glyph_id.rsplit("-", 1)[0] for glyph_id, _ in glyphs)
    assert prefixes["DejaVuSans"] >= 20
    assert not any(prefix.startswith("LastResort") for prefix in prefixes)


@pytest.mark.parametrize("label, char", [("Tamil title", "தமிழ்"), ("Chinese title", "中文标题")])
def test_a_script_with_no_font_is_refused_not_printed_as_boxes(tmp_path, label, char):
    code = (
        "import matplotlib.pyplot as plt\n"
        "plt.plot([0, 1], [0, 1])\n"
        f"plt.title('{char}')\n"
    )
    _, result = _render(code, tmp_path, label.split()[0].lower())
    assert result.artifacts == {}
    assert len(result.diagnostics) == 1
    assert "font" in result.diagnostics[0].stderr_excerpt.lower()


def test_more_than_one_populated_figure_is_refused(tmp_path):
    """Two populated figures must not silently lose the first one."""
    code = (
        "import matplotlib.pyplot as plt\n"
        "plt.figure(); plt.plot([0, 1], [0, 99]); plt.title('FIRST')\n"
        "plt.figure(); plt.plot([0, 1], [0, 1]); plt.title('SECOND')\n"
    )
    _, result = _render(code, tmp_path, "twofigs")
    assert result.artifacts == {}
    assert "more than one" in result.diagnostics[0].stderr_excerpt


def test_one_populated_figure_with_an_empty_sibling_still_draws(tmp_path):
    code = (
        "import matplotlib.pyplot as plt\n"
        "plt.figure()\n"
        "plt.figure(); plt.plot([0, 1], [0, 1])\n"
    )
    node, result = _render(code, tmp_path, "onefig")
    assert result.diagnostics == []
    assert node.id in result.artifacts


def test_cache_key_includes_the_injected_font_stack(tmp_path, monkeypatch):
    import uape_layout.font_assurance as font_assurance

    code = "import matplotlib.pyplot as plt\nplt.plot([0, 1])\n"
    with_vendored = compute_stem_cache_key(code)
    assert FONTS_DIR.is_dir()
    monkeypatch.setattr(font_assurance, "FONTS_DIR", tmp_path)
    assert compute_stem_cache_key(code) != with_vendored


def test_telugu_inside_mathtext_is_refused_not_drawn_as_boxes(tmp_path):
    """Mathtext renders with the DejaVu family, not the Telugu stack."""
    code = (
        "import matplotlib.pyplot as plt\n"
        "plt.plot([0, 1], [0, 1])\n"
        "plt.title('$ఆంధ్రప్రదేశ్$')\n"
    )
    _, result = _render(code, tmp_path, "telugumath")
    assert result.artifacts == {}
    assert "font" in result.diagnostics[0].stderr_excerpt.lower()


def test_invisible_text_does_not_gate_the_render(tmp_path):
    """A hidden label in an uncovered script must not block a good figure."""
    code = (
        "import matplotlib.pyplot as plt\n"
        "plt.plot([0, 1], [0, 1])\n"
        "plt.gca().text(0.5, 0.5, 'தமிழ்', visible=False)\n"
        "plt.title('Visible')\n"
    )
    node, result = _render(code, tmp_path, "invisible")
    assert result.diagnostics == []
    assert node.id in result.artifacts


def test_oversized_data_plot_is_refused_before_draw(tmp_path):
    """Plots carrying more than the data-point limit are refused with a clear
    message instead of crashing deep inside savefig with MemoryError."""
    code = (
        "import matplotlib.pyplot as plt\n"
        "import numpy as np\n"
        "fig, ax = plt.subplots(figsize=(2, 2))\n"
        "ax.plot(np.random.rand(150000), np.random.rand(150000))\n"
        "ax.set_title('huge')\n"
    )
    _, result = _render(code, tmp_path, "huge")
    assert result.artifacts == {}
    assert "data points" in result.diagnostics[0].stderr_excerpt
    assert "100000" in result.diagnostics[0].stderr_excerpt


def test_scatter_oversized_data_plot_is_refused(tmp_path):
    """Scatter is refused too: a PathCollection's point count lives in its offsets,
    not in ``get_sizes()`` (which is a scalar when all sizes match)."""
    code = (
        "import matplotlib.pyplot as plt\n"
        "import numpy as np\n"
        "fig, ax = plt.subplots(figsize=(2, 2))\n"
        "ax.scatter(np.random.rand(150000), np.random.rand(150000))\n"
    )
    _, result = _render(code, tmp_path, "huge_scatter")
    assert result.artifacts == {}
    assert "data points" in result.diagnostics[0].stderr_excerpt
