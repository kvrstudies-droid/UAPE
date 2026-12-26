"""Routing and label association for the built-in ``fletcher`` fence.

The geometric checks here are written independently of the renderer's own
audit so that they can disagree with it.
"""
import hashlib
import json
import random

import pytest

from uape_layout.markdown_figures import (
    _crop_vertically, _fletcher, _fletcher_geometry, _font_paths, audit_diagram_geometry, parse_fletcher,
)


def _spec(node_count, edges, labels=None):
    return parse_fletcher(json.dumps({
        "direction": "LR",
        "nodes": [{"id": f"n{i}", "label": f"n{i}"} for i in range(node_count)],
        "edges": [
            {"from": f"n{a}", "to": f"n{b}", **({"label": labels[k]} if labels else {})}
            for k, (a, b) in enumerate(edges)
        ],
    }))


def _random_dag(rng):
    n = rng.randint(3, 8)
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    return n, rng.sample(pairs, min(len(pairs), rng.randint(n - 1, n + 1)))


def _assert_sound(geometry):
    """Every edge joins its two nodes, stays on the canvas and enters no node."""
    for route in geometry.routes:
        for point, node_id in ((route.points[0], route.source), (route.points[-1], route.target)):
            box = geometry.nodes[node_id]
            assert box.x - 1.5 <= point[0] <= box.x + box.width + 1.5
            assert box.y - 1.5 <= point[1] <= box.y + box.height + 1.5
        for (x0, y0), (x1, y1) in zip(route.points, route.points[1:]):
            assert x0 == x1 or y0 == y1
            for x, y in ((x0, y0), (x1, y1)):
                assert 0 <= x <= geometry.width and 0 <= y <= geometry.height
            for box in geometry.nodes.values():
                inside_x = min(x0, x1) < box.x + box.width - 0.5 and max(x0, x1) > box.x + 0.5
                inside_y = min(y0, y1) < box.y + box.height - 0.5 and max(y0, y1) > box.y + 0.5
                assert not (inside_x and inside_y), (route.source, route.target)


def _distance(box, points):
    best = float("inf")
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dx = max(min(x0, x1) - (box.x + box.width), 0, box.x - max(x0, x1))
        dy = max(min(y0, y1) - (box.y + box.height), 0, box.y - max(y0, y1))
        best = min(best, (dx * dx + dy * dy) ** 0.5)
    return best


@pytest.mark.parametrize("labelled", [False, True])
def test_small_dags_render_soundly(labelled):
    rng = random.Random(7)
    for _ in range(300):
        n, edges = _random_dag(rng)
        _assert_sound(_fletcher_geometry(_spec(n, edges, ["yes"] * len(edges) if labelled else None)))


def test_fan_out_labels_sit_beside_their_own_edge():
    geometry = _fletcher_geometry(_spec(5, [(0, i) for i in range(1, 5)], [f"to n{i}" for i in range(1, 5)]))
    _assert_sound(geometry)
    for route in geometry.routes:
        own = _distance(route.label_box, route.points)
        others = min(_distance(route.label_box, o.points) for o in geometry.routes if o is not route)
        assert own <= 3 and own < others, (route.label, own, others)


def test_graphs_the_direct_router_handles_keep_their_geometry():
    """The fallback must not move anything in figures that already render."""
    geometry = _fletcher_geometry(_spec(4, [(0, 1), (0, 2), (1, 3), (2, 3)], ["up", "down", "x", "y"]))
    assert (geometry.width, geometry.height) == (450.0, 180.0)
    assert [r.points[0] for r in geometry.routes] == [(116.0, 80.0), (116.0, 100.0), (279.0, 60.0), (279.0, 120.0)]


def test_cropping_does_not_turn_a_touching_edge_into_a_crossing():
    """A lane edge starts exactly on its node border; rounding must not move it inside."""
    spec = _spec(6, [(0, 4), (0, 5), (1, 4), (1, 5), (2, 4), (1, 3), (0, 2)])
    geometry = _crop_vertically(_fletcher_geometry(spec))
    audit_diagram_geometry(geometry)
    _assert_sound(geometry)


def test_dense_sample_from_issue_46_all_renders():
    rng = random.Random(11)
    for _ in range(100):
        n = rng.randint(8, 12)
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        edges = rng.sample(pairs, min(len(pairs), rng.randint(n - 1, n + 3)))
        audit_diagram_geometry(_crop_vertically(_fletcher_geometry(_spec(n, edges))))


