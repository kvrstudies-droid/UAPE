"""Tests for Task 3: risk-gated two-tier rawdict + pixmap line spacing audit and convergence loop."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from typst_renderer import TypstMasterRenderer
from uape_layout.line_spacing_audit import (
    LineSpacingAudit,
    audit_rendered_line_spacing,
)
from uape_layout.schema import (
    DocumentManifest,
    HeadingNode,
    ParagraphNode,
    TableCell,
    TableNode,
    TextSpan,
)
from uape_layout.stage3_processor import Stage3BatchResult
from uape_layout.typography import TypographyProfile


def _make_s3(manifest: DocumentManifest) -> Stage3BatchResult:
    return Stage3BatchResult(
        manifest=manifest,
        polygons_pt={},
        figure_telemetry={},
        diagnostics=[],
    )


def _telugu_conjunct_manifest(*, font_primary_te: str | None = None) -> DocumentManifest:
    conjunct_text = (
        "ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ శ్రీకారము "
        "ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ శ్రీకారము "
        "ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ శ్రీకారము "
        "ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ శ్రీకారము"
    )
    return DocumentManifest(
        doc_title="తెలుగు సంయుక్తాక్షరాలు",
        default_lang="te",
        font_primary_te=font_primary_te,
        blocks=[
            ParagraphNode(id="p1", spans=[TextSpan(text=conjunct_text)]),
            ParagraphNode(id="p2", spans=[TextSpan(text=conjunct_text)]),
        ],
    )


def _mixed_headings_sub_super_manifest() -> DocumentManifest:
    body = (
        "Water is H2O and area is x2 across a clean multi-line English paragraph "
        "with enough words to wrap onto several consecutive lines so that baseline "
        "step variance can be measured reliably without interference from inline "
        "superscripts or subscripts in the same paragraph."
    )
    return DocumentManifest(
        doc_title="Mixed Headings and Inline Spans",
        default_lang="en",
        blocks=[
            HeadingNode(id="h1", level=1, spans=[TextSpan(text="Main Section Heading")]),
            HeadingNode(id="h2", level=2, spans=[TextSpan(text="Subsection Heading")]),
            ParagraphNode(
                id="p1",
                spans=[
                    TextSpan(text="Water is H"),
                    TextSpan(text="2", sub=True),
                    TextSpan(text="O, area is x"),
                    TextSpan(text="2", super=True),
                    TextSpan(text=". " + body),
                ],
            ),
        ],
    )


def _english_only_manifest() -> DocumentManifest:
    return DocumentManifest(
        doc_title="Simple English Document",
        default_lang="en",
        blocks=[
            ParagraphNode(
                id="p1",
                spans=[
                    TextSpan(
                        text=(
                            "This is a straightforward English paragraph with enough text "
                            "to span multiple lines cleanly under standard typography."
                        )
                    )
                ],
            )
        ],
    )


def test_tight_leading_telugu_conjunct_pdf_detects_ink_overlap(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    s3 = _make_s3(_telugu_conjunct_manifest(font_primary_te="Tiro Telugu"))
    out = renderer.render(
        s3,
        typography_profile=TypographyProfile(leading_em=0.10),
        proof_mode=True,
    )
    audit = audit_rendered_line_spacing(out.pdf_bytes)
    assert isinstance(audit, LineSpacingAudit)
    assert audit.ink_overlap_count > 0
    assert audit.tight_pairs > 0
    assert audit.min_ink_gap_px < 2.0


def test_clean_mixed_headings_sub_super_pdf_passes_audit(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    s3 = _make_s3(_mixed_headings_sub_super_manifest())
    out = renderer.render(
        s3,
        typography_profile="auto",
        proof_mode=True,
    )
    audit = audit_rendered_line_spacing(out.pdf_bytes)
    assert audit.mean_baseline_step_pt > 0.0
    assert audit.baseline_variance_pt < 0.5
    assert audit.ink_overlap_count == 0
    assert audit.min_ink_gap_px >= 2.0


def test_english_only_auto_uses_fast_path_single_compile(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    s3 = _make_s3(_english_only_manifest())
    with patch(
        "typst_renderer.audit_rendered_line_spacing",
        side_effect=AssertionError("Tier 2 audit should not run on English-only fast path"),
    ):
        out = renderer.render(s3, typography_profile="auto")
    assert out.compile_passes == 1
    assert out.line_spacing_audit is None


def test_proof_mode_and_dense_telugu_converge_within_three_passes(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )

    en_out = renderer.render(
        _make_s3(_english_only_manifest()),
        typography_profile="auto",
        proof_mode=True,
    )
    assert 1 <= en_out.compile_passes <= 3
    assert en_out.line_spacing_audit is not None
    assert en_out.line_spacing_audit["mean_baseline_step_pt"] > 0.0
    assert en_out.line_spacing_audit["baseline_variance_pt"] < 0.5
    assert en_out.line_spacing_audit["ink_overlap_count"] == 0

    te_out = renderer.render(
        _make_s3(_telugu_conjunct_manifest()),
        typography_profile="auto",
    )
    assert 1 <= te_out.compile_passes <= 3
    assert te_out.line_spacing_audit is not None
    assert te_out.line_spacing_audit["mean_baseline_step_pt"] > 0.0
    assert te_out.line_spacing_audit["baseline_variance_pt"] < 0.5
    assert te_out.line_spacing_audit["ink_overlap_count"] == 0


def test_loop_widens_by_0_05em_steps_when_tier2_reports_overlap(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    s3 = _make_s3(_telugu_conjunct_manifest())

    seen_leadings = []
    real_compiler = renderer.compiler

    class _CompilerSpy:
        def compile_with_warnings(self, **kwargs):
            import json as _json

            tp = _json.loads(kwargs["sys_inputs"]["typography_profile"])
            seen_leadings.append(tp["leading_em"])
            return real_compiler.compile_with_warnings(**kwargs)

        def query(self, **kwargs):
            return real_compiler.query(**kwargs)

    renderer.compiler = _CompilerSpy()  # type: ignore[assignment]

    fake_audits = [
        LineSpacingAudit(
            baseline_variance_pt=0.1,
            mean_baseline_step_pt=14.0,
            ink_overlap_count=2,
            min_ink_gap_px=0.0,
            tight_pairs=2,
        ),
        LineSpacingAudit(
            baseline_variance_pt=0.1,
            mean_baseline_step_pt=14.5,
            ink_overlap_count=1,
            min_ink_gap_px=1.0,
            tight_pairs=1,
        ),
        LineSpacingAudit(
            baseline_variance_pt=0.1,
            mean_baseline_step_pt=15.0,
            ink_overlap_count=0,
            min_ink_gap_px=4.0,
            tight_pairs=0,
        ),
    ]

    with patch("typst_renderer.audit_rendered_line_spacing", side_effect=fake_audits):
        out = renderer.render(s3, typography_profile="auto")

    assert out.compile_passes == 3
    assert len(seen_leadings) == 3
    assert seen_leadings[1] == pytest.approx(seen_leadings[0] + 0.05, abs=1e-4)
    assert seen_leadings[2] == pytest.approx(seen_leadings[1] + 0.05, abs=1e-4)


def test_leading_explicit_never_mutated_and_none_remains_byte_identical(tmp_path: Path) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    s3_te = _make_s3(_telugu_conjunct_manifest(font_primary_te="Tiro Telugu"))

    explicit_out = renderer.render(
        s3_te,
        typography_profile=TypographyProfile(leading_em=0.10),
        proof_mode=True,
    )
    assert explicit_out.compile_passes == 1
    assert explicit_out.line_spacing_audit is not None
    assert explicit_out.line_spacing_audit["ink_overlap_count"] > 0

    s3_en = _make_s3(_english_only_manifest())
    base_1 = renderer.render(s3_en, typography_profile=None)
    base_2 = renderer.render(s3_en, typography_profile=None, proof_mode=True)
    assert base_1.pdf_bytes == base_2.pdf_bytes
    assert base_1.compile_passes == 1
    assert base_1.line_spacing_audit is None


def test_multicolumn_bordered_table_and_multiparagraph_spacing_no_false_positives(
    tmp_path: Path,
) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    conjuncts = "ర్త్స్న్య క్ఖ జ్జ్వ క్కిం ప్ప క్ష త్ర జ్ఞ శ్రీకారము " * 3
    manifest = DocumentManifest(
        doc_title="Table and Multi-Paragraph Audit",
        default_lang="te",
        font_primary_te="Tiro Telugu",
        blocks=[
            ParagraphNode(id="p1", spans=[TextSpan(text=conjuncts)]),
            ParagraphNode(id="p2", spans=[TextSpan(text=conjuncts)]),
            TableNode(
                id="t1",
                headers=[
                    TableCell(spans=[TextSpan(text="పదం (Term)")], is_header=True),
                    TableCell(spans=[TextSpan(text="వివరణ (Description)")], is_header=True),
                    TableCell(spans=[TextSpan(text="సూచన")], is_header=True),
                ],
                rows=[
                    [
                        TableCell(spans=[TextSpan(text="ర్త్స్న్య")]),
                        TableCell(spans=[TextSpan(text="సంయుక్తాక్షర ఉదాహరణ")]),
                        TableCell(spans=[TextSpan(text="1")]),
                    ],
                    [
                        TableCell(spans=[TextSpan(text="జ్జ్వ")]),
                        TableCell(spans=[TextSpan(text="తెలుగు అక్షర క్రమం")]),
                        TableCell(spans=[TextSpan(text="2")]),
                    ],
                ],
                column_widths=[0.3, 0.5, 0.2],
            ),
        ],
    )
    out = renderer.render(
        _make_s3(manifest),
        typography_profile="auto",
        proof_mode=True,
    )
    assert out.compile_passes <= 3
    assert out.line_spacing_audit is not None
    assert out.line_spacing_audit["ink_overlap_count"] == 0
    assert out.line_spacing_audit["mean_baseline_step_pt"] > 0.0
    assert out.line_spacing_audit["baseline_variance_pt"] < 0.5


def test_a5_with_ade_plan_10pt_body_converges_single_pass(tmp_path: Path) -> None:
    from uape_layout.design_engine_tokens import build_design_plan, design_plan_to_layout_state

    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    manifest = _telugu_conjunct_manifest().model_copy(update={"page_preset": "a5"})
    plan = build_design_plan(manifest.blocks, page_preset="a5")
    layout_state = design_plan_to_layout_state(plan)

    out = renderer.render(
        _make_s3(manifest),
        layout_state=layout_state,
        typography_profile="auto",
        proof_mode=True,
    )
    assert out.compile_passes == 1
    assert out.line_spacing_audit is not None
    assert out.line_spacing_audit["tight_pairs"] == 0
    assert out.line_spacing_audit["ink_overlap_count"] == 0
    assert out.line_spacing_audit["mean_baseline_step_pt"] > 0.0


def test_mixed_8_5pt_and_11pt_does_not_false_positive_tight_pairs(tmp_path: Path) -> None:
    import typst

    typ_file = tmp_path / "mixed_sizes.typ"
    typ_file.write_text(
        """#set page(paper: "a4", margin: 20mm)
