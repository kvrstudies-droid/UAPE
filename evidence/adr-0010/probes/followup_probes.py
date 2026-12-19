"""ADR-0010 Phase-0 follow-up probes: A6/A7 (procrustes), F (tysty), G (latexy-book),
H (min-book), E (typst-pagemaker gs-absent semantics)."""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import typst

PKG = "/tmp/typstpk2/packages"
OUT = Path("/tmp/probes2/followup")
OUT.mkdir(parents=True, exist_ok=True)
EPOCH = __import__("datetime").datetime.fromtimestamp(0, __import__("datetime").timezone.utc)
LOG: list[dict] = []


def compile_src(name, src, *, package_path=PKG, **extra):
    t0 = time.perf_counter()
    pdf = typst.compile(src.encode(), format="pdf", root=str(OUT),
                       ignore_system_fonts=True, timestamp=EPOCH,
                       package_path=package_path, **extra)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    (OUT / f"{name}.pdf").write_bytes(pdf)
    LOG.append({"probe": name, "ms": ms, "bytes": len(pdf),
                "sha256": hashlib.sha256(pdf).hexdigest()})
    print(f"[{name}] {len(pdf)}b {ms}ms")
    return pdf


def column_bottoms(pdf, page_index, margin_bottom_pt):
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[page_index]
    mid = page.rect.width / 2
    left = [b[3] for b in page.get_text("blocks") if b[0] < mid]
    right = [b[3] for b in page.get_text("blocks") if b[0] >= mid]
    return {"left": round(max(left), 2) if left else None,
            "right": round(max(right), 2) if right else None,
            "margin_line": page.rect.height - margin_bottom_pt}


def max_line_gap(pdf, page_index):
    """Max vertical gap between consecutive text lines on a page (dict lines)."""
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    page = doc[page_index]
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            ys = [s["bbox"][1] for s in l["spans"]] + [s["bbox"][3] for s in l["spans"]]
            lines.append((min(ys), max(ys)))
    lines.sort()
    gaps = []
    for (a0, a1), (b0, b1) in zip(lines, lines[1:]):
        gaps.append(round(b0 - a1, 2))
    return {"n_lines": len(lines), "max_gap": max(gaps) if gaps else None,
            "gaps": gaps}


# ---------------- A6/A7: asymmetric two-column + stretch metrics
ASYM = """
#set page(width: 440pt, height: 500pt, margin: (top: 40pt, bottom: 60pt, x: 40pt), columns: 2)
#set text(size: 9pt)
Left column is deliberately short so it ends early here.
"""
ASYM_LONG = """
#set page(width: 440pt, height: 500pt, margin: (top: 40pt, bottom: 60pt, x: 40pt), columns: 2)
#set text(size: 9pt)
Left column is deliberately short so it ends early here.
#colbreak()
""" + ("Right column runs long with repeated sentence material to fill the column completely. " * 8)

ASYM_FLUSH = '#import "@preview/procrustes:0.1.0": flush-bottom, glue\n#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))\n' + ASYM_LONG

ONE_A = """
#set page(width: 400pt, height: 500pt, margin: (top: 40pt, bottom: 60pt, x: 45pt))
#set text(size: 9pt)
""" + "\n\n".join(
    f"Paragraph {i}. " + ("Spacing probe sentence for measuring inter-line and inter-paragraph gaps after flush distribution. " * 4)
    for i in range(1, 7)
)
ONE_A_FLUSH = '#import "@preview/procrustes:0.1.0": flush-bottom, glue\n#show: flush-bottom.with(paragraphs: glue(0pt, plus: 1pt))\n' + ONE_A


