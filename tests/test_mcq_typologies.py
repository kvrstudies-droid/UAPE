"""Comprehensive tests for all 28 MCQ typologies, 7 structural families, and mcq_mode."""

from __future__ import annotations

from pathlib import Path
import sys

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from uape_layout.design_engine import AdeError, AdeFailure, classify_ade_block, validate_mcq
from uape_layout.mcq_typologies import (
    ALL_TYPOLOGIES,
    TYPOLOGY_REGISTRY,
)
from uape_layout.parsers.markdown_parser import parse_markdown_to_ir
from uape_layout.pipeline import render_blocks_to_pdf
from uape_layout.schema import McqNode, McqOption, TextSpan


def test_registry_has_28_typologies_and_no_omr() -> None:
    from uape_layout.design_engine import _ALL_KNOWN_TYPOLOGIES, _CHOICE_OPTION_TYPOLOGIES

    assert len(TYPOLOGY_REGISTRY) == 28
    assert len(ALL_TYPOLOGIES) == 28
    families = {spec.family for spec in TYPOLOGY_REGISTRY.values()}
    assert families == {"choice", "statement", "matrix", "sequence", "cloze", "numerical"}
    assert all("omr" not in k for k in TYPOLOGY_REGISTRY)
    assert _ALL_KNOWN_TYPOLOGIES == frozenset(TYPOLOGY_REGISTRY.keys())
    assert _CHOICE_OPTION_TYPOLOGIES == frozenset(
        k for k, v in TYPOLOGY_REGISTRY.items() if v.requires_options
    )


@pytest.mark.parametrize(
    "typology,md_body,expected_kind",
    [
        ("sba", "[Q1. | sba] Capital of Telangana?\n\n- A) Hyderabad\n- B) Warangal\n\nAns: A", "single"),
        ("sata", "[Q2. | sata] Select all prime numbers:\n\n- A) 2\n- B) 3\n- C) 4\n\nAns: A, B", "multi"),
        ("select_n", "[Q3. | select_n=2] Select any 2 noble gases:\n\n- A) He\n- B) Ne\n- C) O\n\nAns: A, B", "multi"),
        ("binary_tf", "[Q4. | binary_tf] Speed is a scalar.\n\n- A) True\n- B) False\n\nAns: A", "single"),
        ("three_opt_tf", "[Q5. | three_opt_tf] X > Y given X > 0.\n\n- A) True\n- B) False\n- C) Cannot Determine\n\nAns: C", "single"),
        ("negative_stem", "[Q6. | negative_stem] Which is NOT a metal?\n\n- A) Iron\n- B) Sulfur\n- C) Copper\n\nAns: B", "single"),
        ("best_answer", "[Q7. | best_answer] Most effective first step?\n\n- A) Assess airway\n- B) Check pulse\n\nAns: A", "single"),
        ("complex_k", "[Q8. | complex_k] Consider:\n\n1. Earth orbits Sun\n2. Moon orbits Earth\n\n- A) 1 only\n- B) Both 1 and 2\n\nAns: B", "single"),
        ("assertion_reason", "[Q9.] Evaluate:\n\nAssertion (A): Metals conduct.\n\nReason (R): Free electrons.\n\n- A) Both true, R explains A\n- B) False\n\nAns: A", "single"),
        ("statement_pair", "[Q10.] Evaluate statements:\n\nStatement I: pH 7 is neutral.\n\nStatement II: Acid has pH > 7.\n\n- A) I only\n- B) II only\n\nAns: A", "single"),
        ("multi_statement", "[Q11. | multi_statement] How many are correct?\n\nStatement 1: A\n\nStatement 2: B\n\nStatement 3: C\n\n- A) Only one\n- B) Only two\n\nAns: B", "single"),
        ("data_sufficiency", "[Q12. | data_sufficiency] Find x.\n\nStatement 1: x + 1 = 3\n\nStatement 2: x > 0\n\n- A) 1 alone\n- B) 2 alone\n\nAns: A", "single"),
        ("multiple_tf", "[Q13. | multiple_tf] Mark T/F per row:\n\n| Item | T | F |\n|---|---|---|\n| Water is H2O | x | |\n\nAns: T", "composite"),
        ("match_list", "[Q14.] Match List I and List II:\n\n| List I | List II |\n|---|---|\n| Ohm | Resistance |\n| Volt | Voltage |\n\n- A) 1-a, 2-b\n- B) 1-b, 2-a\n\nAns: A", "single"),
        ("matrix_match", "[Q15. | matrix_match] Match matrix:\n\n| Row | P | Q | R |\n|---|---|---|---|\n| A | x | | x |\n\nAns: A->P,R", "composite"),
        ("extended_match", "[Q16. | extended_match] Select best option from bank:\n\n- A) Opt1\n- B) Opt2\n- C) Opt3\n- D) Opt4\n- E) Opt5\n\nAns: C", "composite"),
        ("matrix_choice", "[Q17. | matrix_choice] One per row:\n\n| Finding | Indicated | Contraindicated |\n|---|---|---|\n| Fever | x | |\n\nAns: Indicated", "composite"),
        ("matrix_response", "[Q18. | matrix_response] Multi per row:\n\n| Action | Safe | Unsafe |\n|---|---|---|\n| Wash | x | |\n\nAns: Safe", "composite"),
        ("multi_response_group", "[Q19. | multi_response_group] Grouped SATA:\n\n| Group | Opt A | Opt B |\n|---|---|---|\n| G1 | Yes | No |\n\nAns: G1:Opt A", "composite"),
        ("order_sequence", "[Q20.] Arrange chronologically:\n\nOrder: Step A, Step B, Step C\n\nAns: A->B->C", "composite"),
        ("associate_pair", "[Q21. | associate_pair] Pair related items:\n\n- A1\n- B1\n\nAns: A1-B1", "composite"),
        ("bowtie", "[Q22.] Clinical judgment:\n\nCondition: Sepsis\n\nActions: Antibiotics; Fluids\n\nParameters: Lactate; BP\n\nAns: Sepsis", "composite"),
        ("cloze_blank", "[Q23.] Force equals {{blank}} times acceleration.\n\nWord Bank: mass, velocity, time\n\nAns: mass", "composite"),
        ("cloze_dropdown", "[Q24.] Water boils at {{100C|50C|0C}}.\n\nAns: 100C", "composite"),
        ("rationale_pair", "[Q25. | rationale_pair] Cause {{blank}} leads to effect {{blank}}.\n\nAns: dehydration -> hypotension", "composite"),
        ("highlight_text", "[Q26.] Identify the key finding: Patient has ==acute hypoxia== on arrival.\n\nAns: acute hypoxia", "composite"),
        ("numerical_exact", "[Q27. | numerical_exact] Compute 6 * 2:\n\nAns: 12", "numerical"),
        ("numerical_range", "[Q28.] Measure resistance:\n\nAns: 5.8..6.2 Ohm", "numerical"),
    ],
)
def test_parse_and_validate_all_28_typologies(typology: str, md_body: str, expected_kind: str) -> None:
    blocks = parse_markdown_to_ir(md_body, ade_typed=True)
    assert len(blocks) == 1
    mcq = blocks[0]
    assert isinstance(mcq, McqNode)
    assert mcq.typology == typology
    assert mcq.kind == expected_kind
    role, sub_role = classify_ade_block(mcq)
    assert role == "mcq"
    assert sub_role == expected_kind


