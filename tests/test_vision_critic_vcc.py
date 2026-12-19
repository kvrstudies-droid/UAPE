"""VCC-1.0.0 controls — one test per contract clause (ADR-0006 gate).

Every normative rule in contracts/vision-critic-1.0.0.md has a positive
or negative control here or in tests/test_fig_canov_critic.py (cited by
the clause map); the clause-control matrix is itself tested.

Negative controls include the FIG-CANOV-01 replay, a real font
substitution (rendered with no FA fonts), a real text-overflow PDF, and
the real figure-collision boundary (complementary with LCC).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import get_args

import pymupdf
import pytest

from uape_layout import font_assurance as fa
from uape_layout import layout_composition as lcc
from uape_layout.schema import DocumentManifest, ImageNode, TextSpan, ParagraphNode, HeadingNode
from vision_critic import (
    CriticVerdict,
    DefectKind,
    VisualDefect,
    _tile_windows,
    audit_document_channels,
    audit_figure_fidelity,
    audit_ink_collisions,
    audit_pdf_text_geometry,
    audit_svg_masks,
    build_spread_audit_package,
    is_font_substitution,
    verdict_from_defects,
)

CONTRACT = Path("contracts/vision-critic-1.0.0.md")
ADR = Path("docs/adr-0006-vision-critic-hardening.md")
BASELINE_PDF = Path("tests/baselines/vcc_probe.pdf")
BASELINE_SHA256 = "da932392a5797982b2ad08c1210419c6ab0ff6cc0777ab08a4fc3b0d1a267945"

# The incident signature (shared with tests/test_fig_canov_critic.py).
INCIDENT_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">
  <rect x="0" y="0" width="400" height="200" fill="#ffffff"/>
  <path d="M 50 50 L 200 50" stroke="#000" stroke-width="2" fill="none"/>
  <rect x="140" y="40" width="40" height="20" fill="#ffffff"/>
  <rect x="140" y="140" width="40" height="20" fill="#ffffff"/>
  <rect x="20" y="70" width="30" height="18" fill="white"/>
  <rect x="200" y="70" width="30" height="18" fill="#FFFFFF"/>
</svg>
"""


def _mk(build, width=300, height=300) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=width, height=height)
    build(page)
    pdf = doc.tobytes()
    doc.close()
    return pdf


def _kinds(defects):
    return [d.kind for d in defects]


# --------------------------------------------------------------------------
# R-VCC-1: taxonomy integrity (no dead kinds, no silent resurrection)
# --------------------------------------------------------------------------


def test_taxonomy_kinds_all_constructed():
    """R-VCC-1.1: every closed-taxonomy kind has a constructor site."""
    src = Path("vision_critic.py").read_text(encoding="utf-8")
    kinds = get_args(DefectKind)
    assert len(kinds) == 14, kinds
    missing = [k for k in kinds if f'kind="{k}"' not in src]
    assert not missing, f"dead taxonomy kinds (no constructor): {missing}"


def test_taxonomy_retired_kinds_absent():
    """R-VCC-1.2: renderer-sourced kinds stay retired (ADR-0006 §6)."""
    kinds = set(get_args(DefectKind))
    for retired in ("arrow_detached", "connector_crossing", "label_overlap"):
        assert retired not in kinds, retired
    # And the renderer still rejects those conditions upstream.
    md = Path("src/uape_layout/markdown_figures.py").read_text(encoding="utf-8")
    assert "is detached" in md and "overlaps a connector" in md


# --------------------------------------------------------------------------
# R-VCC-2.x: per-class positive + negative controls
# --------------------------------------------------------------------------


def test_page_edge_overflow_control():
    """R-VCC-2.1: text inside the 6 pt safety margin fails; clear text passes."""
    def edge(page):
        page.insert_text((1, 50), "at the edge", fontsize=10, fontname="helv")

    def clear(page):
        page.insert_text((50, 50), "comfortably inside", fontsize=10, fontname="helv")

    bad = audit_pdf_text_geometry(_mk(edge), [])
    assert "page_edge_overflow" in _kinds(bad)
    assert bad[0].bbox_pt is not None and len(bad[0].bbox_pt) == 4
    good = audit_pdf_text_geometry(_mk(clear), [])
    assert "page_edge_overflow" not in _kinds(good)


