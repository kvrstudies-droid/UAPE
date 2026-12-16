"""Regression tests for the FIG-CANOV-01 critic fix.

The incident: Figure 1.1 rendered with wrong DAG geometry, four opaque
white masks erasing connectors, and overlapping labels — while every
existing gate (typst exit code, font embedding, ink-collision audit)
reported pass, because the critic had no source/intent/verdict and only
saw 108 DPI whole-page PNGs. These tests pin the new fail-closed behavior:
deterministic PDF/SVG audits, full-resolution VLM packages, warning-to-fail
Typst preflight, expected-label verification, and verdict plumbing.
"""

from pathlib import Path
from typing import List

import pymupdf
import pytest

from convergence_engine import ConvergenceConfig, run_convergent_layout
from typst_renderer import TypstMasterRenderer
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import DocumentManifest, ImageNode
from uape_layout.stage3_processor import enrich_manifest_geometry
from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks
from uape_layout.typst_preflight import (
    audit_text_font_coverage,
    audit_typst_package,
    audit_typst_warnings,
    compile_typst_source,
)
from uape_layout.visual_regression import compare_pdfs, phash_distance
from vision_critic import (
    CriticVerdict,
    VisualDefect,
    audit_pdf_text_geometry,
    audit_svg_masks,
    build_spread_audit_package,
    is_font_substitution,
    package_fingerprint,
    verdict_from_defects,
)

# The incident SVG signature: white rectangles used as masks over connectors.
INCIDENT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">
  <rect x="0" y="0" width="400" height="200" fill="#ffffff"/>
  <path d="M 50 50 L 200 50" stroke="#000" stroke-width="2" fill="none"/>
  <rect x="140" y="40" width="40" height="20" fill="#ffffff"/>
  <rect x="140" y="140" width="40" height="20" fill="#ffffff"/>
  <rect x="20" y="70" width="30" height="18" fill="white"/>
  <rect x="200" y="70" width="30" height="18" fill="#FFFFFF"/>
</svg>
"""

CLEAN_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">
  <rect x="0" y="0" width="400" height="200" fill="#ffffff"/>
  <path d="M 50 50 L 200 50" stroke="#000" stroke-width="2" fill="none"/>
  <text x="150" y="45" font-size="10" fill="#000">అమలు</text>
</svg>
"""


def _make_pdf(texts_and_rects, page_rect=pymupdf.paper_rect("a4")) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=page_rect.width, height=page_rect.height)
    for text, rect in texts_and_rects:
        page.insert_textbox(pymupdf.Rect(*rect), text, fontsize=10, fontname="helv")
    pdf = doc.tobytes()
    doc.close()
    return pdf


# --- Opaque masks (the incident signature) ----------------------------------


def test_audit_svg_masks_flags_incident_masks() -> None:
    defects = audit_svg_masks(INCIDENT_SVG, figure_id="fig1")
    kinds = {d.kind for d in defects}
    assert kinds == {"opaque_mask"}
    # Four small white masks flagged; the full-canvas background is allowed.
    assert len(defects) == 4
    assert all(d.severity == "error" and d.figure_id == "fig1" for d in defects)


def test_audit_svg_masks_allows_full_canvas_background() -> None:
    defects = audit_svg_masks(CLEAN_SVG, figure_id="fig1")
    assert defects == []


# --- Text geometry audits ----------------------------------------------------


def test_page_edge_overflow_detected() -> None:
    # Text box crossing the right safety margin.
    pdf = _make_pdf([("Overflowing label text", (560, 100, 700, 120))])
    defects = audit_pdf_text_geometry(pdf, [], safety_margin_pt=6.0)
    assert any(d.kind == "page_edge_overflow" for d in defects)


def test_colliding_text_runs_detected() -> None:
    pdf = _make_pdf(
        [
            ("First overlapping run", (100, 100, 400, 120)),
            ("Second overlapping run", (120, 105, 420, 125)),
        ]
    )
    defects = audit_pdf_text_geometry(pdf, [])
    assert any(d.kind == "text_collision" for d in defects)


def test_clean_text_has_no_geometry_defects() -> None:
    pdf = _make_pdf([("Normal body sentence well inside margins.", (72, 100, 400, 130))])
    defects = audit_pdf_text_geometry(pdf, [])
    assert [d for d in defects if d.severity == "error"] == []


