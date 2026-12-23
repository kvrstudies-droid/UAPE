"""Phases 5–6 contract: sandboxed-python plugin renderers.

schemdraw / rdkit (optional extras) and the reasoning/verbal dialects
(venn, syllogism, pattern-matrix) all run through the existing
ast_guard -> bwrap/prlimit-or-restricted pipeline, audit both outputs, and
fail-degraded with bounded diagnostics.  Strict mode fails closed when
bwrap/prlimit are absent (mission rule 4).
"""

import importlib.util
import json
import os
from pathlib import Path

import pytest

from uape_layout.ast_guard import (
    StemSecurityViolation,
    validate_plugin_worker_ast,
    validate_stem_ast,
)
from uape_layout.plugin_pipeline import (
    _rdkit_code,
    _schemdraw_code,
    _scrub_env,
    render_plugin_figure,
)
from uape_layout.figure_ir import parse_fence
from uape_layout.rendering_harness import FigureRenderError, FigureSpecError, audit_svg
from uape_layout.stem_runner import SandboxPolicy

AUTO = SandboxPolicy(mode="auto")

SCHEMDRAW = """
title: RC filter
elements:
  - {ref: R1, type: resistor, label: 10k, at: [0, 0], rotation: 0}
  - {ref: C1, type: capacitor, label: 100n, at: [4, 0], rotation: 0}
nets:
  - {name: out, members: [R1, C1]}
"""

RDKIT = """
title: Aspirin
smiles: "CC(=O)Oc1ccccc1C(=O)O"
"""

VENN = """
sets:
  - {id: A, label: Physics, size: 30}
  - {id: B, label: Chemistry, size: 25}
intersections: {AB: 10}
"""

MATRIX = """
rows: [Row 1, Row 2]
columns: [C1, C2, C3]
cells: [["●", "○", "✓"], ["×", "◆", "-"]]
"""

SYLLOGISM = """
premises:
  - All A are B.
  - All B are C.
terms: [A, B, C]
"""

HAS_SCHEMDRAW = importlib.util.find_spec("schemdraw") is not None
HAS_RDKIT = importlib.util.find_spec("rdkit") is not None


# ---------------------------------------------------------------- reasoning/verbal

def test_reasoning_dialects_render_and_are_deterministic() -> None:
    for fence, code in (("venn", VENN), ("pattern-matrix", MATRIX), ("syllogism", SYLLOGISM)):
        svg1, width_pt, alt = render_plugin_figure(fence, code, policy=AUTO)
        svg2, _, _ = render_plugin_figure(fence, code, policy=AUTO)
        assert svg1 == svg2, fence
        audit_svg(svg1)
        assert 240.0 <= width_pt <= 420.0
        assert alt


def test_reasoning_labels_render_verbatim() -> None:
    svg, _, alt = render_plugin_figure("pattern-matrix", MATRIX, policy=AUTO)
    assert "Row 1" in alt and "C3" in alt


# ---------------------------------------------------------------- schemdraw

@pytest.mark.skipif(not HAS_SCHEMDRAW, reason="schemdraw extra not installed")
def test_schemdraw_renders_deterministic_svg() -> None:
    svg1, _, alt = render_plugin_figure("schemdraw", SCHEMDRAW, policy=AUTO)
    svg2, _, _ = render_plugin_figure("schemdraw", SCHEMDRAW, policy=AUTO)
    assert svg1 == svg2, "ADR-0013 §2.2 determinism control must hold"
    audit_svg(svg1)
    assert "R1" in alt and "C1" in alt


@pytest.mark.skipif(not HAS_SCHEMDRAW, reason="schemdraw extra not installed")
def test_schemdraw_netlist_fallback_lists_components() -> None:
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    blocks = plugin_semantic_blocks("schemdraw", SCHEMDRAW, "fig1", "en", None)
    assert [b.type for b in blocks] == ["table"]


# ---------------------------------------------------------------- rdkit

@pytest.mark.skipif(not HAS_RDKIT, reason="rdkit extra not installed")
def test_rdkit_renders_deterministic_svg() -> None:
    svg1, _, alt = render_plugin_figure("rdkit", RDKIT, policy=AUTO)
    svg2, _, _ = render_plugin_figure("rdkit", RDKIT, policy=AUTO)
    assert svg1 == svg2
    audit_svg(svg1)
    assert "CC(=O)Oc1ccccc1C(=O)O" in alt


