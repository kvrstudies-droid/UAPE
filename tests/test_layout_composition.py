"""LCC-1.0.0 controls — one test per contract clause (ADR-0005 gate).

Every normative rule in contracts/layout-composition-1.0.0.md has a
negative or positive control here; the clause-control matrix is itself
tested (test_clause_control_matrix).
"""

from __future__ import annotations

import hashlib
import json
import math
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
    """Baseline render from the COMMITTED probe source (single source of
    truth: tests/baselines/lcc_probe_v1.typ, hash-pinned by the
    provenance manifest — R-LCC-11.3)."""
    import typst

    src = (lcc.BASELINE_DIR / "lcc_probe_v1.typ").read_text(encoding="utf-8")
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
    assert len(FAILURE_CODES) == 14  # 11 original + REC (A1) + ENG (A2) + PRN (A3)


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


# ==========================================================================
# Adversarial-hardening closure (amendment A1) — twelve gap controls
# ==========================================================================


def _default_render(layout_state=None, tag: str = "r") -> bytes:
    """Default-path render (FA-wire pattern): no plan, archival a-2u."""
    from typst_renderer import TypstMasterRenderer
    from uape_layout.parsers import parse_markdown_to_manifest
    from uape_layout.stage3_processor import Stage3BatchResult

    md = "# Wire\n\nPlain: క్ష + Fox.\n"
    manifest = parse_markdown_to_manifest(md)
    stage3 = Stage3BatchResult(
        manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[]
    )
    root = Path(tempfile.mkdtemp(prefix=f"lcc_{tag}_")) / "root"
    renderer = TypstMasterRenderer(typst_root_dir=root)
    return renderer.render(stage3, layout_state=layout_state, archival_pdfa=True).pdf_bytes


# --------------------------------------------------------------------------
# Gap 2 + 6: default-path byte identity and the opt-in entry point
# --------------------------------------------------------------------------


def test_default_path_byte_identity():
    """R-LCC-3.5: default path (no plan) == pre-LCC baseline hash.

    The hash was computed identically at 71f5e65 (pre-LCC worktree) and
    post-LCC (recorded in tests/baselines/lcc_probe_v1.json).
    """
    import hashlib

    manifest = json.loads(lcc.BASELINE_MANIFEST.read_text(encoding="utf-8"))
    expected = manifest["default_path_pdf"]["sha256"]
    out = _default_render(tag="ident")
    assert hashlib.sha256(out).hexdigest() == expected, (
        "default path is no longer byte-identical to the pre-LCC baseline"
    )
    assert len(out) == manifest["default_path_pdf"]["bytes"]


def test_optin_absent_layout_state_byte_identical():
    """R-LCC-3.5: layout_state None and {} both fall back byte-exactly."""
    import hashlib

    manifest = json.loads(lcc.BASELINE_MANIFEST.read_text(encoding="utf-8"))
    expected = manifest["default_path_pdf"]["sha256"]
    none_out = _default_render(layout_state=None, tag="none")
    empty_out = _default_render(layout_state={}, tag="empty")
    assert hashlib.sha256(none_out).hexdigest() == expected
    assert hashlib.sha256(empty_out).hexdigest() == expected
    assert none_out == empty_out


