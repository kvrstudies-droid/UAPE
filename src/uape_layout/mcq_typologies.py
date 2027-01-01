"""Canonical 28-typology MCQ & objective assessment registry for UAPE.

Grounded in:
- Haladyna, Downing, & Rodriguez (2002, 2013) selected-response taxonomy
- 1EdTech QTI 3.0 interaction model (choice, order, match, associate, gapMatch, inlineChoice, hottext, textEntry)
- NCSBN Next-Generation NCLEX (NGN) clinical judgment item types (excluding OMR)
- Indian & international competitive exam formats (UPSC CSE, NTA JEE/NEET, GATE, CUET, CAT/GMAT)

All 28 typologies map cleanly onto 7 structural rendering/validation families:
1. choice    - single/multi/select-N/binary-TF/3-opt-TF/negative-stem/best-answer/complex-K
2. statement - assertion-reason/statement-pair/multi-statement/data-sufficiency/multiple-TF
3. matrix    - match-list/matrix-match/extended-match/matrix-choice/matrix-response/multi-response-group
4. sequence  - order-sequence/associate-pair/bowtie
5. cloze     - cloze-blank/cloze-dropdown/rationale-pair/highlight-text
6. numerical - numerical-exact/numerical-range
7. stimulus  - passage/case-study/DI/trend/diagram linked items (via stimulus metadata)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, Literal, Optional, Tuple

McqFamily = Literal[
    "choice",
    "statement",
    "matrix",
    "sequence",
    "cloze",
    "numerical",
    "stimulus",
]

McqMode = Literal["keyed", "practice", "end_key"]


@dataclass(frozen=True)
class TypologySpec:
    name: str
    family: McqFamily
    display_label: str
    legacy_kind: Literal["single", "multi", "numerical", "composite"]
    requires_options: bool = True
    allow_multi_answer: bool = False
    description: str = ""


TYPOLOGY_REGISTRY: Dict[str, TypologySpec] = {
    # --- Family 1: Choice & Polarity (8) ---
    "sba": TypologySpec(
        name="sba",
        family="choice",
        display_label="Single Best Answer",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Conventional 3–5 option single-best-answer MCQ.",
    ),
    "sata": TypologySpec(
        name="sata",
        family="choice",
        display_label="Select All That Apply",
        legacy_kind="multi",
        requires_options=True,
        allow_multi_answer=True,
        description="Multiple-response / Select All That Apply (SATA).",
    ),
    "select_n": TypologySpec(
        name="select_n",
        family="choice",
        display_label="Select N",
        legacy_kind="multi",
        requires_options=True,
        allow_multi_answer=True,
        description="Multiple-response requiring an exact count N of selections.",
    ),
    "binary_tf": TypologySpec(
        name="binary_tf",
        family="choice",
        display_label="True / False",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Alternate-choice binary item (True/False, Yes/No, Fact/Opinion).",
    ),
    "three_opt_tf": TypologySpec(
        name="three_opt_tf",
        family="choice",
        display_label="True / False / Cannot Determine",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Three-option True / False / Insufficient Information item.",
    ),
    "negative_stem": TypologySpec(
        name="negative_stem",
        family="choice",
        display_label="Negative / Except",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Stem asks for the NOT / EXCEPT / INCORRECT option (cue highlighted).",
    ),
    "best_answer": TypologySpec(
        name="best_answer",
        family="choice",
        display_label="Best Answer",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Ranked-plausibility MCQ where all options have partial merit.",
    ),
    "complex_k": TypologySpec(
        name="complex_k",
        family="choice",
        display_label="Complex Multiple Choice",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Type-K / numbered sub-statements evaluated via coded combinations (e.g., I & II only).",
    ),
    # --- Family 2: Statement & Logic (5) ---
    "assertion_reason": TypologySpec(
        name="assertion_reason",
        family="statement",
        display_label="Assertion–Reason",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Assertion (A) and Reason (R) causal-explanation rubric (NEET/JEE/UPSC).",
    ),
    "statement_pair": TypologySpec(
        name="statement_pair",
        family="statement",
        display_label="Statement I & II",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Two independent statements evaluated for truth/falsity.",
    ),
    "multi_statement": TypologySpec(
        name="multi_statement",
        family="statement",
        display_label="Multi-Statement Evaluation",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Count-based or combination evaluation of 3+ statements/pairs (UPSC 2023+).",
    ),
    "data_sufficiency": TypologySpec(
        name="data_sufficiency",
        family="statement",
        display_label="Data Sufficiency",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="Determine whether Statement 1 and/or Statement 2 suffice (CAT/GMAT/CSAT).",
    ),
    "multiple_tf": TypologySpec(
        name="multiple_tf",
        family="statement",
        display_label="Multiple True/False",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Independent True/False judgment for each listed statement row.",
    ),
    # --- Family 3: Matching & Matrix (6) ---
    "match_list": TypologySpec(
        name="match_list",
        family="matrix",
        display_label="Match the Following",
        legacy_kind="single",
        requires_options=True,
        allow_multi_answer=False,
        description="List-I × List-II matching with coded A/B/C/D options.",
    ),
    "matrix_match": TypologySpec(
        name="matrix_match",
        family="matrix",
        display_label="Matrix Match",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="JEE Advanced 2D matrix where each row maps to one or more columns.",
    ),
    "extended_match": TypologySpec(
        name="extended_match",
        family="matrix",
        display_label="Extended Matching (EMI)",
        legacy_kind="composite",
        requires_options=True,
        allow_multi_answer=True,
        description="Shared 5–8 option bank matched against multiple clinical/domain stems.",
    ),
    "matrix_choice": TypologySpec(
        name="matrix_choice",
        family="matrix",
        display_label="Matrix Multiple Choice",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Grid requiring exactly one column selection per row (QTI matchInteraction / NGN).",
    ),
    "matrix_response": TypologySpec(
        name="matrix_response",
        family="matrix",
        display_label="Matrix Multiple Response",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Grid allowing multiple column selections per row/column (NGN).",
    ),
    "multi_response_group": TypologySpec(
        name="multi_response_group",
        family="matrix",
        display_label="Multiple Response Grouping",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Grouped SATA table across 2–5 categories (NGN).",
    ),
    # --- Family 4: Ordering & Association (3) ---
    "order_sequence": TypologySpec(
        name="order_sequence",
        family="sequence",
        display_label="Ordering / Sequencing",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Chronological, process, or magnitude ordering (QTI orderInteraction).",
    ),
    "associate_pair": TypologySpec(
        name="associate_pair",
        family="sequence",
        display_label="Associate / Pairing",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Pair items from a unified pool (QTI associateInteraction).",
    ),
    "bowtie": TypologySpec(
        name="bowtie",
        family="sequence",
        display_label="Bowtie",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="NGN 5-slot clinical judgment (2 Actions, 1 Condition, 2 Parameters).",
    ),
    # --- Family 5: Cloze, Gap & Highlight (4) ---
    "cloze_blank": TypologySpec(
        name="cloze_blank",
        family="cloze",
        display_label="Cloze / Fill-in-the-Blank",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Inline blanks with optional word bank (QTI gapMatch / textEntry).",
    ),
    "cloze_dropdown": TypologySpec(
        name="cloze_dropdown",
        family="cloze",
        display_label="Drop-Down Cloze",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Inline choice dropdown tokens inside prose or table (QTI inlineChoice).",
    ),
    "rationale_pair": TypologySpec(
        name="rationale_pair",
        family="cloze",
        display_label="Cause–Effect Rationale",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Linked cause-and-effect sentence completion (NGN 2/3-part rationale).",
    ),
    "highlight_text": TypologySpec(
        name="highlight_text",
        family="cloze",
        display_label="Highlight Text / Table",
        legacy_kind="composite",
        requires_options=False,
        allow_multi_answer=True,
        description="Select key spans or cells inside a passage or table (QTI hottext).",
    ),
    # --- Family 6: Numerical & Constructed (2) ---
    "numerical_exact": TypologySpec(
        name="numerical_exact",
        family="numerical",
        display_label="Numerical / Integer",
        legacy_kind="numerical",
        requires_options=False,
        allow_multi_answer=False,
        description="Exact integer or decimal answer (JEE/GATE NAT).",
    ),
    "numerical_range": TypologySpec(
        name="numerical_range",
        family="numerical",
        display_label="Numerical Range",
        legacy_kind="numerical",
        requires_options=False,
        allow_multi_answer=False,
        description="Numerical answer accepted within [min, max] tolerance and optional unit.",
    ),
}

# Family 7 ("stimulus") is represented by attaching `stimulus` context to any of the
# 28 typologies (covering Passage Comprehension, Case Study, Data Interpretation,
# Trend Time-Series, and Diagram/Plot-based MCQs).
STIMULUS_MODES: FrozenSet[str] = frozenset(
    {"passage", "case_study", "data_interpretation", "trend", "diagram"}
)

ALL_TYPOLOGIES: Tuple[str, ...] = tuple(TYPOLOGY_REGISTRY.keys())


def get_typology_spec(name: Optional[str]) -> Optional[TypologySpec]:
    if not name:
        return None
    return TYPOLOGY_REGISTRY.get(name.strip().lower())


def resolve_legacy_kind(
    typology: Optional[str],
    fallback_kind: str = "single",
) -> Literal["single", "multi", "numerical", "composite"]:
    spec = get_typology_spec(typology)
    if spec is not None:
        return spec.legacy_kind
    if fallback_kind in ("single", "multi", "numerical", "composite"):
        return fallback_kind  # type: ignore[return-value]
    return "single"