@pytest.mark.skipif(not HAS_RDKIT, reason="rdkit extra not installed")
def test_rdkit_invalid_smiles_fails_closed() -> None:
    with pytest.raises(FigureRenderError):
        render_plugin_figure("rdkit", "smiles: 'C(C'", policy=AUTO)


def test_rdkit_worker_uses_verified_api_only() -> None:
    code = _rdkit_code(parse_fence("rdkit", RDKIT))
    assert "Draw.MolToSVG" in code
    assert "rdMolDraw2D" not in code


def test_schemdraw_worker_never_executes_user_python() -> None:
    code = _schemdraw_code(parse_fence("schemdraw", SCHEMDRAW))
    validate_plugin_worker_ast(code)
    # labels are string-escaped, never interpolated as code
    assert "label('10k')" in code


# ---------------------------------------------------------------- security

def test_strict_mode_fails_closed_without_bwrap() -> None:
    if os.system("command -v bwrap >/dev/null 2>&1") == 0:
        pytest.skip("bwrap present: fail-closed path not exercisable")
    with pytest.raises(FigureRenderError) as excinfo:
        render_plugin_figure("venn", VENN)  # default policy = strict_bwrap
    assert "fail-closed" in str(excinfo.value)


def test_generated_mpl_body_passes_the_stem_ast_guard() -> None:
    from uape_layout.plugin_pipeline import _pattern_matrix_code, _syllogism_code, _venn_code

    for body in (
        _venn_code(parse_fence("venn", VENN)),
        _syllogism_code(parse_fence("syllogism", SYLLOGISM)),
        _pattern_matrix_code(parse_fence("pattern-matrix", MATRIX)),
    ):
        validate_stem_ast(body)  # user-influenced body, existing guard


def test_ast_guard_rejects_escape_attempts() -> None:
    for bad in (
        "import socket\n",
        "__import__('os').system('id')\n",
        "open('/etc/passwd')\n",
        "eval('1')\n",
        "getattr(object, '__class__')\n",
    ):
        with pytest.raises(StemSecurityViolation):
            validate_stem_ast(bad)
        with pytest.raises(StemSecurityViolation):
            validate_plugin_worker_ast(bad)


def test_worker_env_is_scrubbed() -> None:
    scrubbed = _scrub_env({"SECRET_TOKEN": "abc", "AWS_SECRET_ACCESS_KEY": "xyz", "MPLCONFIGDIR": "/tmp"})
    assert "SECRET_TOKEN" not in scrubbed
    assert "AWS_SECRET_ACCESS_KEY" not in scrubbed
    assert set(scrubbed) <= {
        "MPLBACKEND", "MPLCONFIGDIR", "PYTHONHASHSEED", "PYTHONDONTWRITEBYTECODE", "MALLOC_ARENA_MAX",
        "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
        "PATH", "LD_LIBRARY_PATH", "UAPE_OUT_SVG", "UAPE_OUT_PNG",
    }


def test_label_injection_is_inert() -> None:
    evil = """
elements:
  - {ref: R1, type: resistor, label: "'; import os; os.system('id'); x='", at: [0, 0]}
"""
    svg, _, _ = render_plugin_figure("schemdraw", evil, policy=AUTO)
    audit_svg(svg)


def test_path_traversal_labels_never_touch_the_filesystem() -> None:
    evil = """
rows: ["../../etc/passwd"]
columns: ["~/.ssh/id_rsa"]
cells: [["●"]]
"""
    svg, _, alt = render_plugin_figure("pattern-matrix", evil, policy=AUTO)
    audit_svg(svg)  # label is inert data: it is drawn, never resolved as a path
    assert "passwd" in alt


# ---------------------------------------------------------------- failure semantics

def test_arena_disabled_by_default_at_document_boundary() -> None:
    from uape_layout.parsers import parse_markdown_to_manifest

    doc = "```venn\nsets: [{id: A, label: A, size: 1}, {id: B, label: B, size: 1}]\n```\n"
    manifest = parse_markdown_to_manifest(doc, "en", figure_policy="diagnostic")
    kinds = [b.type for b in manifest.blocks]
    assert "diagnostic" in kinds  # no UAPE_ENABLE_ARENA -> arena fence does not render
    text = json.dumps([getattr(b, "stderr_excerpt", "") for b in manifest.blocks])
    assert "disabled by default" in text


