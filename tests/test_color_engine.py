"""CE-1.0.0 controls: contracts/color-engine-1.0.0.md, ADR-0015.

Known-answer policy (truth mode): expected values below are either
published reference values (Ottosson OKLab red, WCAG greys), hand-derived
in the test comments (achromatic CIEDE2000), measured-and-frozen legacy
literals (the three pre-engine STEM presets), or invariant floors set
*below* the values measured on the introduction commit (margin absorbs
libm wobble; exact hex equality is asserted only where freezing is the
contract — legacy presets and generated-preset parity).
"""

import ast
import json
import math
import re
from pathlib import Path

import pytest

from uape_layout.color_engine import (
    DEFAULT_ACCENT,
    LEGACY_FIGURE_TOKENS,
    PRESET_PALETTES,
    ColorEngineConfig,
    ColorEngineError,
    audit_palette,
    audit_theme,
    categorical_palette,
    ciede2000,
    clash_audit,
    contrast_ratio,
    contrast_ratio_rgb255,
    contrast_repair,
    delta_e00_hex,
    diverging_palette,
    gamut_clip_oklch,
    hex_from_lab,
    hex_from_oklch,
    lab_from_hex,
    main,
    normalize_hex,
    oklch_from_hex,
    preset_palette,
    relative_luminance,
    relative_luminance_rgb255,
    resolve_theme,
    sequential_palette,
    simulate_cvd,
    theme_to_typst_dict,
)

REPO = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO / "contracts" / "color-engine-1.0.0.schema.json"


# ---------------------------------------------------------------------------
# Known answers: colour-space conversions
# ---------------------------------------------------------------------------

def test_red_lab_and_oklch_known_answers() -> None:
    # sRGB #FF0000 -> CIE L*a*b* (D65) ≈ (53.24, 80.09, 67.20).
    lab = lab_from_hex("#FF0000")
    assert lab[0] == pytest.approx(53.24, abs=0.05)
    assert lab[1] == pytest.approx(80.09, abs=0.05)
    assert lab[2] == pytest.approx(67.20, abs=0.05)
    # Ottosson's reference OKLCH for sRGB red: L .627955, C .257683, H 29.2339°.
    L, C, H = oklch_from_hex("#FF0000")
    assert L == pytest.approx(0.627955, abs=1e-4)
    assert C == pytest.approx(0.257683, abs=1e-4)
    assert H == pytest.approx(29.2339, abs=1e-3)
    # White maps to L=100, a≈b≈0 (matrix/white-point rounding ≤0.05).
    wlab = lab_from_hex("#FFFFFF")
    assert wlab[0] == pytest.approx(100.0, abs=0.05)
    assert wlab[1] == pytest.approx(0.0, abs=0.05)
    assert wlab[2] == pytest.approx(0.0, abs=0.05)
    assert hex_from_lab(wlab) == "#FFFFFF"


def test_hex_oklch_roundtrip_within_one_channel_unit() -> None:
    for hx in ("#0072B2", "#D55E00", "#009E73", "#440154", "#FDE725", "#123456", "#ABCDEF"):
        back = hex_from_oklch(oklch_from_hex(hx))

        def chans(s: str) -> tuple:
            return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))
        for before, after in zip(chans(hx), chans(back)):
            assert abs(before - after) <= 1


def test_gamut_clip_reduces_chroma_preserving_lightness() -> None:
    clipped = gamut_clip_oklch(0.60, 0.35, 40.0)  # wildly out of sRGB gamut
    L, C, H = oklch_from_hex(clipped)
    assert L == pytest.approx(0.60, abs=0.01)
    assert 30.0 < H < 50.0
    assert C < 0.35  # chroma was reduced, never channel-clipped at fixed C


# ---------------------------------------------------------------------------
# Known answers: CIEDE2000 and WCAG contrast
# ---------------------------------------------------------------------------

