"""Header/footer tabs (PR-D) — data-driven schema, operator actions audited.

The tab model is DOCUMENT furniture: a deterministic data payload consumed by
the layout emitter (header/footer tab bar).  This module owns:

- ``TabConfig``: the data-driven tab schema (add / edit / reorder /
  enable / disable).  Every operator action produces a ``TabAuditRecord``
  (sequence-numbered; wall-clock intentionally excluded so operator state
  stays byte-comparable for INV-010 persistence checks).
- ``tabs_from_link_candidates``: tabs consume PR-B link candidates THROUGH the
  operator gate — only operator-accepted candidates become tab entries
  (INV-007 consumer-side, machine-checked).  Extraction candidates can never
  appear in a published tab payload by themselves.
- ``tab_payload``: the deterministic dict handed to the emitter.  Enabled
  state and order are explicit; disabled tabs stay in the schema (disable is
  not deletion — INV-006 boundary: removal is the only deletion and it is a
  recorded, audited action).
"""
from __future__ import annotations

import json
from typing import List, Optional, Sequence

from pydantic import BaseModel, Field

from .link_extraction import LinkCandidate, LinkExtractionState, published_links


class TabEntry(BaseModel):
    model_config = {"frozen": True}

    tab_id: str
    label: str
    url: Optional[str] = None
    enabled: bool = True
    order: int
    source: str = "operator"  # "operator" | "link-candidate"
    link_candidate_id: Optional[str] = None


class TabAuditRecord(BaseModel):
    model_config = {"frozen": True}

    seq: int
    action: str  # add | edit | reorder | enable | disable | remove
    tab_id: str
    actor: str
    detail: str = ""


class TabConfig(BaseModel):
    schema_version: str = "1.0.0"
    tabs: List[TabEntry] = Field(default_factory=list)
    audit: List[TabAuditRecord] = Field(default_factory=list)

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _next_seq(config: TabConfig) -> int:
    return (config.audit[-1].seq + 1) if config.audit else 1


def _resequence(tabs: Sequence[TabEntry]) -> List[TabEntry]:
    return [t.model_copy(update={"order": i}) for i, t in enumerate(tabs)]


def add_tab(config: TabConfig, *, tab_id: str, label: str, url: Optional[str] = None,
            actor: str = "operator", source: str = "operator",
            link_candidate_id: Optional[str] = None) -> TabConfig:
    entry = TabEntry(tab_id=tab_id, label=label, url=url, order=len(config.tabs),
                     source=source, link_candidate_id=link_candidate_id)
    audit = TabAuditRecord(seq=_next_seq(config), action="add", tab_id=tab_id,
                           actor=actor, detail=f"label={label!r} source={source}")
    return config.model_copy(update={"tabs": [*config.tabs, entry], "audit": [*config.audit, audit]})


def edit_tab(config: TabConfig, *, tab_id: str, label: Optional[str] = None,
             url: Optional[str] = None, actor: str = "operator") -> TabConfig:
    tabs, changed = [], False
    for t in config.tabs:
        if t.tab_id == tab_id:
            tabs.append(t.model_copy(update={"label": label if label is not None else t.label,
                                            "url": url if url is not None else t.url}))
            changed = True
        else:
            tabs.append(t)
    if not changed:
        raise KeyError(f"unknown tab {tab_id!r}")
    audit = TabAuditRecord(seq=_next_seq(config), action="edit", tab_id=tab_id,
                           actor=actor, detail=f"label={label!r} url={url!r}")
    return config.model_copy(update={"tabs": tabs, "audit": [*config.audit, audit]})


def reorder_tabs(config: TabConfig, *, ordered_ids: Sequence[str], actor: str = "operator") -> TabConfig:
    by_id = {t.tab_id: t for t in config.tabs}
    if sorted(ordered_ids) != sorted(by_id):
        raise ValueError("ordered_ids must be a permutation of the current tab ids")
    tabs = _resequence([by_id[i] for i in ordered_ids])
    audit = TabAuditRecord(seq=_next_seq(config), action="reorder", tab_id="*",
                           actor=actor, detail=",".join(ordered_ids))
    return config.model_copy(update={"tabs": tabs, "audit": [*config.audit, audit]})


def set_enabled(config: TabConfig, *, tab_id: str, enabled: bool, actor: str = "operator") -> TabConfig:
    tabs, changed = [], False
    for t in config.tabs:
        if t.tab_id == tab_id and t.enabled != enabled:
            tabs.append(t.model_copy(update={"enabled": enabled}))
            changed = True
        else:
            tabs.append(t)
    if not changed:
        raise KeyError(f"unknown tab {tab_id!r} or no change")
    action = "enable" if enabled else "disable"  # disable is NOT deletion
    audit = TabAuditRecord(seq=_next_seq(config), action=action, tab_id=tab_id, actor=actor)
    return config.model_copy(update={"tabs": tabs, "audit": [*config.audit, audit]})


def remove_tab(config: TabConfig, *, tab_id: str, actor: str = "operator") -> TabConfig:
    """Deletion is an explicit, audited action (INV-006: never silent)."""
    if tab_id not in {t.tab_id for t in config.tabs}:
        raise KeyError(f"unknown tab {tab_id!r}")
    tabs = _resequence([t for t in config.tabs if t.tab_id != tab_id])
    audit = TabAuditRecord(seq=_next_seq(config), action="remove", tab_id=tab_id,
                           actor=actor, detail="explicit audited removal (never silent)")
    return config.model_copy(update={"tabs": tabs, "audit": [*config.audit, audit]})


def tabs_from_link_candidates(state: LinkExtractionState, accepted_ids: Sequence[str],
                              *, actor: str = "operator") -> TabConfig:
    """INV-007 consumer-side: build tab entries ONLY from operator-accepted
    link candidates.  Unaccepted candidates never reach the tab surface."""
    config = TabConfig()
    for candidate in published_links(state, accepted_ids):
        config = add_tab(
            config,
            tab_id=f"tab-{candidate.candidate_id}",
            label=candidate.provenance.anchor_text or candidate.url,
            url=candidate.url,
            actor=actor,
            source="link-candidate",
            link_candidate_id=candidate.candidate_id,
        )
    return config


def tab_payload(config: TabConfig) -> dict:
    """Deterministic payload for the emitter (header/footer tab bar)."""
    return {
        "schema": config.schema_version,
        "tabs": [
            {"tab_id": t.tab_id, "label": t.label, "url": t.url, "enabled": t.enabled, "order": t.order}
            for t in sorted(config.tabs, key=lambda t: t.order)
        ],
    }