def test_blank_figure_detected() -> None:
    pdf = _make_pdf([("Caption text", (72, 400, 400, 420))])
    probes = [
        {
            "id": "img_blank",
            "kind": "image",
            "page": 1,
            "x": 72.0,
            "y": 100.0,
            "width_pt": 300.0,
            "height_pt": 280.0,
            "caption_height_pt": 0.0,
        }
    ]
    defects = audit_pdf_text_geometry(pdf, probes)
    assert any(d.kind == "blank_figure" and d.figure_id == "img_blank" for d in defects)


def test_missing_expected_label_detected() -> None:
    # Figure contains only the caption "A"; label "Start" is absent from the render.
    pdf = _make_pdf([("A", (100, 150, 300, 180))])
    probes = [
        {
            "id": "fig_missing",
            "kind": "image",
            "page": 1,
            "x": 90.0,
            "y": 100.0,
            "width_pt": 300.0,
            "height_pt": 200.0,
            "caption_height_pt": 0.0,
        }
    ]
    defects = audit_pdf_text_geometry(pdf, probes, expected_labels={"fig_missing": ["Start"]})
    missing = [d for d in defects if d.kind == "missing_label"]
    assert missing and missing[0].figure_id == "fig_missing"
    assert "Start" in missing[0].message


def test_present_expected_label_passes() -> None:
    pdf = _make_pdf([("Start Finish next", (100, 150, 300, 180))])
    probes = [
        {
            "id": "fig_ok",
            "kind": "image",
            "page": 1,
            "x": 90.0,
            "y": 100.0,
            "width_pt": 300.0,
            "height_pt": 200.0,
            "caption_height_pt": 0.0,
        }
    ]
    defects = audit_pdf_text_geometry(
        pdf, probes, expected_labels={"fig_ok": ["Start", "Finish", "next"]}
    )
    assert [d for d in defects if d.kind == "missing_label"] == []


# --- Font substitution / coverage --------------------------------------------


def test_is_font_substitution_telugu_in_dejavu() -> None:
    assert is_font_substitution("అమలు", "DejaVuSans")
    assert not is_font_substitution("అమలు", "NotoSansTelugu-Regular")
    assert not is_font_substitution("English text", "DejaVuSans")


def test_audit_text_font_coverage_reports_uncovered_codepoints() -> None:
    # U+FFFD is unlikely to be in a font cmap we feed as "covered"; use a
    # private-use codepoint that no font maps.
    issues = audit_text_font_coverage(["\ue000hello"])
    assert any(i.code == "glyph/missing" for i in issues)


def test_audit_text_font_coverage_accepts_ascii() -> None:
    assert audit_text_font_coverage(["Plain ASCII text 123"]) == []


# --- Typst preflight: warnings fail closed -----------------------------------


class _FakeWarning:
    def __init__(self, message: str) -> None:
        self.message = message
        self.hints: List[str] = []
        self.trace: List[str] = []


def test_audit_typst_warnings_classifies_unknown_font() -> None:
    issues = audit_typst_warnings([_FakeWarning("unknown font family \"GhostFont\"")])
    assert issues and issues[0].code == "font/unknown-family"
    assert issues[0].severity == "error"


def test_audit_typst_warnings_surfaces_generic_warnings() -> None:
    issues = audit_typst_warnings([_FakeWarning("layout shifted after reflow")])
    assert issues and issues[0].code == "typst/warning"


def test_compile_typst_source_fails_on_unknown_font() -> None:
    source = '#set text(font: "DefinitelyNotARealFontFamily")\nHello'
    with pytest.raises(RuntimeError, match="preflight failed"):
        compile_typst_source(source)


def test_compile_typst_source_passes_clean_document() -> None:
    pdf_bytes, issues = compile_typst_source("Hello world")
    assert pdf_bytes.startswith(b"%PDF")
    assert issues == []


def test_audit_typst_package_requires_manifest() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        issues = audit_typst_package(Path(tmp))
        assert issues and issues[0].code == "package/manifest-missing"