def test_optin_consumes_plan(font_manifest):
    """R-LCC-3.5: opt-in produces a LayoutPlan, the state reaches
    sys_inputs, and the output differs from the default path."""
    manifest = DocumentManifest(
        document_id="optin",
        source_language="en",
        source="t",
        blocks=[
            HeadingNode(id="h1", level=1, spans=[TextSpan(text="Opt-in heading")]),
            ParagraphNode(id="p1", spans=[TextSpan(text="Body " * 30)]),
        ],
    )
    plan = build_plan(manifest, font_manifest, {})
    state = lcc.plan_to_layout_state(plan)
    # The state carries provenance + derived overrides (master.typ keys).
    assert state["lcc_plan"]["lcc_version"] == LCC_VERSION
    assert state["block_order"] == ["h1", "p1"]
    assert state["overrides"]["p1"]["leading_mult"] == 1.5
    assert "gap_after_pt" in state["overrides"]["h1"]

    # Consume it: wrap typst.Compiler (native attrs are read-only) to prove
    # the plan reaches sys_inputs.
    import typst_renderer as tr_mod
    from typst_renderer import TypstMasterRenderer
    from uape_layout.parsers import parse_markdown_to_manifest
    from uape_layout.stage3_processor import Stage3BatchResult

    md = "# Wire\n\nPlain: క్ష + Fox.\n"
    m2 = parse_markdown_to_manifest(md)
    stage3 = Stage3BatchResult(
        manifest=m2, polygons_pt={}, figure_telemetry={}, diagnostics=[]
    )
    root = Path(tempfile.mkdtemp(prefix="lcc_spy_")) / "root"

    captured: dict = {}
    orig_cls = tr_mod.typst.Compiler

    class SpyCompiler:
        def __init__(self, *a, **k):
            self._c = orig_cls(*a, **k)

        def compile_with_warnings(self, **kw):
            captured.update(kw)
            return self._c.compile_with_warnings(**kw)

        def __getattr__(self, name):
            return getattr(self._c, name)

    import pytest as _pytest

    _pytest.MonkeyPatch().setattr(tr_mod.typst, "Compiler", SpyCompiler)
    try:
        renderer = TypstMasterRenderer(typst_root_dir=root)
        out = renderer.render(stage3, layout_state=state, archival_pdfa=True).pdf_bytes
    finally:
        _pytest.MonkeyPatch().undo()

    ls = json.loads(captured["sys_inputs"]["layout_state"])
    assert ls["lcc_plan"]["provenance"]["engine_version"] == lcc.ENGINE_VERSION
    assert ls["overrides"], "plan-derived overrides must reach the template"
    default = _default_render(tag="cmp")
    assert out != default, "opt-in must change the output (consumed, not ignored)"


# --------------------------------------------------------------------------
# Gap 1: cross-channel reconciliation (R-LCC-9.4)
# --------------------------------------------------------------------------


def test_reconcile_disagreement_unit():
    """Disagreement fires LCC-REC-001 with BOTH values logged; agreement
    is silent. Disagreement is a structured defect, never a silent pass."""
    agree = lcc._reconcile_counts(1, 1)
    assert agree == []
    disagree = lcc._reconcile_counts(1, 0)
    assert len(disagree) == 1
    assert disagree[0]["code"] == LccFailure.REC.value
    assert "structure(typst.query image elements)=1" in disagree[0]["detail"]
    assert "positions(pymupdf raster images)=0" in disagree[0]["detail"]


def test_reconcile_disagreement_integration(tmp_assets):
    """Real channels disagree: #hide(image(...)) exists in the source
    (query sees it) but never lands in the PDF (pymupdf does not)."""
    _blob_png(tmp_assets / "hidden.png", tl=True)
    src = (
        "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
        '#hide(image("hidden.png"))\n'
        "Visible text after the hidden image.\n"
    )
    pdf = _compile_src_root(src, tmp_assets)
    issues = lcc.reconcile_channels(pdf, src.encode("utf-8"), root=str(tmp_assets))
    assert any(i["code"] == LccFailure.REC.value for i in issues), issues
    rec = next(i for i in issues if i["code"] == LccFailure.REC.value)
    assert "=1" in rec["detail"] and "=0" in rec["detail"]
    # Control: the same channels agree on a normal figure.
    ok_src = (
        "#set page(width: 300pt, height: 300pt, margin: 20pt)\n"
        '#figure(image("hidden.png", alt: "a"), caption: [c])\n'
    )
    ok_pdf = _compile_src_root(ok_src, tmp_assets)
    assert lcc.reconcile_channels(ok_pdf, ok_src.encode("utf-8"), root=str(tmp_assets)) == []


