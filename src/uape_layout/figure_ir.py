"""Shared semantic IR for the registry-driven figure pipeline (Phase 3).

Flow (mission-mandated):
    raw fence -> parser -> validated semantic IR -> renderer selection
    -> adapter execution -> asset audit -> layout integration
    -> clean or degraded result + manifest entry.

No renderer interprets raw fences: every fence dialect is parsed here into a
versioned, schema-checked IR.  Unknown fields raise :class:`FigureSpecError`
(rule 7).  The IR carries everything needed for semantic fallback (data
tables, edge lists, raw source) so a failed render never silently drops
scientific meaning.

IR version: 1.0.0.  Each IR model declares ``kind`` (fence-independent) so
multiple renderers can target the same IR (e.g. the legacy declarative
diagram renderer and the arena ``fletcher-pkg`` adapter both consume
``diagram`` IR).
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from uape_layout.rendering_harness import FigureSpecError
from uape_layout.schema import DocumentBlock, ListNode, ParagraphNode, TableCell, TableNode, TextSpan

IR_VERSION = "1.0.0"

_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
_REF_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,23}$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_SMILES_RE = re.compile(r"^[A-Za-z0-9@+\-\[\]\(\)\\\/=#$:.%~]{1,2000}$")

MAX_POINTS = 400
MAX_SERIES = 6
MAX_NODES = 60
MAX_EDGES = 120
MAX_ELEMENTS = 40
MAX_SETS = 3

MATRIX_MARKS = {"●", "○", "◆", "◇", "✓", "✗", "×", "−", "-", "+", "|", "●○", ""}


def _yaml_mapping(code: str, label: str) -> Dict[str, Any]:
    try:
        data = yaml.safe_load(code)
    except yaml.YAMLError as exc:
        raise FigureSpecError(f"Invalid {label} YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise FigureSpecError(f"{label} spec must be a YAML mapping.")
    return data


def _allowed(mapping: Dict[str, Any], allowed: set, label: str) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise FigureSpecError(f"Unsupported {label} field(s): {', '.join(unknown)}.")


def _text(value: Any, label: str, *, max_len: int = 200) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FigureSpecError(f"{label} must be a non-empty string.")
    if len(value) > max_len:
        raise FigureSpecError(f"{label} exceeds {max_len} characters.")
    return value.strip()


def _opt_text(value: Any, label: str, *, max_len: int = 200) -> Optional[str]:
    if value is None:
        return None
    return _text(value, label, max_len=max_len)


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FigureSpecError(f"{label} must be a finite number.")
    number = float(value)
    if not math.isfinite(number):
        raise FigureSpecError(f"{label} must be a finite number.")
    return number


class FigureIR(BaseModel):
    """Common metadata shared by every dialect."""

    model_config = {"extra": "forbid"}

    ir_version: str = IR_VERSION
    kind: str
    title: Optional[str] = None
    description: Optional[str] = None


class SeriesIR(BaseModel):
    model_config = {"extra": "forbid"}

    label: str = "series"
    kind: Literal["line", "scatter"] = "line"
    points: List[Tuple[float, float]]

    @field_validator("points")
    @classmethod
    def _points_ok(cls, value: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
        if not 2 <= len(value) <= MAX_POINTS:
            raise ValueError(f"series points must be 2..{MAX_POINTS}")
        for x, y in value:
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError("series points must be finite")
        return value


class PlotIR(FigureIR):
    """Scientific plotting (lilaq and future plotting renderers)."""

    kind: Literal["plot"] = "plot"
    x_label: str = "x"
    y_label: str = "y"
    width_pt: float = Field(default=300.0, ge=120.0, le=720.0)
    height_pt: float = Field(default=210.0, ge=100.0, le=480.0)
    series: List[SeriesIR] = Field(min_length=1, max_length=MAX_SERIES)


class DiagramNodeIR(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    label: str

    @field_validator("id")
    @classmethod
    def _id_ok(cls, value: str) -> str:
        if not _ID_RE.match(value):
            raise ValueError("node id must match [A-Za-z][A-Za-z0-9_-]{0,63}")
        return value

    @field_validator("label")
    @classmethod
    def _label_ok(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > 80:
            raise ValueError("node label must be 1..80 characters")
        return value.strip()


class DiagramEdgeIR(BaseModel):
    model_config = {"extra": "forbid"}

    source: str
    target: str
    label: str = ""

    @field_validator("label")
    @classmethod
    def _label_ok(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("edge label must be a string")
        return value.strip()[:80]


class DiagramIR(FigureIR):
    """Directed diagrams (DAGs / commutative / flow)."""

    kind: Literal["diagram"] = "diagram"
    direction: Literal["LR", "TB"] = "LR"
    nodes: List[DiagramNodeIR] = Field(min_length=1, max_length=MAX_NODES)
    edges: List[DiagramEdgeIR] = Field(default_factory=list, max_length=MAX_EDGES)

    @model_validator(mode="after")
    def _graph_ok(self) -> "DiagramIR":
        ids = [node.id for node in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate node id")
        known = set(ids)
        for edge in self.edges:
            if edge.source not in known or edge.target not in known:
                raise ValueError(f"edge {edge.source}->{edge.target} references an unknown node")
        return self


class CircuitElementIR(BaseModel):
    model_config = {"extra": "forbid"}

    ref: str
    type: Literal[
        "resistor", "capacitor", "inductor", "diode", "led", "source", "battery",
        "ground", "dot", "switch", "opamp", "fuse", "lamp", "line",
    ]
    label: str = ""
    at: Tuple[int, int] = (0, 0)
    rotation: Literal[0, 90, 180, 270] = 0

    @field_validator("ref")
    @classmethod
    def _ref_ok(cls, value: str) -> str:
        if not _REF_RE.match(value):
            raise ValueError("element ref must match [A-Za-z][A-Za-z0-9_]{0,23}")
        return value

    @field_validator("at")
    @classmethod
    def _at_ok(cls, value: Tuple[int, int]) -> Tuple[int, int]:
        x, y = value
        if not (-40 <= int(x) <= 40 and -40 <= int(y) <= 40):
            raise ValueError("element grid position out of range (-40..40)")
        return (int(x), int(y))


class CircuitNetIR(BaseModel):
    model_config = {"extra": "forbid"}

    name: str = ""
    members: List[str] = Field(min_length=2, max_length=8)

    @field_validator("members")
    @classmethod
    def _members_ok(cls, value: List[str]) -> List[str]:
        for member in value:
            if not _REF_RE.match(member):
                raise ValueError("net member must be an element ref")
        return value


class CircuitIR(FigureIR):
    """Electrical schematics (schemdraw adapter)."""

    kind: Literal["circuit"] = "circuit"
    elements: List[CircuitElementIR] = Field(min_length=1, max_length=MAX_ELEMENTS)
    nets: List[CircuitNetIR] = Field(default_factory=list, max_length=MAX_ELEMENTS)

    @model_validator(mode="after")
    def _circuit_ok(self) -> "CircuitIR":
        refs = [element.ref for element in self.elements]
        if len(set(refs)) != len(refs):
            raise ValueError("duplicate element ref")
        known = set(refs)
        for net in self.nets:
            for member in net.members:
                if member not in known:
                    raise ValueError(f"net member {member!r} references an unknown element")
        return self


class ChemistryIR(FigureIR):
    """2D molecular depiction (rdkit adapter)."""

    kind: Literal["chemistry"] = "chemistry"
    smiles: Optional[str] = None
    sdf: Optional[str] = None
    width_pt: float = Field(default=260.0, ge=120.0, le=640.0)
    height_pt: float = Field(default=200.0, ge=100.0, le=480.0)

    @model_validator(mode="after")
    def _one_input(self) -> "ChemistryIR":
        if (self.smiles is None) == (self.sdf is None):
            raise ValueError("exactly one of smiles / sdf is required")
        if self.smiles is not None and not _SMILES_RE.match(self.smiles):
            raise ValueError("smiles contains unsupported characters")
        return self


class VennSetIR(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    label: str
    size: float = Field(gt=0.0, le=1e6)

    @field_validator("id")
    @classmethod
    def _id_ok(cls, value: str) -> str:
        if not re.fullmatch(r"[A-C]", value):
            raise ValueError("venn set id must be a single letter A..C")
        return value


class VennIR(FigureIR):
    """Set-overlap diagrams (2–3 sets)."""

    kind: Literal["venn"] = "venn"
    sets: List[VennSetIR] = Field(min_length=2, max_length=MAX_SETS)
    intersections: Dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _venn_ok(self) -> "VennIR":
        ids = [s.id for s in self.sets]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate venn set id")
        for key, value in self.intersections.items():
            if not re.fullmatch(r"[A-C]{2,3}", key) or len(set(key)) != len(key):
                raise ValueError(f"intersection key {key!r} must be 2..3 distinct set ids")
            if set(key) - set(ids):
                raise ValueError(f"intersection key {key!r} references an unknown set")
            if not math.isfinite(float(value)) or float(value) < 0:
                raise ValueError("intersection values must be finite and >= 0")
        return self


class SyllogismIR(FigureIR):
    """Premise-only syllogism figure (no verdict/answer key, MOP mission)."""

    kind: Literal["syllogism"] = "syllogism"
    premises: List[str] = Field(min_length=2, max_length=3)
    terms: List[str] = Field(min_length=2, max_length=3)

    @field_validator("premises")
    @classmethod
    def _premises_ok(cls, value: List[str]) -> List[str]:
        pattern = re.compile(
            r"^(All|No|Some|Some\s+\w+)\s+(\S+)\s+(are|are not|is not|is)\s+(\S+)\.?$",
            re.IGNORECASE,
        )
        cleaned = []
        for premise in value:
            text = premise.strip()
            if not pattern.match(text):
                raise ValueError(
                    "premise must use a syllogistic form (All/No/Some <term> are [not] <term>.)"
                )
            if re.match(r"^no\s.*\s(are|is)\s+not\s", text, re.IGNORECASE):
                raise ValueError("double negative ('No ... are not ...'): write it as 'All ... are ...'")
            cleaned.append(text)
        return cleaned


class PatternMatrixIR(FigureIR):
    """Verbal/non-verbal pattern matrix (assessment content)."""

    kind: Literal["pattern-matrix"] = "pattern-matrix"
    rows: List[str] = Field(min_length=1, max_length=8)
    columns: List[str] = Field(min_length=1, max_length=8)
    cells: List[List[str]]

    @model_validator(mode="after")
    def _matrix_ok(self) -> "PatternMatrixIR":
        if len(self.cells) != len(self.rows):
            raise ValueError("cells row count must match rows")
        for row in self.cells:
            if len(row) != len(self.columns):
                raise ValueError("each cells row must match the column count")
            for mark in row:
                if mark not in MATRIX_MARKS:
                    raise ValueError(f"unsupported cell mark {mark!r}")
        return self


# ---------------------------------------------------------------------------
# Computational-backend IR (arena admission 2026-12-19): geometry.v1 (Shapely)
# and layout.v1 / optimization.v1 (OR-Tools).  Backends consume ONLY validated
# IR; raw fences are never interpreted by a backend.
# ---------------------------------------------------------------------------

_WKT_TYPE_RE = re.compile(
    r"^(POINT|LINESTRING|POLYGON|MULTIPOINT|MULTILINESTRING|MULTIPOLYGON|GEOMETRYCOLLECTION)\s*(Z|M|ZM)?\s*\(",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _mapping(item: Any, label: str) -> Dict[str, Any]:
    if not isinstance(item, dict):
        raise FigureSpecError(f"{label} must be a mapping.")
    return item


def validate_wkt(wkt: str, label: str) -> str:
    """Reject unbounded/invalid WKT before any Shapely call (mission rule).

    Structural validation only — deliberately implemented without importing
    shapely (never in the document-compiler process).
    """
    text = (wkt or "").strip()
    if not text:
        raise FigureSpecError(f"{label}: WKT must be a non-empty string")
    if len(text) > 2000:
        raise FigureSpecError(f"{label}: WKT exceeds 2000 characters")
    if re.search(r"\b(INFINITY|-INFINITY|NAN|EMPTY)\b", text, re.IGNORECASE):
        raise FigureSpecError(f"{label}: unbounded/EMPTY WKT geometries are rejected")
    match = _WKT_TYPE_RE.match(text)
    if not match:
        raise FigureSpecError(f"{label}: not a recognized WKT geometry type")
    if text.count("(") != text.count(")") or text.count("(") == 0:
        raise FigureSpecError(f"{label}: unbalanced WKT parentheses")
    inner = text[text.index("("):]
    if re.search(r"[A-Za-z]", inner):
        raise FigureSpecError(f"{label}: non-numeric token inside WKT coordinates")
    for token in _NUMBER_RE.findall(text):
        try:
            value = float(token)
        except ValueError as exc:  # pragma: no cover - regex-governed
            raise FigureSpecError(f"{label}: non-numeric WKT coordinate {token!r}") from exc
        if not math.isfinite(value):
            raise FigureSpecError(f"{label}: non-finite WKT coordinate {token!r}")
    return text


class GeometryPrimitiveIR(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    kind: Literal["point", "line", "polygon", "collection"]
    wkt: str
    label: Optional[str] = None


class GeometryOperationIR(BaseModel):
    model_config = {"extra": "forbid"}

    op: Literal["buffer", "union", "intersection", "difference", "simplify"]
    inputs: List[str]
    as_id: Optional[str] = None
    distance: Optional[float] = None
    tolerance: Optional[float] = None


class GeometryIR(FigureIR):
    """geometry.v1 — primitives + operations over a Cartesian coordinate system."""

    ir_version: str = "geometry.v1"
    kind: Literal["geometry"] = "geometry"
    coordinate_system: Literal["cartesian"] = "cartesian"
    units: str
    primitives: List[GeometryPrimitiveIR]
    operations: List[GeometryOperationIR] = Field(default_factory=list)


class LayoutNodeIR(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    label: str
    width: float = 1.0
    height: float = 1.0
    fixed: Optional[Tuple[float, float]] = None


class LayoutEdgeIR(BaseModel):
    model_config = {"extra": "forbid"}

    source: str
    target: str
    weight: float = 1.0
    style: Optional[str] = None


class LayoutConstraintIR(BaseModel):
    model_config = {"extra": "forbid"}

    type: Literal["rank", "alignment", "non-overlap", "fixed-position"]
    members: List[str] = Field(default_factory=list)
    axis: Optional[Literal["x", "y"]] = None
    rank: Optional[int] = None
    position: Optional[Tuple[float, float]] = None


class LayoutSolverIR(BaseModel):
    model_config = {"extra": "forbid"}

    name: Literal["cpsat", "lp"] = "cpsat"
    seed: int = 0
    time_limit_s: float = Field(default=5.0, gt=0, le=60)
    workers: int = Field(default=1, ge=1, le=8)


class LayoutIR(FigureIR):
    """layout.v1 / optimization.v1 — nodes, edges, constraints, pinned solver."""

    ir_version: str = "layout.v1"
    kind: Literal["layout"] = "layout"
    nodes: List[LayoutNodeIR]
    edges: List[LayoutEdgeIR] = Field(default_factory=list)
    constraints: List[LayoutConstraintIR] = Field(default_factory=list)
    solver: LayoutSolverIR = Field(default_factory=LayoutSolverIR)


def parse_layout_fence(code: str) -> LayoutIR:
    return parse_layout("layout", code)


def parse_optimization_fence(code: str) -> LayoutIR:
    return parse_layout("optimization", code)


def parse_geometry(code: str) -> GeometryIR:
    data = _yaml_mapping(code, "Geometry figure")
    _allowed(data, {"title", "description", "coordinate_system", "units", "primitives", "operations"}, "Geometry figure")
    if data.get("coordinate_system", "cartesian") != "cartesian":
        raise FigureSpecError("Geometry figures support coordinate_system: cartesian only.")
    units = _text(data.get("units", "unitless"), "Geometry units", max_len=32)
    raw_primitives = data.get("primitives")
    if not isinstance(raw_primitives, list) or not raw_primitives:
        raise FigureSpecError("Geometry figure requires a non-empty primitives list.")
    if len(raw_primitives) > 64:
        raise FigureSpecError("Geometry figures support at most 64 primitives.")
    primitives: List[GeometryPrimitiveIR] = []
    seen: set = set()
    for item in raw_primitives:
        entry = _mapping(item, "Geometry primitive")
        _allowed(entry, {"id", "kind", "wkt", "label"}, "Geometry primitive")
        prim_id = _text(entry.get("id"), "Geometry primitive id", max_len=64)
        if prim_id in seen:
            raise FigureSpecError(f"Duplicate geometry primitive id {prim_id!r}.")
        seen.add(prim_id)
        kind = _text(entry.get("kind"), "Geometry primitive kind", max_len=16)
        if kind not in ("point", "line", "polygon", "collection"):
            raise FigureSpecError(f"Unsupported geometry primitive kind {kind!r}.")
        wkt = validate_wkt(entry.get("wkt"), f"Geometry primitive {prim_id!r}")
        primitives.append(GeometryPrimitiveIR(id=prim_id, kind=kind, wkt=wkt, label=_opt_text(entry.get("label"), "Geometry label")))
    operations: List[GeometryOperationIR] = []
    for item in data.get("operations", []) or []:
        entry = _mapping(item, "Geometry operation")
        _allowed(entry, {"op", "inputs", "as", "distance", "tolerance"}, "Geometry operation")
        op = _text(entry.get("op"), "Geometry operation", max_len=16)
        if op not in ("buffer", "union", "intersection", "difference", "simplify"):
            raise FigureSpecError(f"Unsupported geometry operation {op!r}.")
        inputs = entry.get("inputs")
        if not isinstance(inputs, list) or not inputs or not all(isinstance(i, str) for i in inputs):
            raise FigureSpecError(f"Geometry operation {op!r} requires a non-empty inputs list of primitive ids.")
        for ref in inputs:
            if ref not in seen:
                raise FigureSpecError(f"Geometry operation {op!r} references unknown id {ref!r}.")
        if op == "buffer" and entry.get("distance") is None:
            raise FigureSpecError("Geometry buffer requires a distance.")
        if op == "simplify" and entry.get("tolerance") is None:
            raise FigureSpecError("Geometry simplify requires a tolerance.")
        for key in ("distance", "tolerance"):
            if entry.get(key) is not None:
                value = _finite(entry.get(key), f"Geometry {key}")
                if value < 0:
                    raise FigureSpecError(f"Geometry {key} must be >= 0.")
        if op in ("union", "intersection", "difference") and len(inputs) < 2:
            raise FigureSpecError(f"Geometry operation {op!r} requires at least two inputs.")
        as_id = _opt_text(entry.get("as"), "Geometry operation as", max_len=64)
        operations.append(
            GeometryOperationIR(
                op=op,
                inputs=list(inputs),
                as_id=as_id,
                distance=_finite(entry.get("distance"), "Geometry distance") if entry.get("distance") is not None else None,
                tolerance=_finite(entry.get("tolerance"), "Geometry tolerance") if entry.get("tolerance") is not None else None,
            )
        )
        if as_id is not None:
            if as_id in seen:
                raise FigureSpecError(f"Duplicate geometry id {as_id!r} in operation result.")
            seen.add(as_id)
    return GeometryIR(
        title=_opt_text(data.get("title"), "Geometry title"),
        description=_opt_text(data.get("description"), "Geometry description"),
        units=units,
        primitives=primitives,
        operations=operations,
    )


def parse_layout(language: str, code: str) -> LayoutIR:
    version = "optimization.v1" if language == "optimization" else "layout.v1"
    data = _yaml_mapping(code, "Layout figure")
    _allowed(data, {"title", "description", "nodes", "edges", "constraints", "solver"}, "Layout figure")
    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise FigureSpecError("Layout figure requires a non-empty nodes list.")
    if len(raw_nodes) > 200:
        raise FigureSpecError("Layout figures support at most 200 nodes.")
    nodes: List[LayoutNodeIR] = []
    seen: set = set()
    for item in raw_nodes:
        entry = _mapping(item, "Layout node")
        _allowed(entry, {"id", "label", "width", "height", "fixed"}, "Layout node")
        node_id = _text(entry.get("id"), "Layout node id", max_len=64)
        if node_id in seen:
            raise FigureSpecError(f"Duplicate layout node id {node_id!r}.")
        seen.add(node_id)
        fixed = entry.get("fixed")
        if fixed is not None:
            if not isinstance(fixed, (list, tuple)) or len(fixed) != 2:
                raise FigureSpecError(f"Layout node {node_id!r} fixed must be [x, y].")
            fixed = (_finite(fixed[0], "Layout fixed x"), _finite(fixed[1], "Layout fixed y"))
        nodes.append(
            LayoutNodeIR(
                id=node_id,
                label=_text(entry.get("label"), f"Layout node {node_id!r} label"),
                width=_finite(entry.get("width", 1.0), "Layout node width"),
                height=_finite(entry.get("height", 1.0), "Layout node height"),
                fixed=fixed,
            )
        )
    for node in nodes:
        if node.width <= 0 or node.height <= 0:
            raise FigureSpecError(f"Layout node {node.id!r} width/height must be > 0.")
    edges: List[LayoutEdgeIR] = []
    seen_edges: set = set()
    for item in data.get("edges", []) or []:
        entry = _mapping(item, "Layout edge")
        _allowed(entry, {"source", "target", "weight", "style"}, "Layout edge")
        source = _text(entry.get("source"), "Layout edge source", max_len=64)
        target = _text(entry.get("target"), "Layout edge target", max_len=64)
        if source not in seen or target not in seen:
            raise FigureSpecError(f"Layout edge {source!r} -> {target!r} references an unknown node.")
        if (source, target) in seen_edges:
            raise FigureSpecError(f"Duplicate layout edge {source!r} -> {target!r}.")
        seen_edges.add((source, target))
        weight = _finite(entry.get("weight", 1.0), "Layout edge weight")
        if weight <= 0:
            raise FigureSpecError("Layout edge weight must be > 0.")
        style = _opt_text(entry.get("style"), "Layout edge style", max_len=32)
        if style not in (None, "solid", "dashed", "dotted"):
            raise FigureSpecError(f"Unsupported layout edge style {style!r}.")
        edges.append(LayoutEdgeIR(source=source, target=target, weight=weight, style=style))
    constraints: List[LayoutConstraintIR] = []
    for item in data.get("constraints", []) or []:
        entry = _mapping(item, "Layout constraint")
        _allowed(entry, {"type", "members", "axis", "rank", "position"}, "Layout constraint")
        ctype = _text(entry.get("type"), "Layout constraint type", max_len=32)
        if ctype not in ("rank", "alignment", "non-overlap", "fixed-position"):
            raise FigureSpecError(f"Unknown constraint type {ctype!r}; supported: rank, alignment, non-overlap, fixed-position.")
        members = entry.get("members", [])
        if not isinstance(members, list) or not all(isinstance(m, str) for m in members):
            raise FigureSpecError("Layout constraint members must be a list of node ids.")
        for ref in members:
            if ref not in seen:
                raise FigureSpecError(f"Layout constraint references unknown node {ref!r}.")
        if ctype == "rank" and entry.get("rank") is None:
            raise FigureSpecError("Layout rank constraint requires rank.")
        if ctype == "alignment" and entry.get("axis") not in ("x", "y"):
            raise FigureSpecError("Layout alignment constraint requires axis: x|y.")
        if ctype == "fixed-position":
            pos = entry.get("position")
            if not isinstance(pos, (list, tuple)) or len(pos) != 2:
                raise FigureSpecError("Layout fixed-position constraint requires position: [x, y].")
            pos = (_finite(pos[0], "Layout position x"), _finite(pos[1], "Layout position y"))
        else:
            pos = None
        constraints.append(
            LayoutConstraintIR(
                type=ctype,
                members=list(members),
                axis=entry.get("axis"),
                rank=entry.get("rank") if entry.get("rank") is None else int(_finite(entry.get("rank"), "Layout rank")),
                position=pos,
            )
        )
    solver_data = data.get("solver", {}) or {}
    solver = LayoutSolverIR(
        name=_text(solver_data.get("name", "cpsat"), "Layout solver name", max_len=16) if isinstance(solver_data, dict) else "cpsat",
        seed=int(_finite(solver_data.get("seed", 0), "Layout solver seed")) if isinstance(solver_data, dict) else 0,
        time_limit_s=_finite(solver_data.get("time_limit_s", 5.0), "Layout solver time limit") if isinstance(solver_data, dict) else 5.0,
        workers=int(_finite(solver_data.get("workers", 1), "Layout solver workers")) if isinstance(solver_data, dict) else 1,
    )
    return LayoutIR(
        ir_version=version,
        title=_opt_text(data.get("title"), "Layout title"),
        description=_opt_text(data.get("description"), "Layout description"),
        nodes=nodes,
        edges=edges,
        constraints=constraints,
        solver=solver,
    )


AnyFigureIR = PlotIR | DiagramIR | CircuitIR | ChemistryIR | VennIR | SyllogismIR | PatternMatrixIR | GeometryIR | LayoutIR

# ---------------------------------------------------------------------------
# Fence parsers (raw fence -> validated IR).  Every parser is strict: unknown
# fields are FigureSpecError (rule 7), never silently ignored.
# ---------------------------------------------------------------------------

_FENCE_IR = {
    "lilaq": "plot",
    "fletcher-pkg": "diagram",
    "schemdraw": "circuit",
    "rdkit": "chemistry",
    "venn": "venn",
    "syllogism": "syllogism",
    "pattern-matrix": "pattern-matrix",
    "geometry": "geometry",
    "layout": "layout",
    "optimization": "layout",
}


def parse_fence(language: str, code: str) -> AnyFigureIR:
    """Parse a registry figure fence body into its semantic IR."""
    parsers = {
        "lilaq": parse_lilaq,
        "fletcher-pkg": parse_diagram,
        "schemdraw": parse_circuit,
        "rdkit": parse_chemistry,
        "venn": parse_venn,
        "syllogism": parse_syllogism,
        "pattern-matrix": parse_pattern_matrix,
        "geometry": parse_geometry,
        "layout": parse_layout_fence,
        "optimization": parse_optimization_fence,
    }
    if language not in parsers:
        raise FigureSpecError(f"Unsupported Markdown figure language {language!r}.")
    return parsers[language](code)


def parse_lilaq(code: str) -> PlotIR:
    data = _yaml_mapping(code, "lilaq")
    _allowed(
        data,
        {"title", "description", "x_label", "y_label", "width", "height", "series"},
        "lilaq",
    )
    series = data.get("series")
    if not isinstance(series, list) or not series:
        raise FigureSpecError("lilaq figure requires a non-empty series list.")
    parsed_series = []
    for index, entry in enumerate(series):
        if not isinstance(entry, dict):
            raise FigureSpecError(f"lilaq series {index} must be a mapping.")
        _allowed(entry, {"label", "kind", "points"}, f"lilaq series {index}")
        raw_points = entry.get("points")
        if not isinstance(raw_points, list) or not raw_points:
            raise FigureSpecError(f"lilaq series {index} requires points.")
        points: List[Tuple[float, float]] = []
        for point in raw_points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise FigureSpecError("lilaq points must be [x, y] pairs.")
            points.append((_finite(point[0], "x"), _finite(point[1], "y")))
        try:
            parsed_series.append(
                SeriesIR(
                    label=str(entry.get("label") or f"series {index + 1}")[:80],
                    kind=entry.get("kind", "line"),
                    points=points,
                )
            )
        except ValueError as exc:
            raise FigureSpecError(f"lilaq series {index}: {exc}") from exc
    try:
        return PlotIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            x_label=str(data.get("x_label", "x"))[:80],
            y_label=str(data.get("y_label", "y"))[:80],
            width_pt=_finite(data.get("width", 300.0), "width"),
            height_pt=_finite(data.get("height", 210.0), "height"),
            series=parsed_series,
        )
    except ValueError as exc:
        raise FigureSpecError(f"lilaq spec: {exc}") from exc


def parse_diagram(code: str) -> DiagramIR:
    data = _yaml_mapping(code, "diagram")
    _allowed(data, {"title", "description", "direction", "nodes", "edges"}, "diagram")
    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise FigureSpecError("Diagram figure requires a non-empty nodes list.")
    nodes = []
    for index, entry in enumerate(raw_nodes):
        if not isinstance(entry, dict):
            raise FigureSpecError(f"diagram node {index} must be a mapping.")
        _allowed(entry, {"id", "label"}, f"diagram node {index}")
        nodes.append({"id": entry.get("id"), "label": entry.get("label")})
    raw_edges = data.get("edges") or []
    if not isinstance(raw_edges, list):
        raise FigureSpecError("diagram edges must be a list.")
    edges = []
    for index, entry in enumerate(raw_edges):
        if isinstance(entry, (list, tuple)) and len(entry) in (2, 3):
            source, target = entry[0], entry[1]
            label = entry[2] if len(entry) == 3 else ""
        elif isinstance(entry, dict):
            _allowed(entry, {"source", "target", "label"}, f"diagram edge {index}")
            source, target, label = entry.get("source"), entry.get("target"), entry.get("label", "")
        else:
            raise FigureSpecError(f"diagram edge {index} must be [source, target] or a mapping.")
        edges.append({"source": source, "target": target, "label": label or ""})
    try:
        return DiagramIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            direction=data.get("direction", "LR"),
            nodes=nodes,
            edges=edges,
        )
    except ValueError as exc:
        raise FigureSpecError(f"diagram spec: {exc}") from exc


def _reject_control_chars(value: str, where: str) -> None:
    if any(ord(ch) < 32 and ch not in "\t" for ch in value):
        raise FigureSpecError(f"schemdraw {where} contains control characters.")


def parse_circuit(code: str) -> CircuitIR:
    data = _yaml_mapping(code, "schemdraw")
    _allowed(data, {"title", "description", "elements", "nets"}, "schemdraw")
    raw_elements = data.get("elements")
    if not isinstance(raw_elements, list) or not raw_elements:
        raise FigureSpecError("schemdraw figure requires a non-empty elements list.")
    elements = []
    for index, entry in enumerate(raw_elements):
        if not isinstance(entry, dict):
            raise FigureSpecError(f"schemdraw element {index} must be a mapping.")
        _allowed(entry, {"ref", "type", "label", "at", "rotation"}, f"schemdraw element {index}")
        for _field in ("ref", "type", "label"):
            _value = entry.get(_field)
            if isinstance(_value, str):
                _reject_control_chars(_value, f"element {index} {_field}")
        at = entry.get("at", [0, 0])
        if not isinstance(at, (list, tuple)) or len(at) != 2:
            raise FigureSpecError(f"schemdraw element {index} at must be [x, y].")
        elements.append(
            {
                "ref": entry.get("ref"),
                "type": entry.get("type"),
                "label": str(entry.get("label") or "")[:80],
                "at": (at[0], at[1]),
                "rotation": int(entry.get("rotation", 0)),
            }
        )
    raw_nets = data.get("nets") or []
    if not isinstance(raw_nets, list):
        raise FigureSpecError("schemdraw nets must be a list.")
    nets = []
    for index, entry in enumerate(raw_nets):
        if isinstance(entry, dict):
            _allowed(entry, {"name", "members"}, f"schemdraw net {index}")
            _name = entry.get("name")
            if isinstance(_name, str):
                _reject_control_chars(_name, f"net {index} name")
            nets.append(
                {"name": str(entry.get("name") or f"n{index + 1}")[:24], "members": entry.get("members")}
            )
        else:
            raise FigureSpecError(f"schemdraw net {index} must be a mapping.")
    try:
        return CircuitIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            elements=elements,
            nets=nets,
        )
    except ValueError as exc:
        raise FigureSpecError(f"schemdraw spec: {exc}") from exc


def parse_chemistry(code: str) -> ChemistryIR:
    stripped = code.strip()
    # Bare SMILES shorthand: a single non-YAML line is treated as smiles input.
    if stripped and "\n" not in stripped and ":" not in stripped.split()[0]:
        try:
            return ChemistryIR(smiles=stripped)
        except ValueError as exc:
            raise FigureSpecError(f"rdkit spec: {exc}") from exc
    data = _yaml_mapping(code, "rdkit")
    _allowed(data, {"title", "description", "smiles", "sdf", "width", "height"}, "rdkit")
    try:
        return ChemistryIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            smiles=_opt_text(data.get("smiles"), "smiles", max_len=2000),
            sdf=_opt_text(data.get("sdf"), "sdf", max_len=100_000),
            width_pt=_finite(data.get("width", 260.0), "width"),
            height_pt=_finite(data.get("height", 200.0), "height"),
        )
    except ValueError as exc:
        raise FigureSpecError(f"rdkit spec: {exc}") from exc


def parse_venn(code: str) -> VennIR:
    data = _yaml_mapping(code, "venn")
    _allowed(data, {"title", "description", "sets", "intersections"}, "venn")
    raw_sets = data.get("sets")
    if not isinstance(raw_sets, list):
        raise FigureSpecError("venn figure requires a sets list.")
    sets = []
    for index, entry in enumerate(raw_sets):
        if not isinstance(entry, dict):
            raise FigureSpecError(f"venn set {index} must be a mapping.")
        _allowed(entry, {"id", "label", "size"}, f"venn set {index}")
        sets.append(
            {
                "id": entry.get("id"),
                "label": str(entry.get("label") or entry.get("id") or "")[:60],
                "size": _finite(entry.get("size", 1.0), "size"),
            }
        )
    raw_intersections = data.get("intersections") or {}
    if not isinstance(raw_intersections, dict):
        raise FigureSpecError("venn intersections must be a mapping.")
    try:
        return VennIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            sets=sets,
            intersections={str(k): _finite(v, "intersection") for k, v in raw_intersections.items()},
        )
    except ValueError as exc:
        raise FigureSpecError(f"venn spec: {exc}") from exc


def parse_syllogism(code: str) -> SyllogismIR:
    data = _yaml_mapping(code, "syllogism")
    _allowed(data, {"title", "description", "premises", "terms"}, "syllogism")
    raw_premises = data.get("premises")
    if not isinstance(raw_premises, list):
        raise FigureSpecError("syllogism figure requires a premises list.")
    raw_terms = data.get("terms")
    if not isinstance(raw_terms, list):
        raise FigureSpecError("syllogism figure requires a terms list.")
    pattern = re.compile(
        r"^(All|No|Some)\s+(\S+)\s+(are|are not|is not|is)\s+(\S+?)\.?$",
        re.IGNORECASE,
    )
    terms = []
    for entry in raw_terms:
        terms.append(_text(entry, "term", max_len=40))
    try:
        ir = SyllogismIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            premises=[str(p) for p in raw_premises],
            terms=terms,
        )
    except ValueError as exc:
        raise FigureSpecError(f"syllogism spec: {exc}") from exc
    # Every premise must only use declared terms (validated item schema).
    declared = set(terms)
    for premise in ir.premises:
        match = pattern.match(premise.strip())
        assert match is not None  # validated above
        subject, predicate = match.group(2), match.group(4)
        if subject not in declared or predicate not in declared:
            raise FigureSpecError("syllogism premises must only reference declared terms.")
    return ir


def parse_pattern_matrix(code: str) -> PatternMatrixIR:
    data = _yaml_mapping(code, "pattern-matrix")
    _allowed(data, {"title", "description", "rows", "columns", "cells"}, "pattern-matrix")
    rows = data.get("rows")
    columns = data.get("columns")
    cells = data.get("cells")
    if not isinstance(rows, list) or not isinstance(columns, list) or not isinstance(cells, list):
        raise FigureSpecError("pattern-matrix requires rows, columns, and cells lists.")
    try:
        return PatternMatrixIR(
            title=_opt_text(data.get("title"), "title"),
            description=_opt_text(data.get("description"), "description", max_len=400),
            rows=[_text(r, "row label", max_len=40) for r in rows],
            columns=[_text(c, "column label", max_len=40) for c in columns],
            cells=[[str(mark) for mark in row] for row in cells],
        )
    except ValueError as exc:
        raise FigureSpecError(f"pattern-matrix spec: {exc}") from exc


# ---------------------------------------------------------------------------
# Semantic fallbacks (mission Phase 3: preserve scientific meaning).
# ---------------------------------------------------------------------------

def semantic_summary(ir: AnyFigureIR) -> str:
    """Plain-text semantics for diagnostics; never author source."""
    if isinstance(ir, PlotIR):
        parts = [f"{ir.x_label} / {ir.y_label}"]
        for series in ir.series:
            first, last = series.points[0], series.points[-1]
            parts.append(f"{series.label}: {len(series.points)} points from {first} to {last}")
        return "; ".join(parts)
    if isinstance(ir, DiagramIR):
        parts = ["Nodes: " + ", ".join(node.label for node in ir.nodes)]
        if ir.edges:
            label_of = {node.id: node.label for node in ir.nodes}
            parts.append(
                "Connections: "
                + "; ".join(
                    f"{label_of[e.source]} → {label_of[e.target]}" + (f" ({e.label})" if e.label else "")
                    for e in ir.edges
                )
            )
        return ". ".join(parts)
    if isinstance(ir, CircuitIR):
        parts = ["Components: " + ", ".join(f"{e.ref} ({e.type})" for e in ir.elements)]
        if ir.nets:
            parts.append(
                "Nets: " + "; ".join(f"{net.name or 'net'}: {', '.join(net.members)}" for net in ir.nets)
            )
        return ". ".join(parts)
    if isinstance(ir, ChemistryIR):
        return f"Molecule: {ir.smiles or 'SDF structure'}"
    if isinstance(ir, VennIR):
        sets = ", ".join(f"{s.id}={s.label} ({s.size:g})" for s in ir.sets)
        return f"Set diagram: {sets}; overlaps {ir.intersections or 'none declared'}"
    if isinstance(ir, SyllogismIR):
        return "Premises: " + " ".join(ir.premises) + f" Terms: {', '.join(ir.terms)}"
    if isinstance(ir, PatternMatrixIR):
        return f"Pattern matrix: {len(ir.rows)}×{len(ir.columns)}"
    if isinstance(ir, GeometryIR):
        base = f"Geometry figure with {len(ir.primitives)} primitives and {len(ir.operations)} operations."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, LayoutIR):
        base = (
            f"Layout of {len(ir.nodes)} nodes and {len(ir.edges)} edges "
            f"({len(ir.constraints)} constraints, solver {ir.solver.name})."
        )
        return (ir.description + ". " if ir.description else "") + base
    return ""


def expected_labels(ir: AnyFigureIR) -> List[str]:
    """Exact labels the source-aware critic must find in the rendered PDF."""
    labels: List[str] = []
    if isinstance(ir, PlotIR):
        labels.extend(item for item in (ir.title, ir.x_label, ir.y_label) if item)
        labels.extend(series.label for series in ir.series)
    elif isinstance(ir, DiagramIR):
        labels.extend(node.label for node in ir.nodes)
        labels.extend(edge.label for edge in ir.edges if edge.label)
    elif isinstance(ir, CircuitIR):
        labels.extend(element.ref for element in ir.elements)
        labels.extend(element.label for element in ir.elements if element.label)
    elif isinstance(ir, ChemistryIR):
        labels.append(ir.smiles or "SDF")
    elif isinstance(ir, VennIR):
        labels.extend(s.label for s in ir.sets)
    elif isinstance(ir, SyllogismIR):
        labels.extend(ir.premises)
    elif isinstance(ir, GeometryIR):
        labels.extend(p.label or p.id for p in ir.primitives)
    elif isinstance(ir, LayoutIR):
        labels.extend(node.label for node in ir.nodes)
    return [label for label in labels if label]


def fallback_blocks(ir: AnyFigureIR, figure_id: str, lang: str, caption: Optional[str]) -> List[DocumentBlock]:
    """Structured semantic representation used when a valid IR cannot be drawn."""
    blocks: List[DocumentBlock] = []
    if caption:
        blocks.append(ParagraphNode(id=f"{figure_id}_caption", lang=lang, spans=[TextSpan(text=caption, bold=True)]))
    if isinstance(ir, PlotIR):
        headers = [
            TableCell(spans=[TextSpan(text="Series")], is_header=True),
            TableCell(spans=[TextSpan(text="x")], is_header=True),
            TableCell(spans=[TextSpan(text="y")], is_header=True),
        ]
        rows = [
            [TableCell(spans=[TextSpan(text=series.label)]), TableCell(spans=[TextSpan(text=str(x))]), TableCell(spans=[TextSpan(text=str(y))])]
            for series in ir.series
            for x, y in series.points[:50]
        ]
        blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[1.0, 1.0, 1.0]))
    elif isinstance(ir, DiagramIR):
        label_of = {node.id: node.label for node in ir.nodes}
        items = (
            [
                [TextSpan(text=f"{label_of[e.source]} → {label_of[e.target]}" + (f" ({e.label})" if e.label else ""))]
                for e in ir.edges
            ]
            or [[TextSpan(text=node.label)] for node in ir.nodes]
        )
        blocks.append(ListNode(id=f"{figure_id}_fallback", lang=lang, items=items))
    elif isinstance(ir, CircuitIR):
        headers = [
            TableCell(spans=[TextSpan(text="Ref")], is_header=True),
            TableCell(spans=[TextSpan(text="Type")], is_header=True),
            TableCell(spans=[TextSpan(text="Label")], is_header=True),
            TableCell(spans=[TextSpan(text="Net")], is_header=True),
        ]
        net_of: Dict[str, str] = {}
        for net in ir.nets:
            for member in net.members:
                net_of[member] = net.name or "net"
        rows = [
            [
                TableCell(spans=[TextSpan(text=element.ref)]),
                TableCell(spans=[TextSpan(text=element.type)]),
                TableCell(spans=[TextSpan(text=element.label or "")]),
                TableCell(spans=[TextSpan(text=net_of.get(element.ref, ""))]),
            ]
            for element in ir.elements
        ]
        blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[0.8, 1.0, 1.4, 1.0]))
    elif isinstance(ir, ChemistryIR):
        items = [[TextSpan(text=f"SMILES: {ir.smiles}")]] if ir.smiles else [[TextSpan(text="SDF structure (see source)")]]
        for symbol, count in sorted(_smiles_atom_table(ir.smiles or "").items()):
            items.append([TextSpan(text=f"{symbol}: {count}")])
        blocks.append(ListNode(id=f"{figure_id}_fallback", lang=lang, items=items))
    elif isinstance(ir, VennIR):
        items = [[TextSpan(text=f"{s.id}: {s.label} (size {s.size:g})")] for s in ir.sets]
        for key, value in sorted(ir.intersections.items()):
            items.append([TextSpan(text=f"overlap {key}: {value:g}")])
        blocks.append(ListNode(id=f"{figure_id}_fallback", lang=lang, items=items))
    elif isinstance(ir, SyllogismIR):
        items = [[TextSpan(text=premise)] for premise in ir.premises]
        blocks.append(ListNode(id=f"{figure_id}_fallback", lang=lang, items=items))
    elif isinstance(ir, GeometryIR):
        items = [[TextSpan(text=f"WKT {p.id} ({p.kind}): {p.wkt}")] for p in ir.primitives]
        for op in ir.operations:
            result = op.as_id or f"{op.op} result"
            items.append([TextSpan(text=f"operation {op.op}({', '.join(op.inputs)}) -> {result}")])
        blocks.append(ListNode(id=f"{figure_id}_wkt", lang=lang, items=items))
        headers = [
            TableCell(spans=[TextSpan(text="id")], is_header=True),
            TableCell(spans=[TextSpan(text="kind")], is_header=True),
            TableCell(spans=[TextSpan(text="WKT")], is_header=True),
        ]
        rows = [
            [TableCell(spans=[TextSpan(text=p.id)]), TableCell(spans=[TextSpan(text=p.kind)]), TableCell(spans=[TextSpan(text=p.wkt)])]
            for p in ir.primitives
        ]
        blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[0.8, 0.8, 2.2]))
    elif isinstance(ir, LayoutIR):
        summary = (
            f"Problem summary: place {len(ir.nodes)} nodes with {len(ir.edges)} edges "
            f"under {len(ir.constraints)} constraints (solver {ir.solver.name}, "
            f"seed {ir.solver.seed}, workers {ir.solver.workers}, time limit {ir.solver.time_limit_s}s)."
        )
        blocks.append(ParagraphNode(id=f"{figure_id}_summary", lang=lang, spans=[TextSpan(text=summary)]))
        headers = [
            TableCell(spans=[TextSpan(text="node")], is_header=True),
            TableCell(spans=[TextSpan(text="label")], is_header=True),
            TableCell(spans=[TextSpan(text="x")], is_header=True),
            TableCell(spans=[TextSpan(text="y")], is_header=True),
        ]
        rows = []
        for node in ir.nodes:
            x, y = (node.fixed if node.fixed is not None else ("", ""))
            rows.append([
                TableCell(spans=[TextSpan(text=node.id)]),
                TableCell(spans=[TextSpan(text=node.label)]),
                TableCell(spans=[TextSpan(text=str(x))]),
                TableCell(spans=[TextSpan(text=str(y))]),
            ])
        blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[0.9, 1.5, 0.8, 0.8]))
    elif isinstance(ir, PatternMatrixIR):
        headers = [TableCell(spans=[TextSpan(text="")], is_header=True)] + [
            TableCell(spans=[TextSpan(text=column)], is_header=True) for column in ir.columns
        ]
        rows = []
        for row_label, cells in zip(ir.rows, ir.cells):
            rows.append(
                [TableCell(spans=[TextSpan(text=row_label)])]
                + [TableCell(spans=[TextSpan(text=mark or "·")]) for mark in cells]
            )
        blocks.append(TableNode(id=f"{figure_id}_fallback", lang=lang, headers=headers, rows=rows, column_widths=[1.0] * (len(ir.columns) + 1)))
    return blocks


_SMILES_ATOM_RE = re.compile(r"Cl|Br|Si|Na|Li|Ca|Fe|Zn|Cu|Mg|Al|Se|Na|\[.*?\]|[#%@+\-0-9()=/\\]|.")


def _smiles_atom_table(smiles: str) -> Dict[str, int]:
    """Approximate atom counts from a SMILES string (fallback only).

    This is a lexical approximation used exclusively in degraded output; the
    rendered figure itself is always produced by RDKit.  Counts cover organic
    subset atoms and bracket atoms.
    """
    counts: Dict[str, int] = {}
    i = 0
    while i < len(smiles):
        char = smiles[i]
        if char == "[":
            end = smiles.find("]", i)
            if end == -1:
                break
            inner = smiles[i + 1 : end]
            match = re.match(r"([A-Z][a-z]?)", inner)
            if match:
                counts[match.group(1)] = counts.get(match.group(1), 0) + 1
            i = end + 1
            continue
        if char in "BCNOPSFIK":
            if smiles[i : i + 2] in ("Cl", "Br"):
                counts[smiles[i : i + 2]] = counts.get(smiles[i : i + 2], 0) + 1
                i += 2
                continue
            counts[char] = counts.get(char, 0) + 1
        elif char == "c":
            counts["C"] = counts.get("C", 0) + 1
        elif char == "n":
            counts["N"] = counts.get("N", 0) + 1
        elif char == "o":
            counts["O"] = counts.get("O", 0) + 1
        elif char == "s":
            counts["S"] = counts.get("S", 0) + 1
        elif char == "p":
            counts["P"] = counts.get("P", 0) + 1
        i += 1
    return counts