def probe_a_extra():
    print("\n===== A6/A7 procrustes extras =====")
    base = compile_src("a6_asym_default", '#import "@preview/procrustes:0.1.0": flush-bottom, glue\n' + ASYM_LONG)
    flush = compile_src("a6_asym_flush", ASYM_FLUSH)
    b = column_bottoms(base, 0, 60.0)
    f = column_bottoms(flush, 0, 60.0)
    print("A6 asymmetric default bottoms:", b)
    print("A6 asymmetric flush bottoms:", f)
    LOG.append({"probe": "A6-asymmetric", "default": b, "flush": f})

    d = compile_src("a7_default", '#import "@preview/procrustes:0.1.0": flush-bottom, glue\n' + ONE_A)
    fl = compile_src("a7_flush", ONE_A_FLUSH)
    gd = max_line_gap(d, 0)
    gf = max_line_gap(fl, 0)
    print("A7 default max gap:", gd["max_gap"], "flush max gap:", gf["max_gap"],
          "lines:", gd["n_lines"], gf["n_lines"])
    LOG.append({"probe": "A7-gap-metrics", "default": gd, "flush": gf})


# ---------------- F: tysty 0.2.0
TYSTY = """
#import "@preview/tysty:0.2.0": *
#show: chrome
#entry(
  id: "nb", file-path: "nb.typ", title: [Probe Notebook], authors: ("Alice",),
  date: datetime(year: 2026, month: 12, day: 14),
)[
  #mkoutline()
  Body of the first note with an anchor #mkindex("tgt")[here].
  Second note body referencing #lookup("tgt")[that anchor].
  #entry(
    id: "sub", file-path: "nb.typ", parent-id: "nb", title: [Sub Note],
    authors: ("Alice",), date: datetime(year: 2026, month: 12, day: 14),
  )[Nested sub note content.]
]
"""


def probe_f():
    print("\n===== F: tysty 0.2.0 (Apache-2.0) =====")
    pdf = compile_src("f_tysty_pdf", TYSTY)
    import pymupdf
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    text = "".join(p.get_text() for p in doc)
    checks = {"notebook_title": "Probe Notebook" in text,
              "sub_entry": "Sub Note" in text,
              "body": "first note" in text}
    print("F PDF text checks:", checks, "pages:", len(doc))
    LOG.append({"probe": "F-pdf", "checks": checks, "pages": len(doc)})
    # HTML output attempt (README: typst compile --features html ... .html)
    try:
        html = typst.compile(TYSTY.encode(), format="html", root=str(OUT),
                             ignore_system_fonts=True, timestamp=EPOCH,
                             package_path=PKG)
        (OUT / "f_tysty.html").write_bytes(html)
        LOG.append({"probe": "F-html", "result": "accepted", "bytes": len(html)})
        print("F HTML: accepted", len(html), "bytes")
    except Exception as e:
        msg = str(e).replace("\n", " | ")[:300]
        LOG.append({"probe": "F-html", "result": "rejected", "error": msg})
        print("F HTML: REJECTED ->", msg)


# ---------------- G: latexy-book 0.0.4 (reference fixture)
LATEXY = """
#import "@preview/latexy-book:0.0.4": book, frontmatter, mainmatter, appendix, backmatter, citep
#show: book.with(title: "LaTeXy Probe", author: "Probe Author",
  date: datetime(year: 2026, month: 12, day: 14))
#frontmatter()
= Foreword
#lorem(30)
= Preface
#lorem(20)
#outline()
#mainmatter()
= Part I <part1>
== Chapter 1 <ch1>
#lorem(40)
Cross-reference to chapter one.
== Chapter 2
More text here with a citation @knuth and further body copy to fill space.
#appendix()
= Appendix A
#lorem(15)
#backmatter()
= Afterword
#lorem(10)
#bibliography("refs.bib", style: "ieee")
"""


