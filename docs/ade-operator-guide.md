# ADE-1.0.0 Operator Guide — Fail-Closed Ingestion (`ade_typed=True`)

**Authority:** `docs/adr-0016-automatic-design-engine.md` (ADR-0016) · `contracts/design-engine-1.0.0.md`
**Tracking:** Issue #78 (F5)

## 1. Opt-In vs. Default Ingestion Behavior

- **Default (`ade_typed=False`):** `parse_markdown_to_ir(markdown_text)` preserves pre-ADE behavior and emits only legacy IR node types (`heading`, `paragraph`, `list`, `table`, `image`, `stem_plot`, `diagnostic`). A stray `[Q1.]` paragraph is parsed as an ordinary `ParagraphNode`.
- **Opt-In (`ade_typed=True`):** `parse_markdown_to_ir(markdown_text, ade_typed=True)` promotes `[Q<n>.]` blocks into typed `McqNode`s and runs `validate_mcq()` **at parse/ingestion time** (fail-closed).

## 2. Parse-Time MCQ Failure Modes (`ADE-MCQ-001`…`004`)

| Code | Trigger Condition | Exact Error Message Pattern |
|---|---|---|
| `ADE-MCQ-001` | Choice-based `[Q<n>.]` stem with zero options (including a stray `[Q1.]` paragraph) | `ADE-MCQ-001: choice-based MCQ 'Q1' has no options` |
| `ADE-MCQ-002` | Answer label in `Ans:` not present among parsed option labels | `ADE-MCQ-002: answer label 'E' not among option labels ['A', 'B', 'C', 'D']` |
| `ADE-MCQ-003` | Malformed LaTeX (unbalanced braces or empty math) in explanation | `ADE-MCQ-003: malformed math in MCQ explanation: ...` |
| `ADE-MCQ-004` | Choice-based MCQ with fewer than 2 options | `ADE-MCQ-004: choice-based MCQ 'Q1' has fewer than 2 options (1)` |

**Numerical exemption:** A `[Q<n>.]` stem followed by `Ans: 42.5` (a single numeric value, with zero options) is classified as `kind="numerical"` and is **valid** (exempt from `ADE-MCQ-001` and `ADE-MCQ-004`).

## 3. Minimal Reproduction (Stray `[Q1.]` → `ADE-MCQ-001`)

```python
from uape_layout.design_engine import AdeError, AdeFailure
from uape_layout.parsers.markdown_parser import parse_markdown_to_ir

stray_mcq = "[Q1.] This paragraph opens with a question tag but has no options.\n"

# Default path: succeeds as a ParagraphNode (pre-ADE compatible)
legacy_ir = parse_markdown_to_ir(stray_mcq, ade_typed=False)
assert legacy_ir[0].type == "paragraph"

# ADE opt-in path: fails closed at ingestion with ADE-MCQ-001
try:
    parse_markdown_to_ir(stray_mcq, ade_typed=True)
except AdeError as exc:
    assert exc.code == AdeFailure.MCQ_NO_OPTIONS
    print(exc)  # ADE-MCQ-001: choice-based MCQ 'Q1' has no options
```

## 4. Operator Remediation

When an external LLM submission fails ingestion under `ade_typed=True` with `ADE-MCQ-001`:
1. If it is a choice-based question, add at least two options (`- A) ...`, `- B) ...`) and an `Ans:` line.
2. If it is a numerical question, add a numeric `Ans: <number>` paragraph directly after the stem.
3. If it is ordinary prose that accidentally starts with `[Q1.]`, rephrase or remove the bracketed tag (CWC §4 reserves `[Q<n>.]` exclusively for assessment stems).
