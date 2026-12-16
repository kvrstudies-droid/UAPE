"""Dependency-free visual regression for rendered PDFs.

Compares a candidate PDF against an approved baseline page by page using
three complementary signals, following the state of the art for CI visual
regression (pixel diff, SSIM, perceptual hash):

* **Pixel diff** — fraction of pixels that differ beyond a small tolerance.
  Strict and exact; catches any change, including anti-aliasing noise.
* **SSIM** — global structural similarity plus local tile SSIM (first
  percentile and suspicious-tile fraction). Tolerates sub-pixel rendering
  noise while a localized defect still fails the tile gate, so a good global
  score cannot mask a small broken label.
* **pHash** — 64-bit DCT perceptual hash; robust to scaling/compression and
  useful as a coarse "same picture" signal. Never used for integrity.

Thresholds default to the conservative starting points published by
``pdf-perceptual-compare`` (SSIM 0.995, local p01 0.98, bad-tile fraction
0.5% at 150 DPI). They are starting points, not universal correctness
criteria: calibrate them on known-good/known-bad pairs before gating a
release. Only ``numpy`` and ``Pillow`` (already required by the project) are
used; no ``scikit-image`` or ``imagehash`` dependency is introduced.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import pymupdf
from PIL import Image


@dataclass(frozen=True)
class PageComparison:
    page: int
    verdict: str  # "pass" | "fail" | "fail(size)"
    identical: bool
    ssim: float
    ssim_blur: float
    local_p01: float
    local_min: float
    local_bad_fraction: float
    pixel_changed_fraction: float
    phash_distance: int
    width_px: int
    height_px: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class VisualRegressionReport:
    pages: int
    passed_pages: int
    failed_pages: int
    identical_pages: int
    results: List[PageComparison] = field(default_factory=list)
    parameters: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.failed_pages == 0

    def to_dict(self) -> dict:
        return {
            "pages": self.pages,
            "passed_pages": self.passed_pages,
            "failed_pages": self.failed_pages,
            "identical_pages": self.identical_pages,
            "passed": self.passed,
            "parameters": self.parameters,
            "results": [r.to_dict() for r in self.results],
        }


def render_pdf_pages(pdf_bytes: bytes, dpi: int = 150) -> List[Image.Image]:
    """Render every page to an RGB PIL image at ``dpi``."""
    images: List[Image.Image] = []
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    return images


def _grayscale(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("L"), dtype=np.float64)


def _ssim_map(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Per-pixel SSIM map (Wang et al.) with an 11x11 uniform window."""
    c1 = (0.01 * 255.0) ** 2
    c2 = (0.03 * 255.0) ** 2
    mu_a = _uniform_filter(a, 11)
    mu_b = _uniform_filter(b, 11)
    mu_a2 = mu_a * mu_a
    mu_b2 = mu_b * mu_b
    mu_ab = mu_a * mu_b
    sigma_a2 = _uniform_filter(a * a, 11) - mu_a2
    sigma_b2 = _uniform_filter(b * b, 11) - mu_b2
    sigma_ab = _uniform_filter(a * b, 11) - mu_ab
    numerator = (2 * mu_ab + c1) * (2 * sigma_ab + c2)
    denominator = (mu_a2 + mu_b2 + c1) * (sigma_a2 + sigma_b2 + c2)
    return numerator / np.maximum(denominator, 1e-12)


def _uniform_filter(x: np.ndarray, size: int) -> np.ndarray:
    """Box filter via integral image (valid region, edge-padded)."""
    pad = size // 2
    padded = np.pad(x, pad, mode="edge")
    integral = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    integral = np.pad(integral, ((1, 0), (1, 0)), mode="constant")
    h, w = x.shape
    total = (
        integral[size : size + h, size : size + w]
        - integral[:h, size : size + w]
        - integral[size : size + h, :w]
        + integral[:h, :w]
    )
    return total / float(size * size)


def global_ssim(a: Image.Image, b: Image.Image) -> float:
    if a.size != b.size:
        return 0.0
    return float(np.mean(_ssim_map(_grayscale(a), _grayscale(b))))


def _dct_matrix(n: int) -> np.ndarray:
    matrix = np.empty((n, n), dtype=np.float64)
    for k in range(n):
        matrix[k, :] = np.cos(np.pi * (2 * np.arange(n) + 1) * k / (2 * n))
        matrix[k, 0] *= np.sqrt(1.0 / n)
        if k > 0:
            matrix[k, :] *= np.sqrt(2.0 / n)
    return matrix


_DCT32 = _dct_matrix(32)


def phash(image: Image.Image) -> int:
    """64-bit DCT perceptual hash (32x32 -> 8x8 low frequencies)."""
    small = np.asarray(image.convert("L").resize((32, 32), Image.LANCZOS), dtype=np.float64)
    coeffs = _DCT32 @ small @ _DCT32.T
    low = coeffs[:8, :8]
    median = float(np.median(low))
    bits = (low > median).astype(np.uint8).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return value


def phash_distance(a: Image.Image, b: Image.Image) -> int:
    return bin(phash(a) ^ phash(b)).count("1")


def pixel_changed_fraction(a: Image.Image, b: Image.Image, tolerance: int = 8) -> float:
    if a.size != b.size:
        return 1.0
    arr_a = np.asarray(a, dtype=np.int16)
    arr_b = np.asarray(b, dtype=np.int16)
    changed = np.any(np.abs(arr_a - arr_b) > tolerance, axis=2)
    return float(np.mean(changed))


