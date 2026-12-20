"""Phase 5 tests: operator finalization state machine + INV-010 persistence,
legal-transition validation, legacy migration (never auto-accepted), and the
clean/degraded vs finalization independence (document-level clean ≠
element-level finalized).
"""
from __future__ import annotations

import pytest

from uape_layout.import_integrity import FigureRef, analyze_import, derive_source_id
from uape_layout.operator_state import (
    IllegalTransition,
    OperatorState,
    accept,
    finalize,
    finalization_summary,
    ingest_derived,
    migrate_legacy,
    reject,
    transition,
)
from uape_layout.schema import DiagnosticCalloutNode, DocumentManifest, ParagraphNode, TextSpan

SRC = derive_source_id("markdown", b"state-fixture")


def _derived(records_name="Plot!"):
    figs = [FigureRef(element_id="img_0000_aaaaaaaa", declared_name=records_name, lang="fletcher", body="a"),
            FigureRef(element_id="img_0001_bbbbbbbb", declared_name="plot", lang="fletcher", body="b")]
    _, state = analyze_import(figs, SRC)
    return state.records


def test_state_machine_happy_path():
    st = ingest_derived(OperatorState(), _derived())
    rid = next(iter(st.entries))
    assert st.entries[rid].status == "candidate"  # mandatory checkpoint (rule 4)
    st = accept(st, rid)
    assert st.entries[rid].status == "accepted"
    st = finalize(st, rid)
    assert st.entries[rid].status == "published"
    st = transition(st, rid, "archived")
    assert st.entries[rid].status == "archived"
    assert [h[3] for h in st.entries[rid].history] == ["imported", "candidate", "accepted", "published", "archived"]


def test_illegal_transitions_raise_inv010():
    st = ingest_derived(OperatorState(), _derived())
    rid = next(iter(st.entries))
    for bad in ("published", "accepted_too_early_x"):
        with pytest.raises(IllegalTransition):
            transition(st, rid, bad if bad == "published" else "accepted_too_early_x")
    st2 = accept(st, rid)
    with pytest.raises(IllegalTransition):
        transition(st2, rid, "candidate")  # no un-accept
    st3 = reject(st, rid)
    with pytest.raises(IllegalTransition):
        transition(st3, rid, "published")  # rejected never publishes
    st4 = transition(st, rid, "archived")
    with pytest.raises(IllegalTransition):
        transition(st4, rid, "candidate")  # archived is terminal
    with pytest.raises(KeyError):
        transition(st, "nope", "accepted")  # unknown record is KeyError, not a transition issue


def test_inv010_persistence_across_reimport():
    derived = _derived()
    st = ingest_derived(OperatorState(), derived)
    rid = sorted(st.entries)[0]
    st = finalize(accept(st, rid), rid)
    # re-import: same derived records + one NEW one
    figs2 = [FigureRef(element_id="img_0000_aaaaaaaa", declared_name="Plot!", lang="fletcher", body="a"),
             FigureRef(element_id="img_0001_bbbbbbbb", declared_name="plot", lang="fletcher", body="b"),
             FigureRef(element_id="img_0002_cccccccc", declared_name="plot", lang="fletcher", body="c")]
    _, d2 = analyze_import(figs2, SRC)
    st2 = ingest_derived(st, d2.records)
    assert st2.entries[rid].status == "published"  # decision persists (INV-010)
    assert st2.entries[rid].history == st.entries[rid].history  # history untouched
    new_ids = set(st2.entries) - set(st.entries)
    assert new_ids and all(st2.entries[i].status == "candidate" for i in new_ids)  # never auto-accepted
    # a derived record vanishing entirely keeps its operator state (INV-010)
    st3 = ingest_derived(st2, [])
    assert st3.entries[rid].status == "published"


def test_migrate_legacy_explicit_never_auto_accepted():
    st = migrate_legacy({"Fig One!": "fig-one", "plot": "plot"})
    assert len(st.entries) == 2
    for e in st.entries.values():
        assert e.legacy is True
        assert e.status == "candidate"  # explicit legacy candidates (INV-007)
        assert "operator decision required" in e.detail
        assert e.history[0][0] == "migration"
    # sorted determinism
    st2 = migrate_legacy({"plot": "plot", "Fig One!": "fig-one"})
    assert st.canonical_json() == st2.canonical_json()


def test_reimport_determinism_of_operator_state_inv010():
    def build():
        st = ingest_derived(OperatorState(), _derived())
        rid = sorted(st.entries)[0]
        return accept(st, rid, actor="op-x")
    assert build().canonical_json() == build().canonical_json()


def test_clean_degraded_and_finalization_are_independent():
    """Document-level clean/degraded (manifest diagnostics) must NOT be
    collapsed with element-level finalization (operator state)."""
    degraded = DocumentManifest(blocks=[
        DiagnosticCalloutNode(id="d1", source_id="f1", summary="failed", stderr_excerpt="x"),
        ParagraphNode(id="p0", spans=[TextSpan(text="body")]),
    ])
    st = ingest_derived(OperatorState(), _derived())
    rid = sorted(st.entries)[0]
    st_final = finalize(accept(st, rid), rid)
    # operator state carries no document fields; manifest carries no status fields
    assert "blocks" not in st_final.model_dump()
    dumped = degraded.model_dump(mode="json")
    assert not any("status" in (k,) for b in dumped["blocks"] for k in b if k == "status")
    # mutating one leaves the other's serialization untouched
    assert finalization_summary(st_final)["published"] == 1
    assert DocumentManifest.model_validate(dumped).model_dump(mode="json") == dumped