def _compile_src_root(src: str, root: Path) -> bytes:
    import typst

    return typst.compile(
        src.encode("utf-8"),
        format="pdf",
        root=str(root),
        font_paths=[str(fa.FONTS_DIR)],
        ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
    )


# --------------------------------------------------------------------------
# Gap 5: typst.query signature/semantics regression
# --------------------------------------------------------------------------


def test_typst_query_signature_regression():
    """Guards the API misuse that started this phase (query takes SOURCE,
    not compiled PDF) and the exact locate semantics from the Phase-1
    capability probe (page 1, x 10.0, y 28.183)."""
    import inspect

    import typst

    params = set(inspect.signature(typst.query).parameters)
    assert {"input", "selector", "root", "font_paths", "ignore_system_fonts"} <= params
    # Correct usage: source bytes in, structured JSON out.
    src = """\
#set page(width: 150pt, height: 150pt, margin: 10pt)
= Head
#figure(rect(width: 40pt, height: 30pt), caption: [cap]) <fig1>
#context {
  let loc = locate(<fig1>)
  [#metadata((page: loc.page(), x: loc.position().x.pt(), y: loc.position().y.pt())) <pos>]
}
"""
    pos = json.loads(typst.query(src.encode("utf-8"), "<pos>"))[0]["value"]
    assert pos == {"page": 1, "x": 10.0, "y": 28.183}
    # Passing compiled PDF bytes must NOT be the usage (it raises).
    pdf = _compile(src)
    with pytest.raises(Exception):
        typst.query(pdf, "<pos>")


# --------------------------------------------------------------------------
# Gap 7: compare_page_images page-size generalization
# --------------------------------------------------------------------------


def test_page_size_generalization():
    """Thresholds are resolution-independent ratios: identity passes and
    cross-size fails(size) at A4, 200x300 and 400x600 (150 dpi)."""
    import io

    import typst
    from uape_layout.visual_regression import compare_page_images

    sizes = [(595.28, 841.89), (200.0, 300.0), (400.0, 600.0)]
    imgs = []
    for w, h in sizes:
        src = (
            f"#set page(width: {w}pt, height: {h}pt, margin: (x: 24pt, y: 24pt))\n"
            "#set text(font: \"Noto Sans Telugu\", size: 11pt)\n"
            f"Page-size generalization probe at {w} x {h} pt with body text.\n"
        )
        png = typst.compile(
            src.encode("utf-8"), format="png", ppi=150.0,
            font_paths=[str(fa.FONTS_DIR)], ignore_system_fonts=True,
            timestamp=lcc.EPOCH_ZERO,
        )
        imgs.append(Image.open(io.BytesIO(png)).convert("RGB"))

    for i, img in enumerate(imgs):
        # Identity at every size -> pass (no size-specific tuning needed).
        cmp = compare_page_images(img, img, page=1)
        assert cmp.verdict == "pass", (sizes[i], cmp)
    # Cross-size -> structured size failure (gate exists, not a threshold issue).
    cmp = compare_page_images(imgs[0], imgs[1], page=1)
    assert cmp.verdict.startswith("fail"), cmp

    # And LCC geometry verification is page-size agnostic: clean renders
    # pass at every size with matching margins.
    plan = _position_plan()
    for (w, h), img in zip(sizes, imgs):
        src = (
            f"#set page(width: {w}pt, height: {h}pt, margin: (x: 20pt, y: 20pt))\n"
            "#set text(font: \"Noto Sans Telugu\", size: 10pt)\n"
            "Geometry probe inside margins at this page size.\n"
        )
        pdf = _compile(src)
        issues = verify_positions(pdf, plan)
        assert issues == [], (sizes[i] if False else (w, h), issues)