def test_straight_chain_labels_sit_beside_their_own_arrow():
    """Issue #49: edge labels must not float in the margin away from the arrow."""
    geometry = _fletcher_geometry(_spec(3, [(0, 1), (1, 2)], ["V, I", "R = V/I"]))
    for route in geometry.routes:
        own = _distance(route.label_box, route.points)
        assert own <= 6, (route.label, own)
        others = min(_distance(route.label_box, o.points) for o in geometry.routes if o is not route)
        assert own < others, (route.label, own, others)


def test_labels_below_the_printed_text_floor_refuse():
    """#53: a wide canvas placed at the book page width prints labels below the
    readable minimum — refuse rather than print illegibly."""
    pytest.importorskip("typst")
    n = 10
    nodes = ([{"id": f"a{i}", "label": f"Alpha{i}"} for i in range(n)]
             + [{"id": f"b{i}", "label": f"Beta{i}"} for i in range(n)]
             + [{"id": f"c{i}", "label": f"Gamma{i}"} for i in range(n)])
    edges = []
    for i in range(n):
        for j in range(3):
            if i != (i + j) % n:
                edges.append({"from": f"a{i}", "to": f"b{(i + j) % n}"})
    for i in range(n):
        for j in range(3):
            if i != (i + j) % n:
                edges.append({"from": f"b{i}", "to": f"c{(i + j) % n}"})
    code = json.dumps({"direction": "LR", "nodes": nodes, "edges": edges})

    from uape_layout.rendering_harness import FigureLayoutError
    with pytest.raises(FigureLayoutError, match="below the readable minimum"):
        _fletcher(code, [])


def test_small_figure_stays_above_the_printed_text_floor():
    """The same guard must not refuse ordinary figures (its scale stays ~1.0)."""
    pytest.importorskip("typst")
    code = json.dumps({
        "direction": "LR",
        "nodes": [{"id": "A", "label": "One"}, {"id": "B", "label": "Two"}],
        "edges": [{"from": "A", "to": "B", "label": "go"}],
    })
    paths = _font_paths(None)
    svg, _, _ = _fletcher(code, paths)
    assert svg


# ---------------------------------------------------------------------------
# #50: the stated wall-clock search budget (owner decision, 2026-12-26)
# ---------------------------------------------------------------------------

def test_layered_router_refuses_at_its_stated_time_budget(monkeypatch):
    """#50: the layer-order search is bounded by a stated wall-clock budget;
    after it expires the figure is refused (never silently slow)."""
    from uape_layout import fletcher_routing
    from uape_layout.rendering_harness import FigureLayoutError

    monkeypatch.setattr(fletcher_routing, "SEARCH_TIME_BUDGET_S", 0.0)
    spec = _spec(8, [(i, i + 1) for i in range(7)])
    with pytest.raises(fletcher_routing.FenceLayoutBudgetExceeded, match="search time budget") as excinfo:
        fletcher_routing.build_layered_geometry(spec)
    assert isinstance(excinfo.value, FigureLayoutError)


def test_budget_refusal_surfaces_through_router_choice(monkeypatch):
    """A budget refusal must surface as itself, not be swapped for the direct
    router's refusal message: the honest failure names the bound."""
    from uape_layout import fletcher_routing
    from uape_layout.markdown_figures import _fletcher_geometry

    monkeypatch.setattr(fletcher_routing, "SEARCH_TIME_BUDGET_S", 0.0)
    # 22-node chain: the direct router refuses (canvas 22*150=3300 > 2000),
    # so the layered router runs and the zero budget refuses immediately.
    spec = _spec(22, [(i, i + 1) for i in range(21)])
    with pytest.raises(fletcher_routing.FenceLayoutBudgetExceeded):
        _fletcher_geometry(spec)


def test_stated_fence_search_budget_is_ninety_seconds():
    """The stated bound (#50): 90 s default — ~3.5x the 60-node/120-edge
    reproduce case (~25.6 s measured) with headroom over the slowest accepted
    K(8,8) (~71 s); overridable via UAPE_FENCE_SEARCH_TIME_BUDGET_S."""
    from uape_layout import fletcher_routing

    assert fletcher_routing.SEARCH_TIME_BUDGET_S == 90.0