def test_negative_controls_fail_closed() -> None:
    with pytest.raises(AdeError) as exc_unknown:
        validate_mcq(McqNode(id="q1", question_number="Q1", stem=[TextSpan(text="x")], typology="nonexistent_type"))
    assert exc_unknown.value.code == AdeFailure.CLS

    with pytest.raises(AdeError) as exc_seln:
        validate_mcq(
            McqNode(
                id="q2",
                kind="multi",
                typology="select_n",
                question_number="Q2",
                stem=[TextSpan(text="Select 5")],
                options=[McqOption(label="A", content=[TextSpan(text="1")]), McqOption(label="B", content=[TextSpan(text="2")])],
                spec={"select_n": 5},
            )
        )
    assert exc_seln.value.code == AdeFailure.MCQ_BAD_ANSWER

    with pytest.raises(AdeError) as exc_rng:
        validate_mcq(
            McqNode(
                id="q3",
                kind="numerical",
                typology="numerical_range",
                question_number="Q3",
                stem=[TextSpan(text="Range")],
                spec={"num_min": 10.0, "num_max": 2.0},
            )
        )
    assert exc_rng.value.code == AdeFailure.MCQ_BAD_ANSWER

    with pytest.raises(AdeError) as exc_bt:
        validate_mcq(
            McqNode(
                id="q4",
                kind="composite",
                typology="bowtie",
                question_number="Q4",
                stem=[TextSpan(text="Bowtie")],
                spec={"bowtie": {"condition": ["Sepsis"]}},
            )
        )
    assert exc_bt.value.code == AdeFailure.MCQ_TOO_FEW_OPTIONS


