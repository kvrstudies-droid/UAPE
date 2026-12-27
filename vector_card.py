import math
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import List, Literal, Optional, Sequence, Tuple
from xml.sax.saxutils import escape, quoteattr

import cairo
import uharfbuzz as hb
from shapely.affinity import translate
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from uape_layout.contour_engine import ContourExtractionEngine
from uape_layout.rendering_harness import FigureLayoutError, audit_png, audit_svg
from uape_layout.color_engine import ThemeTokens as _CeThemeTokens
from uape_layout.color_engine import contrast_ratio as _ce_contrast_ratio
from uape_layout.color_engine import hex_to_rgb01 as _ce_hex_to_rgb01


class CardLayoutError(FigureLayoutError):
    """A card cannot preserve its content within the requested canvas."""


@dataclass(frozen=True)
class CardSpec:
    width_pt: float = 600.0
    height_pt: float = 340.0
    margin_pt: float = 28.0
    font_size_pt: float = 13.0
    line_height_pt: float = 18.0
    bg_rgb: Tuple[float, float, float] = (0.985, 0.985, 0.992)
    text_rgb: Tuple[float, float, float] = (0.10, 0.12, 0.16)
    accent_rgb: Tuple[float, float, float] = (0.04, 0.34, 0.62)

    def __post_init__(self) -> None:
        for name in ("width_pt", "height_pt", "margin_pt", "font_size_pt", "line_height_pt"):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise CardLayoutError(f"Card {name} must be finite and positive.")
        if self.width_pt < 1 or self.height_pt < 1 or self.width_pt > 10000 or self.height_pt > 10000:
            raise CardLayoutError("Card canvas dimensions must be between 1 and 10000 points.")
        if self.width_pt <= 2 * self.margin_pt or self.height_pt <= 2 * self.margin_pt:
            raise CardLayoutError("Card margins must leave positive printable width and height.")
        if self.font_size_pt > 1000:
            raise CardLayoutError("Card font size must not exceed 1000 points.")
        if self.line_height_pt < self.font_size_pt * 1.05:
            raise CardLayoutError("Card line height must be at least 105% of the font size.")
        for name in ("bg_rgb", "text_rgb", "accent_rgb"):
            values = getattr(self, name)
            if len(values) != 3 or any(not math.isfinite(value) or not 0 <= value <= 1 for value in values):
                raise CardLayoutError(f"Card {name} must contain three finite values between 0 and 1.")

    @classmethod
    def from_engine_theme(cls, theme: object, **overrides: object) -> "CardSpec":
        """Build a card spec from a CE-1.0.0 ``ThemeTokens`` (or its dict):
        paper→bg, ink→text, accent→accent.  Cairo consumes 0..1 floats;
        the engine remains the single colour source (ADR-0015)."""
        if isinstance(theme, _CeThemeTokens):
            tokens = theme.to_typst_dict()
        elif isinstance(theme, dict):
            tokens = theme
        else:
            raise CardLayoutError(f"from_engine_theme needs ThemeTokens or dict, got {type(theme).__name__}")
        try:
            mapped = {
                "bg_rgb": _ce_hex_to_rgb01(tokens["paper"]),
                "text_rgb": _ce_hex_to_rgb01(tokens["ink"]),
                "accent_rgb": _ce_hex_to_rgb01(tokens["accent"]),
            }
        except KeyError as exc:
            raise CardLayoutError(f"theme tokens missing required key: {exc}") from exc
        mapped.update(overrides)  # type: ignore[arg-type]
        return cls(**mapped)  # type: ignore[arg-type]


def card_contrast_report(spec: CardSpec) -> dict:
    """WCAG contrast facts for a card spec (CE-1.0.0 advisory).

    Advisory by design: ``CardSpec.__post_init__`` validation is
    unchanged (existing cards must not break), but new callers can gate
    on this report — text and accent both >= 4.5:1 on the background is
    the studio/card acceptance floor used in ADR-0015.
    """
    return {
        "text_on_bg": round(_ce_contrast_ratio(spec.text_rgb, spec.bg_rgb), 4),
        "accent_on_bg": round(_ce_contrast_ratio(spec.accent_rgb, spec.bg_rgb), 4),
    }


