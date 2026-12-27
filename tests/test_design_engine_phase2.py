"""Phase 2 positive & negative controls for ADE-1.0.0 (ADR-0016)."""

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


design_engine = _load_module("uape_layout_design_engine_direct", "src/uape_layout/design_engine.py")
schema = _load_module("uape_layout_schema_direct", "src/uape_layout/schema.py")


def test_design_engine_is_stdlib_only():
    src = (ROOT / "src/uape_layout/design_engine.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    allowed = set(sys.stdlib_module_names) | {"__future__"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in allowed, f"non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            assert mod in allowed, f"non-stdlib import: {node.module}"


def test_heading_vs_subheading_no_overlap():
    h1 = schema.HeadingNode(id="h1", level=1, spans=[schema.TextSpan(text="Main")])
    assert design_engine.classify_ade_block(h1) == ("heading", "heading-1")
    for lvl in range(2, 7):
        sub = schema.HeadingNode(id=f"h{lvl}", level=lvl, spans=[schema.TextSpan(text="Sub")])
        assert design_engine.classify_ade_block(sub) == ("subheading", f"heading-{lvl}")


def test_unknown_block_fails_closed_ade_cls_001():
    unknown = SimpleNamespace(id="x", type="mystery_block")
    with pytest.raises(design_engine.AdeError) as exc:
        design_engine.classify_ade_block(unknown)
    assert exc.value.code == design_engine.AdeFailure.CLS


def test_all_new_typed_nodes_classify_1_to_1():
    blocks = [
        schema.TitleNode(id="t1", spans=[schema.TextSpan(text="Doc")], content_type="chapter"),
        schema.HeadingNode(id="h1", level=1, spans=[schema.TextSpan(text="Sec")]),
        schema.HeadingNode(id="h2", level=2, spans=[schema.TextSpan(text="Sub")]),
        schema.SourceAttributionNode(id="s1", spans=[schema.TextSpan(text="NCERT")]),
        schema.ParagraphNode(id="p1", spans=[schema.TextSpan(text="Body")]),
        schema.CodeBlockNode(id="c1", code="print(1)", language="python"),
        schema.MathBlockNode(id="m1", latex=r"\frac{1}{2}"),
        schema.ListNode(
            id="l1",
            ordered=False,
            items=[[schema.TextSpan(text="Term:", bold=True), schema.TextSpan(text=" def")]],
        ),
        schema.CalloutNode(id="cal1", kind="warning", title="Warning", spans=[schema.TextSpan(text="Watch out")]),
        schema.PromotionNode(
            id="prm1",
            heading="Join Us",
            links=[[schema.TextSpan(text="Telegram", link="https://t.me/example")]],
        ),
    ]
    classified = design_engine.classify_ade_document(blocks)
    roles = [r for _, r, _ in classified]
    assert roles == [
        "title",
        "heading",
        "subheading",
        "source-attribution",
        "body",
        "code-block",
        "math-display",
        "list",
        "callout",
        "promotion",
    ]
    assert classified[7][2] == "list-definition-leadin"
    for r in roles:
        assert r in design_engine.ADE_ROLES


def test_mcq_positive_single_multi_numerical():
    opts = [
        schema.McqOption(label="A", content=[schema.TextSpan(text="3")]),
        schema.McqOption(label="B", content=[schema.TextSpan(text="6")]),
        schema.McqOption(label="C", content=[schema.TextSpan(text="12")]),
    ]
    single = schema.McqNode(
        id="q1", kind="single", question_number="Q1",
        stem=[schema.TextSpan(text="R?")], options=opts, answers=["B"],
        explanation=[[schema.MathSpan(latex=r"R = \frac{12}{2} = 6", display=False)]],
    )
    multi = schema.McqNode(
        id="q2", kind="multi", question_number="Q2",
        stem=[schema.TextSpan(text="Select")], options=opts, answers=["A", "C"],
    )
    numerical = schema.McqNode(
        id="q3", kind="numerical", question_number="Q3",
        stem=[schema.TextSpan(text="Value?")], options=[], answers=["42.5"],
    )
    assert design_engine.classify_ade_block(single) == ("mcq", "single")
    assert design_engine.classify_ade_block(multi) == ("mcq", "multi")
    assert design_engine.classify_ade_block(numerical) == ("mcq", "numerical")


def test_mcq_negative_controls_ade_mcq_001_to_004():
    # ADE-MCQ-001: choice-based stem without options
    q_no_opts = schema.McqNode(
        id="q1", kind="single", question_number="Q1",
        stem=[schema.TextSpan(text="Pick")], options=[], answers=["A"],
    )
    with pytest.raises(design_engine.AdeError) as e1:
        design_engine.classify_ade_block(q_no_opts)
    assert e1.value.code == design_engine.AdeFailure.MCQ_NO_OPTIONS

    # ADE-MCQ-004: fewer than 2 options
    q_one_opt = schema.McqNode(
        id="q2", kind="single", question_number="Q2",
        stem=[schema.TextSpan(text="Pick")],
        options=[schema.McqOption(label="A", content=[schema.TextSpan(text="1")])],
        answers=["A"],
    )
    with pytest.raises(design_engine.AdeError) as e4:
        design_engine.classify_ade_block(q_one_opt)
    assert e4.value.code == design_engine.AdeFailure.MCQ_TOO_FEW_OPTIONS

    # ADE-MCQ-002: answer label not among option labels (multi-select)
    q_bad_ans = schema.McqNode(
        id="q3", kind="multi", question_number="Q3",
        stem=[schema.TextSpan(text="Pick")],
        options=[
            schema.McqOption(label="A", content=[schema.TextSpan(text="1")]),
            schema.McqOption(label="B", content=[schema.TextSpan(text="2")]),
        ],
        answers=["A", "E"],
    )
    with pytest.raises(design_engine.AdeError) as e2:
        design_engine.classify_ade_block(q_bad_ans)
    assert e2.value.code == design_engine.AdeFailure.MCQ_BAD_ANSWER

    # ADE-MCQ-003: malformed math in explanation
    q_bad_math = schema.McqNode(
        id="q4", kind="numerical", question_number="Q4",
        stem=[schema.TextSpan(text="Value?")], options=[], answers=["42.5"],
        explanation=[[schema.MathSpan(latex=r"\frac{1{2}", display=False)]],
    )
    with pytest.raises(design_engine.AdeError) as e3:
        design_engine.classify_ade_block(q_bad_math)
    assert e3.value.code == design_engine.AdeFailure.MCQ_BAD_MATH


def test_default_path_byte_identity():
    """F3: parse_markdown_to_ir(..., ade_typed=False) matches pre-ADE default IR."""
    pytest.importorskip("yaml")
    pytest.importorskip("markdown_it")
    from uape_layout.parsers.markdown_parser import parse_markdown_to_ir

    sample = (
        "# Chapter 1\n\n"
        "Source: NCERT Class X\n\n"
        "**Note:** Keep units consistent.\n\n"
        "```python\nx = 1\n```\n\n"
        "$$\nE = mc^2\n$$\n\n"
        "[Q1.] What is $R$?\n\n"
        "- A) $3\\,\\Omega$\n- B) $6\\,\\Omega$\n\n"
        "Ans: B\n\n"
        "By Ohm's law.\n\n"
        "## Follow Us\n\n"
        "- [Telegram](https://t.me/example)\n"
    )
    ir_default = parse_markdown_to_ir(sample)
    ir_explicit_false = parse_markdown_to_ir(sample, ade_typed=False)
    assert [b.model_dump() for b in ir_default] == [b.model_dump() for b in ir_explicit_false]
    # Pre-ADE default path emits no ADE-only node types
    assert all(
        b.type in {"heading", "paragraph", "list", "table", "image", "stem_plot", "diagnostic"}
        for b in ir_default
    )


def test_promotion_window_negative_control():
    """F6: promo heading + links NOT at end of doc (followed by trailing block) stays unclassified."""
    pytest.importorskip("yaml")
    pytest.importorskip("markdown_it")
    from uape_layout.parsers.markdown_parser import parse_markdown_to_ir

    sample = (
        "## Join Our Community\n\n"
        "- [Telegram](https://t.me/example)\n\n"
        "Trailing closing paragraph.\n"
    )
    ir = parse_markdown_to_ir(sample, ade_typed=True)
    assert [b.type for b in ir] == ["heading", "list", "paragraph"]

