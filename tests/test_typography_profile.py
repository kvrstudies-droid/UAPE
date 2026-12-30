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


class TestResolveTypographyProfile:
    def test_none_returns_none(self):
        assert resolve_typography_profile(None) is None

    def test_unknown_string_preset_raises_value_error(self):
        with pytest.raises(ValueError):
            resolve_typography_profile("bogus_preset")

    def test_auto_telugu_a4(self):
        resolved = resolve_typography_profile("auto", has_telugu=True, page_preset="a4")
        assert resolved is not None
        assert resolved["preset"] == "auto"
        assert resolved["leading_em"] == pytest.approx(0.90)
        assert resolved["spacing_em"] == pytest.approx(1.35)
        assert resolved["top_edge"] == "bounds"
        assert resolved["bottom_edge"] == "bounds"
        assert resolved["hyphenate"] is False
        assert resolved["tracking_min_em"] == pytest.approx(-0.01)
        assert resolved["tracking_max_em"] == pytest.approx(0.02)
        assert resolved["tabular_tables"] is True
        assert resolved["telugu_emph_mode"] == "bold"
        assert resolved["justify"] is True
        assert resolved["align"] == "left"

    def test_auto_telugu_tiro_emph_italic(self):
        resolved = resolve_typography_profile(
            "auto",
            default_lang="te",
            page_preset="a4",
            font_primary_te="Tiro Telugu",
        )
        assert resolved is not None
        assert resolved["telugu_emph_mode"] == "italic"
        assert resolved["leading_em"] == pytest.approx(0.90)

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
        assert resolved["leading_em"] == pytest.approx(0.90)
        assert resolved["top_edge"] == "bounds"
        assert resolved["bottom_edge"] == "bounds"
        assert resolved["hyphenate"] is False

    @pytest.mark.parametrize("wide_preset", ["a4", "a5", "letter"])
    def test_auto_english_wide_pages(self, wide_preset):
        resolved = resolve_typography_profile(
            "auto",
            default_lang="en",
            has_telugu=False,
            page_preset=wide_preset,
        )
        assert resolved is not None
        assert resolved["leading_em"] == pytest.approx(0.72)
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

    def test_explicit_presets_no_none_values(self):
        required_non_none = (
            "preset",
            "align",
            "justify",
            "leading_em",
            "spacing_em",
            "top_edge",
            "bottom_edge",
            "hyphenate",
            "telugu_emph_mode",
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
        assert tb["leading_em"] == pytest.approx(0.90)
        assert tb["top_edge"] == "bounds"
        assert tb["hyphenate"] is False
        assert tb["telugu_emph_mode"] == "bold"

        cm = resolve_typography_profile("compact_mobile", page_preset="mobile")
        assert cm is not None
        assert cm["justify"] is False
        assert cm["align"] == "left"
        assert cm["hyphenate"] is False
        assert cm["tabular_tables"] is True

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
