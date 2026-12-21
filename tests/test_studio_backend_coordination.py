"""P5 tests — cross-tab coordination + backend: draft/commit rollback, template
layering (INV-042), GeometryChanged staleness, PDF boxes, compile-error mapping,
and the INV-040/039 rule+naming registries."""
from __future__ import annotations

import pytest

pytest.importorskip("nicegui")

import studio_app
from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.metadata import build_jsonld
from uape_layout.studio.render import map_compile_error, pdf_boxes
from uape_layout.studio.state import StudioState, apply_change, get_path
from uape_layout.studio.validation import NAMED_RULES, named_rule_problems


def _studio(tmp_path):
    return studio_app.StudioUI(adapter=OperatorStateAdapter(state_path=tmp_path / "s.json"))


# ------------------------------------------------------- draft/commit rollback
def test_write_rolls_back_on_failure(tmp_path, capsys):
    s = _studio(tmp_path)
    before = s.state.canonical_json()

    def boom(*a, **k):
        raise OSError("disk full")

    s.adapter.save_state = boom
    s.write("page_setup", "page.media", "page.media", "a5")  # must not crash, must not stick
    assert s.state.canonical_json() == before  # draft never entered the real state
    assert "rolled back" in capsys.readouterr().err


def test_geometry_change_marks_preview_stale(tmp_path):
    s = _studio(tmp_path)
    assert s.state.preview.stale is False
    s.write("page_setup", "page.margin.top", "page.margin.top", {"value": 3.0, "unit": "cm"})
    assert s.state.preview.stale is True  # GeometryChanged
    s.write("preview", "preview.refresh", "preview.stale", False)  # compile/refresh clears
    assert s.state.preview.stale is False


def test_non_geometry_write_does_not_mark_stale(tmp_path):
    s = _studio(tmp_path)
    s.write("seo", "seo.title", "seo.title", "Hello")
    assert s.state.preview.stale is False


# ------------------------------------------------------- template layering
def test_template_overrides_typed_leaves():
    a = OperatorStateAdapter()
    assert OperatorStateAdapter.template_overridden_fields(a.state) == []
    a.set_control(tab="page_setup", control="page.margin.top", path="page.margin.top",
                  value={"value": 4.0, "unit": "cm"})
    assert "page.margin.top" in OperatorStateAdapter.template_overridden_fields(a.state)


def test_reset_to_template_records_audit(tmp_path):
    s = _studio(tmp_path)
    s.write("page_setup", "page.margin.top", "page.margin.top", {"value": 4.0, "unit": "cm"})
    s.write("page_setup", "page_setup.reset", "page", {"_reset": True})
    s.write("page_setup", "template.overridden_fields", "template.overridden_fields", [])
    seq = [c for c in s.state.audit.changes if c["control"] == "reset.page"]
    assert seq and seq[-1]["reason"] == "operator reset via UI"  # audited reset


# ------------------------------------------------------- PDF boxes
def test_pdf_boxes_from_typed_geometry():
    boxes = pdf_boxes(StudioState())
    assert boxes["mediabox_mm"] == [210.0, 297.0]
    assert boxes["trimbox_mm"] == [210.0, 297.0]
    assert boxes["bleedbox_mm"] == [210.0, 297.0]  # no bleed -> trim == bleed box
    s = StudioState()
    for side in ("top", "bottom", "inside", "outside"):
        s = apply_change(s, tab="page_setup", control=f"page.bleed.{side}",
                         path=f"page.bleed.{side}", value={"value": 3.175, "unit": "mm"})
    b2 = pdf_boxes(s)
    assert b2["bleedbox_mm"] == [216.35, 303.35]
    assert b2["mediabox_mm"] == [210.0, 297.0]  # media unchanged by bleed


# ------------------------------------------------------- compile-error mapping
def test_map_compile_error_bounded_and_hinted():
    src = "\n".join(["#let doc-title = \"t\"", "#set page(paper: \"a4\")", "#set text(size: 11pt)"])
    mapped = map_compile_error("error: unclosed delimiter\n  ┌─ :2:10\nTraceback ...", src)
    assert mapped["control"].startswith("page.")
    assert len(mapped["message"]) <= 200 and "Traceback" not in mapped["message"]


# ------------------------------------------------------- registries
def test_named_rules_complete():
    assert named_rule_problems() == []
    assert len(NAMED_RULES) >= 27


def test_schema_type_lowercase_state_casing_at_emission():
    from uape_layout.studio.metadata import resolve_metadata

    resolved, _ = resolve_metadata(StudioState(), document_title="D", excerpt="e",
                                   current_url="https://x.example")
    assert resolved["schema.type"] == "blog_posting"  # lowercase in state
    jl = build_jsonld(resolved)
    assert jl["@type"] == "BlogPosting"  # schema.org casing at emission only
