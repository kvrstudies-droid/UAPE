"""Shared, renderer-independent safety and output checks.

This module deliberately has no Cairo dependency. It can run in the parser,
worker, compiler wrapper, standalone card renderer, and a CI/agent harness.
"""

import argparse
import json
import logging
import math
import re
import struct
import tempfile
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, List, Literal, Optional, Sequence, Tuple
from xml.etree import ElementTree as ET

from uape_layout.schema import DiagnosticCalloutNode, DocumentBlock, ImageNode, ParagraphNode, StemPlotNode, TextSpan

LOGGER = logging.getLogger(__name__)
FigurePolicy = Literal["auto", "strict", "diagnostic"]
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
MAX_SVG_BYTES = 4 * 1024 * 1024
MAX_SVG_ELEMENTS = 20000
MAX_SVG_DEPTH = 100
MAX_SVG_DIMENSION = 10000.0


class FigureSpecError(ValueError):
    """Invalid/unsupported author input; never silently reinterpret it."""


class FigureRenderError(RuntimeError):
    """A valid input could not be rendered safely or passed an output check."""


class FigureLayoutError(FigureRenderError):
    """A valid figure cannot fit without ambiguous or clipped geometry."""


class FigureOutputError(FigureRenderError):
    """The output did not preserve a figure's expected representation."""


def figure_policy(value: str) -> FigurePolicy:
    if value not in ("auto", "strict", "diagnostic"):
        raise ValueError("Figure policy must be 'auto', 'strict', or 'diagnostic'.")
    return value  # type: ignore[return-value]


def should_degrade(error: Exception, policy: FigurePolicy) -> bool:
    """Auto degrades runtime/layout errors, not malformed/unsupported input."""
    return policy == "diagnostic" or (policy == "auto" and not isinstance(error, FigureSpecError))


def log_figure_failure(renderer: str, figure_id: str, error: Exception) -> None:
    LOGGER.warning("%s figure %s failed: %s: %s", renderer, figure_id, type(error).__name__, error)


def figure_fallback_blocks(block: ImageNode | StemPlotNode, diagnostic: DiagnosticCalloutNode) -> Tuple[List[DocumentBlock], DiagnosticCalloutNode]:
    """Preserve captions/content and exact declared slot dimensions on failure."""
    blocks: List[DocumentBlock] = []
    width = height = None
    if isinstance(block, ImageNode):
        width, height = block.width_pt, block.height_pt
    else:
        width = block.padded_width_pt or block.width_pt
        height = block.padded_height_pt
    preserved_alt = block.alt_text if isinstance(block, ImageNode) else None
    if width is not None and height is not None:
        diagnostic = diagnostic.model_copy(update={
            "slot_width_pt": width,
            "slot_height_pt": height,
            "preserved_alt_text": preserved_alt,
            "pending_manual_insertion": True,
            "reader_message": "Figure unavailable. Exact-size slot reserved for manual insertion.",
        })
    elif preserved_alt:
        diagnostic = diagnostic.model_copy(update={"preserved_alt_text": preserved_alt})
    if block.caption:
        blocks.append(ParagraphNode(id=f"{block.id}_caption", lang=block.lang, spans=[TextSpan(text=block.caption, bold=True)]))
    summary = block.fallback_summary if isinstance(block, ImageNode) else None
    if summary:
        blocks.append(ParagraphNode(id=f"{block.id}_fallback", lang=block.lang, spans=[TextSpan(text=summary)]))
        # Keep the dimensioned manual-insertion marker visible even when a
        # semantic text summary is also available.
        if not diagnostic.pending_manual_insertion:
            diagnostic = diagnostic.model_copy(update={"reader_visible": False})
    if isinstance(block, ImageNode) and block.figure_id and not diagnostic.figure_id:
        diagnostic = diagnostic.model_copy(update={"figure_id": block.figure_id})
    blocks.append(diagnostic)
    return blocks, diagnostic


def _local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


def _dimension(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    match = re.fullmatch(r"\s*([+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(px|pt|pc|in|cm|mm)?\s*", value)
    if not match:
        return None
    number = float(match.group(1))
    multiplier = {None: 1.0, "px": 1.0, "pt": 1.0, "pc": 12.0, "in": 72.0, "cm": 72 / 2.54, "mm": 72 / 25.4}[match.group(2)]
    return number * multiplier


@dataclass(frozen=True)
class SvgAudit:
    width: float
    height: float
    drawable_count: int
    glyph_uses: int


_FORBIDDEN_SVG_TAGS = {"script", "foreignobject", "animate", "animatemotion", "animatetransform", "set", "discard"}
_DEFINITION_TAGS = {"defs", "symbol", "clippath", "mask", "pattern", "lineargradient", "radialgradient", "metadata", "style", "title", "desc"}
_DRAWABLE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "image"}
_SAFE_DOCTYPE = re.compile(
    r'<!DOCTYPE\s+svg\s+PUBLIC\s+["\']-//W3C//DTD SVG 1\.1//EN["\']\s+'
    r'["\']http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd["\']\s*>'
)
_URL_IN_VALUE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)