def test_missing_optional_renderer_gives_bounded_diagnostic(monkeypatch) -> None:
    from uape_layout import plugin_pipeline

    monkeypatch.setattr(plugin_pipeline, "_ADAPTERS", {})
    with pytest.raises(FigureRenderError) as excinfo:
        plugin_pipeline.execute_plugin("venn", VENN, policy=AUTO)
    assert len(str(excinfo.value)) <= 600


def test_unknown_fields_degrade_through_parser_policy() -> None:
    from uape_layout.parsers import parse_markdown_to_manifest

    doc = "```lilaq\nseries: []\nbogus: 1\n```\n"
    os.environ["UAPE_ENABLE_ARENA"] = "1"
    try:
        manifest = parse_markdown_to_manifest(doc, "en", figure_policy="diagnostic")
    finally:
        os.environ.pop("UAPE_ENABLE_ARENA", None)
    kinds = [block.type for block in manifest.blocks]
    assert "diagnostic" in kinds
    diagnostic = next(b for b in manifest.blocks if b.type == "diagnostic")
    assert len(diagnostic.stderr_excerpt) <= 600
    assert "bogus" in diagnostic.stderr_excerpt or "Unsupported" in diagnostic.stderr_excerpt


@pytest.mark.skipif(not HAS_SCHEMDRAW, reason="schemdraw extra not installed")
def test_parser_renders_plugin_fence_into_image_node() -> None:
    from uape_layout.parsers import parse_markdown_to_manifest

    os.environ["UAPE_PLUGIN_SANDBOX_MODE"] = "auto"
    os.environ["UAPE_ENABLE_ARENA"] = "1"
    try:
        doc = "```schemdraw\nelements:\n  - {ref: R1, type: resistor, at: [0, 0]}\n```\n"
        manifest = parse_markdown_to_manifest(doc, "en", figure_policy="auto")
    finally:
        os.environ.pop("UAPE_PLUGIN_SANDBOX_MODE", None)
        os.environ.pop("UAPE_ENABLE_ARENA", None)
    images = [b for b in manifest.blocks if b.type == "image"]
    assert len(images) == 1
    assert images[0].asset_rel_path.startswith("data:image/svg+xml,")
    assert images[0].expected_labels


def test_missing_dependency_degrades_not_crashes(monkeypatch) -> None:
    # Simulate the optional extra being absent: codegen fails at import time.
    from uape_layout import plugin_pipeline
    from uape_layout.parsers import parse_markdown_to_manifest

    def _boom(ir):
        raise ImportError("No module named 'schemdraw'")

    monkeypatch.setattr(plugin_pipeline, "_schemdraw_code", _boom)
    os.environ["UAPE_ENABLE_ARENA"] = "1"
    try:
        manifest = parse_markdown_to_manifest(
            f"```schemdraw\n{SCHEMDRAW}```\n", "en", figure_policy="auto"
        )
    finally:
        os.environ.pop("UAPE_ENABLE_ARENA", None)
    kinds = [block.type for block in manifest.blocks]
    assert "diagnostic" in kinds  # degrade with bounded diagnostic, never a crash


def test_lilaq_page_contains_its_labels_and_legend(tmp_path):
    """The page must grow to fit ticks, labels and legend around the plot area."""
    import pymupdf
    import typst

    from uape_layout.figure_ir import parse_lilaq
    from uape_layout.plugin_pipeline import _lilaq_source, vendor_typst_root

    ir = parse_lilaq(
        "x_label: horizontal\ny_label: vertical\nwidth: 320\nheight: 200\n"
        "series:\n  - {label: quadratic, points: [[1, 1], [2, 4], [3, 9]]}\n"
    )
    src = tmp_path / "figure.typ"
    src.write_text(_lilaq_source(ir), encoding="utf-8")
    vendor = str(vendor_typst_root())
    pdf = typst.compile(str(src), package_path=vendor, package_cache_path=vendor)

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        words = {w[4]: pymupdf.Rect(w[:4]) for w in page.get_text("words")}
        for label in ("horizontal", "quadratic"):
            assert label in words, f"{label} is clipped away"
            # 1 pt slack: text boxes include font descent, not only ink
            assert (page.rect + (-1, -1, 1, 1)).contains(words[label])


