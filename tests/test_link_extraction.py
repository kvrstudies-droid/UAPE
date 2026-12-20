"""PR-B tests: link extraction + provenance — scheme allowlist, no-fetch,
candidate state (INV-007), duplicate/near-duplicate records, determinism.

The no-network test (INV-008) actively breaks sockets before extraction.
"""
from __future__ import annotations

import socket

import pytest

from uape_layout.link_extraction import (
    ALLOWED_SCHEMES,
    FORBIDDEN_NETWORK_MODULES,
    attribution_surface,
    extract_links_from_manifest,
    normalize_url,
    published_links,
)
from uape_layout.schema import DocumentManifest, HeadingNode, ParagraphNode, TextSpan

SRC = "src_bbbbbbbbbbbb"


def _manifest(*paragraphs):
    blocks = [HeadingNode(id="h1", level=1, spans=[TextSpan(text="T")])]
    for i, spans in enumerate(paragraphs):
        blocks.append(ParagraphNode(id=f"p{i:04d}", spans=list(spans)))
    return DocumentManifest(blocks=blocks)


def _span(text, link):
    return TextSpan(text=text, link=link)


def test_extracted_links_are_all_candidates_inv007():
    m = _manifest([_span("site", "https://example.com/a")])
    state = extract_links_from_manifest(m, SRC)
    assert len(state.candidates) == 1
    assert state.candidates[0].status == "candidate"  # rule 4: never auto-accepted
    assert state.candidates[0].provenance.source_id == SRC
    assert state.candidates[0].provenance.block_id == "p0000"
    assert state.candidates[0].provenance.anchor_text == "site"


def test_scheme_allowlist_and_recorded_rejections_inv008():
    good = ["https://example.com", "http://example.org", "mailto:a@b.c", "tel:+1-555-0100"]
    bad = ["javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "ftp://x/y", "vbscript:x"]
    m = _manifest([_span(f"l{i}", u) for i, u in enumerate(good + bad)])
    state = extract_links_from_manifest(m, SRC)
    assert [c.url for c in state.candidates] == good
    assert all(c.scheme in ALLOWED_SCHEMES for c in state.candidates)
    removals = [r for r in state.records if r.kind == "removal"]
    assert len(removals) == len(bad)  # INV-006: every rejected link recorded
    assert all(r.status == "candidate" for r in removals)
    assert "not in allowlist" in removals[0].detail
    # case-insensitive scheme + whitespace trimming
    m2 = _manifest([_span("x", "  HTTPS://Example.COM/Path  ")])
    s2 = extract_links_from_manifest(m2, SRC)
    assert s2.candidates[0].scheme == "https"


def test_duplicate_links_recorded_never_merged():
    m = _manifest(
        [_span("a", "https://example.com/docs")],
        [_span("b", "https://example.com/docs/")],  # same after normalization
    )
    state = extract_links_from_manifest(m, SRC)
    assert len(state.candidates) == 2  # both survive — never auto-merged
    dups = [r for r in state.records if r.kind == "duplicate"]
    assert len(dups) == 1 and dups[0].status == "candidate"
    assert "NOT auto-merged" in dups[0].detail


def test_near_duplicates_flagged_with_difflib():
    m = _manifest(
        [_span("a", "https://example.com/landing/page")],
        [_span("b", "https://example.com/landing/pages")],
    )
    state = extract_links_from_manifest(m, SRC)
    near = [r for r in state.records if r.kind == "duplicate" and "difflib ratio" in r.detail]
    assert len(near) == 1 and near[0].status == "candidate"


def test_no_network_during_extraction_inv008(monkeypatch):
    """INV-008 runtime: extraction succeeds with sockets hard-broken."""
    def _boom(*a, **k):
        raise AssertionError("INV-008 violated: network access attempted during extraction")

    monkeypatch.setattr(socket, "socket", _boom)
    monkeypatch.setattr(socket, "create_connection", _boom)
    monkeypatch.setattr(socket, "getaddrinfo", _boom)
    m = _manifest([_span("site", "https://example.com/a?b=1")])
    state = extract_links_from_manifest(m, SRC)
    assert len(state.candidates) == 1


def test_no_network_imports_in_extraction_module_inv008():
    import ast
    import inspect

    import uape_layout.link_extraction as mod

    tree = ast.parse(inspect.getsource(mod))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    for forbidden in FORBIDDEN_NETWORK_MODULES:
        assert not any(name == forbidden or name.startswith(forbidden + ".") for name in imported), forbidden


def test_extraction_determinism_reimport_inv009():
    def build():
        return _manifest(
            [_span("a", "https://example.com/x"), _span("bad", "javascript:z")],
            [_span("b", "https://example.com/x")],
        )
    s1 = extract_links_from_manifest(build(), SRC)
    s2 = extract_links_from_manifest(build(), SRC)
    assert s1.canonical_json() == s2.canonical_json()


def test_normalize_url_is_lexical_only():
    assert normalize_url("HTTPS://Example.COM:443/a//b/") == "https://example.com/a/b"
    assert normalize_url("http://example.com") == "http://example.com"
    assert normalize_url("https://example.com/p?q=1#frag") == "https://example.com/p?q=1#frag"


def test_inv007_consumer_side_empty_until_accepted():
    m = _manifest([_span("site", "https://example.com")])
    state = extract_links_from_manifest(m, SRC)
    assert published_links(state, []) == []  # candidate alone never publishes
    assert attribution_surface(state, []) == []  # deliverable 6 surface: empty initially
    # even with an operator-acceptance id list, unaccepted candidates stay out
    assert published_links(state, [state.candidates[0].candidate_id]) == []
    # acceptance happens via the operator layer (Phase 5); simulate the contract:
    accepted = state.candidates[0].model_copy(update={"status": "accepted"})
    state2 = state.model_copy(update={"candidates": [accepted]})
    assert [c.candidate_id for c in published_links(state2, [accepted.candidate_id])] == [accepted.candidate_id]
    assert attribution_surface(state2, [accepted.candidate_id])[0]["url"] == "https://example.com"
