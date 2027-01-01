"""UAPE Automatic Design Engine (ADE-1.0.0) — Phase 2 role classifier & validators.

Stdlib-only module (CE-1.0.0 pattern): no third-party imports, deterministic,
fail-closed on unknown IR constructs (`ADE-CLS-001`) and invalid MCQ parts
(`ADE-MCQ-001`..`004`).
"""

from __future__ import annotations

from enum import Enum
from typing import Any, FrozenSet, List, Optional, Sequence, Tuple


class AdeFailure(str, Enum):
    CLS = "ADE-CLS-001"
    MCQ_NO_OPTIONS = "ADE-MCQ-001"
    MCQ_BAD_ANSWER = "ADE-MCQ-002"
    MCQ_BAD_MATH = "ADE-MCQ-003"
    MCQ_TOO_FEW_OPTIONS = "ADE-MCQ-004"


class AdeError(ValueError):
    """Fail-closed ADE error carrying a registered `ADE-*` code."""

    def __init__(self, code: AdeFailure, message: str) -> None:
        super().__init__(f"{code.value}: {message}")
        self.code = code
        self.message = message


ADE_ROLES: FrozenSet[str] = frozenset(
    {
        "title",
        "heading",
        "subheading",
        "body",
        "code-block",
        "list",
        "table",
        "mcq",
        "callout",
        "source-attribution",
        "figure",
        "stem",
        "math-display",
        "math-inline",
        "promotion",
    }
)


def _balanced_braces(latex: str) -> bool:
    depth = 0
    escaped = False
    for ch in latex:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def validate_mcq_explanation_math(explanation: Sequence[Sequence[Any]]) -> None:
    """Validate MathSpan items in MCQ explanation; fail closed with ADE-MCQ-003."""
    for para in explanation:
        for span in para:
            kind = getattr(span, "kind", None)
            if kind != "math":
                continue
            latex = (getattr(span, "latex", "") or "").strip()
            if not latex or not _balanced_braces(latex):
                raise AdeError(
                    AdeFailure.MCQ_BAD_MATH,
                    f"malformed math in MCQ explanation: {latex!r}",
                )


_CHOICE_OPTION_TYPOLOGIES = frozenset({
    "sba",
    "sata",
    "select_n",
    "binary_tf",
    "three_opt_tf",
    "negative_stem",
    "best_answer",
    "complex_k",
    "assertion_reason",
    "statement_pair",
    "multi_statement",
    "data_sufficiency",
    "match_list",
    "extended_match",
})

_ALL_KNOWN_TYPOLOGIES = _CHOICE_OPTION_TYPOLOGIES | frozenset({
    "multiple_tf",
    "matrix_match",
    "matrix_choice",
    "matrix_response",
    "multi_response_group",
    "order_sequence",
    "associate_pair",
    "bowtie",
    "cloze_blank",
    "cloze_dropdown",
    "rationale_pair",
    "highlight_text",
    "numerical_exact",
    "numerical_range",
})