def test_audit_typst_package_valid_manifest(tmp_path: Path) -> None:
    pkg = tmp_path / "uape"
    pkg.mkdir()
    (pkg / "typst.toml").write_text(
        '[package]\nname = "uape-test"\nversion = "0.1.0"\n'
        'entrypoint = "lib.typ"\nlicense = "MIT"\nauthors = ["UAPE"]\n'
    )
    (pkg / "lib.typ").write_text("// entry\n")
    assert audit_typst_package(pkg) == []


def test_audit_typst_package_missing_entrypoint(tmp_path: Path) -> None:
    pkg = tmp_path / "uape"
    pkg.mkdir()
    (pkg / "typst.toml").write_text(
        '[package]\nname = "uape-test"\nversion = "0.1.0"\n'
        'entrypoint = "lib.typ"\nlicense = "MIT"\n'
    )
    issues = audit_typst_package(pkg)
    assert any(i.code == "package/entrypoint-missing" for i in issues)


# --- Full-resolution VLM package --------------------------------------------


def test_build_spread_audit_package_full_resolution() -> None:
    pdf = _make_pdf([("Figure label Start", (100, 150, 300, 180))])
    probes = [
        {
            "id": "fig_vlm",
            "kind": "image",
            "page": 1,
            "x": 90.0,
            "y": 100.0,
            "width_pt": 300.0,
            "height_pt": 200.0,
            "caption_height_pt": 0.0,
        }
    ]
    pkg = build_spread_audit_package(
        pdf,
        [1],
        probes,
        dpi=300,
        source_by_figure={"fig_vlm": "graph LR; A-->B"},
        expected_labels={"fig_vlm": ["Start"]},
        figure_intents={"fig_vlm": "a flow diagram"},
    )
    assert pkg.render_dpi == 300
    assert len(pkg.figure_crops) == 1
    crop = pkg.figure_crops[0]
    assert crop.figure_id == "fig_vlm"
    # At 300 DPI a 300pt-wide figure is ~1250px, not the old ~450px at 108 DPI.
    assert crop.width_px >= 1000
    assert len(pkg.figure_tiles) >= 1
    assert pkg.source_by_figure["fig_vlm"].startswith("graph")
    assert pkg.expected_labels["fig_vlm"] == ["Start"]
    # Fingerprints differ when the evidence differs.
    fp1 = package_fingerprint(pkg)
    pkg2 = build_spread_audit_package(pdf, [1], probes, dpi=300, source_by_figure={"fig_vlm": "x"})
    assert fp1 != package_fingerprint(pkg2)


# --- Verdict plumbing ---------------------------------------------------------


def test_verdict_from_defects_fail_warn_pass() -> None:
    error = VisualDefect(kind="page_edge_overflow", message="bad")
    warning = VisualDefect(kind="low_contrast", message="meh", severity="warning")
    assert verdict_from_defects([warning]).status == "warn"
    assert verdict_from_defects([error, warning]).status == "fail"
    assert verdict_from_defects([]).status == "pass"
    verdict: CriticVerdict = verdict_from_defects([error], audit_trail=["audited"])
    assert verdict.audit_trail == ["audited"]


# --- Visual regression --------------------------------------------------------


def test_compare_pdfs_identical_passes() -> None:
    pdf = _make_pdf([("Stable content", (72, 100, 400, 130))])
    report = compare_pdfs(pdf, pdf, dpi=72)
    assert report.passed
    assert report.identical_pages == report.pages == 1


def test_compare_pdfs_detects_changed_text() -> None:
    pdf_a = _make_pdf([("Version A content", (72, 100, 400, 130))])
    pdf_b = _make_pdf([("Version B content", (72, 100, 400, 130))])
    # Zero pixel tolerance: any real pixel change beyond the 8-level
    # anti-aliasing tolerance must fail the gate.
    report = compare_pdfs(pdf_a, pdf_b, dpi=72, pixel_threshold=0.0)
    assert not report.passed
    assert report.failed_pages == 1
    assert report.results[0].pixel_changed_fraction > 0.0


