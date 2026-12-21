"""MVP 01 studio core tests — INV-017..INV-032 unit proofs.

Machine checks shared with the release gate live in
``uape_layout.studio.controls.check_control_coverage`` and the render/metadata
checkers; this file exercises each invariant's semantics, including negative
fixtures that must fail.
"""
from __future__ import annotations

import ast
import inspect
import json
import socket

import pytest

import uape_layout.studio.classify as classify_mod
from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.classify import classify_link
from uape_layout.studio.controls import (CONTROLS, NO_UI, check_control_coverage, control_by_path,
                                         schema_leaves)
from uape_layout.studio.metadata import (build_jsonld, build_og_tags, build_twitter_tags,
                                         check_doc_meta_sync, resolve_metadata, serp_preview,
                                         social_card_preview, validate, validate_structural)
from uape_layout.studio.render import (check_metadata_trace, check_render_trace,
                                       page_diagram_svg, preview_strip_svg,
                                       render_header_footer_trace)
from uape_layout.studio.state import (StudioState, apply_change, get_path, reset_section, set_path)


# ---------------------------------------------------------------- INV-018
def test_inv018_control_registry_matches_state_schema():
    assert check_control_coverage() == []  # no orphan controls, no orphan fields


def test_inv018_no_duplicate_control_paths():
    control_by_path()  # raises on duplicates


# ---------------------------------------------------------------- INV-021
def test_inv021_registry_defaults_match_state_defaults():
    state = StudioState()
    for c in CONTROLS:
        if not c.path or "[]" in c.path:
            continue
        if c.kind in ("action", "read_only") and c.default is None:
            continue
        if c.kind in ("list_editor", "table"):
            continue  # collection shape: covered by item controls + coverage check
        value = get_path(state, c.path)
        assert value == c.default, f"default mismatch for {c.control_id}: {value!r} != {c.default!r}"
    leaves = schema_leaves()
    for c in CONTROLS:
        if c.path and "[]" in c.path and c.path in leaves and c.kind != "action":
            assert leaves[c.path] == c.default, f"template default mismatch {c.control_id}"


def test_inv021_reset_writes_audited_reason():
    state = StudioState()
    state = apply_change(state, tab="page_setup", control="page.media", path="page.media", value="a5")
    state = reset_section(state, tab="page_setup", section="page", reason="operator reset")
    assert state.page.media == "a4"  # visible default restored
    record = state.audit.changes[-1]
    assert record["reason"] == "operator reset" and record["control"] == "reset.page"


# ---------------------------------------------------------------- INV-020
def test_inv020_every_change_audited_with_before_after():
    state = StudioState()
    for i, (path, value) in enumerate([("page.media", "a5"), ("seo.title", "Hello"),
                                       ("header.segments.0.text", "BrandX")], start=1):
        state = apply_change(state, tab="t", control=path, path=path, value=value)
        rec = state.audit.changes[-1]
        assert rec["sequence"] == i and rec["after"] == value and "before" in rec
    assert state.audit.sequence == 3


def test_inv020_no_write_without_record():
    state = StudioState()
    changed = apply_change(state, tab="t", control="c", path="page.media", value="a5")
    assert changed.audit.sequence == state.audit.sequence + 1
    # a no-op change writes nothing (and must not fabricate records)
    same = apply_change(changed, tab="t", control="c", path="page.media", value="a5")
    assert same.audit.sequence == changed.audit.sequence


# ---------------------------------------------------------------- INV-017
def test_inv017_reload_restores_every_control(tmp_path):
    adapter = OperatorStateAdapter(state_path=tmp_path / "state.json")
    adapter.set_control(tab="page_setup", control="page.media", path="page.media", value="a5")
    adapter.set_control(tab="seo", control="seo.title", path="seo.title", value="Doc")
    adapter.save_state()
    adapter2 = OperatorStateAdapter(state_path=tmp_path / "state.json")
    loaded = adapter2.load_state()
    assert loaded.canonical_json() == adapter.state.canonical_json()


# ---------------------------------------------------------------- INV-019
def test_inv019_deterministic_effect_and_no_clock():
    def derived():
        a = OperatorStateAdapter()
        a.set_control(tab="seo", control="seo.title", path="seo.title", value="Doc")
        return json.dumps(a.derive(document_title="Doc", current_url="https://x.example"), sort_keys=True)

    assert derived() == derived()
    # wall-clock is not an input: derive output keys are a fixed set
    out = OperatorStateAdapter().derive()
    assert set(out) == {"resolved", "fallback_records", "validation", "og_tags", "twitter_tags",
                        "jsonld", "serp_preview", "social_card_preview", "doc_metadata",
                        "header_trace", "footer_trace", "header_strip_svg", "footer_strip_svg"}