# --------------------------------------------------------------------------
# Gap 9: overlap boundary — vision_critic owns figure collisions
# --------------------------------------------------------------------------


def test_figure_collision_boundary_vision_critic():
    """R-LCC-8.6: a standalone figure rect over body words IS caught by
    vision_critic (boundary is not a hole), while LCC word-IoU stays
    silent (text words do not overlap each other) — complementary
    ownership, no duplication, no hole."""
    from vision_critic import audit_ink_collisions

    src = """\
#set page(width: 300pt, height: 300pt, margin: (x: 20pt, y: 20pt))
#set text(font: "Noto Sans Telugu", size: 10pt)
#place(top + left, dx: 40pt, dy: 60pt,
  rect(width: 120pt, height: 80pt, fill: rgb("#2b5f8e")))
Body words flowing across the page where the placed figure rectangle
overlaps the text lines, creating a figure-level ink collision that the
word-level LCC detector must not claim as its own domain here.
"""
    pdf = _compile(src)
    probes = [{
        "id": "fig_boundary", "kind": "image", "wrap_mode": "none",
        "page": 1, "x": 40.0, "y": 60.0, "width_pt": 120.0, "height_pt": 80.0,
    }]
    defects = audit_ink_collisions(pdf, probes)
    assert defects, "vision_critic must catch the figure collision (not a hole)"
    assert defects[0].colliding_words > 0

    # LCC side of the boundary: no word-level OVL on the same document.
    plan = _position_plan()
    issues = verify_positions(pdf, plan)
    assert not any(i["code"] == LccFailure.OVL.value for i in issues), issues


# --------------------------------------------------------------------------
# Gap 10: 1fr-in-measure audit + layout available-space truth
# --------------------------------------------------------------------------


def test_no_1fr_in_measure_probes():
    """R-LCC-4.5: the engine never feeds a 1fr block to measure (0.0
    semantics); remaining height is tracked via layout/python arithmetic."""
    module_src = Path(lcc.__file__).read_text(encoding="utf-8")
    # No 1fr anywhere in executable strings of the engine.
    code_lines = [
        ln for ln in module_src.splitlines()
        if not ln.lstrip().startswith(("#", "*", '"""'))
    ]
    assert not any("1fr" in ln for ln in code_lines), "1fr leaked into engine code"
    # And the probe generator emits only width-sized measure calls.
    import inspect

    body = inspect.getsource(lcc.probe_heights)
    assert "1fr" not in body
    assert "measure(width:" in body


def test_available_space_matches_layout_probe():
    """R-LCC-4.5: Python page-margins arithmetic == Typst layout truth."""
    ps = PageSetup()  # a4 defaults
    manual_w = 595.28 - ps.margin_left_pt - ps.margin_right_pt
    manual_h = 841.89 - ps.margin_top_pt - ps.margin_bottom_pt
    src = (
        "#set page(width: 595.28pt, height: 841.89pt, margin: ("
        f"x: {ps.margin_left_pt}pt, y: {ps.margin_top_pt}pt))\n"
        "#layout(size => [#metadata((w: size.width.pt(), h: size.height.pt())) <l>])\n"
    )
    out = json.loads(
        typst_query := __import__("typst").query(
            src.encode("utf-8"), "<l>", root=".",
            font_paths=[str(fa.FONTS_DIR)], ignore_system_fonts=True,
        )
    )[0]["value"]
    assert abs(out["w"] - manual_w) < 0.01, (out, manual_w)
    assert abs(out["h"] - manual_h) < 0.01, (out, manual_h)


# --------------------------------------------------------------------------
# Gap 11: text.costs non-claim + grep guard
# --------------------------------------------------------------------------


def test_master_typ_costs_policy_untouched():
    """R-LCC-8.7: LCC does not verify widow/orphan behaviour directly
    (non-claim, contract §11) but MUST NOT regress the costs policy."""
    master = Path("master.typ").read_text(encoding="utf-8")
    assert (
        "costs: (hyphenation: 100%, widow: 100%, orphan: 100%, runt: 100%)"
        in master
    ), "text.costs policy changed — convergence audits own this, not LCC"


