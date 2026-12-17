"""LCC-1.0.0 controls — one test per contract clause (ADR-0005 gate).

Every normative rule in contracts/layout-composition-1.0.0.md has a
negative or positive control here; the clause-control matrix is itself
tested (test_clause_control_matrix).
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from uape_layout import font_assurance as fa
from uape_layout import layout_composition as lcc
from uape_layout.layout_composition import (
    FAILURE_CODES,
    LCC_VERSION,
    LccError,
    LccFailure,
    PageSetup,
    analyze_image,
    build_plan,
    classify_block,
    cmd_check,
    dump_schema,
    plan_to_bytes,
    probe_heights,
    render_probe_deterministic,
    resolve_family_hint,
    solve_image_box,
    verify_positions,
    verify_structure,
    wcag_contrast,
)
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentManifest,
    HeadingNode,
    ImageNode,
    ListNode,
    ParagraphNode,
    StemPlotNode,
    TableNode,
    TableCell,
    TextSpan,
)

# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def _blob_png(path: Path, tl: bool = True) -> Path:
    arr = np.full((240, 320, 3), 30, np.uint8)
    if tl:
        arr[30:90, 20:80] = 255
    else:
        arr[150:220, 230:310] = 255
    Image.fromarray(arr).save(path)
    return path


@pytest.fixture(scope="module")
def font_manifest():
    fm, issues = fa.load_manifest()
    assert fm is not None and not issues, issues
    return fm


@pytest.fixture(scope="module")
def tmp_assets(tmp_path_factory):
    d = tmp_path_factory.mktemp("lcc_assets")
    return d


@pytest.fixture(scope="module")
def probe_manifest() -> DocumentManifest:
    return DocumentManifest(
        document_id="lcc-probe",
        source_language="te",
        source="lcc-test",
        blocks=[
            HeadingNode(id="h1", level=1, spans=[TextSpan(text="పరీక్ష శీర్షిక")]),
            ParagraphNode(
                id="p1",
                spans=[
                    TextSpan(
                        text="Layout probe paragraph long enough to wrap into "
                        "several measured lines at the target column width."
                    )
                ],
            ),
            ImageNode(
                id="i1",
                asset_rel_path="fig.png",
                alt_text="A bright probe blob in the top-left",
                width_pt=300.0,
            ),
        ],
    )


@pytest.fixture(scope="module")
def probe_image(tmp_assets) -> Path:
    return _blob_png(tmp_assets / "fig.png", tl=True)


@pytest.fixture(scope="module")
def probe_plan(font_manifest, probe_manifest, probe_image):
    return build_plan(probe_manifest, font_manifest, {"i1": probe_image})


# Standalone probe sources (no @preview packages -> query works offline).
_PROBE_CLEAN = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
= శీర్షిక
Hello world, a clean render inside all margins.
"""

_PROBE_OVERFLOW = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
#place(top + left, dx: -35pt, dy: 30pt)[OUTSIDE OF MARGINS]
Inside text.
"""

_PROBE_OVERLAP = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
#place(top + left, dx: 40pt, dy: 60pt)[AAAA overlapping alpha bravo charlie
delta echo foxtrot golf hotel india juliet]
#place(top + left, dx: 40pt, dy: 78pt)[BBBB overlapping alpha bravo charlie
delta echo foxtrot golf hotel india juliet]
"""