# ---------------------------------------------------------------- INV-022
def test_inv022_header_footer_formatting_pin_to_pin():
    state = StudioState()
    # every formatting dimension exists as a control
    paths = control_by_path()
    for suffix in ("enabled", "height", "background.color", "border.style", "border.width",
                   "border.color", "visibility.first_page_only", "visibility.pages", "segments",
                   "segments[].text", "segments[].tokens", "segments[].link.href", "segments[].align",
                   "segments[].font.family", "segments[].font.size", "segments[].font.weight",
                   "segments[].font.style", "segments[].color", "segments[].uppercase",
                   "segments[].letter_spacing"):
        assert f"header.{suffix}" in paths, suffix
        assert f"footer.{suffix}" in paths, suffix
    # re-render hash equality (deterministic)
    assert render_header_footer_trace(state, "header") == render_header_footer_trace(state, "header")
    changed = apply_change(state, tab="header", control="segments[].color",
                           path="header.segments.0.color", value="#ff0000")
    rows = render_header_footer_trace(changed, "header")
    assert any(r["value"] == "#ff0000" and r["trace"] == "header.segments.0.color" for r in rows)


# ---------------------------------------------------------------- INV-023
def test_inv023_classification_rules_table():
    cases = [
        (dict(href="https://shop.example/cart?ref=abc", anchor_text="Buy now"), "marketing"),
        (dict(href="https://subscribe.example.com/news", anchor_text="Subscribe"), "marketing"),
        (dict(href="https://discord.gg/invite123", anchor_text="Join"), "community"),
        (dict(href="https://chat.whatsapp.com/xyz", anchor_text="Group"), "community"),
        (dict(href="https://youtube.com/@channel", anchor_text="channel"), "community"),
        (dict(href="https://en.wikipedia.org/wiki/X", anchor_text="source"), "informational"),
        (dict(href="https://example.org/post", anchor_text="read more", rel="nofollow"), "informational"),
        (dict(href="https://mystery.example/", anchor_text="click"), "informational"),  # unclassified default
    ]
    for kwargs, expected in cases:
        assert classify_link(**kwargs)["hint"] == expected, kwargs


