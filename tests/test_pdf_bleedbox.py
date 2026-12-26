"""Issue #26 acceptance tests — /BleedBox primitive inserted into Typst PDFs.

Typst 0.15.2 writes /MediaBox (trim + bleed) and /TrimBox but never
/BleedBox; ``uape_layout.pdf_bleedbox.insert_bleedbox`` closes that gap with
a pure-stdlib incremental update (option 1 — no new dependency, so no
dependency scorecard is required).  Every test below compiles REAL Typst
output (pinned 0.15.2 via the ``typst`` wheel) — the raw-update approach is
proven against the shipped writer, not synthetic fixtures alone.
"""
from __future__ import annotations

import os
import re

import pymupdf
import pytest
import typst

from uape_layout.pdf_bleedbox import insert_bleedbox

MM_TO_PT = 72.0 / 25.4

BLEED_PAGE = (
    b'#set page(paper: "a4", margin: 2cm, numbering: "1", '
    b'bleed: (top: 3mm, bottom: 3mm, left: 3mm, right: 3mm))\n'
)
NOBLEED_PAGE = b'#set page(paper: "a4", margin: 2cm, numbering: "1")\n'


def _compile(source: bytes) -> bytes:
    typst = pytest.importorskip("typst")
    pdf, warnings = typst.compile_with_warnings(source)
    assert pdf.startswith(b"%PDF")
    return pdf


from uape_layout.pdf_bleedbox import _match_dict


def _page_dicts(data: bytes) -> list[bytes]:
    """Latest-definition page dictionaries (/Type/Page), line-anchored scan
    with last-wins semantics — mirroring how readers resolve incremental
    updates and how the module itself scans."""
    dicts: dict[int, bytes] = {}
    for m in re.finditer(rb"(?m)^(\d+) (\d+) obj$", data):
        try:
            dm = _match_dict(data, m.end())
        except ValueError:
            continue  # non-dictionary object (array/stream) — not a page candidate
        dicts[int(m.group(1))] = dm[0]
    return [d for d in dicts.values() if re.search(rb"/Type\s*/Page(?![a-zA-Z])", d)]


def _box(data: bytes, name: str) -> tuple[float, ...]:
    m = re.search(re.escape(name.encode()) + rb"\s*\[([^\]]*)\]", data)
    assert m, f"{name} missing"
    return tuple(float(x) for x in m.group(1).split())


def test_typst_output_gains_bleedbox_equal_to_mediabox():
    pdf = _compile(BLEED_PAGE + b"= BleedBox probe\nbody\n")
    assert b"/BleedBox" not in pdf  # preconditions from issue #26's probe table
    assert b"/TrimBox" in pdf

    out = insert_bleedbox(pdf)

    pages = _page_dicts(out)
    assert len(pages) == 1
    media = _box(pages[0], "/MediaBox")
    trim = _box(pages[0], "/TrimBox")
    bleed = _box(pages[0], "/BleedBox")
    assert bleed == media  # Typst media box IS the bleed box (trim + bleed)
    assert trim[2] - trim[0] == pytest.approx(210.0 * MM_TO_PT, abs=0.01)
    assert bleed[2] - bleed[0] == pytest.approx(216.0 * MM_TO_PT, abs=0.01)
    assert bleed[3] - bleed[1] == pytest.approx(303.0 * MM_TO_PT, abs=0.01)


def test_issue26_probe_values_reproduced():
    """The exact numbers recorded in issue #26 (A4 + 3 mm bleed) must hold."""
    pdf = _compile(BLEED_PAGE + b"probe\n")
    pages = _page_dicts(pdf)
    assert [round(v, 5) for v in _box(pages[0], "/MediaBox")] == [0.0, 0.0, 612.28345, 858.89764]
    assert [round(v, 6) for v in _box(pages[0], "/TrimBox")] == [8.503937, 8.503967, 603.77954, 850.3937]


