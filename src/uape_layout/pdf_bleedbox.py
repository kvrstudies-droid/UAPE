"""Pure-stdlib PDF ``/BleedBox`` post-processor for Typst-produced PDFs.

Closes issue #26: Typst 0.15.2 writes ``/MediaBox`` (= trim + bleed) and
``/TrimBox`` (exact trim) but never the literal ``/BleedBox`` primitive, so
PDF/X validators that demand it are unserved even though the bleed extent is
in the file and ``evidence.json`` records all three boxes. This module
appends a classic incremental update that overrides every page dictionary
with ``/BleedBox`` = the page's own ``/MediaBox`` values.

Why ``/BleedBox`` = ``/MediaBox`` is correct for this pipeline: Typst sizes
the media box as trim inflated by the per-side bleed (probe-verified on
0.15.2: A4 + 3 mm bleed -> ``/MediaBox[0 0 612.28345 858.89764]`` =
216 x 303 mm, ``/TrimBox[8.503937 ...]`` = exact trim), so the media box IS
the bleed box. This holds for NON-UNIFORM bleed too (probe: top-only 3 mm
bleed -> ``/MediaBox 0 0 595.2756 850.3937`` = 210 x 300 mm = trim inflated
only where bleed > 0), which is exactly how ``pdf_boxes()`` computes
``bleedbox_mm`` in the export evidence. When bleed is 0 on all sides the
media box equals the trim box, and the inserted primitive equals
``/TrimBox`` — acceptance criterion 2.

Design constraints (repo rules):
* **No new dependency** — stdlib only (``re``); option 1 of issue #26, so no
  dependency scorecard is required.
* **Idempotent** — a PDF whose page dicts already carry ``/BleedBox`` is
  returned unchanged (byte-for-byte), so re-export/re-run is safe.
* **Deterministic** — a pure function of its input bytes; identical inputs
  produce identical outputs (existing determinism discipline extended).
* **Fail closed** — any structural surprise (xref streams, object streams,
  non-contiguous numbering, missing boxes) raises ``ValueError``; the module
  never silently returns a corrupt or unmodified-for-the-wrong-reason PDF.

Proven against Typst 0.15.2 output (plain AND ``pdf_standards=["a-2u"]``):
classic cross-reference table, plain top-level objects (no ``/ObjStm``, no
``/Type/XRef``), flat page dictionaries. The integrity check (``/Size`` ==
highest object number + 1) guards the line-anchored object scan against
false matches inside content streams. Page dictionaries living inside
compressed object streams are NOT supported and fail closed — revisit if a
future Typst release switches writers (tracked in the module tests via the
real-compiler fixtures; typst is pinned >=0.15.2,<0.16.0).
"""
from __future__ import annotations

import re

__all__ = ["insert_bleedbox"]

# Line-anchored "N G obj" — Typst writes every top-level object on its own
# line, which keeps this scan out of the content streams.
_OBJ_RE = re.compile(rb"(?m)^(\d+) (\d+) obj\b")
_DICT_RE = re.compile(rb"\s*(<<.*?>>)", re.S)
_TRAILER_RE = re.compile(rb"trailer\s*(<<.*?>>)", re.S)
_KIDS_RE = re.compile(rb"/Kids\s*\[(.*?)\]", re.S)
_REF_RE = re.compile(rb"(\d+) (\d+) R")
_BOX_RE = {
    name: re.compile(re.escape(name) + rb"\s*(\[[^\]]*\])")
    for name in (b"/MediaBox", b"/TrimBox", b"/BleedBox")
}

_UPDATE_MARKER = b"%% UAPE BleedBox incremental update (uape_layout.pdf_bleedbox, issue #26)\n"


def _ref_from(dictionary: bytes, key: bytes) -> tuple[int, int]:
    m = re.search(re.escape(key) + rb"\s+(\d+) (\d+) R", dictionary)
    if not m:
        raise ValueError(f"dictionary has no {key.decode()} indirect reference")
    return int(m.group(1)), int(m.group(2))


def _dict_of(pdf: bytes, objects: dict[int, tuple[int, int]], ref: tuple[int, int]) -> bytes:
    num, gen = ref
    if num not in objects:
        raise ValueError(f"object {num} referenced but not found among top-level objects")
    seen_gen, after = objects[num]
    if seen_gen != gen:
        raise ValueError(f"object {num}: generation mismatch ({gen} referenced, {seen_gen} defined)")
    m = _DICT_RE.match(pdf, after)
    if not m:
        raise ValueError(f"object {num} does not start with a dictionary")
    return m.group(1)


def _box_values(dictionary: bytes, name: bytes) -> bytes | None:
    m = _BOX_RE[name].search(dictionary)
    if not m:
        return None
    values = m.group(1)
    if len(values.decode("ascii").replace("[", " ").replace("]", " ").split()) != 4:
        raise ValueError(f"{name.decode()} does not hold exactly 4 numbers: {values!r}")
    return values


