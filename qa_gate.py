import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np
import pymupdf

from uape_layout.rendering_harness import audit_pdf_figures
from uape_layout.schema import DocumentManifest
from uape_layout.visual_regression import compare_pdfs

VERAPDF_MIRROR_PROVENANCE = "third-party mirror, upstream checksum unverified"


def _verapdf_provenance() -> str:
    return os.environ.get("UAPE_VERAPDF_PROVENANCE", VERAPDF_MIRROR_PROVENANCE)


@dataclass(frozen=True)
class FontAuditEntry:
    name: str
    font_type: str
    embedded: bool
    subset: bool
    has_to_unicode: bool


@dataclass(frozen=True)
class ImageColorspaceEntry:
    page_num: int
    width_px: int
    height_px: int
    colorspace: str
    bpc: int


@dataclass
class QaGateReport:
    passed: bool
    pdf_path: Path
    page_count: int
    verapdf_status: str  # "compliant" | "non_compliant" | "tool_unavailable"
    fonts_all_embedded: bool
    fonts_all_unicode_mapped: bool
    font_entries: List[FontAuditEntry] = field(default_factory=list)
    image_entries: List[ImageColorspaceEntry] = field(default_factory=list)
    unauthorized_colorspaces: List[str] = field(default_factory=list)
    max_visual_mae: Optional[float] = None
    issues: List[str] = field(default_factory=list)
    verapdf_provenance: str = field(default_factory=_verapdf_provenance)
    figure_issues: List[str] = field(default_factory=list)
    visual_issues: List[str] = field(default_factory=list)
    visual_baseline_status: str = "skipped"  # "skipped" | "pass" | "fail"


def _audit_fonts_pymupdf(doc: pymupdf.Document) -> List[FontAuditEntry]:
    seen_xrefs = set()
    entries: List[FontAuditEntry] = []
    for page in doc:
        for f in page.get_fonts(full=True):
            xref = int(f[0])
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)
            ext = str(f[1] or "")
            ftype = str(f[2] or "")
            basefont = str(f[3] or "unnamed")
            is_subset = bool(re.match(r"^[A-Z]{6}\+", basefont))
            is_embedded = bool(ext and ext.lower() != "n/a")
            has_tounicode = bool(doc.xref_get_key(xref, "ToUnicode")[0] != "null")
            entries.append(
                FontAuditEntry(
                    name=basefont,
                    font_type=ftype,
                    embedded=is_embedded,
                    subset=is_subset,
                    has_to_unicode=has_tounicode,
                )
            )
    return entries


def _audit_images_pymupdf(doc: pymupdf.Document) -> List[ImageColorspaceEntry]:
    entries: List[ImageColorspaceEntry] = []
    for p_idx, page in enumerate(doc, start=1):
        for img in page.get_images(full=True):
            bpc = int(img[4])
            raw_cs = str(img[5] or "").strip()
            cspace = raw_cs if raw_cs else ("ImageMask" if bpc == 1 else "unknown")
            entries.append(
                ImageColorspaceEntry(
                    page_num=p_idx,
                    width_px=int(img[2]),
                    height_px=int(img[3]),
                    colorspace=cspace,
                    bpc=bpc,
                )
            )
    return entries


