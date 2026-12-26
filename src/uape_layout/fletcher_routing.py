"""Layered fallback router for ``fletcher`` fences.

The direct router in :mod:`markdown_figures` is tried first. This one handles
the graphs it refuses, or whose labels it cannot keep beside their edge: an edge
spanning several layers gets a reserved slot in every layer it crosses, so it
never has to run through a node, and each label sits on the final run into its
target.
"""
from __future__ import annotations

import math
import os
import random
import time
from typing import Dict, List, Optional, Tuple

from .markdown_figures import (
    Box, DiagramGeometry, EdgeRoute, FletcherSpec, _arrow, _box_overlap,
    _segment_hits_box, audit_diagram_geometry,
)
from .rendering_harness import FigureLayoutError

NODE_W, NODE_H, SLOT_H, ROW_GAP, MARGIN = 108.0, 46.0, 12.0, 30.0, 24.0
SIDE, PORT_GAP, TRACK_GAP, MIN_LEAD = 8.0, 16.0, 8.0, 30.0

SEARCH_BUDGET = 1500  # most layer orderings tried for one figure
SEARCH_WORK = 30000  # shrinks that budget for large graphs (orderings x graph size)
# #50 (owner decision, 2026-12-26): the ordering search gets a stated wall-clock
# bound. The order-count budget bounds HOW OFTEN we try; it cannot bound how
# EXPENSIVE one try is, and on dense graphs each try costs seconds (a K(10,12)
# measured 351.8 s with no limit at all). After SEARCH_TIME_BUDGET_S the figure
# is refused with a message naming the bound, so builds stay predictable.
# 90 s keeps every accepted reference case (60/120 ≈ 25.6 s; K(8,8) ≈ 71 s)
# inside the limit with headroom, and bounds the worst case at ~3.5x the
# 60-node/120-edge reproduce case. Tests/CI may lower it via
# UAPE_FENCE_SEARCH_TIME_BUDGET_S.
SEARCH_TIME_BUDGET_S = float(os.environ.get("UAPE_FENCE_SEARCH_TIME_BUDGET_S", "90.0"))

Key = Tuple[str, object]  # ("node", id) or ("slot", (edge index, layer))
Run = Tuple[int, float, float]  # edge index, height entering a gap, height leaving it
_Placement = Tuple  # cost, height, centres, layer numbers, exit ports, entry ports, track orders


class FenceLayoutBudgetExceeded(FigureLayoutError):
    """The layered router exceeded its stated wall-clock search budget (#50).

    Subclasses FigureLayoutError so every existing refusal path — the parse
    policy's degradation ladder, QA diagnostics, and the router-choice fallback
    in ``markdown_figures._fletcher_geometry`` — keeps handling it unchanged;
    callers only see the message naming the bound.
    """


def _order_layers(layers: List[List[Key]], links: List[Tuple[Key, Key]]) -> None:
    """Barycentre sweeps to reduce crossings; ties keep the current order."""
    before: Dict[Key, List[Key]] = {}
    after: Dict[Key, List[Key]] = {}
    for a, b in links:
        after.setdefault(a, []).append(b)
        before.setdefault(b, []).append(a)
    for sweep in range(4):
        forward = sweep % 2 == 0
        neighbours = before if forward else after
        for i in (range(1, len(layers)) if forward else range(len(layers) - 2, -1, -1)):
            rank = {key: r for r, key in enumerate(layers[i - 1 if forward else i + 1])}

            def weight(item: Tuple[int, Key]) -> float:
                found = [rank[k] for k in neighbours.get(item[1], []) if k in rank]
                return sum(found) / len(found) if found else float(item[0])

            layers[i] = [key for _, key in sorted(enumerate(layers[i]), key=weight)]


