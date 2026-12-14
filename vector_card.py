from dataclasses import dataclass
from pathlib import Path
from typing import List, Literal, Optional, Sequence, Tuple
import cairo
from shapely.affinity import translate
from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry
import uharfbuzz as hb

try:
    from uape_layout.contour_engine import ContourExtractionEngine
except ImportError:
    from contour_engine import ContourExtractionEngine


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


class HarfBuzzCairoCardRenderer:
    """
    Standalone single-page fixed-canvas vector renderer combining uharfbuzz
    OpenType shaping + vector glyph outline drawing with Stage 3's 1D X-shadow
    scanline solver for arbitrary contour text wrapping.
    """

    def __init__(self, font_path: Path) -> None:
        self.font_path = font_path.resolve()
        font_bytes = self.font_path.read_bytes()
        self.hb_face = hb.Face(font_bytes)
        self.hb_font = hb.Font(self.hb_face)
        self.upem = float(self.hb_face.upem or 1000)

    def _shape_run(self, text: str, font_size_pt: float) -> Tuple[List[int], List[Tuple[float, float, float]]]:
        """
        Shapes `text` with HarfBuzz and returns (glyph_ids, [(x_off, y_off, x_adv), ...])
        in typographic points (pt).
        """
        scale_int = int(round(font_size_pt * 64.0))
        self.hb_font.scale = (scale_int, scale_int)

        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf)

        glyph_ids: List[int] = []
        metrics: List[Tuple[float, float, float]] = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            glyph_ids.append(int(info.codepoint))
            metrics.append(
                (
                    pos.x_offset / 64.0,
                    pos.y_offset / 64.0,
                    pos.x_advance / 64.0,
                )
            )
        return glyph_ids, metrics

    def measure_text_width_pt(self, text: str, font_size_pt: float) -> float:
        _, metrics = self._shape_run(text, font_size_pt)
        return sum(m[2] for m in metrics)

    def _draw_shaped_run(
        self,
        ctx: cairo.Context,
        text: str,
        font_size_pt: float,
        baseline_x: float,
        baseline_y: float,
    ) -> float:
        """
        Draws shaped HarfBuzz glyph outlines directly onto `ctx` using DrawFuncs,
        eliminating glyph-ID mismatches with Cairo's default font face.
        """
        glyph_ids, metrics = self._shape_run(text, font_size_pt)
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

            self.hb_font.draw_glyph_with_pen(gid, funcs)
            ctx.fill()
            pen_x += x_adv

        return pen_x - baseline_x

    def render_contoured_card(
        self,
        title: str,
        body_text: str,
        output_path: Path,
        output_format: Literal["svg", "pdf", "png"] = "svg",
        spec: Optional[CardSpec] = None,
        obstacle_local_poly: Optional[BaseGeometry] = None,
        obstacle_origin_pt: Tuple[float, float] = (340.0, 72.0),
    ) -> int:
        """
        Renders a single-page vector card with HarfBuzz-shaped typography flowing
        through disjoint scanline segments around `obstacle_local_poly`.
        Returns the number of rendered body text lines.
        """
        cfg = spec or CardSpec()
        out = output_path.resolve()
        out.parent.mkdir(parents=True, exist_ok=True)

        if output_format == "svg":
            surface: cairo.Surface = cairo.SVGSurface(str(out), cfg.width_pt, cfg.height_pt)
        elif output_format == "pdf":
            surface = cairo.PDFSurface(str(out), cfg.width_pt, cfg.height_pt)
        elif output_format == "png":
            surface = cairo.ImageSurface(
                cairo.FORMAT_ARGB32, int(round(cfg.width_pt * 2.0)), int(round(cfg.height_pt * 2.0))
            )
        else:
            raise ValueError(f"Unsupported card output_format: {output_format}")

        ctx = cairo.Context(surface)
        if output_format == "png":
            ctx.scale(2.0, 2.0)

        # 1. Card background & top accent bar
        ctx.set_source_rgb(*cfg.bg_rgb)
        ctx.rectangle(0.0, 0.0, cfg.width_pt, cfg.height_pt)
        ctx.fill()

        ctx.set_source_rgb(*cfg.accent_rgb)
        ctx.rectangle(cfg.margin_pt, cfg.margin_pt, cfg.width_pt - 2.0 * cfg.margin_pt, 3.0)
        ctx.fill()

        # 2. Title run
        title_size = cfg.font_size_pt * 1.45
        title_baseline = cfg.margin_pt + 26.0
        self._draw_shaped_run(ctx, title, title_size, cfg.margin_pt, title_baseline)

        # 3. Position obstacle polygon in card coordinates and draw subtle outline guide
        placed_obstacle: BaseGeometry = Polygon()
        if obstacle_local_poly is not None and not obstacle_local_poly.is_empty:
            placed_obstacle = translate(
                obstacle_local_poly,
                xoff=obstacle_origin_pt[0],
                yoff=obstacle_origin_pt[1],
            )
            if isinstance(placed_obstacle, Polygon):
                coords = list(placed_obstacle.exterior.coords)
                if coords:
                    ctx.set_source_rgba(cfg.accent_rgb[0], cfg.accent_rgb[1], cfg.accent_rgb[2], 0.12)
                    ctx.move_to(coords[0][0], coords[0][1])
                    for vx, vy in coords[1:]:
                        ctx.line_to(vx, vy)
                    ctx.close_path()
                    ctx.fill()

        # 4. Scanline-constrained greedy word packing across disjoint horizontal segments
        ctx.set_source_rgb(*cfg.text_rgb)
        words: Sequence[str] = body_text.split()
        word_idx = 0
        y_top = title_baseline + 16.0
        col_left = cfg.margin_pt
        col_right = cfg.width_pt - cfg.margin_pt
        space_w = self.measure_text_width_pt(" ", cfg.font_size_pt)
        lines_drawn = 0

        while word_idx < len(words) and (y_top + cfg.line_height_pt) <= (cfg.height_pt - cfg.margin_pt):
            intervals = ContourExtractionEngine.compute_scanline_intervals(
                obstacle_poly=placed_obstacle,
                col_x_start=col_left,
                col_x_end=col_right,
                y_top=y_top,
                line_height=cfg.line_height_pt,
                min_segment_pt=max(24.0, cfg.font_size_pt * 2.0),
            )
            baseline_y = y_top + cfg.font_size_pt

            for seg_x0, seg_x1 in intervals:
                if word_idx >= len(words):
                    break
                avail_w = seg_x1 - seg_x0
                line_words: List[str] = []
                used_w = 0.0

                while word_idx < len(words):
                    w_txt = words[word_idx]
                    w_width = self.measure_text_width_pt(w_txt, cfg.font_size_pt)
                    needed = w_width if not line_words else (space_w + w_width)
                    if used_w + needed <= avail_w:
                        line_words.append(w_txt)
                        used_w += needed
                        word_idx += 1
                    else:
                        break

                if line_words:
                    self._draw_shaped_run(
                        ctx,
                        " ".join(line_words),
                        cfg.font_size_pt,
                        seg_x0,
                        baseline_y,
                    )
                    lines_drawn += 1

            y_top += cfg.line_height_pt

        if output_format == "png":
            surface.write_to_png(str(out))
        surface.finish()
        return lines_drawn
