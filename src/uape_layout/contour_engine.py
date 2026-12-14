from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import cv2
import shapely
from shapely.affinity import scale, translate
from shapely.geometry import MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry


class ContourExtractionError(ValueError):
    """Raised when an alpha mask cannot yield a valid foreground contour."""


@dataclass(frozen=True)
class ExtractedContourResult:
    polygon_pt: Polygon
    polygon_points: List[Tuple[float, float]]
    occupancy_grid: List[List[bool]]
    padded_width_pt: float
    padded_height_pt: float


@dataclass(frozen=True)
class ContourVerticalSlice:
    slice_index: int
    y_offset_pt: float
    slice_width_pt: float
    slice_height_pt: float
    polygon_pt: Polygon
    occupancy_grid: List[List[bool]]


def rasterize_occupancy_grid(
    geom_pt: BaseGeometry,
    box_width_pt: float,
    box_height_pt: float,
    grid_resolution: int = 28,
) -> List[List[bool]]:
    """
    Rasterizes `geom_pt` on [0, box_width_pt] x [0, box_height_pt] into an N x N
    row-major boolean occupancy grid (top-to-bottom rows, left-to-right columns)
    compatible with @preview/meander:0.4.6 contour.grid.
    """
    n = max(4, int(grid_resolution))
    cell_w = box_width_pt / float(n)
    cell_h = box_height_pt / float(n)
    grid: List[List[bool]] = []
    for r in range(n):
        y0 = r * cell_h
        y1 = (r + 1) * cell_h
        row_cells: List[bool] = []
        for c in range(n):
            x0 = c * cell_w
            x1 = (c + 1) * cell_w
            row_cells.append(bool(geom_pt.intersects(box(x0, y0, x1, y1))))
        grid.append(row_cells)
    return grid