def _run_verapdf_2u(pdf_path: Path) -> Tuple[str, Optional[str]]:
    verapdf_bin = shutil.which("verapdf")
    if verapdf_bin is None:
        return "tool_unavailable", None

    res = subprocess.run(
        [verapdf_bin, "--flavour", "2u", "--format", "text", str(pdf_path)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    combined = f"{res.stdout}\n{res.stderr}"
    if res.returncode == 0 and ('isCompliant="true"' in combined or "PASS" in combined):
        return "compliant", None
    return "non_compliant", combined.strip()[:500]


def _run_pdffonts_cli(pdf_path: Path) -> Optional[List[str]]:
    pdffonts_bin = shutil.which("pdffonts")
    if pdffonts_bin is None:
        return None

    res = subprocess.run(
        [pdffonts_bin, str(pdf_path)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if res.returncode != 0:
        return ["pdffonts CLI returned non-zero exit status."]

    cli_issues: List[str] = []
    lines = res.stdout.splitlines()
    tail_pattern = re.compile(
        r"^(?P<head>.+?)\s+(?P<emb>yes|no)\s+(?P<sub>yes|no)\s+(?P<uni>yes|no)\s+\d+\s+\d+\s*$",
        re.IGNORECASE,
    )
    for row in lines[2:]:
        match = tail_pattern.match(row.strip())
        if not match:
            continue
        font_head = match.group("head").strip()
        emb = match.group("emb").lower()
        uni = match.group("uni").lower()
        if emb != "yes":
            cli_issues.append(f"pdffonts: font '{font_head}' is not embedded (emb={emb}).")
        if uni != "yes":
            cli_issues.append(
                f"pdffonts: font '{font_head}' lacks ToUnicode map (uni={uni})."
            )
    return cli_issues


def compare_against_golden_pages(
    doc: pymupdf.Document,
    golden_png_dir: Path,
    dpi: int = 150,
    max_allowed_mae: float = 1.5,
) -> Tuple[Optional[float], List[str]]:
    """
    Renders each page of `doc` at `dpi` and compares pixel-by-pixel against
    `golden_page-001.png`, `golden_page-002.png`, ... in `golden_png_dir`.
    """
    issues: List[str] = []
    max_mae: Optional[float] = None

    for p_idx in range(1, len(doc) + 1):
        golden_file = golden_png_dir / f"golden_page-{p_idx:03d}.png"
        if not golden_file.is_file():
            issues.append(f"Missing golden reference image: {golden_file.name}")
            continue

        pix = doc[p_idx - 1].get_pixmap(dpi=dpi, alpha=False)
        actual = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
            pix.height, pix.width, 3
        )

        g_pix = pymupdf.Pixmap(str(golden_file))
        expected = np.frombuffer(g_pix.samples, dtype=np.uint8).reshape(
            g_pix.height, g_pix.width, g_pix.n
        )
        if g_pix.n <= 2:
            expected = np.repeat(expected[:, :, :1], 3, axis=2)
        else:
            expected = expected[:, :, :3]

        if actual.shape != expected.shape:
            issues.append(
                f"Page {p_idx} raster shape {actual.shape} != golden shape {expected.shape}."
            )
            continue

        mae = float(
            np.mean(np.abs(actual.astype(np.float32) - expected.astype(np.float32)))
        )
        max_mae = mae if max_mae is None else max(max_mae, mae)
        if mae > max_allowed_mae:
            issues.append(
                f"Page {p_idx} visual MAE {mae:.3f} exceeds threshold {max_allowed_mae:.3f}."
            )

    return max_mae, issues


def run_prepress_qa_gate(
    pdf_path: Path,
    allowed_colorspaces: Sequence[str] = (
        "DeviceRGB",
        "ICCBased",
        "DeviceGray",
        "ImageMask",
    ),
    golden_png_dir: Optional[Path] = None,
    max_allowed_mae: float = 1.5,
    strict_external_tools: bool = False,
    figure_manifest: Optional[DocumentManifest] = None,
    figure_probes: Optional[Sequence[dict]] = None,
    visual_baseline_pdf: Optional[Path] = None,
    visual_critic: bool = True,
) -> QaGateReport:
    """
    Executes archival PDF/A-2u, font embedding/ToUnicode, raster colorspace,
    optional golden-image visual regression, the deterministic visual critic
    (text geometry / labels / contrast / masks), and optional full PDF-to-PDF
    perceptual baseline regression on `pdf_path`.
    """
    target = pdf_path.resolve()
    issues: List[str] = []
    figure_issues: List[str] = []
    visual_issues: List[str] = []
    visual_baseline_status = "skipped"

    if not target.is_file():
        return QaGateReport(
            passed=False,
            pdf_path=target,
            page_count=0,
            verapdf_status="tool_unavailable",
            fonts_all_embedded=False,
            fonts_all_unicode_mapped=False,
            issues=[f"Output PDF does not exist: {target}"],
        )

    doc = pymupdf.open(str(target))
    try:
        page_count = len(doc)
        if page_count == 0:
            issues.append("Output PDF has 0 pages.")

        font_entries = _audit_fonts_pymupdf(doc)
        fonts_all_embedded = all(f.embedded for f in font_entries)
        fonts_all_unicode = all(f.has_to_unicode for f in font_entries)
        for f in font_entries:
            if not f.embedded:
                issues.append(f"Unembedded font detected: {f.name}")
            if not f.has_to_unicode:
                issues.append(f"Font missing ToUnicode CMAP: {f.name}")

        cli_font_issues = _run_pdffonts_cli(target)
        if cli_font_issues is None and strict_external_tools:
            issues.append("Mandatory external tool 'pdffonts' not found on PATH.")
        elif cli_font_issues:
            issues.extend(cli_font_issues)

        image_entries = _audit_images_pymupdf(doc)
        allowed_set = set(allowed_colorspaces)
        bad_cs: List[str] = []
        for img in image_entries:
            if img.colorspace not in allowed_set:
                tag = f"page_{img.page_num}:{img.colorspace}"
                bad_cs.append(tag)
                issues.append(
                    f"Unauthorized image colorspace '{img.colorspace}' on page {img.page_num}."
                )

        verapdf_status, verapdf_err = _run_verapdf_2u(target)
        if verapdf_status == "non_compliant":
            issues.append(f"veraPDF 2u validation failed: {verapdf_err}")
        elif verapdf_status == "tool_unavailable" and strict_external_tools:
            issues.append("Mandatory external tool 'verapdf' not found on PATH.")

        if (figure_manifest is None) != (figure_probes is None):
            figure_issues.append("Figure QA requires both a manifest and compiler probes.")
        elif figure_manifest is not None and figure_probes is not None:
            for issue in audit_pdf_figures(target.read_bytes(), figure_manifest.blocks, figure_probes):
                figure_issues.append(f"{issue.external_id or issue.figure_id}: {issue.code}: {issue.detail}")
        issues.extend(figure_issues)

        max_mae: Optional[float] = None
        if golden_png_dir is not None:
            max_mae, diff_issues = compare_against_golden_pages(
                doc=doc,
                golden_png_dir=golden_png_dir.resolve(),
                max_allowed_mae=max_allowed_mae,
            )
            issues.extend(diff_issues)

        # Deterministic visual critic: the incident-class checks that a
        # green compile and the font/colorspace gates cannot see (clipped
        # text, page-edge overflow, collisions, missing caption text,
        # contrast, silent substitution, blank figures, opaque SVG masks,
        # and source-vs-render figure fidelity). Only caption text is
        # asserted as PDF text: Typst pathifies SVG-internal labels on
        # embed, so those are covered by the fidelity check, renderer
        # label-lane geometry, and VLM/baseline gates instead.
        if visual_critic:
            from urllib.parse import unquote

            from uape_layout.schema import ImageNode, StemPlotNode
            from vision_critic import (
                audit_figure_fidelity,
                audit_pdf_text_geometry,
                audit_svg_masks,
            )

            expected_labels: dict = {}
            svg_sources: dict = {}
            if figure_manifest is not None:
                for block in figure_manifest.blocks:
                    if isinstance(block, (ImageNode, StemPlotNode)) and block.caption:
                        expected_labels[block.id] = [block.caption]
                    if isinstance(block, ImageNode) and block.asset_rel_path.startswith(
                        "data:image/svg+xml,"
                    ):
                        raw = block.asset_rel_path.split(",", 1)[1]
                        svg_sources[block.id] = (
                            raw if raw.lstrip().startswith("<") else unquote(raw)
                        )
            for defect in audit_pdf_text_geometry(
                pdf_bytes=target.read_bytes(),
                figure_probes=figure_probes or [],
                expected_labels=expected_labels,
            ):
                prefix = f"{defect.figure_id}: " if defect.figure_id else ""
                visual_issues.append(f"[{defect.severity}] {defect.kind}: {prefix}{defect.message}")
            for figure_id, svg_text in svg_sources.items():
                for defect in audit_svg_masks(svg_text, figure_id=figure_id):
                    visual_issues.append(
                        f"[{defect.severity}] {defect.kind}: {figure_id}: {defect.message}"
                    )
            if figure_probes:
                for defect in audit_figure_fidelity(
                    pdf_bytes=target.read_bytes(),
                    figure_probes=figure_probes,
                    source_by_figure=svg_sources,
                ):
                    prefix = f"{defect.figure_id}: " if defect.figure_id else ""
                    visual_issues.append(
                        f"[{defect.severity}] {defect.kind}: {prefix}{defect.message}"
                    )
        issues.extend(
            message for message in visual_issues if message.startswith("[error]")
        )

        # Full-resolution perceptual baseline regression (pixel/SSIM/pHash).
        if visual_baseline_pdf is not None:
            baseline_path = Path(visual_baseline_pdf).resolve()
            if not baseline_path.is_file():
                visual_baseline_status = "fail"
                issues.append(f"Visual baseline PDF missing: {baseline_path}")
            else:
                report = compare_pdfs(target.read_bytes(), baseline_path.read_bytes())
                visual_baseline_status = "pass" if report.passed else "fail"
                if not report.passed:
                    for page_result in report.results:
                        if page_result.verdict != "pass":
                            issues.append(
                                f"Visual baseline regression on page {page_result.page}: "
                                f"ssim={page_result.ssim:.4f} local_p01={page_result.local_p01:.4f} "
                                f"bad_fraction={page_result.local_bad_fraction:.4f}"
                            )
    finally:
        doc.close()

    return QaGateReport(
        passed=(len(issues) == 0),
        pdf_path=target,
        page_count=page_count,
        verapdf_status=verapdf_status,
        fonts_all_embedded=fonts_all_embedded,
        fonts_all_unicode_mapped=fonts_all_unicode,
        font_entries=font_entries,
        image_entries=image_entries,
        unauthorized_colorspaces=bad_cs,
        max_visual_mae=max_mae,
        issues=issues,
        figure_issues=figure_issues,
        visual_issues=visual_issues,
        visual_baseline_status=visual_baseline_status,
    )
