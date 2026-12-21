"""Render-trace layer (MVP 01) — INV-022 / INV-026 / INV-031.

Every rendered header/footer segment, token, link, and image — and every
emitted metadata field — traces to exactly one state path (explicit) or one
recorded fallback.  No template-injected content bypasses state.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from .state import StudioState
from .units import Length


def render_header_footer_trace(state: StudioState, part: str) -> List[Dict[str, str]]:
    """Flat render trace: one row per emitted piece with its state path."""
    cfg = state.header if part == "header" else state.footer
    rows: List[Dict[str, str]] = [
        {"piece": f"{part}.background", "value": cfg.background.color, "trace": f"{part}.background.color"},
        {"piece": f"{part}.border", "value": f"{cfg.border.style}/{cfg.border.width}/{cfg.border.color}",
         "trace": f"{part}.border"},
        {"piece": f"{part}.visibility", "value": f"{cfg.visibility.pages}/first={cfg.visibility.first_page_only}",
         "trace": f"{part}.visibility"},
    ]
    for i, seg in enumerate(cfg.segments):
        base = f"{part}.segments.{i}"
        rows.append({"piece": f"{base}.text",
                     "value": (seg.text or "").upper() if seg.uppercase else seg.text,
                     "trace": f"{base}.text"})
        if seg.uppercase:
            rows.append({"piece": f"{base}.uppercase", "value": "true", "trace": f"{base}.uppercase"})
        for tok in seg.tokens:
            rows.append({"piece": f"{base}.token", "value": f"{{{{{tok}}}}}", "trace": f"{base}.tokens"})
        if seg.link.href:
            rows.append({"piece": f"{base}.link", "value": seg.link.href, "trace": f"{base}.link.href"})
        if seg.image.path:
            rows.append({"piece": f"{base}.image", "value": seg.image.path, "trace": f"{base}.image.path"})
        rows.append({"piece": f"{base}.font",
                     "value": f"{seg.font.family}/{seg.font.size}/{seg.font.weight}/{seg.font.style}",
                     "trace": f"{base}.font"})
        rows.append({"piece": f"{base}.align", "value": seg.align, "trace": f"{base}.align"})
        rows.append({"piece": f"{base}.color", "value": seg.color, "trace": f"{base}.color"})
    return rows


def check_render_trace(state: StudioState, part: str) -> List[str]:
    """INV-026 machine check: every trace path must exist in the state schema
    (empty = PASS).  Orphan output with no trace is impossible by construction
    (rows are generated per state field), but paths are re-validated."""
    from .controls import schema_leaves

    leaves = set(schema_leaves())
    problems: List[str] = []
    for row in render_header_footer_trace(state, part):
        trace = row["trace"]
        template = _template_path(trace)
        if trace in leaves or template in leaves:
            continue
        if any(l.startswith(template + ".") or l.startswith(trace + ".") for l in leaves):
            continue  # composite piece tracing to a nested model's fields
        problems.append(f"orphan render piece {row['piece']!r} (trace {trace!r} not in schema)")
    return problems


def _template_path(path: str) -> str:
    import re

    return re.sub(r"\.\d+\.", "[].", path)


def emit_document_metadata(resolved: Dict[str, Any]) -> Dict[str, Any]:
    """Typst #set document(...) payload + HTML meta tags, each with trace
    (INV-031 — no hidden metadata)."""
    typst = {
        "title": resolved["doc_meta.title"],
        "author": resolved["doc_meta.authors"],
        "description": resolved["doc_meta.description"],
        "keywords": resolved["doc_meta.keywords"],
        "date": resolved["doc_meta.date"],  # explicit only — reproducible PDFs
    }
    html_meta = [
        {"name": "title", "content": resolved["seo.title"], "trace": "seo.title"},
        {"name": "description", "content": resolved["seo.description"], "trace": "seo.description"},
        {"name": "keywords", "content": ",".join(resolved["seo.keywords"]), "trace": "seo.keywords"},
        {"name": "canonical", "content": resolved["seo.canonical_url"], "trace": "seo.canonical_url"},
        {"name": "robots",
         "content": f"{'index' if resolved['seo.robots']['index'] else 'noindex'},"
                    f"{'follow' if resolved['seo.robots']['follow'] else 'nofollow'}",
         "trace": "seo.robots"},
    ]
    return {"typst_document": typst, "html_meta": html_meta, "pdfa": resolved["doc_meta.pdfa"]}


def check_metadata_trace(resolved: Dict[str, Any], doc_meta_out: Dict[str, Any],
                         og_tags: List[tuple], twitter_tags: List[tuple]) -> List[str]:
    """INV-031 machine check: every emitted tag/value traces to a state path
    or recorded fallback (empty = PASS)."""
    problems: List[str] = []
    known = {"seo.title", "seo.description", "seo.keywords", "seo.canonical_url", "seo.robots",
             "doc_meta.title", "doc_meta.authors", "doc_meta.description", "doc_meta.keywords",
             "doc_meta.date"}
    for row in doc_meta_out["html_meta"]:
        if row["trace"] not in known and not row["trace"].startswith("fallback"):
            problems.append(f"hidden metadata {row['name']} (trace {row['trace']})")
    for tagset in (og_tags, twitter_tags):
        for _tag, _value, trace in tagset:
            if not (trace.startswith("social.") or trace.startswith("fallback")):
                problems.append(f"hidden metadata {_tag} (trace {trace})")
    typst = doc_meta_out["typst_document"]
    for key in ("title", "author", "description", "keywords", "date"):
        if key not in typst:
            problems.append(f"typst document missing {key}")
    return problems


# --------------------------------------------------------------------------
# Live previews (no compile needed)
# --------------------------------------------------------------------------
def preview_strip_svg(state: StudioState, part: str, width: int = 600, height: int = 40) -> str:
    cfg = state.header if part == "header" else state.footer
    bg = escape(cfg.background.color)
    cells = []
    x = 6
    for seg in cfg.segments:
        text = (seg.text or "").upper() if seg.uppercase else (seg.text or "")
        toks = "".join(f"[{t}]" for t in seg.tokens)
        label = escape((text + toks) or "·")
        color = escape(seg.color)
        weight = "bold" if seg.font.weight == "bold" else "normal"
        style = "italic" if seg.font.style == "italic" else "normal"
        anchor = {"left": "start", "center": "middle", "right": "end"}[seg.align]
        tx = {"left": x, "center": width // 2, "right": width - x}[seg.align]
        cells.append(
            f'<text x="{tx}" y="{height / 2 + 4}" text-anchor="{anchor}" fill="{color}" '
            f'font-family="{escape(seg.font.family)}" font-size="10" font-weight="{weight}" '
            f'font-style="{style}" letter-spacing="{escape(seg.letter_spacing)}">{label}</text>'
        )
    border = ""
    if cfg.border.style != "none":
        stroke = escape(cfg.border.color)
        if cfg.border.style == "bottom":
            border = f'<line x1="0" y1="{height - 1}" x2="{width}" y2="{height - 1}" stroke="{stroke}"/>'
        elif cfg.border.style == "top":
            border = f'<line x1="0" y1="1" x2="{width}" y2="1" stroke="{stroke}"/>'
        else:
            border = f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" fill="none" stroke="{stroke}"/>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect width="{width}" height="{height}" fill="{bg}"/>{border}{"".join(cells)}</svg>'
    )


def resolve_export_target(directory: str, filename: str) -> Path:
    """Operator-chosen export destination (prompted before export).  The
    filename must be a plain name (no separators, no traversal); the directory
    may be any writable path the operator chooses."""
    name = (filename or "").strip()
    if not name:
        raise ValueError("file name must not be empty")
    if "/" in name or "\\" in name or name in (".", "..") or ".." in name:
        raise ValueError("file name must be a plain name (no path separators)")
    if not (directory or "").strip():
        raise ValueError("directory must not be empty")
    return Path(directory.strip()) / name


def _q(s: Any) -> str:
    """Typst-safe double-quoted literal."""
    return '"' + str(s).replace('"', '\\"') + '"'


def emit_typst_source(state: StudioState, resolved: Dict[str, Any]) -> str:
    """Typst source with #set document(...) from RESOLVED metadata (reproducible:
    date emitted only when explicitly set).  Mixed-script (INV-035): the text
    set carries the primary language and the ordered font stack — the
    master.typ ``#set text(lang: ..., font: (...))`` shape."""
    dm = resolved
    authors = dm["doc_meta.authors"] or []
    lines = [
        "#set document(title: " + _q(dm["doc_meta.title"] or "") + ",",
        "  author: (" + ", ".join(_q(a) for a in authors) + "),",
    ]
    if dm["doc_meta.date"]:
        lines.append(f'  date: datetime(year: {int(dm["doc_meta.date"][:4])}, '
                     f'month: {int(dm["doc_meta.date"][5:7])}, day: {int(dm["doc_meta.date"][8:10])}),')
    font_stack = list(state.typography.font_stack) or [state.typography.font.family]
    font_tuple = "(" + ", ".join(_q(f) for f in font_stack) + ")"
    lines += [
        "  keywords: (" + ", ".join(_q(k) for k in dm["doc_meta.keywords"]) + "))",
        "#set page(paper: " + _q(state.page.media) + ", flipped: "
        + ("true" if state.page.orientation == "landscape" else "false") + ")",
        "#set text(lang: " + _q(state.typography.lang) + ", font: " + font_tuple
        + ", size: " + state.typography.font.size.text() + ")",
        "#align(center)[#text(size: 18pt, weight: " + _q("bold") + ")["
        + _q(dm["doc_meta.title"] or "Untitled") + "]]",
        "",
        dm["seo.description"] or "",
    ]
    return "\n".join(lines)