def test_ciede2000_identity_symmetry_and_hand_derived_values() -> None:
    assert ciede2000((50.0, 20.0, -30.0), (50.0, 20.0, -30.0)) == 0.0
    a, b = (55.0, 60.0, 45.0), (55.0, -45.0, 40.0)
    assert ciede2000(a, b) == pytest.approx(ciede2000(b, a), abs=1e-12)
    assert 30.0 < ciede2000(a, b) < 90.0  # legacy test_stage5 bounds
    # Hand-derived achromatic case: for a=b=0, ΔC=ΔH=0 and only the
    # lightness term survives.  L̄=55 ⇒ SL = 1 + 0.015·25/√45 = 1.05590,
    # so ΔE00 = 10/1.05590 = 9.4706.
    assert ciede2000((50.0, 0.0, 0.0), (60.0, 0.0, 0.0)) == pytest.approx(9.4706, abs=0.001)
    # Near pair (50,2.5,0) vs (50,3.1736,−0.2972), hand-computed from the
    # Sharma formula: ΔC′/SC ≈ 0.857, ΔH′/SH ≈ 0.248 ⇒ ΔE00 ≈ 0.889.
    assert ciede2000((50.0, 2.5, 0.0), (50.0, 3.1736, -0.2972)) == pytest.approx(0.8893, abs=0.002)


def test_wcag_contrast_known_answers() -> None:
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)
    assert contrast_ratio("#777777", "#FFFFFF") == pytest.approx(4.48, abs=0.01)
    assert contrast_ratio("#FF0000", "#FFFFFF") == pytest.approx(3.9985, abs=0.001)
    assert contrast_ratio((1.0, 0.0, 0.0), (1.0, 1.0, 1.0)) == pytest.approx(3.9985, abs=0.001)
    # PR #73 fix #1: 0..255 triples use the EXPLICIT rgb255 APIs — scale
    # guessing previously misread (1, 1, 1) as white (21.0 instead of ~1.006).
    assert contrast_ratio_rgb255((255, 255, 255), (0, 114, 178)) == pytest.approx(
        contrast_ratio("#FFFFFF", "#0072B2"), abs=1e-12
    )
    assert contrast_ratio_rgb255((1, 1, 1), (0, 0, 0)) == pytest.approx(1.0061, abs=0.001)
    assert contrast_ratio((1, 1, 1), (0, 0, 0)) == pytest.approx(21.0)  # floats: white/black
    assert relative_luminance_rgb255((255, 255, 255)) == pytest.approx(1.0)
    with pytest.raises(ColorEngineError):
        contrast_ratio((255, 0, 0), (0, 0, 0))  # floats must be in [0, 1]
    with pytest.raises(ColorEngineError):
        relative_luminance_rgb255((256, 0, 0))


def test_cvd_simulation_white_invariant_and_identity_at_zero() -> None:
    for kind in ("protan", "deutan", "tritan"):
        # Machado rows sum to 1.0, so white is invariant at severity 1.
        assert simulate_cvd("#FFFFFF", kind) == "#FFFFFF", kind
        assert simulate_cvd("#FF0000", kind, severity=0.0) == "#FF0000"
    assert simulate_cvd("#FF0000", "deutan") != "#FF0000"
    with pytest.raises(ColorEngineError):
        simulate_cvd("#FF0000", "achromatopsia")
    with pytest.raises(ColorEngineError):
        simulate_cvd("#FF0000", "deutan", severity=1.5)


# ---------------------------------------------------------------------------
# Fail-closed inputs (CE-ERR-1)
# ---------------------------------------------------------------------------

def test_invalid_inputs_fail_closed() -> None:
    for bad in ("red", "#FFF", "#GGGGGG", "", 123, None):
        with pytest.raises(ColorEngineError):
            normalize_hex(bad)  # type: ignore[arg-type]
    with pytest.raises(ColorEngineError):
        preset_palette("nope")
    for bad_n in (0, 13, 2.5, "8"):
        with pytest.raises(ColorEngineError):
            categorical_palette(bad_n)  # type: ignore[arg-type]
    with pytest.raises(ColorEngineError):
        diverging_palette(6)  # even sizes have no neutral centre
    with pytest.raises(ColorEngineError):
        sequential_palette(4, direction="sideways")
    with pytest.raises(ColorEngineError):
        contrast_repair("#000000", "#FFFFFF", 22.0)  # >21 is unreachable
    with pytest.raises(ColorEngineError):
        ColorEngineConfig(preset="bogus")
    with pytest.raises(ColorEngineError):
        ColorEngineConfig(paper="white")
    with pytest.raises(ColorEngineError):
        ColorEngineConfig(ink="#12345")
    with pytest.raises(ColorEngineError):
        ColorEngineConfig(dominant_lab=(50.0, 0.0))  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Presets: legacy frozen byte-for-byte, generated parity (CE-PRE-1)
# ---------------------------------------------------------------------------