class HarfBuzzCairoCardRenderer:
    """
    Standalone single-page fixed-canvas vector renderer combining uharfbuzz
    OpenType shaping + vector glyph outline drawing with Stage 3's 1D X-shadow
    scanline solver for arbitrary contour text wrapping.
    """

    def __init__(self, font_path: Path, fallback_font_paths: Sequence[Path] = ()) -> None:
        self.font_path = Path(font_path).resolve()
        font_bytes = self.font_path.read_bytes()
        self.hb_face = hb.Face(font_bytes)
        self.hb_font = hb.Font(self.hb_face)
        self.upem = float(self.hb_face.upem or 1000)
        self.fallback_font_paths = [Path(path).resolve() for path in fallback_font_paths]

    def _missing_glyphs(self, font: hb.Font, text: str) -> List[str]:
        missing = set()
        for char in text:
            if char.isspace() or unicodedata.category(char) == "Cf":
                continue
            if unicodedata.category(char) in {"Mn", "Me"} and self._script(char) is None:
                continue
            glyph = font.get_nominal_glyph(ord(char))
            if glyph is None or glyph == 0:
                missing.add(f"U+{ord(char):04X}")
        return sorted(missing)

    def _font_for_text(self, text: str) -> hb.Font:
        primary = hb.Font(self.hb_face)
        if not self._missing_glyphs(primary, text):
            return primary
        for path in self.fallback_font_paths:
            try:
                candidate = hb.Font(hb.Face(path.read_bytes()))
            except (OSError, ValueError):
                continue
            if not self._missing_glyphs(candidate, text):
                return candidate
        missing = ", ".join(self._missing_glyphs(primary, text)[:12])
        raise CardLayoutError(f"Card font lacks glyphs for {missing}; supply a covering fallback font.")

    @staticmethod
    def _script(char: str) -> Optional[str]:
        if char.isspace() or unicodedata.category(char)[0] in {"P", "S", "Z", "C"}:
            return None
        name = unicodedata.name(char, "")
        prefix = name.split(" ", 1)[0] if name else ""
        if prefix in {"LATIN", "TELUGU", "DEVANAGARI", "BENGALI", "GUJARATI", "GURMUKHI", "ORIYA", "TAMIL", "KANNADA", "MALAYALAM", "GREEK", "CYRILLIC", "ARABIC", "HEBREW", "CJK", "HIRAGANA", "KATAKANA", "HANGUL", "THAI", "LAO", "MYANMAR", "GEORGIAN", "ARMENIAN"}:
            return prefix
        return prefix if char.isalpha() and prefix not in {"COMBINING", "MODIFIER"} else None

    def _font_runs(self, text: str) -> List[Tuple[str, hb.Font]]:
        """Select a covering font per script run; never substitute a tofu glyph."""
        groups: List[Tuple[str, Optional[str]]] = []
        current_script: Optional[str] = None
        current: List[str] = []
        for char in text:
            script = self._script(char)
            if script is not None and current_script is not None and script != current_script:
                groups.append(("".join(current), current_script))
                current = []
            if script is not None:
                current_script = script
            current.append(char)
        if current:
            groups.append(("".join(current), current_script))
        runs: List[Tuple[str, hb.Font]] = []
        for group, _ in groups:
            try:
                selected = self._font_for_text(group)
            except CardLayoutError:
                # Common punctuation can be supplied by the primary font even if
                # the script-specific fallback omits it; preserve script shaping.
                chunks: List[Tuple[str, hb.Font]] = []
                chunk: List[str] = []
                for char in group:
                    if self._script(char) is None and not char.isspace() and not self._missing_glyphs(self.hb_font, char):
                        if chunk:
                            chunk_text = "".join(chunk)
                            chunks.append((chunk_text, self._font_for_text(chunk_text)))
                            chunk = []
                        chunks.append((char, self.hb_font))
                    else:
                        chunk.append(char)
                if chunk:
                    chunk_text = "".join(chunk)
                    chunks.append((chunk_text, self._font_for_text(chunk_text)))
                if not chunks:
                    raise
                runs.extend(chunks)
            else:
                runs.append((group, selected))
        return runs

    def _shape_run(self, text: str, font_size_pt: float, font: Optional[hb.Font] = None) -> Tuple[List[int], List[Tuple[float, float, float]]]:
        """
        Shapes `text` with HarfBuzz and returns (glyph_ids, [(x_off, y_off, x_adv), ...])
        in typographic points (pt).
        """
        scale_int = int(round(font_size_pt * 64.0))
        active_font = font or self.hb_font
        active_font.scale = (scale_int, scale_int)

        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(active_font, buf)

        glyph_ids: List[int] = []
        metrics: List[Tuple[float, float, float]] = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            if info.codepoint == 0 and info.cluster < len(text):
                char = text[info.cluster]
                if not char.isspace() and unicodedata.category(char) != "Cf":
                    raise CardLayoutError(f"Card shaping produced a missing glyph for U+{ord(char):04X}.")
            glyph_ids.append(int(info.codepoint))
            metrics.append(
                (
                    pos.x_offset / 64.0,
                    pos.y_offset / 64.0,
                    pos.x_advance / 64.0,
                )
            )
        return glyph_ids, metrics

    def measure_text_width_pt(self, text: str, font_size_pt: float, font: Optional[hb.Font] = None) -> float:
        if font is not None:
            _, metrics = self._shape_run(text, font_size_pt, font)
            return sum(m[2] for m in metrics)
        return sum(
            sum(m[2] for m in self._shape_run(run, font_size_pt, selected)[1])
            for run, selected in self._font_runs(text)
        )

    def _draw_shaped_run(
        self,
        ctx: cairo.Context,
        text: str,
        font_size_pt: float,
        baseline_x: float,
        baseline_y: float,
        font: Optional[hb.Font] = None,
    ) -> float:
        """
        Draws shaped HarfBuzz glyph outlines directly onto `ctx` using DrawFuncs,
        eliminating glyph-ID mismatches with Cairo's default font face.
        """
        if font is None:
            total = 0.0
            for run, selected in self._font_runs(text):
                total += self._draw_shaped_run(ctx, run, font_size_pt, baseline_x + total, baseline_y, selected)
            return total
        active_font = font
        glyph_ids, metrics = self._shape_run(text, font_size_pt, active_font)
        pen_x = baseline_x
        pen_y = baseline_y

        for gid, (x_off, y_off, x_adv) in zip(glyph_ids, metrics):
            gx = pen_x + x_off
            gy = pen_y - y_off

            # Track current point in glyph space for exact quadratic -> cubic conversion
            state = [0.0, 0.0]

            def _to_dev(px: float, py: float) -> Tuple[float, float]:
                # HarfBuzz font scale is (font_size * 64); Y is up in font space, down in Cairo
                return (gx + px / 64.0, gy - py / 64.0)

            def move_to(x: float, y: float, _data: object) -> None:
                dx, dy = _to_dev(x, y)
                ctx.move_to(dx, dy)
                state[0], state[1] = x, y

            def line_to(x: float, y: float, _data: object) -> None:
                dx, dy = _to_dev(x, y)
                ctx.line_to(dx, dy)
                state[0], state[1] = x, y

            def quadratic_to(cx: float, cy: float, x: float, y: float, _data: object) -> None:
                x0, y0 = state[0], state[1]
                c1x = x0 + (2.0 / 3.0) * (cx - x0)
                c1y = y0 + (2.0 / 3.0) * (cy - y0)
                c2x = x + (2.0 / 3.0) * (cx - x)
                c2y = y + (2.0 / 3.0) * (cy - y)
                d1x, d1y = _to_dev(c1x, c1y)
                d2x, d2y = _to_dev(c2x, c2y)
                dx, dy = _to_dev(x, y)
                ctx.curve_to(d1x, d1y, d2x, d2y, dx, dy)
                state[0], state[1] = x, y

            def cubic_to(
                c1x: float, c1y: float, c2x: float, c2y: float, x: float, y: float, _data: object
            ) -> None:
                d1x, d1y = _to_dev(c1x, c1y)
                d2x, d2y = _to_dev(c2x, c2y)
                dx, dy = _to_dev(x, y)
                ctx.curve_to(d1x, d1y, d2x, d2y, dx, dy)
                state[0], state[1] = x, y

            def close_path(_data: object) -> None:
                ctx.close_path()

            funcs = hb.DrawFuncs()
            funcs.set_move_to_func(move_to, None)
            funcs.set_line_to_func(line_to, None)
            funcs.set_quadratic_to_func(quadratic_to, None)
            funcs.set_cubic_to_func(cubic_to, None)
            funcs.set_close_path_func(close_path, None)

            active_font.draw_glyph(gid, funcs)
            ctx.fill()
            pen_x += x_adv

        return pen_x - baseline_x

    def _plan_lines(
        self, body_text: str, cfg: CardSpec, obstacle: BaseGeometry, title_baseline: float, font: Optional[hb.Font]
    ) -> Tuple[List[Tuple[str, float, float]], int]:
        words = body_text.split()
        word_idx = 0
        y_top = title_baseline + 16.0
        col_left, col_right = cfg.margin_pt, cfg.width_pt - cfg.margin_pt
        lines: List[Tuple[str, float, float]] = []
        while word_idx < len(words) and y_top + cfg.line_height_pt <= cfg.height_pt - cfg.margin_pt:
            intervals = ContourExtractionEngine.compute_scanline_intervals(
                obstacle_poly=obstacle, col_x_start=col_left, col_x_end=col_right,
                y_top=y_top, line_height=cfg.line_height_pt, min_segment_pt=max(24.0, cfg.font_size_pt * 2.0),
            )
            baseline_y = y_top + cfg.font_size_pt
            for seg_x0, seg_x1 in intervals:
                if word_idx >= len(words):
                    break
                avail_w = seg_x1 - seg_x0
                line_words: List[str] = []
                while word_idx < len(words):
                    word = words[word_idx]
                    candidate = " ".join([*line_words, word])
                    candidate_width = self.measure_text_width_pt(candidate, cfg.font_size_pt, font)
                    if candidate_width <= avail_w:
                        line_words.append(word)
                        word_idx += 1
                    else:
                        break
                if line_words:
                    lines.append((" ".join(line_words), seg_x0, baseline_y))
            y_top += cfg.line_height_pt
        return lines, len(words) - word_idx

    @staticmethod
    def _accessible_svg(path: Path, title: str, body: str) -> None:
        svg = path.read_text(encoding="utf-8")
        end = svg.find(">")
        if end < 0:
            raise CardLayoutError("Cairo did not emit a valid SVG root.")
        # Cairo emits an XML declaration before the root; preserve it and add static accessibility metadata.
        root_start = svg.find("<svg", 0, end + 1)
        if root_start < 0:
            root_start = svg.find("<svg")
            end = svg.find(">", root_start)
        if root_start < 0 or end < 0:
            raise CardLayoutError("Cairo did not emit a valid SVG root.")
        label = title.strip() or body.strip()[:160] or "Card"
        svg = svg[:end] + ' role="img" aria-label=' + quoteattr(label) + svg[end:]
        end = svg.find(">", root_start)
        metadata = "<title>" + escape(label) + "</title>"
        if body.strip():
            metadata += "<desc>" + escape(body.strip()) + "</desc>"
        svg = svg[:end + 1] + metadata + svg[end + 1:]
        path.write_text(svg, encoding="utf-8")

    def render_contoured_card(
        self,
        title: str,
        body_text: str,
        output_path: Path,
        output_format: Literal["svg", "pdf", "png"] = "svg",
        spec: Optional[CardSpec] = None,
        obstacle_local_poly: Optional[BaseGeometry] = None,
        obstacle_origin_pt: Tuple[float, float] = (340.0, 72.0),
        overflow_policy: Literal["error", "unwrapped"] = "error",
    ) -> int:
        """Render atomically; never silently truncate text or overwrite a prior good file.

        The optional unwrapped fallback retries once without the obstacle. It is
        opt-in because removing an obstacle changes the caller's layout intent.
        """
        cfg = spec or CardSpec()
        if output_format not in {"svg", "pdf", "png"}:
            raise ValueError(f"Unsupported card output_format: {output_format}")
        if overflow_policy not in {"error", "unwrapped"}:
            raise ValueError("Card overflow_policy must be 'error' or 'unwrapped'.")
        if len(obstacle_origin_pt) != 2 or not all(math.isfinite(value) for value in obstacle_origin_pt):
            raise CardLayoutError("Card obstacle origin must contain exactly two finite coordinates.")
        if obstacle_local_poly is not None and not isinstance(obstacle_local_poly, BaseGeometry):
            raise CardLayoutError("Card obstacle must be a Shapely geometry.")
        if obstacle_local_poly is not None and not obstacle_local_poly.is_empty and not obstacle_local_poly.is_valid:
            raise CardLayoutError("Card obstacle polygon is invalid.")
        out = Path(output_path).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        self._font_runs(title + "\n" + body_text)
        active_font = None
        title_size = cfg.font_size_pt * 1.45
        title_baseline = cfg.margin_pt + max(26.0, title_size + 4.0)
        if title_baseline > cfg.height_pt - cfg.margin_pt:
            raise CardLayoutError("Card title cannot fit vertically inside the margins.")
        if self.measure_text_width_pt(title, title_size, active_font) > cfg.width_pt - 2 * cfg.margin_pt:
            raise CardLayoutError("Card title is wider than the printable area.")
        if title_baseline + 16 + cfg.line_height_pt > cfg.height_pt - cfg.margin_pt and body_text.split():
            raise CardLayoutError("Card canvas has no body line after the title and margins.")
        for word in body_text.split():
            if self.measure_text_width_pt(word, cfg.font_size_pt, active_font) > cfg.width_pt - 2 * cfg.margin_pt:
                raise CardLayoutError("A card body word is wider than the printable area.")

        placed_obstacle: BaseGeometry = Polygon()
        if obstacle_local_poly is not None and not obstacle_local_poly.is_empty:
            placed_obstacle = translate(obstacle_local_poly, xoff=obstacle_origin_pt[0], yoff=obstacle_origin_pt[1])
        lines, remaining = self._plan_lines(body_text, cfg, placed_obstacle, title_baseline, active_font)
        if remaining and overflow_policy == "unwrapped" and not placed_obstacle.is_empty:
            placed_obstacle = Polygon()
            lines, remaining = self._plan_lines(body_text, cfg, placed_obstacle, title_baseline, active_font)
        if remaining:
            raise CardLayoutError(f"Card canvas cannot fit {remaining} body word(s); enlarge it or explicitly enable unwrapped fallback.")

        fd, temp_name = tempfile.mkstemp(prefix=".uape-card-", suffix=f".{output_format}", dir=out.parent)
        import os
        os.close(fd)
        temp = Path(temp_name)
        try:
            if output_format == "svg":
                surface: cairo.Surface = cairo.SVGSurface(str(temp), cfg.width_pt, cfg.height_pt)
            elif output_format == "pdf":
                surface = cairo.PDFSurface(str(temp), cfg.width_pt, cfg.height_pt)
                if hasattr(surface, "set_metadata"):
                    surface.set_metadata(cairo.PDF_METADATA_TITLE, title)
            else:
                surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(round(cfg.width_pt * 2.0)), int(round(cfg.height_pt * 2.0)))
            ctx = cairo.Context(surface)
            if output_format == "png":
                ctx.scale(2.0, 2.0)
            ctx.set_source_rgb(*cfg.bg_rgb)
            ctx.rectangle(0.0, 0.0, cfg.width_pt, cfg.height_pt)
            ctx.fill()
            ctx.set_source_rgb(*cfg.accent_rgb)
            ctx.rectangle(cfg.margin_pt, cfg.margin_pt, cfg.width_pt - 2.0 * cfg.margin_pt, 3.0)
            ctx.fill()
            self._draw_shaped_run(ctx, title, title_size, cfg.margin_pt, title_baseline, active_font)
            if isinstance(placed_obstacle, Polygon) and not placed_obstacle.is_empty:
                coords = list(placed_obstacle.exterior.coords)
                if coords:
                    ctx.set_source_rgba(cfg.accent_rgb[0], cfg.accent_rgb[1], cfg.accent_rgb[2], 0.12)
                    ctx.move_to(coords[0][0], coords[0][1])
                    for vx, vy in coords[1:]:
                        ctx.line_to(vx, vy)
                    ctx.close_path()
                    ctx.fill()
            ctx.set_source_rgb(*cfg.text_rgb)
            for text, x, baseline in lines:
                self._draw_shaped_run(ctx, text, cfg.font_size_pt, x, baseline, active_font)
            if output_format == "png":
                surface.write_to_png(str(temp))
            surface.finish()
            data = temp.read_bytes()
            if output_format == "svg":
                self._accessible_svg(temp, title, body_text)
                audit_svg(temp.read_bytes())
            elif output_format == "png":
                audit_png(data)
            elif not data.startswith(b"%PDF-") or b"%%EOF" not in data:
                raise CardLayoutError("Cairo did not emit a complete PDF.")
            temp.replace(out)
            return len(lines)
        finally:
            temp.unlink(missing_ok=True)
