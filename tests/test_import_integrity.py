"""PR-A tests: figure collision handling, duplicate detection, resolution
records, source-ID tagging, and re-import determinism (INV-006 + INV-009).
"""
from __future__ import annotations

from uape_layout.import_integrity import (
    FigureRef,
    ImportState,
    analyze_import,
    assert_no_silent_deletion,
    content_hash,
    derive_source_id,
    slugify_name,
)

SRC = derive_source_id("markdown", b"# demo\n")


def _figs(*specs):
    out = []
    for i, (name, lang, body) in enumerate(specs):
        out.append(FigureRef(element_id=f"img_{i:04d}_deadbeef", declared_name=name, lang=lang, body=body))
    return out


def test_slugify_deterministic_and_normalized():
    assert slugify_name("fig-1") == "fig-1"
    assert slugify_name("Fig One!") == "fig-one"
    assert slugify_name("  ") == "unnamed"


def test_unique_clean_names_produce_zero_records():
    figs = _figs(("alpha", "fletcher", "a"), ("beta", "fletcher", "b"))
    mapping, state = analyze_import(figs, SRC)
    assert mapping == {"img_0000_deadbeef": "alpha", "img_0001_deadbeef": "beta"}
    assert state.records == []
    assert state.canonical_map == {"alpha": "alpha", "beta": "beta"}


def test_collision_gets_deterministic_suffixes():
    figs = _figs(("plot", "vega-lite", "{}"), ("plot", "vega-lite", '{"x": 1}'), ("plot", "vega-lite", '{"x": 2}'))
    mapping, state = analyze_import(figs, SRC)
    assert [mapping[f.element_id] for f in figs] == ["plot", "plot-2", "plot-3"]
    renames = [r for r in state.records if r.kind == "rename"]
    assert [(r.source_name, r.canonical_id) for r in renames] == [("plot", "plot-2"), ("plot", "plot-3")]
    assert all(r.status == "candidate" for r in renames)  # rule 4: never skip candidate status


def test_collision_with_literal_suffixed_name_is_stable():
    # 'plot-2' declared explicitly BEFORE the second 'plot' must keep its name
    figs = _figs(("plot", "fletcher", "a"), ("plot-2", "fletcher", "b"), ("plot", "fletcher", "c"))
    mapping, state = analyze_import(figs, SRC)
    assert mapping[figs[0].element_id] == "plot"
    assert mapping[figs[1].element_id] == "plot-2"
    assert mapping[figs[2].element_id] == "plot-3"  # plot-2 is taken
    assert ("plot-2" in [r.canonical_id for r in state.records]) is False


def test_normalization_is_recorded_rename():
    figs = _figs(("Fig One!", "fletcher", "a"),)
    mapping, state = analyze_import(figs, SRC)
    assert mapping[figs[0].element_id] == "fig-one"
    renames = [r for r in state.records if r.kind == "rename"]
    assert renames and renames[0].source_name == "Fig One!" and renames[0].canonical_id == "fig-one"
    assert renames[0].status == "candidate"


def test_duplicate_hash_detected_never_merged():
    figs = _figs(("a", "python-stem", "print(1)"), ("b", "python-stem", "print(1)"), ("c", "python-stem", "print(2)"))
    mapping, state = analyze_import(figs, SRC)
    dups = [r for r in state.records if r.kind == "duplicate"]
    assert len(dups) == 1
    assert dups[0].canonical_id == "b"  # the repeat occurrence
    assert "a" in dups[0].detail  # points at the first occurrence
    assert dups[0].status == "candidate"  # rule 4: never auto-merge
    assert dups[0].content_hash == content_hash("python-stem", "print(1)")
    # both figures still exist separately — nothing merged away
    assert set(mapping) == {f.element_id for f in figs}


def test_nameless_figures_keep_generated_identity():
    figs = _figs((None, "python-stem", "x = 1"), (None, "python-stem", "y = 2"))
    mapping, state = analyze_import(figs, SRC)
    assert mapping == {"img_0000_deadbeef": "img_0000_deadbeef", "img_0001_deadbeef": "img_0001_deadbeef"}
    assert state.records == []


def test_source_tagging_covers_every_element():
    figs = _figs(("a", "fletcher", "1"), (None, "python-stem", "2"))
    _, state = analyze_import(figs, SRC)
    assert state.element_sources == {"img_0000_deadbeef": SRC, "img_0001_deadbeef": SRC}


def test_source_id_deterministic_and_content_sensitive():
    assert derive_source_id("markdown", b"x") == derive_source_id("markdown", b"x")
    assert derive_source_id("markdown", b"x") != derive_source_id("markdown", b"y")
    assert derive_source_id("markdown", b"x") != derive_source_id("docx", b"x")


def test_reimport_determinism_byte_identical():
    """INV-009: same import -> same canonical IDs -> same records (bytes)."""
    figs = _figs(("Plot!", "vega-lite", '{"a": 1}'), ("plot", "vega-lite", '{"b": 2}'),
                 ("plot", "vega-lite", '{"b": 2}'), (None, "python-stem", "z = 9"))
    _, state_a = analyze_import(figs, SRC)
    _, state_b = analyze_import([f.model_copy() for f in figs], SRC)
    assert state_a.canonical_json() == state_b.canonical_json()
    # and a different import must differ
    other = analyze_import(_figs(("other", "fletcher", "q")), derive_source_id("markdown", b"# other"))[1]
    assert other.canonical_json() != state_a.canonical_json()


def test_inv006_no_silent_deletion_property():
    figs = _figs(("Plot!", "fletcher", "a"), ("plot", "fletcher", "b"), ("plot", "fletcher", "b"))
    _, state = analyze_import(figs, SRC)
    assert_no_silent_deletion(figs, state)  # raises if any divergence lacks a record

    # negative: strip the rename records -> must raise
    broken = state.model_copy(update={"records": [r for r in state.records if r.kind != "rename"]})
    try:
        assert_no_silent_deletion(figs, broken)
    except AssertionError as exc:
        assert "INV-006 violated" in str(exc)
    else:
        raise AssertionError("expected INV-006 assertion to fire")

    # negative: drop an element -> must raise
    broken2 = state.model_copy(update={"element_canonical": {k: v for k, v in state.element_canonical.items()
                                                            if k != figs[2].element_id}})
    try:
        assert_no_silent_deletion(figs, broken2)
    except AssertionError as exc:
        assert "without a removal record" in str(exc)
    else:
        raise AssertionError("expected INV-006 assertion to fire")


def test_records_are_deterministic_models():
    _, s1 = analyze_import(_figs(("a b", "fletcher", "1"), ("a-b", "fletcher", "2")), SRC)
    _, s2 = analyze_import(_figs(("a b", "fletcher", "1"), ("a-b", "fletcher", "2")), SRC)
    assert [r.model_dump() for r in s1.records] == [r.model_dump() for r in s2.records]
    ids = [r.record_id for r in s1.records]
    assert len(ids) == len(set(ids))
