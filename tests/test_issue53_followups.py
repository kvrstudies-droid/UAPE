"""Follow-ups found while re-reviewing PR #68 against issue #53.

Two gaps in the #53 fixes, each reproduced before fixing (TDD):

* ``_leaf_pages`` treated a /Pages node whose /Kids array is empty (or holds
  no valid references) as a leaf page and stamped /BleedBox onto it — the
  same intermediate-node bug class the tree walk was written to remove.
* the printed-text floor compared only the width axis, but master.typ
  re-draws an inline SVG at ``max-figure-height`` (250pt) when the canvas is
  taller, shrinking labels by the height ratio: a 440x1500 canvas passed the
  width check at ~8pt while actually printing at ~1.4pt.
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