def validate_mcq(block: Any) -> None:
    """Validate an McqNode's parts against R-ADE-MCQ-001 and 28-typology rules."""
    kind = getattr(block, "kind", "single")
    typology = getattr(block, "typology", None)
    spec = getattr(block, "spec", None) or {}
    options = list(getattr(block, "options", []) or [])
    answers = [str(a).strip() for a in (getattr(block, "answers", []) or []) if str(a).strip()]
    explanation = list(getattr(block, "explanation", []) or [])
    q_num = getattr(block, "question_number", "?")

    if typology is not None:
        t_norm = str(typology).strip().lower()
        if t_norm not in _ALL_KNOWN_TYPOLOGIES:
            raise AdeError(AdeFailure.CLS, f"unknown MCQ typology: {typology!r}")
        if t_norm in _CHOICE_OPTION_TYPOLOGIES:
            if len(options) == 0:
                raise AdeError(
                    AdeFailure.MCQ_NO_OPTIONS,
                    f"choice-based MCQ {q_num!r} ({typology}) has no options",
                )
            if len(options) < 2:
                raise AdeError(
                    AdeFailure.MCQ_TOO_FEW_OPTIONS,
                    f"choice-based MCQ {q_num!r} ({typology}) has fewer than 2 options ({len(options)})",
                )
            option_labels = {
                str(getattr(opt, "label", "")).strip().upper()
                for opt in options
                if str(getattr(opt, "label", "")).strip()
            }
            for ans in answers:
                if ans.upper() not in option_labels:
                    raise AdeError(
                        AdeFailure.MCQ_BAD_ANSWER,
                        f"answer label {ans!r} not among option labels {sorted(option_labels)}",
                    )
        if typology == "select_n":
            n_req = spec.get("select_n")
            if n_req is not None and (int(n_req) < 1 or int(n_req) > len(options)):
                raise AdeError(
                    AdeFailure.MCQ_BAD_ANSWER,
                    f"select_n={n_req} out of bounds for {len(options)} options in {q_num!r}",
                )
        if typology in ("assertion_reason", "statement_pair", "data_sufficiency"):
            stmts = spec.get("statements") or []
            if len(stmts) < 2:
                raise AdeError(
                    AdeFailure.MCQ_TOO_FEW_OPTIONS,
                    f"{typology} MCQ {q_num!r} requires at least 2 statements",
                )
        if typology == "numerical_range":
            n_min = spec.get("num_min")
            n_max = spec.get("num_max")
            if n_min is not None and n_max is not None and float(n_min) > float(n_max):
                raise AdeError(
                    AdeFailure.MCQ_BAD_ANSWER,
                    f"numerical_range min ({n_min}) > max ({n_max}) in {q_num!r}",
                )
        if typology == "bowtie":
            bt = spec.get("bowtie") or {}
            if not (bt.get("condition") and bt.get("actions") and bt.get("parameters")):
                raise AdeError(
                    AdeFailure.MCQ_TOO_FEW_OPTIONS,
                    f"bowtie MCQ {q_num!r} requires condition, actions, and parameters pools",
                )
    elif kind in ("single", "multi"):
        if len(options) == 0:
            raise AdeError(
                AdeFailure.MCQ_NO_OPTIONS,
                f"choice-based MCQ {q_num!r} has no options",
            )
        if len(options) < 2:
            raise AdeError(
                AdeFailure.MCQ_TOO_FEW_OPTIONS,
                f"choice-based MCQ {q_num!r} has fewer than 2 options ({len(options)})",
            )
        option_labels = {
            str(getattr(opt, "label", "")).strip().upper()
            for opt in options
            if str(getattr(opt, "label", "")).strip()
        }
        for ans in answers:
            if ans.upper() not in option_labels:
                raise AdeError(
                    AdeFailure.MCQ_BAD_ANSWER,
                    f"answer label {ans!r} not among option labels {sorted(option_labels)}",
                )
    elif kind not in ("numerical", "composite"):
        raise AdeError(AdeFailure.CLS, f"unknown MCQ kind: {kind!r}")

    if explanation:
        validate_mcq_explanation_math(explanation)


def _is_bold_leadin_item(item: Sequence[Any]) -> bool:
    if not item:
        return False
    first = item[0]
    return getattr(first, "kind", None) == "text" and bool(getattr(first, "bold", False))


def classify_ade_block(block: Any) -> Tuple[str, Optional[str]]:
    """Map an IR block 1:1 to `(role, sub_role)` in the closed ADE-1.0.0 role set.

    Unknown block types fail closed with `ADE-CLS-001`.
    """
    btype = getattr(block, "type", None)

    if btype == "title":
        return ("title", getattr(block, "content_type", "section"))

    if btype == "heading":
        level = int(getattr(block, "level", 1))
        if level == 1:
            return ("heading", "heading-1")
        if 2 <= level <= 6:
            return ("subheading", f"heading-{level}")
        raise AdeError(AdeFailure.CLS, f"invalid heading level: {level!r}")

    if btype == "paragraph":
        return ("body", None)

    if btype == "code_block":
        lang = getattr(block, "language", None)
        return ("code-block", str(lang) if lang else None)

    if btype == "list":
        if bool(getattr(block, "ordered", False)):
            return ("list", "list-ordered")
        items = list(getattr(block, "items", []) or [])
        if items and all(_is_bold_leadin_item(it) for it in items):
            return ("list", "list-definition-leadin")
        return ("list", "list-unordered")

    if btype == "table":
        return ("table", None)

    if btype == "mcq":
        validate_mcq(block)
        return ("mcq", str(getattr(block, "kind", "single")))

    if btype == "callout":
        return ("callout", str(getattr(block, "kind", "note")))

    if btype == "source_attribution":
        return ("source-attribution", None)

    if btype == "image":
        return ("figure", None)

    if btype == "stem_plot":
        return ("stem", None)

    if btype == "math_block":
        return ("math-display", None)

    if btype == "promotion":
        return ("promotion", None)

    if btype == "diagnostic":
        return ("callout", "diagnostic")

    raise AdeError(
        AdeFailure.CLS,
        f"unmappable IR block type {btype!r} ({type(block).__name__})",
    )