def _svg_style(element: ET.Element) -> dict:
    style = dict(element.attrib)
    for part in (element.get("style") or "").split(";"):
        if ":" in part:
            key, value = part.split(":", 1)
            style[key.strip().lower()] = value.strip().split("!", 1)[0].strip()
    return style


def _svg_hidden(element: ET.Element) -> bool:
    style = _svg_style(element)
    opacity = style.get("opacity", "1").strip().lower()
    return style.get("display", "").strip().lower() == "none" or style.get("visibility", "").strip().lower() in {"hidden", "collapse"} or opacity in {"0", "0.0", "0%"}


def _svg_reference(value: str, tag: str) -> bool:
    value = value.strip()
    if value.startswith("#") and len(value) > 1:
        return True
    # Matplotlib may embed raster data inside an SVG; never permit an SVG or external URL.
    return tag == "image" and bool(re.fullmatch(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]+", value))


def audit_svg(svg: str | bytes, *, require_visible: bool = True) -> SvgAudit:
    """Validate static, local SVG; reject scripts/entities/external resources and blank output."""
    data = svg.encode("utf-8") if isinstance(svg, str) else svg
    if not data or len(data) > MAX_SVG_BYTES:
        raise FigureOutputError(f"SVG is empty or exceeds the {MAX_SVG_BYTES}-byte safety limit.")
    text = data.decode("utf-8", errors="strict")
    if re.search(r"<!ENTITY\b|<!DOCTYPE[^>]*\[", text, re.IGNORECASE):
        raise FigureOutputError("SVG entity declarations/internal DTD subsets are forbidden.")
    if re.search(r"<!DOCTYPE", text, re.IGNORECASE) and not _SAFE_DOCTYPE.search(text):
        raise FigureOutputError("SVG uses an unapproved external DTD.")
    if re.search(r"@import|javascript\s*:|expression\s*\(", text, re.IGNORECASE):
        raise FigureOutputError("SVG contains a forbidden CSS/JavaScript resource.")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError) as exc:
        raise FigureOutputError(f"Invalid SVG XML: {exc}") from exc
    if _local_name(root.tag) != "svg" or (root.tag.startswith("{") and not root.tag.startswith("{" + SVG_NAMESPACE + "}")):
        raise FigureOutputError("Output root is not an SVG element.")

    viewbox = root.get("viewBox")
    if viewbox:
        parts = re.split(r"[\s,]+", viewbox.strip())
        if len(parts) != 4:
            raise FigureOutputError("SVG viewBox must have four finite values.")
        try:
            x0, y0, width, height = map(float, parts)
        except ValueError as exc:
            raise FigureOutputError("SVG viewBox must have four finite values.") from exc
        if not all(math.isfinite(value) for value in (x0, y0, width, height)):
            raise FigureOutputError("SVG viewBox contains non-finite coordinates.")
    else:
        width = _dimension(root.get("width"))
        height = _dimension(root.get("height"))
    if width is None or height is None or not (0 < width <= MAX_SVG_DIMENSION and 0 < height <= MAX_SVG_DIMENSION):
        raise FigureOutputError("SVG dimensions must be finite, positive, and at most 10000 units.")

    ids = {element.get("id") for element in root.iter() if element.get("id")}
    if len(ids) > MAX_SVG_ELEMENTS:
        raise FigureOutputError("SVG exceeds the element safety limit.")
    stack = [(root, 0, False, False)]
    count = drawable = glyphs = 0
    while stack:
        element, depth, in_definition, inherited_hidden = stack.pop()
        hidden = inherited_hidden or _svg_hidden(element)
        count += 1
        if count > MAX_SVG_ELEMENTS or depth > MAX_SVG_DEPTH:
            raise FigureOutputError("SVG exceeds the element/depth safety limit.")
        tag = _local_name(element.tag)
        if tag in _FORBIDDEN_SVG_TAGS:
            raise FigureOutputError(f"SVG contains forbidden static-content element '{tag}'.")
        for key, value in element.attrib.items():
            attr = _local_name(key)
            if attr.startswith("on"):
                raise FigureOutputError(f"SVG event attribute '{attr}' is forbidden.")
            if attr in {"href", "src"} and not _svg_reference(value, tag):
                raise FigureOutputError("SVG references an external or unsafe resource.")
            if attr == "href" and value.startswith("#") and value[1:] not in ids:
                raise FigureOutputError("SVG contains a dangling local reference.")
            for match in _URL_IN_VALUE.finditer(value):
                ref = match.group(2).strip()
                if not ref.startswith("#") or ref[1:] not in ids:
                    raise FigureOutputError("SVG contains an external or dangling CSS reference.")
        if tag == "style":
            for match in _URL_IN_VALUE.finditer(element.text or ""):
                ref = match.group(2).strip()
                if not ref.startswith("#") or ref[1:] not in ids:
                    raise FigureOutputError("SVG style references an external or dangling resource.")
        if not in_definition and not hidden and tag in _DRAWABLE_TAGS:
            style = _svg_style(element)
            if style.get("fill", "").lower() == "none" and style.get("stroke", "").lower() == "none":
                pass
            elif tag == "path" and not element.get("d", "").strip():
                pass
            elif tag == "text" and not (element.text or "").strip() and not any((child.text or "").strip() for child in element.iter()):
                pass
            else:
                drawable += 1
        if not in_definition and not hidden and tag == "use":
            glyphs += 1
        for child in reversed(list(element)):
            stack.append((child, depth + 1, in_definition or tag in _DEFINITION_TAGS, hidden))
    if require_visible and drawable + glyphs == 0:
        raise FigureOutputError("SVG has no visible drawing, text, or referenced glyphs.")
    return SvgAudit(width, height, drawable, glyphs)


