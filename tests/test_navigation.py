"""PR-C tests: TOC + in-page navigation — hierarchy, stable anchors (INV-009
extended to anchors), collision suffixes + rename records (INV-006), operator
depth/visibility controls, broken-reference detection, a11y criteria.
"""
from __future__ import annotations

from uape_layout.import_integrity import FigureRef, analyze_import, derive_source_id
from uape_layout.navigation import a11y_report, build_navigation
from uape_layout.schema import DocumentManifest, HeadingNode, ImageNode, ParagraphNode, TextSpan

SRC = derive_source_id("markdown", b"nav-fixture")


def _doc(*blocks):
    return DocumentManifest(blocks=list(blocks))


def _h(level, text, block_id):
    return HeadingNode(id=block_id, level=level, spans=[TextSpan(text=text)])


def test_hierarchy_builds_nested_toc():
    m = _doc(_h(1, "Chapter", "h0"), _h(2, "Section A", "h1"), _h(3, "Deep", "h2"), _h(2, "Section B", "h3"))
    nav = build_navigation(m, SRC)
    assert [e.anchor for e in nav.toc] == ["chapter"]
    ch = nav.toc[0]
    assert [e.anchor for e in ch.children] == ["section-a", "section-b"]
    assert [e.anchor for e in ch.children[0].children] == ["deep"]


def test_duplicate_headings_get_suffixes_and_records_inv006():
    m = _doc(_h(2, "plot", "h0"), _h(2, "plot", "h1"), _h(2, "plot", "h2"))
    nav = build_navigation(m, SRC)
    assert [nav.anchors[b] for b in ("h0", "h1", "h2")] == ["plot", "plot-2", "plot-3"]
    renames = [r for r in nav.records if r.kind == "rename"]
    assert [(r.canonical_id) for r in renames] == ["plot-2", "plot-3"]
    assert all(r.status == "candidate" for r in renames)  # rule 4: nav renames need candidate status


def test_reimport_determinism_inv009_extended_to_anchors():
    def build():
        return _doc(_h(1, "Overview!", "h0"), _h(2, "Data Flow", "h1"), _h(2, "data flow", "h2"),
                    ParagraphNode(id="p0", spans=[TextSpan(text="x", link="#data-flow-2")]))
    n1 = build_navigation(build(), SRC)
    n2 = build_navigation(build(), SRC)
    assert n1.canonical_json() == n2.canonical_json()
    other = build_navigation(_doc(_h(1, "Different", "h0")), SRC)
    assert other.canonical_json() != n1.canonical_json()


def test_anchor_resolution_after_collision_resolution():
    # figure collision resolved by PR-A -> figure anchors reference canonical IDs
    figs = [FigureRef(element_id="img_0000_aaaaaaaa", declared_name="plot", lang="fletcher", body="a"),
            FigureRef(element_id="img_0001_bbbbbbbb", declared_name="plot", lang="fletcher", body="b")]
    _, state = analyze_import(figs, SRC)
    m = _doc(
        _h(1, "Figures", "h0"),
        ImageNode(id="img_0000_aaaaaaaa", asset_rel_path="data:x", alt_text="a"),
        ImageNode(id="img_0001_bbbbbbbb", asset_rel_path="data:y", alt_text="b"),
        ParagraphNode(id="p0", spans=[TextSpan(text="see", link="#fig-plot-2"),
                                      TextSpan(text="and", link="#figures")]),
    )
    nav = build_navigation(m, SRC, figure_canonical=state.element_canonical, include_figures=True)
    assert nav.anchors["img_0001_bbbbbbbb"] == "fig-plot-2"  # suffixed canonical
    assert nav.anchors["img_0000_aaaaaaaa"] == "fig-plot"
    assert nav.broken_references == []  # both refs resolve
    fig_entries = [e for e in nav.toc[0].children if e.figure_canonical]
    assert {e.anchor for e in fig_entries} == {"fig-plot", "fig-plot-2"}


def test_broken_reference_detected():
    m = _doc(_h(1, "Here", "h0"),
             ParagraphNode(id="p0", spans=[TextSpan(text="gone", link="#missing-section")]))
    nav = build_navigation(m, SRC)
    assert nav.broken_references == [{"block_id": "p0", "reference": "#missing-section", "anchor_text": "gone"}]


def test_normalization_alias_resolves_raw_form():
    m = _doc(_h(1, "Fig One!", "h0"),
             ParagraphNode(id="p0", spans=[TextSpan(text="x", link="#Fig One!")]))
    nav = build_navigation(m, SRC)
    assert nav.anchors["h0"] == "fig-one"
    assert nav.anchor_aliases == {"Fig One!": "fig-one"}
    assert nav.broken_references == []  # raw form resolves via alias


def test_operator_depth_and_visibility_controls_are_not_deletion():
    m = _doc(_h(1, "ch", "h0"), _h(2, "sec", "h1"), _h(3, "deep", "h2"))
    nav_depth = build_navigation(m, SRC, max_depth=2)
    assert [e.anchor for e in nav_depth.toc[0].children] == ["sec"]
    assert nav_depth.records == []  # config exclusion is NOT deletion -> no records (INV-006 boundary)
    nav_vis = build_navigation(m, SRC, include_levels={1, 3})
    assert [e.anchor for e in nav_vis.toc] == ["ch"]
    assert [e.anchor for e in nav_vis.toc[0].children] == ["deep"]  # level-3 kept, level-2 hidden
    assert nav_vis.records == []


def test_empty_heading_gets_untitled_and_record():
    m = _doc(_h(1, "", "h0"), _h(1, "", "h1"))
    nav = build_navigation(m, SRC)
    assert nav.anchors["h0"] == "untitled"
    assert nav.anchors["h1"] == "untitled-2"
    assert len([r for r in nav.records if r.kind == "rename"]) == 2


def test_a11y_report_passes_on_clean_doc():
    m = _doc(_h(1, "Chapter", "h0"), _h(2, "Section", "h1"),
             ImageNode(id="img_0000_aaaaaaaa", asset_rel_path="data:x", alt_text="a diagram"))
    nav = build_navigation(m, SRC)
    rep = a11y_report(nav, m)
    assert rep.passed and rep.issues == []


def test_a11y_report_flags_skips_empty_text_and_missing_alt():
    m = _doc(_h(1, "Chapter", "h0"), _h(3, "Skipped", "h1"), _h(2, "(untitled)", "h2"),
             ImageNode(id="img_0000_aaaaaaaa", asset_rel_path="data:x", alt_text=""))
    nav = build_navigation(m, SRC)
    rep = a11y_report(nav, m)
    assert not rep.passed
    assert not rep.no_level_skips and not rep.figure_alt_present
    assert any("level skip" in i for i in rep.issues)
    assert any("alt text" in i for i in rep.issues)
