"""Phase 3 Increment 2 positive & negative controls for design_engine_tokens."""

import ast
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


design_engine = _load_module("uape_layout.design_engine", "src/uape_layout/design_engine.py")
tokens_mod = _load_module("uape_layout.design_engine_tokens", "src/uape_layout/design_engine_tokens.py")
schema = _load_module("uape_layout_schema_inc2", "src/uape_layout/schema.py")


def test_design_engine_tokens_is_stdlib_only():
    src = (ROOT / "src/uape_layout/design_engine_tokens.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    allowed = set(sys.stdlib_module_names) | {"__future__", "uape_layout"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, f"non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            assert mod in allowed, f"non-stdlib import: {node.module}"


def test_positive_title_heading_subheading_table_tokens():
    title_ch = schema.TitleNode(id="t1", spans=[schema.TextSpan(text="Ch 1")], content_type="chapter")
    title_sec = schema.TitleNode(id="t2", spans=[schema.TextSpan(text="Sec 1")], content_type="section")
    tok_ch = tokens_mod.resolve_block_tokens(title_ch)
    tok_sec = tokens_mod.resolve_block_tokens(title_sec)
    assert tok_ch.role == "title"
    assert tok_ch.font_size_pt > tok_sec.font_size_pt

    prev_size = tok_ch.font_size_pt
    for lvl in range(1, 7):
        hdg = schema.HeadingNode(id=f"h{lvl}", level=lvl, spans=[schema.TextSpan(text=f"H{lvl}")])
        tok = tokens_mod.resolve_block_tokens(hdg)
        expected_role = "heading" if lvl == 1 else "subheading"
        assert tok.role == expected_role
        assert tok.sub_role == f"heading-{lvl}"
        assert tok.font_size_pt <= prev_size
        assert (tok.font_size_pt * 4) % 1 == 0
        prev_size = tok.font_size_pt

    tbl = schema.TableNode(
        id="tbl1",
        headers=[schema.TableCell(spans=[schema.TextSpan(text="A")], is_header=True)],
        rows=[[schema.TableCell(spans=[schema.TextSpan(text="1")])]],
        column_widths=[1.0],
    )
    tok_tbl = tokens_mod.resolve_block_tokens(tbl)
    assert tok_tbl.role == "table"
    assert tok_tbl.colour_role == "line"


def test_positive_mcq_part_tokens():
    mcq = schema.McqNode(
        id="q1",
        kind="single",
        question_number="Q1",
        stem=[schema.TextSpan(text="Resistance?")],
        options=[
            schema.McqOption(label="A", content=[schema.TextSpan(text="3")]),
            schema.McqOption(label="B", content=[schema.TextSpan(text="6")]),
        ],
        answers=["B"],
        explanation=[[schema.TextSpan(text="Ohm's law.")]],
    )
    tok_mcq = tokens_mod.resolve_block_tokens(mcq)
    assert tok_mcq.role == "mcq"
    assert tok_mcq.keep_together is True

    parts = tokens_mod.resolve_mcq_part_tokens(mcq)
    assert set(parts.keys()) == {
        "mcq-stem",
        "mcq-option-a",
        "mcq-option-b",
        "mcq-answer",
        "mcq-explanation",
    }
    assert parts["mcq-answer"].colour_role == "accent"
    assert parts["mcq-answer"].weight == "bold"
    assert parts["mcq-option-a"].role == "mcq-option"
    assert parts["mcq-option-a"].sub_role == "mcq-option-a"


def test_negative_unknown_block_fails_closed_at_resolver_boundary():
    unknown = SimpleNamespace(id="u1", type="unknown_widget")
    with pytest.raises(design_engine.AdeError) as exc:
        tokens_mod.resolve_block_tokens(unknown)
    assert exc.value.code == design_engine.AdeFailure.CLS