def audit_png(data: bytes) -> Tuple[int, int]:
    """Validate PNG signature and IHDR without decoding untrusted pixel data."""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise FigureOutputError("Output is not a valid PNG with an IHDR header.")
    width, height = struct.unpack(">II", data[16:24])
    if not 0 < width <= 20000 or not 0 < height <= 20000:
        raise FigureOutputError("PNG dimensions are empty or exceed the 20000-pixel limit.")
    return width, height


def _normal_text(text: str) -> str:
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return " ".join(text.split())


def _telugu_key(text: str) -> str:
    # PyMuPDF can emit duplicated Telugu vowel signs/bases from complex shaping.
    # Compare the base-letter skeleton and retain ASCII anchors separately.
    text = "".join(ch for ch in unicodedata.normalize("NFC", text) if unicodedata.category(ch) not in {"Cf", "Mn", "Mc", "Me"})
    text = re.sub(r"([\u0c00-\u0c7f])\1+", r"\1", text)
    return " ".join(text.split())


def _caption_matches(expected: str, candidates: Sequence[str]) -> bool:
    expected_normal = _normal_text(expected)
    if any(expected_normal in _normal_text(candidate) for candidate in candidates):
        return True
    if not any("\u0c00" <= ch <= "\u0c7f" for ch in expected):
        return False
    expected_key = _telugu_key(expected)
    anchors = re.findall(r"[A-Za-z0-9]+(?:[.\-–][A-Za-z0-9]+)*", expected)
    for candidate in candidates:
        candidate_key = _telugu_key(candidate)
        if not all(anchor.casefold() in candidate_key.casefold() for anchor in anchors):
            continue
        if expected_key in candidate_key or SequenceMatcher(None, expected_key, candidate_key, autojunk=False).ratio() >= 0.90:
            return True
    return False


@dataclass(frozen=True)
class PdfFigureIssue:
    figure_id: str
    code: str
    detail: str
    external_id: Optional[str] = None


def _color_is_visible(color: Any) -> bool:
    if color is None:
        return False
    if isinstance(color, (float, int)):
        return float(color) < 0.98
    if isinstance(color, (tuple, list)) and color:
        return any(float(value) < 0.98 for value in color)
    return False


def _padded_drawing_rect(drawing: dict, pad: float = 0.75) -> "pymupdf.Rect":
    """Drawing rect padded so axis-aligned strokes still intersect.

    PyMuPDF reports a horizontal/vertical line's bbox with zero height/width
    and treats such rects as empty, so a plain ``intersects`` misses them —
    a figure whose only ink is an axis-aligned stroke would look blank.
    """
    import pymupdf

    rect = pymupdf.Rect(drawing["rect"])
    if rect.y0 == rect.y1:
        rect.y0 -= pad
        rect.y1 += pad
    if rect.x0 == rect.x1:
        rect.x0 -= pad
        rect.x1 += pad
    return rect