def test_bleed_zero_case_bleedbox_equals_trimbox():
    pdf = _compile(NOBLEED_PAGE + b"no bleed\n")
    assert b"/TrimBox" not in pdf or _box(_page_dicts(pdf)[0], "/TrimBox") == _box(_page_dicts(pdf)[0], "/MediaBox")

    out = insert_bleedbox(pdf)
    page = _page_dicts(out)[0]
    bleed = _box(page, "/BleedBox")
    media = _box(page, "/MediaBox")
    assert bleed == media  # == trim when bleed is 0 (TrimBox absent -> media == trim)
    if b"/TrimBox" in page:
        assert bleed == _box(page, "/TrimBox")


def test_multipage_all_pages_get_bleedbox():
    body = (BLEED_PAGE + b"page one\n#pagebreak()\npage two\n#pagebreak()\npage three\n")
    out = insert_bleedbox(_compile(body))
    pages = _page_dicts(out)
    assert len(pages) == 3
    for page in pages:
        assert b"/BleedBox" in page
        assert _box(page, "/BleedBox") == _box(page, "/MediaBox")


def test_original_bytes_preserved_prefix_and_appended_update():
    pdf = _compile(BLEED_PAGE + b"probe\n")
    out = insert_bleedbox(pdf)
    assert out.startswith(pdf)  # pure append: original file untouched
    assert out.count(b"startxref") == pdf.count(b"startxref") + 1
    assert b"%% UAPE BleedBox incremental update" in out
    assert out.rstrip().endswith(b"%%EOF")


def test_xref_offsets_resolve_to_object_headers():
    """Structural proof without pypdf: every new xref entry points at its
    own 'N G obj' header, and the new startxref points at the new xref."""
    pdf = _compile(BLEED_PAGE + b"page one\n#pagebreak()\npage two\n")
    out = insert_bleedbox(pdf)

    xref_off = int(re.findall(rb"startxref\s+(\d+)", out)[-1])
    assert out[xref_off:xref_off + 4] == b"xref"
    section = out[xref_off:]
    for num, offset in re.findall(rb"(\d+) 1\n(\d{10}) \d{5} n", section):
        off = int(offset)
        header = b"%d 0 obj" % int(num)
        assert out[off:off + len(header)] == header
    trailer = re.search(rb"trailer\s*(<<.*?>>)", section, re.S)
    assert b"/Root" in trailer.group(1)  # same catalog reference as the original


def test_idempotent_and_deterministic():
    pdf = _compile(BLEED_PAGE + b"probe\n")
    first = insert_bleedbox(pdf)
    assert insert_bleedbox(pdf) == first  # deterministic: same input, same bytes
    assert insert_bleedbox(first) == first  # idempotent: already-stamped input unchanged


def test_structural_garbage_fails_closed():
    with pytest.raises(ValueError):
        insert_bleedbox(b"not a pdf at all")
    with pytest.raises(ValueError):
        insert_bleedbox(b"%PDF-1.7\ntrailer<</Size 1/Root 1 0 R>>\nstartxref\n0\n%%EOF\n")
    with pytest.raises(ValueError):
        # object scan integrity: /Size disagrees with the object map
        pdf = _compile(BLEED_PAGE + b"x\n")
        broken = re.sub(rb"/Size \d+", b"/Size 9999", pdf, count=1)
        assert b"/Size 9999" in broken
        insert_bleedbox(broken)


def test_pdfa_output_also_gains_bleedbox():
    """The PDF/A-2u export path uses the same classic writer structure
    (probed: no /ObjStm, no xref streams) — the primitive must land there too."""
    typst = pytest.importorskip("typst")
    pdf, _warnings = typst.compile_with_warnings(
        NOBLEED_PAGE + b"pdfa probe\n", pdf_standards=["a-2u"]
    )
    assert b"/BleedBox" not in pdf
    out = insert_bleedbox(pdf)
    page = _page_dicts(out)[0]
    assert _box(page, "/BleedBox") == _box(page, "/MediaBox")