def probe_g():
    print("\n===== G: latexy-book 0.0.4 (MIT-0, reference only) =====")
    (OUT / "refs.bib").write_text(
        "@book{knuth, author={Donald E. Knuth}, title={The TeXbook}, year={1984}, publisher={Addison-Wesley}}\n",
        encoding="utf-8")
    try:
        pdf = compile_src("g_latexy", LATEXY)
        import pymupdf
        doc = pymupdf.open(stream=pdf, filetype="pdf")
        text = "".join(p.get_text() for p in doc).replace("\u00a0", " ")
        checks = {"part": "Part I" in text, "chapter": "Chapter 1" in text,
                  "outline": "Foreword" in text, "bib": "The TeXbook" in text,
                  "appendix": "Appendix" in text}
        print("G checks:", checks, "pages:", len(doc))
        LOG.append({"probe": "G-latexy", "checks": checks, "pages": len(doc)})
    except Exception as e:
        msg = str(e).replace("\n", " | ")[:400]
        LOG.append({"probe": "G-latexy", "error": msg})
        print("G FAILED ->", msg)


# ---------------- H: min-book 1.5.1 (reference fixture)
MINBOOK = """
#import "@preview/min-book:1.5.1": book, appendices
#show: book.with(title: "Min Book Probe", authors: "Probe Author")
= Chapter One <ch1>
Cross-reference to the first chapter follows here in running text.
Some more body copy to give the chapter realistic length and flow.
== Section A
#lorem(25)
= Chapter Two
Continues the book with additional material and a return reference to chapter one.
#appendices()
= Appendix Alpha
#lorem(12)
"""


def probe_h():
    print("\n===== H: min-book 1.5.1 (MIT-0, reference only) =====")
    try:
        pdf = compile_src("h_minbook", MINBOOK)
        import pymupdf
        doc = pymupdf.open(stream=pdf, filetype="pdf")
        text = "".join(p.get_text() for p in doc).replace("\u00a0", " ")
        checks = {"chapter": "Chapter One" in text or "Chapter 1" in text,
                  "section": "Section A" in text or "1.1" in text,
                  "ref": ("Chapter 1" in text or "chapter one" in text.lower()),
                  "appendix": "Appendix" in text or "Alpha" in text,
                  "title": "Min Book Probe" in text}
        print("H checks:", checks, "pages:", len(doc))
        LOG.append({"probe": "H-minbook", "checks": checks, "pages": len(doc)})
    except Exception as e:
        msg = str(e).replace("\n", " | ")[:400]
        LOG.append({"probe": "H-minbook", "error": msg})
        print("H FAILED ->", msg)


# ---------------- E: typst-pagemaker gs-absent semantics (function level)
def probe_e():
    print("\n===== E: typst-pagemaker 0.3.0 OutputIntent fail-closed semantics =====")
    sys.path.insert(0, "/tmp/probes2/pm/src")
    from pagemaker.generation import pdf_postprocess as pp
    gs_present = pp._gs_exists()
    print("E _gs_exists():", gs_present)
    # case 1: explicit icc path (exists or not) -> gs check happens first
    res1 = pp.inject_output_intent(Path("/tmp/probes2/pdfs/a2b_t.pdf"),
                                   Path("/tmp/probes2/pm-out.pdf"),
                                   pp.OutputIntentConfig(icc_profile=Path("/tmp/fake.icc")))
    print("E inject with gs absent:", res1)
    # case 2: maybe_ wrapper with sRGB discovery (no profiles on this host)
    res2 = pp.maybe_inject_output_intent(Path("/tmp/probes2/pdfs/a2b_t.pdf"),
                                         use_srgb_discovery=True)
    print("E maybe_ sRGB discovery:", res2)
    LOG.append({"probe": "E-pagemaker", "gs_present": gs_present,
                "inject_result": {"ok": res1.ok, "reason": res1.reason, "tool": res1.tool},
                "maybe_result": {"ok": res2.ok, "reason": res2.reason}})


if __name__ == "__main__":
    t0 = time.perf_counter()
    probe_a_extra()
    probe_f()
    probe_g()
    probe_h()
    probe_e()
    total = round(time.perf_counter() - t0, 2)
    LOG.append({"probe": "TOTAL_RUNTIME_S", "seconds": total})
    print(f"\nTOTAL {total}s")
    Path("/tmp/probes2/followup-results.json").write_text(json.dumps(LOG, indent=1))
    print("saved /tmp/probes2/followup-results.json")