def page_diagram_svg(state: StudioState, width: int = 240, height: int = 320) -> str:
    """Live page diagram: paper box + margins + bleed (no compile)."""
    p = state.page
    def _len(v) -> float:
        if isinstance(v, Length):
            return v.mm()
        v = str(v).strip()
        for suf, mul in (("cm", 10.0), ("mm", 1.0), ("pt", 0.35)):
            if v.endswith(suf):
                try:
                    return float(v[:-len(suf)]) * mul
                except ValueError:
                    return 0.0
        try:
            return float(v)
        except ValueError:
            return 0.0

    scale = min(width / 230, height / 300)
    mt = _len(p.margin.top) * scale
    mb = _len(p.margin.bottom) * scale
    ml = _len(p.margin.inside) * scale
    mr = _len(p.margin.outside) * scale
    bt = _len(p.bleed.top) * scale
    bl = _len(p.bleed.inside) * scale
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect x="10" y="10" width="{width - 20}" height="{height - 20}" fill="#fff" stroke="#333"/>'
        f'<rect x="{10 - bl}" y="{10 - bt}" width="{width - 20 + 2 * bl}" height="{height - 20 + 2 * bt}" '
        f'fill="none" stroke="#c33" stroke-dasharray="3 2"/>'
        f'<rect x="{10 + ml}" y="{10 + mt}" width="{width - 20 - ml - mr}" height="{height - 20 - mt - mb}" '
        f'fill="#eef3f8" stroke="#79a"/>'
        f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" font-size="10" fill="#555">'
        f'{escape(p.media)} / {escape(p.orientation)}</text></svg>'
    )