@pytest.mark.skipif(importlib.util.find_spec("ortools") is None, reason="ortools not installed")
def test_non_overlap_allows_nodes_to_share_a_rank(tmp_path, monkeypatch):
    """Separating on one axis is enough; two nodes may share a row."""
    from uape_layout.figure_ir import parse_layout
    from uape_layout.plugin_pipeline import _layout_code

    ir = parse_layout(
        "layout",
        "nodes:\n  - {id: a, label: A}\n  - {id: b, label: B}\n"
        "edges:\n  - {source: a, target: b}\n"
        "constraints:\n  - {type: rank, members: [a, b], rank: 1}\n  - {type: non-overlap}\n"
    )
    for name in ("UAPE_OUT_SVG", "UAPE_OUT_PNG"):
        monkeypatch.setenv(name, str(tmp_path / name))
    solve = "import os\n" + _layout_code(ir).split("fig, ax = plt.subplots")[0]
    scope = {}
    exec(solve, scope)  # noqa: S102 - generated by the code under test
    solver, x, y = scope["solver"], scope["X"], scope["Y"]
    assert solver.Value(y["a"]) == solver.Value(y["b"]) == 30
    assert abs(solver.Value(x["a"]) - solver.Value(x["b"])) >= scope["_W"]["a"]


def _draw(code, tmp_path, monkeypatch):
    """Run generated matplotlib code and return its figure."""
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.close("all")
    scope = {"plt": plt}
    exec(code, scope)  # noqa: S102 - generated by the code under test
    return scope["fig"]


def test_venn_draws_every_declared_region_with_its_count_inside(tmp_path, monkeypatch):
    from uape_layout.figure_ir import parse_venn
    from uape_layout.plugin_pipeline import _venn_code

    ir = parse_venn(
        "sets:\n  - {id: A, label: Maths, size: 40}\n  - {id: B, label: Physics, size: 30}\n"
        "  - {id: C, label: Chemistry, size: 25}\nintersections: {AB: 12, AC: 8, BC: 6, ABC: 3}\n"
    )
    ax = _draw(_venn_code(ir), tmp_path, monkeypatch).axes[0]
    circles = dict(zip("ABC", ax.patches))
    texts = {t.get_text(): t.get_position() for t in ax.texts}
    for key, value in ir.intersections.items():
        x, y = texts[f"{value:g}"]
        inside = {
            name for name, c in circles.items()
            if (x - c.center[0]) ** 2 + (y - c.center[1]) ** 2 < c.radius ** 2
        }
        assert inside == set(key), key


def test_syllogism_draws_one_diagram_per_premise(tmp_path, monkeypatch):
    from uape_layout.figure_ir import parse_syllogism
    from uape_layout.plugin_pipeline import _syllogism_code

    ir = parse_syllogism(
        "premises:\n  - All cats are animals.\n  - No animals are stones.\n"
        "  - Some stones are not cats.\nterms: [cats, animals, stones]\n"
    )
    fig = _draw(_syllogism_code(ir), tmp_path, monkeypatch)
    assert len(fig.axes) == 3
    (inner, outer), (left, right), _ = [sorted(a.patches, key=lambda c: c.radius) for a in fig.axes]
    gap = lambda a, b: ((a.center[0] - b.center[0]) ** 2 + (a.center[1] - b.center[1]) ** 2) ** 0.5
    assert gap(inner, outer) + inner.radius < outer.radius  # All: contained
    assert gap(left, right) > left.radius + right.radius  # No: disjoint
    assert "×" in [t.get_text() for t in fig.axes[2].texts]  # Some: marked member


def test_fletcher_canvas_has_no_large_empty_bands():
    from uape_layout.markdown_figures import _crop_vertically, build_fletcher_geometry, parse_fletcher

    spec = parse_fletcher(
        "direction: LR\nnodes:\n  - {id: A, label: One}\n  - {id: B, label: Two}\n"
        "edges:\n  - {from: A, to: B, label: go}\n"
    )
    g = _crop_vertically(build_fletcher_geometry(spec))
    boxes = list(g.nodes.values()) + [r.label_box for r in g.routes if r.label_box]
    assert min(b.y for b in boxes) <= 10
    assert g.height - max(b.y + b.height for b in boxes) <= 10


