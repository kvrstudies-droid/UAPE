"""P4 tests — Typst emission: typed re-serialization (INV-037), margin exclusivity,
bleed-only-when-positive, numbering patterns, columns block, leading formula."""
from __future__ import annotations

import pytest

from uape_layout.studio.render import _q, emit_typst_source
from uape_layout.studio.state import StudioState, set_path


def _emit(state=None):
    state = state or StudioState()
    resolved = {
        "doc_meta.title": "T", "doc_meta.authors": ["A"], "doc_meta.keywords": ["k"],
        "doc_meta.date": "", "seo.description": "desc",
    }
    return emit_typst_source(state, resolved)


def test_default_emission_compiles():
    typst = pytest.importorskip("typst")
    src = _emit()
    pdf = typst.compile(src.encode())
    assert pdf[:4] == b"%PDF"  # real compiler accepts the emitted source


def test_margin_pair_is_mutually_exclusive():
    src = _emit()
    assert "left:" in src and "right:" in src and "inside:" not in src.split("#set page")[1].split(")")[0]
    s = set_path(StudioState(), "page.facing", True)
    src2 = _emit(s)
    page_line = [l for l in src2.splitlines() if l.startswith("#set page")][0]
    assert "inside:" in page_line and "outside:" in page_line
    assert "left:" not in page_line and "right:" not in page_line
    assert "binding: left" in page_line


def test_bleed_only_when_positive():
    src = _emit()
    assert "bleed:" not in src
    s = set_path(StudioState(), "page.bleed.top", {"value": 3.175, "unit": "mm"})
    src2 = _emit(s)
    assert "bleed: (top: 3.175mm" in src2


def test_numbering_pattern_from_enum():
    s = set_path(StudioState(), "page.numbering.format", "lower_roman")
    src = _emit(s)
    assert 'numbering: "i"' in src
    s2 = set_path(StudioState(), "page.numbering.format", "upper_alpha")
    assert 'numbering: "A"' in _emit(s2)
    s3 = set_path(StudioState(), "page.numbering.format", "none")
    assert "numbering:" not in _emit(s3)


def test_numbering_start_counter_update():
    s = set_path(StudioState(), "page.numbering.start", 3)
    assert "#counter(page).update(2)" in _emit(s)
    assert "#counter(page).update" not in _emit()  # start=1 -> nothing


def test_columns_block_not_page_property():
    s = set_path(StudioState(), "page.columns", 2)
    src = _emit(s)
    assert "#columns(2)[" in src
    page_line = [l for l in src.splitlines() if l.startswith("#set page")][0]
    assert "columns" not in page_line  # NEVER inside #set page


def test_leading_formula():
    src = _emit()  # 11pt at 1.4 -> 4.4pt
    assert "#set par(leading: 4.4pt)" in src
    s = set_path(StudioState(), "typography.line_spacing", 1.0)
    assert "#set par(leading: 0.0pt)" in _emit(s)


def test_custom_media_emits_width_height():
    s = set_path(StudioState(), "page.media", "custom")
    src = _emit(s)
    assert "width: 210mm" in src and "height: 297mm" in src and "paper:" not in src


def test_injection_strings_are_escaped():
    typst = pytest.importorskip("typst")
    evil = 'T") + #[#panic("pwned")] + "\n\\'
    resolved = {"doc_meta.title": evil, "doc_meta.authors": [], "doc_meta.keywords": [],
                "doc_meta.date": "", "seo.description": "#[//markup-injection]"}
    src = emit_typst_source(StudioState(), resolved)
    pdf = typst.compile(src.encode())  # escaping is correct iff the compiler accepts it
    assert pdf[:4] == b"%PDF"
    # operator text is bound via #let (code-mode string) and referenced in markup —
    # never interpolated as markup (markup quotes are smart quotes; #[..] is code)
    assert "#let doc-title = " in src and "#doc-title]]" in src
    assert "#let doc-desc = " in src and "\n#doc-desc" in src
    assert _q(evil).startswith('"') and _q(evil).endswith('"')
    assert '\\"' in _q(evil)
    # trailing backslash cannot escape the closing quote
    assert _q("x\\") == '"x\\\\"'
    assert _q("a\nb") == '"a\\nb"'


def test_emission_deterministic():
    assert _emit() == _emit()


def test_gutter_adds_to_inside_side():
    s = set_path(StudioState(), "page.margin.gutter", {"value": 5.0, "unit": "mm"})
    s = set_path(s, "page.facing", True)
    page_line = [l for l in _emit(s).splitlines() if l.startswith("#set page")][0]
    assert "inside: 25mm" in page_line  # 2cm inside + 5mm gutter