def audit_pdf_figures(
    pdf_bytes: bytes,
    blocks: Sequence[DocumentBlock],
    probes: Sequence[dict],
) -> List[PdfFigureIssue]:
    """Check every figure's own probe, vector/raster ink, caption, and PDF alt.

    Vector drawings are not embedded raster images; PyMuPDF exposes them via
    get_drawings(). The check is scoped to each figure's rectangle, not the page.
    """
    import pymupdf

    figures = [block for block in blocks if isinstance(block, (ImageNode, StemPlotNode))]
    if not figures:
        return []
    issues: List[PdfFigureIssue] = []
    by_id = {str(probe.get("id")): probe for probe in probes}
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        alt_counts = Counter()
        for xref in range(1, doc.xref_length()):
            kind, value = doc.xref_get_key(xref, "Alt")
            if kind == "string":
                alt_counts[_normal_text(value)] += 1
        expected_alts = Counter(_normal_text(figure.alt_text) for figure in figures if figure.alt_text.strip())
        for figure in figures:
            def issue(code: str, detail: str) -> PdfFigureIssue:
                return PdfFigureIssue(figure.id, code, detail, figure.figure_id if isinstance(figure, ImageNode) else None)

            if not figure.alt_text.strip():
                issues.append(issue("missing_alt", "Figure has no alternative description."))
            elif alt_counts[_normal_text(figure.alt_text)] < expected_alts[_normal_text(figure.alt_text)]:
                issues.append(issue("missing_pdf_alt", "Alternative description is absent from PDF structure."))
            probe = by_id.get(figure.id)
            if probe is None:
                issues.append(issue("missing_probe", "Figure is absent from compiler probes."))
                continue
            page_num = int(probe.get("page", 0))
            if page_num < 1 or page_num > len(doc):
                issues.append(issue("invalid_page", "Figure probe is outside the PDF."))
                continue
            page = doc[page_num - 1]
            x = float(probe.get("x", 0))
            y = float(probe.get("y", 0))
            width = float(probe.get("width_pt", 0))
            height = float(probe.get("height_pt", 0))
            caption_h = float(probe.get("caption_height_pt", 0))
            available = float(probe.get("available_width_pt") or (page.rect.width - 2 * x))
            if available > width + 1 and (isinstance(figure, ImageNode) or figure.wrap_mode == "none"):
                x += (available - width) / 2
            if width <= 0 or height <= 0 or x < -1 or y < -1 or x + width > page.rect.width + 1 or y + height > page.rect.height + 1:
                issues.append(issue("bounds", "Figure probe is empty or clipped by the page."))
                continue
            rect = pymupdf.Rect(x + 1, y + 1, x + width - 1, y + max(1, height - caption_h) - 1)
            if rect.is_empty:
                continue
            drawings = page.get_drawings()
            visible = [
                drawing for drawing in drawings
                if _padded_drawing_rect(drawing).intersects(rect)
                and (_color_is_visible(drawing.get("color")) or _color_is_visible(drawing.get("fill")))
            ]
            images = [image for image in page.get_image_info() if pymupdf.Rect(image["bbox"]).intersects(rect)]
            if not visible and not images:
                issues.append(issue("blank_figure", "No non-white vector drawing or raster image occurs inside the figure probe."))
            if figure.caption:
                caption_span = caption_h if caption_h > 0 else 20.0
                caption_rect = pymupdf.Rect(
                    x - 1, y + max(0.0, height - caption_span - 3), x + width + 1, y + height + 6,
                )
                candidates = [str(block[4]) for block in page.get_text("blocks", clip=caption_rect) if len(block) > 4]
                if not _caption_matches(figure.caption, candidates):
                    issues.append(issue("missing_caption", "Figure caption is absent from its rendered probe."))
    return issues