def test_nonuniform_bleed_bleedbox_matches_evidence_per_side():
    """Non-uniform bleed: Typst's MediaBox is trim inflated ONLY where bleed
    > 0 (probe: top-only 3 mm -> width stays 210 mm, height 300 mm) — which
    is exactly how pdf_boxes() computes bleedbox_mm per side."""
    top_only = (
        b'#set page(paper: "a4", margin: 2cm, numbering: "1", '
        b'bleed: (top: 3mm))\nprobe\n'
    )
    out = insert_bleedbox(_compile(top_only))
    page = _page_dicts(out)[0]
    media = _box(page, "/MediaBox")
    trim = _box(page, "/TrimBox")
    bleed = _box(page, "/BleedBox")
    assert bleed == media
    assert (media[2] - media[0]) == pytest.approx(210.0 * MM_TO_PT, abs=0.01)
    assert (media[3] - media[1]) == pytest.approx(300.0 * MM_TO_PT, abs=0.01)
    assert (trim[3] - trim[1]) == pytest.approx(297.0 * MM_TO_PT, abs=0.01)


def test_bleedbox_matches_evidence_boxes_from_typed_state():
    """Acceptance criterion 1: the inserted /BleedBox matches the
    ``boxes.bleedbox_mm`` the export writes into evidence.json."""
    from uape_layout.studio.render import pdf_boxes
    from uape_layout.studio.state import StudioState, set_path

    state = StudioState()
    for side in ("top", "bottom", "inside", "outside"):
        state = set_path(state, f"page.bleed.{side}", {"value": 3.0, "unit": "mm"})
    boxes = pdf_boxes(state)
    assert boxes["bleedbox_mm"] == [216.0, 303.0]
    assert boxes["trimbox_mm"] == [210.0, 297.0]

    # the emitter emits exactly this page setup for that state (bleed > 0)
    out = insert_bleedbox(_compile(BLEED_PAGE + b"probe\n"))
    page = _page_dicts(out)[0]
    bleed = _box(page, "/BleedBox")
    trim = _box(page, "/TrimBox")

    expected_bleed_w = boxes["bleedbox_mm"][0] * MM_TO_PT
    expected_bleed_h = boxes["bleedbox_mm"][1] * MM_TO_PT
    assert bleed[2] - bleed[0] == pytest.approx(expected_bleed_w, abs=0.05)
    assert bleed[3] - bleed[1] == pytest.approx(expected_bleed_h, abs=0.05)
    assert trim[2] - trim[0] == pytest.approx(boxes["trimbox_mm"][0] * MM_TO_PT, abs=0.05)
    assert trim[3] - trim[1] == pytest.approx(boxes["trimbox_mm"][1] * MM_TO_PT, abs=0.05)


@pytest.mark.parametrize("standards", [None, ["a-2u"]])
def test_updated_pdf_reopens_with_every_page_and_no_repair(tmp_path, standards):
    """The update trailer must chain to the previous xref via /Prev; without it
    a reader sees only the overridden page objects (MuPDF: zero pages)."""
    src = tmp_path / "doc.typ"
    src.write_text('#set page(bleed: 3mm)\nfirst\n#pagebreak()\nsecond\n', encoding="utf-8")
    kwargs = {"pdf_standards": standards} if standards else {}
    raw = typst.compile(str(src), **kwargs)
    out = insert_bleedbox(raw)

    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert doc.page_count == 2
        assert not doc.is_repaired
        assert [page.get_text().strip() for page in doc] == ["first", "second"]
        for page in doc:
            assert doc.xref_get_key(page.xref, "BleedBox")[0] == "array"

    previous = int(re.findall(rb"startxref\s+(\d+)", raw)[-1])
    assert b"/Prev %d" % previous in out[len(raw):]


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


def test_page_with_nested_resources_gets_bleedbox():
    """Nested dictionaries (e.g. a page's /Resources) must be parsed in full,
    not rejected or truncated at the first inner '>>'."""
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Page/Resources<</Font 4 0 R>>/MediaBox[0 0 10 10]/Parent 1 0 R>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    out = insert_bleedbox(_synthetic_pdf(bodies))
    page = _page_object_bytes(out, 2)
    assert b"/BleedBox[0 0 10 10]" in page
    assert b"/Resources<</Font 4 0 R>>" in page  # nested dict intact


