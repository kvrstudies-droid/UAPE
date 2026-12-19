"""Layout non-convergence detection controls (ADR-0007 probe P5 / Gap C).

Typst exits 0 and returns a PDF when layout does not converge — the exit
code is BLIND (proven here). Detection MUST go through the warning text
via `typst_preflight`'s fail-on-warnings path (R-VCC-7.1), with the
dedicated issue code `typst/layout-nonconvergence` matching both the
pinned 0.15.2 wording and the older issue wording (#6175).

The repro below is the official pattern from Typst's own test suite
(`tests/suite/introspection/convergence.typ` + `switch.typ`): a context
counter that changes its own output across layout attempts.
"""

from __future__ import annotations

from types import SimpleNamespace

from uape_layout.typst_preflight import (
    audit_typst_warnings,
    compile_typst_source,
)

# Official non-convergence generator (typst tests/suite/introspection).
_SWITCH = """
#let switch(f) = context {
  let c = counter(metadata.where(value: here()))
  let i = c.final().first()
  let n = i + 1
  c.update(if n < 5 { i + 1 } else { i })
  context f(n)
}
"""

NONCONVERGENCE_SOURCE = f"""
#set page(width: 150pt, height: 120pt, margin: 5pt)
{_SWITCH}
#show strong: none
= Real <real>
#context {{
  let elems = query(heading)
  let count = elems.len()
  count * [= Fake <fake>]
}}
""".encode("utf-8")


def test_nonconvergence_warning_detected_and_gate_fails():
    """Positive control: the real repro MUST fail `compile_typst_source`
    with the dedicated `typst/layout-nonconvergence` issue — never a
    silent pass through the exit-code path."""
    try:
        compile_typst_source(
            NONCONVERGENCE_SOURCE, font_paths=["fonts"], ignore_system_fonts=True
        )
    except RuntimeError as exc:
        text = str(exc)
        assert "typst/layout-nonconvergence" in text, text
        assert "did not converge" in text.lower(), text
    else:
        raise AssertionError(
            "non-converging document passed the preflight gate (silent pass)"
        )


def test_nonconvergence_exit_code_is_blind():
    """The plain compile path returns a PDF with no exception — the exact
    blindness that makes warning-text detection mandatory (ADR-0007 P5)."""
    import typst

    pdf = typst.compile(
        NONCONVERGENCE_SOURCE,
        format="pdf",
        font_paths=["fonts"],
        ignore_system_fonts=True,
    )
    assert pdf.startswith(b"%PDF"), "expected a returned PDF, not an error"


def test_nonconvergence_matches_both_spellings():
    """The 0.15.2 wording AND the older issue wording (#6175) MUST map to
    the dedicated code; unrelated warnings stay generic."""
    old_text = "layout did not converge within 5 attempts"
    new_text = "document did not converge within five attempts"
    hint = "number of heading elements did not stabilize"

    for message in (old_text, new_text):
        issues = audit_typst_warnings([SimpleNamespace(message=message)])
        assert len(issues) == 1
        assert issues[0].code == "typst/layout-nonconvergence", issues[0]
        assert issues[0].severity == "error"

    generic = audit_typst_warnings([SimpleNamespace(message=hint)])
    assert generic and generic[0].code == "typst/warning"


def test_nonconvergence_clean_document_passes():
    """Negative control: a clean document raises no preflight issues at
    all (no false non-convergence)."""
    issues = audit_typst_warnings([])
    assert issues == []
    pdf_bytes, issues = compile_typst_source(
        "Hello clean document.", font_paths=["fonts"], ignore_system_fonts=True
    )
    assert pdf_bytes.startswith(b"%PDF")
    assert issues == []
