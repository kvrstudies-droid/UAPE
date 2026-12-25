"""Shared helpers for the python-stem hardening harness."""
import json, math, sys, time
from pathlib import Path
import shutil, tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from uape_layout.schema import DocumentManifest, StemPlotNode
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks, compute_stem_cache_key

REPO = Path(__file__).resolve().parents[2]
EVID = REPO / "docs/verification/python-stem-hardening-2026-12-25"

def render_code(code, tmpdir, name="chart", policy_mode="auto", palette=None):
    """Render a single python-stem block; return (artifacts, diagnostics, elapsed_ms)."""
    tmp = Path(tmpdir)
    node = StemPlotNode(id=f"stm_{name}", code=code)
    t0 = time.perf_counter()
    result = render_stem_blocks(
        DocumentManifest(blocks=[node]),
        tmp / "root", tmp / "cache",
        policy=SandboxPolicy(mode=policy_mode),
        palette_overrides={node.id: palette} if palette else None,
    )
    elapsed = (time.perf_counter() - t0) * 1000.0
    return node, result, elapsed

def glyph_prefixes(svg_bytes):
    from xml.etree import ElementTree as ET
    root = ET.fromstring(svg_bytes)
    ids = [c.get("id") for e in root.iter() if e.tag.endswith("defs")
           for c in e if c.tag.endswith("path") and c.get("id")]
    return ids

def png_size(paths):
    from PIL import Image
    with Image.open(paths) as img:
        return img.size

def sha256_file(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def body_hash(svg_bytes, png_bytes):
    import hashlib
    h = hashlib.sha256()
    h.update(svg_bytes); h.update(b"\0"); h.update(png_bytes)
    return h.hexdigest()

def true_row_metrics(text=None):
    pass