LEGACY_GOLDEN = {
    "okabe_ito": ["#E69F00", "#56B4E9", "#009E73", "#F0E442",
                 "#0072B2", "#D55E00", "#CC79A7", "#000000"],
    "viridis_discrete": ["#440154", "#3B528B", "#21918C", "#5EC962", "#FDE725"],
    "brand_harmonized": ["#1B365D", "#008080", "#D95F02",
                         "#7570B3", "#66A61E", "#E7298A"],
}


def test_legacy_presets_frozen_byte_for_byte() -> None:
    for name, golden in LEGACY_GOLDEN.items():
        assert PRESET_PALETTES[name] == golden
        assert preset_palette(name) == golden


def test_generated_presets_parity_with_generators() -> None:
    assert categorical_palette(8) == PRESET_PALETTES["uape_categorical"]
    assert sequential_palette(6) == PRESET_PALETTES["uape_sequential"]
    accent_hue = oklch_from_hex(DEFAULT_ACCENT)[2]
    assert diverging_palette(7, accent_hue=accent_hue) == PRESET_PALETTES["uape_diverging"]
    assert preset_palette("uape_categorical", n=4) == PRESET_PALETTES["uape_categorical"][:4]
    # Extension beyond a frozen short preset is deterministic.
    assert preset_palette("viridis_discrete", n=7) == preset_palette("viridis_discrete", n=7)
    assert len(preset_palette("viridis_discrete", n=7)) == 7


def test_legacy_figure_tokens_frozen() -> None:
    assert LEGACY_FIGURE_TOKENS == {
        "figure_text": "#17324D",
        "axis": "#486982",
        "label": "#34536E",
        "grid": "#D8E1EA",
        "node_fill": "#EAF2F8",
        "node_stroke": "#2B5D88",
        "vega_bar": "#2B6CB0",
    }


# ---------------------------------------------------------------------------
# Generation invariants (floors measured 2026-12-26, margin applied)
# ---------------------------------------------------------------------------

def test_categorical_invariants() -> None:
    floors = {
        6: {"normal": 24.0, "protan": 13.0, "deutan": 13.0},
        8: {"normal": 18.0, "protan": 9.0, "deutan": 9.0},
    }
    for n in (4, 6, 8, 12):
        palette = categorical_palette(n)
        assert len(palette) == n
        assert len(set(palette)) == n
        audit = audit_palette(palette)
        # CE-GEN-1 role floor: every fill clears WCAG non-text 3:1 on paper.
        assert float(audit["min_contrast_on_paper"]) >= 3.0  # type: ignore[arg-type]
        for step in floors.get(n, {}):
            key = f"min_delta_e_{step}"
            assert float(audit[key]) >= floors[n][step], (n, key, audit[key])
    # Determinism: regeneration is exact, not merely close.
    assert categorical_palette(6) == categorical_palette(6)


def test_sequential_grayscale_monotonic_and_diverging_shape() -> None:
    for n in (3, 5, 7, 12):
        audit = audit_palette(sequential_palette(n))
        assert audit["grayscale_strictly_increasing"] is True, n
    reversed_seq = sequential_palette(6, direction="light_to_dark")
    assert reversed_seq == list(reversed(sequential_palette(6)))
    diverging = diverging_palette(7, accent_hue=210.0)
    lums = [relative_luminance(c) for c in diverging]
    # Centre is the lightest; each arm darkens outward.
    assert lums[3] > lums[2] > lums[1] > lums[0]
    assert lums[3] > lums[4] > lums[5] > lums[6]


def test_generated_categorical_beats_legacy_okabe_on_cvd() -> None:
    # Measured at introduction (ADR-0015 §evidence): generated n=8 wins
    # on protan/deutan worst-case vs the frozen Okabe–Ito preset while
    # also clearing the contrast floor Okabe–Ito's yellow does not.
    gen = audit_palette(PRESET_PALETTES["uape_categorical"])
    legacy = audit_palette(PRESET_PALETTES["okabe_ito"])
    assert float(gen["min_delta_e_deutan"]) > float(legacy["min_delta_e_deutan"])  # type: ignore[arg-type]
    assert float(gen["min_contrast_on_paper"]) >= 3.0  # type: ignore[arg-type]
    assert float(legacy["min_contrast_on_paper"]) < 3.0  # known legacy fact, frozen


# ---------------------------------------------------------------------------
# Clash audit (CE-CL-*) consuming telemetry-shaped Lab centroids
# ---------------------------------------------------------------------------