#set text(size: 11pt)
#set par(leading: 0.65em)
This is a body paragraph set at eleven points with enough words to wrap cleanly across three or more lines so that the body baseline step is measured reliably at roughly nineteen points.

#block[
  #set text(size: 8.5pt)
  #set par(leading: 0.55em)
  This is a smaller eight-point-five-pt caption or footnote block that also wraps onto multiple lines with its own natural baseline step well below the eleven-point body step.
]
""",
        encoding="utf-8",
    )
    pdf_bytes = typst.compile(
        str(typ_file),
        font_paths=[],
        ignore_system_fonts=True,
    )
    audit = audit_rendered_line_spacing(
        pdf_bytes,
        expected_step_pt=14.388,
        expected_size_pt=11.0,
    )
    assert audit.mean_baseline_step_pt > 13.0
    assert audit.tight_pairs == 0


def test_intrablock_box_jitter_raises_baseline_variance(tmp_path: Path) -> None:
    import typst

    typ_file = tmp_path / "jitter.typ"
    typ_file.write_text(
        """#set page(paper: "a4", margin: 20mm)
#set text(size: 18pt)
#set par(leading: 0.50em)
Line one of a single paragraph with normal baseline spacing before the inline box appears on line two. Line two continues with #box(height: 18pt)[tall] and more words on line three and line four at the end of the block so that multiple lines wrap cleanly.
""",
        encoding="utf-8",
    )
    pdf_bytes = typst.compile(
        str(typ_file),
        font_paths=[],
        ignore_system_fonts=True,
    )
    audit = audit_rendered_line_spacing(pdf_bytes)
    assert audit.baseline_variance_pt > 0.5


def test_tiro_telugu_simple_prose_triggers_tier2_unless_leading_explicit(
    tmp_path: Path,
) -> None:
    from uape_layout.typography import count_dense_telugu_conjuncts

    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    simple_te = (
        "తెలుగు భాష చాలా మధురమైనది. ఇది ఒక మంచి ఉదాహరణ. "
        "తెలుగు భాష చాలా మధురమైనది. ఇది ఒక మంచి ఉదాహరణ. "
        "తెలుగు భాష చాలా మధురమైనది. ఇది ఒక మంచి ఉదాహరణ."
    )
    manifest = DocumentManifest(
        doc_title="సరళ తెలుగు",
        default_lang="te",
        font_primary_te="Tiro Telugu",
        blocks=[ParagraphNode(id="p1", spans=[TextSpan(text=simple_te)])],
    )
    assert count_dense_telugu_conjuncts(manifest) == 0
    s3 = _make_s3(manifest)

    auto_out = renderer.render(s3, typography_profile="auto", proof_mode=False)
    assert auto_out.line_spacing_audit is not None

    explicit_out = renderer.render(
        s3,
        typography_profile=TypographyProfile(leading_em=0.80),
        proof_mode=False,
    )
    assert explicit_out.compile_passes == 1
    assert explicit_out.line_spacing_audit is None

    explicit_proof_out = renderer.render(
        s3,
        typography_profile=TypographyProfile(leading_em=0.80),
        proof_mode=True,
    )
    assert explicit_proof_out.compile_passes == 1
    assert explicit_proof_out.line_spacing_audit is not None


def test_high_leading_noto_sans_telugu_reports_positive_mean_step(
    tmp_path: Path,
) -> None:
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root",
        fail_on_warnings=True,
    )
    short_line = "తెలుగు భాష చాలా మధురమైనది."
    manifest = DocumentManifest(
        doc_title="High Leading Telugu",
        default_lang="te",
        font_primary_te="Noto Sans Telugu",
        blocks=[
            ParagraphNode(id="p1", spans=[TextSpan(text=short_line)]),
            ParagraphNode(id="p2", spans=[TextSpan(text=short_line)]),
            ParagraphNode(id="p3", spans=[TextSpan(text=short_line)]),
        ],
    )
    out = renderer.render(
        _make_s3(manifest),
        typography_profile=TypographyProfile(leading_em=1.30),
        proof_mode=True,
    )
    assert out.line_spacing_audit is not None
    assert out.line_spacing_audit["mean_baseline_step_pt"] > 0.0

