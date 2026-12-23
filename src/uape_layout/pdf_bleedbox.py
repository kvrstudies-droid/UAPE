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
  non-consistent xref tables, missing boxes) raises ``ValueError``; the module
  never silently returns a corrupt or unmodified-for-the-wrong-reason PDF.

Proven against Typst 0.15.2 output (plain AND ``pdf_standards=["a-2u"]``):
classic cross-reference table, plain top-level objects (no ``/ObjStm``, no
``/Type/XRef``), flat page dictionaries. Objects are located through the
cross-reference table only, so text inside metadata or streams cannot be
mistaken for one. Page dictionaries living inside
compressed object streams are NOT supported and fail closed — revisit if a
future Typst release switches writers (tracked in the module tests via the
real-compiler fixtures; typst is pinned >=0.15.2,<0.16.0).
"""
from __future__ import annotations

import re

__all__ = ["insert_bleedbox"]

_OBJ_RE = re.compile(rb"(\d+) (\d+) obj\b")
_STARTXREF_RE = re.compile(rb"startxref\s+(\d+)\s+%%EOF")
# Classic xref syntax (PDF 32000-1 §7.5.4).
_XREF_SUBSECTION_RE = re.compile(rb"\s*(\d+) (\d+)(?=\s)")
_XREF_ENTRY_RE = re.compile(rb"\s*(\d{10}) (\d{5}) ([nf])")
_DICT_RE = re.compile(rb"\s*(<<.*?>>)", re.S)
_TRAILER_RE = re.compile(rb"\s*trailer\s*(<<.*?>>)", re.S)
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


def _read_xref(pdf: bytes, start: int) -> tuple[dict[int, tuple[int, int]], bytes]:
    """Return ``{number: (generation, offset after 'obj')}`` and the newest
    trailer, following ``/Prev`` from the table at ``start``.

    Objects are located ONLY through the file's own cross-reference tables:
    searching the bytes for ``N G obj`` would also match user text (document
    title, keywords, XMP metadata).
    """
    objects: dict[int, tuple[int, int]] = {}
    newest_trailer: bytes | None = None
    listed: set[int] = set()  # newest table wins, including "free" entries
    visited: set[int] = set()
    offset: int | None = start
    while offset is not None:
        if offset in visited or not pdf.startswith(b"xref", offset):
            raise ValueError(f"offset {offset} is not a classic xref table (xref streams are unsupported)")
        visited.add(offset)
        pos = offset + len(b"xref")
        while header := _XREF_SUBSECTION_RE.match(pdf, pos):
            pos = header.end()
            first = int(header.group(1))
            for num in range(first, first + int(header.group(2))):
                entry = _XREF_ENTRY_RE.match(pdf, pos)
                if not entry:
                    raise ValueError(f"malformed xref entry for object {num}")
                pos = entry.end()
                if num in listed:
                    continue
                listed.add(num)
                if entry.group(3) == b"f":
                    continue
                obj = _OBJ_RE.match(pdf, int(entry.group(1)))
                if not obj or int(obj.group(1)) != num:
                    raise ValueError(f"xref offset for object {num} does not point at its header")
                objects[num] = (int(obj.group(2)), obj.end())
        trailer = _TRAILER_RE.match(pdf, pos)
        if not trailer:
            raise ValueError("no classic trailer follows the xref table")
        newest_trailer = newest_trailer or trailer.group(1)
        previous = re.search(rb"/Prev\s+(\d+)", trailer.group(1))
        offset = int(previous.group(1)) if previous else None

    if not objects or newest_trailer is None:
        raise ValueError("the xref table lists no objects")
    size = re.search(rb"/Size\s+(\d+)", newest_trailer)
    if not size:
        raise ValueError("trailer has no /Size entry")
    if int(size.group(1)) != max(listed) + 1:
        raise ValueError(
            f"/Size {int(size.group(1))} disagrees with the highest xref object number {max(listed)}"
        )
    return objects, newest_trailer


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

    # --- 1. xref tables -> object map + trailer ----------------------------
    startxrefs = _STARTXREF_RE.findall(pdf)
    if not startxrefs:
        raise ValueError("no startxref found (not a complete PDF)")
    previous_xref = int(startxrefs[-1])
    objects, trailer_dict = _read_xref(pdf, previous_xref)

    # --- 2. trailer -> catalog -> page tree --------------------------------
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
