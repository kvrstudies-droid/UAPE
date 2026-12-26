"""MVP 02 studio tests — import pipeline (gap 1), mixed-script typography
(gap 2), registry-driven font/template pickers (gaps 3-4): INV-033..INV-036
unit proofs.  Machine checks shared with the release gate live in
``uape_layout.studio.checks.run_all``; this file exercises semantics plus
negative fixtures that must fail."""
from __future__ import annotations

import json

import pytest

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.controls import CONTROLS
from uape_layout.studio.import_pipeline import (ALLOWED_FORMATS, MAX_SOURCE_SIZE,
                                                check_sandbox_policy, run_import, validate_source)
from uape_layout.studio.registry import (list_font_families, list_fonts, list_templates,
                                         registry_options, script_warnings)
from uape_layout.studio.state import StudioState, apply_change, get_path


GOOD_MD = "# T\n\n[Buy](https://shop.example/offer) and [chat](https://discord.gg/x).\n\n```python\nprint(1)\n```\n"


# ---------------------------------------------------------------- file validation
def test_format_allowlist_is_declared_and_enforced():
    assert ALLOWED_FORMATS == ("md", "typst", "html", "json", "docx", "csv", "xlsx")
    ok, rejections = validate_source({"name": "a.md", "content": "x"})
    assert ok is not None and rejections == []
    for name in ("a.txt", "a.exe", "a"):
        norm, rejections = validate_source({"name": name, "content": "x"})
        assert norm is None and "allowlist" in rejections[0].reason


def test_size_limit_10mb():
    assert MAX_SOURCE_SIZE == 10 * 1024 * 1024
    norm, rejections = validate_source({"name": "big.md", "data": b"a" * (MAX_SOURCE_SIZE + 1)})
    assert norm is None and "MAX_SOURCE_SIZE" in rejections[0].reason


def test_binary_and_non_utf8_rejected():
    norm, rejections = validate_source({"name": "b.md", "data": b"ab\x00cd"})
    assert norm is None and "binary" in rejections[0].reason
    norm, rejections = validate_source({"name": "b.md", "data": b"\xff\xfe hello"})
    assert norm is None and "UTF-8" in rejections[0].reason


def test_filename_policy_traversal_absolute_symlink(tmp_path):
    norm, rejections = validate_source({"name": "../evil.md", "content": "x"})
    assert norm is None and ".." in rejections[0].reason
    norm, rejections = validate_source({"name": "/etc/passwd.md", "content": "x"})
    assert norm is None and "absolute" in rejections[0].reason
    target = tmp_path / "real.md"
    target.write_text("x", encoding="utf-8")
    link = tmp_path / "link.md"
    link.symlink_to(target)
    norm, rejections = validate_source({"path": str(link)})
    assert norm is None and "symlink" in rejections[0].reason


# ---------------------------------------------------------------- AST guard (step 2)
def test_ast_guard_failure_recorded_with_block():
    rep = run_import([{"name": "x.md", "content": "```python\nimport os\nos.system('rm -rf /')\n```\n"}])
    assert rep.status == "degraded"
    assert rep.errors and rep.errors[0].file == "x.md" and "ast_guard" in rep.errors[0].reason
    assert rep.errors[0].block is not None


def test_ast_guard_cleans_good_fence():
    rep = run_import([{"name": "x.md", "content": GOOD_MD}])
    assert rep.status == "clean" and rep.files[0].fences_guarded == 1


# ---------------------------------------------------------------- links + spine
def test_scheme_allowlist_rejections_recorded_never_silent():
    rep = run_import([{"name": "x.md", "content": "[a](javascript:alert(1)) [b](ftp://f) [c](https://ok.example)\n"}])
    assert rep.status == "degraded"
    assert len(rep.rejections) == 2  # both bad schemes recorded
    assert len(rep.extracted_links) == 1  # good scheme kept
    assert rep.extracted_links[0]["href"] == "https://ok.example"


def test_configured_scheme_subset_rejects_and_records():
    rep = run_import([{"name": "x.md", "content": "[m](mailto:a@b.c) [h](https://ok.example)\n"}],
                     schemes=["https"])
    assert len(rep.extracted_links) == 1
    assert any("mailto" in r.reason for r in rep.rejections)


# ---------------------------------------------------------------- collisions/duplicates
def test_collision_and_duplicate_reports():
    src = "```python fig-id=plot\nprint(1)\n```\n\n```python fig-id=plot\nprint(2)\n```\n\n```python fig-id=plot\nprint(1)\n```\n"
    rep = run_import([{"name": "x.md", "content": src}])
    assert rep.collision_report  # name collision -> suffix resolution recorded
    assert rep.duplicate_report  # identical (lang, body) -> duplicate candidate recorded