def _tile_ssim_stats(a: np.ndarray, b: np.ndarray, tile: int = 128) -> Tuple[float, float, float]:
    """(p01, min, bad_fraction) of tile-mean SSIM at ``tile`` px edges."""
    ssim = _ssim_map(a, b)
    h, w = ssim.shape
    means: List[float] = []
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            means.append(float(np.mean(ssim[y : y + tile, x : x + tile])))
    if not means:
        return 1.0, 1.0, 0.0
    arr = np.asarray(means)
    bad = float(np.mean(arr < 0.98))
    return float(np.percentile(arr, 1)), float(np.min(arr)), bad


def compare_page_images(
    baseline: Image.Image,
    candidate: Image.Image,
    page: int,
    *,
    ssim_threshold: float = 0.995,
    ssim_blur_threshold: float = 0.999,
    local_p01_threshold: float = 0.98,
    local_threshold: float = 0.98,
    max_bad_fraction: float = 0.005,
    pixel_threshold: float = 0.005,
    phash_threshold: int = 5,
    tile: int = 128,
    blur_radius: float = 0.5,
) -> PageComparison:
    """Compare one rendered page pair and return its verdict."""
    if baseline.size != candidate.size:
        return PageComparison(
            page=page, verdict="fail(size)", identical=False, ssim=0.0, ssim_blur=0.0,
            local_p01=0.0, local_min=0.0, local_bad_fraction=1.0,
            pixel_changed_fraction=1.0, phash_distance=64,
            width_px=candidate.size[0], height_px=candidate.size[1],
        )
    identical = baseline.tobytes() == candidate.tobytes()
    gray_a, gray_b = _grayscale(baseline), _grayscale(candidate)
    ssim = float(np.mean(_ssim_map(gray_a, gray_b)))
    if blur_radius > 0:
        blurred_a = np.asarray(baseline.convert("L").filter(_gaussian_blur(blur_radius)), dtype=np.float64)
        blurred_b = np.asarray(candidate.convert("L").filter(_gaussian_blur(blur_radius)), dtype=np.float64)
        ssim_blur = float(np.mean(_ssim_map(blurred_a, blurred_b)))
    else:
        ssim_blur = ssim
    p01, tile_min, bad = _tile_ssim_stats(gray_a, gray_b, tile)
    changed = pixel_changed_fraction(baseline, candidate)
    distance = phash_distance(baseline, candidate)
    # Verdict requires ALL gates to hold (pHash stays evidence-only: it is
    # too coarse for small edits). The pixel gate is strict — any fraction
    # above tolerance fails, so a small but real edit cannot hide behind a
    # high global SSIM on a mostly-white page. The SSIM pair tolerates pure
    # anti-aliasing noise (raw may dip, blurred stays high) while both failing
    # means real content changed. The local tile gate catches a localized
    # defect that a good global score would mask.
    ssim_pass = ssim >= ssim_threshold or ssim_blur >= ssim_blur_threshold
    raw_pass = (
        changed <= pixel_threshold
        and ssim_pass
        and p01 >= local_p01_threshold
        and bad <= max_bad_fraction
    )
    verdict = "pass" if (identical or raw_pass) else "fail"
    return PageComparison(
        page=page, verdict=verdict, identical=identical, ssim=ssim, ssim_blur=ssim_blur,
        local_p01=p01, local_min=tile_min, local_bad_fraction=bad,
        pixel_changed_fraction=changed, phash_distance=distance,
        width_px=candidate.size[0], height_px=candidate.size[1],
    )


def _gaussian_blur(radius: float):
    from PIL import ImageFilter

    return ImageFilter.GaussianBlur(radius=radius)


def compare_pdfs(
    candidate_pdf: bytes,
    baseline_pdf: bytes,
    *,
    dpi: int = 150,
    ssim_threshold: float = 0.995,
    ssim_blur_threshold: float = 0.999,
    local_p01_threshold: float = 0.98,
    max_bad_fraction: float = 0.005,
    pixel_threshold: float = 0.005,
    phash_threshold: int = 5,
) -> VisualRegressionReport:
    """Render both PDFs at ``dpi`` and compare page by page."""
    baseline_pages = render_pdf_pages(baseline_pdf, dpi)
    candidate_pages = render_pdf_pages(candidate_pdf, dpi)
    params = {
        "dpi": dpi,
        "ssim": ssim_threshold,
        "ssim_blur": ssim_blur_threshold,
        "local_p01": local_p01_threshold,
        "max_bad_fraction": max_bad_fraction,
        "pixel_threshold": pixel_threshold,
        "phash_threshold": phash_threshold,
    }
    if len(baseline_pages) != len(candidate_pages):
        return VisualRegressionReport(
            pages=max(len(baseline_pages), len(candidate_pages)),
            passed_pages=0,
            failed_pages=max(len(baseline_pages), len(candidate_pages)),
            identical_pages=0,
            results=[],
            parameters=params,
        )
    results = [
        compare_page_images(
            baseline, candidate, idx + 1,
            ssim_threshold=ssim_threshold,
            ssim_blur_threshold=ssim_blur_threshold,
            local_p01_threshold=local_p01_threshold,
            max_bad_fraction=max_bad_fraction,
            pixel_threshold=pixel_threshold,
            phash_threshold=phash_threshold,
        )
        for idx, (baseline, candidate) in enumerate(zip(baseline_pages, candidate_pages))
    ]
    failed = sum(1 for r in results if r.verdict != "pass")
    identical = sum(1 for r in results if r.identical)
    return VisualRegressionReport(
        pages=len(results),
        passed_pages=len(results) - failed,
        failed_pages=failed,
        identical_pages=identical,
        results=results,
        parameters=params,
    )


def pdf_sha256(pdf_bytes: bytes) -> str:
    return hashlib.sha256(pdf_bytes).hexdigest()