def test_unbalanced_page_dictionary_fails_closed():
    """Unbalanced braces are a structural surprise: fail closed."""
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Page/Resources<</Font 4 0 R>>/MediaBox[0 0 10 10",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    with pytest.raises(ValueError):
        insert_bleedbox(_synthetic_pdf(bodies))


def test_bleedbox_walks_nested_page_tree_and_stamps_leaf_pages_only():
    """Root -> intermediate Pages (own /MediaBox) -> leaf page (no /MediaBox):
    the box is inherited down the tree and stamped on the leaf page ONLY."""
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Pages/MediaBox[0 0 10 10]/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    out = insert_bleedbox(_synthetic_pdf(bodies))
    page = _page_object_bytes(out, 3)
    assert b"/BleedBox[0 0 10 10]" in page  # inherited from the intermediate node
    # intermediate and root tree nodes are never stamped
    assert b"/BleedBox" not in _page_object_bytes(out, 1)
    assert b"/BleedBox" not in _page_object_bytes(out, 2)


def test_nested_page_tree_leaf_without_media_anywhere_fails_closed():
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    with pytest.raises(ValueError, match="no /MediaBox"):
        insert_bleedbox(_synthetic_pdf(bodies))


def test_cyclic_page_tree_fails_closed():
    bodies = [
        b"<</Type/Pages/Kids[2 0 R]/Count 1>>",
        b"<</Type/Pages/Kids[1 0 R]/Count 1>>",
        b"<</Type/Catalog/Pages 1 0 R>>",
    ]
    with pytest.raises(ValueError, match="cycles"):
        insert_bleedbox(_synthetic_pdf(bodies))


def test_blank_pdf_2_0_document_gains_bleedbox():
    """A blank document is valid, Common Typst output (PDF 2.0 standard) whose
    page dict carries an empty nested /Resources<<>> — it must stamp, not
    fail closed."""
    typst = pytest.importorskip("typst")
    pdf, _ = typst.compile_with_warnings(b"#set page(paper: \"a4\")\n", pdf_standards=["2.0"])
    assert pdf.startswith(b"%PDF-2.0")
    out = insert_bleedbox(pdf)
    pages = _page_dicts(out)
    assert len(pages) == 1
    assert _box(pages[0], "/BleedBox") == _box(pages[0], "/MediaBox")
    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert doc.page_count == 1
        assert not doc.is_repaired


def test_updated_pdfa_output_stays_verapdf_compliant(tmp_path):
    """Post-processing must not invalidate the PDF/A-2u claim (CI has veraPDF)."""
    from qa_gate import _run_verapdf_2u

    src = tmp_path / "doc.typ"
    src.write_text('#set document(title: "t")\n#set page(bleed: 3mm)\nbody\n', encoding="utf-8")
    out = tmp_path / "out.pdf"
    out.write_bytes(insert_bleedbox(typst.compile(str(src), pdf_standards=["a-2u"])))

    status, detail = _run_verapdf_2u(out)
    if status == "tool_unavailable":
        if os.environ.get("UAPE_REQUIRE_STRICT_TOOLS") == "1":
            pytest.fail("veraPDF is required in strict mode")
        pytest.skip("veraPDF not installed")
    assert status == "compliant", detail


@pytest.mark.parametrize("standards", [None, ["a-2u"]])
@pytest.mark.parametrize(
    "title",
    [
        "x\n1 0 obj\n<</Type/Pages/Kids[]>>\nendobj",
        "x\n999 0 obj\n<<>>",
        "x\ntrailer\n<</Size 1/Root 9 0 R>>\nstartxref\n0\n%%EOF",
    ],
)
def test_user_text_that_looks_like_pdf_syntax_is_ignored(tmp_path, standards, title):
    """Metadata is user input; objects must be located through the xref table,
    never by searching the file for object headers."""
    literal = title.replace("\n", "\\n")
    src = tmp_path / "doc.typ"
    src.write_text(f'#set document(title: "{literal}")\nbody\n', encoding="utf-8")
    kwargs = {"pdf_standards": standards} if standards else {}

    out = insert_bleedbox(typst.compile(str(src), **kwargs))

    with pymupdf.open(stream=out, filetype="pdf") as doc:
        assert doc.page_count == 1
        assert not doc.is_repaired
        assert doc.xref_get_key(doc[0].xref, "BleedBox")[0] == "array"
