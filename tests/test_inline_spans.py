"""Tests for inline sub (~sub~), super (^super^), and underline (++underline++) spans."""

from __future__ import annotations

import hashlib
import json

from typst_renderer import TypstMasterRenderer
from uape_layout.content_wrapping import EXIT_ACCEPT, validate_text
from uape_layout.parsers.markdown_parser import (
    parse_markdown_to_ir,
    parse_markdown_to_manifest,
)
from uape_layout.schema import ParagraphNode, TextSpan
from uape_layout.stage3_processor import Stage3BatchResult


def test_text_span_backwards_compatibility_defaults() -> None:
    span = TextSpan(text="hi")
    assert span.sub is False
    assert span.super is False
    assert span.underline is False


def test_parse_markdown_inline_sub_super_underline() -> None:
    blocks = parse_markdown_to_ir(
        "Water is H~2~O, area is x^2^, and ++important++."
    )
    assert len(blocks) == 1
    para = blocks[0]
    assert isinstance(para, ParagraphNode)
    text_spans = [s for s in para.spans if isinstance(s, TextSpan)]

    sub_spans = [s for s in text_spans if s.sub]
    sup_spans = [s for s in text_spans if s.super]
    ul_spans = [s for s in text_spans if s.underline]
    normal_spans = [s for s in text_spans if not (s.sub or s.super or s.underline)]

    assert [s.text for s in sub_spans] == ["2"]
    assert all(not s.super and not s.underline for s in sub_spans)

    assert [s.text for s in sup_spans] == ["2"]
    assert all(not s.sub and not s.underline for s in sup_spans)

    assert [s.text for s in ul_spans] == ["important"]
    assert all(not s.sub and not s.super for s in ul_spans)

    assert normal_spans
    assert all(not s.sub and not s.super and not s.underline for s in normal_spans)


def test_telugu_inline_sub_super_underline_compiles_to_pdf(tmp_path) -> None:
    md = (
        "---\n"
        "document_title: Telugu Inline Spans\n"
        "language_mode: te-IN\n"
        "---\n\n"
        "తెలుగు~1~ మరియు పదం^2^ ++ముఖ్యం++\n"
    )
    manifest = parse_markdown_to_manifest(md)
    assert len(manifest.blocks) == 1
    para = manifest.blocks[0]
    assert isinstance(para, ParagraphNode)
    assert any(isinstance(s, TextSpan) and s.sub and s.text == "1" for s in para.spans)
    assert any(isinstance(s, TextSpan) and s.super and s.text == "2" for s in para.spans)
    assert any(isinstance(s, TextSpan) and s.underline and s.text == "ముఖ్యం" for s in para.spans)

    s3 = Stage3BatchResult(
        manifest=manifest, polygons_pt={}, figure_telemetry={}, diagnostics=[]
    )
    renderer = TypstMasterRenderer(
        typst_root_dir=tmp_path / "root", fail_on_warnings=True
    )
    out = renderer.render(s3, typography_profile="auto")
    assert out.pdf_bytes.startswith(b"%PDF-")


def test_cwc_validate_text_accepts_sub_super_underline() -> None:
    content = "Water is H~2~O, area is x^2^, and ++important++.\n"
    env = {
        "contract": "cwc",
        "contract_version": "1.0.0",
        "content_id": "inline-spans-test",
        "content_type": "section",
        "provenance": {
            "author": "external-llm@vendor.example",
            "model": "vendor-model-2026-11",
            "created_at": "2026-12-30T09:00:00Z",
        },
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "review_flags": [],
        "content": content,
    }
    result, code = validate_text(json.dumps(env, ensure_ascii=False))
    assert code == EXIT_ACCEPT, result


def test_underline_does_not_collide_with_plus_list_or_whitespace() -> None:
    from uape_layout.schema import ListNode

    blocks = parse_markdown_to_ir("+ item one\n+ item two\n\nEmpty ++   ++ stays text.")
    assert isinstance(blocks[0], ListNode)
    assert len(blocks[0].items) == 2
    para = blocks[1]
    assert isinstance(para, ParagraphNode)
    assert all(not s.underline for s in para.spans if isinstance(s, TextSpan))

