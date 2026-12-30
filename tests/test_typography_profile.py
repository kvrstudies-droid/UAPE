import json

import pytest
from pydantic import ValidationError

from uape_layout.schema import (
    DocumentManifest,
    HeadingNode,
    ImageNode,
    ListNode,
    MathSpan,
    ParagraphNode,
    TableCell,
    TableNode,
    TextSpan,
)
from uape_layout.typography import (
    TypographyProfile,
    count_dense_telugu_conjuncts,
    manifest_has_telugu,
    resolve_typography_profile,
)


def _en_manifest(**kwargs) -> DocumentManifest:
    defaults = dict(
        doc_title="English Title",
        default_lang="en",
        blocks=[
            ParagraphNode(id="p1", spans=[TextSpan(text="Hello world")]),
        ],
    )
    defaults.update(kwargs)
    return DocumentManifest(**defaults)


class TestTypographyProfileModel:
    def test_defaults_and_frozen(self):
        profile = TypographyProfile()
        assert profile.preset == "auto"
        assert profile.align is None
        assert profile.justify is None
        assert profile.leading_em is None
        assert profile.leading_explicit is False
        assert profile.spacing_em is None
        assert profile.first_line_indent_em == 0.0
        assert profile.hanging_indent_em == 0.0
        assert profile.top_edge is None
        assert profile.bottom_edge is None
        assert profile.tracking_min_em == 0.0
        assert profile.tracking_max_em == 0.0
        assert profile.hyphenate is None
        assert profile.tabular_tables is False
        assert profile.telugu_emph_mode == "auto"

        with pytest.raises(ValidationError):
            profile.preset = "english_default"  # type: ignore[misc]

    def test_explicit_leading_property(self):
        profile = TypographyProfile(leading_em=0.80)
        assert profile.leading_explicit is True
        assert profile.leading_em == pytest.approx(0.80)

    def test_invalid_preset_raises_value_error(self):
        with pytest.raises(ValueError):
            TypographyProfile(preset="unknown_preset")  # type: ignore[arg-type]


class TestManifestHasTelugu:
    def test_english_only_returns_false(self):
        manifest = _en_manifest()
        assert manifest_has_telugu(manifest) is False

    def test_default_lang_te_returns_true(self):
        manifest = _en_manifest(default_lang="te")
        assert manifest_has_telugu(manifest) is True

    def test_font_primary_te_and_sans_te_return_true(self):
        assert manifest_has_telugu(_en_manifest(font_primary_te="Tiro Telugu")) is True
        assert manifest_has_telugu(_en_manifest(font_sans_te="Noto Sans Telugu")) is True

    def test_telugu_in_doc_title(self):
        manifest = _en_manifest(doc_title="తెలుగు శీర్షిక")
        assert manifest_has_telugu(manifest) is True

    def test_telugu_in_paragraph_spans(self):
        manifest = _en_manifest(
            blocks=[ParagraphNode(id="p1", spans=[TextSpan(text="నమస్కారం")])]
        )
        assert manifest_has_telugu(manifest) is True

    def test_telugu_in_heading_spans(self):
        manifest = _en_manifest(
            blocks=[HeadingNode(id="h1", level=1, spans=[TextSpan(text="అధ్యాయం 1")])]
        )
        assert manifest_has_telugu(manifest) is True

    def test_telugu_in_list_items(self):
        manifest = _en_manifest(
            blocks=[
                ListNode(
                    id="l1",
                    items=[[TextSpan(text="English")], [TextSpan(text="అక్షరమాల")]],
                )
            ]
        )
        assert manifest_has_telugu(manifest) is True

    def test_telugu_in_table_headers_and_rows(self):
        m_hdr = _en_manifest(
            blocks=[
                TableNode(
                    id="t1",
                    headers=[TableCell(spans=[TextSpan(text="సంఖ్య")], is_header=True)],
                    rows=[[TableCell(spans=[TextSpan(text="1")])]],
                    column_widths=[1.0],
                )
            ]
        )
        assert manifest_has_telugu(m_hdr) is True

        m_row = _en_manifest(
            blocks=[
                TableNode(
                    id="t2",
                    headers=[TableCell(spans=[TextSpan(text="Item")], is_header=True)],
                    rows=[[TableCell(spans=[TextSpan(text="వివరణ")])]],
                    column_widths=[1.0],
                )
            ]
        )
        assert manifest_has_telugu(m_row) is True

    def test_telugu_in_image_caption(self):
        manifest = _en_manifest(
            blocks=[
                ImageNode(
                    id="img1",
                    asset_rel_path="fig.png",
                    alt_text="Figure",
                    caption="చిత్రం 1",
                )
            ]
        )
        assert manifest_has_telugu(manifest) is True

    def test_math_only_no_telugu_returns_false(self):
        manifest = _en_manifest(
            blocks=[ParagraphNode(id="p1", spans=[MathSpan(latex="x^2 + y^2")])]
        )
        assert manifest_has_telugu(manifest) is False

    def test_dict_manifest_supported(self):
        raw = {
            "doc_title": "English",
            "default_lang": "en",
            "blocks": [
                {"id": "p1", "type": "paragraph", "spans": [{"kind": "text", "text": "క్ష త్ర జ్ఞ"}]}
            ],
        }
        assert manifest_has_telugu(raw) is True


