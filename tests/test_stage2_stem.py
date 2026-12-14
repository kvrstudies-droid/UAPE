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


def test_deterministic_byte_identical_svg_and_png(tmp_path: Path) -> None:
    md = """# Signal Plot

```python-stem
import numpy as np
import matplotlib.pyplot as plt

x = np.linspace(0, 2 * np.pi, 100)
y = np.sin(x) + 0.05 * np.random.randn(100)
fig, ax = plt.subplots(figsize=(4, 2.5))
ax.plot(x, y, label="Noisy Sine")
ax.set_title("Deterministic Waveform")
ax.legend()
plt.show()
plt.close("all")