def _pair_cost(left: Run, right: Run) -> float:
    """Crossings between two runs when ``left`` turns before ``right``."""
    _, left_in, left_out = left
    _, right_in, right_out = right
    if abs(right_in - left_out) < 1:
        return math.inf  # their horizontal parts would lie on top of each other
    return (
        float(min(left_in, left_out) < right_in < max(left_in, left_out))
        + float(min(right_in, right_out) < left_out < max(right_in, right_out))
    )


def _track_order(runs: List[Run]) -> Optional[Tuple[List[int], int]]:
    """Order the vertical tracks of one gap to cross as little as possible.

    Returns the edge order and its crossing count, or ``None`` when the runs
    cannot be ordered without overlapping.
    """
    order: List[Run] = []
    total = 0.0
    for run in sorted(runs, key=lambda r: (r[1], r[2], r[0])):
        costs = [
            sum(_pair_cost(o, run) for o in order[:at]) + sum(_pair_cost(run, o) for o in order[at:])
            for at in range(len(order) + 1)
        ]
        at = costs.index(min(costs))
        if math.isinf(costs[at]):
            return None
        total += costs[at]
        order.insert(at, run)
    improved = True
    while improved:
        improved = False
        for i in range(len(order) - 1):
            gain = _pair_cost(order[i], order[i + 1]) - _pair_cost(order[i + 1], order[i])
            if gain > 0:
                order[i], order[i + 1] = order[i + 1], order[i]
                total -= gain
                improved = True
    return [run[0] for run in order], int(total)


def _label_size(text: str) -> Tuple[float, float]:
    estimate = len(text) * 5.2 + 8
    return min(120.0, max(24.0, estimate)), 12.0 if estimate <= 120 else 24.0


def build_layered_geometry(spec: FletcherSpec, time_budget_s: Optional[float] = None) -> DiagramGeometry:
    budget = SEARCH_TIME_BUDGET_S if time_budget_s is None else time_budget_s
    deadline = time.monotonic() + budget
    edges, levels = spec.edges, spec.levels
    layers: List[List[Key]] = [[] for _ in range(max(levels.values(), default=0) + 1)]
    for node_id in spec.nodes:
        layers[levels[node_id]].append(("node", node_id))
    chains: List[List[Key]] = []
    for idx, (source, target, _) in enumerate(edges):
        slots: List[Key] = [("slot", (idx, layer)) for layer in range(levels[source] + 1, levels[target])]
        for slot, layer in zip(slots, range(levels[source] + 1, levels[target])):
            layers[layer].append(slot)
        chains.append([("node", source), *slots, ("node", target)])
    _order_layers(layers, [pair for chain in chains for pair in zip(chain, chain[1:])])

    outgoing: Dict[Key, List[int]] = {}
    incoming: Dict[Key, List[int]] = {}
    for idx, chain in enumerate(chains):
        outgoing.setdefault(chain[0], []).append(idx)
        incoming.setdefault(chain[-1], []).append(idx)
    heights: Dict[Key, float] = {}
    for layer in layers:
        for key in layer:
            degree = max(len(outgoing.get(key, [])), len(incoming.get(key, [])))
            heights[key] = max(NODE_H, PORT_GAP * (degree - 1) + 14) if key[0] == "node" else SLOT_H

    def place(layers: List[List[Key]]) -> Optional[_Placement]:
        """Heights and track orders for one ordering of the layers, with its cost."""
        totals = [sum(heights[k] for k in layer) + ROW_GAP * (len(layer) - 1) for layer in layers]
        height = max(180.0, max(totals) + 2 * MARGIN)
        centre: Dict[Key, float] = {}
        layer_of: Dict[Key, int] = {}
        for i, (layer, total) in enumerate(zip(layers, totals)):
            y = (height - total) / 2
            for key in layer:
                centre[key], layer_of[key] = y + heights[key] / 2, i
                y += heights[key] + ROW_GAP

        def ports(table: Dict[Key, List[int]], far: int, shift: float) -> Dict[Tuple[Key, int], float]:
            found = {}
            for key, indices in table.items():
                ordered = sorted(indices, key=lambda i: (centre[chains[i][far]], i))
                for rank, idx in enumerate(ordered):
                    found[(key, idx)] = centre[key] + (rank - (len(ordered) - 1) / 2) * PORT_GAP + shift
            return found

        # Shift exit and entry ports apart only if aligned ports make ordering impossible.
        for shift in (0.0, 3.0, 5.0):
            exits, entries = ports(outgoing, 1, -shift), ports(incoming, -2, shift)
            runs: List[List[Tuple[int, float, float]]] = [[] for _ in layers[:-1]]
            for idx, chain in enumerate(chains):
                for a, b in zip(chain, chain[1:]):
                    y_in = exits[(a, idx)] if a[0] == "node" else centre[a]
                    y_out = entries[(b, idx)] if b[0] == "node" else centre[b]
                    runs[layer_of[a]].append((idx, y_in, y_out))
            orders = [_track_order([r for r in gap if abs(r[1] - r[2]) > 0.5]) for gap in runs]
            if all(order is not None for order in orders):
                break
        else:
            return None
        passing = sum(
            min(y_in, y_out) < y < max(y_in, y_out)
            for gap in runs
            for edge, y, _ in gap if abs(y - _) <= 0.5
            for other, y_in, y_out in gap if other != edge
        )
        crossings = passing + sum(found[1] for found in orders)
        bends = sum(abs(y_in - y_out) for gap in runs for _, y_in, y_out in gap)
        return (crossings, bends), height, centre, layer_of, exits, entries, [found[0] for found in orders]

    failure = FigureLayoutError("Fletcher connectors cannot be separated; split the graph.")
    for placement in _ranked_placements(layers, place, deadline, budget):
        try:
            return _draw(spec, chains, heights, placement)
        except FigureLayoutError as refusal:
            failure = refusal
    raise failure