def test_text_outside_container_control():
    """R-VCC-2.2: >40% of a center-inside span outside the probe fails."""
    probe = {"kind": "image", "page": 1, "id": "f1",
             "x": 40.0, "y": 40.0, "width_pt": 60.0, "height_pt": 60.0}

    def escaping(page):
        page.draw_line((45, 90), (95, 90))  # ink so blank_figure stays quiet
        # Measured span: x 10..~185 vs rect x1=100 -> center 97.5 INSIDE,
        # ~49% of the box outside -> text_outside_container.
        page.insert_text((10, 70), "this text runs far past the box edge", fontsize=10, fontname="helv")

    defects = audit_pdf_text_geometry(_mk(escaping), [probe])
    kinds = _kinds(defects)
    assert "text_outside_container" in kinds, kinds

    def inside(page):
        page.draw_line((45, 90), (95, 90))
        page.insert_text((45, 70), "small", fontsize=8, fontname="helv")

    assert "text_outside_container" not in _kinds(
        audit_pdf_text_geometry(_mk(inside), [probe])
    )


def test_clipped_text_control():
    """R-VCC-2.3: left/right straddle within the 40% band is clipped_text;
    a top-edge ascender straddle stays benign (negative control)."""
    probe = {"kind": "image", "page": 1, "id": "f1",
             "x": 40.0, "y": 40.0, "width_pt": 120.0, "height_pt": 80.0}

    def clipped(page):
        page.draw_line((50, 100), (150, 100))  # vector ink in the box
        # Measured span: (115, 59.25, 167.79, 72.99) vs rect x1=160 ->
        # center 141 inside, ~15% outside, right escape 7.8pt (>=4pt,
        # about one glyph) -> clipped_text. A 2.0pt bearing overhang is
        # the calibrated NON-claim (see contract R-VCC-2.3).
        page.insert_text((115, 70), "clip me now", fontsize=10, fontname="helv")

    defects = audit_pdf_text_geometry(_mk(clipped), [probe])
    clipped_defs = [d for d in defects if d.kind == "clipped_text"]
    assert clipped_defs, _kinds(defects)
    assert clipped_defs[0].bbox_pt is not None
    assert "right" in clipped_defs[0].message

    def top_straddle(page):
        page.draw_line((50, 100), (150, 100))
        # Text whose box straddles ONLY the top edge by ~2.5pt (~20% of
        # the line box): within the 40% band — benign ascender behaviour.
        page.insert_text((60, 47), "ascender straddle", fontsize=10, fontname="helv")

    kinds = _kinds(audit_pdf_text_geometry(_mk(top_straddle), [probe]))
    assert "clipped_text" not in kinds, kinds
    assert "text_outside_container" not in kinds, kinds


def test_text_collision_control():
    """R-VCC-2.4: two overlapping word boxes collide; separate words pass."""
    def collide(page):
        page.insert_text((30, 50), "AAAA overlapping run", fontsize=10, fontname="helv")
        page.insert_text((35, 52), "BBBB overlapping run", fontsize=10, fontname="helv")

    def clear(page):
        page.insert_text((30, 50), "first line", fontsize=10, fontname="helv")
        page.insert_text((30, 70), "second line", fontsize=10, fontname="helv")

    assert "text_collision" in _kinds(audit_pdf_text_geometry(_mk(collide), []))
    assert "text_collision" not in _kinds(audit_pdf_text_geometry(_mk(clear), []))


def test_missing_glyph_control():
    """R-VCC-2.5: NUL .notdef slots (real DejaVu construction) fail;
    a clean render passes."""
    dv = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    if not Path(dv).exists():
        pytest.skip("system DejaVu unavailable for the .notdef construction")

    def tofu(page):
        page.insert_font(fontname="DJV", fontfile=dv)
        page.insert_text((30, 80), "తెలుగు", fontsize=14, fontname="DJV")

    defects = audit_pdf_text_geometry(_mk(tofu), [])
    assert "missing_glyph" in _kinds(defects), _kinds(defects)

    def clean(page):
        page.insert_text((30, 80), "plain ascii text", fontsize=10, fontname="helv")

    assert "missing_glyph" not in _kinds(audit_pdf_text_geometry(_mk(clean), []))


def test_font_substitution_real_render():
    """R-VCC-2.6: REAL rendered substitution — Typst with no FA fonts sets
    Telugu in Libertinus Serif; the critic flags it. FA-font render passes."""
    import typst

    bad_src = '#set page(width:200pt,height:80pt,margin:10pt)\nతెలుగు subst probe\n'.encode()
    bad_pdf = typst.compile(
        bad_src, format="pdf", ignore_system_fonts=True, font_paths=[]
    )
    bad = audit_pdf_text_geometry(bad_pdf, [])
    subs = [d for d in bad if d.kind == "font_substitution"]
    assert subs, _kinds(bad)
    assert "LibertinusSerif" in subs[0].message
    assert subs[0].bbox_pt is not None

    good_src = '#set page(width:200pt,height:80pt,margin:10pt)\nతెలుగు subst probe\n'.encode()
    good_pdf = typst.compile(
        good_src, format="pdf", ignore_system_fonts=True,
        font_paths=[str(fa.FONTS_DIR)],
    )
    assert "font_substitution" not in _kinds(audit_pdf_text_geometry(good_pdf, []))
    # Unit guard for the predicate itself.
    assert is_font_substitution("తెలుగు", "DejaVuSans")
    assert not is_font_substitution("తెలుగు", "NotoSansTelugu-Regular")