def test_inv023_no_network_during_classification(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("INV-023 violated: network access during classification")

    monkeypatch.setattr(socket, "socket", boom)          # auto-restored (was a leak)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    assert classify_link(href="https://discord.gg/x", anchor_text="join")["hint"] == "community"


def test_inv023_similarity_never_classifies():
    tree = ast.parse(inspect.getsource(classify_mod))
    imported = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            imported.add(n.module)
    assert not any("difflib" in name or "similarity" in name for name in imported)


def test_inv023_operator_override_recorded_and_wins():
    out = classify_link(href="https://discord.gg/x", anchor_text="join", operator_override="marketing")
    assert out["hint"] == "marketing" and out["operator"] == "marketing"
    assert any(s.startswith("operator-override") for s in out["signals"])
    with pytest.raises(ValueError):
        classify_link(href="x", operator_override="bogus")


# ---------------------------------------------------------------- INV-024/025
def test_inv024_candidates_operator_gated_rejection_recorded():
    adapter = OperatorStateAdapter()
    adapter.ingest_extraction([
        {"href": "https://shop.example/offer", "anchor_text": "Offer", "source": "import:anchor:1",
         "rel": "sponsored", "position": "in-content-cta"},
        {"href": "https://discord.gg/x", "anchor_text": "Join", "source": "import:anchor:2"},
    ])
    cands = adapter.list_candidates()
    assert all(c["state"] == "candidate" for c in cands["marketing"] + cands["community"])
    # accept requires an explicit operator action (audited)
    m0 = adapter.state.marketing.candidates[0]
    adapter.state = apply_change(adapter.state, tab="marketing",
                                 control="marketing.candidates[].state",
                                 path="marketing.candidates.0.state", value="accepted")
    assert adapter.state.marketing.candidates[0].state == "accepted"
    assert adapter.state.audit.changes[-1]["before"] == "candidate"
    # rejection is recorded, not deleted
    adapter.state = apply_change(adapter.state, tab="community",
                                 control="community.candidates[].state",
                                 path="community.candidates.0.state", value="rejected")
    assert adapter.state.community.candidates[0].state == "rejected"
    assert len(adapter.state.community.candidates) == 1  # still present


def test_inv025_picker_shows_accepted_only_manual_audited():
    adapter = OperatorStateAdapter()
    adapter.ingest_extraction([
        {"href": "https://community.example/join", "anchor_text": "Join", "source": "import:anchor:1"},
    ])
    assert adapter.accepted_links() == []  # candidate must not appear
    adapter.state = apply_change(adapter.state, tab="community",
                                 control="community.candidates[].state",
                                 path="community.candidates.0.state", value="accepted")
    accepted = adapter.accepted_links()
    assert len(accepted) == 1 and accepted[0]["href"] == "https://community.example/join"
    # manual URL entry is a recorded operator action
    adapter.set_control(tab="header", control="segments[].link.href",
                        path="header.segments.0.link.href", value="https://manual.example")
    assert adapter.state.audit.changes[-1]["after"] == "https://manual.example"


# ---------------------------------------------------------------- INV-026
def test_inv026_no_hidden_content_in_header_footer():
    for part in ("header", "footer"):
        assert check_render_trace(StudioState(), part) == []
        rows = render_header_footer_trace(StudioState(), part)
        assert rows and all(r["trace"] for r in rows)


# ---------------------------------------------------------------- INV-027
def test_inv027_seo_validation_boundaries():
    base = StudioState()
    s = set_path(base, "seo.title", "x" * 61)
    rep = validate(s)
    assert any(w["field"] == "seo.title" for w in rep.warnings) and not rep.errors
    s = set_path(base, "seo.title", "x" * 71)
    assert any(e["field"] == "seo.title" for e in validate(s).errors)
    s = set_path(base, "seo.description", "d" * 161)
    assert any(w["field"] == "seo.description" for w in validate(s).warnings)
    s = set_path(base, "seo.canonical_url", "https://x.example/a?b=1")
    assert any(e["field"] == "seo.canonical_url" for e in validate(s).errors)
    s = set_path(base, "schema.date_published", "2026-02-01")
    s = set_path(s, "schema.date_modified", "2026-01-01")
    assert any(e["field"] == "schema.date_published" for e in validate(s).errors)
    s = set_path(base, "social.twitter.site", "handle")
    assert any(e["field"] == "social.twitter.site" for e in validate(s).errors)


# ---------------------------------------------------------------- INV-028/030
def test_inv028_fallback_recorded_no_silent_fallback():
    state = StudioState()
    resolved, records = resolve_metadata(state, document_title="Doc Title", excerpt="Excerpt here")
    fields_with_records = {r.field for r in records}
    assert resolved["seo.title"] == "Doc Title"
    assert "seo.title" in fields_with_records  # recorded, not silent
    assert resolved["social.og.title"] == "Doc Title" and "social.og.title" in fields_with_records
    assert resolved["schema.headline"] == "Doc Title" and "schema.headline" in fields_with_records
    assert resolved["doc_meta.title"] == "Doc Title" and "doc_meta.title" in fields_with_records
    # negative: a fallback-shaped resolution without a record must be detected
    broken = [r for r in records if r.field != "doc_meta.title"]
    problems = check_doc_meta_sync(state, resolved, broken)
    assert any("doc_meta.title" in p for p in problems)


def test_inv030_doc_meta_sync_no_divergence():
    state = StudioState()
    resolved, records = resolve_metadata(state, document_title="Doc", excerpt="e")
    assert check_doc_meta_sync(state, resolved, records) == []
    explicit = set_path(state, "doc_meta.title", "Other")
    resolved2, records2 = resolve_metadata(explicit, document_title="Doc", excerpt="e")
    assert resolved2["doc_meta.title"] == "Other"  # explicit wins
    assert check_doc_meta_sync(explicit, resolved2, records2) == []


# ---------------------------------------------------------------- INV-029/031
def test_inv029_structural_validity_and_negatives():
    state = set_path(StudioState(), "schema.date_published", "2026-01-02")
    resolved, _ = resolve_metadata(state, document_title="D", excerpt="e", current_url="https://x.example")
    assert validate_structural(resolved) == []
    og = build_og_tags(resolved)
    assert len([t for t in og if t[0] in ("og:title", "og:description", "og:image", "og:url")]) == 4
    assert len(build_twitter_tags(resolved)) == 6
    jl = build_jsonld(resolved)
    assert jl["@type"] == "BlogPosting" and "author" in jl and "publisher" in jl
    bad = dict(resolved, **{"schema.date_published": "2026-03-01"})
    bad["schema.date_modified"] = "2026-01-01"
    assert validate_structural(bad) != []
    bad2 = dict(resolved, **{"social.twitter.card": "bogus"})
    assert validate_structural(bad2) != []


def test_inv031_no_hidden_metadata():
    adapter = OperatorStateAdapter()
    out = adapter.derive(document_title="Doc", excerpt="x", current_url="https://x.example")
    problems = check_metadata_trace(out["resolved"], out["doc_metadata"], out["og_tags"], out["twitter_tags"])
    assert problems == []
    assert all(t[2].startswith("social.") for t in out["og_tags"] + out["twitter_tags"])


# ---------------------------------------------------------------- INV-032
def test_inv032_previews_reflect_resolved_values():
    state = set_path(StudioState(), "seo.description", "d" * 170)  # triggers truncation in SERP
    resolved, _ = resolve_metadata(state, document_title="Doc Title", excerpt="fallback excerpt")
    sp = serp_preview(resolved)
    assert sp["title"] == resolved["seo.title"]  # resolved, not raw input
    assert sp["description"].endswith("...") and len(sp["description"]) == 160
    card = social_card_preview(resolved)
    assert card["title"] == resolved["social.og.title"] == "Doc Title"  # og fell back to seo->doc title
    assert card["image"] == (resolved["social.og.image"] or "")


# ---------------------------------------------------------------- previews
def test_previews_render_without_compile():
    svg = preview_strip_svg(StudioState(), "header")
    assert svg.startswith("<svg")
    dia = page_diagram_svg(StudioState())
    assert dia.startswith("<svg") and "a4" in dia