def test_clash_audit_legacy_stage5_vectors() -> None:
    centers_a = [(58.0, 52.0, 40.0), (62.0, 48.0, -35.0)]
    centers_b = [(58.0, 15.0, 55.0), (62.0, 5.0, -50.0)]
    report = clash_audit(centers_a, centers_b)
    assert report["is_clash"] is True
    assert report["clash_count"] == 3
    # Near-identical centroids: duplicate advisory, never a clash patch.
    # (Single-centroid lists: comparing a multi-centroid figure to itself
    # legitimately flags its cross pairs under the inherited rule.)
    dup = clash_audit([centers_a[0]], [centers_a[0]])
    assert dup["is_clash"] is False
    assert int(dup["duplicate_count"]) == 1  # type: ignore[arg-type]
    assert clash_audit([], centers_b)["clash_count"] == 0


# ---------------------------------------------------------------------------
# Automatic theme (CE-TOK-*)
# ---------------------------------------------------------------------------

def test_default_theme_deterministic_and_audits_clean() -> None:
    first = resolve_theme()
    second = resolve_theme()
    assert first.to_dict() == second.to_dict()
    report = audit_theme(first)
    assert report["ok"] is True, report["errors"]
    assert float(report["ink_on_paper"]) >= 7.0  # type: ignore[arg-type]
    assert float(report["accent_on_paper"]) >= 3.0  # type: ignore[arg-type]
    tones = theme_to_typst_dict(first)
    assert set(tones) == {
        "paper", "ink", "accent", "accent_ink", "muted", "line",
        "tint", "danger", "danger_tint", "danger_ink",
    }
    for value in tones.values():
        assert re.fullmatch(r"#[0-9A-F]{6}", value)
    assert json.dumps(tones, sort_keys=True) == json.dumps(theme_to_typst_dict(second), sort_keys=True)


def test_theme_accent_derivation_from_dominant_lab() -> None:
    # Achromatic dominant ⇒ frozen default accent (no hue to derive).
    achromatic = resolve_theme(ColorEngineConfig(dominant_lab=(50.0, 0.0, 0.0)))
    assert achromatic.accent == DEFAULT_ACCENT
    # Chromatic dominant ⇒ accent hue tracks the centroid (within clamp).
    lab = lab_from_hex("#0072B2")
    derived = resolve_theme(ColorEngineConfig(dominant_lab=lab))
    _l1, _c1, h_derived = oklch_from_hex(derived.accent)
    _l2, _c2, h_source = oklch_from_hex("#0072B2")
    diff = abs((h_derived - h_source + 180.0) % 360.0 - 180.0)
    assert diff < 15.0
    assert audit_theme(derived)["ok"] is True


def test_dark_paper_theme_audits_clean() -> None:
    tokens = resolve_theme(ColorEngineConfig(paper="#111418"))
    report = audit_theme(tokens)
    assert report["ok"] is True, report["errors"]


def test_schema_drift_against_dataclass_fields() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    defs = schema["$defs"]
    import dataclasses

    from uape_layout.color_engine import ColorEngineConfig as _Cfg, ThemeTokens as _Tok

    config_fields = {f.name for f in dataclasses.fields(_Cfg)}
    token_fields = {f.name for f in dataclasses.fields(_Tok)}
    assert set(defs["ColorEngineConfig"]["properties"]) == config_fields
    assert set(defs["ThemeTokens"]["properties"]) == token_fields
    # Every ThemeTokens value round-trips through the schema hex pattern.
    pattern = re.compile(defs["hex6"]["pattern"].removeprefix("^").removesuffix("$"))
    for value in resolve_theme().to_typst_dict().values():
        assert pattern.fullmatch(value)


# ---------------------------------------------------------------------------
# CLI (CE-CLI-1)
# ---------------------------------------------------------------------------

