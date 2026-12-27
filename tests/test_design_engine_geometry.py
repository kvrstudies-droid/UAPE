"""Phase 3 Increment 3 controls for PageGeometry single truth (R-ADE-GEO-001)."""

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_load_module("uape_layout.design_engine", "src/uape_layout/design_engine.py")
geo = _load_module("uape_layout.design_engine_geometry", "src/uape_layout/design_engine_geometry.py")
de = sys.modules["uape_layout.design_engine"]


def test_design_engine_geometry_is_stdlib_only():
    src = (ROOT / "src/uape_layout/design_engine_geometry.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    allowed = set(sys.stdlib_module_names) | {"__future__", "uape_layout"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, f"non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            assert mod in allowed, f"non-stdlib import: {node.module}"


def test_all_six_page_geometries_exact_usable_box():
    expected = {
        "a4": (595.28, 841.89, 436.54, 700.15),
        "a5": (419.53, 595.28, 328.83, 504.58),
        "letter": (612.00, 792.00, 453.26, 650.26),
        "legal": (612.00, 1008.00, 453.26, 866.26),
        "mobile": (306.14, 544.25, 266.46, 498.89),
    }
    for name, (tw, th, uw, uh) in expected.items():
        g = geo.resolve_page_geometry(name)
        assert (g.trim_w_pt, g.trim_h_pt) == (tw, th)
        assert abs(g.usable_w_pt - uw) <= 0.02
        assert abs(g.usable_h_pt - uh) <= 0.02

    custom = geo.resolve_page_geometry(
        "custom",
        custom_trim_mm=(170.0, 240.0),
        custom_margins_mm=(15.0, 15.0, 15.0, 15.0),
    )
    assert custom.preset == "custom"
    assert custom.usable_w_pt == round(custom.trim_w_pt - custom.margin_left_pt - custom.margin_right_pt, 2)
    assert custom.usable_h_pt == round(custom.trim_h_pt - custom.margin_top_pt - custom.margin_bottom_pt, 2)

    land = geo.resolve_page_geometry("a4", orientation="landscape")
    assert (land.trim_w_pt, land.trim_h_pt) == (841.89, 595.28)


def test_spatial_budgets_and_contour_guard():
    mob = geo.resolve_page_geometry("mobile")
    assert mob.max_figure_height_pt == round(0.36 * mob.usable_h_pt, 2)
    assert mob.mcq_keep_together_budget_pt == round(0.65 * mob.usable_h_pt, 2)
    assert not mob.allows_contour_wrap(200.0)
    a4 = geo.resolve_page_geometry("a4")
    assert a4.allows_contour_wrap(200.0)


def test_no_duplicated_page_width_literal_in_layout_composition():
    lcc_src = (ROOT / "src/uape_layout/layout_composition.py").read_text(encoding="utf-8")
    assert "595.28 if page.paper" not in lcc_src
    assert "resolve_page_geometry" in lcc_src


def test_unknown_preset_fails_closed():
    with pytest.raises(de.AdeError) as exc:
        geo.resolve_page_geometry("crown_quarto_2col")
    assert exc.value.code == de.AdeFailure.CLS