def test_render_pdf_with_typologies_and_mcq_modes(tmp_path: Path) -> None:
    md = """# Assessment Suite

[Q1.] Evaluate statements:

Passage: A 12 V battery drives a 2 A current through a resistor.

Assertion (A): The resistance is 6 Ohm.

Reason (R): By Ohm's law, $R = V / I$.

- A) Both A and R are true and R explains A
- B) Both A and R are true but R does not explain A

Ans: A

Explanation: $R = 12 / 2 = 6\\,\\Omega$.

[Q2.] Clinical judgment:

Condition: Hypovolemic Shock

Actions: Administer IV Fluids; Monitor Urine Output

Parameters: Blood Pressure; Serum Lactate

Ans: Hypovolemic Shock

[Q3.] తెలుగు ప్రశ్న: ఓమ్ నియమం ప్రకారం $V = I R$ అయితే $R = 4\\,\\Omega, I = 3\\,\\text{A}$ వద్ద $V$ విలువ:

Ans: 11.8..12.2 V
"""
    blocks = parse_markdown_to_ir(md, ade_typed=True)
    assert len(blocks) == 4

    keyed_pdf = tmp_path / "keyed.pdf"
    _, r_keyed = render_blocks_to_pdf(blocks, keyed_pdf, title="MCQ Test", ade=True, typography_profile="auto", mcq_mode=None)
    assert r_keyed["passed"] is True
    with pymupdf.open(keyed_pdf) as doc:
        keyed_text = "".join(p.get_text() for p in doc)
    assert "Ans: A" in keyed_text
    assert "Hypovolemic Shock" in keyed_text
    assert "తెలుగు ప్రశ్న" in keyed_text

    practice_pdf = tmp_path / "practice.pdf"
    _, r_prac = render_blocks_to_pdf(blocks, practice_pdf, title="MCQ Test", ade=True, typography_profile="auto", mcq_mode="practice")
    assert r_prac["passed"] is True
    with pymupdf.open(practice_pdf) as doc:
        prac_text = "".join(p.get_text() for p in doc)
    assert "Ans:" not in prac_text
    assert "Answer Key" not in prac_text

    end_key_pdf = tmp_path / "end_key.pdf"
    _, r_end = render_blocks_to_pdf(blocks, end_key_pdf, title="MCQ Test", ade=True, typography_profile="auto", mcq_mode="end_key")
    assert r_end["passed"] is True
    with pymupdf.open(end_key_pdf) as doc:
        end_text = "".join(p.get_text() for p in doc)
    assert "Answer Key" in end_text
    assert "[Q1.] A" in end_text


def test_universal_stem_to_option_and_telugu_cues(tmp_path: Path) -> None:
    md = """# తెలుగు పోటీ పరీక్షల నమూనా

[Q1.] భారత రాజ్యాంగంలోని ప్రాథమిక హక్కులకు సంబంధించి క్రింది ప్రకటనలను పరిశీలించండి.

సబ్జెక్టు: భారత రాజ్యాంగం

1. సమానత్వపు హక్కు ప్రాథమిక హక్కులలో ఒకటి.
2. స్వేచ్ఛా హక్కు ప్రాథమిక హక్కులలో ఒకటి.
3. ఆస్తి హక్కు ప్రస్తుతం ప్రాథమిక హక్కుగా ఉంది.

పై ప్రకటనలలో సరైనవి ఏవి?

A) 1 మాత్రమే

B) 1 మరియు 2 మాత్రమే

C) 2 మరియు 3 మాత్రమే

D) 1, 2 మరియు 3

సరైన సమాధానం: B

వివరణ: సమానత్వపు హక్కు, స్వేచ్ఛా హక్కు ప్రాథమిక హక్కులు.

44వ రాజ్యాంగ సవరణ ద్వారా ఆస్తి హక్కు తొలగించబడింది.

[Q2.] క్రింది సంఖ్యా శ్రేణిలో తరువాత వచ్చే సంఖ్యను గుర్తించండి.

2, 6, 12, 20, 30, ____

A) 36

B) 40

C) 42

D) 44

సరైన సమాధానం: C

వివరణ: సంఖ్యల మధ్య తేడాలు: +4, +6, +8, +10.

తరువాతి తేడా +12 కాబట్టి 30 + 12 = 42.
"""
    blocks = parse_markdown_to_ir(md, ade_typed=True)
    mcqs = [b for b in blocks if isinstance(b, McqNode)]
    assert len(mcqs) == 2
    assert len(mcqs[0].options) == 4
    assert mcqs[0].answers == ["B"]
    assert len(mcqs[0].explanation) == 2
    assert mcqs[0].spec and len(mcqs[0].spec["stem_blocks"]) == 3
    assert mcqs[1].answers == ["C"]
    assert len(mcqs[1].explanation) == 2

    out_pdf = tmp_path / "telugu_21.pdf"
    _, report = render_blocks_to_pdf(
        blocks,
        out_pdf,
        title="తెలుగు MCQ పరీక్ష",
        ade=True,
        typography_profile="auto",
        normalize_whitespace=True,
    )
    assert report["passed"] is True
    with pymupdf.open(out_pdf) as doc:
        txt = "".join(p.get_text() for p in doc)
    assert "Ans: B" in txt
    assert "Ans: C" in txt
    assert "44వ" in txt
    assert "30 + 12 = 42" in txt