class TestCountDenseTeluguConjuncts:
    def test_none_and_english_return_zero(self):
        assert count_dense_telugu_conjuncts(None) == 0
        assert count_dense_telugu_conjuncts(_en_manifest()) == 0

    def test_simple_telugu_without_stacking_returns_zero(self):
        manifest = _en_manifest(
            default_lang="te",
            doc_title="తెలుగు",
            blocks=[ParagraphNode(id="p1", spans=[TextSpan(text="తెలుగు పదం అమర")])],
        )
        assert count_dense_telugu_conjuncts(manifest) == 0

    def test_counts_virama_stacking_and_vowel_sign_combinations(self):
        manifest = _en_manifest(
            default_lang="te",
            doc_title="శ్రీకారము",
            blocks=[
                ParagraphNode(
                    id="p1",
                    spans=[TextSpan(text="ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ")],
                ),
                ParagraphNode(
                    id="p2",
                    spans=[TextSpan(text="కా\u0c55")],
                ),
            ],
        )
        # 1 in doc_title ("శ్రీ") + 8 virama conjuncts in p1 + 1 vowel-sign combination in p2 = 10
        assert count_dense_telugu_conjuncts(manifest) == 10

    def test_dict_manifest_supported(self):
        raw = {
            "doc_title": "English",
            "default_lang": "te",
            "blocks": [
                {
                    "id": "p1",
                    "type": "paragraph",
                    "spans": [{"kind": "text", "text": "క్ష త్ర జ్ఞ"}],
                }
            ],
        }
        assert count_dense_telugu_conjuncts(raw) == 3