def classify_ade_document(blocks: Sequence[Any]) -> List[Tuple[str, str, Optional[str]]]:
    """Classify every block in a DocumentIR into `(id, role, sub_role)`."""
    result: List[Tuple[str, str, Optional[str]]] = []
    for blk in blocks:
        role, sub_role = classify_ade_block(blk)
        result.append((str(getattr(blk, "id", "")), role, sub_role))
    return result


def audit_ade_dual_channel(
    expected_ids: Sequence[str],
    probes: Sequence[Any],
    pdf_page_rects: Sequence[Tuple[float, float]],
    geometry: Any,
    *,
    tol_pt: float = 4.0,
) -> None:
    """Cross-check Typst `<probe>` positions against PyMuPDF page rects & PageGeometry.

    Fails closed with `AdeError(AdeFailure.CLS, ...)` if any expected block is
    missing from `<probe>`, lands on a non-existent PDF page, or overflows
    `PageGeometry` trim/usable bounds beyond `tol_pt`.
    """
    by_id = {str(p.get("id", "")): p for p in probes if isinstance(p, dict)}
    for eid in expected_ids:
        if eid not in by_id:
            raise AdeError(AdeFailure.CLS, f"dual-channel: block {eid!r} missing from <probe>")

    trim_w = float(getattr(geometry, "trim_w_pt", geometry["trim_w_pt"] if isinstance(geometry, dict) else 0.0))
    trim_h = float(getattr(geometry, "trim_h_pt", geometry["trim_h_pt"] if isinstance(geometry, dict) else 0.0))
    m_left = float(getattr(geometry, "margin_left_pt", geometry["margin_left_pt"] if isinstance(geometry, dict) else 0.0))
    m_right = float(getattr(geometry, "margin_right_pt", geometry["margin_right_pt"] if isinstance(geometry, dict) else 0.0))
    usable_w = float(getattr(geometry, "usable_w_pt", geometry["usable_w_pt"] if isinstance(geometry, dict) else 0.0))

    for p in probes:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id", ""))
        page_num = int(p.get("page", 0))
        if page_num < 1 or page_num > len(pdf_page_rects):
            raise AdeError(
                AdeFailure.CLS,
                f"dual-channel: probe {pid!r} page {page_num} outside PDF page count {len(pdf_page_rects)}",
            )
        pdf_w, pdf_h = pdf_page_rects[page_num - 1]
        if abs(pdf_w - trim_w) > tol_pt or abs(pdf_h - trim_h) > tol_pt:
            raise AdeError(
                AdeFailure.CLS,
                f"dual-channel: PDF page {page_num} ({pdf_w:.1f}x{pdf_h:.1f}pt) disagrees with PageGeometry ({trim_w:.1f}x{trim_h:.1f}pt)",
            )
        x = float(p.get("x", 0.0))
        w = float(p.get("width_pt", 0.0))
        if x < m_left - tol_pt or (x + w) > (trim_w - m_right + tol_pt) or w > (usable_w + tol_pt):
            raise AdeError(
                AdeFailure.CLS,
                f"dual-channel: probe {pid!r} horizontal span ({x:.1f}+{w:.1f}pt) overflows PageGeometry usable width ({usable_w:.1f}pt)",
            )