def test_low_contrast_control():
    """R-VCC-2.7: faint gray text fails WCAG; black passes (warning class)."""
    def faint(page):
        page.insert_text((30, 50), "faint text", fontsize=10, fontname="helv",
                         color=(0.75, 0.75, 0.75))

    def solid(page):
        page.insert_text((30, 50), "solid text", fontsize=10, fontname="helv",
                         color=(0, 0, 0))

    faint_defs = audit_pdf_text_geometry(_mk(faint), [])
    assert "low_contrast" in _kinds(faint_defs)
    assert all(d.severity == "warning" for d in faint_defs if d.kind == "low_contrast")
    assert "low_contrast" not in _kinds(audit_pdf_text_geometry(_mk(solid), []))


def test_illegible_downscale_control():
    """R-VCC-2.8: 2pt text is below the 12px@300dpi floor; 10pt passes."""
    def tiny(page):
        page.insert_text((30, 50), "tiny text", fontsize=2, fontname="helv")

    def normal(page):
        page.insert_text((30, 50), "normal text", fontsize=10, fontname="helv")

    assert "illegible_downscale" in _kinds(audit_pdf_text_geometry(_mk(tiny), []))
    assert "illegible_downscale" not in _kinds(
        audit_pdf_text_geometry(_mk(normal), [])
    )


# --------------------------------------------------------------------------
# R-VCC-5: channels, LCC-REC reconciliation, plan intent
# --------------------------------------------------------------------------


def _tmp_source_and_pdf(tmp_assets: Path, hide: bool) -> tuple[str, bytes]:
    import typst
    import numpy as np
    from PIL import Image

    arr = np.full((64, 64, 3), 90, np.uint8)
    Image.fromarray(arr).save(tmp_assets / "q.png")
    if hide:
        src = (
            "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
            '#hide(image("q.png"))\n'
            "Visible text.\n"
        )
    else:
        src = (
            "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
            '#figure(image("q.png", alt: "a"), caption: [c])\n'
        )
    pdf = typst.compile(
        src.encode("utf-8"), format="pdf", root=str(tmp_assets),
        font_paths=[str(fa.FONTS_DIR)], ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
    )
    return src, pdf


def test_declaration_mismatch_channel(tmp_path):
    # root must point at the directory holding q.png (query channel).
    """R-VCC-5.1: query channel sees the hidden image, pymupdf does not ->
    declaration_mismatch carrying LCC-REC-001, never a silent pass."""
    src, pdf = _tmp_source_and_pdf(tmp_path, hide=True)
    defects = audit_document_channels(pdf, src.encode("utf-8"), [], root=str(tmp_path))
    mismatches = [d for d in defects if d.kind == "declaration_mismatch"]
    assert mismatches, _kinds(defects)
    assert mismatches[0].evidence == "LCC-REC-001"
    assert "structure" in mismatches[0].message and "positions" in mismatches[0].message
    assert verdict_from_defects(defects).status == "fail"
    # Agreement control: a normal figure produces no mismatch.
    ok_src, ok_pdf = _tmp_source_and_pdf(tmp_path, hide=False)
    ok_defs = audit_document_channels(ok_pdf, ok_src.encode("utf-8"), [], root=str(tmp_path))
    assert "declaration_mismatch" not in _kinds(ok_defs)


def _make_image_plan(box_w: float):
    """A minimal LayoutPlan with one image whose box intent is box_w pt."""
    from uape_layout.layout_composition import (
        ConstraintReport, ImageDecision, LayoutPlan, PageSetup,
        PaginationDecision, PlacementDecision, Provenance, TypographyDecision,
    )

    return LayoutPlan(
        page_setup=PageSetup(),
        typography=[TypographyDecision(
            block_id="i1", role="figure", family_hint="Noto Sans Telugu",
            size_pt=10.5, leading_mult=1.5)],
        images=[ImageDecision(
            block_id="i1", native_px=(800, 600), aspect=4 / 3,
            focal_norm=(0.5, 0.5), quiet_zone_px=(0, 0, 0, 0),
            palette_hex=["#ffffff"], text_color="#000000",
            contrast_ratio=21.0, requested_pt=(box_w, box_w * 0.75),
            box_width_pt=box_w, box_height_pt=box_w * 0.75,
            saliency_peak_ratio=1.0)],
        placements=[PlacementDecision(block_id="i1", order=0, role="figure",
                                      width_scale=1.0, gap_after_pt=10)],
        pagination=PaginationDecision(block_order=["i1"]),
        provenance=Provenance(engine_version="t", lcc_version=lcc.LCC_VERSION,
                              manifest_sha256="0" * 64, ir_sha256="1" * 64),
        constraints=ConstraintReport(hard_ok=True, n_variables=2, n_constraint_rows=2),
    )