class TestResolveTypographyProfile:
    def test_none_returns_none(self):
        assert resolve_typography_profile(None) is None

    def test_unknown_string_preset_raises_value_error(self):
        with pytest.raises(ValueError):
            resolve_typography_profile("bogus_preset")

    def test_auto_telugu_a4(self):
        resolved = resolve_typography_profile(
            "auto", default_lang="te", page_preset="a4", has_telugu=True
        )
        assert resolved is not None
        assert resolved["preset"] == "auto"
        assert resolved["top_edge"] == "ascender"
        assert resolved["bottom_edge"] == "descender"
        assert resolved["leading_explicit"] is False
        assert resolved["spacing_em"] == pytest.approx(1.35)
        assert resolved["hyphenate"] is False
        assert resolved["tracking_min_em"] == pytest.approx(-0.01)
        assert resolved["tracking_max_em"] == pytest.approx(0.02)
        assert resolved["tabular_tables"] is True
        assert resolved["telugu_emph_mode"] == "bold"
        assert resolved["justify"] is True
        assert resolved["align"] == "left"

        audit = resolved["metrics_audit"]
        for key in (
            "hhea_span_em",
            "glyph_span_em",
            "shaped_span_em",
            "collision_leading_em",
            "measure_ch",
            "delta_measure_em",
            "readability_em",
            "seed_em",
        ):
            assert key in audit
        assert resolved["leading_em"] == pytest.approx(audit["seed_em"])
        assert 0.62 <= resolved["leading_em"] <= 1.20
        assert resolved["leading_em"] >= audit["collision_leading_em"]

    def test_auto_telugu_tiro_emph_italic(self):
        resolved = resolve_typography_profile(
            "auto",
            default_lang="te",
            page_preset="a4",
            font_primary_te="Tiro Telugu",
        )
        assert resolved is not None
        assert resolved["telugu_emph_mode"] == "italic"
        assert resolved["top_edge"] == "ascender"
        assert resolved["bottom_edge"] == "descender"
        assert resolved["leading_explicit"] is False
        audit = resolved["metrics_audit"]
        assert audit["hhea_span_em"] == pytest.approx(1.0)
        assert audit["collision_leading_em"] == pytest.approx(0.972)
        assert resolved["leading_em"] >= audit["collision_leading_em"]

    @pytest.mark.parametrize("narrow_preset", ["mobile", "a6"])
    def test_auto_telugu_narrow_pages(self, narrow_preset):
        resolved = resolve_typography_profile(
            "auto",
            has_telugu=True,
            page_preset=narrow_preset,
        )
        assert resolved is not None
        assert resolved["justify"] is False
        assert resolved["align"] == "left"
        assert resolved["top_edge"] == "ascender"
        assert resolved["bottom_edge"] == "descender"
        assert resolved["leading_explicit"] is False
        assert resolved["hyphenate"] is False
        assert resolved["leading_em"] >= resolved["metrics_audit"]["collision_leading_em"]

    @pytest.mark.parametrize("wide_preset", ["a4", "a5", "letter"])
    def test_auto_english_wide_pages(self, wide_preset):
        resolved = resolve_typography_profile(
            "auto",
            default_lang="en",
            has_telugu=False,
            page_preset=wide_preset,
        )
        assert resolved is not None
        assert resolved["leading_explicit"] is False
        assert resolved["leading_em"] == pytest.approx(resolved["metrics_audit"]["seed_em"])
        assert 0.62 <= resolved["leading_em"] <= 1.20
        assert resolved["spacing_em"] == pytest.approx(1.25)
        assert resolved["top_edge"] == "ascender"
        assert resolved["bottom_edge"] == "descender"
        assert resolved["hyphenate"] is True
        assert resolved["justify"] is True
        assert resolved["align"] == "left"
        assert resolved["tabular_tables"] is True
        assert resolved["telugu_emph_mode"] == "italic"

    @pytest.mark.parametrize("narrow_preset", ["mobile", "a6"])
    def test_auto_english_narrow_pages(self, narrow_preset):
        resolved = resolve_typography_profile(
            "auto",
            default_lang="en",
            has_telugu=False,
            page_preset=narrow_preset,
        )
        assert resolved is not None
        assert resolved["justify"] is False
        assert resolved["align"] == "left"
        assert resolved["leading_explicit"] is False

    def test_measure_monotonicity_in_ch_and_telugu_collision_floor(self):
        en_a4 = resolve_typography_profile("auto", default_lang="en", page_preset="a4", has_telugu=False)
        en_a6 = resolve_typography_profile("auto", default_lang="en", page_preset="a6", has_telugu=False)
        assert en_a4 is not None and en_a6 is not None
        assert en_a4["metrics_audit"]["measure_ch"] > en_a6["metrics_audit"]["measure_ch"]
        assert en_a4["leading_em"] > en_a6["leading_em"]

        for font_te in (None, "Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu"):
            te_a4 = resolve_typography_profile(
                "auto",
                default_lang="te",
                page_preset="a4",
                has_telugu=True,
                font_primary_te=font_te,
            )
            te_a6 = resolve_typography_profile(
                "auto",
                default_lang="te",
                page_preset="a6",
                has_telugu=True,
                font_primary_te=font_te,
            )
            assert te_a4 is not None and te_a6 is not None
            assert te_a4["metrics_audit"]["measure_ch"] > te_a6["metrics_audit"]["measure_ch"]
            assert te_a4["metrics_audit"]["readability_em"] > te_a6["metrics_audit"]["readability_em"]
            assert te_a4["leading_em"] >= te_a6["leading_em"]
            assert te_a4["metrics_audit"]["seed_em"] >= te_a4["metrics_audit"]["collision_leading_em"]
            assert te_a6["metrics_audit"]["seed_em"] >= te_a6["metrics_audit"]["collision_leading_em"]

    def test_explicit_presets_no_none_values(self):
        required_non_none = (
            "preset",
            "align",
            "justify",
            "leading_em",
            "leading_explicit",
            "spacing_em",
            "top_edge",
            "bottom_edge",
            "hyphenate",
            "telugu_emph_mode",
            "metrics_audit",
        )
        for preset in ("auto", "telugu_book", "english_default", "compact_mobile"):
            resolved = resolve_typography_profile(preset, page_preset="a4")
            assert resolved is not None
            for key in required_non_none:
                assert resolved[key] is not None
            assert resolved["telugu_emph_mode"] != "auto"

    def test_telugu_book_and_compact_mobile_presets(self):
        tb = resolve_typography_profile("telugu_book", page_preset="a4")
        assert tb is not None
        assert tb["top_edge"] == "ascender"
        assert tb["bottom_edge"] == "descender"
        assert tb["leading_explicit"] is False
        assert tb["leading_em"] == pytest.approx(tb["metrics_audit"]["seed_em"])
        assert tb["hyphenate"] is False
        assert tb["telugu_emph_mode"] == "bold"

        cm = resolve_typography_profile("compact_mobile", page_preset="mobile")
        assert cm is not None
        assert cm["top_edge"] == "ascender"
        assert cm["bottom_edge"] == "descender"
        assert cm["leading_explicit"] is False
        assert cm["justify"] is False
        assert cm["align"] == "left"
        assert cm["hyphenate"] is False
        assert cm["tabular_tables"] is True

    def test_explicit_leading_sets_leading_explicit_and_preserves_value(self):
        profile = TypographyProfile(leading_em=0.80)
        assert profile.leading_explicit is True
        resolved = resolve_typography_profile(
            profile,
            default_lang="te",
            has_telugu=True,
            page_preset="a4",
            font_primary_te="Tiro Telugu",
        )
        assert resolved is not None
        assert resolved["leading_explicit"] is True
        assert resolved["leading_em"] == pytest.approx(0.80)

    def test_explicit_overrides_take_precedence(self):
        profile = TypographyProfile(
            preset="auto",
            align="center",
            justify=False,
            leading_em=1.05,
            spacing_em=1.50,
            first_line_indent_em=1.2,
            hanging_indent_em=0.4,
            top_edge="cap-height",
            bottom_edge="baseline",
            tracking_min_em=0.0,
            tracking_max_em=0.01,
            hyphenate=True,
            tabular_tables=False,
            telugu_emph_mode="accent",
        )
        resolved = resolve_typography_profile(
            profile,
            default_lang="te",
            has_telugu=True,
            page_preset="a4",
        )
        assert resolved is not None
        assert resolved["align"] == "center"
        assert resolved["justify"] is False
        assert resolved["leading_explicit"] is True
        assert resolved["leading_em"] == pytest.approx(1.05)
        assert resolved["spacing_em"] == pytest.approx(1.50)
        assert resolved["first_line_indent_em"] == pytest.approx(1.2)
        assert resolved["hanging_indent_em"] == pytest.approx(0.4)
        assert resolved["top_edge"] == "cap-height"
        assert resolved["bottom_edge"] == "baseline"
        assert resolved["tracking_min_em"] == pytest.approx(0.0)
        assert resolved["tracking_max_em"] == pytest.approx(0.01)
        assert resolved["hyphenate"] is True
        assert resolved["tabular_tables"] is False
        assert resolved["telugu_emph_mode"] == "accent"

    def test_dict_input_and_deterministic_json(self):
        r1 = resolve_typography_profile(
            {"preset": "auto", "first_line_indent_em": 0.5},
            has_telugu=True,
            page_preset="a5",
        )
        r2 = resolve_typography_profile(
            TypographyProfile(preset="auto", first_line_indent_em=0.5),
            has_telugu=True,
            page_preset="a5",
        )
        assert r1 == r2
        assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)


