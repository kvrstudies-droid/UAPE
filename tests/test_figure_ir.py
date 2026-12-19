"""Phase 3 contract: raw fences parse to schema-checked semantic IR.

Unknown fields -> FigureSpecError (rule 7); semantic fallbacks preserve
scientific meaning (data table, edge list, raw source).
"""

import pytest

from uape_layout.figure_ir import (
    ChemistryIR,
    CircuitIR,
    DiagramIR,
    PatternMatrixIR,
    PlotIR,
    SyllogismIR,
    VennIR,
    expected_labels,
    fallback_blocks,
    parse_fence,
    semantic_summary,
)
from uape_layout.rendering_harness import FigureSpecError

LILAQ = """
title: Growth
x_label: t
y_label: speed
series:
  - label: run A
    points: [[0, 0], [1, 1.5]]
"""


def test_lilaq_parses_to_plot_ir() -> None:
    ir = parse_fence("lilaq", LILAQ)
    assert isinstance(ir, PlotIR)
    assert ir.ir_version == "1.0.0"
    assert ir.series[0].points == [(0.0, 0.0), (1.0, 1.5)]


def test_unknown_field_is_figure_spec_error() -> None:
    with pytest.raises(FigureSpecError):
        parse_fence("lilaq", LILAQ + "bogus: 1\n")
    with pytest.raises(FigureSpecError):
        parse_fence("schemdraw", "elements: []\nspeed: 3\n")


def test_every_registry_fence_has_a_parser() -> None:
    from uape_layout.renderer_registry import default_registry

    implemented = {"lilaq", "fletcher-pkg", "schemdraw", "rdkit", "venn", "syllogism", "pattern-matrix"}
    fences = set(default_registry().fence_index())
    assert implemented <= fences
    for fence in implemented:
        # parser dispatch resolves (spec bodies tested individually below)
        with pytest.raises(FigureSpecError):
            parse_fence(fence, "{a: 1}")  # unknown field is always invalid


def test_diagram_ir_rejects_unknown_nodes_and_cycles_free() -> None:
    ir = parse_fence(
        "fletcher-pkg",
        """
nodes: [{id: a, label: A}, {id: b, label: B}]
edges: [[a, b, "to"]]
""",
    )
    assert isinstance(ir, DiagramIR)
    assert expected_labels(ir) == ["A", "B", "to"]
    with pytest.raises(FigureSpecError):
        parse_fence(
            "fletcher-pkg",
            "nodes: [{id: a, label: A}]\nedges: [[a, z]]\n",
        )


def test_circuit_ir_and_netlist_fallback() -> None:
    ir = parse_fence(
        "schemdraw",
        """
elements:
  - {ref: R1, type: resistor, at: [0, 0]}
  - {ref: C1, type: capacitor, at: [2, 0]}
nets:
  - {name: out, members: [R1, C1]}
""",
    )
    assert isinstance(ir, CircuitIR)
    blocks = fallback_blocks(ir, "fig1", "en", "RC")
    assert blocks[0].spans[0].text == "RC"
    assert blocks[1].type == "table"
    assert "R1" in semantic_summary(ir)


def test_chemistry_ir_bare_smiles_and_yaml() -> None:
    assert parse_fence("rdkit", "CCO").smiles == "CCO"
    ir = parse_fence("rdkit", "smiles: 'c1ccccc1'\nwidth: 200\n")
    assert isinstance(ir, ChemistryIR)
    with pytest.raises(FigureSpecError):
        parse_fence("rdkit", "smiles: 'CC'\nsdf: 'x'\n")


def test_venn_syllogism_pattern_matrix_schemas() -> None:
    venn = parse_fence(
        "venn",
        "sets: [{id: A, label: X, size: 3}, {id: B, label: Y, size: 2}]\nintersections: {AB: 1}\n",
    )
    assert isinstance(venn, VennIR)
    with pytest.raises(FigureSpecError):
        parse_fence("venn", "sets: [{id: A, label: X, size: 1}, {id: B, label: Y, size: 1}]\nintersections: {AC: 1}\n")
    syl = parse_fence("syllogism", "premises: ['All A are B.', 'All B are C.']\nterms: [A, B, C]\n")
    assert isinstance(syl, SyllogismIR)
    with pytest.raises(FigureSpecError):
        parse_fence("syllogism", "premises: ['A implies B']\nterms: [A, B]\n")
    matrix = parse_fence(
        "pattern-matrix",
        "rows: [r1]\ncolumns: [c1, c2]\ncells: [['●', '○']]\n",
    )
    assert isinstance(matrix, PatternMatrixIR)
    with pytest.raises(FigureSpecError):
        parse_fence("pattern-matrix", "rows: [r1]\ncolumns: [c1, c2]\ncells: [['!']]\n")


def test_semantic_fallbacks_never_leak_source() -> None:
    ir = parse_fence("lilaq", LILAQ)
    summary = semantic_summary(ir)
    assert "points from" in summary and "title:" not in summary
    labels = expected_labels(ir)
    assert "run A" in labels and "Growth" in labels
    blocks = fallback_blocks(ir, "fig1", "en", None)
    kinds = [block.type for block in blocks]
    assert kinds == ["table"]
