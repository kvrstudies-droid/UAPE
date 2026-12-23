"""Connectors must not cross when a crossing-free drawing is straightforward."""
import pytest

from uape_layout.markdown_figures import _fletcher_geometry
from test_fletcher_routing import _assert_sound, _spec

# The two figures reported from the review book.
FAN_OUT = (5, [(0, 1), (0, 2), (0, 3), (0, 4)])
DENSE = (8, [(0, 1), (0, 2), (1, 3), (2, 3), (0, 4), (3, 5), (4, 5), (1, 6), (5, 7), (6, 7)])
FAN_IN = (5, [(0, 4), (1, 4), (2, 4), (3, 4)])


def _crossings(geometry):
    """Count places where one connector passes through another (independent of the renderer)."""
    def segments(points):
        kept = [points[0]]
        for here, after in zip(points[1:], points[2:] + [None]):
            if after is not None and ((kept[-1][0] == here[0] == after[0]) or (kept[-1][1] == here[1] == after[1])):
                continue
            kept.append(here)
        return list(zip(kept, kept[1:]))

    total = 0
    for i, first in enumerate(geometry.routes):
        for second in geometry.routes[i + 1:]:
            for a, b in segments(first.points):
                for c, d in segments(second.points):
                    for (h0, h1), (v0, v1) in (((a, b), (c, d)), ((c, d), (a, b))):
                        if (h0[1] == h1[1] and v0[0] == v1[0]
                                and min(h0[0], h1[0]) < v0[0] < max(h0[0], h1[0])
                                and min(v0[1], v1[1]) < h0[1] < max(v0[1], v1[1])):
                            total += 1
    return total


@pytest.mark.parametrize("labelled", [False, True])
@pytest.mark.parametrize("graph", [FAN_OUT, DENSE, FAN_IN], ids=["fan-out", "dense", "fan-in"])
def test_reported_figures_have_no_crossing_lines(graph, labelled):
    n, edges = graph
    geometry = _fletcher_geometry(_spec(n, edges, ["go"] * len(edges) if labelled else None))
    _assert_sound(geometry)
    assert _crossings(geometry) == 0