class TestTypographyIntegration:
    def test_a6_preset_compiles_to_a6_dimensions(self, tmp_path):
        import pymupdf
        from typst_renderer import TypstMasterRenderer
        from uape_layout.stage3_processor import Stage3BatchResult

        manifest = _en_manifest(page_preset="a6")
        s3 = Stage3BatchResult(
            manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[]
        )
        renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")
        out = renderer.render(s3)
        rect = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")[0].rect
        # 105mm = 297.64pt, 148mm = 419.53pt
        assert 293 <= rect.width <= 303
        assert 415 <= rect.height <= 425

    def test_typography_profile_none_is_byte_identical_to_baseline(self, tmp_path):
        import hashlib
        from typst_renderer import TypstMasterRenderer
        from uape_layout.stage3_processor import Stage3BatchResult

        manifest = DocumentManifest(
            doc_title="Baseline A4",
            default_lang="en",
            blocks=[
                HeadingNode(id="h1", level=1, spans=[TextSpan(text="Section 1")]),
                ParagraphNode(
                    id="p1",
                    spans=[
                        TextSpan(text="Normal "),
                        TextSpan(text="bold ", bold=True),
                        TextSpan(text="italic.", italic=True),
                    ],
                ),
            ],
        )
        s3 = Stage3BatchResult(
            manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[]
        )
        renderer = TypstMasterRenderer(typst_root_dir=tmp_path / "root")
        baseline = renderer.render(s3)
        with_none = renderer.render(s3, typography_profile=None)
        assert (
            hashlib.sha256(baseline.pdf_bytes).hexdigest()
            == hashlib.sha256(with_none.pdf_bytes).hexdigest()
        )

    def test_typography_profile_auto_telugu_compiles_cleanly(self, tmp_path):
        import pymupdf
        from typst_renderer import TypstMasterRenderer
        from uape_layout.stage3_processor import Stage3BatchResult

        manifest = DocumentManifest(
            doc_title="తెలుగు పుస్తకం",
            default_lang="te",
            blocks=[
                HeadingNode(id="h1", level=1, spans=[TextSpan(text="అధ్యాయం 1")]),
                ParagraphNode(
                    id="p1",
                    spans=[
                        TextSpan(text="క్ష త్ర జ్ఞ శ్రీ "),
                        TextSpan(text="ముఖ్యమైనది", italic=True),
                    ],
                ),
            ],
        )
        s3 = Stage3BatchResult(
            manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[]
        )
        renderer = TypstMasterRenderer(
            typst_root_dir=tmp_path / "root", fail_on_warnings=True
        )
        out = renderer.render(s3, typography_profile="auto")
        assert out.pdf_bytes.startswith(b"%PDF-")
        doc = pymupdf.open(stream=out.pdf_bytes, filetype="pdf")
        assert len(doc) >= 1

    def test_cli_preset_a6_and_typography_auto_streams_pdf(self):
        import subprocess
        import sys
        import pymupdf

        md = "---\ndocument_title: A6 CLI Test\n---\n\n# తెలుగు\n\nనమస్కారం తెలుగు.\n".encode(
            "utf-8"
        )
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "uape_layout.cli",
                "--preset",
                "a6",
                "--typography",
                "auto",
                "-o",
                "-",
            ],
            input=md,
            capture_output=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
        assert proc.stdout.startswith(b"%PDF-")
        rect = pymupdf.open(stream=proc.stdout, filetype="pdf")[0].rect
        assert 293 <= rect.width <= 303
        assert 415 <= rect.height <= 425

