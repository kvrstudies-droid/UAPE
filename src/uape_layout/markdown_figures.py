"""Deterministic SVG rendering for the declarative Markdown figure fences.

The supported subset is intentionally explicit: left-to-right Fletcher DAGs and
Vega-Lite bar charts - nominal x with quantitative y (bars up the page) or
quantitative x with nominal y (bars across the page). Typst performs all text
shaping so Telugu labels remain real, correctly shaped vector glyphs.
"""

import json
import math
import os
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pymupdf
import typst
import yaml

from uape_layout.rendering_harness import FigureLayoutError, FigureRenderError, FigureSpecError, audit_svg
from uape_layout.color_engine import (
    LEGACY_FIGURE_TOKENS as _LEGACY_FIGURE_TOKENS,
)
from uape_layout.color_engine import ColorEngineError as _ColorEngineError
from uape_layout.color_engine import normalize_hex as _ce_normalize_hex

# CE-1.0.0 (ADR-0015): legacy figure literals now live in the colour
# engine (frozen byte-for-byte); these aliases keep call sites readable.
_FIG_TEXT = _LEGACY_FIGURE_TOKENS["figure_text"]
_FIG_AXIS = _LEGACY_FIGURE_TOKENS["axis"]
_FIG_LABEL = _LEGACY_FIGURE_TOKENS["label"]
_FIG_GRID = _LEGACY_FIGURE_TOKENS["grid"]
_FIG_NODE_FILL = _LEGACY_FIGURE_TOKENS["node_fill"]
_FIG_NODE_STROKE = _LEGACY_FIGURE_TOKENS["node_stroke"]
_FIG_VEGA_BAR = _LEGACY_FIGURE_TOKENS["vega_bar"]
from uape_layout.schema import DocumentBlock, ListNode, ParagraphNode, TableCell, TableNode, TextSpan

SVG_DATA_PREFIX = "data:image/svg+xml,"
EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)
CHART_MAX_WIDTH = 420.0
CHART_MAX_HEIGHT = 250.0  # keep equal to max-figure-height in master.typ
CHART_MIN_PRINTED_TEXT = 5.0
CHART_LEADING = "0.75em"  # room for Telugu signs above and below the line


@dataclass(frozen=True)
class FletcherSpec:
    nodes: Dict[str, str]
    edges: List[Tuple[str, str, str]]
    levels: Dict[str, int]


@dataclass(frozen=True)
class VegaSpec:
    x_title: str
    y_title: str
    rows: List[Tuple[str, float]]
    width: float
    height: float
    radii: Dict[str, float]
    color: str
    title: str
    description: str
    horizontal: bool = False


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class EdgeRoute:
    source: str
    target: str
    label: str
    points: List[Tuple[float, float]]
    arrow: List[Tuple[float, float]]
    label_box: Optional[Box]


@dataclass(frozen=True)
class DiagramGeometry:
    width: float
    height: float
    nodes: Dict[str, Box]
    routes: List[EdgeRoute]


def _font_paths(paths: Optional[Sequence[Path]]) -> List[str]:
    """Deterministic font inventory for figure compiles (FA R-FA-7.1/7.2).

    Always includes the vendored ``fonts/`` inventory and matplotlib's
    bundled DejaVu (the figure Latin sans source), then any explicit paths
    and ``UAPE_FONT_PATHS`` entries. The OS contributes nothing.
    """
    import matplotlib

    from uape_layout.font_assurance import FONTS_DIR

    resolved: List[str] = []

    def _add(path: Path) -> None:
        text = str(Path(path).resolve())
        if text not in resolved and Path(text).exists():
            resolved.append(text)

    _add(FONTS_DIR)
    _add(Path(matplotlib.get_data_path()) / "fonts" / "ttf")
    if paths is not None:
        for path in paths:
            _add(Path(path))
    for path in os.environ.get("UAPE_FONT_PATHS", "").split(os.pathsep):
        if path:
            _add(Path(path))
    return resolved


def _font_family(text: str, paths: List[str]) -> str:
    fonts = typst.Fonts(font_paths=paths, include_system_fonts=False)
    families = set(fonts.families())
    telugu = {ch for ch in text if "\u0c00" <= ch <= "\u0c7f" and not ch.isspace()}
    if not telugu:
        return "DejaVu Sans" if "DejaVu Sans" in families else "Libertinus Serif"

    for preferred in ("Noto Sans Telugu", "Noto Serif Telugu"):
        if preferred in families:
            return preferred

    # Also accept explicitly supplied or system-installed Telugu-capable fonts
    # with other family names; never silently substitute a missing-glyph font.
    from matplotlib.ft2font import FT2Font

    for info in fonts.fonts():
        if not info.path:
            continue
        path = Path(info.path)
        if not path.is_file():
            continue
        try:
            cmap = FT2Font(str(path)).get_charmap()
        except (OSError, RuntimeError, ValueError):
            continue
        if all(ord(ch) in cmap for ch in telugu):
            return info.family
    raise FigureRenderError(
        "Telugu figure labels require a Telugu-capable font; pass figure_font_paths "
        "to the Markdown parser or set UAPE_FONT_PATHS."
    )