def test_reimport_determinism():
    a = run_import([{"name": "x.md", "content": GOOD_MD}]).model_dump()
    b = run_import([{"name": "x.md", "content": GOOD_MD}]).model_dump()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# ---------------------------------------------------------------- sandbox policy (step 7)
def test_sandbox_policy_row_always_recorded():
    row = check_sandbox_policy()
    assert set(row) == {"configured", "bwrap", "prlimit", "detail"}
    assert row["configured"] == (row["bwrap"] and row["prlimit"])


# ---------------------------------------------------------------- INV-033
def test_inv033_every_source_has_a_recorded_row_failures_never_dropped():
    rep = run_import([
        {"name": "good.md", "content": GOOD_MD},
        {"name": "bad.md", "content": "[x](javascript:x)\n"},
        {"name": "evil.bin", "data": b"\x00"},
    ])
    assert {f.file for f in rep.files} == {"good.md", "bad.md", "evil.bin"}
    assert rep.status == "degraded"  # never silently clean
    assert {r.file for r in rep.rejections} >= {"bad.md", "evil.bin"}
    assert {f.file: f.status for f in rep.files}["good.md"] == "clean"


# ---------------------------------------------------------------- INV-034
def test_inv034_link_spine_end_to_end():
    a = OperatorStateAdapter()
    a.set_control(tab="import", control="import.sources", path="import.sources",
                  value=[{"name": "fixture.md",
                          "content": "[Subscribe](https://newsletter.example/join) [Chat](https://discord.gg/abc)\n"}])
    rep = a.run_import()
    assert rep["status"] == "clean"
    m, c = a.state.marketing.candidates, a.state.community.candidates
    assert len(m) == 1 and len(c) == 1
    assert all(x.state == "candidate" for x in m + c)  # operator decision mandatory
    assert a.accepted_links() == []
    a.state = apply_change(a.state, tab="marketing", control="marketing.candidates[].state",
                           path="marketing.candidates.0.state", value="accepted")
    picker = a.accepted_links()
    assert [p["id"] for p in picker] == [m[0].id]  # accepted only
    assert a.run_import()["status"] == "clean"  # re-import deterministic + still clean


# ---------------------------------------------------------------- INV-035
def test_inv035_missing_font_warns_covered_never_warns():
    assert script_warnings(["te"], ["Libertinus Serif"])  # no Telugu font -> warn
    assert not script_warnings(["te"], ["Noto Sans Telugu"])  # covered -> silent
    assert not script_warnings([], ["Libertinus Serif"])  # nothing declared -> silent
    assert script_warnings(["ta"], ["Libertinus Serif", "Noto Sans Telugu"])  # Tamil still missing


def test_inv035_font_registry_exposes_scripts():
    for row in list_fonts():
        assert row.scripts, f"{row.family} must expose scripts[]"
        assert row.license and row.family
    families = list_font_families()
    assert "Noto Sans Telugu" in families and "Libertinus Serif" in families


def test_inv035_adapter_warn_surface():
    a = OperatorStateAdapter()
    a.state = apply_change(a.state, tab="page_setup", control="typography.font_stack",
                           path="typography.font_stack", value=["Libertinus Serif"])
    a.state = apply_change(a.state, tab="page_setup", control="typography.lang_extras",
                           path="typography.lang_extras", value=["te"])
    assert a.typography_warnings()  # te declared, Latin-only stack -> warn
    a.state = apply_change(a.state, tab="page_setup", control="typography.font_stack",
                           path="typography.font_stack", value=["Noto Sans Telugu"])
    assert a.typography_warnings() == []  # covered -> silent (warn-only, never blocks)


# ---------------------------------------------------------------- INV-036
def test_inv036_every_select_control_options_equal_registry_call():
    selects = [c for c in CONTROLS if c.kind in ("select", "multiselect")]
    assert selects
    for c in selects:
        assert tuple(c.options) == tuple(registry_options(c.control_id)), c.control_id


def test_inv036_font_and_template_pickers_query_registries():
    a = OperatorStateAdapter()
    font_rows = [r["family"] for r in a.list_fonts()]
    assert font_rows == list(registry_options("typography.font.family"))
    assert font_rows == list(registry_options("typography.font_stack"))
    assert font_rows == list(registry_options("header.segments[].font.family"))
    assert font_rows == list(registry_options("footer.segments[].font.family"))
    tpl_rows = [t["id"] for t in a.list_templates()]
    assert tpl_rows == list(registry_options("template.id"))
    assert "current" in tpl_rows and "master" in tpl_rows  # current exists AND is not alone
    for t in a.list_templates():
        assert set(t) >= {"id", "version", "label"}


