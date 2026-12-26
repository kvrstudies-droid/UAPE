"""Follow-ups found while re-reviewing PR #68 against issue #53.

Two gaps in the #53 fixes, each reproduced before fixing (TDD):

* ``_leaf_pages`` treated a /Pages node whose /Kids array is empty (or holds
  no valid references) as a leaf page and stamped /BleedBox onto it — the
  same intermediate-node bug class the tree walk was written to remove.
* the printed-text floor compared only the width axis, but master.typ
  re-draws an inline SVG at ``max-figure-height`` (250pt) when the canvas is
  taller, shrinking labels by the height ratio: a 440x1500 canvas passed the
  width check at ~8pt while actually printing at ~1.4pt.

2026-12-26 owner hardening round (the item parked at the #68 merge):
``_match_dict`` truncated a dictionary whose last value is a bare hex string
(``/K<AB>>>``) one ``>`` short; it now tracks hex-string literals.

2026-12-26 CI round: the composed nested fixture below was authored one
``>`` short (hex close + inner ``>>`` + outer ``>>`` need five ``>`` after
``FF``, not four) — the parser's fail-closed ``ValueError`` was correct, so
the fixture was corrected and the malformed form is now pinned as a
fail-closed guard instead.
"""
import json
import re

import pytest

from uape_layout.pdf_bleedbox import _match_dict, insert_bleedbox


def _synthetic_pdf(bodies):
    """Build a minimal structural PDF from flat object bodies (no streams/xref
    streams): objects numbered 1..N, the last of which is the catalog."""
    pdf, offsets = b"%PDF-1.7\n", []
    for number, body in enumerate(bodies, start=1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = b"xref\n0 %d\n0000000000 65535 f\r\n" % (len(bodies) + 1)
    table += b"".join(b"%010d 00000 n\r\n" % offset for offset in offsets)
    pdf += table + b"trailer\n<</Size %d/Root %d 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (
        len(bodies) + 1, len(bodies), len(pdf)
    )
    return pdf


def _page_object_bytes(out: bytes, num: int) -> bytes:
    """The latest definition of one object's dictionary (last-wins scan)."""
    dicts = []
    for m in re.finditer(rb"(?m)^(\d+) (\d+) obj$", out):
        if int(m.group(1)) == num:
            try:
                dicts.append(_match_dict(out, m.end())[0])
            except ValueError:
                continue
    assert dicts, f"page object {num} not found in output"
    return dicts[-1]


def test_empty_kids_intermediate_node_fails_closed():
    """A /Pages node with an empty /Kids array is a tree node, not a leaf
    page: fail closed instead of stamping /BleedBox on a non-page object."""
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Pages/MediaBox[0 0 10 10]/Kids[]/Count 0>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    with pytest.raises(ValueError, match="empty /Kids"):
        insert_bleedbox(_synthetic_pdf(bodies))


def test_junk_kids_intermediate_node_fails_closed():
    """A /Kids array holding no valid references is not a leaf page either."""
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Pages/MediaBox[0 0 10 10]/Kids[null (kid) true]/Count 0>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    with pytest.raises(ValueError, match="empty /Kids"):
        insert_bleedbox(_synthetic_pdf(bodies))


def test_tall_canvas_labels_below_printed_floor_refuse():
    """master.typ re-draws inline SVGs at 250pt height when the canvas is
    taller, so a TALL canvas shrinks labels by the height ratio; the floor
    must consider both axes (same as the vega-lite guard), not width only."""
    pytest.importorskip("typst")
    from uape_layout.markdown_figures import _fletcher, _font_paths

    nodes = [{"id": "s", "label": "Source"}] + [
        {"id": f"t{i}", "label": f"Target {i}"} for i in range(20)
    ]
    edges = [{"from": "s", "to": f"t{i}"} for i in range(20)]
    code = json.dumps({"direction": "LR", "nodes": nodes, "edges": edges})

    from uape_layout.rendering_harness import FigureLayoutError
    with pytest.raises(FigureLayoutError, match="below the readable minimum"):
        _fletcher(code, _font_paths(None))


# ---------------------------------------------------------------------------
# #53 cleanup (owner hardening round, 2026-12-26): _match_dict hex strings
# ---------------------------------------------------------------------------

def test_match_dict_keeps_a_trailing_hex_string_value_intact():
    """In ``/K<AB>>>`` the hex string's closing ``>`` and the dictionary's
    closing ``>>`` are adjacent bytes; the parser must not truncate the dict
    one ``>`` short."""
    body, end = _match_dict(b"<</K<AB>>>tail", 0)
    assert body == b"<</K<AB>>>"
    assert end == len(b"<</K<AB>>>")


def test_match_dict_hex_paren_and_nested_dicts_mix():
    """Hex strings, paren strings (with nested parens and stray angle brackets
    inside), and nested dictionaries must all compose correctly — including
    the full ``>``-run adjacency where a hex string closes, an inner dict
    closes, and an outer dict closes back to back (five ``>``).

    A dictionary closed one ``>`` short is NOT valid PDF: the same four-``>``
    byte run with a single outer ``>`` must fail closed (the shape the CI run
    on head 4ab0040 caught when the fixture was authored one ``>`` short)."""
    body, end = _match_dict(b"<</A<1F>/B(text (x) <)>>tail", 0)
    assert body == b"<</A<1F>/B(text (x) <)>>"
    assert end == len(b"<</A<1F>/B(text (x) <)>>")
    # well-formed full nesting: hex '<AB>', nested dict ending in hex '<FF>'
    body, end = _match_dict(b"<</K<AB>/D<</E<FF>>>>>z", 0)
    assert body == b"<</K<AB>/D<</E<FF>>>>>"
    assert end == len(b"<</K<AB>/D<</E<FF>>>>>")
    # the nested dict's '>>>' must not close the OUTER dict early either
    body, end = _match_dict(b"<</D<</E<FF>>>/G(zz)>>tail", 0)
    assert body == b"<</D<</E<FF>>>/G(zz)>>"
    assert end == len(b"<</D<</E<FF>>>/G(zz)>>")
    # one '>' short of well-formed: unterminated — fail closed, no truncation
    with pytest.raises(ValueError, match="unterminated dictionary"):
        _match_dict(b"<</K<AB>/D<</E<FF>>>>", 0)


def test_insert_bleedbox_stamps_a_page_whose_dict_ends_in_a_hex_value():
    """End-to-end: a page dictionary carrying a bare hex /ID value stamps
    correctly and the hex value survives the rewrite."""
    bodies = [
        b"<</Type/Page/ID<ABCDEF>/Parent 2 0 R/MediaBox[0 0 10 10]>>",
        b"<</Type/Pages/Kids[1 0 R]/Count 1/MediaBox[0 0 10 10]>>",
        b"<</Type/Catalog/Pages 2 0 R>>",
    ]
    out = insert_bleedbox(_synthetic_pdf(bodies))
    page = _page_object_bytes(out, 1)
    assert b"/BleedBox[0 0 10 10]" in page
    assert b"<ABCDEF>" in page  # the hex value survives stamping
