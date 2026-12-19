"""ADR-0010 Phase-0 probes A/B/C: procrustes, baler, oasis-align on Typst 0.15.2.

Deterministic, offline, isolated (package_path=/tmp/typstpk2). Records
commands, runtimes, measurements. No production files touched.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import typst

PKG = "/tmp/typstpk2/packages"
OUT = Path("/tmp/probes2/abc")
OUT.mkdir(parents=True, exist_ok=True)
EPOCH = __import__("datetime").datetime.fromtimestamp(0, __import__("datetime").timezone.utc)
LOG: list[dict] = []


def compile_src(name: str, src: str, *, package_path=PKG) -> bytes:
    t0 = time.perf_counter()
    pdf = typst.compile(
        src.encode(),
        format="pdf",
        root=str(OUT),
        ignore_system_fonts=True,
        timestamp=EPOCH,
        package_path=package_path,
    )
    ms = round((time.perf_counter() - t0) * 1000, 1)
    (OUT / f"{name}.pdf").write_bytes(pdf)
    LOG.append({"probe": name, "ms": ms, "bytes": len(pdf),
                "sha256": hashlib.sha256(pdf).hexdigest()})
    print(f"[{name}] compiled {len(pdf)}b in {ms}ms")
    return pdf


def page_texts(pdf: bytes) -> list[str]:
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    return [p.get_text() for p in doc]


def page_bottom_ink(pdf: bytes, margin_bottom_pt: float) -> list[dict]:
    """Per page: bottom-most text y1, page height, deviation from bottom margin line."""
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    rows = []
    for i, page in enumerate(doc):
        blocks = page.get_text("blocks")
        if not blocks:
            rows.append({"page": i + 1, "bottom_ink_y": None})
            continue
        y1 = max(b[3] for b in blocks)
        h = page.rect.height
        rows.append({
            "page": i + 1,
            "page_h": round(h, 2),
            "bottom_ink_y": round(y1, 2),
            "gap_to_margin_line": round((h - margin_bottom_pt) - y1, 2),
        })
    return rows


def column_bottoms(pdf: bytes, page_index: int, margin_bottom_pt: float) -> dict:
    """Two-column page: bottom-most text y in left/right halves."""
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[page_index]
    mid = page.rect.width / 2
    left = [b[3] for b in page.get_text("blocks") if b[0] < mid]
    right = [b[3] for b in page.get_text("blocks") if b[0] >= mid]
    return {
        "left_bottom": round(max(left), 2) if left else None,
        "right_bottom": round(max(right), 2) if right else None,
        "page_h": page.rect.height,
        "margin_line": page.rect.height - margin_bottom_pt,
    }


def ink_within_page(pdf: bytes) -> dict:
    """All text blocks inside page rect (no clipping past page edge)."""
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    bad = []
    for i, page in enumerate(doc):
        for b in page.get_text("blocks"):
            if b[0] < -0.5 or b[1] < -0.5 or b[2] > page.rect.width + 0.5 or b[3] > page.rect.height + 0.5:
                bad.append({"page": i + 1, "bbox": [round(v, 1) for v in b[:4]]})
    return {"pages": len(doc), "outside_page_blocks": bad}


PARAS = "\n\n".join(
    f"Paragraph {i}. " + ("The quick brown fox jumps over the lazy dog while typesetters examine flush-bottom behaviour across full pages. " * 4)
    for i in range(1, 9)
)

# ---------------------------------------------------------------- A: procrustes
A_ONECOL = f"""
#set page(width: 400pt, height: 500pt, margin: (top: 40pt, bottom: 60pt, x: 45pt))
#set text(size: 9pt)
{PARAS}
"""
A_ONECOL_FLUSH = """
#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))
""" + A_ONECOL

A_TWOCOL = f"""
#set page(width: 440pt, height: 500pt, margin: (top: 40pt, bottom: 60pt, x: 40pt), columns: 2)
#set text(size: 9pt)
{PARAS}
{PARAS}
"""
A_TWOCOL_FLUSH = """
#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))
""" + A_TWOCOL

A_BLOCKS = """
#set page(width: 400pt, height: 460pt, margin: (top: 35pt, bottom: 55pt, x: 40pt))
#set text(size: 9pt)
#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))
= Heading One
Some introductory text before the list begins here.
- first item of the list
- second item continues
- third item closes
$ E = m c^2 + a b c d e f g h i j k $
#figure(rect(width: 100%, height: 28pt, fill: luma(230)), caption: [A block figure])
More paragraphs follow after the figure so that the page fills and leftover space must be shared across paragraph, heading, list, equation and figure gaps.
Further text ensures there is a genuine bottom margin to reach on this full page of content.
"""

A_PAGEBREAK = """
#set page(width: 400pt, height: 300pt, margin: (top: 30pt, bottom: 45pt, x: 40pt))
#set text(size: 9pt)
#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))
Short page that ends with an explicit break.
#pagebreak()
Second page after the break with only a couple of lines here.
"""

A_SPARSE = """
#set page(width: 400pt, height: 400pt, margin: (top: 40pt, bottom: 60pt, x: 40pt))
#set text(size: 9pt)
#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))
A single short paragraph with nothing else to stretch on this page.
"""


def probe_a():
    print("\n===== A: procrustes 0.1.0 (Apache-2.0, compiler 0.15.0) =====")
    imports = '#import "@preview/procrustes:0.1.0": flush-bottom, glue\n'
    mb = 60.0  # bottom margin used in fixtures

    base = compile_src("a1_default", imports + A_ONECOL)
    flush = compile_src("a1_flush", imports + A_ONECOL_FLUSH)
    b_rows = page_bottom_ink(base, mb)
    f_rows = page_bottom_ink(flush, mb)
    print("A1 one-column default gaps:", [r.get("gap_to_margin_line") for r in b_rows])
    print("A1 one-column flush gaps:", [r.get("gap_to_margin_line") for r in f_rows])
    full_pages_default = [r for r in b_rows if r.get("gap_to_margin_line") is not None]
    full_pages_flush = [r for r in f_rows if r.get("gap_to_margin_line") is not None]
    # full pages (exclude last page of doc per package docs)
    fp_def = full_pages_default[:-1]
    fp_flush = full_pages_flush[:-1]
    LOG.append({"probe": "A1-measurement", "default_full_page_gaps": [r["gap_to_margin_line"] for r in fp_def],
                "flush_full_page_gaps": [r["gap_to_margin_line"] for r in fp_flush],
                "page_counts": [len(b_rows), len(f_rows)]})
    assert len(b_rows) == len(f_rows), "procrustes must not change page breaks (page count)"

    base2 = compile_src("a2_default_twocol", imports + A_TWOCOL)
    flush2 = compile_src("a2_flush_twocol", imports + A_TWOCOL_FLUSH)
    cb = column_bottoms(base2, 0, mb)
    cf = column_bottoms(flush2, 0, mb)
    print("A2 two-col default col bottoms:", cb)
    print("A2 two-col flush col bottoms:", cf)
    LOG.append({"probe": "A2-measurement", "default": cb, "flush": cf,
                "page_counts": [len(page_texts(base2)), len(page_texts(flush2))]})
    assert len(page_texts(base2)) == len(page_texts(flush2)), "no page-break change in two columns"

    blocks = compile_src("a3_blocks_flush", imports + A_BLOCKS)
    blk_rows = page_bottom_ink(blocks, 55.0)
    print("A3 blocks+flush gaps:", [r.get("gap_to_margin_line") for r in blk_rows])
    LOG.append({"probe": "A3-blocks", "gaps": blk_rows, "ink": ink_within_page(blocks)})

    pb = compile_src("a4_pagebreak_flush", imports + A_PAGEBREAK)
    pb_rows = page_bottom_ink(pb, 45.0)
    print("A4 pagebreak pages:", pb_rows)
    LOG.append({"probe": "A4-pagebreak", "rows": pb_rows})

    sp = compile_src("a5_sparse_flush", imports + A_SPARSE)
    sp_rows = page_bottom_ink(sp, 60.0)
    print("A5 sparse (nothing to stretch):", sp_rows)
    LOG.append({"probe": "A5-sparse", "rows": sp_rows})

    for name, pdf in (("a1_flush", flush), ("a2_flush", flush2), ("a3_blocks", blocks)):
        ink = ink_within_page(pdf)
        LOG.append({"probe": f"{name}-ink-bounds", **ink})
        print(f"{name} ink within page:", "OK" if not ink["outside_page_blocks"] else ink["outside_page_blocks"])


# ---------------------------------------------------------------- B: baler
B_AUTO = """
#set page(width: 420pt, height: 560pt, margin: 40pt)
#set text(size: 8pt)
#import "@preview/baler:0.1.0": baled-grid, baled-table
#baled-table(columns: 3, stroke: 1pt,
  [alpha content that wraps a fair amount in its cell], [b], [ccc],
  [d], [longer second column content that needs wrapping to be sure], [f],
  [g], [h], [ii content],
)
"""

B_TABLE_NATIVE = """
#set page(width: 420pt, height: 560pt, margin: 40pt)
#set text(size: 8pt)
#table(columns: 3, stroke: 1pt,
  [alpha content that wraps a fair amount in its cell], [b], [ccc],
  [d], [longer second column content that needs wrapping to be sure], [f],
  [g], [h], [ii content],
)
"""

B_MINMAX = """
#set page(width: 420pt, height: 400pt, margin: 40pt)
#set text(size: 8pt)
#import "@preview/baler:0.1.0": baled-grid
#baled-grid(columns: ((40pt, 120pt), auto, 70pt), stroke: 1pt,
  [first column bounded between forty and one hundred twenty points of width], [second automatic], [third fixed seventy],
  [more first column text to give the baler something to size], [second again], [third again],
)
"""

B_IMPOSSIBLE = """
#set page(width: 420pt, height: 300pt, margin: 40pt)
#import "@preview/baler:0.1.0": baled-grid
#baled-grid(columns: ((200pt, 100pt),), stroke: 1pt, [min greater than max case],
)
"""

B_NARROW = """
#set page(width: 240pt, height: 300pt, margin: 30pt)
#set text(size: 8pt)
#import "@preview/baler:0.1.0": baled-grid
#baled-grid(columns: ((60pt, 300pt), (60pt, 300pt)), stroke: 1pt,
  [left cell content that would like to be quite wide indeed], [right cell content that would also like width],
)
"""


def vertical_stroke_xs(pdf: bytes, page_index: int = 0) -> list[float]:
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[page_index]
    xs = set()
    for d in page.get_drawings():
        for item in d["items"]:
            if item[0] == "l":  # line
                p1, p2 = item[1], item[2]
                if abs(p1.x - p2.x) < 0.1 and abs(p1.y - p2.y) > 5:
                    xs.add(round(p1.x, 1))
            elif item[0] == "re":  # rect: vertical edges
                r = item[1]
                xs.add(round(r.x0, 1)); xs.add(round(r.x1, 1))
    return sorted(xs)


def probe_b():
    print("\n===== B: baler 0.1.0 (MPL-2.0) =====")
    t = compile_src("b1_baled_auto", B_AUTO)
    tn = compile_src("b1_native_table", B_TABLE_NATIVE)
    print("B1 pages baled vs native:", len(page_texts(t)), len(page_texts(tn)))
    LOG.append({"probe": "B1", "baled_pages": len(page_texts(t)), "native_pages": len(page_texts(tn))})

    mm = compile_src("b2_minmax", B_MINMAX)
    xs = vertical_stroke_xs(mm)
    print("B2 stroke x positions:", xs)
    # widths between consecutive strokes
    widths = [round(b - a, 1) for a, b in zip(xs, xs[1:])]
    print("B2 column widths:", widths)
    LOG.append({"probe": "B2-minmax", "stroke_xs": xs, "widths": widths})

    try:
        compile_src("b3_impossible", B_IMPOSSIBLE)
        LOG.append({"probe": "B3-impossible", "result": "compiled (no fail-closed)"})
        print("B3 impossible constraints: COMPILED (no error)")
    except Exception as e:
        msg = str(e).replace("\n", " | ")[:300]
        LOG.append({"probe": "B3-impossible", "result": "rejected", "error": msg})
        print("B3 impossible constraints: REJECTED ->", msg)

    narrow = compile_src("b4_narrow_widths", B_NARROW)
    ink = ink_within_page(narrow)
    xs4 = vertical_stroke_xs(narrow)
    print("B4 stroke xs:", xs4, "ink:", "within page" if not ink["outside_page_blocks"] else ink["outside_page_blocks"])
    LOG.append({"probe": "B4-narrow", "stroke_xs": xs4, **ink})

    # determinism: identical compile twice
    t2 = compile_src("b1_baled_auto_repeat", B_AUTO)
    same = t == t2
    print("B5 determinism byte-identical:", same)
    LOG.append({"probe": "B5-determinism", "byte_identical": same})


# ---------------------------------------------------------------- C: oasis-align
C_BASIC = """
#set page(width: 380pt, height: 320pt, margin: 35pt)
#set text(size: 9pt)
#import "@preview/oasis-align:0.4.1": oasis-align
#oasis-align(
  rect(width: 100%, fill: rgb(220, 240, 220))[#lorem(12)],
  rect(width: 100%, fill: rgb(240, 230, 220))[#lorem(45)],
)
"""

C_NARROW = """
#set page(width: 240pt, height: 340pt, margin: 25pt)
#set text(size: 8pt)
#import "@preview/oasis-align:0.4.1": oasis-align
#set grid(gutter: 8pt)
#oasis-align(
  rect(width: 100%, fill: rgb(220, 240, 220))[#lorem(8)],
  rect(width: 100%, fill: rgb(240, 230, 220))[#lorem(30)],
)
"""


def colored_rect_heights(pdf: bytes) -> list[dict]:
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[0]
    rects = []
    for d in page.get_drawings():
        if d.get("fill") is not None and d.get("rect") is not None:
            r = d["rect"]
            if r.width > 20 and r.height > 10:
                rects.append({"x0": round(r.x0, 1), "x1": round(r.x1, 1),
                              "y0": round(r.y0, 1), "y1": round(r.y1, 1),
                              "h": round(r.height, 1)})
    return rects


def probe_c():
    print("\n===== C: oasis-align 0.4.1 (MIT) =====")
    pdf = compile_src("c1_basic", C_BASIC)
    rects = colored_rect_heights(pdf)
    print("C1 side rect heights:", rects)
    LOG.append({"probe": "C1-basic", "rects": rects})
    pdf2 = compile_src("c2_narrow", C_NARROW)
    rects2 = colored_rect_heights(pdf2)
    ink = ink_within_page(pdf2)
    print("C2 narrow heights:", rects2, "ink:", "within" if not ink["outside_page_blocks"] else ink)
    LOG.append({"probe": "C2-narrow", "rects": rects2, **ink})


if __name__ == "__main__":
    t0 = time.perf_counter()
    probe_a()
    probe_b()
    probe_c()
    total = round(time.perf_counter() - t0, 2)
    LOG.append({"probe": "TOTAL_RUNTIME_S", "seconds": total})
    print(f"\nTOTAL runtime: {total}s")
    Path("/tmp/probes2/abc-results.json").write_text(json.dumps(LOG, indent=1))
    print("saved /tmp/probes2/abc-results.json")
