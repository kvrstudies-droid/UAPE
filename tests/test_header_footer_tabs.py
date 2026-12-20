"""PR-D tests: data-driven header/footer tabs — operator actions audited,
disable ≠ delete (INV-006 boundary), INV-007 consumer-side gate on PR-B
link candidates, deterministic payload.
"""
from __future__ import annotations

import pytest

from uape_layout.header_footer_tabs import (
    TabConfig,
    add_tab,
    edit_tab,
    remove_tab,
    reorder_tabs,
    set_enabled,
    tab_payload,
    tabs_from_link_candidates,
)
from uape_layout.link_extraction import extract_links_from_manifest
from uape_layout.schema import DocumentManifest, ParagraphNode, TextSpan

SRC = "src_dddddddddddd"


def _config():
    c = TabConfig()
    c = add_tab(c, tab_id="t-community", label="Community", url="https://community.example")
    c = add_tab(c, tab_id="t-docs", label="Docs", url="https://docs.example")
    c = add_tab(c, tab_id="t-about", label="About")
    return c


def test_add_edit_reorder_enable_disable():
    c = _config()
    assert [t.tab_id for t in c.tabs] == ["t-community", "t-docs", "t-about"]
    c = edit_tab(c, tab_id="t-about", label="About Us", url="https://about.example")
    assert c.tabs[2].label == "About Us" and c.tabs[2].url == "https://about.example"
    c = reorder_tabs(c, ordered_ids=["t-about", "t-community", "t-docs"])
    assert [t.tab_id for t in c.tabs] == ["t-about", "t-community", "t-docs"]
    assert [t.order for t in c.tabs] == [0, 1, 2]
    c = set_enabled(c, tab_id="t-docs", enabled=False)
    assert c.tabs[2].enabled is False
    # disabled tab STILL PRESENT — disable is not deletion (INV-006 boundary)
    assert len(c.tabs) == 3


def test_every_operator_action_is_audited():
    c = _config()
    c = edit_tab(c, tab_id="t-about", label="X")
    c = reorder_tabs(c, ordered_ids=["t-about", "t-docs", "t-community"])
    c = set_enabled(c, tab_id="t-about", enabled=False)
    c = remove_tab(c, tab_id="t-docs")
    actions = [(a.seq, a.action, a.tab_id) for a in c.audit]
    assert actions == [(1, "add", "t-community"), (2, "add", "t-docs"), (3, "add", "t-about"),
                       (4, "edit", "t-about"), (5, "reorder", "*"), (6, "disable", "t-about"),
                       (7, "remove", "t-docs")]
    # removal is audited + tabs resequenced — never silent (INV-006)
    assert [t.tab_id for t in c.tabs] == ["t-about", "t-community"]
    assert [t.order for t in c.tabs] == [0, 1]


def test_unknown_tab_raises():
    c = _config()
    with pytest.raises(KeyError):
        edit_tab(c, tab_id="nope", label="x")
    with pytest.raises(KeyError):
        set_enabled(c, tab_id="nope", enabled=False)
    with pytest.raises(KeyError):
        remove_tab(c, tab_id="nope")
    with pytest.raises(ValueError):
        reorder_tabs(c, ordered_ids=["t-about", "t-docs"])


def test_inv007_consumer_side_candidates_never_become_tabs_unless_accepted():
    m = DocumentManifest(blocks=[ParagraphNode(id="p0", spans=[
        TextSpan(text="Join us", link="https://community.example/join"),
        TextSpan(text="Read", link="https://docs.example/guide"),
    ])])
    state = extract_links_from_manifest(m, SRC)
    # candidates alone (even with their ids) -> ZERO tabs (INV-007)
    assert tabs_from_link_candidates(state, [c.candidate_id for c in state.candidates]).tabs == []
    # operator accepts one (simulating the Phase-5 operator layer contract)
    accepted = state.candidates[0].model_copy(update={"status": "accepted"})
    state2 = state.model_copy(update={"candidates": [accepted, state.candidates[1]]})
    cfg = tabs_from_link_candidates(state2, [accepted.candidate_id])
    assert len(cfg.tabs) == 1
    assert cfg.tabs[0].source == "link-candidate"
    assert cfg.tabs[0].link_candidate_id == accepted.candidate_id
    assert cfg.tabs[0].url == "https://community.example/join"
    # provenance flows to the payload for the attribution surface
    payload = tab_payload(cfg)
    assert payload["tabs"][0]["tab_id"] == f"tab-{accepted.candidate_id}"


def test_tab_payload_deterministic():
    c = _config()
    c = reorder_tabs(c, ordered_ids=["t-about", "t-community", "t-docs"])
    p1 = tab_payload(c)
    p2 = tab_payload(_config().model_copy(update={
        "tabs": reorder_tabs(_config(), ordered_ids=["t-about", "t-community", "t-docs"]).tabs,
    }))
    assert p1 == p2
    assert [t["order"] for t in p1["tabs"]] == [0, 1, 2]