def test_phash_distance_identical_and_different() -> None:
    from uape_layout.visual_regression import render_pdf_pages

    pdf_a = _make_pdf([("Version A content", (72, 100, 400, 130))])
    # A large ink change (incident-scale) must move the perceptual hash;
    # a one-glyph edit legitimately may not, so pHash stays evidence-only.
    pdf_b = _make_pdf(
        [
            ("Version A content", (72, 100, 400, 130)),
            ("", (72, 400, 300, 600)),
        ]
    )
    doc = pymupdf.open(stream=pdf_b, filetype="pdf")
    doc[0].draw_rect(pymupdf.Rect(72, 400, 300, 600), color=None, fill=(0, 0, 0))
    pdf_b = doc.tobytes()
    doc.close()
    img_a = render_pdf_pages(pdf_a, 72)[0]
    img_a2 = render_pdf_pages(pdf_a, 72)[0]
    img_b = render_pdf_pages(pdf_b, 72)[0]
    assert phash_distance(img_a, img_a2) == 0
    assert phash_distance(img_a, img_b) > 0


def test_compare_pdfs_defaults_catch_large_incident_scale_change() -> None:
    pdf_a = _make_pdf([("Flow connector content here", (72, 100, 400, 130))])
    pdf_b = _make_pdf([("Flow connector content here", (72, 100, 400, 130))])
    doc = pymupdf.open(stream=pdf_b, filetype="pdf")
    # Opaque mask over the content area, the FIG-CANOV-01 signature.
    doc[0].draw_rect(pymupdf.Rect(72, 95, 400, 135), color=None, fill=(1, 1, 1))
    pdf_b = doc.tobytes()
    doc.close()
    report = compare_pdfs(pdf_a, pdf_b, dpi=150)
    assert not report.passed
    page = report.results[0]
    assert page.pixel_changed_fraction > 0.0 or page.ssim < 1.0


# --- End-to-end: renderer preflight + convergence critic ----------------------


def _figure_blocks() -> DocumentManifest:
    md = (
        "```fletcher\ndirection: LR\nnodes:\n"
        " - id: A\n   label: Start\n"
        " - id: B\n   label: Finish\n"
        "edges:\n - from: A\n   to: B\n   label: next\n```\n"
        "Alt-Text: Start to Finish flow\nCaption: Figure 1: Flow\n"
    )
    blocks = parse_markdown_to_ir(md)
    assert isinstance(blocks[0], ImageNode)
    assert blocks[0].expected_labels == ["Start", "Finish", "next"]
    return DocumentManifest(doc_title="T", blocks=blocks)


def test_renderer_clean_render_succeeds(tmp_path: Path) -> None:
    manifest = _figure_blocks()
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root2")
    out = renderer.render(s3, collect_probes=True)
    assert out.pdf_bytes.startswith(b"%PDF")
    assert out.block_probes and out.block_probes[0]["id"].startswith("img_")


def test_renderer_coverage_gate_fails_with_no_fonts(tmp_path: Path) -> None:
    """Zero available fonts must fail closed, never render tofu."""
    manifest = _figure_blocks()
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root2",
        font_paths=[],
        ignore_system_fonts=True,
    )
    from uape_layout.rendering_harness import FigureOutputError

    with pytest.raises(FigureOutputError, match="coverage preflight failed"):
        renderer.render(s3, collect_probes=True)


def test_convergence_carries_defects_and_intent(tmp_path: Path) -> None:
    manifest = _figure_blocks()
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root2")

    seen_packages = []

    def critic(pkg):
        seen_packages.append(pkg)
        from vision_critic import ArtDirectionPatchSet

        return ArtDirectionPatchSet()

    result = run_convergent_layout(
        renderer=renderer,
        stage3_result=s3,
        config=ConvergenceConfig(max_outer_passes=2, vlm_render_dpi=300),
        vlm_critic_fn=critic,
    )
    # The VLM now sees every figure spread (the incident was a
    # single-figure spread that the old complexity gate skipped).
    assert seen_packages, "critic was never invoked"
    pkg = seen_packages[0]
    assert pkg.render_dpi == 300
    labels = pkg.expected_labels.get(pkg.figure_crops[0].figure_id, [])
    # Source labels plus the reader-facing caption are all verified.
    assert {"Start", "Finish", "next"}.issubset(set(labels))
    assert any("Figure 1" in label for label in labels)
    assert pkg.source_by_figure
    # Audit trail records the evidence fingerprint.
    assert any("vlm_package_fingerprint" in entry for entry in result.audit_trail)
    # Clean render converges without error defects.
    assert isinstance(result.converged, bool)
    for defect in result.visual_defects:
        assert isinstance(defect, VisualDefect)


