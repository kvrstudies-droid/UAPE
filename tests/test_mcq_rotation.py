"""Tests for Stage-2 Deterministic MCQ Option Rotation, Permutation & Validation Engine."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import sys

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from uape_layout.mcq_rotation import (
    allocate_answer_positions,
    classify_rotation_policy,
    rotate_and_validate_mcqs,
    validate_match_options,
    validate_sequence_options,
)
from uape_layout.pipeline import render_blocks_to_pdf
from uape_layout.schema import McqNode, McqOption, TextSpan


def _make_sba(idx: int, *, typology: str = "sba", opts: tuple[str, ...] = ("Alpha", "Beta", "Gamma", "Delta"), ans: str = "A") -> McqNode:
    labels = ("A", "B", "C", "D")[: len(opts)]
    return McqNode(
        id=f"mcq_{idx}",
        kind="single",
        typology=typology,
        question_number=f"Q{idx}",
        stem=[TextSpan(text=f"Question {idx} stem?")],
        options=[McqOption(label=l, content=[TextSpan(text=t)]) for l, t in zip(labels, opts)],
        answers=[ans],
    )


@pytest.mark.parametrize("n_items", [4, 8, 20, 40, 100])
def test_allocate_answer_positions_is_balanced_noncyclic_and_deterministic(n_items: int) -> None:
    p1 = allocate_answer_positions(n_items, seed=42)
    p2 = allocate_answer_positions(n_items, seed=42)
    assert p1 == p2
    assert len(p1) == n_items
    counts = Counter(p1)
    assert set(counts.keys()) == {"A", "B", "C", "D"}
    for c in counts.values():
        assert c == n_items // 4


def test_20_question_all_a_batch_rotates_to_balanced_5_5_5_5() -> None:
    blocks = [_make_sba(i + 1, ans="A") for i in range(20)]
    rotated, report = rotate_and_validate_mcqs(blocks, seed=7)
    assert report.ok is True
    assert report.total_mcqs == 20
    assert report.rotated_count == 20
    assert report.preserved_count == 0
    assert report.position_counts == {"A": 5, "B": 5, "C": 5, "D": 5}
    assert report.max_consecutive_run <= 2
    assert report.has_predictable_cycle is False

    # Every rotated item must still map its new answer label to the original canonical text "Alpha"
    for blk in rotated:
        assert isinstance(blk, McqNode)
        ans_lbl = blk.answers[0]
        ans_opt = next(o for o in blk.options if o.label == ans_lbl)
        assert ans_opt.content[0].text == "Alpha"


def test_match_the_following_validation_and_rotation() -> None:
    match_mcq = _make_sba(
        1,
        typology="match_list",
        opts=(
            "1-b, 2-c, 3-a, 4-d",
            "1-a, 2-b, 3-d, 4-c",
            "1-c, 2-a, 3-b, 4-d",
            "1-d, 2-c, 3-a, 4-b",
        ),
        ans="A",
    )
    assert validate_match_options(match_mcq.options) == []
    rotated, report = rotate_and_validate_mcqs([match_mcq], seed=99)
    assert report.ok is True
    r_mcq = rotated[0]
    assert isinstance(r_mcq, McqNode)
    ans_opt = next(o for o in r_mcq.options if o.label == r_mcq.answers[0])
    assert ans_opt.content[0].text == "1-b, 2-c, 3-a, 4-d"

    # Negative control: duplicate coded mapping must fail validation
    bad_opts = [
        McqOption(label="A", content=[TextSpan(text="1-b, 2-c, 3-a, 4-d")]),
        McqOption(label="B", content=[TextSpan(text="1-b, 2-c, 3-a, 4-d")]),
    ]
    assert len(validate_match_options(bad_opts)) >= 1


def test_chronological_sequence_validation_and_rotation() -> None:
    seq_mcq = _make_sba(
        2,
        typology="order_sequence",
        opts=(
            "3 → 2 → 4 → 1",
            "2 → 3 → 1 → 4",
            "3 → 4 → 2 → 1",
            "4 → 2 → 3 → 1",
        ),
        ans="A",
    )
    assert validate_sequence_options(seq_mcq.options) == []
    rotated, report = rotate_and_validate_mcqs([seq_mcq], seed=12)
    assert report.ok is True
    r_mcq = rotated[0]
    assert isinstance(r_mcq, McqNode)
    ans_opt = next(o for o in r_mcq.options if o.label == r_mcq.answers[0])
    assert ans_opt.content[0].text == "3 → 2 → 4 → 1"

    # Negative control: omitted/mismatched element set must fail
    bad_seq = [
        McqOption(label="A", content=[TextSpan(text="3 → 2 → 4 → 1")]),
        McqOption(label="B", content=[TextSpan(text="3 → 2 → 1 → 1")]),
    ]
    assert len(validate_sequence_options(bad_seq)) >= 1


def test_typology_aware_preservation_skips_numeric_rubric_and_anchor_options() -> None:
    num_mcq = _make_sba(1, typology="sba", opts=("2", "3", "5", "9"), ans="D")
    tf_mcq = _make_sba(2, typology="binary_tf", opts=("True", "False"), ans="A")
    ar_mcq = _make_sba(3, typology="assertion_reason", opts=("Both true, R explains A", "Both true, R not", "A true R false", "A false R true"), ans="A")
    anchor_mcq = _make_sba(4, typology="sba", opts=("Opt 1", "Opt 2", "Opt 3", "All of the above"), ans="D")

    for item in (num_mcq, tf_mcq, ar_mcq, anchor_mcq):
        assert classify_rotation_policy(item) == "preserve_order"

    rotated, report = rotate_and_validate_mcqs([num_mcq, tf_mcq, ar_mcq, anchor_mcq], seed=42)
    assert report.ok is True
    assert report.rotated_count == 0
    assert report.preserved_count == 4
    assert [b.answers[0] for b in rotated if isinstance(b, McqNode)] == ["D", "A", "A", "D"]


def test_pipeline_end_to_end_rotate_mcqs_pdf(tmp_path: Path) -> None:
    blocks = [_make_sba(i + 1, ans="A") for i in range(8)]
    out_pdf = tmp_path / "rotated_8.pdf"
    _, report = render_blocks_to_pdf(
        blocks,
        out_pdf,
        title="Rotated MCQ Batch",
        ade=True,
        rotate_mcqs=True,
        mcq_seed=101,
    )
    assert report["passed"] is True
    with pymupdf.open(out_pdf) as doc:
        txt = "".join(p.get_text() for p in doc)
    # Balanced 8-item batch must have 2 each of A, B, C, D
    assert txt.count("Ans: A") == 2
    assert txt.count("Ans: B") == 2
    assert txt.count("Ans: C") == 2
    assert txt.count("Ans: D") == 2