# ---------------------------------------------------------------- typography schema (gap 2)
def test_typography_schema_mixed_script_fields():
    t = StudioState().typography
    assert t.lang == "en" and t.lang_extras == [] and t.font_stack  # primary kept + new fields
    s = apply_change(StudioState(), tab="page_setup", control="typography.lang_extras",
                     path="typography.lang_extras", value=["te"])
    s = apply_change(s, tab="page_setup", control="typography.font_stack",
                     path="typography.font_stack", value=["Libertinus Serif", "Noto Sans Telugu"])
    assert get_path(s, "typography.lang_extras") == ["te"]
    reloaded = StudioState.model_validate(json.loads(s.model_dump_json(by_alias=True)))
    assert reloaded.canonical_json() == s.canonical_json()  # round-trip (INV-017 shape)


def test_typst_emission_mixed_script():
    from uape_layout.studio.render import emit_typst_source

    s = StudioState()
    s = apply_change(s, tab="page_setup", control="typography.lang_extras",
                     path="typography.lang_extras", value=["te"])
    s = apply_change(s, tab="page_setup", control="typography.font_stack",
                     path="typography.font_stack", value=["Libertinus Serif", "Noto Sans Telugu"])
    out = emit_typst_source(s, {"doc_meta.title": "T", "doc_meta.authors": [],
                                "doc_meta.keywords": [], "doc_meta.date": None,
                                "seo.description": ""})
    line = [l for l in out.splitlines() if l.startswith("#set text")][0]
    assert '#set text(font: ("Libertinus Serif", "Noto Sans Telugu"), size: 11pt, lang: "en")' == line


# ================================================================ fix round: 4 reported defects
def test_fix_wrapping_schema_evaluation_rejects_non_envelope():
    rep = run_import([{"name": "x.json", "content": '{"hello": "world"}'}])
    assert any("wrapping schema" in e.reason for e in rep.errors)
    assert rep.status == "degraded"
    assert rep.checks_run.get("schema") == 1


def test_fix_wrapping_schema_accepts_valid_envelope(tmp_path):
    from pathlib import Path

    text = Path("contracts/examples/valid-minimal.json").read_text(encoding="utf-8")
    rep = run_import([{"name": "env.json", "content": text}])
    assert not [e for e in rep.errors if "wrapping schema" in e.reason]
    assert rep.status == "clean"


def test_fix_front_matter_sanitization_recorded():
    rep = run_import([{"name": "x.md", "content": "---\ntitle: ok\nhidden_instruction: evil\n---\n# T\n"}])
    assert any("front-matter" in r.reason and "hidden_instruction" in r.reason for r in rep.rejections)
    assert rep.status == "degraded"
    assert rep.checks_run.get("sanitization", 0) >= 1


def test_fix_check_categories_all_executed():
    rep = run_import([{"name": "x.md", "content": GOOD_MD}])
    for cat in ("validation", "sanitization", "security"):
        assert rep.checks_run.get(cat, 0) >= 1, cat
    assert rep.checks_run.get("syntax", 0) >= 1  # the python fence was AST-checked


def test_fix_tab_list_navigation_button_ops():
    from uape_layout.studio.controls import tab_list_op

    rows = tab_list_op([], 0, "add")
    assert rows == [{"name": "nav-1", "type": "custom", "value": "", "enabled": True}]
    rows = tab_list_op(rows, 0, "add")
    rows[1]["name"] = "nav-2"
    rows = tab_list_op(rows, 1, "up")
    assert rows[0]["name"] == "nav-2" and rows[1]["name"] == "nav-1"
    rows = tab_list_op(rows, 0, "remove")
    assert len(rows) == 1 and rows[0]["name"] == "nav-1"


def test_fix_export_target_prompt_resolution():
    from uape_layout.studio.render import resolve_export_target

    assert resolve_export_target("studio-exports", "report.pdf").as_posix() == "studio-exports/report.pdf"
    assert resolve_export_target("/tmp/out", "a.html").as_posix() == "/tmp/out/a.html"
    for bad_dir, bad_name in [("", "x.pdf"), ("out", ""), ("out", ".."), ("out", "a/b.pdf"), ("out", "../x.pdf")]:
        with pytest.raises(ValueError):
            resolve_export_target(bad_dir, bad_name)


def test_fix_source_delete_is_audited_list_write():
    a = OperatorStateAdapter()
    a.set_control(tab="import", control="import.sources", path="import.sources",
                  value=[{"name": "one.md", "content": "x"}, {"name": "two.md", "content": "y"}])
    remaining = [dict(s) for i, s in enumerate(a.state.import_.sources) if i != 0]
    a.state = apply_change(a.state, tab="import", control="import.sources",
                           path="import.sources", value=remaining)
    assert [s["name"] for s in a.state.import_.sources] == ["two.md"]
    assert a.state.audit.changes[-1]["before"][0]["name"] == "one.md"  # deletion recorded (INV-006/020)