def _ranked_placements(layers: List[List[Key]], place, deadline: float, budget_s: float) -> List[_Placement]:
    """Search layer orders by swapping pairs; best first, barycentre order kept as a last resort.

    The wall-clock bound (#50) is checked here, once per ordering tried and
    before the search starts: ``place()`` is the expensive unit, and the
    order-count budget cannot bound what one try costs.
    """
    if time.monotonic() >= deadline:
        raise FenceLayoutBudgetExceeded(
            f"Fletcher layered layout exceeded its {budget_s:g}s search time budget "
            "(#50); split the graph or reduce its density."
        )
    rng = random.Random(0)  # fixed seed: the same spec always gives the same drawing
    size = sum(len(layer) for layer in layers)
    budget = min(SEARCH_BUDGET, max(20, SEARCH_WORK // max(1, size + sum(map(len, layers[1:])))))
    seen: Dict[Tuple[float, float], _Placement] = {}

    def cost(order: List[List[Key]]) -> Tuple[float, float]:
        nonlocal budget
        if time.monotonic() >= deadline:
            raise FenceLayoutBudgetExceeded(
                f"Fletcher layered layout exceeded its {budget_s:g}s search time budget "
                "(#50); split the graph or reduce its density."
            )
        budget -= 1
        placement = place(order)
        if placement is None:
            return (math.inf, math.inf)
        seen.setdefault(placement[0], placement)
        return placement[0]

    start = [list(layer) for layer in layers]
    fallback = place(start)
    swaps = [(i, a, b) for i, layer in enumerate(layers) for a in range(len(layer)) for b in range(a + 1, len(layer))]
    current, best = start, cost(start)
    while budget > 0 and swaps:
        improved = False
        for i, a, b in swaps:
            trial = [list(layer) for layer in current]
            trial[i][a], trial[i][b] = trial[i][b], trial[i][a]
            found = cost(trial)
            if found < best:
                current, best, improved = trial, found, True
            if budget <= 0:
                break
        if not improved:
            if min(seen, default=(math.inf, 0.0))[0] == 0:
                break
            # Restart elsewhere to escape a local minimum.
            current = [rng.sample(layer, len(layer)) for layer in layers]
            best = cost(current)
    ranked = [seen[key] for key in sorted(seen)[:8]]
    return ranked + ([fallback] if fallback is not None else [])


def _draw(spec: FletcherSpec, chains: List[List[Key]], heights: Dict[Key, float],
          placement: _Placement) -> DiagramGeometry:
    """Turn one placement into routed, labelled geometry."""
    edges, levels = spec.edges, spec.levels
    _, height, centre, layer_of, exits, entries, orders = placement
    layer_count = max(levels.values(), default=0) + 1

    lead = [MIN_LEAD] * len(orders)
    for source, target, label in edges:
        if label:
            gap = levels[target] - 1
            lead[gap] = max(lead[gap], _label_size(label)[0] + 12)
    widths = [12.0 + TRACK_GAP * len(order) + lead[i] for i, order in enumerate(orders)]
    used = 2 * SIDE + layer_count * NODE_W + sum(widths)
    width = max(440.0, used)
    if width > 2000 or height > 2000:
        raise FigureLayoutError("Fletcher graph exceeds safe canvas dimensions; reduce layers or split the graph.")
    if widths:
        widths = [w + (width - used) / len(widths) for w in widths]
    lefts = [(width - NODE_W) / 2] if not widths else [SIDE]
    for w in widths:
        lefts.append(lefts[-1] + NODE_W + w)

    positions = {
        node_id: Box(lefts[layer_of[("node", node_id)]], centre[("node", node_id)] - heights[("node", node_id)] / 2,
                     NODE_W, heights[("node", node_id)])
        for node_id in spec.nodes
    }
    track_x = {
        (idx, gap): lefts[gap] + NODE_W + 12.0 + TRACK_GAP * rank
        for gap, order in enumerate(orders) for rank, idx in enumerate(order)
    }
    routes: List[EdgeRoute] = []
    for idx, (source, target, label) in enumerate(edges):
        chain = chains[idx]
        first = layer_of[chain[0]]
        points = [(lefts[first] + NODE_W, exits[(chain[0], idx)])]
        for step, key in enumerate(chain[1:]):
            gap = first + step
            y = entries[(key, idx)] if key[0] == "node" else centre[key]
            if (idx, gap) in track_x:
                x = track_x[(idx, gap)]
                points += [(x, points[-1][1]), (x, y)]
            points.append((lefts[gap + 1] - (1.0 if key[0] == "node" else 0.0), y))
            if key[0] == "slot":
                points.append((lefts[gap + 1] + NODE_W, y))
        routes.append(EdgeRoute(source, target, label, points, _arrow(points), None))

    for idx, route in enumerate(routes):
        if not route.label:
            continue
        label_w, label_h = _label_size(route.label)
        end_x, end_y = route.points[-1]
        start_x = route.points[-2][0]
        right = end_x - 7 - label_w
        xs = [right - step for step in range(0, int(max(0.0, right - start_x)) + 1, 6)]
        for x, y in ((x, y) for x in xs for y in (end_y - label_h - 1.5, end_y + 1.5)):
            box = Box(x, y, label_w, label_h)
            if (box.y >= 2 and box.y + box.height <= height - 2
                    and not any(_box_overlap(box, node) for node in positions.values())
                    and not any(o.label_box and _box_overlap(box, o.label_box) for o in routes)
                    and not any(_segment_hits_box(a, b, box, 1.0) for o in routes for a, b in zip(o.points, o.points[1:]))):
                routes[idx] = EdgeRoute(route.source, route.target, route.label, route.points, route.arrow, box)
                break
        else:
            raise FigureLayoutError(f"Fletcher label for {route.source!r} -> {route.target!r} cannot fit without overlap.")
    geometry = DiagramGeometry(width, height, positions, routes)
    audit_diagram_geometry(geometry)
    return geometry
