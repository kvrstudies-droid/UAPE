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
    audit_document_channels,
    audit_ink_collisions,
    audit_pdf_text_geometry,
    audit_svg_masks,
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


def test_misplaced_figure_plan():
    """R-VCC-5.2: probe rect vs LayoutPlan box (±2pt) -> misplaced_figure."""
    probe = {"kind": "image", "page": 1, "id": "i1",
             "x": 40.0, "y": 40.0, "width_pt": 200.0, "height_pt": 150.0}
    pdf = _mk(lambda page: page.draw_rect(pymupdf.Rect(40, 40, 240, 190)))

    from uape_layout.layout_composition import (
        ConstraintReport, ImageDecision, LayoutPlan, PageSetup,
        PaginationDecision, PlacementDecision, Provenance, TypographyDecision,
    )

    def make_plan(box_w: float) -> LayoutPlan:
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
    # Every test in this file is named in §10 (≥90% coverage).
    here = Path(__file__).read_text(encoding="utf-8")
    tests = set(re.findall(r"def (test_[a-z0-9_]+)\(", here))
    named = set(re.findall(r"`(test_[a-z0-9_]+)`", section10))
    covered = tests & named
    assert len(covered) >= 0.9 * len(tests), sorted(tests - named)
    # The ADR gate exists and records the root cause (evidence, not narrative).
    adr = ADR.read_text(encoding="utf-8")
    assert "Phase 2" in adr and "Confirmed" in adr and "Unverifiable" in adr
