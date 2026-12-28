"""Render-trace layer (MVP 01) — INV-022 / INV-026 / INV-031.

Every rendered header/footer segment, token, link, and image — and every
emitted metadata field — traces to exactly one state path (explicit) or one
recorded fallback.  No template-injected content bypasses state.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from .registry import NUMBERING_PATTERNS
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
        toks = " ".join(f"[{t}]" for t in seg.tokens)
        label = escape(" ".join(p for p in (text, toks) if p) or "·")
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


def resolve_export_target(directory: str, filename: str, *, allowed_root: Optional[Path] = None) -> Path:
    """Operator-chosen export destination (prompted before export).  The
    filename must be a plain name (no separators, no traversal); when
    ``allowed_root`` is provided, the resolved target must remain inside it."""
    name = (filename or "").strip()
    if not name:
        raise ValueError("file name must not be empty")
    if "/" in name or "\\" in name or name in (".", "..") or ".." in name:
        raise ValueError("file name must be a plain name (no path separators)")
    if not (directory or "").strip():
        raise ValueError("directory must not be empty")
    target = Path(directory.strip()) / name
    if allowed_root is not None:
        root_resolved = Path(allowed_root).resolve()
        target_resolved = target.resolve()
        if not target_resolved.is_relative_to(root_resolved) or target_resolved == root_resolved:
            raise ValueError(f"export directory must stay inside allowed export directory ({root_resolved})")
        return target_resolved
    return target


def compile_typst_pdf(typ_path: Path, *, pdfa: bool = False, root: Optional[Path] = None) -> bytes:
    """Compile a Typst source file honoring FA-1.0.0 (vendored fonts only,
    ignore_system_fonts=True, optional PDF/A-2u archival standard).

    Compiled bytes pass through :func:`uape_layout.pdf_bleedbox.insert_bleedbox`
    so every PDF from THIS Studio compile path (preview AND export, plain AND
    PDF/A-2u) carries the literal ``/BleedBox`` primitive — Typst 0.15.2
    writes MediaBox/TrimBox only (issue #26).  Scope (issue #38, owner
    decision 2026-12-26): the book pipeline (``typst_renderer.py`` /
    ``batch_orchestrator.py``) deliberately does NOT stamp bleed boxes — its
    PDF/A-2u output is digital-distribution, and stamping there would shift
    byte-level baselines and require reopening the veraPDF controls (ADR-0012)
    with no printer or customer needing print boxes on book output.
    Idempotent, deterministic, fail-closed on unexpected writer structure.
    """
    import typst

    from ..font_assurance import FONTS_DIR
    from ..pdf_bleedbox import insert_bleedbox

    kwargs: Dict[str, Any] = {
        "font_paths": [str(FONTS_DIR.resolve())],
        "ignore_system_fonts": True,
    }
    if root is not None:
        kwargs["root"] = str(Path(root).resolve())
    if pdfa:
        kwargs["pdf_standards"] = ["a-2u"]
    return insert_bleedbox(typst.compile(str(typ_path), **kwargs))


def _q(s: Any) -> str:
    """Typst-safe string literal — FULL escaping (INV-037: strings re-serialize
    canonically; backslashes escape first so a trailing backslash can never break
    out of the literal).  Control characters are stripped."""
    text = str(s)
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    text = text.replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")
    text = "".join(ch for ch in text if ch >= " " or ch in "\\n\\t\\r")
    return '"' + text + '"'


def _pt(length: Length) -> float:
    """Typed length -> points (float, 4-decimal canonical)."""
    return round(length.mm() * 72.0 / 25.4, 4)


def _emit_length(length: Length) -> str:
    """Typed length -> Typst length literal (from the numeric value only)."""
    return length.text()


def pdf_boxes(state: StudioState) -> Dict[str, Any]:
    """PDF production boxes in mm from typed state: MediaBox = media sheet,
    TrimBox = trim, BleedBox = trim + per-side bleed (print production bar)."""
    from .registry import TRIM_DEFAULTS_MM

    p = state.page
    mw, mh = TRIM_DEFAULTS_MM.get(p.media, TRIM_DEFAULTS_MM["custom"])
    if p.media == "custom":
        mw, mh = p.trim.width.mm(), p.trim.height.mm()
    if p.orientation == "landscape":
        mw, mh = mh, mw
    tw, th = p.trim.width.mm(), p.trim.height.mm()
    bx0 = p.bleed.inside.mm()
    bx1 = p.bleed.outside.mm()
    by0 = p.bleed.top.mm()
    by1 = p.bleed.bottom.mm()
    return {
        "mediabox_mm": [round(mw, 4), round(mh, 4)],
        "trimbox_mm": [round(tw, 4), round(th, 4)],
        "bleedbox_mm": [round(tw + bx0 + bx1, 4), round(th + by0 + by1, 4)],
    }


_LINE_CONTROLS = (
    ("#set page", "page.* (media/margin/bleed/numbering)"),
    ("#set text", "typography.* (font/lang)"),
    ("#set par", "typography.line_spacing"),
    ("#set document", "doc_meta.*/seo.*"),
    ("#counter", "page.numbering.start"),
    ("#columns", "page.columns"),
    ("#let doc-title", "doc_meta.title"),
    ("#let doc-desc", "seo.description"),
)


def map_compile_error(exc_text: str, source: str) -> Dict[str, str]:
    """Map a Typst compile error to the originating control area; bounded text
    (no raw tracebacks to the operator)."""
    import re as _re

    first = str(exc_text).strip().splitlines()[0][:200] if str(exc_text).strip() else "compile error"
    hint = "document"
    m = _re.search(r"(\d+):(\d+)", str(exc_text))
    lines = source.splitlines()
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(lines):
            line = lines[idx]
            for prefix, control in _LINE_CONTROLS:
                if line.startswith(prefix):
                    hint = control
                    break
    return {"control": hint, "message": first}


def emit_typst_source(state: StudioState, resolved: Dict[str, Any]) -> str:
    """Typst source with #set document(...) from RESOLVED metadata (reproducible:
    date emitted only when explicitly set).  Page geometry is emitted from TYPED
    values only (INV-037: no operator text reaches the source):

    * bleed emitted only when > 0 (per side; inside/outside maps to left/right
      when not facing)
    * margins top/bottom/left/right OR top/bottom/inside/outside per facing —
      never both (Typst mutual exclusion); binding gutter adds to the inside side
    * numbering pattern from the closed enum; none omits numbering
    * start via ``#counter(page).update(start-1)`` when start != 1
    * columns as a ``#columns(n)[...]`` block around the body — NOT a page property
    * leading = size_pt * (line_spacing - 1) via ``#set par(leading:)``
    """
    dm = resolved
    authors = dm["doc_meta.authors"] or []
    lines = [
        "#set document(title: " + _q(dm["doc_meta.title"] or "") + ",",
        "  author: (" + ", ".join(_q(a) for a in authors) + "),",
    ]
    if dm["doc_meta.date"]:
        lines.append(f'  date: datetime(year: {int(dm["doc_meta.date"][:4])}, '
                     f'month: {int(dm["doc_meta.date"][5:7])}, day: {int(dm["doc_meta.date"][8:10])}),')

    p = state.page
    t = state.typography
    font_stack = list(t.font_stack) or [t.font.family]
    font_tuple = "(" + ", ".join(_q(f) for f in font_stack) + ")"
    lines.append("  keywords: (" + ", ".join(_q(k) for k in dm["doc_meta.keywords"]) + "))")

    # ---- #set page: media/trim, margins (exclusive pair), bleed > 0 ----
    page_args: List[str] = []
    if p.media == "custom":
        page_args.append("width: " + _emit_length(p.trim.width))
        page_args.append("height: " + _emit_length(p.trim.height))
    elif p.media == "mobile":
        from .registry import TRIM_DEFAULTS_MM

        mw, mh = TRIM_DEFAULTS_MM["mobile"]
        page_args.append("width: " + _emit_length(Length(value=mw, unit="mm")))
        page_args.append("height: " + _emit_length(Length(value=mh, unit="mm")))
    else:
        page_args.append("paper: " + _q(p.media))
    page_args.append("flipped: " + ("true" if p.orientation == "landscape" else "false"))
    if p.facing:
        inside = Length(value=p.margin.inside.value + p.margin.gutter.value, unit=p.margin.inside.unit) \
            if p.margin.gutter.unit == p.margin.inside.unit else \
            Length(value=round(p.margin.inside.mm() + p.margin.gutter.mm(), 6), unit="mm")
        page_args.append("margin: (top: " + _emit_length(p.margin.top)
                         + ", bottom: " + _emit_length(p.margin.bottom)
                         + ", inside: " + _emit_length(inside)
                         + ", outside: " + _emit_length(p.margin.outside) + ")")
        page_args.append("binding: left")
    else:
        left = Length(value=round(p.margin.inside.mm() + p.margin.gutter.mm(), 6), unit="mm")
        page_args.append("margin: (top: " + _emit_length(p.margin.top)
                         + ", bottom: " + _emit_length(p.margin.bottom)
                         + ", left: " + _emit_length(left)
                         + ", right: " + _emit_length(p.margin.outside) + ")")
    bleed_vals = (p.bleed.top.mm(), p.bleed.bottom.mm(), p.bleed.inside.mm(), p.bleed.outside.mm())
    if any(v > 0 for v in bleed_vals):
        if p.facing:
            sides = "inside: " + _emit_length(p.bleed.inside) + ", outside: " + _emit_length(p.bleed.outside)
        else:
            sides = "left: " + _emit_length(p.bleed.inside) + ", right: " + _emit_length(p.bleed.outside)
        page_args.append("bleed: (top: " + _emit_length(p.bleed.top)
                         + ", bottom: " + _emit_length(p.bleed.bottom) + ", " + sides + ")")
    fmt = p.numbering.format
    if fmt in NUMBERING_PATTERNS:
        page_args.append("numbering: " + _q(NUMBERING_PATTERNS[fmt]))
    lines.append("#set page(" + ", ".join(page_args) + ")")

    if p.numbering.start != 1:
        lines.append(f"#counter(page).update({int(p.numbering.start) - 1})")

    # ---- #set text / #set par(leading) ----
    size_pt = _pt(t.font.size)
    leading = round(size_pt * (float(t.line_spacing) - 1.0), 4)
    lines += [
        "#set text(font: " + font_tuple + ", size: " + _emit_length(t.font.size)
        + ", lang: " + _q(t.lang) + ")",
        f"#set par(leading: {leading}pt)",
    ]

    body = [
        "#let doc-title = " + _q(dm["doc_meta.title"] or "Untitled"),
        "#let doc-desc = " + _q(dm["seo.description"] or ""),
        "#align(center)[#text(size: 18pt, weight: " + _q("bold") + ")[#doc-title]]",
        "",
        "#doc-desc",
    ]
    if p.columns > 1:
        lines.append(f"#columns({int(p.columns)})[")
        lines.extend("  " + b for b in body)
        lines.append("]")
    else:
        lines.extend(body)
    return "\n".join(lines)


def page_diagram_svg(state: StudioState, width: int = 240, height: int = 320) -> str:
    """Live page diagram: paper box (orientation + trim aspect ratio), margins,
    binding gutter, and bleed (no compile)."""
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

    tw = max(_len(p.trim.width), 1.0)
    th = max(_len(p.trim.height), 1.0)
    if p.orientation == "landscape" and tw < th:
        tw, th = th, tw
    elif p.orientation == "portrait" and tw > th:
        tw, th = th, tw

    pad = 16.0
    scale = min((width - 2 * pad) / tw, (height - 2 * pad) / th)
    pw = tw * scale
    ph = th * scale
    px = (width - pw) / 2
    py = (height - ph) / 2

    mt = _len(p.margin.top) * scale
    mb = _len(p.margin.bottom) * scale
    ml = _len(p.margin.inside) * scale
    mr = _len(p.margin.outside) * scale
    gut = max(_len(p.margin.gutter), 0.0) * scale
    bt = _len(p.bleed.top) * scale
    bl = _len(p.bleed.inside) * scale

    gutter_rect = ""
    if gut > 0:
        gutter_rect = (
            f'<rect data-role="gutter" x="{px + ml:.2f}" y="{py:.2f}" '
            f'width="{gut:.2f}" height="{ph:.2f}" fill="#fde68a" fill-opacity="0.55" stroke="#d97706" stroke-dasharray="2 2"/>'
        )
    content_x = px + ml + gut
    content_w = max(pw - ml - mr - gut, 1.0)
    content_h = max(ph - mt - mb, 1.0)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        f'<rect data-role="paper" x="{px:.2f}" y="{py:.2f}" width="{pw:.2f}" height="{ph:.2f}" fill="#fff" stroke="#333"/>'
        f'<rect data-role="bleed" x="{px - bl:.2f}" y="{py - bt:.2f}" width="{pw + 2 * bl:.2f}" height="{ph + 2 * bt:.2f}" '
        f'fill="none" stroke="#c33" stroke-dasharray="3 2"/>'
        f'{gutter_rect}'
        f'<rect data-role="content" x="{content_x:.2f}" y="{py + mt:.2f}" width="{content_w:.2f}" height="{content_h:.2f}" '
        f'fill="#eef3f8" stroke="#79a"/>'
        f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" font-size="10" fill="#555">'
        f'{escape(p.media)} / {escape(p.orientation)}</text></svg>'
    )