def _quoted(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _number(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") if value != 0 else "0"


def _text_at(
    x: float,
    y: float,
    width: float,
    height: float,
    text: str,
    size: float = 9.0,
    fill: str = _FIG_TEXT,
) -> str:
    return (
        f'#place(top + left, dx: {_number(x)}pt, dy: {_number(y)}pt)['
        f'#box(width: {_number(width)}pt, height: {_number(height)}pt)['
        f'#align(center + horizon)[#text(size: {_number(size)}pt, fill: rgb("{fill}"), '
        f'{_quoted(text)})]]]'
    )


def _text_setup(font: str, leading: str) -> List[str]:
    return [
        f'#set text(font: ({_quoted(font)}, "DejaVu Sans"), size: 9pt)',
        f'#set par(justify: false, leading: {leading})',
    ]


def _measure_text(
    font: str, paths: List[str], leading: str, texts: Sequence[Tuple[str, Optional[float], float]]
) -> List[Tuple[float, float]]:
    """(width, height) in pt of each (text, wrap width or None, font size)."""
    sizes = ", ".join(
        f'({_quoted(text)}, {"auto" if wrap is None else f"{_number(wrap)}pt"}, {_number(size)}pt)'
        for text, wrap, size in texts
    )
    source = "\n".join([
        *_text_setup(font, leading),
        f'#context [#metadata(({sizes},).map(((body, wrap, size)) => {{ '
        'let d = measure(width: wrap, text(size: size, body)); (d.width.pt(), d.height.pt()) }))<sizes>]',
    ])
    try:
        result = typst.query(
            source.encode("utf-8"), "<sizes>", field="value", one=True, font_paths=paths, ignore_system_fonts=True
        )
    except Exception as exc:
        raise FigureRenderError(f"Typst label measurement failed: {exc}") from exc
    return [(width, height) for width, height in json.loads(result)]


def _reject_unreadable_glyphs(text: str, font: str, paths: List[str]) -> None:
    """Refuse text that no real text font covers.

    Typst reports no missing glyph for it: Matplotlib's font folder includes
    Last Resort, which draws a placeholder box for every character, and Typst's
    own maths font has the Devanagari letters but cannot join them into words.
    """
    if text.isascii():
        return
    source = "\n".join([*_text_setup(font, "0.18em"), f"#text({_quoted(text)})"])
    try:
        pdf = typst.compile(source.encode("utf-8"), format="pdf", font_paths=paths, ignore_system_fonts=True, timestamp=EPOCH_ZERO)
    except Exception as exc:
        raise FigureRenderError(f"Typst glyph check failed: {exc}") from exc
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        missing = [
            span["text"].strip()
            for page in doc for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", []) for span in line["spans"]
            if "LastResort" in span["font"] or ("Math" in span["font"] and re.search("[\u0900-\u097f]", span["text"]))
        ]
    if missing:
        raise FigureRenderError(
            f"No figure font can draw {' '.join(missing)!r}; use Telugu or Latin text, "
            "or add a font for that script to UAPE_FONT_PATHS."
        )


def _preflight_text(
    font: str, paths: List[str], placements: Sequence[Tuple[str, float, float, float]], leading: str = "0.18em"
) -> None:
    """Measure wrapped labels in Typst's actual font without changing SVG output."""
    checks = []
    for idx, (text, width, height, size) in enumerate(placements):
        if not text:
            continue
        checks.append(
            f'#context {{ let d = measure(width: {_number(width)}pt, text(size: {_number(size)}pt, '
            f'{_quoted(text)})); assert(d.width.pt() <= {_number(width + 0.5)}, '
            f'message: "UAPE_FIGURE_LABEL_OVERFLOW:{idx}:width"); '
            f'assert(d.height.pt() <= {_number(height + 0.5)}, '
            f'message: "UAPE_FIGURE_LABEL_OVERFLOW:{idx}:height"); none }}'
        )
        for token in re.split(r"[\s\-–—/]+", text):
            if token:
                checks.append(
                    f'#context {{ let d = measure(text(size: {_number(size)}pt, {_quoted(token)})); '
                    f'assert(d.width.pt() <= {_number(width + 0.5)}, '
                    f'message: "UAPE_FIGURE_LABEL_OVERFLOW:{idx}:width"); none }}'
                )
    if not checks:
        return
    source = "\n".join([
        '#set page(width: 1pt, height: 1pt, margin: 0pt)',
        *_text_setup(font, leading),
        *checks,
    ])
    try:
        typst.compile(
            source.encode("utf-8"),
            format="svg",
            font_paths=paths,
            ignore_system_fonts=True,
            timestamp=EPOCH_ZERO,
        )
    except Exception as exc:
        match = re.search(r"UAPE_FIGURE_LABEL_OVERFLOW:(\d+):(width|height)", str(exc))
        if match:
            idx, axis = int(match.group(1)), match.group(2)
            text = placements[idx][0]
            raise FigureLayoutError(f"Figure label {text!r} exceeds its allocated {axis}; shorten it or enlarge the figure.") from exc
        raise FigureRenderError(f"Typst label preflight failed: {exc}") from exc


def _line(x1: float, y1: float, x2: float, y2: float, color: str = _FIG_AXIS, width: float = 1.0) -> str:
    return (
        f'#place(top + left, dx: {_number(x1)}pt, dy: {_number(y1)}pt)['
        f'#line(start: (0pt, 0pt), end: ({_number(x2 - x1)}pt, {_number(y2 - y1)}pt), '
        f'stroke: {_number(width)}pt + rgb("{color}"))]'
    )


def _polyline(points: Sequence[Tuple[float, float]], color: str = _FIG_AXIS, width: float = 1.15) -> str:
    commands = [f'curve.move(({_number(points[0][0])}pt, {_number(points[0][1])}pt))']
    commands.extend(
        f'curve.line(({_number(x)}pt, {_number(y)}pt))' for x, y in points[1:]
    )
    return (
        '#place(top + left, dx: 0pt, dy: 0pt)[#curve(fill: none, '
        f'stroke: (paint: rgb("{color}"), thickness: {_number(width)}pt, cap: "round", join: "round"), '
        + ", ".join(commands)
        + ')]'
    )


def _compile_svg(
    width: float, height: float, font: str, elements: List[str], paths: List[str], leading: str = "0.18em"
) -> str:
    source = "\n".join(
        [
            f"#set page(width: {_number(width)}pt, height: {_number(height)}pt, margin: 0pt)",
            *_text_setup(font, leading),
            *elements,
        ]
    )
    try:
        result = typst.compile(
            source.encode("utf-8"),
            format="svg",
            font_paths=paths,
            ignore_system_fonts=True,
            timestamp=EPOCH_ZERO,
        )
    except Exception as exc:
        raise FigureRenderError(f"Typst SVG compilation failed: {exc}") from exc
    if isinstance(result, list):
        if len(result) != 1:
            raise FigureRenderError("A Markdown figure must compile to exactly one SVG page.")
        result = result[0]
    if not isinstance(result, bytes) or not result.startswith(b"<svg"):
        raise FigureRenderError("Typst did not produce an SVG for the Markdown figure.")
    svg = result.decode("utf-8")
    audit_svg(svg)
    return svg


def _mapping(value: Any, label: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise FigureSpecError(f"{label} must be a mapping.")
    return value


def _nonempty_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FigureSpecError(f"{label} must be a non-empty string.")
    return value.strip()


def _allowed(mapping: Dict[str, Any], allowed: set[str], label: str) -> None:
    unknown = sorted(str(key) for key in mapping if key not in allowed)
    if unknown:
        raise FigureSpecError(f"Unsupported {label} field(s): {', '.join(unknown)}.")


def parse_fletcher(code: str) -> FletcherSpec:
    try:
        spec = _mapping(yaml.safe_load(code), "Fletcher figure")
    except yaml.YAMLError as exc:
        raise FigureSpecError(f"Invalid Fletcher YAML: {exc}") from exc
    _allowed(spec, {"direction", "nodes", "edges"}, "Fletcher figure")
    direction = spec.get("direction", "LR")
    if direction != "LR":
        raise FigureSpecError(f"Fletcher direction {direction!r} is unsupported; supported direction: LR.")
    raw_nodes = spec.get("nodes")
    raw_edges = spec.get("edges", [])
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise FigureSpecError("Fletcher figure requires a non-empty nodes list.")
    if len(raw_nodes) > 60:
        raise FigureSpecError("Fletcher figures support at most 60 nodes.")
    if not isinstance(raw_edges, list):
        raise FigureSpecError("Fletcher edges must be a list.")
    if len(raw_edges) > 120:
        raise FigureSpecError("Fletcher figures support at most 120 edges.")

    nodes: Dict[str, str] = {}
    for item in raw_nodes:
        node = _mapping(item, "Fletcher node")
        _allowed(node, {"id", "label"}, "Fletcher node")
        node_id = _nonempty_string(node.get("id"), "Fletcher node id")
        if node_id in nodes:
            raise FigureSpecError(f"Duplicate Fletcher node id {node_id!r}.")
        nodes[node_id] = _nonempty_string(node.get("label"), f"Fletcher node {node_id!r} label")

    edges: List[Tuple[str, str, str]] = []
    seen = set()
    for item in raw_edges:
        edge = _mapping(item, "Fletcher edge")
        _allowed(edge, {"from", "to", "label"}, "Fletcher edge")
        source = _nonempty_string(edge.get("from"), "Fletcher edge from")
        target = _nonempty_string(edge.get("to"), "Fletcher edge to")
        if source not in nodes or target not in nodes:
            raise FigureSpecError(f"Fletcher edge {source!r} -> {target!r} references an unknown node.")
        if (source, target) in seen:
            raise FigureSpecError(f"Parallel Fletcher edge {source!r} -> {target!r} is unsupported; merge its labels or use distinct nodes.")
        seen.add((source, target))
        label = edge.get("label", "")
        if not isinstance(label, str):
            raise FigureSpecError(f"Fletcher edge {source!r} -> {target!r} label must be a string.")
        edges.append((source, target, label.strip()))

    # Longest-path layering is deterministic and preserves dependency order.
    levels: Dict[str, int] = {}
    remaining = list(nodes)
    while remaining:
        progressed = False
        for node_id in list(remaining):
            predecessors = [source for source, target, _ in edges if target == node_id]
            if all(pred in levels for pred in predecessors):
                levels[node_id] = max((levels[pred] + 1 for pred in predecessors), default=0)
                remaining.remove(node_id)
                progressed = True
        if not progressed:
            raise FigureSpecError("Fletcher figure contains a cycle; only directed acyclic graphs are supported.")
    return FletcherSpec(nodes, edges, levels)


def _box_overlap(a: Box, b: Box, clearance: float = 0.0) -> bool:
    return (a.x < b.x + b.width - clearance and a.x + a.width > b.x + clearance
            and a.y < b.y + b.height - clearance and a.y + a.height > b.y + clearance)


def _segment_hits_box(a: Tuple[float, float], b: Tuple[float, float], box: Box, clearance: float = 0.0) -> bool:
    x0, y0 = a
    x1, y1 = b
    if x0 == x1:
        return box.x + clearance < x0 < box.x + box.width - clearance and max(y0, y1) > box.y + clearance and min(y0, y1) < box.y + box.height - clearance
    if y0 == y1:
        return box.y + clearance < y0 < box.y + box.height - clearance and max(x0, x1) > box.x + clearance and min(x0, x1) < box.x + box.width - clearance
    # Liang-Barsky clipping for general segments; current routes are orthogonal.
    lo, hi = 0.0, 1.0
    dx, dy = x1 - x0, y1 - y0
    for p, q in ((-dx, x0 - box.x - clearance), (dx, box.x + box.width - clearance - x0), (-dy, y0 - box.y - clearance), (dy, box.y + box.height - clearance - y0)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                lo = max(lo, t)
            else:
                hi = min(hi, t)
    return hi > lo


def _segments_overlap(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float], d: Tuple[float, float]) -> bool:
    if a[0] == b[0] == c[0] == d[0]:
        return min(max(a[1], b[1]), max(c[1], d[1])) - max(min(a[1], b[1]), min(c[1], d[1])) > 1
    if a[1] == b[1] == c[1] == d[1]:
        return min(max(a[0], b[0]), max(c[0], d[0])) - max(min(a[0], b[0]), min(c[0], d[0])) > 1
    return False


def _arrow(points: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    (x0, y0), (x1, y1) = points[-2:]
    length = math.hypot(x1 - x0, y1 - y0)
    if length <= 0:
        raise FigureLayoutError("A connector has a zero-length final segment.")
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    bx, by = x1 - 6 * ux, y1 - 6 * uy
    return [(bx + 3.5 * uy, by - 3.5 * ux), (x1, y1), (bx - 3.5 * uy, by + 3.5 * ux)]


def audit_diagram_geometry(geometry: DiagramGeometry) -> None:
    """Reject node crossings, overlapping labels, and ambiguous connector paths."""
    for node_id, box in geometry.nodes.items():
        if box.x < 0 or box.y < 0 or box.x + box.width > geometry.width or box.y + box.height > geometry.height:
            raise FigureLayoutError(f"Fletcher node {node_id!r} is outside the drawing bounds.")
    for route in geometry.routes:
        target = geometry.nodes[route.target]
        tip = route.points[-1]
        if not (abs(tip[0] - target.x) <= 1.01 or abs(tip[0] - target.x - target.width) <= 1.01
                or abs(tip[1] - target.y) <= 1.01 or abs(tip[1] - target.y - target.height) <= 1.01):
            raise FigureLayoutError(f"Fletcher arrow {route.source!r} -> {route.target!r} does not meet its target.")
        if route.arrow[1] != tip:
            raise FigureLayoutError(f"Fletcher arrowhead {route.source!r} -> {route.target!r} is detached.")
        for a, b in zip(route.points, route.points[1:]):
            for node_id, box in geometry.nodes.items():
                if _segment_hits_box(a, b, box, 0.01):
                    raise FigureLayoutError(f"Fletcher edge {route.source!r} -> {route.target!r} crosses node {node_id!r}.")
        if route.label_box:
            box = route.label_box
            if box.x < 0 or box.y < 0 or box.x + box.width > geometry.width or box.y + box.height > geometry.height:
                raise FigureLayoutError(f"Fletcher label for {route.source!r} -> {route.target!r} is clipped.")
            if any(_box_overlap(box, node) for node in geometry.nodes.values()):
                raise FigureLayoutError(f"Fletcher label for {route.source!r} -> {route.target!r} overlaps a node.")
            for other in geometry.routes:
                if any(_segment_hits_box(a, b, box, 1.0) for a, b in zip(other.points, other.points[1:])):
                    raise FigureLayoutError(f"Fletcher label for {route.source!r} -> {route.target!r} overlaps a connector.")
    for idx, route in enumerate(geometry.routes):
        for other in geometry.routes[idx + 1:]:
            if route.label_box and other.label_box and _box_overlap(route.label_box, other.label_box):
                raise FigureLayoutError("Fletcher edge labels overlap each other.")
            if any(_segments_overlap(a, b, c, d) for a, b in zip(route.points, route.points[1:]) for c, d in zip(other.points, other.points[1:])):
                raise FigureLayoutError(f"Fletcher connectors {route.source!r}->{route.target!r} and {other.source!r}->{other.target!r} overlap.")


def build_fletcher_geometry(spec: FletcherSpec) -> DiagramGeometry:
    nodes, edges, levels = spec.nodes, spec.edges, spec.levels
    layer_count = max(levels.values(), default=0) + 1
    layers = [[node_id for node_id in nodes if levels[node_id] == layer] for layer in range(layer_count)]
    skip = [idx for idx, (source, target, _) in enumerate(edges) if levels[target] > levels[source] + 1]
    width = max(440.0, layer_count * 150.0)
    height = max(180.0, max(map(len, layers)) * 90.0)
    if skip:
        height += 2 * (max(1, (len(skip) + 1) // 2) * 28 + 16)
    if width > 2000 or height > 2000:
        raise FigureLayoutError("Fletcher graph exceeds safe canvas dimensions; reduce layers or split the graph.")
    node_w, node_h, margin = 108.0, 46.0, 8.0
    gap = (width - 2 * margin - layer_count * node_w) / max(1, layer_count - 1)
    positions: Dict[str, Box] = {}
    for layer_idx, layer in enumerate(layers):
        x = margin + layer_idx * (node_w + gap) if layer_count > 1 else (width - node_w) / 2
        for row, node_id in enumerate(layer):
            y = (row + 1) * height / (len(layer) + 1) - node_h / 2
            positions[node_id] = Box(x, y, node_w, node_h)

    adjacent = [idx for idx, (source, target, _) in enumerate(edges) if levels[target] == levels[source] + 1]
    outgoing = {node_id: [idx for idx in adjacent if edges[idx][0] == node_id] for node_id in nodes}
    incoming = {node_id: [idx for idx in adjacent if edges[idx][1] == node_id] for node_id in nodes}

    def ports(node_id: str, indices: List[int], outgoing_edge: bool) -> Dict[int, float]:
        center = positions[node_id].y + node_h / 2
        if len(indices) <= 1:
            return {idx: center for idx in indices}
        ordered = sorted(indices, key=lambda idx: positions[edges[idx][1] if outgoing_edge else edges[idx][0]].y)
        spacing = min(20.0, (node_h - 12.0) / (len(ordered) - 1))
        if spacing < 4:
            raise FigureLayoutError(f"Fletcher node {node_id!r} has too many adjacent connectors for distinct ports.")
        return {idx: center + (rank - (len(ordered) - 1) / 2) * spacing for rank, idx in enumerate(ordered)}

    exit_ports = {node_id: ports(node_id, indices, True) for node_id, indices in outgoing.items()}
    entry_ports = {node_id: ports(node_id, indices, False) for node_id, indices in incoming.items()}
    gap_edges: Dict[int, List[int]] = {}
    for idx in adjacent:
        gap_edges.setdefault(levels[edges[idx][0]], []).append(idx)
    route_x: Dict[int, float] = {}
    for layer, indices in gap_edges.items():
        source_right = margin + layer * (node_w + gap) + node_w
        target_left = margin + (layer + 1) * (node_w + gap)
        ordered = sorted(indices, key=lambda idx: (positions[edges[idx][0]].y + positions[edges[idx][1]].y) / 2)
        spread = min(10.0, max(0.0, (gap - 18.0) / max(1, len(ordered) - 1)))
        for rank, idx in enumerate(ordered):
            route_x[idx] = (source_right + target_left) / 2 + (rank - (len(ordered) - 1) / 2) * spread

    routes: List[EdgeRoute] = []
    label_preferences: List[Tuple[int, float, float, float]] = []
    skip_side = {idx: ("top" if rank % 2 == 0 else "bottom", rank // 2) for rank, idx in enumerate(skip)}
    skip_ports: Dict[Tuple[str, str, str], Dict[int, float]] = {}
    for node_id in nodes:
        for side in ("top", "bottom"):
            for role in ("source", "target"):
                indices = [idx for idx in skip if (edges[idx][0] if role == "source" else edges[idx][1]) == node_id and skip_side[idx][0] == side]
                if indices:
                    spacing = min(16.0, 64.0 / max(1, len(indices) - 1))
                    skip_ports[(node_id, side, role)] = {idx: positions[node_id].x + node_w / 2 + (rank - (len(indices) - 1) / 2) * spacing for rank, idx in enumerate(indices)}

    for idx, (source, target, label) in enumerate(edges):
        source_box, target_box = positions[source], positions[target]
        if idx in adjacent:
            sx, tx = source_box.x + node_w, target_box.x
            sy, ty = exit_ports[source][idx], entry_ports[target][idx]
            elbow, tip_x = route_x[idx], tx - 1.0
            points = [(sx, sy), (elbow, sy), (elbow, ty), (tip_x, ty)]
            label_w = max(32.0, gap - 4.0)
            label_x = (sx + tx - label_w) / 2
            upper = min(sy, ty) < height / 2
            label_y = 34.0 if upper else height - 58.0
            if min(sy, ty) == max(sy, ty):
                # Straight (port-level) arrow: keep the label beside the arrow,
                # just above it — not in the far margin.
                label_y = sy - 24.0 - 4.0
        else:
            side, lane = skip_side[idx]
            sx = skip_ports[(source, side, "source")][idx]
            tx = skip_ports[(target, side, "target")][idx]
            if side == "top":
                sy, ty = source_box.y, target_box.y - 1
                lane_y = 16 + lane * 28
                label_y = lane_y + 4
            else:
                sy, ty = source_box.y + node_h, target_box.y + node_h + 1
                lane_y = height - 16 - lane * 28
                label_y = lane_y - 22
            points = [(sx, sy), (sx, lane_y), (tx, lane_y), (tx, ty)]
            label_w = min(120.0, max(32.0, abs(tx - sx) - 16))
            label_x = (sx + tx - label_w) / 2
        routes.append(EdgeRoute(source, target, label, points, _arrow(points), None))
        if label:
            label_preferences.append((idx, label_x, label_y, label_w))

    for idx, label_x, preferred_y, label_w in label_preferences:
        route = routes[idx]
        label_h = 24.0 if idx in adjacent else 18.0
        candidates = [preferred_y] + [preferred_y + sign * offset for offset in range(6, int(height), 6) for sign in (1, -1)]
        placed = None
        for y in candidates:
            box = Box(label_x, y, label_w, label_h)
            if box.y < 2 or box.y + box.height > height - 2 or any(_box_overlap(box, node) for node in positions.values()):
                continue
            if any(other.label_box and _box_overlap(box, other.label_box) for other in routes):
                continue
            if any(_segment_hits_box(a, b, box, 1.0) for other in routes for a, b in zip(other.points, other.points[1:])):
                continue
            placed = box
            break
        if placed is None:
            raise FigureLayoutError(f"Fletcher label for {route.source!r} -> {route.target!r} cannot fit without overlap.")
        routes[idx] = EdgeRoute(route.source, route.target, route.label, route.points, route.arrow, placed)
    geometry = DiagramGeometry(width, height, positions, routes)
    audit_diagram_geometry(geometry)
    return geometry


def _crop_vertically(geometry: DiagramGeometry, margin: float = 8.0) -> DiagramGeometry:
    """Trim the unused bands above and below the drawn content."""
    boxes = list(geometry.nodes.values()) + [r.label_box for r in geometry.routes if r.label_box]
    ys = [y for route in geometry.routes for _, y in [*route.points, *route.arrow]]
    top = min([b.y for b in boxes] + ys) - margin
    bottom = max([b.y + b.height for b in boxes] + ys) + margin

    def box(b: Box) -> Box:
        return Box(b.x, b.y - top, b.width, b.height)

    def path(points):
        return type(points)((x, y - top) for x, y in points)

    routes = [
        EdgeRoute(r.source, r.target, r.label, path(r.points), path(r.arrow), box(r.label_box) if r.label_box else None)
        for r in geometry.routes
    ]
    nodes = {node_id: box(b) for node_id, b in geometry.nodes.items()}
    return DiagramGeometry(geometry.width, bottom - top, nodes, routes)


def _route_distance(box: Box, points: Sequence[Tuple[float, float]]) -> float:
    return min(
        math.hypot(
            max(min(x0, x1) - (box.x + box.width), 0.0, box.x - max(x0, x1)),
            max(min(y0, y1) - (box.y + box.height), 0.0, box.y - max(y0, y1)),
        )
        for (x0, y0), (x1, y1) in zip(points, points[1:])
    )


def _has_detached_label(geometry: DiagramGeometry) -> bool:
    """True when a reader could not tell which edge a label belongs to."""
    for route in geometry.routes:
        if route.label_box is None:
            continue
        own = _route_distance(route.label_box, route.points)
        others = [_route_distance(route.label_box, o.points) for o in geometry.routes if o is not route]
        if own > 40 or (own > 8 and others and min(others) <= own + 2):
            return True
    return False


def _count_crossings(geometry: DiagramGeometry) -> int:
    """Places where one connector passes through another."""
    def straightened(points: Sequence[Tuple[float, float]]):
        kept = [points[0]]
        for here, after in zip(points[1:], list(points[2:]) + [None]):
            if after is None or not (kept[-1][0] == here[0] == after[0] or kept[-1][1] == here[1] == after[1]):
                kept.append(here)
        return list(zip(kept, kept[1:]))

    paths = [straightened(route.points) for route in geometry.routes]
    total = 0
    for i, first in enumerate(paths):
        for second in paths[i + 1:]:
            for one in first:
                for two in second:
                    for (h0, h1), (v0, v1) in ((one, two), (two, one)):
                        total += bool(
                            h0[1] == h1[1] and v0[0] == v1[0]
                            and min(h0[0], h1[0]) < v0[0] < max(h0[0], h1[0])
                            and min(v0[1], v1[1]) < h0[1] < max(v0[1], v1[1])
                        )
    return total


def _fletcher_geometry(spec: FletcherSpec) -> DiagramGeometry:
    """Direct routing where it reads well, layered routing otherwise."""
    from .fletcher_routing import FenceLayoutBudgetExceeded, build_layered_geometry

    try:
        direct = build_fletcher_geometry(spec)
    except FigureLayoutError as refusal:
        try:
            return build_layered_geometry(spec)
        except FenceLayoutBudgetExceeded:
            # #50: the stated wall-clock refusal is the honest failure; do not
            # swap it for the direct router's (less specific) refusal message.
            raise
        except FigureLayoutError:
            raise refusal
    detached = _has_detached_label(direct)
    crossings = _count_crossings(direct)
    if detached or crossings:
        try:
            layered = build_layered_geometry(spec)
        except FigureLayoutError:  # budget refusal included: keep the direct drawing
            return direct
        if detached or _count_crossings(layered) < crossings:
            return layered
    return direct


def _fletcher(code: str, paths: List[str]) -> Tuple[str, float, str]:
    spec = parse_fletcher(code)
    geometry = _crop_vertically(_fletcher_geometry(spec))
    audit_diagram_geometry(geometry)
    # A figure places at the book page width regardless of its canvas, so
    # printed labels shrink with canvas width — and master.typ re-draws an
    # inline SVG at CHART_MAX_HEIGHT when the canvas is taller, shrinking it
    # by the height ratio too. A label that would print below the readable
    # minimum on either axis refuses rather than printing illegibly, instead
    # of letting dense or tall graphs print at median ~6pt or under.
    printed_width = 420.0
    printed_scale = min(printed_width / geometry.width, CHART_MAX_HEIGHT / geometry.height)
    smallest_label = 8.5  # edge labels are the smallest in this renderer
    if smallest_label * printed_scale < CHART_MIN_PRINTED_TEXT:
        raise FigureLayoutError(
            f"Fletcher labels would print at {smallest_label * printed_scale:.1f}pt, below the readable "
            f"minimum {CHART_MIN_PRINTED_TEXT:.1f}pt; reduce layers or use shorter labels, or split the graph."
        )
    elements: List[str] = []
    placements: List[Tuple[str, float, float, float]] = []
    for route in geometry.routes:
        elements.append(_polyline(route.points))
        elements.append(_polyline(route.arrow))
        if route.label_box:
            box = route.label_box
            elements.append(_text_at(box.x, box.y, box.width, box.height, route.label, size=8.5, fill=_FIG_LABEL))
            placements.append((route.label, box.width, box.height, 8.5))
    for node_id, label in spec.nodes.items():
        box = geometry.nodes[node_id]
        elements.append(
            f'#place(top + left, dx: {_number(box.x)}pt, dy: {_number(box.y)}pt)['
            f'#rect(width: {_number(box.width)}pt, height: {_number(box.height)}pt, radius: 5pt, '
            f'fill: rgb("{_FIG_NODE_FILL}"), stroke: 1pt + rgb("{_FIG_NODE_STROKE}")'
            ')]'
        )
        elements.append(_text_at(box.x + 5, box.y + 2, box.width - 10, box.height - 4, label, size=9.5))
        placements.append((label, box.width - 10, box.height - 4, 9.5))
    all_text = " ".join([*spec.nodes.values(), *(edge[2] for edge in spec.edges)])
    font = _font_family(all_text, paths)
    _preflight_text(font, paths, placements)
    svg = _compile_svg(geometry.width, geometry.height, font, elements, paths)
    return svg, 420.0, "Flow diagram: " + "; ".join(spec.nodes.values())


def _nice_step(value: float) -> float:
    if value <= 0:
        return 1.0
    magnitude = 10 ** math.floor(math.log10(value))
    fraction = value / magnitude
    return (1 if fraction <= 1 else 2 if fraction <= 2 else 5 if fraction <= 5 else 10) * magnitude


def parse_vega_lite(code: str) -> VegaSpec:
    try:
        spec = _mapping(json.loads(code), "Vega-Lite figure")
    except json.JSONDecodeError as exc:
        raise FigureSpecError(f"Invalid Vega-Lite JSON: {exc}") from exc
    _allowed(spec, {"$schema", "width", "height", "data", "mark", "encoding", "title", "description"}, "Vega-Lite figure")
    schema = spec.get("$schema", "")
    if schema and (not isinstance(schema, str) or not re.fullmatch(r"https://vega\.github\.io/schema/vega-lite/v5(?:\.\d+\.\d+)?\.json", schema)):
        raise FigureSpecError(f"Vega-Lite schema {schema!r} is unsupported; supported schema: v5.")
    mark = spec.get("mark")
    if isinstance(mark, str):
        mark = {"type": mark}
    mark = _mapping(mark, "Vega-Lite mark")
    radii_keys = {"cornerRadius", "cornerRadiusEnd", "cornerRadiusTopLeft", "cornerRadiusTopRight", "cornerRadiusBottomLeft", "cornerRadiusBottomRight"}
    _allowed(mark, {"type", "color"} | radii_keys, "Vega-Lite mark")
    if mark.get("type") != "bar":
        raise FigureSpecError(f"Vega-Lite mark {mark.get('type')!r} is unsupported; supported mark: bar.")
    data = _mapping(spec.get("data"), "Vega-Lite data")
    _allowed(data, {"values"}, "Vega-Lite data")
    values = data.get("values")
    if not isinstance(values, list) or not values:
        raise FigureSpecError("Vega-Lite bar chart requires non-empty data.values.")
    if len(values) > 100:
        raise FigureSpecError("Vega-Lite bar charts support at most 100 categories.")
    encoding = _mapping(spec.get("encoding"), "Vega-Lite encoding")
    _allowed(encoding, {"x", "y"}, "Vega-Lite encoding")
    x = _mapping(encoding.get("x"), "Vega-Lite x encoding")
    y = _mapping(encoding.get("y"), "Vega-Lite y encoding")
    _allowed(x, {"field", "type", "title"}, "Vega-Lite x encoding")
    _allowed(y, {"field", "type", "title"}, "Vega-Lite y encoding")
    if x.get("type") == "nominal" and y.get("type") == "quantitative":
        horizontal = False
    elif x.get("type") == "quantitative" and y.get("type") == "nominal":
        horizontal = True
    else:
        raise FigureSpecError(
            "Vega-Lite bar chart requires nominal x with quantitative y, or quantitative x with nominal y encodings."
        )
    x_field = _nonempty_string(x.get("field"), "Vega-Lite x field")
    y_field = _nonempty_string(y.get("field"), "Vega-Lite y field")
    x_title = _axis_title(x.get("title", x_field), "Vega-Lite x title")
    y_title = _axis_title(y.get("title", y_field), "Vega-Lite y title")
    label_field, value_field = (y_field, x_field) if horizontal else (x_field, y_field)
    rows: List[Tuple[str, float]] = []
    for row in values:
        row = _mapping(row, "Vega-Lite data row")
        label = _nonempty_string(row.get(label_field), f"Vega-Lite row {label_field!r}")
        value = row.get(value_field)
        # Outside this range the axis arithmetic itself overflows or underflows.
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not (value == 0 or 1e-300 <= abs(value) <= 1e300):
            raise FigureSpecError(f"Vega-Lite value for {label!r} must be a finite number between 1e-300 and 1e300 in size.")
        rows.append((label, value))
    if len({label for label, _ in rows}) != len(rows):
        raise FigureSpecError("Vega-Lite nominal categories must be unique in the supported bar subset.")
    for key in ("width", "height"):
        if key in spec and (isinstance(spec[key], bool) or not isinstance(spec[key], (int, float)) or not math.isfinite(spec[key]) or not 1 <= spec[key] <= 2000):
            raise FigureSpecError(f"Vega-Lite {key} must be finite and between 1 and 2000.")
    radii: Dict[str, float] = {}
    for key in radii_keys:
        if key in mark:
            value = mark[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise FigureSpecError(f"Vega-Lite {key} must be a finite non-negative number.")
            radii[key] = float(value)
    color = mark.get("color", _FIG_VEGA_BAR)
    try:
        _ce_normalize_hex(color)  # CE-1.0.0: engine owns hex validation (value preserved verbatim)
    except _ColorEngineError:
        raise FigureSpecError("Vega-Lite bar color must be a six-digit hex color.") from None
    title = spec.get("title", "")
    description = spec.get("description", "")
    if not isinstance(title, str) or not isinstance(description, str):
        raise FigureSpecError("Vega-Lite title and description must be strings.")
    return VegaSpec(x_title, y_title, rows, float(spec.get("width", 240)), float(spec.get("height", 150)), radii, color, title.strip(), description.strip(), horizontal)


def _axis_title(value: Any, label: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise FigureSpecError(f"{label} must be a string or null.")
    return value


def _corner_radii(spec: VegaSpec, value: float, bar_w: float, bar_h: float, horizontal: bool = False) -> Dict[str, float]:
    base = spec.radii.get("cornerRadius", 0.0)
    end = spec.radii.get("cornerRadiusEnd", base)
    top = ("cornerRadiusTopLeft", "cornerRadiusTopRight")
    bottom = ("cornerRadiusBottomLeft", "cornerRadiusBottomRight")
    right = ("cornerRadiusTopRight", "cornerRadiusBottomRight")
    left = ("cornerRadiusTopLeft", "cornerRadiusBottomLeft")
    cap = min(bar_w / 2, bar_h / 2)
    result = {}
    for key in top + bottom:
        if horizontal:
            finished = (key in right) if value >= 0 else (key in left)
        else:
            finished = (key in top and value >= 0) or (key in bottom and value < 0)
        default = end if finished else base
        result[key] = min(cap, spec.radii.get(key, default))
    return result


def _plain_number(text: str) -> str:
    """Digits instead of exponent form, unless there would be too many to read."""
    plain = format(Decimal(text), "f")
    return plain if len(plain) <= 16 else text


def _value_text(value: float) -> str:
    return _plain_number(str(value))


def _vega_lite(code: str, paths: List[str]) -> Tuple[str, float, str]:
    spec = parse_vega_lite(code)
    all_text = " ".join([spec.title, spec.x_title, spec.y_title, *(label for label, _ in spec.rows)])
    font = _font_family(all_text, paths)
    _reject_unreadable_glyphs(all_text, font, paths)

    minimum = min(0.0, *(value for _, value in spec.rows))
    maximum = max(0.0, *(value for _, value in spec.rows))
    if minimum == maximum:
        maximum = 1.0
    step = _nice_step((maximum - minimum) / 4)
    low = math.floor(minimum / step) * step
    high = math.ceil(maximum / step) * step
    ticks = [low + i * step for i in range(int(round((high - low) / step)) + 1)]
    if len(ticks) > 12:
        raise FigureLayoutError("Vega-Lite chart scale would produce too many ticks.")
    tick_labels = [_plain_number(f"{tick:.12g}") for tick in ticks]
    value_labels = [_value_text(value) for _, value in spec.rows]
    widths = [width for width, _ in _measure_text(
        font, paths, CHART_LEADING, [*((text, None, 7.5) for text in tick_labels), *((text, None, 8.5) for text in value_labels)]
    )]
    tick_width = max(29.0, *widths[:len(ticks)])
    value_width = max(widths[len(ticks):])
    if spec.horizontal:
        value_widths = widths[len(ticks):]
        # Names wrap at a fixed width so the gutter is known before the width
        # loop; a name taller than its row is refused instead of overflowing.
        cat_sizes = _measure_text(font, paths, CHART_LEADING, [(label, 100.0, 8.0) for label, _ in spec.rows])
        cat_width = max(size[0] for size in cat_sizes) + 4
        cat_heights = [size[1] for size in cat_sizes]
        # Negative bars reach left, so their labels need a band beside the names.
        plot_x_h = max(cat_width + 13, tick_width / 2 + 3) + (value_width + 3 if minimum < 0 else 0.0)

    def draw(plot_w: float) -> Tuple[str, float]:
        slot = plot_w / len(spec.rows)
        if slot < 24:
            raise FigureLayoutError(
                "Vega-Lite categories would be too narrow to render legibly; use fewer categories or shorter names."
            )
        titles = [(spec.title, 10.0, 18.0), (spec.y_title, 8.5, 18.0), (spec.x_title, 8.5, 15.0)]
        wrapped = _measure_text(font, paths, CHART_LEADING, [
            *((text, plot_w, size) for text, size, _ in titles),
            *((category, slot - 4, 8.0) for category, _ in spec.rows),
        ])
        category_h = min(30.0, max(27.0, *(height for _, height in wrapped[len(titles):])))  # up to three lines
        title_h, y_title_h, x_title_h = (
            max(least, height + 8) for (_, _, least), (_, height) in zip(titles, wrapped)
        )
        if not spec.title:
            title_h = 0.0
        # Value labels extend past the bars: keep them clear of the y title and the categories.
        top, bottom = 5.0 + title_h + y_title_h, 10.0 + category_h + x_title_h
        plot_h = min(spec.height, CHART_MAX_HEIGHT - top - bottom)
        if plot_h / (len(ticks) - 1) < 7:
            raise FigureLayoutError("Vega-Lite chart height is too small for its axis labels; use a taller chart or shorter titles.")
        unit = plot_h / (high - low)
        headroom = max(0.0, 11 - (high - maximum) * unit) if spec.y_title and any(v >= 0 for _, v in spec.rows) else 0.0
        footroom = max(0.0, 10 - (minimum - low) * unit) if minimum < 0 else 0.0
        plot_x, plot_y = tick_width + 13, top + headroom
        width, height = plot_x + plot_w + 18, top + headroom + plot_h + footroom + bottom
        printed_width = min(CHART_MAX_WIDTH, width * 1.2)
        printed_scale = min(printed_width / width, CHART_MAX_HEIGHT / height)
        value_size = float(_number(min(8.5, 8.5 * (slot - 2) / value_width)))
        if value_size * printed_scale < CHART_MIN_PRINTED_TEXT:
            raise FigureLayoutError(
                "Vega-Lite value labels would overlap; use fewer categories or shorter values "
                "(put the unit in the axis title)."
            )
        baseline = plot_y + plot_h + low * unit
        elements: List[str] = []
        placements: List[Tuple[str, float, float, float]] = []

        def label(x: float, y: float, box_w: float, box_h: float, text: str, size: float, **style: str) -> None:
            if text:
                elements.append(_text_at(x, y, box_w, box_h, text, size=size, **style))
                placements.append((text, box_w, box_h, size))

        label(plot_x, 1, plot_w, title_h, spec.title, 10.0)
        label(plot_x, 1 + title_h, plot_w, y_title_h, spec.y_title, 8.5)
        for tick, text in zip(ticks, tick_labels):
            y_pos = plot_y + plot_h - (tick - low) * unit
            elements.append(_line(plot_x, y_pos, plot_x + plot_w, y_pos, color=_FIG_GRID, width=0.45))
            label(5, y_pos - 7, tick_width, 14, text, 7.5, fill=_FIG_LABEL)
        elements.append(_line(plot_x, plot_y, plot_x, plot_y + plot_h, color=_FIG_AXIS, width=0.8))
        elements.append(_line(plot_x, baseline, plot_x + plot_w, baseline, color=_FIG_AXIS, width=0.8))
        bar_w = min(42.0, slot * 0.58)
        for idx, ((category, value), text) in enumerate(zip(spec.rows, value_labels)):
            center = plot_x + slot * (idx + 0.5)
            bar_h = abs(value) * unit
            y_pos = baseline - bar_h if value >= 0 else baseline
            radii = _corner_radii(spec, value, bar_w, bar_h)
            if bar_h > 0:
                elements.append(
                    f'#place(top + left, dx: {_number(center - bar_w / 2)}pt, dy: {_number(y_pos)}pt)['
                    f'#rect(width: {_number(bar_w)}pt, height: {_number(bar_h)}pt, '
                    f'radius: (top-left: {_number(radii["cornerRadiusTopLeft"])}pt, top-right: {_number(radii["cornerRadiusTopRight"])}pt, '
                    f'bottom-left: {_number(radii["cornerRadiusBottomLeft"])}pt, bottom-right: {_number(radii["cornerRadiusBottomRight"])}pt), '
                    f'fill: rgb("{spec.color}"), stroke: none)]'
                )
            label(center - slot / 2 + 1, y_pos - 15 if value >= 0 else y_pos + bar_h + 2, slot - 2, 13, text, value_size)
            label(center - slot / 2 + 2, plot_y + plot_h + footroom + 5, slot - 4, category_h, category, 8.0)
        label(plot_x, height - x_title_h - 2, plot_w, x_title_h, spec.x_title, 8.5)
        _preflight_text(font, paths, placements, CHART_LEADING)
        return _compile_svg(width, height, font, elements, paths, CHART_LEADING), printed_width

    def draw_horizontal(plot_w: float) -> Tuple[str, float]:
        count = len(spec.rows)
        content_w = plot_x_h + plot_w - 4
        titles = [(spec.title, 10.0, 18.0), (spec.y_title, 8.5, 18.0), (spec.x_title, 8.5, 15.0)]
        wrapped = _measure_text(font, paths, CHART_LEADING, [
            (spec.title, content_w, 10.0), (spec.y_title, content_w, 8.5), (spec.x_title, plot_w, 8.5),
        ])
        title_h, y_title_h, x_title_h = (
            max(least, height + 8) for (_, _, least), (_, height) in zip(titles, wrapped)
        )
        if not spec.title:
            title_h = 0.0
        top, bottom = 5.0 + title_h + y_title_h, 24.0 + x_title_h
        # Like the width, the requested height is a preference: grow the plot
        # just enough to give every row its 24 pt, up to the figure cap.
        plot_h = min(max(spec.height, count * 24.0), CHART_MAX_HEIGHT - top - bottom)
        pitch = plot_h / count
        if pitch < 24:
            raise FigureLayoutError(
                "Vega-Lite chart is too short for its rows; use fewer categories or a taller chart."
            )
        if max(cat_heights) > pitch:
            raise FigureLayoutError(
                "Vega-Lite category names are too tall for their rows; use shorter names, "
                "fewer categories or a taller chart."
            )
        if len(ticks) > 1 and plot_w / (len(ticks) - 1) < tick_width:
            raise FigureLayoutError(
                "Vega-Lite chart cannot fit its axis labels; use fewer ticks or shorter numbers."
            )
        unit = plot_w / (high - low)
        plot_y = top
        zero_x = plot_x_h + (0 - low) * unit
        width, height = plot_x_h + plot_w + value_width + 18, top + plot_h + bottom
        printed_width = min(CHART_MAX_WIDTH, width * 1.2)
        printed_scale = min(printed_width / width, CHART_MAX_HEIGHT / height)
        elements: List[str] = []
        placements: List[Tuple[str, float, float, float]] = []

        def label(x: float, y: float, box_w: float, box_h: float, text: str, size: float, **style: str) -> None:
            if text:
                elements.append(_text_at(x, y, box_w, box_h, text, size=size, **style))
                placements.append((text, box_w, box_h, size))

        label(4, 1, content_w, title_h, spec.title, 10.0)
        label(4, 1 + title_h, content_w, y_title_h, spec.y_title, 8.5)
        for tick, text in zip(ticks, tick_labels):
            x_pos = plot_x_h + (tick - low) * unit
            elements.append(_line(x_pos, plot_y, x_pos, plot_y + plot_h, color=_FIG_GRID, width=0.45))
            label(x_pos - tick_width / 2, plot_y + plot_h + 5, tick_width, 14, text, 7.5, fill=_FIG_LABEL)
        elements.append(_line(plot_x_h, plot_y, plot_x_h, plot_y + plot_h, color=_FIG_AXIS, width=0.8))
        elements.append(_line(zero_x, plot_y, zero_x, plot_y + plot_h, color=_FIG_AXIS, width=0.8))
        thickness = min(42.0, pitch * 0.58)
        for idx, ((category, value), text) in enumerate(zip(spec.rows, value_labels)):
            row_top = plot_y + pitch * idx
            center = row_top + pitch / 2
            bar_len = abs(value) * unit
            x_pos = zero_x - bar_len if value < 0 else zero_x
            y_pos = center - thickness / 2
            radii = _corner_radii(spec, value, bar_len, thickness, horizontal=True)
            if bar_len > 0:
                elements.append(
                    f'#place(top + left, dx: {_number(x_pos)}pt, dy: {_number(y_pos)}pt)['
                    f'#rect(width: {_number(bar_len)}pt, height: {_number(thickness)}pt, '
                    f'radius: (top-left: {_number(radii["cornerRadiusTopLeft"])}pt, top-right: {_number(radii["cornerRadiusTopRight"])}pt, '
                    f'bottom-left: {_number(radii["cornerRadiusBottomLeft"])}pt, bottom-right: {_number(radii["cornerRadiusBottomRight"])}pt), '
                    f'fill: rgb("{spec.color}"), stroke: none)]'
                )
            if value >= 0:
                label(zero_x + bar_len + 3, center - 7, value_widths[idx], 13, text, 8.5)
            else:
                label(zero_x - bar_len - 3 - value_widths[idx], center - 7, value_widths[idx], 13, text, 8.5)
            label(4, row_top, cat_width - 4, pitch, category, 8.0)
        label(plot_x_h, height - x_title_h - 2, plot_w, x_title_h, spec.x_title, 8.5)
        _preflight_text(font, paths, placements, CHART_LEADING)
        return _compile_svg(width, height, font, elements, paths, CHART_LEADING), printed_width

    # The page fixes the printed size, so a larger chart only prints smaller
    # text. Stay within the requested width if possible. It is a preference,
    # though: rather than refuse, widen to the page width and then, only when
    # labels need it, to where the 7.5pt tick labels reach the minimum size.
    margins = plot_x_h + value_width + 18 if spec.horizontal else tick_width + 31
    page = CHART_MAX_WIDTH - margins
    limit = CHART_MAX_WIDTH * 7.5 / CHART_MIN_PRINTED_TEXT - margins

    def steps(start: float, end: float, count: int = 3) -> List[float]:
        return [start + (end - start) * step / count for step in range(1, count + 1)]

    narrowest, widest = min(spec.width, page), min(spec.width, limit)
    widths = [narrowest, *steps(narrowest, widest)]
    if widest < page:
        widths += steps(widest, page)
    widths += steps(max(widest, page), limit, 8)  # text shrinks here, so take small steps
    draw_chart = draw_horizontal if spec.horizontal else draw
    refusal: Optional[FigureLayoutError] = None
    for plot_w in dict.fromkeys(widths):
        try:
            svg, printed_width = draw_chart(plot_w)
            break
        except FigureLayoutError as exc:
            refusal = exc
    else:
        # Every widening attempt has already failed: the final message must not
        # suggest enlarging the figure (the loop already tried the page limit).
        inner = re.sub(r"\s*or enlarge the figure\.?", "", str(refusal)).rstrip()
        raise FigureLayoutError(
            "Vega-Lite chart cannot be legibly rendered even at the page limit; "
            "use fewer categories or shorter labels/values. "
            f"({inner})"
        ) from refusal
    category_axis = spec.y_title if spec.horizontal else spec.x_title
    value_axis = spec.x_title if spec.horizontal else spec.y_title
    default_alt = f"Bar chart: {category_axis or 'categories'} versus {value_axis or 'values'}; " + ", ".join(
        f"{category}: {text}" for (category, _), text in zip(spec.rows, value_labels)
    )
    if spec.description:
        default_alt = spec.description + ". " + default_alt
    return svg, printed_width, default_alt


def figure_semantic_summary(language: str, code: str) -> Optional[str]:
    """Return plain semantic content, never author source or accessibility metadata."""
    try:
        if language == "fletcher":
            spec = parse_fletcher(code)
            parts = ["Nodes: " + ", ".join(spec.nodes.values())]
            if spec.edges:
                parts.append("Connections: " + "; ".join(
                    f"{spec.nodes[source]} → {spec.nodes[target]}" + (f" ({label})" if label else "")
                    for source, target, label in spec.edges
                ))
            return ". ".join(parts)
        if language == "vega-lite":
            chart = parse_vega_lite(code)
            category, value = (chart.y_title, chart.x_title) if chart.horizontal else (chart.x_title, chart.y_title)
            return f"{category or 'Category'} / {value or 'Value'}: " + "; ".join(
                f"{label}: {_value_text(value)}" for label, value in chart.rows
            )
    except FigureSpecError:
        return None
    from uape_layout.plugin_pipeline import plugin_semantic_summary

    return plugin_semantic_summary(language, code)


def figure_expected_labels(language: str, code: str) -> List[str]:
    """Exact rendered labels the source-aware critic must find in the PDF.

    Returns node + edge labels for Fletcher DAGs and titles + categories +
    values for Vega-Lite bars. Empty for unsupported/invalid specs (the
    parser will already have raised or degraded in that case).
    """
    try:
        if language == "fletcher":
            spec = parse_fletcher(code)
            labels = list(spec.nodes.values())
            labels.extend(label for _, _, label in spec.edges if label)
            return labels
        if language == "vega-lite":
            chart = parse_vega_lite(code)
            axes = (chart.y_title, chart.x_title) if chart.horizontal else (chart.x_title, chart.y_title)
            labels = [item for item in (chart.title, *axes) if item]
            labels.extend(label for label, _ in chart.rows)
            labels.extend(_value_text(value) for _, value in chart.rows)
            return labels
    except FigureSpecError:
        return []
    from uape_layout.plugin_pipeline import plugin_expected_labels

    return plugin_expected_labels(language, code)


def fallback_markdown_figure(
    language: str, code: str, figure_id: str, lang: str, caption: Optional[str]
) -> Optional[List[DocumentBlock]]:
    """Return accessible semantic content when a valid spec cannot be drawn."""
    blocks: List[DocumentBlock] = []
    if caption:
        blocks.append(ParagraphNode(id=f"{figure_id}_caption", lang=lang, spans=[TextSpan(text=caption, bold=True)]))
    try:
        if language == "fletcher":
            spec = parse_fletcher(code)
            items = [
                [TextSpan(text=f"{spec.nodes[source]} → {spec.nodes[target]}" + (f" ({label})" if label else ""))]
                for source, target, label in spec.edges
            ] or [[TextSpan(text=label)] for label in spec.nodes.values()]
            blocks.append(ListNode(id=f"{figure_id}_fallback", lang=lang, items=items))
        elif language == "vega-lite":
            chart = parse_vega_lite(code)
            headers = [TableCell(spans=[TextSpan(text=chart.x_title or "Category")], is_header=True), TableCell(spans=[TextSpan(text=chart.y_title or "Value")], is_header=True)]
            rows = [[TableCell(spans=[TextSpan(text=label)]), TableCell(spans=[TextSpan(text=_value_text(value))])] for label, value in chart.rows]
            blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[1.0, 1.0]))
        else:
            from uape_layout.plugin_pipeline import plugin_semantic_blocks

            plugin_blocks = plugin_semantic_blocks(language, code, figure_id, lang, None)
            if not plugin_blocks:
                return None
            blocks.extend(plugin_blocks)
    except FigureSpecError:
        return None
    return blocks


def render_markdown_figure(
    language: str, code: str, font_paths: Optional[Sequence[Path]] = None
) -> Tuple[str, float, str]:
    """Return (SVG, placed width in pt, derived alt text) for a supported fence."""
    paths = _font_paths(font_paths)
    if language == "fletcher":
        return _fletcher(code, paths)
    if language == "vega-lite":
        return _vega_lite(code, paths)
    # Registry-driven plugin dialects (Phases 3–6): IR -> selection -> adapter.
    from uape_layout.plugin_pipeline import render_plugin_figure
    from uape_layout.renderer_registry import default_registry, select_renderer

    registry = default_registry()
    if language in registry.fence_index():
        try:
            entry = select_renderer(language)
        except KeyError as exc:
            raise FigureSpecError(str(exc)) from exc
        if entry.channel == "arena" and os.environ.get("UAPE_ENABLE_ARENA") != "1":
            # #52 (owner decision, 2026-12-26): this is an AVAILABILITY refusal,
            # not malformed author input — the fence parsed and selected fine.
            # FigureSpecError is exactly the class should_degrade refuses to
            # degrade ("malformed/unsupported input"), which crashed the
            # default import build (exit 3) instead of degrading to the designed
            # diagnostic + QA issue. FigureRenderError keeps strict mode
            # fail-closed while letting the auto policy fall back.
            raise FigureRenderError(
                f"arena renderer '{entry.renderer_id}' is disabled by default; "
                "set UAPE_ENABLE_ARENA=1 to enable arena-channel figures"
            )
        return render_plugin_figure(language, code, font_paths=font_paths)
    raise FigureSpecError(f"Unsupported Markdown figure language {language!r}.")