def test_misplaced_figure_plan():
    """R-VCC-5.2: probe rect vs LayoutPlan box (±2pt) -> misplaced_figure."""
    probe = {"kind": "image", "page": 1, "id": "i1",
             "x": 40.0, "y": 40.0, "width_pt": 200.0, "height_pt": 150.0}
    pdf = _mk(lambda page: page.draw_rect(pymupdf.Rect(40, 40, 240, 190)))

    make_plan = _make_image_plan

    # Aligned intent (200pt landed vs 200pt plan): silent.
    aligned = audit_document_channels(pdf, b"#set page(width:300pt,height:300pt)\nx", [probe],
                                      plan=make_plan(200.0))
    assert "misplaced_figure" not in _kinds(aligned)
    # Off intent (plan says 120pt, landed 200pt): flagged with coordinates.
    off = audit_document_channels(pdf, b"#set page(width:300pt,height:300pt)\nx", [probe],
                                  plan=make_plan(120.0))
    mis = [d for d in off if d.kind == "misplaced_figure"]
    assert mis, _kinds(off)
    assert mis[0].bbox_pt is not None and mis[0].figure_id == "i1"
    assert "120.0pt" in mis[0].message


def test_audit_document_channels_clean():
    """R-VCC-4.1: the combined entry runs the vector path end-to-end and
    stays silent on a clean document (channels exercised, not assumed)."""
    def clean(page):
        page.insert_text((50, 60), "clean vector-path document", fontsize=10, fontname="helv")
        page.draw_line((50, 100), (200, 100))

    pdf = _mk(clean)
    src = b"#set page(width: 300pt, height: 300pt, margin: 20pt)\nclean\n"
    defects = audit_document_channels(pdf, src, [])
    assert defects == [], [(d.kind, d.message) for d in defects]


# --------------------------------------------------------------------------
# R-VCC-5.1 / FIG-CANOV-01 replay
# --------------------------------------------------------------------------


def test_fig_canov_01_replay_verdict():
    """R-VCC-5.1: the incident SVG replays to a structured FAIL verdict
    (opaque masks), never a silent pass."""
    defects = audit_svg_masks(INCIDENT_SVG, figure_id="fig1")
    verdict = verdict_from_defects(defects)
    assert verdict.status == "fail"
    assert {d.kind for d in verdict.defects} == {"opaque_mask"}
    assert len(verdict.defects) == 4  # the four incident masks
    # Clean control: full-canvas background alone passes.
    clean = INCIDENT_SVG.replace(
        '<rect x="140" y="40" width="40" height="20" fill="#ffffff"/>', ""
    ).replace(
        '<rect x="140" y="140" width="40" height="20" fill="#ffffff"/>', ""
    ).replace(
        '<rect x="20" y="70" width="30" height="18" fill="white"/>', ""
    ).replace(
        '<rect x="200" y="70" width="30" height="18" fill="#FFFFFF"/>', ""
    )
    assert verdict_from_defects(audit_svg_masks(clean, figure_id="fig1")).status == "pass"


def test_figure_collision_real_case():
    """R-VCC-2.x boundary (real figure-collision case): vision_critic
    catches the placed-rect-over-words collision with coordinates via the
    ink audit while document channels stay word-clean."""
    src = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
#place(top + left, dx: 40pt, dy: 60pt,
  rect(width: 120pt, height: 80pt, fill: rgb("#2b5f8e")))