def insert_bleedbox(pdf: bytes) -> bytes:
    """Append an incremental update giving every page dict a ``/BleedBox``.

    The inserted rect is the page's own ``/MediaBox`` (inherited from the page
    tree root when the page dict omits it — PDF 32000-1 §7.3.2 semantics).
    Returns the original bytes unchanged when every page already carries the
    primitive; raises ``ValueError`` on any structure this module cannot
    prove safe (fail closed, no silent fallback).
    """
    if not pdf.startswith(b"%PDF"):
        raise ValueError("not a PDF document (missing %PDF header)")

    # --- 1. top-level object map -------------------------------------------
    # Last definition wins per object number — exactly how PDF readers resolve
    # incremental updates (PDF 32000-1 §7.5.6). A file that already went
    # through this module legitimately carries page objects twice: once in
    # the original body and once in the appended update section.
    objects: dict[int, tuple[int, int]] = {}
    for m in _OBJ_RE.finditer(pdf):
        objects[int(m.group(1))] = (int(m.group(2)), m.end())
    if not objects:
        raise ValueError("no top-level objects found (compressed object streams are unsupported)")

    # --- 2. trailer -> catalog -> page tree --------------------------------
    trailers = list(_TRAILER_RE.finditer(pdf))
    if not trailers:
        raise ValueError("no classic trailer found (cross-reference streams and encryption are unsupported)")
    trailer_dict = trailers[-1].group(1)

    # The update's trailer must point back at the table it extends
    # (PDF 32000-1 §7.5.6), otherwise readers see ONLY the overridden objects.
    startxrefs = re.findall(rb"startxref\s+(\d+)\s+%%EOF", pdf)
    if not startxrefs:
        raise ValueError("no startxref found (cannot chain the incremental update)")
    previous_xref = int(startxrefs[-1])
    if not pdf.startswith(b"xref", previous_xref):
        raise ValueError(f"startxref {previous_xref} does not point at a classic xref table")

    size_m = re.search(rb"/Size\s+(\d+)", trailer_dict)
    if not size_m:
        raise ValueError("trailer has no /Size entry")
    if int(size_m.group(1)) != max(objects) + 1:
        # Guards the line-anchored scan: a false object match inside a content
        # stream almost always breaks this contiguity invariant.
        raise ValueError(
            f"/Size {int(size_m.group(1))} disagrees with the highest object number {max(objects)}"
            " (the object scan is untrustworthy; failing closed)"
        )

    catalog_dict = _dict_of(pdf, objects, _ref_from(trailer_dict, b"/Root"))
    pages_dict = _dict_of(pdf, objects, _ref_from(catalog_dict, b"/Pages"))
    kids_m = _KIDS_RE.search(pages_dict)
    if not kids_m:
        raise ValueError("page tree node has no /Kids array")
    kids = [(int(a), int(b)) for a, b in _REF_RE.findall(kids_m.group(1))]
    if not kids:
        raise ValueError("page tree /Kids array is empty")

    inherited_media = _box_values(pages_dict, b"/MediaBox")

    # --- 3. build one override per page dict lacking /BleedBox -------------
    overrides: list[tuple[int, int, bytes]] = []
    for num, gen in kids:
        if num not in objects:
            raise ValueError(f"page object {num} referenced by /Kids but not found among top-level objects")
        dict_bytes = _dict_of(pdf, objects, (num, gen))
        if dict_bytes.count(b"<<") != 1:
            raise ValueError(f"page object {num} holds a nested dictionary (unsupported)")
        if _BOX_RE[b"/BleedBox"].search(dict_bytes):
            continue  # already carries the primitive — idempotence
        media = _box_values(dict_bytes, b"/MediaBox") or inherited_media
        if media is None:
            raise ValueError(f"page object {num} has no /MediaBox and the page tree inherits none")
        new_dict = dict_bytes[:-2] + b"/BleedBox" + media + b">>"
        overrides.append((num, gen, new_dict))

    if not overrides:
        return pdf  # idempotent: every page already carries /BleedBox

    # --- 4. assemble the incremental update ---------------------------------
    separator = b"" if pdf.endswith(b"\n") else b"\n"
    parts: list[bytes] = [_UPDATE_MARKER]
    offset = len(pdf) + len(separator) + len(_UPDATE_MARKER)
    xref_entries: list[tuple[int, int, int]] = []
    for num, gen, new_dict in overrides:
        entry = b"%d %d obj\n%s\nendobj\n" % (num, gen, new_dict)
        xref_entries.append((num, gen, offset))
        offset += len(entry)
        parts.append(entry)

    xref_start = offset
    xref_lines = [b"xref\n"]
    for num, gen, obj_offset in xref_entries:
        # One subsection per overridden object (legal per PDF 32000-1 §7.5.4);
        # 20-byte entries, generation preserved from the original definition.
        xref_lines.append(b"%d 1\n%010d %05d n \n" % (num, obj_offset, gen))
    parts.append(b"".join(xref_lines))
    base_trailer = re.sub(rb"/Prev\s+\d+", b"", trailer_dict)
    parts.append(b"trailer\n" + base_trailer[:-2] + b"/Prev %d>>\n" % previous_xref)
    parts.append(b"startxref\n" + str(xref_start).encode("ascii") + b"\n%%EOF\n")

    return pdf + separator + b"".join(parts)