def require_pdf_figures(pdf_bytes: bytes, blocks: Sequence[DocumentBlock], probes: Sequence[dict]) -> None:
    issues = audit_pdf_figures(pdf_bytes, blocks, probes)
    if issues:
        raise FigureOutputError("; ".join(f"{issue.external_id or issue.figure_id}: {issue.code}: {issue.detail}" for issue in issues))


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", prefix=".uape-report-", suffix=".json", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit renderer outputs and emit machine-readable agent triggers; never executes STEM code.")
    parser.add_argument("--svg", action="append", type=Path, default=[])
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--manifest", type=Path, help="Serialized DocumentManifest JSON for PDF figure checks")
    parser.add_argument("--probes", type=Path, help="Compiler probe JSON for PDF figure checks")
    parser.add_argument("--markdown", action="append", type=Path, default=[], help="Parse and audit native declarative figures without executing STEM")
    parser.add_argument("--font-path", action="append", type=Path, default=[], help="Additional font directory for native Markdown figures")
    parser.add_argument("--policy", choices=("auto", "strict", "diagnostic"), default="strict", help="Markdown degradation policy (default: strict)")
    parser.add_argument("--output-dir", type=Path, help="Optional directory for native SVG evidence from Markdown")
    parser.add_argument("--report", type=Path, help="Atomically write the same JSON report to this path")
    parser.add_argument("--allow-diagnostics", action="store_true", help="Return success for Markdown fallbacks that produced diagnostics")
    args = parser.parse_args(argv)
    if not args.svg and not args.pdf and not args.markdown:
        parser.error("provide --svg, --pdf, and/or --markdown")
    if args.pdf and not (args.manifest and args.probes):
        parser.error("--pdf requires --manifest and --probes")
    if args.output_dir and not args.markdown:
        parser.error("--output-dir requires --markdown")

    result: dict = {"schema_version": "1.0.0", "status": "pass", "agent_trigger": False, "svg": {}, "pdf": [], "markdown": {}, "errors": []}
    diagnostics_found = False
    for path in args.svg:
        try:
            result["svg"][str(path)] = asdict(audit_svg(path.read_bytes()))
        except (FigureOutputError, OSError, ValueError) as exc:
            result["svg"][str(path)] = {"error": str(exc)}
            result["errors"].append({"renderer": "svg", "figure_id": str(path), "code": "svg_audit_failed", "detail": str(exc)})
    if args.pdf:
        try:
            from uape_layout.schema import DocumentManifest

            manifest = DocumentManifest.model_validate_json(args.manifest.read_text(encoding="utf-8"))
            probes = json.loads(args.probes.read_text(encoding="utf-8"))
            result["pdf"] = [asdict(issue) for issue in audit_pdf_figures(args.pdf.read_bytes(), manifest.blocks, probes)]
        except (FigureOutputError, OSError, ValueError) as exc:
            result["errors"].append({"renderer": "pdf", "figure_id": str(args.pdf), "code": "pdf_audit_failed", "detail": str(exc)})
    if args.markdown:
        from urllib.parse import unquote

        from uape_layout.parsers import parse_markdown_to_manifest

        for path in args.markdown:
            entry: dict = {"figures": [], "diagnostics": [], "stem_fences": 0, "stem_executed": False}
            result["markdown"][str(path)] = entry
            try:
                manifest = parse_markdown_to_manifest(path.read_text(encoding="utf-8"), figure_font_paths=args.font_path, figure_policy=args.policy)
                for block in manifest.blocks:
                    if isinstance(block, DiagnosticCalloutNode):
                        diagnostics_found = True
                        entry["diagnostics"].append({
                            "figure_id": block.figure_id or block.source_id,
                            "source_id": block.source_id, "summary": block.summary,
                            "reader_visible": block.reader_visible, "detail": block.stderr_excerpt,
                        })
                    elif isinstance(block, StemPlotNode):
                        entry["stem_fences"] += 1
                    elif isinstance(block, ImageNode):
                        figure = {"id": block.id, "figure_id": block.figure_id, "caption": block.caption, "fallback_available": bool(block.fallback_summary)}
                        if block.asset_rel_path.startswith("data:image/svg+xml,"):
                            raw = block.asset_rel_path.split(",", 1)[1]
                            svg = raw if raw.lstrip().startswith("<") else unquote(raw)
                            figure["svg"] = asdict(audit_svg(svg))
                            if args.output_dir:
                                args.output_dir.mkdir(parents=True, exist_ok=True)
                                target = args.output_dir / f"{block.id}.svg"
                                target.write_text(svg, encoding="utf-8")
                                figure["evidence"] = str(target)
                        entry["figures"].append(figure)
            except (FigureOutputError, OSError, ValueError, RuntimeError) as exc:
                entry["error"] = str(exc)
                result["errors"].append({"renderer": "markdown", "figure_id": str(path), "code": type(exc).__name__, "detail": str(exc)})

    result["agent_trigger"] = bool(result["errors"] or result["pdf"] or diagnostics_found)
    if result["agent_trigger"]:
        result["agent_action"] = "inspect figure diagnostics, renderer output and probe evidence; preserve the manuscript and rerun this harness after correction"
    failed = bool(result["errors"] or result["pdf"] or (diagnostics_found and not args.allow_diagnostics))
    result["status"] = "fail" if failed else "pass"
    if args.report:
        try:
            _write_report(args.report, result)
        except OSError as exc:
            result["errors"].append({"renderer": "harness", "figure_id": str(args.report), "code": "report_write_failed", "detail": str(exc)})
            result["status"] = "fail"
            result["agent_trigger"] = True
            failed = True
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