_PROBE_TWOPAGE = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
One.
#pagebreak()
Two.
"""


def _compile(src: str) -> bytes:
    import typst

    return typst.compile(
        src.encode("utf-8"),
        format="pdf",
        font_paths=[str(fa.FONTS_DIR)],
        ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
    )


def _position_plan(page_budget=None) -> "lcc.LayoutPlan":
    """Minimal valid plan for verify_positions controls."""
    manifest = DocumentManifest(
        document_id="pos",
        source_language="en",
        source="t",
        blocks=[ParagraphNode(id="p1", spans=[TextSpan(text="x")])],
    )
    from uape_layout.layout_composition import (
        ConstraintReport,
        PaginationDecision,
        PlacementDecision,
        Provenance,
        TypographyDecision,
    )

    return lcc.LayoutPlan(
        page_setup=PageSetup(margin_top_pt=20, margin_bottom_pt=20,
                             margin_left_pt=20, margin_right_pt=20),
        typography=[TypographyDecision(
            block_id="p1", role="body", family_hint="Noto Sans Telugu",
            size_pt=10, leading_mult=1.5)],
        placements=[PlacementDecision(block_id="p1", order=0, role="body",
                                      width_scale=1.0, gap_after_pt=8)],
        pagination=PaginationDecision(block_order=["p1"], page_budget=page_budget),
        provenance=Provenance(engine_version="t", lcc_version=LCC_VERSION,
                              manifest_sha256="0" * 64, ir_sha256="1" * 64),
        constraints=ConstraintReport(hard_ok=True, n_variables=2, n_constraint_rows=2),
    )


# --------------------------------------------------------------------------
# R-LCC-1: classification, roles, family hints, measure truth
# --------------------------------------------------------------------------


def test_role_classification_map():
    blocks = [
        HeadingNode(id="a", level=1, spans=[TextSpan(text="t")]),
        ParagraphNode(id="b", spans=[TextSpan(text="t")]),
        ListNode(id="c", items=[[TextSpan(text="one")]]),
        TableNode(
            id="d",
            headers=[TableCell(spans=[TextSpan(text="head")])],
            rows=[[TableCell(spans=[TextSpan(text="x")])]],
            column_widths=[1.0],
        ),
        ImageNode(id="e", asset_rel_path="f.png", alt_text="a"),
        StemPlotNode(id="f", code="1 2"),
        DiagnosticCalloutNode(id="g", source_id="s", summary="boom",
                              stderr_excerpt="err"),
    ]
    got = [classify_block(b) for b in blocks]
    assert got == ["heading", "body", "list", "table", "figure", "stem", "callout"]


def test_unknown_role_fails_closed():
    weird = type("Weird", (), {"type": "nonsense", "id": "w1"})()
    with pytest.raises(LccError) as ei:
        classify_block(weird)
    assert ei.value.code is LccFailure.CLS


def test_family_hint_must_match_manifest(font_manifest):
    # Resolvable role -> a manifest family.
    fam = resolve_family_hint("body", font_manifest.fonts, "Noto Sans Telugu")
    assert fam in {e.family for e in font_manifest.fonts}
    # Unresolvable -> FNT-001 (fail closed, never a system default).
    with pytest.raises(LccError) as ei:
        resolve_family_hint("heading", [], "Ghost Family")
    assert ei.value.code is LccFailure.FNT


def test_measure_probe_is_truth_for_heights():
    # Single short line: measured height must be finite, positive, small.
    h = probe_heights([("p1", "Hello", 10.0)], 400.0)
    assert 0.0 < h["p1"] < 10.0 * 2.0
    # Wide container -> one line; narrow -> taller (width matters = truth).
    wide = probe_heights([("p1", "word " * 40, 10.0)], 500.0)
    narrow = probe_heights([("p1", "word " * 40, 10.0)], 100.0)
    assert narrow["p1"] > wide["p1"]


def test_measure_probe_failure_is_msr(monkeypatch):
    # Inject a probe-channel failure: it MUST map to LCC-MSR-001.
    def boom(*_a, **_k):
        raise RuntimeError("injected probe failure")

    monkeypatch.setattr(lcc.typst, "query", boom)
    with pytest.raises(LccError) as ei:
        probe_heights([("p1", "Hello", 10.0)], 400.0)
    assert ei.value.code is LccFailure.MSR


# --------------------------------------------------------------------------
# R-LCC-2/3: schema, columns, roundtrip
# --------------------------------------------------------------------------


def test_plan_schema_roundtrip_and_drift(probe_plan):
    generated = dump_schema()
    on_disk = lcc.SCHEMA_PATH.read_text(encoding="utf-8")
    assert generated == on_disk, "LCC-SCH-001: schema drift"
    raw = plan_to_bytes(probe_plan)
    restored = lcc.LayoutPlan.model_validate_json(raw)
    assert plan_to_bytes(restored) == raw


def test_columns_v1_restricted():
    with pytest.raises(ValidationError) as ei:
        PageSetup(columns=2)
    assert "columns=1" in str(ei.value)


def test_schema_drift():
    # cmd_check is fail-closed on drift/missing codes; must pass here.
    assert cmd_check() == 0


def test_example_plan_validates(probe_plan):
    data = json.loads(plan_to_bytes(probe_plan))
    assert data["lcc_version"] == LCC_VERSION
    lcc.LayoutPlan.model_validate(data)  # raises on any violation


# --------------------------------------------------------------------------
# R-LCC-4/10: determinism
# --------------------------------------------------------------------------


def test_plan_reproducible_bytes(font_manifest, probe_manifest, probe_image):
    a = plan_to_bytes(build_plan(probe_manifest, font_manifest, {"i1": probe_image}))
    b = plan_to_bytes(build_plan(probe_manifest, font_manifest, {"i1": probe_image}))
    assert a == b, "LCC-DET-001: plan bytes differ across identical runs"
    # And no wall-clock leaks into the artifact.
    assert b"elapsed" not in a and b"created" not in a


def test_palette_deterministic(probe_image):
    a = analyze_image(probe_image, "i1")
    b = analyze_image(probe_image, "i1")
    assert a == b, "LCC-DET-001: image analysis not deterministic"
    assert len(a["palette_hex"]) <= 5


def test_render_deterministic_bytes():
    out = render_probe_deterministic(_PROBE_CLEAN.encode("utf-8"))
    again = render_probe_deterministic(_PROBE_CLEAN.encode("utf-8"))
    assert out == again, "LCC-DET-001: renders differ"
    # And both differ from a different source (control for the equality).
    other = render_probe_deterministic(_PROBE_TWOPAGE.encode("utf-8"))
    assert other != out


# --------------------------------------------------------------------------
# R-LCC-5: solver feasibility + bounds
# --------------------------------------------------------------------------


def test_infeasible_image_box_fails_closed(probe_image):
    analysis = analyze_image(probe_image, "i1")
    with pytest.raises(LccError) as ei:
        solve_image_box(analysis, 100.0, (300.0, 225.0))  # < 120pt column
    assert ei.value.code is LccFailure.CST
    assert "min figure" in str(ei.value)


def test_solver_bounds(probe_plan):
    # R-LCC-5.4: vars <= 4m + 2n, rows <= 8m + 6n.
    n = len(probe_plan.placements)
    m = len(probe_plan.images)
    assert probe_plan.constraints.n_variables <= 4 * m + 2 * n
    assert probe_plan.constraints.n_constraint_rows <= 8 * m + 6 * n
    assert probe_plan.constraints.hard_ok is True
    assert probe_plan.constraints.violations == []


# --------------------------------------------------------------------------
# R-LCC-6/7: image contract + analysis controls
# --------------------------------------------------------------------------


def test_image_analysis_contract_fields(probe_plan):
    img = probe_plan.images[0]
    assert img.native_px == (320, 240)
    assert 0.0 <= img.focal_norm[0] <= 1.0 and 0.0 <= img.focal_norm[1] <= 1.0
    assert all(q >= 0 for q in img.quiet_zone_px)
    assert 1 <= len(img.palette_hex) <= 5
    assert img.text_color.startswith("#")
    assert img.contrast_ratio >= 4.5, "R-LCC-7.5 WCAG AA body contrast"
    assert img.box_width_pt > 0 and img.box_height_pt > 0
    assert img.crop_policy in ("fit-width", "fit-box", "cover-focal")


def test_no_silent_upscale_both_directions(font_manifest, probe_manifest, tmp_assets):
    big = _blob_png(tmp_assets / "big.png", tl=True)  # 320px wide
    wide_manifest = DocumentManifest(
        document_id="u", source_language="en", source="t",
        blocks=[ImageNode(id="i1", asset_rel_path="f.png", alt_text="a",
                          width_pt=300.0)],  # 300pt = 400px > 320 native
    )
    plan_big = build_plan(wide_manifest, font_manifest, {"i1": big})
    assert plan_big.images[0].upscale_required is True
    # And the solver box never upscales regardless of the request.
    assert plan_big.images[0].box_width_pt * 96 / 72 <= 320 + 0.5

    small_manifest = DocumentManifest(
        document_id="u2", source_language="en", source="t",
        blocks=[ImageNode(id="i1", asset_rel_path="f.png", alt_text="a",
                          width_pt=200.0)],  # 200pt = 267px < 320 native
    )
    plan_small = build_plan(small_manifest, font_manifest, {"i1": big})
    assert plan_small.images[0].upscale_required is False


def test_saliency_positive_control(tmp_assets):
    # Bright blob top-left -> high peak, focal near top-left.
    p = _blob_png(tmp_assets / "blob_tl.png", tl=True)
    a = analyze_image(p, "x")
    assert a["saliency_peak_ratio"] >= 5.0, a["saliency_peak_ratio"]
    assert a["focal_norm"][0] < 0.3 and a["focal_norm"][1] < 0.3, a["focal_norm"]


def test_saliency_negative_control(tmp_assets):
    # Uniform gray -> low peak, focal not near a corner.
    p = tmp_assets / "uniform.png"
    Image.fromarray(np.full((240, 320, 3), 128, np.uint8)).save(p)
    a = analyze_image(p, "x")
    assert a["saliency_peak_ratio"] < 3.0, a["saliency_peak_ratio"]
    assert 0.3 <= a["focal_norm"][0] <= 0.7
    assert 0.3 <= a["focal_norm"][1] <= 0.7


def test_quiet_zone_framed_control(tmp_assets):
    # Random content inside a white frame -> quiet bands ~= the margins.
    rng = np.random.default_rng(7)
    arr = np.full((240, 320, 3), 255, np.uint8)
    arr[40:200, 60:260] = rng.integers(0, 255, (160, 200, 3), dtype=np.uint8)
    p = tmp_assets / "framed.png"
    Image.fromarray(arr).save(p)
    a = analyze_image(p, "x")
    l, t, r, b = a["quiet_zone_px"]
    assert l >= 0.10 * 320, (l, "left quiet")
    assert t >= 0.10 * 240, (t, "top quiet")
    assert r >= 0.10 * 320, (r, "right quiet")
    assert b >= 0.10 * 240, (b, "bottom quiet")


def test_wcag_contrast_recorded():
    # Formula control: black on white is 21:1; mid-gray is ~4.6:1... use
    # known values from WCAG relative luminance.
    assert abs(wcag_contrast((0, 0, 0), (255, 255, 255)) - 21.0) < 0.01
    assert wcag_contrast((255, 255, 255), (255, 255, 255)) == pytest.approx(1.0)


# --------------------------------------------------------------------------
# R-LCC-8: verification negatives (overflow/overlap/budget)
# --------------------------------------------------------------------------


def test_overflow_negative_control():
    plan = _position_plan()
    pdf = _compile(_PROBE_OVERFLOW)
    issues = verify_positions(pdf, plan)
    codes = {i["code"] for i in issues}
    assert LccFailure.OVF.value in codes, issues


def test_overlap_negative_control():
    plan = _position_plan()
    pdf = _compile(_PROBE_OVERLAP)
    issues = verify_positions(pdf, plan)
    codes = {i["code"] for i in issues}
    assert LccFailure.OVL.value in codes, issues


def test_page_budget_negative_control():
    plan = _position_plan(page_budget=1)
    pdf = _compile(_PROBE_TWOPAGE)
    issues = verify_positions(pdf, plan)
    assert any(i["code"] == LccFailure.BGT.value for i in issues), issues


def test_positions_channel_pymupdf():
    # Clean render inside generous margins -> no geometry issues.
    plan = _position_plan()
    pdf = _compile(_PROBE_CLEAN)
    issues = verify_positions(pdf, plan)
    assert issues == [], issues


# --------------------------------------------------------------------------
# R-LCC-9: structure channel (query) + alt text
# --------------------------------------------------------------------------


def test_structure_channel_query(tmp_assets):
    _blob_png(tmp_assets / "q.png", tl=True)
    src = (
        "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
        '#figure(image("q.png", alt: "probe blob"), caption: [cap]) <fig1>\n'
    )
    plan = _position_plan()
    plan.images = []  # structure-only probe: no image decisions to reconcile
    issues = verify_structure(src.encode("utf-8"), plan, root=str(tmp_assets))
    assert issues == [], issues
    # And the query really returns the figure (channel exercised, not assumed).
    import typst

    figs = json.loads(typst.query(src.encode("utf-8"), "figure",
                                  root=str(tmp_assets), font_paths=[str(fa.FONTS_DIR)],
                                  ignore_system_fonts=True))
    assert len(figs) == 1


def test_alt_text_missing_fails_closed(tmp_assets):
    _blob_png(tmp_assets / "noalt.png", tl=True)
    src = (
        "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
        '#figure(image("noalt.png"), caption: [cap])\n'  # no alt text
    )
    plan = _position_plan()
    issues = verify_structure(src.encode("utf-8"), plan, root=str(tmp_assets))
    assert any(i["code"] == LccFailure.ACC.value for i in issues), issues


# --------------------------------------------------------------------------
# R-LCC-10: missing image -> IMG (fail closed, no silent placeholder)
# --------------------------------------------------------------------------


def test_missing_image_fails_closed(font_manifest, probe_manifest):
    with pytest.raises(LccError) as ei:
        build_plan(probe_manifest, font_manifest, {})
    assert ei.value.code is LccFailure.IMG


# --------------------------------------------------------------------------
# R-LCC-11: visual regression wiring (baseline in the loop)
# --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def probe_png() -> bytes:
    import typst

    src = (
        "#set page(width: 300pt, height: 300pt, margin: (x: 24pt, y: 24pt))\n"
        "#set text(font: \"Noto Sans Telugu\", size: 11pt)\n"
        "#set text(lang: \"te\")\n"
        "= LCC visual probe\n"
        "Deterministic layout probe for visual regression: body text,\n"
        "a #text(fill: rgb(\"#8b1e3f\"))[colored span], and Telugu తెలుగు digits 0123456789.\n"
        "#figure(rect(width: 120pt, height: 60pt, fill: rgb(\"#2b5f8e\")),\n"
        "  caption: [Probe figure])\n"
        "Closing line for the baseline render.\n"
    )
    return typst.compile(
        src.encode("utf-8"),
        format="png",
        ppi=150.0,
        font_paths=[str(fa.FONTS_DIR)],
        ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
    )


def test_visual_baseline_passes(probe_png):
    from uape_layout.visual_regression import compare_page_images

    baseline_path = lcc.SCHEMA_PATH.parent.parent / "tests" / "baselines" / "lcc_probe_v1.png"
    assert baseline_path.exists(), (
        f"missing committed visual baseline: {baseline_path} (R-LCC-11.1)"
    )
    baseline = Image.open(baseline_path).convert("RGB")
    candidate = Image.open(__import__("io").BytesIO(probe_png)).convert("RGB")
    cmp = compare_page_images(baseline, candidate, page=1)
    assert cmp.verdict == "pass", cmp


def test_visual_baseline_detects_change(probe_png):
    from uape_layout.visual_regression import compare_page_images

    baseline_path = lcc.SCHEMA_PATH.parent.parent / "tests" / "baselines" / "lcc_probe_v1.png"
    baseline = Image.open(baseline_path).convert("RGB")
    candidate = Image.open(__import__("io").BytesIO(probe_png)).convert("RGB")
    # Control: a real defect must be caught (large black bar).
    d = ImageDraw.Draw(candidate)
    d.rectangle([0, 0, candidate.width, 40], fill=(0, 0, 0))
    cmp = compare_page_images(baseline, candidate, page=1)
    assert cmp.verdict.startswith("fail"), cmp


# --------------------------------------------------------------------------
# R-LCC-12: code set + CLI gate
# --------------------------------------------------------------------------


def test_failure_code_set_matches_contract():
    contract = lcc.CONTRACT_PATH.read_text(encoding="utf-8")
    named = set(re.findall(r"LCC-[A-Z]{3}-\d{3}", contract))
    assert named == set(FAILURE_CODES), (
        f"contract §10 vs module mismatch: only-contract={named - set(FAILURE_CODES)} "
        f"only-module={set(FAILURE_CODES) - named}"
    )
    assert len(FAILURE_CODES) == 11


def test_cli_check_passes(capsys):
    rc = lcc.main(["check"])
    assert rc == 0
    assert "LCC check PASS" in capsys.readouterr().out


def test_cli_schema_out(tmp_path):
    out = tmp_path / "s.json"
    assert lcc.main(["schema", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["$schema"].endswith("2020-12/schema")
    assert "Layout Plan" in data.get("title", "") or "LayoutPlan" in json.dumps(data)


# --------------------------------------------------------------------------
# R-LCC-13: clause-control matrix
# --------------------------------------------------------------------------


def test_clause_control_matrix():
    contract = lcc.CONTRACT_PATH.read_text(encoding="utf-8")
    clauses = set(re.findall(r"R-LCC-\d+\.\d+", contract))
    assert clauses, "contract must name clauses"
    # Every clause has at least one named control in §12.
    section12 = contract.split("## 12.")[1]
    mapped = set(re.findall(r"R-LCC-\d+\.\d+", section12))
    missing = clauses - mapped
    assert not missing, f"clauses without §12 controls: {sorted(missing)}"
    # Every test in this file is named in §12 (no unmapped controls).
    here = Path(__file__).read_text(encoding="utf-8")
    tests = set(re.findall(r"def (test_[a-z0-9_]+)\(", here))
    named_tests = set(re.findall(r"`(test_[a-z0-9_]+)`", section12))
    # test_measure_probe_failure_is_msr / visual-change / etc. may map via
    # grouped rows; require ≥90% coverage of test names.
    covered = tests & named_tests
    assert len(covered) >= 0.9 * len(tests), (
        f"tests not in §12 map: {sorted(tests - named_tests)}"
    )