Body words flowing across the page where the placed figure rectangle
overlaps the text lines, creating a figure-level ink collision that the
word-level document channels must not claim as their own domain here.
"""
    import typst

    pdf = typst.compile(
        src.encode("utf-8"), format="pdf", font_paths=[str(fa.FONTS_DIR)],
        ignore_system_fonts=True, timestamp=lcc.EPOCH_ZERO,
    )
    probes = [{"id": "figc", "kind": "image", "wrap_mode": "none",
               "page": 1, "x": 40.0, "y": 60.0, "width_pt": 120.0, "height_pt": 80.0}]
    defects = audit_ink_collisions(pdf, probes)
    assert defects and defects[0].colliding_words > 0
    # Document channels (word geometry) do NOT claim this class.
    assert "text_collision" not in _kinds(audit_pdf_text_geometry(pdf, []))


# --------------------------------------------------------------------------
# R-VCC-3: verdict schema + coordinates
# --------------------------------------------------------------------------


def test_verdict_coordinates():
    """R-VCC-3.1: geometry defects carry bbox_pt point coordinates."""
    def edge(page):
        page.insert_text((1, 50), "at the edge", fontsize=10, fontname="helv")

    defects = audit_pdf_text_geometry(_mk(edge), [])
    geo = [d for d in defects if d.kind == "page_edge_overflow"]
    assert geo and geo[0].bbox_pt and len(geo[0].bbox_pt) == 4
    x0, y0, x1, y1 = geo[0].bbox_pt
    assert x0 < 6.0 and x0 < x1 and y0 < y1
    # Schema is closed and serializable (structured, not prose).
    payload = geo[0].model_dump(mode="json")
    assert set(payload) >= {"kind", "severity", "source", "message", "bbox_pt", "confidence"}


def test_verdict_fail_closed():
    """R-VCC-3.2: any error -> fail; warnings -> warn; empty -> pass."""
    err = VisualDefect(kind="page_edge_overflow", message="x", severity="error")
    warn = VisualDefect(kind="low_contrast", message="y", severity="warning")
    assert verdict_from_defects([err]).status == "fail"
    assert verdict_from_defects([warn]).status == "warn"
    assert verdict_from_defects([]).status == "pass"
    # An error cannot be masked by later warnings.
    assert verdict_from_defects([err, warn]).status == "fail"


# --------------------------------------------------------------------------
# R-VCC-8: visual_regression wired consumer (qa_gate baseline)
# --------------------------------------------------------------------------


def test_visual_baseline_pin():
    """R-VCC-8.2: the committed baseline PDF is hash-pinned."""
    assert BASELINE_PDF.exists(), BASELINE_PDF
    sha = hashlib.sha256(BASELINE_PDF.read_bytes()).hexdigest()
    assert sha == BASELINE_SHA256, (
        "vcc_probe.pdf changed — regeneration must update the pin in review"
    )


def test_visual_baseline_qa_gate_wired(tmp_path):
    """R-VCC-8.1: qa_gate(visual_baseline_pdf=...) passes on the identical
    target and fails on a changed one — the module has a real consumer."""
    from qa_gate import run_prepress_qa_gate

    target = tmp_path / "target.pdf"
    target.write_bytes(BASELINE_PDF.read_bytes())
    report = run_prepress_qa_gate(
        target,
        visual_baseline_pdf=BASELINE_PDF,
        visual_critic=False,
        strict_external_tools=False,
    )
    assert report.visual_baseline_status == "pass", report.issues

    # Changed target: different render -> baseline regression -> fail.
    import typst

    changed = typst.compile(
        b"#set page(width: 300pt, height: 300pt, margin: 24pt)\n"
        b"#set text(font: \"Noto Sans Telugu\", size: 11pt)\n"
        b"CHANGED content for baseline regression.\n",
        format="pdf", font_paths=[str(fa.FONTS_DIR)], ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
    )
    target2 = tmp_path / "changed.pdf"
    target2.write_bytes(changed)
    report2 = run_prepress_qa_gate(
        target2,
        visual_baseline_pdf=BASELINE_PDF,
        visual_critic=False,
        strict_external_tools=False,
    )
    assert report2.visual_baseline_status == "fail", report2.issues
    assert any("Visual baseline regression" in i for i in report2.issues)


# --------------------------------------------------------------------------
# R-VCC-9: clause-control matrix
# --------------------------------------------------------------------------


def test_vcc_clause_control_matrix():
    contract = CONTRACT.read_text(encoding="utf-8")
    clauses = set(re.findall(r"R-VCC-\d+\.\d+", contract))
    assert clauses, "contract must name clauses"
    section10 = contract.split("## 10.")[1]
    mapped = set(re.findall(r"R-VCC-\d+\.\d+", section10))
    missing = clauses - mapped
    assert not missing, f"clauses without §10 controls: {sorted(missing)}"
    # Every control CITED in §10 must actually exist (cited != dropped).
    here = Path(__file__).read_text(encoding="utf-8")
    canov = Path("tests/test_fig_canov_critic.py").read_text(encoding="utf-8")
    tests = set(re.findall(r"def (test_[a-z0-9_]+)\(", here))
    canov_tests = set(re.findall(r"def (test_[a-z0-9_]+)\(", canov))
    cited = set(re.findall(r"`(test_[a-z0-9_]+)`", section10))
    missing_cited = cited - tests - canov_tests
    assert not missing_cited, f"cited controls missing: {sorted(missing_cited)}"
    # Every test in this file is cited in §10 OR in the ADR-0006 §7 process
    # record (hardening-closure rows) — no uncited controls, ever.
    adr = ADR.read_text(encoding="utf-8")
    adr_sec7 = adr.split("## 7.")[1].split("## 8.")[0]
    uncited = {t for t in tests if t not in cited and t not in adr_sec7}
    assert not uncited, f"tests cited nowhere (§10 or ADR §7): {sorted(uncited)}"
    # The ADR gate exists and records the root cause (evidence, not narrative).
    assert "Phase 2" in adr and "Confirmed" in adr and "Unverifiable" in adr


# ==========================================================================
# VCC hardening closure — residual gaps 1-8 (ADR-0006 §7 process record)
# ==========================================================================


def test_tile_windows_cover_crop_without_blind_gaps():
    """Gap 1 (FIXED): tiling strategy — windows tile the whole crop with
    >=128px context overlap; package tile_count derives from crop pixels."""
    import numpy as np

    tile, overlap = 1024, 128
    step = tile - overlap
    for w, h in [(2500, 1400), (1024, 1024), (100, 80), (1025, 37), (5000, 100)]:
        windows = _tile_windows(w, h, tile, overlap)
        assert windows, (w, h)
        grid = np.zeros((h, w), dtype=bool)
        for x0, y0, x1, y1 in windows:
            assert 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, (w, h, (x0, y0, x1, y1))
            grid[y0:y1, x0:x1] = True
        assert grid.all(), f"blind gap in {w}x{h} tiling"
        # Row/column starts: first at 0, consecutive starts <= step apart
        # (=> consecutive tiles overlap by >= overlap px, context preserved).
        xs = sorted({x0 for x0, _, _, _ in windows})
        ys = sorted({y0 for _, y0, _, _ in windows})
        assert xs[0] == 0 and ys[0] == 0
        assert all(b - a <= step for a, b in zip(xs, xs[1:]))
        assert all(b - a <= step for a, b in zip(ys, ys[1:]))
        assert max(x1 for _, _, x1, _ in windows) == w
        assert max(y1 for _, _, _, y1 in windows) == h

    # Package level: a 300pt figure at 300dpi is ~1250px > one tile, so the
    # tile_count must equal the window derivation over the real crop pixels.
    def build(page):
        page.insert_text((100, 170), "Figure label Start",
                         fontsize=12, fontname="helv")

    pdf = _mk(build, width=500, height=400)  # probe (90..390) fits the page
    probes = [{"id": "fig_t", "kind": "image", "page": 1, "x": 90.0, "y": 100.0,
               "width_pt": 300.0, "height_pt": 200.0, "caption_height_pt": 0.0}]
    pkg = build_spread_audit_package(pdf, [1], probes, dpi=300)
    crop = pkg.figure_crops[0]
    assert crop.width_px >= 1000
    t0 = pkg.figure_tiles[0]
    assert t0.tile_count == len(_tile_windows(
        crop.width_px, crop.height_px, pkg.tile_size_px, pkg.tile_overlap_px))
    assert t0.tile_count >= 2, "wide crop must split into >=2 full-res tiles"
    assert all(t.width_px <= pkg.tile_size_px for t in pkg.figure_tiles)


def test_default_path_no_vlm_and_audit_trail_captured(tmp_path: Path):
    """Gaps 2+7: VLM critic status = OPTIONAL external callback (never
    engaged by default — ADR-0006 §6 defer-with-trigger); the deterministic
    audit trail is captured per pass and JSON-round-trips (persistence for
    a real external callback: named trigger in ADR-0006 §7)."""
    import json

    md = (
        "```fletcher\ndirection: LR\nnodes:\n"
        " - id: A\n   label: Start\n"
        " - id: B\n   label: Finish\n"
        "edges:\n - from: A\n   to: B\n   label: next\n```\n"
        "Alt-Text: Start to Finish flow\nCaption: Figure 1: Flow\n"
    )
    from convergence_engine import ConvergenceConfig, run_convergent_layout
    from typst_renderer import TypstMasterRenderer
    from uape_layout.parsers import parse_markdown_to_ir
    from uape_layout.schema import DocumentManifest
    from uape_layout.stage3_processor import enrich_manifest_geometry
    from uape_layout.stem_runner import SandboxPolicy, render_stem_blocks

    blocks = parse_markdown_to_ir(md)
    manifest = DocumentManifest(doc_title="T", blocks=blocks)
    s2 = render_stem_blocks(manifest, tmp_path / "root", tmp_path / "cache",
                            policy=SandboxPolicy(mode="auto"))
    s3 = enrich_manifest_geometry(s2, tmp_path / "root", tmp_path / "cache")
    renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root2")
    result = run_convergent_layout(
        renderer=renderer,
        stage3_result=s3,
        config=ConvergenceConfig(max_outer_passes=2),
        vlm_critic_fn=None,  # the default production path
    )
    # Gap 2: optional-by-default — no VLM package evidence is ever built.
    assert result.converged is True, (result.stop_reason, result.visual_defects)
    assert not any("vlm_package_fingerprint" in e for e in result.audit_trail)
    # Gap 7: deterministic capture machinery — every pass dumps structured
    # defects; the trail is JSON-serialisable (loggable when persisted).
    assert result.audit_trail, "audit trail must not be empty"
    for entry in result.audit_trail:
        assert "pass" in entry and "defects" in entry, entry.keys()
        assert isinstance(entry["defects"], list)
    json.dumps(result.audit_trail)  # fails if the trail is not loggable


def test_pathified_label_ssim_cross_check(tmp_path: Path):
    """Gap 3 (FIXED): pathified labels carry no extractable text, so the
    source-vs-render SSIM fidelity check is the ONLY cross-check — a direct
    control that it detects a moved pathified label."""
    import typst

    def svg_with_label(label_dx: int) -> str:
        # Label drawn as glyph-stroke paths: no <text> anywhere (pathified).
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" '
            'width="400pt" height="200pt">'
            '<rect x="0" y="0" width="400" height="200" fill="#ffffff"/>'
            f'<g transform="translate({label_dx},0)" fill="#000000">'
            '<path d="M 40 150 L 40 170 M 40 150 L 60 150 L 60 160 L 40 160"/>'
            '<path d="M 70 150 L 70 170 M 70 150 L 90 150 M 70 160 L 85 160"/>'
            '<path d="M 100 150 L 100 170 M 100 150 L 120 150 L 120 170 L 100 170"/>'
            '<path d="M 130 150 L 150 150 M 140 150 L 140 170"/>'
            "</g></svg>"
        )

    root = tmp_path / "pathified_root"
    root.mkdir()
    svg = svg_with_label(0)
    (root / "figure.svg").write_text(svg, encoding="utf-8")
    pdf_bytes = typst.compile(
        (
            "#set page(width: 400pt, height: 200pt, margin: 0pt)\n"
            '#image("figure.svg", width: 100%)'
        ).encode("utf-8"),
        root=str(root),
        format="pdf",
    )
    # The label is pathified: nothing alphabetic is extractable from the PDF.
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        text = doc[0].get_text()
    assert not any(c.isalpha() for c in text), repr(text)

    probe = {"id": "fig_path", "kind": "image", "page": 1, "x": 0.0, "y": 0.0,
             "width_pt": 400.0, "height_pt": 200.0, "caption_height_pt": 0.0,
             "wrap_mode": "none"}
    clean = audit_figure_fidelity(pdf_bytes, [probe], {"fig_path": svg}, dpi=72)
    assert [d for d in clean if d.severity == "error"] == []

    moved = audit_figure_fidelity(
        pdf_bytes, [probe], {"fig_path": svg_with_label(160)}, dpi=72)
    hits = [d for d in moved if d.kind == "broken_image"]
    assert hits, [(d.kind, d.message) for d in moved]
    assert "SSIM" in hits[0].message, hits[0].message
    assert verdict_from_defects(moved).status in ("warn", "fail")


def _arrow_like(points):
    """Arrow triangle whose tip equals the route tip (valid arrowhead)."""
    import math

    (x0, y0), (x1, y1) = points[-2:]
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    bx, by = x1 - 6 * ux, y1 - 6 * uy
    return [(bx + 3.5 * uy, by - 3.5 * ux), (x1, y1), (bx - 3.5 * uy, by + 3.5 * ux)]


def test_retired_conditions_rejected_upstream():
    """Gap 4 (FIXED): the retired taxonomy kinds are still REJECTED — as
    native FigureLayoutError render rejections at geometry-audit level.
    Retirement removes dead critic constructors; it must not drop checks."""
    from uape_layout.markdown_figures import (
        Box,
        DiagramGeometry,
        EdgeRoute,
        FigureLayoutError,
        audit_diagram_geometry,
    )

    # (a) arrowhead detached — retired kind `arrow_detached`.
    nodes = {"A": Box(10, 10, 40, 20), "B": Box(60, 10, 60, 20)}
    pts = [(50, 20), (60, 20)]
    detached = EdgeRoute("A", "B", "", pts, [(54, 20), (59, 20), (54, 24)], None)
    with pytest.raises(FigureLayoutError, match="is detached"):
        audit_diagram_geometry(DiagramGeometry(200, 100, nodes, [detached]))

    # (b) label overlaps a connector — retired connector/label family.
    nodes2 = {"A": Box(0, 0, 40, 20), "B": Box(100, 0, 40, 20),
              "C": Box(100, 60, 40, 20)}
    r1_pts = [(40, 10), (100, 10)]
    r1 = EdgeRoute("A", "B", "lbl", r1_pts, _arrow_like(r1_pts), Box(70, 40, 20, 12))
    r2_pts = [(40, 10), (100, 70)]
    r2 = EdgeRoute("A", "C", "", r2_pts, _arrow_like(r2_pts), None)
    with pytest.raises(FigureLayoutError, match="overlaps a connector"):
        audit_diagram_geometry(DiagramGeometry(200, 100, nodes2, [r1, r2]))

    # (c) edge labels overlap each other — retired kind `label_overlap`.
    nodes3 = {"A": Box(0, 0, 40, 20), "B": Box(100, 0, 40, 20),
              "C": Box(100, 60, 40, 20)}
    p1 = [(40, 10), (100, 10)]
    p2 = [(40, 20), (40, 70), (100, 70)]
    l1 = EdgeRoute("A", "B", "x", p1, _arrow_like(p1), Box(55, 30, 40, 12))
    l2 = EdgeRoute("A", "C", "y", p2, _arrow_like(p2), Box(60, 34, 40, 12))
    with pytest.raises(FigureLayoutError, match="edge labels overlap each other"):
        audit_diagram_geometry(DiagramGeometry(200, 100, nodes3, [l1, l2]))


def test_top_edge_clip_band_miss_demonstrated():
    """Gap 6 (DEMONSTRATED non-claim): a TOP-edge straddle inside the 40%
    band passes the critic silently even though the line box is cut by the
    probe edge — the recorded bbox-heuristic miss (contract §9). The
    threshold boundary and the center-in scope are pinned alongside so the
    miss is falsifiable, not folklore."""
    probe = {"kind": "image", "page": 1, "id": "f1",
             "x": 40.0, "y": 40.0, "width_pt": 120.0, "height_pt": 80.0}
    rect = pymupdf.Rect(40, 40, 160, 120)

    def measure(baseline: float):
        def build(page):
            page.draw_line((50, 100), (150, 100))  # ink keeps blank_figure quiet
            page.insert_text((60, baseline), "ascender straddle",
                             fontsize=10, fontname="helv")
        pdf = _mk(build)
        with pymupdf.open(stream=pdf, filetype="pdf") as doc:
            spans = [s for b in doc[0].get_text("dict")["blocks"]
                     for l in b.get("lines", []) for s in l["spans"]]
        assert len(spans) == 1
        bb = pymupdf.Rect(spans[0]["bbox"])
        inter = (max(0.0, min(bb.x1, rect.x1) - max(bb.x0, rect.x0))
                 * max(0.0, min(bb.y1, rect.y1) - max(bb.y0, rect.y0)))
        outside = 1.0 - inter / (bb.width * bb.height)
        center = pymupdf.Point((bb.x0 + bb.x1) / 2.0, (bb.y0 + bb.y1) / 2.0)
        defects = audit_pdf_text_geometry(pdf, [probe])
        return outside, bool(rect.contains(center)), [d.kind for d in defects]

    # THE MISS: center inside, top-edge straddle within the 40% band.
    outside, center_in, kinds = measure(45.5)
    assert center_in
    assert 0.30 <= outside <= 0.40, f"expected in-band straddle, got {outside:.1%}"
    assert kinds == [], f"band miss must stay silent today, got {kinds}"

    # Boundary: the same text a hair deeper crosses 40% -> flagged.
    outside_b, center_b, kinds_b = measure(45.0)
    assert center_b
    assert outside_b > 0.40, outside_b
    assert "text_outside_container" in kinds_b, kinds_b

    # Center-in scope (contract §9): center outside the probe -> never
    # container-checked, however large the escape.
    outside_s, center_s, kinds_s = measure(43.0)
    assert not center_s and outside_s > 0.40
    assert "text_outside_container" not in kinds_s
    assert "clipped_text" not in kinds_s


def test_misplaced_figure_wiring_trigger_pin():
    """Gap 8 (DEFERRED-WITH-TRIGGER, assessment pinned): the detector sees
    plan box intent vs landed probe, but plan_to_layout_state does NOT
    realise image box widths (width_scale stays 1.0). Wiring that would be
    an LCC semantic change (ADR-0005), not a VCC change — trigger: the
    first pipeline run consuming an image LayoutPlan end-to-end
    (ADR-0006 §7 process record)."""
    plan = _make_image_plan(120.0)
    state = lcc.plan_to_layout_state(plan)
    # Intent recorded...
    assert plan.images[0].box_width_pt == 120.0
    # ...but NOT realised through the overrides channel today:
    assert state["overrides"]["i1"]["width_scale"] == 1.0
    # The unrealized delta is exactly what test_misplaced_figure_plan
    # detects at the critic boundary (200pt landed vs 120pt intent).