def test_decorated_answers_stem_image_and_list_explanation(tmp_path: Path) -> None:
    root_dir = tmp_path / "typst_root"
    assets_dir = root_dir / "assets"
    assets_dir.mkdir(parents=True)
    svg_path = assets_dir / "fig.svg"
    svg_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"><rect width="80" height="40" fill="#0B57D0"/></svg>',
        encoding="utf-8",
    )

    md = """[Q1.] Match List I with List II:

| List I | List II |
|---|---|
| 1. Godavari | a. Amarkantak |
| 2. Krishna | b. Trimbakeshwar |

A) 1-b, 2-c

B) 1-b, 2-a

సరైన సమాధానం: B) 1-b, 2-a

వివరణ: Key steps:

- Godavari originates at Trimbakeshwar.
- Krishna originates at Mahabaleshwar.

[Q2.] Identify the figure shown below:

![Blue box](assets/fig.svg "Sample diagram")

A) Blue rectangle

B) Red circle

Ans: (A)
"""
    blocks = parse_markdown_to_ir(md, ade_typed=True)
    mcqs = [b for b in blocks if isinstance(b, McqNode)]
    assert len(mcqs) == 2
    assert mcqs[0].answers == ["B"]
    assert len(mcqs[0].explanation) == 3
    assert mcqs[1].answers == ["A"]
    assert mcqs[1].spec and any(sb["type"] == "image" for sb in mcqs[1].spec["stem_blocks"])

    out_pdf = tmp_path / "hardened.pdf"
    _, report = render_blocks_to_pdf(
        blocks,
        out_pdf,
        title="Hardened MCQ Test",
        typst_root_dir=root_dir,
        ade=True,
        typography_profile="auto",
    )
    assert report["passed"] is True
    with pymupdf.open(out_pdf) as doc:
        txt = "".join(p.get_text() for p in doc)
    assert "Ans: B" in txt
    assert "Ans: A" in txt
    assert "Sample diagram" in txt


def test_multi_article_numbering_and_article_key(tmp_path: Path) -> None:
    md = """# Article 1: Physics

[Q1.] Unit of resistance?

- A) Ohm
- B) Volt

Ans: A

# Article 2: Chemistry

[Q1.] pH of pure water?

- A) 7
- B) 14

Ans: A
"""
    blocks = parse_markdown_to_ir(md, ade_typed=True)

    # 1. Continuous numbering + end_key (Quiz Bank mode)
    quiz_pdf = tmp_path / "quiz_bank.pdf"
    _, rep_q = render_blocks_to_pdf(
        blocks, quiz_pdf, title="Quiz Bank", ade=True, typography_profile="auto",
        mcq_mode="end_key", mcq_numbering="continuous",
    )
    assert rep_q["passed"] is True
    with pymupdf.open(quiz_pdf) as doc:
        q_txt = "".join(p.get_text() for p in doc)
    assert "[Q1.] A" in q_txt
    assert "[Q2.] A" in q_txt
    assert "Article 1: Physics" in q_txt
    assert "Article 2: Chemistry" in q_txt

    # 2. Preserve per-article numbering + article_key (Article Book mode)
    art_pdf = tmp_path / "article_book.pdf"
    _, rep_a = render_blocks_to_pdf(
        blocks, art_pdf, title="Article Book", ade=True, typography_profile="auto",
        mcq_mode="article_key", mcq_numbering="preserve",
    )
    assert rep_a["passed"] is True
    with pymupdf.open(art_pdf) as doc:
        a_txt = "".join(p.get_text() for p in doc)
    assert a_txt.count("Answer Key") == 2
    assert a_txt.count("[Q1.] A") >= 2

    # 3. Single-newline consecutive options (no blank lines, no '-' bullets)
    compact_md = """[Q1.] 2 + 2 = ?

A) 3
B) 4
C) 5
D) 6

Ans: B
"""
    c_blocks = parse_markdown_to_ir(compact_md, ade_typed=True)
    assert len(c_blocks) == 1 and isinstance(c_blocks[0], McqNode)
    assert [o.label for o in c_blocks[0].options] == ["A", "B", "C", "D"]
    assert c_blocks[0].answers == ["B"]

    # 4. Default mcq_numbering="auto" automatically unifies duplicate Q1s across articles
    auto_pdf = tmp_path / "auto_unified.pdf"
    _, rep_auto = render_blocks_to_pdf(
        blocks, auto_pdf, title="Auto Unified", ade=True, typography_profile="auto",
        mcq_mode="end_key",
    )
    assert rep_auto["passed"] is True
    with pymupdf.open(auto_pdf) as doc:
        auto_txt = "".join(p.get_text() for p in doc)
    assert "[Q1.] A" in auto_txt
    assert "[Q2.] A" in auto_txt