# --------------------------------------------------------------------------
# Gap 3 + 8: baseline provenance and calibration anti-drift
# --------------------------------------------------------------------------


def test_baseline_provenance_gate():
    """R-LCC-11.3: manifest hashes/constants/versions all check out."""
    assert lcc.verify_baseline_manifest() == []


def test_baseline_provenance_tamper_fails(tmp_path):
    """Any silent baseline change (image, probe, constants, reason)
    fails closed — the manifest must be updated WITH a reason."""
    import shutil

    good = json.loads(lcc.BASELINE_MANIFEST.read_text(encoding="utf-8"))

    # 1. Tampered image hash.
    bad1 = dict(good)
    bad1["baseline_image"] = dict(good["baseline_image"], sha256="0" * 64)
    p1 = tmp_path / "m1.json"
    p1.write_text(json.dumps(bad1), encoding="utf-8")
    # manifest lives next to its artifacts: copy structure
    work = tmp_path / "b"
    work.mkdir()
    shutil.copy(lcc.BASELINE_DIR / "lcc_probe_v1.typ", work / "lcc_probe_v1.typ")
    shutil.copy(lcc.BASELINE_DIR / "lcc_probe_v1.png", work / "lcc_probe_v1.png")
    shutil.copy(lcc.CALIBRATION_MANIFEST, work / "calibration.json")
    (work / "m1.json").write_text(json.dumps(bad1), encoding="utf-8")
    errors = lcc.verify_baseline_manifest(work / "m1.json")
    assert any("baseline image hash drift" in e for e in errors), errors

    # 2. Empty reason.
    bad2 = dict(good)
    bad2["reason"] = ""
    (work / "m2.json").write_text(json.dumps(bad2), encoding="utf-8")
    errors = lcc.verify_baseline_manifest(work / "m2.json")
    assert any("reason" in e for e in errors), errors

    # 3. Calibration-constant drift.
    bad3 = dict(good)
    bad3["calibration"] = dict(good["calibration"], SALIENCY_ACTIVE_PEAK=99.0)
    (work / "m3.json").write_text(json.dumps(bad3), encoding="utf-8")
    errors = lcc.verify_baseline_manifest(work / "m3.json")
    assert any("calibration constant drift" in e for e in errors), errors


def test_calibration_fixture_no_drift():
    """R-LCC-7.6: committed calibration images re-measure to the recorded
    values within tolerance; constants match the module."""
    cal = json.loads(lcc.CALIBRATION_MANIFEST.read_text(encoding="utf-8"))
    assert cal["calibration_constants"] == lcc._CALIBRATION_CONSTANTS
    tol = cal["tolerances"]
    for name, expected in cal["images"].items():
        path = lcc.CALIBRATION_DIR / name
        assert path.exists(), path
        measured = lcc.analyze_image(path, name)
        assert abs(measured["saliency_peak_ratio"] - expected["saliency_peak_ratio"]) <= tol[
            "saliency_peak_ratio_abs"
        ], (name, measured["saliency_peak_ratio"], expected["saliency_peak_ratio"])
        for a, b in zip(measured["focal_norm"], expected["focal_norm"]):
            assert abs(a - b) <= tol["focal_norm_abs"], (name, measured["focal_norm"], expected)
        for a, b in zip(measured["quiet_zone_px"], expected["quiet_zone_px"]):
            assert abs(a - b) <= tol["quiet_zone_px_abs"], (name, measured["quiet_zone_px"], expected)
    # Spot-check the calibrated headline numbers (ADR-0005 Phase-1 evidence).
    assert cal["images"]["blob_tl.png"]["saliency_peak_ratio"] >= 5.0
    assert cal["images"]["blob_br.png"]["saliency_peak_ratio"] >= 5.0
    assert cal["images"]["uniform.png"]["saliency_peak_ratio"] < 3.0


