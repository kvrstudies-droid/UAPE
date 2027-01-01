"""Stage-2 Deterministic MCQ Option Rotation, Permutation & Post-Generation Validation Engine.

Implements the two-stage MCQ production architecture:
- Stage 1 (Author / External LLM): factual stem, canonical correct answer, plausible distractors.
- Stage 2 (This module): balanced non-cyclic A/B/C/D answer-position allocation,
  typology-aware option permutation, answer-key synchronization, and batch-level validation.

Opt-in only: default UAPE rendering does not invoke rotation, preserving 100% byte-identity.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from uape_layout.schema import BaseBlock, McqNode, McqOption, TextSpan

DEFAULT_OPTION_LABELS: Tuple[str, ...] = ("A", "B", "C", "D")

_FIXED_RUBRIC_TYPOLOGIES = frozenset({
    "binary_tf",
    "three_opt_tf",
    "assertion_reason",
    "data_sufficiency",
})

_ANCHOR_PHRASE_RE = re.compile(
    r"\b(?:all\s+of\s+the\s+above|none\s+of\s+the\s+above|both\s+[a-d]\s+and\s+[a-d]|neither\s+[a-d]\s+nor\s+[a-d])\b"
    r"|(?:పైవన్నీ|పైవేవీ\s+కావు|ఏదీ\s+కాదు|పై\s+రెండూ)",
    re.IGNORECASE,
)

_PURE_NUMBER_RE = re.compile(r"^\s*[-+]?\d+(?:\.\d+)?(?:\s*[%°]?)\s*$")
_MATCH_PAIR_RE = re.compile(r"([0-9]+)\s*[-–:]\s*([a-zA-Z0-9]+)")
_SEQ_TOKEN_RE = re.compile(r"\s*(?:→|->|=>|,)\s*")


@dataclass(frozen=True)
class BatchValidationReport:
    ok: bool
    total_mcqs: int
    rotated_count: int
    preserved_count: int
    position_counts: Dict[str, int]
    max_consecutive_run: int
    has_predictable_cycle: bool
    item_errors: List[str] = field(default_factory=list)
    batch_warnings: List[str] = field(default_factory=list)


def _spans_text(spans: Sequence[Any]) -> str:
    parts: List[str] = []
    for sp in spans:
        if hasattr(sp, "text"):
            parts.append(str(sp.text))
        elif hasattr(sp, "latex"):
            parts.append(str(sp.latex))
        elif isinstance(sp, dict):
            parts.append(str(sp.get("text") or sp.get("latex") or ""))
    return "".join(parts).strip()


def _is_monotone_numeric_options(options: Sequence[McqOption]) -> bool:
    nums: List[float] = []
    for opt in options:
        txt = _spans_text(opt.content)
        m = _PURE_NUMBER_RE.match(txt)
        if not m:
            return False
        raw = re.sub(r"[%°\s]", "", txt)
        try:
            nums.append(float(raw))
        except ValueError:
            return False
    if len(nums) < 2:
        return False
    is_asc = all(nums[i] <= nums[i + 1] for i in range(len(nums) - 1))
    is_desc = all(nums[i] >= nums[i + 1] for i in range(len(nums) - 1))
    return is_asc or is_desc


def _has_anchor_option(options: Sequence[McqOption]) -> bool:
    return any(_ANCHOR_PHRASE_RE.search(_spans_text(opt.content)) for opt in options)


def classify_rotation_policy(mcq: McqNode) -> str:
    """Return 'rotate', 'preserve_order', or 'skip' based on MCQ typology & option structure."""
    if mcq.kind != "single" or len(mcq.options) < 2 or len(mcq.answers) != 1:
        return "skip"
    typ = (mcq.typology or "").strip().lower()
    if typ in _FIXED_RUBRIC_TYPOLOGIES:
        return "preserve_order"
    if _is_monotone_numeric_options(mcq.options):
        return "preserve_order"
    if _has_anchor_option(mcq.options):
        return "preserve_order"
    return "rotate"


def validate_match_options(options: Sequence[McqOption]) -> List[str]:
    """Validate coded Match-the-Following options (e.g. '1-b, 2-c, 3-a, 4-d')."""
    errors: List[str] = []
    seen_codes: set[Tuple[Tuple[str, str], ...]] = set()
    ref_left: Optional[Tuple[str, ...]] = None
    ref_right: Optional[Tuple[str, ...]] = None
    for opt in options:
        txt = _spans_text(opt.content)
        pairs = _MATCH_PAIR_RE.findall(txt)
        if not pairs:
            continue
        lefts = tuple(sorted(p[0] for p in pairs))
        rights = tuple(sorted(p[1].lower() for p in pairs))
        if len(set(lefts)) != len(lefts):
            errors.append(f"Option {opt.label}: duplicate List-I key in {txt!r}")
        if len(set(rights)) != len(rights):
            errors.append(f"Option {opt.label}: duplicate List-II key in {txt!r}")
        if ref_left is None:
            ref_left, ref_right = lefts, rights
        else:
            if lefts != ref_left or rights != ref_right:
                errors.append(f"Option {opt.label}: inconsistent pairing domain in {txt!r}")
        sig = tuple(sorted((p[0], p[1].lower()) for p in pairs))
        if sig in seen_codes:
            errors.append(f"Option {opt.label}: duplicate coded mapping {txt!r}")
        seen_codes.add(sig)
    return errors


def validate_sequence_options(options: Sequence[McqOption]) -> List[str]:
    """Validate coded Chronological/Sequence options (e.g. '3 -> 2 -> 4 -> 1')."""
    errors: List[str] = []
    seen_seqs: set[Tuple[str, ...]] = set()
    ref_set: Optional[Tuple[str, ...]] = None
    for opt in options:
        txt = _spans_text(opt.content)
        tokens = [t.strip() for t in _SEQ_TOKEN_RE.split(txt) if t.strip()]
        if len(tokens) < 2:
            continue
        if len(set(tokens)) != len(tokens):
            errors.append(f"Option {opt.label}: duplicate element in sequence {txt!r}")
        sig = tuple(tokens)
        if sig in seen_seqs:
            errors.append(f"Option {opt.label}: duplicate sequence {txt!r}")
        seen_seqs.add(sig)
        sorted_tokens = tuple(sorted(tokens))
        if ref_set is None:
            ref_set = sorted_tokens
        elif sorted_tokens != ref_set:
            errors.append(f"Option {opt.label}: sequence element set mismatch in {txt!r}")
    return errors


def validate_mcq_item(mcq: McqNode) -> List[str]:
    """Run post-generation structural validation on a single McqNode."""
    errors: List[str] = []
    q = mcq.question_number
    if mcq.options:
        texts = [_spans_text(o.content) for o in mcq.options]
        if any(not t for t in texts):
            errors.append(f"{q}: empty option text detected")
        if len(set(t.lower() for t in texts)) != len(texts):
            errors.append(f"{q}: duplicate option text detected")
        labels = [o.label.strip().upper() for o in mcq.options]
        if len(set(labels)) != len(labels):
            errors.append(f"{q}: duplicate option label detected")
        for ans in mcq.answers:
            if ans.strip().upper() not in set(labels):
                errors.append(f"{q}: answer {ans!r} not in option labels {labels}")
    typ = (mcq.typology or "").strip().lower()
    if typ == "match_list":
        errors.extend(f"{q}: {e}" for e in validate_match_options(mcq.options))
    elif typ == "order_sequence" and mcq.options:
        errors.extend(f"{q}: {e}" for e in validate_sequence_options(mcq.options))
    return errors


def _max_consecutive_run(seq: Sequence[str]) -> int:
    if not seq:
        return 0
    best = 1
    cur = 1
    for i in range(1, len(seq)):
        if seq[i] == seq[i - 1]:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 1
    return best


def _has_predictable_cycle(seq: Sequence[str], labels: Tuple[str, ...] = DEFAULT_OPTION_LABELS) -> bool:
    if len(seq) < len(labels):
        return False
    fwd = list(labels)
    rev = list(reversed(labels))
    for i in range(len(seq) - len(labels) + 1):
        window = list(seq[i : i + len(labels)])
        if window == fwd or window == rev:
            # Check if the cycle repeats beyond one window
            if i + len(labels) < len(seq) and seq[i + len(labels)] == window[0]:
                return True
    return False


def allocate_answer_positions(
    n_items: int,
    labels: Tuple[str, ...] = DEFAULT_OPTION_LABELS,
    *,
    seed: int = 42,
) -> List[str]:
    """Allocate balanced, non-cyclic, reproducible answer-key positions across n_items."""
    if n_items <= 0:
        return []
    k = len(labels)
    rng = random.Random(seed)
    base, rem = divmod(n_items, k)
    pool: List[str] = []
    for lbl in labels:
        pool.extend([lbl] * base)
    if rem:
        extra = list(labels)
        rng.shuffle(extra)
        pool.extend(extra[:rem])

    best = list(pool)
    for _ in range(64):
        cand = list(pool)
        rng.shuffle(cand)
        if _max_consecutive_run(cand) <= 2 and not _has_predictable_cycle(cand, labels):
            return cand
        if _max_consecutive_run(cand) < _max_consecutive_run(best):
            best = cand
    return best


def _permute_mcq_to_target(
    mcq: McqNode,
    target_label: str,
    rng: random.Random,
) -> McqNode:
    """Permute options so the canonical correct answer moves to target_label and sync answers."""
    labels = [o.label.strip().upper() for o in mcq.options]
    if target_label.upper() not in labels or len(mcq.answers) != 1:
        return mcq
    cur_ans = mcq.answers[0].strip().upper()
    if cur_ans not in labels:
        return mcq

    correct_opt = next(o for o in mcq.options if o.label.strip().upper() == cur_ans)
    distractors = [o for o in mcq.options if o.label.strip().upper() != cur_ans]
    rng.shuffle(distractors)

    new_options: List[McqOption] = []
    d_idx = 0
    for orig_opt in mcq.options:
        lbl = orig_opt.label
        if lbl.strip().upper() == target_label.upper():
            new_options.append(McqOption(label=lbl, content=list(correct_opt.content)))
        else:
            new_options.append(McqOption(label=lbl, content=list(distractors[d_idx].content)))
            d_idx += 1

    new_answers = [
        next(o.label for o in new_options if o.label.strip().upper() == target_label.upper())
    ]
    return mcq.model_copy(update={"options": new_options, "answers": new_answers})


def rotate_and_validate_mcqs(
    blocks: Sequence[BaseBlock],
    *,
    seed: int = 42,
) -> Tuple[List[BaseBlock], BatchValidationReport]:
    """Run Stage-2 balanced rotation and post-generation validation over DocumentIR blocks."""
    rng = random.Random(seed)
    mcqs = [b for b in blocks if isinstance(b, McqNode)]
    rotatable_indices = [
        idx for idx, b in enumerate(blocks)
        if isinstance(b, McqNode) and classify_rotation_policy(b) == "rotate"
    ]

    # Allocate balanced target positions for rotatable 4-option MCQs
    four_opt_indices = [
        idx for idx in rotatable_indices
        if tuple(o.label.strip().upper() for o in blocks[idx].options) == DEFAULT_OPTION_LABELS  # type: ignore[attr-defined]
    ]
    targets = allocate_answer_positions(len(four_opt_indices), DEFAULT_OPTION_LABELS, seed=seed)
    target_map = dict(zip(four_opt_indices, targets))

    out: List[BaseBlock] = []
    rotated_count = 0
    preserved_count = 0
    item_errors: List[str] = []
    ans_sequence: List[str] = []
    position_counts: Dict[str, int] = {}

    for idx, blk in enumerate(blocks):
        if not isinstance(blk, McqNode):
            out.append(blk)
            continue

        policy = classify_rotation_policy(blk)
        if idx in target_map:
            updated = _permute_mcq_to_target(blk, target_map[idx], rng)
            rotated_count += 1
        elif policy == "rotate":
            # Non-standard label set (e.g. 3 or 5 options): uniform seeded choice
            lbls = [o.label for o in blk.options]
            updated = _permute_mcq_to_target(blk, rng.choice(lbls), rng)
            rotated_count += 1
        else:
            updated = blk
            preserved_count += 1

        errs = validate_mcq_item(updated)
        item_errors.extend(errs)
        if updated.kind == "single" and len(updated.answers) == 1:
            ans_lbl = updated.answers[0].strip().upper()
            ans_sequence.append(ans_lbl)
            position_counts[ans_lbl] = position_counts.get(ans_lbl, 0) + 1
        out.append(updated)

    max_run = _max_consecutive_run(ans_sequence)
    has_cycle = _has_predictable_cycle(ans_sequence)
    warnings: List[str] = []
    if len(ans_sequence) >= 8 and max_run > 3:
        warnings.append(f"Consecutive identical answer run of {max_run} exceeds threshold 3")
    if has_cycle:
        warnings.append("Predictable cyclical answer-position pattern detected")

    report = BatchValidationReport(
        ok=(len(item_errors) == 0),
        total_mcqs=len(mcqs),
        rotated_count=rotated_count,
        preserved_count=preserved_count,
        position_counts=position_counts,
        max_consecutive_run=max_run,
        has_predictable_cycle=has_cycle,
        item_errors=item_errors,
        batch_warnings=warnings,
    )
    return out, report