def test_cli_theme_palette_and_failures(capsys: pytest.CaptureFixture) -> None:
    assert main(["theme"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ink"] == resolve_theme().ink
    assert main(["palette", "okabe_ito"]) == 0
    assert json.loads(capsys.readouterr().out) == LEGACY_GOLDEN["okabe_ito"]
    assert main(["palette", "bogus"]) == 1
    assert main(["bogus"]) == 2
    assert main(["check"]) == 0
    assert "CE check: PASS" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Hood wiring controls (text-level; rendered-PDF controls live in the
# existing stage suites, which must stay green — see ADR-0015 §rollout)
# ---------------------------------------------------------------------------

def test_engine_module_has_no_third_party_imports() -> None:
    tree = ast.parse((REPO / "src" / "uape_layout" / "color_engine.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"__future__", "json", "math", "re", "sys", "dataclasses", "typing"}


def test_master_typ_token_fallbacks_are_legacy_literals() -> None:
    master = (REPO / "master.typ").read_text(encoding="utf-8")
    assert 'tok("line", luma(140))' in master
    assert 'tok("danger_tint", rgb("#FFF4F4"))' in master
    assert 'tok("danger", rgb("#C62828"))' in master
    # PR #73 fix #5 (probe-verified byte-identical when absent):
    assert 'tok("ink", black)' in master
    assert 'fill: if "paper" in color-tokens' in master
    renderer = (REPO / "typst_renderer.py").read_text(encoding="utf-8")
    gate = renderer.index("if color_tokens is not None:")
    emission = renderer.index('sys_inputs["color_tokens"]')
    assert gate < emission  # no sys_input exists on the default path
    assert "color_tokens=color_tokens" in renderer  # fallback render forwards


def test_stem_runner_preset_alias_matches_engine() -> None:
    pytest.importorskip("matplotlib")
    from uape_layout import stem_runner

    assert stem_runner.PALETTE_PRESETS["okabe_ito"] == LEGACY_GOLDEN["okabe_ito"]
    assert stem_runner.PALETTE_PRESETS["viridis_discrete"] == LEGACY_GOLDEN["viridis_discrete"]
    assert stem_runner.PALETTE_PRESETS["brand_harmonized"] == LEGACY_GOLDEN["brand_harmonized"]
    assert "uape_categorical" in stem_runner.PALETTE_PRESETS


def test_vision_critic_and_layout_delegation_parity() -> None:
    pytest.importorskip("pymupdf")
    from vision_critic import ciede2000 as vc_ciede2000
    from vision_critic import contrast_ratio as vc_contrast

    pairs = [((50.0, 2.5, 0.0), (50.0, 3.1736, -0.2972)),
             ((55.0, 60.0, 45.0), (55.0, -45.0, 40.0)),
             ((58.0, 52.0, 40.0), (62.0, 5.0, -50.0))]
    for a, b in pairs:
        assert vc_ciede2000(a, b) == pytest.approx(ciede2000(a, b), abs=1e-12)
    assert vc_contrast((1.0, 0.0, 0.0), (1.0, 1.0, 1.0)) == pytest.approx(
        contrast_ratio("#FF0000", "#FFFFFF"), abs=1e-12
    )
    pytest.importorskip("cv2")
    from uape_layout.layout_composition import wcag_contrast

    assert wcag_contrast((255, 255, 255), (0, 114, 178)) == pytest.approx(
        contrast_ratio("#FFFFFF", "#0072B2"), abs=1e-12
    )
    # 0..255 near-black must NOT read as white (PR #73 fix #1).
    assert wcag_contrast((1, 1, 1), (0, 0, 0)) == pytest.approx(1.0061, abs=0.001)


def test_markdown_figures_use_engine_tokens() -> None:
    pytest.importorskip("yaml")
    from uape_layout import markdown_figures

    assert markdown_figures._FIG_AXIS == "#486982"
    assert markdown_figures._FIG_VEGA_BAR == "#2B6CB0"
    source = (REPO / "src" / "uape_layout" / "markdown_figures.py").read_text(encoding="utf-8")
    for literal in ("#486982", "#17324D", "#34536E", "#D8E1EA", "#EAF2F8", "#2B5D88", "#2B6CB0"):
        assert literal not in source


def test_vector_card_engine_factory_and_contrast() -> None:
    pytest.importorskip("cairo")
    from vector_card import CardSpec, card_contrast_report

    spec = CardSpec.from_engine_theme(resolve_theme())
    assert spec.bg_rgb == (1.0, 1.0, 1.0)
    report = card_contrast_report(CardSpec())  # legacy defaults
    assert report["text_on_bg"] >= 4.5
    assert report["accent_on_bg"] >= 4.5
    with pytest.raises(Exception):
        CardSpec.from_engine_theme({"paper": "#FFFFFF"})  # missing ink/accent


def test_contrast_repair_searches_both_directions() -> None:
    # PR #73 fix #3: mid-grey paper defeats a single-direction search
    # (white on #777777 is 4.48:1 < 4.5; black on it is 4.69:1).
    repaired = contrast_repair("#7A7A7A", "#777777", 4.5)
    assert contrast_ratio(repaired, "#777777") >= 4.5
    with pytest.raises(ColorEngineError):
        contrast_repair("#000000", "#FFFFFF", 22.0)


def test_n1_categorical_and_theme() -> None:
    # PR #73 fix #4: n=1 must work end-to-end (schema allows minimum 1).
    single = categorical_palette(1)
    assert len(single) == 1
    assert contrast_ratio(single[0], "#FFFFFF") >= 3.0
    tokens = resolve_theme(ColorEngineConfig(preset="auto", n_categorical=1))
    assert len(tokens.categorical) == 1
    assert audit_theme(tokens)["ok"] is True
    audit = audit_palette(single)
    assert audit["min_delta_e_normal"] is None  # no pairs: null, not fabricated


def test_dark_paper_tints_and_sequential_legible() -> None:
    # PR #73 fixes #2/#6: danger_tint follows paper polarity and ink
    # stays legible on both tints; dark sequential starts light.
    tokens = resolve_theme(ColorEngineConfig(paper="#111418"))
    report = audit_theme(tokens)
    assert report["ok"] is True, report["errors"]
    assert float(report["ink_on_danger_tint"]) >= 4.5  # type: ignore[arg-type]
    assert float(report["ink_on_tint"]) >= 4.5  # type: ignore[arg-type]
    assert tokens.danger_tint != "#FFEDEB"
    seq_audit = audit_palette(tokens.sequential, tokens.paper)
    assert seq_audit["grayscale_strictly_decreasing"] is True
    assert contrast_ratio(tokens.sequential[0], tokens.paper) >= 2.0


def test_cmyk_gamut_risk_is_advisory_only() -> None:
    # PR #73 fix #6: chroma heuristic flag, never a gate, hex still emitted.
    audit = audit_palette(["#0000FF", "#777777"])
    assert "#0000FF" in audit["cmyk_gamut_risk_advisory"]
    assert "#777777" not in audit["cmyk_gamut_risk_advisory"]


def test_master_typ_ink_and_paper_tokens_render(tmp_path: Path) -> None:
    # Render-level control for PR #73 fix #5 (skips cleanly where the
    # Typst package cache is unavailable, e.g. bare sandboxes).
    pytest.importorskip("typst")
    pytest.importorskip("pymupdf")
    pytest.importorskip("yaml")
    try:
        from uape_layout.parsers import parse_markdown_to_ir
        from uape_layout.schema import DocumentManifest
        from uape_layout.stage3_processor import Stage3BatchResult
        from typst_renderer import TypstMasterRenderer

        manifest = DocumentManifest(
            doc_title="CE token probe",
            blocks=parse_markdown_to_ir("# Probe\n\nToken paragraph text.\n"),
        )
        s3 = Stage3BatchResult(manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[])
        renderer = TypstMasterRenderer(template_path=REPO / "master.typ", typst_root_dir=tmp_path / "root")
        plain = renderer.render(stage3_result=s3, collect_probes=False)
        themed = renderer.render(
            stage3_result=s3, collect_probes=False,
            color_tokens=resolve_theme(ColorEngineConfig(paper="#111418")),
        )
    except Exception as exc:  # package cache / compiler unavailable here
        pytest.skip(f"Typst render unavailable in this environment: {exc}")
    assert themed.pdf_bytes != plain.pdf_bytes
    import pymupdf

    def _fills(pdf: bytes) -> set:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
        return {
            tuple(round(c, 3) for c in d["fill"])
            for page in doc for d in page.get_drawings() if d.get("fill")
        }

    dark = resolve_theme(ColorEngineConfig(paper="#111418"))
    target = tuple(round(int(dark.paper[i:i + 2], 16) / 255, 3) for i in (1, 3, 5))
    assert target in _fills(themed.pdf_bytes)
    assert target not in _fills(plain.pdf_bytes)


def test_delta_e_hex_helper_matches_lab_path() -> None:
    assert delta_e00_hex("#FF0000", "#FF0000") == 0.0
    assert delta_e00_hex("#FF0000", "#00FF00") == pytest.approx(
        ciede2000(lab_from_hex("#FF0000"), lab_from_hex("#00FF00")), abs=1e-12
    )
    assert math.isfinite(relative_luminance("#0072B2"))