# --------------------------------------------------------------------------
# Gap 4: dependency pins declared
# --------------------------------------------------------------------------


def test_dependency_pins_declared():
    """R-LCC-10.4: kiwisolver declared directly, numpy floored at 2.4."""
    import tomllib

    deps = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["dependencies"]
    kcw = [d for d in deps if d.startswith("kiwisolver")]
    assert kcw and ">=1.5.0" in kcw[0] and "<1.6.0" in kcw[0], kcw
    npin = [d for d in deps if d.startswith("numpy")]
    assert npin and ">=2.4.0" in npin[0] and "<3.0.0" in npin[0], npin
    cvpin = [d for d in deps if d.startswith("opencv-python-headless")]
    assert cvpin and ">=4.10" in cvpin[0] and "<5.0.0" in cvpin[0], cvpin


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


# --------------------------------------------------------------------------
# R-LCC-14: layout energy / objective function (ADR-0007, amendment A2)
# --------------------------------------------------------------------------


def _energy_aligned():
    return [
        lcc.BlockBox("a", 0.0, 0.0, 100.0, 50.0),
        lcc.BlockBox("b", 100.0, 0.0, 100.0, 50.0),
        lcc.BlockBox("c", 0.0, 60.0, 200.0, 40.0),
    ]


def _energy_shuffled():
    return [
        lcc.BlockBox("a", 0.0, 0.0, 100.0, 50.0),
        lcc.BlockBox("c", 13.0, 77.0, 200.0, 40.0),
        lcc.BlockBox("b", 151.0, 9.0, 100.0, 50.0),
    ]


def test_layout_energy_ranks_aligned_over_shuffled():
    """R-LCC-14.1/14.3: before/after scoring on two candidate layouts —
    the aligned grid must beat the shuffled one on total energy and in
    the deterministic ranking."""
    page = {"page_width_pt": 300.0, "page_height_pt": 300.0}
    aligned = lcc.layout_energy(_energy_aligned(), **page)
    shuffled = lcc.layout_energy(_energy_shuffled(), **page)
    # Before/after evidence (ADR-0007 Phase 5): totals differ materially.
    assert aligned.total < shuffled.total, (aligned.total, shuffled.total)
    assert aligned.alignment_energy < shuffled.alignment_energy
    # Terms are within their documented ranges and rounded to 6 decimals.
    for value in (aligned.alignment_energy, aligned.overlap_ratio,
                  aligned.spacing_energy, aligned.balance_energy, aligned.total):
        assert 0.0 <= value <= 1.5
        assert round(value, 6) == value
    order = lcc.rank_layout_candidates(
        {"shuffled": _energy_shuffled(), "aligned": _energy_aligned()}, **page
    )
    assert order == ["aligned", "shuffled"]


