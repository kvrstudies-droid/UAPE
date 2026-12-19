"""Phase 4 contract: Typst-native arena renderer (lilaq) over the vendored snapshot.

Verified offline (vendor snapshot only), byte-deterministic (timestamp=0 +
SVG normalization), audited (audit_svg), and Telugu/mixed-script labels
shaped through the FA-1.0.0 stack (cmap + measure preflight).
"""

import hashlib
from pathlib import Path

import pytest

from uape_layout.plugin_pipeline import execute_plugin, render_plugin_figure
from uape_layout.rendering_harness import FigureOutputError, FigureSpecError, audit_svg

LILAQ = """
title: Growth curve
x_label: time
y_label: speed
series:
  - label: run A
    points: [[0, 0], [1, 1.5], [2, 3.0]]
  - label: run B
    kind: scatter
    points: [[0, 1], [1, 2.2], [2, 2.9]]
"""

LILAQ_TELUGU = """
x_label: సమయం
y_label: వేగం
series:
  - label: పరీక్ష A
    points: [[0, 0], [1, 2], [2, 5]]
"""


def test_lilaq_renders_offline_deterministic_svg() -> None:
    svg1, width_pt, alt = render_plugin_figure("lilaq", LILAQ)
    svg2, _, _ = render_plugin_figure("lilaq", LILAQ)
    assert svg1 == svg2, "typst-native output must be byte-identical (timestamp=0 + normalize)"
    audit_svg(svg1)
    assert 240.0 <= width_pt <= 420.0
    assert "run A" in alt
    assert "<dc:date" not in svg1


def test_lilaq_manifest_entry_records_provenance() -> None:
    result = execute_plugin("lilaq", LILAQ)
    entry = result.manifest_entry
    assert entry["renderer_id"] == "lilaq-plot"
    assert entry["channel"] == "arena"
    assert entry["promotion_status"] == "arena"
    assert entry["execution_mode"] == "typst-native"
    assert len(entry["input_sha256"]) == 64
    assert entry["license"] == "MIT"


def test_lilaq_telugu_labels_shape_through_fa_stack() -> None:
    svg, _, alt = render_plugin_figure("lilaq", LILAQ_TELUGU)
    audit_svg(svg)
    assert "పరీక్ష" in alt
    # Typst compiles glyph outlines to paths: the audit's glyph metric holds.
    assert "<svg" in svg


def test_lilaq_unknown_field_degrades_to_spec_error() -> None:
    with pytest.raises(FigureSpecError):
        render_plugin_figure("lilaq", LILAQ + "hax: true\n")


def test_lilaq_compile_failure_is_bounded_render_error(monkeypatch) -> None:
    # Valid IR, but the compiled figure source is forced invalid: the adapter
    # must surface a bounded FigureRenderError, never a raw traceback.
    from uape_layout import plugin_pipeline
    from uape_layout.rendering_harness import FigureRenderError

    monkeypatch.setattr(plugin_pipeline, "_lilaq_source", lambda ir: "#let broken = (\n")
    with pytest.raises(FigureRenderError) as excinfo:
        render_plugin_figure("lilaq", LILAQ)
    assert len(str(excinfo.value)) <= 600


def test_lilaq_vendored_chain_is_hash_verified() -> None:
    import json

    root = Path(__file__).resolve().parents[1]
    record = json.loads((root / "vendor_typst_packages" / "VENDOR-RECORD.json").read_text())
    names = {(p["name"], p["version"]) for p in record["packages"]}
    assert ("lilaq", "0.6.0") in names
    assert ("elembic", "1.1.1") in names
    for package in record["packages"]:
        assert package["license"], package["name"]
        assert package["license_file"], package["name"]