class ContourExtractionEngine:
    def __init__(self, grid_resolution: int = 28, alpha_threshold: int = 128):
        self.grid_resolution = grid_resolution
        self.alpha_threshold = alpha_threshold

    def measure_raster_pt_bounds(
        self,
        image_path: Path,
        placed_width_pt: float,
        padding_pt: float = 0.0,
    ) -> Tuple[float, float]:
        """
        Computes isotropic typographic point dimensions (padded_width_pt, padded_height_pt)
        from a raster image's pixel aspect ratio without contour extraction.
        """
        img = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
        if img is None or img.ndim < 2:
            raise ContourExtractionError(f"Unreadable raster image: {image_path}")
        img_h_px, img_w_px = img.shape[:2]
        if img_w_px <= 0 or img_h_px <= 0:
            raise ContourExtractionError(f"Invalid zero raster dimensions: {image_path}")

        pt_scale = placed_width_pt / float(img_w_px)
        placed_height_pt = float(img_h_px) * pt_scale
        padded_w = round(placed_width_pt + 2.0 * padding_pt, 4)
        padded_h = round(placed_height_pt + 2.0 * padding_pt, 4)
        return padded_w, padded_h

    def extract_contour_data(
        self,
        image_alpha_path: Path,
        placed_width_pt: float,
        padding_pt: float = 10.0,
        max_vertices: int = 64,
    ) -> ExtractedContourResult:
        """
        Extracts an origin-normalized obstacle polygon in typographic points (pt)
        and an N x N occupancy grid from a 300 DPI RGBA PNG alpha channel.
        All foreground components (titles, legends, curves) are preserved via union.
        """
        img = cv2.imread(str(image_alpha_path), cv2.IMREAD_UNCHANGED)
        if img is None or img.ndim < 3 or img.shape[2] < 4:
            raise ContourExtractionError(
                "Image must be an RGBA PNG with an explicit 4th alpha channel."
            )

        img_h_px, img_w_px = img.shape[:2]
        alpha = img[:, :, 3]

        # 1. Binary threshold + morphological closing to bridge nearby tick labels/legends
        _, thresh = cv2.threshold(alpha, self.alpha_threshold, 255, cv2.THRESH_BINARY)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        # 2. Extract all significant external contours (preserve disconnected titles/legends)
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polys: List[BaseGeometry] = []
        for cnt in contours:
            if cv2.contourArea(cnt) < 4.0:
                continue
            coords = cnt.reshape(-1, 2)
            if len(coords) >= 3:
                poly = shapely.make_valid(Polygon(coords))
                if not poly.is_empty:
                    polys.append(poly)

        if not polys:
            raise ContourExtractionError(
                "No foreground visual contours detected above alpha threshold."
            )

        raw_union = shapely.unary_union(polys)

        # 3. Isotropic scaling from raster pixel space to typographic point space (pt)
        pt_scale = placed_width_pt / float(img_w_px)
        placed_height_pt = float(img_h_px) * pt_scale
        scaled_geom = scale(raw_union, xfact=pt_scale, yfact=pt_scale, origin=(0.0, 0.0))

        # 4. Adaptive Douglas-Peucker simplification (bounded even for many disconnected glyphs).
        if max_vertices < 3:
            raise ValueError("max_vertices must be at least 3.")
        tolerance = 0.75
        max_tolerance = max(placed_width_pt, placed_height_pt)
        simplified = scaled_geom.simplify(tolerance, preserve_topology=True)
        unchanged = 0
        while self._vertex_count(simplified) > max_vertices and tolerance < max_tolerance:
            tolerance *= 1.35
            candidate = scaled_geom.simplify(tolerance, preserve_topology=True)
            if self._vertex_count(candidate) == self._vertex_count(simplified):
                unchanged += 1
                if unchanged >= 3:
                    break
            else:
                unchanged = 0
            simplified = candidate

        # 5. Outward round buffer + origin translation so padded bounds sit on [0, W_pad] x [0, H_pad]
        buffered = shapely.make_valid(simplified.buffer(padding_pt, join_style="round"))
        normalized_geom = translate(buffered, xoff=padding_pt, yoff=padding_pt)
        padded_width_pt = round(placed_width_pt + 2.0 * padding_pt, 4)
        padded_height_pt = round(placed_height_pt + 2.0 * padding_pt, 4)

        # 6. Rasterize N x N occupancy grid over [0, padded_width_pt] x [0, padded_height_pt]
        occupancy_grid = rasterize_occupancy_grid(
            geom_pt=normalized_geom,
            box_width_pt=padded_width_pt,
            box_height_pt=padded_height_pt,
            grid_resolution=self.grid_resolution,
        )

        # Select primary hull polygon for single-exterior consumers
        if isinstance(normalized_geom, Polygon):
            primary_poly = normalized_geom
        elif isinstance(normalized_geom, MultiPolygon):
            primary_poly = max(normalized_geom.geoms, key=lambda g: g.area)
        else:
            poly_parts = [
                g for g in getattr(normalized_geom, "geoms", []) if isinstance(g, Polygon)
            ]
            if not poly_parts:
                raise ContourExtractionError("Buffered geometry yielded no valid polygon.")
            primary_poly = max(poly_parts, key=lambda g: g.area)

        # Rounding a buffer adds vertices; cap the single-exterior output separately
        # without discarding disconnected components from the occupancy grid.
        tolerance = 0.75
        while self._vertex_count(primary_poly) > max_vertices and tolerance < max_tolerance:
            primary_poly = primary_poly.simplify(tolerance, preserve_topology=True)
            tolerance *= 1.35
        if self._vertex_count(primary_poly) > max_vertices:
            primary_poly = primary_poly.convex_hull
        if self._vertex_count(primary_poly) > max_vertices:
            primary_poly = primary_poly.envelope
        if self._vertex_count(primary_poly) > max_vertices:
            raise ContourExtractionError("Cannot represent the primary contour within max_vertices.")

        polygon_points = [
            (round(float(x), 4), round(float(y), 4))
            for x, y in primary_poly.exterior.coords
        ]

        return ExtractedContourResult(
            polygon_pt=primary_poly,
            polygon_points=polygon_points,
            occupancy_grid=occupancy_grid,
            padded_width_pt=padded_width_pt,
            padded_height_pt=padded_height_pt,
        )

    def slice_contour_vertically(
        self,
        polygon_pt: BaseGeometry,
        padded_width_pt: float,
        padded_height_pt: float,
        max_slice_height_pt: float,
    ) -> List[ContourVerticalSlice]:
        """
        Partitions a tall contour obstacle (padded_height_pt > max_slice_height_pt)
        into consecutive horizontal bands of height <= max_slice_height_pt, each
        re-normalized to its own local [0, slice_height_pt] origin and N x N grid.
        """
        if max_slice_height_pt <= 0.0:
            raise ValueError("max_slice_height_pt must be strictly positive.")

        slices: List[ContourVerticalSlice] = []
        y_cursor = 0.0
        idx = 0
        while y_cursor < padded_height_pt - 1e-6:
            y_end = min(padded_height_pt, y_cursor + max_slice_height_pt)
            slice_h = round(y_end - y_cursor, 4)
            band = box(0.0, y_cursor, padded_width_pt, y_end)
            clipped = shapely.make_valid(polygon_pt.intersection(band))
            local_geom = translate(clipped, xoff=0.0, yoff=-y_cursor)

            if isinstance(local_geom, Polygon):
                slice_poly = local_geom
            elif isinstance(local_geom, MultiPolygon) and len(local_geom.geoms) > 0:
                slice_poly = max(local_geom.geoms, key=lambda g: g.area)
            else:
                slice_poly = Polygon()

            grid = rasterize_occupancy_grid(
                geom_pt=local_geom,
                box_width_pt=padded_width_pt,
                box_height_pt=slice_h,
                grid_resolution=self.grid_resolution,
            )
            slices.append(
                ContourVerticalSlice(
                    slice_index=idx,
                    y_offset_pt=round(y_cursor, 4),
                    slice_width_pt=padded_width_pt,
                    slice_height_pt=slice_h,
                    polygon_pt=slice_poly,
                    occupancy_grid=grid,
                )
            )
            y_cursor = y_end
            idx += 1

        return slices

    @staticmethod
    def _vertex_count(geom: BaseGeometry) -> int:
        if isinstance(geom, Polygon):
            return max(0, len(geom.exterior.coords) - 1)
        if isinstance(geom, MultiPolygon):
            return sum(max(0, len(g.exterior.coords) - 1) for g in geom.geoms)
        return 0

    @staticmethod
    def compute_scanline_intervals(
        obstacle_poly: BaseGeometry,
        col_x_start: float,
        col_x_end: float,
        y_top: float,
        line_height: float,
        min_segment_pt: float = 12.0,
    ) -> List[Tuple[float, float]]:
        """
        Computes strictly collision-free horizontal segments across the entire
        line band [y_top, y_top + line_height] by projecting the 2D obstacle
        intersection onto the 1D X-axis before subtracting from [col_x_start, col_x_end].
        """
        if col_x_end <= col_x_start or line_height <= 0.0:
            return []

        line_band = box(col_x_start, y_top, col_x_end, y_top + line_height)
        if not line_band.intersects(obstacle_poly):
            return [(col_x_start, col_x_end)]

        hit = obstacle_poly.intersection(line_band)
        if hit.is_empty:
            return [(col_x_start, col_x_end)]

        geoms = hit.geoms if hasattr(hit, "geoms") else [hit]
        blocked: List[Tuple[float, float]] = []
        for g in geoms:
            if g.is_empty:
                continue
            bx0, _, bx1, _ = g.bounds
            clamped_x0 = max(col_x_start, float(bx0))
            clamped_x1 = min(col_x_end, float(bx1))
            if clamped_x1 > clamped_x0:
                blocked.append((clamped_x0, clamped_x1))

        blocked.sort(key=lambda iv: iv[0])
        merged_blocked: List[Tuple[float, float]] = []
        for start, end in blocked:
            if not merged_blocked or start > merged_blocked[-1][1]:
                merged_blocked.append((start, end))
            else:
                merged_blocked[-1] = (
                    merged_blocked[-1][0],
                    max(merged_blocked[-1][1], end),
                )

        free_intervals: List[Tuple[float, float]] = []
        cursor = col_x_start
        for b_start, b_end in merged_blocked:
            if b_start - cursor >= min_segment_pt:
                free_intervals.append((round(cursor, 4), round(b_start, 4)))
            cursor = max(cursor, b_end)

        if col_x_end - cursor >= min_segment_pt:
            free_intervals.append((round(cursor, 4), round(col_x_end, 4)))

        return free_intervals