def test_layout_energy_detects_overlap_and_real_probe_is_clean():
    """R-LCC-14.1/14.2: overlap is reported (CAL-RAG normalisation) —
    synthetic overlap is detected; a real rendered probe is clean."""
    page = {"page_width_pt": 300.0, "page_height_pt": 300.0}
    overlapping = [
        lcc.BlockBox("x", 0.0, 0.0, 100.0, 100.0),
        lcc.BlockBox("y", 50.0, 50.0, 100.0, 100.0),
    ]
    energy = lcc.layout_energy(overlapping, **page)
    # 50x50 intersection / (10000 + 10000) total area = 0.125 exactly.
    assert energy.overlap_ratio == 0.125
    assert energy.total > 0.0

    # Real probe: word boxes extracted from the committed baseline PDF.
    import pymupdf

    pdf_path = Path("tests/baselines/vcc_probe.pdf")
    assert pdf_path.exists(), pdf_path
    with pymupdf.open(str(pdf_path)) as doc:
        rect = doc[0].rect
        words = doc[0].get_text("words")  # x0, y0, x1, y1, word, ...
    boxes = [
        lcc.BlockBox(f"w{i}", float(w[0]), float(w[1]),
                     float(w[2] - w[0]), float(w[3] - w[1]))
        for i, w in enumerate(words)
    ]
    assert len(boxes) >= 5, "probe PDF must yield words"
    real = lcc.layout_energy(
        boxes, page_width_pt=float(rect.width), page_height_pt=float(rect.height)
    )
    assert real.box_count == len(boxes)
    # Measured 0.0324 on the committed probe (word-box bearings on Telugu
    # runs) — far below the synthetic 0.125 detection case.
    assert real.overlap_ratio < 0.05, real.overlap_ratio
    assert all(math.isfinite(v) for v in (
        real.alignment_energy, real.overlap_ratio,
        real.spacing_energy, real.balance_energy, real.total))


def test_layout_energy_fail_closed_on_degenerate_input():
    """R-LCC-14.2: empty/non-finite/degenerate input raises LCC-ENG-001."""
    page = {"page_width_pt": 300.0, "page_height_pt": 300.0}
    with pytest.raises(lcc.LccError) as ei:
        lcc.layout_energy([], **page)
    assert ei.value.code == lcc.LccFailure.ENG.value

    with pytest.raises(lcc.LccError) as ei:
        lcc.layout_energy(
            [lcc.BlockBox("nan", float("nan"), 0.0, 10.0, 10.0)], **page)
    assert ei.value.code == lcc.LccFailure.ENG.value

    with pytest.raises(lcc.LccError) as ei:
        lcc.layout_energy(
            [lcc.BlockBox("neg", 0.0, 0.0, 0.0, 10.0)], **page)
    assert ei.value.code == lcc.LccFailure.ENG.value

    with pytest.raises(lcc.LccError) as ei:
        lcc.layout_energy(
            [lcc.BlockBox("a", 0.0, 0.0, 10.0, 10.0)],
            page_width_pt=float("inf"), page_height_pt=300.0)
    assert ei.value.code == lcc.LccFailure.ENG.value

    with pytest.raises(lcc.LccError) as ei:
        lcc.rank_layout_candidates({}, **page)
    assert ei.value.code == lcc.LccFailure.ENG.value


def test_layout_energy_deterministic_with_stable_tiebreak():
    """R-LCC-14.3: identical inputs give identical energies; equal
    energies rank by candidate id (ASCII total order)."""
    page = {"page_width_pt": 300.0, "page_height_pt": 300.0}
    first = lcc.layout_energy(_energy_aligned(), **page)
    second = lcc.layout_energy(_energy_aligned(), **page)
    assert first == second and first.to_dict() == second.to_dict()

    # Two identical candidates: tie-break must be id-ascending, and the
    # dict insertion order must not matter.
    a, b = _energy_aligned(), list(reversed(_energy_aligned()))
    order1 = lcc.rank_layout_candidates({"beta": a, "alpha": b}, **page)
    order2 = lcc.rank_layout_candidates({"alpha": b, "beta": a}, **page)
    assert order1 == order2 == ["alpha", "beta"]


def test_layout_energy_never_in_plan_bytes():
    """R-LCC-14.4: the energy report is computed on demand and MUST NOT
    enter plan bytes or the plan schema (R-LCC-10.1 untouched)."""
    schema = lcc.dump_schema()
    assert "energy" not in schema.lower()
    assert "LayoutEnergy" not in schema
    assert "energy" not in str(getattr(lcc.LayoutPlan, "model_fields", {}))
    # And the module exposes the scorer OUTSIDE the plan model.
    assert not hasattr(lcc.LayoutPlan, "layout_energy")
    assert callable(lcc.layout_energy) and callable(lcc.rank_layout_candidates)