def test_every_premise_the_ir_accepts_can_be_drawn() -> None:
    """The IR allows one extra word after "Some"; the drawing must too."""
    from uape_layout.figure_ir import SyllogismIR
    from uape_layout.plugin_pipeline import _syllogism_code

    ir = SyllogismIR(premises=["Some red apples are sweet.", "All sweet are food."], terms=["apples", "sweet", "food"])
    assert "'red apples'" in _syllogism_code(ir)


def _draw_layout(yaml_text, tmp_path, monkeypatch):
    """Solve and draw a layout fence; return (boxes by label order, edge lines)."""
    pytest.importorskip("ortools")
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    from uape_layout.figure_ir import parse_layout
    from uape_layout.plugin_pipeline import _layout_code

    for name in ("UAPE_OUT_SVG", "UAPE_OUT_PNG", "UAPE_OUT_JSON"):
        monkeypatch.setenv(name, str(tmp_path / name))
    ir = parse_layout("layout", yaml_text)
    scope = {}
    exec(_layout_code(ir), scope)  # noqa: S102 - generated by the code under test
    ax = scope["ax"]
    return ir, [p.get_extents().transformed(ax.transData.inverted()) for p in ax.patches], ax.lines


def _assert_readable(ir, boxes, lines):
    for i, first in enumerate(boxes):
        for second in boxes[i + 1:]:
            assert not first.overlaps(second), "boxes overlap or touch"
    assert len(lines) == len(ir.edges)
    index = {node.id: i for i, node in enumerate(ir.nodes)}
    for edge, line in zip(ir.edges, lines):
        xs, ys = line.get_data()
        points = [
            (xs[s] + (xs[s + 1] - xs[s]) * t / 50, ys[s] + (ys[s + 1] - ys[s]) * t / 50)
            for s in range(len(xs) - 1) for t in range(51)
        ]
        assert any(not any(b.contains(x, y) for b in boxes) for x, y in points), "edge is hidden"
        for node_id, i in index.items():
            if node_id not in (edge.source, edge.target):
                assert not any(boxes[i].contains(x, y) for x, y in points), f"edge runs behind {node_id}"


def _layout_yaml(sizes, edges, extra=""):
    nodes = "".join(f"  - {{id: n{i}, label: N{i}, width: {w}, height: {h}}}\n" for i, (w, h) in enumerate(sizes))
    links = "".join(f"  - {{source: n{a}, target: n{b}}}\n" for a, b in edges)
    return f"nodes:\n{nodes}edges:\n{links}constraints:\n  - {{type: non-overlap}}\n{extra}solver: {{time_limit_s: 1}}\n"


@pytest.mark.parametrize("sizes, edges", [
    ([(2, 1)] * 4, [(0, 1), (1, 2), (2, 3)]),
    ([(2, 1), (5, 3), (3, 1)], [(0, 1), (1, 2)]),
    ([(1, 1)] * 3, [(0, 1), (1, 2), (0, 2)]),
])
def test_layout_keeps_boxes_apart_and_every_edge_visible(sizes, edges, tmp_path, monkeypatch):
    _assert_readable(*_draw_layout(_layout_yaml(sizes, edges), tmp_path, monkeypatch))


def test_layout_edge_bends_around_a_box_in_its_way(tmp_path, monkeypatch):
    row = "  - {type: rank, members: [n0, n1, n2], rank: 1}\n"
    _assert_readable(*_draw_layout(_layout_yaml([(1, 1)] * 3, [(0, 1), (1, 2), (0, 2)], row), tmp_path, monkeypatch))


def test_layout_random_graphs_stay_readable(tmp_path, monkeypatch):
    import random

    rng = random.Random(5)
    for _ in range(20):
        n = rng.randint(3, 6)
        sizes = [(rng.choice([1, 2, 3, 5]), rng.choice([1, 2, 3])) for _ in range(n)]
        edges = sorted({tuple(sorted(rng.sample(range(n), 2))) for _ in range(n)})
        _assert_readable(*_draw_layout(_layout_yaml(sizes, edges), tmp_path, monkeypatch))


def test_double_negative_premise_is_refused_rather_than_drawn_backwards() -> None:
    """"No A are not B" means all A are B; two separate circles would say the opposite."""
    from uape_layout.figure_ir import parse_syllogism

    with pytest.raises(FigureSpecError):
        parse_syllogism("premises:\n  - No cats are not animals.\n  - All animals are alive.\n"
                        "terms: [cats, animals, alive]\n")