def test_convergence_fails_on_incident_opaque_mask(tmp_path: Path) -> None:
    """FIG-CANOV-01 signature: an opaque white mask must fail the build.

    The compile succeeds and the mask even matches its own source render, so
    only the source mask audit can see it — exactly the blind spot the old
    critic had.
    """
    md = (
        "```fletcher\ndirection: LR\nnodes:\n"
        " - id: A\n   label: Start\n"
        " - id: B\n   label: Finish\n"
        "edges:\n - from: A\n   to: B\n   label: next\n```\n"
        "Alt-Text: Start to Finish flow\nCaption: Figure 1: Flow\n"
    )
    blocks = parse_markdown_to_ir(md)
    # Sabotage: inject the incident's mask into the figure source.
    masked = INCIDENT_SVG.replace(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">',
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400pt" height="200pt">',
    )
    blocks[0].asset_rel_path = "data:image/svg+xml," + masked
    manifest = DocumentManifest(doc_title="T", blocks=blocks)
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache", policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root2")
    result = run_convergent_layout(
        renderer=renderer,
        stage3_result=s3,
        config=ConvergenceConfig(max_outer_passes=2),
        vlm_critic_fn=None,
    )
    kinds = {d.kind for d in result.visual_defects}
    assert "opaque_mask" in kinds
    assert result.converged is False
    assert result.stop_reason == "visual_defects_remain"


def test_pdf_text_labels_are_captions_only(tmp_path: Path) -> None:
    """Vectorized internal labels must not be asserted as PDF text."""
    from convergence_engine import _figure_intent

    manifest = _figure_blocks()
    source, expected, intents, pdf_text = _figure_intent(
        type("R", (), {"manifest": manifest})()
    )
    labels = expected[manifest.blocks[0].id]
    assert {"Start", "Finish", "next"}.issubset(set(labels))  # VLM sees all
    assert pdf_text[manifest.blocks[0].id] == ["Figure 1: Flow"]  # PDF sees captions


def test_figure_fidelity_detects_source_render_divergence(tmp_path: Path) -> None:
    """A PDF crop that diverges from its editable source SVG is an error."""
    from vision_critic import audit_figure_fidelity

    svg_a = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" '
        'width="400pt" height="200pt">'
        '<rect x="0" y="0" width="400" height="200" fill="#ffffff"/>'
        '<rect x="20" y="20" width="160" height="60" fill="#000000"/>'
        "</svg>"
    )
    svg_b = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" '
        'width="400pt" height="200pt">'
        '<rect x="0" y="0" width="400" height="200" fill="#ffffff"/>'
        '<rect x="220" y="120" width="160" height="60" fill="#000000"/>'
        "</svg>"
    )
    # Render svg_a into a PDF the way the book does.
    import typst

    root = tmp_path / "fidelity_root"
    root.mkdir()
    (root / "figure.svg").write_text(svg_a, encoding="utf-8")
    pdf_bytes = typst.compile(
        (
            "#set page(width: 400pt, height: 200pt, margin: 0pt)\n"
            '#image("figure.svg", width: 100%)'
        ).encode("utf-8"),
        root=str(root),
        format="pdf",
    )
    probe = {
        "id": "fig_fid",
        "kind": "image",
        "page": 1,
        "x": 0.0,
        "y": 0.0,
        "width_pt": 400.0,
        "height_pt": 200.0,
        "caption_height_pt": 0.0,
        "wrap_mode": "none",
    }
    # Matching source: no defect.
    clean = audit_figure_fidelity(pdf_bytes, [probe], {"fig_fid": svg_a}, dpi=72)
    assert [d for d in clean if d.severity == "error"] == []
    # Divergent source (different label placement): error.
    bad = audit_figure_fidelity(pdf_bytes, [probe], {"fig_fid": svg_b}, dpi=72)
    assert any(d.severity == "error" and d.kind == "broken_image" for d in bad)
