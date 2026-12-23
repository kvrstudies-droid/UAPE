"""Wave 1 P0 security, correctness, and FA-1.0.0 engine-contract regression tests."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from uape_layout.font_assurance import FONTS_DIR
from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.registry import COMMUNITY_PLATFORMS, FUNNEL_STAGES
from uape_layout.studio.state import Utm, set_path


def test_html_export_escapes_jsonld_script_breakout_and_lang() -> None:
    import studio_app

    adapter = OperatorStateAdapter()
    adapter.state = set_path(adapter.state, "seo.lang", 'en" onload="alert(1)')
    out = adapter.derive(
        document_title='Hello </script><script>alert("xss")</script>',
        excerpt="Desc </SCRIPT>",
        current_url="https://example.invalid/doc",
    )
    html_doc = studio_app.build_html_export(out)
    assert "</script><script>" not in html_doc.lower()
    assert "<\\/script>" in html_doc.lower()
    assert 'lang="en&quot; onload=&quot;alert(1)"' in html_doc


def test_compile_typst_pdf_enforces_fa_contract_and_pdfa(tmp_path: Path) -> None:
    from uape_layout.studio.render import compile_typst_pdf, emit_typst_source
    from uape_layout.studio.state import StudioState

    state = StudioState()
    resolved = {
        "doc_meta.title": "FA Contract Test",
        "doc_meta.authors": ["Author"],
        "doc_meta.keywords": ["test"],
        "doc_meta.date": "",
        "seo.description": "Deterministic compile check.",
    }
    typ_path = tmp_path / "doc.typ"
    typ_path.write_text(emit_typst_source(state, resolved), encoding="utf-8")

    # Verify exact kwargs passed to typst.compile (no silent omission).
    # The stub is not a real PDF, so the BleedBox post-processor is stubbed too;
    # the unmocked compile below exercises the real one.
    with patch("typst.compile", return_value=b"%PDF-mock") as mock_compile, patch(
        "uape_layout.pdf_bleedbox.insert_bleedbox", side_effect=lambda pdf: pdf
    ):
        compile_typst_pdf(typ_path, pdfa=False)
        _, kwargs = mock_compile.call_args
        assert kwargs["ignore_system_fonts"] is True
        assert kwargs["font_paths"] == [str(FONTS_DIR.resolve())]
        assert "pdf_standards" not in kwargs

        compile_typst_pdf(typ_path, pdfa=True)
        _, kwargs_pdfa = mock_compile.call_args
        assert kwargs_pdfa["ignore_system_fonts"] is True
        assert kwargs_pdfa["font_paths"] == [str(FONTS_DIR.resolve())]
        assert kwargs_pdfa["pdf_standards"] == ["a-2u"]

    # Smoke check only: verifies compiler accepts pdf_standards=["a-2u"] (not veraPDF conformance).
    real_pdf = compile_typst_pdf(typ_path, pdfa=True)
    assert real_pdf[:4] == b"%PDF"
    assert b"/BleedBox" in real_pdf


def test_build_utm_url_encodes_values_and_preserves_fragment() -> None:
    import studio_app

    utm = Utm(source="news letter", medium="a&b", campaign="launch#1", content="hi there")
    url = studio_app.build_utm_url("https://example.org/page?ref=1#section", utm)
    assert url.endswith("#section")
    assert "ref=1" in url
    assert "utm_source=news+letter" in url or "utm_source=news%20letter" in url
    assert "utm_medium=a%26b" in url
    assert "utm_campaign=launch%231" in url
    assert url.count("#") == 1


def test_resolve_export_target_optional_allowed_root(tmp_path: Path) -> None:
    from uape_layout.studio.render import resolve_export_target

    allowed = tmp_path / "exports"
    allowed.mkdir()
    ok = resolve_export_target(str(allowed), "out.pdf", allowed_root=allowed)
    assert ok == (allowed / "out.pdf").resolve()

    with pytest.raises(ValueError, match="allowed export directory"):
        resolve_export_target(str(tmp_path / "outside"), "out.pdf", allowed_root=allowed)

    for bad_name in (".", ".."):
        with pytest.raises(ValueError, match="plain name"):
            resolve_export_target(str(allowed / "sub"), bad_name, allowed_root=allowed)

    # Backward compatible when allowed_root is omitted.
    custom = resolve_export_target(str(tmp_path / "custom"), "out.pdf")
    assert custom == tmp_path / "custom" / "out.pdf"


def test_evidence_path_unique_per_idempotency_key(tmp_path: Path) -> None:
    import studio_app

    p1 = studio_app.evidence_path_for(tmp_path, "idem-aaaa1111bbbb2222")
    p2 = studio_app.evidence_path_for(tmp_path, "idem-cccc3333dddd4444")
    assert p1 != p2
    assert p1.name == "evidence-idem-aaaa1111bbbb2222.json"
    assert p2.name == "evidence-idem-cccc3333dddd4444.json"


def test_append_keyword_reads_live_state(tmp_path: Path) -> None:
    import studio_app

    studio = studio_app.StudioUI(adapter=OperatorStateAdapter(state_path=tmp_path / "s.json"))
    assert studio.state.seo.keywords == []
    studio.append_keyword()
    assert len(studio.state.seo.keywords) == 1
    studio.append_keyword()
    assert len(studio.state.seo.keywords) == 2


def test_community_tab_uses_registry_platform_options_inv039() -> None:
    import studio_app

    assert studio_app.link_candidate_select_options("marketing") == list(FUNNEL_STAGES)
    assert studio_app.link_candidate_select_options("community") == list(COMMUNITY_PLATFORMS)
    assert "other" in studio_app.link_candidate_select_options("community")
