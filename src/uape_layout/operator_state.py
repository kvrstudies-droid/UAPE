"""Operator finalization state (Phase 5) — INV-010 machine-checked.

State machine (spec-literal):

    imported --> candidate --> accepted --> published --> archived
                         \\-> rejected --------> archived
    imported ------------------------------> archived   (removal path)

- ``imported``: a derived resolution record (PR-A/B/C) exists after an import.
- ``candidate``: the mandatory checkpoint (mission rule 4) — no extracted
  link, merged duplicate, renamed figure, or navigation entry may skip it.
  Ingest auto-advances imported→candidate (that hop is extraction marking,
  never acceptance).
- ``accepted`` / ``rejected``: operator decisions (``transition(..., actor=)``).
- ``published``: operator finalization — only from accepted.
- ``archived``: terminal.

Persistence (INV-010): the OperatorState is serialized (canonical JSON, no
timestamps — byte-comparable) and re-ingesting a re-import's derived layer
NEVER resets operator decisions: entries are keyed by the deterministic
``record_id`` (INV-009 is what makes INV-010 work).  New derived records join
as candidates; vanished derived records keep their operator state.

Migration (deliverable 5): legacy imported content gets an explicit mapping
old figure name → canonical ID with ``legacy=True`` entries that land in
``candidate`` — NEVER auto-accepted (auto-accept would violate INV-007).
"""
from __future__ import annotations

import json
from typing import Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field

from .import_integrity import ResolutionRecord

STATUSES = ("imported", "candidate", "accepted", "rejected", "published", "archived")

TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "imported": ("candidate", "archived"),
    "candidate": ("accepted", "rejected", "archived"),
    "accepted": ("published", "archived"),
    "rejected": ("archived",),
    "published": ("archived",),
    "archived": (),
}


class IllegalTransition(Exception):
    pass


class OperatorEntry(BaseModel):
    model_config = {"frozen": True}

    record_id: str
    kind: str
    status: str
    legacy: bool = False
    detail: str = ""
    # (actor, action, from_status, to_status) — no wall-clock (byte-comparable)
    history: Tuple[Tuple[str, str, str, str], ...] = ()


class OperatorState(BaseModel):
    schema_version: str = "1.0.0"
    entries: Dict[str, OperatorEntry] = Field(default_factory=dict)

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def transition(state: OperatorState, record_id: str, new_status: str, *,
               actor: str = "operator", action: Optional[str] = None) -> OperatorState:
    """Validated state transition (INV-010).  Anything illegal raises."""
    if new_status not in STATUSES:
        raise IllegalTransition(f"unknown status {new_status!r}")
    entry = state.entries.get(record_id)
    if entry is None:
        raise KeyError(f"unknown record {record_id!r}")
    if new_status not in TRANSITIONS[entry.status]:
        raise IllegalTransition(
            f"{entry.status!r} -> {new_status!r} is not a legal transition for {record_id!r}"
        )
    updated = entry.model_copy(update={
        "status": new_status,
        "history": (*entry.history, (actor, action or new_status, entry.status, new_status)),
    })
    return state.model_copy(update={"entries": {**state.entries, record_id: updated}})


def ingest_derived(state: OperatorState, derived: Iterable[ResolutionRecord]) -> OperatorState:
    """Merge a re-import's derived layer into the operator state.

    - New record_ids join at ``imported`` then auto-advance to ``candidate``
      (the mandatory checkpoint; NEVER accepted without an operator hop).
    - Existing entries keep their status and history (INV-010 persistence).
    - Deterministic: iteration order of ``derived`` is preserved; no clock.
    """
    entries = dict(state.entries)
    for rec in derived:
        if rec.record_id in entries:
            continue  # operator state persists across re-imports
        entry = OperatorEntry(
            record_id=rec.record_id,
            kind=rec.kind,
            status="imported",
            legacy=False,
            detail=rec.detail,
            history=(("import", "created", "", "imported"),),
        )
        entry = entry.model_copy(update={
            "status": "candidate",
            "history": (*entry.history, ("import", "advance", "imported", "candidate")),
        })
        entries[rec.record_id] = entry
    return state.model_copy(update={"entries": entries})


def migrate_legacy(name_to_canonical: Dict[str, str], *, kind: str = "rename",
                   actor: str = "migration") -> OperatorState:
    """Migration path (deliverable 5): explicit legacy candidates.

    Each old figure name maps to its canonical ID; entries carry ``legacy=True``
    and land in ``candidate`` — the mapping is explicit and NOTHING is
    auto-accepted (INV-007).  Deterministic (sorted by source name).
    """
    entries: Dict[str, OperatorEntry] = {}
    for i, (old_name, canonical) in enumerate(sorted(name_to_canonical.items())):
        record_id = f"legacy_{i:04d}_{canonical}"
        entries[record_id] = OperatorEntry(
            record_id=record_id,
            kind=kind,
            status="candidate",
            legacy=True,
            detail=f"migrated legacy name {old_name!r} -> canonical {canonical!r}; operator decision required",
            history=((actor, "created", "", "imported"), (actor, "advance", "imported", "candidate")),
        )
    return OperatorState(entries=entries)


def accept(state: OperatorState, record_id: str, *, actor: str = "operator") -> OperatorState:
    return transition(state, record_id, "accepted", actor=actor, action="accept")


def reject(state: OperatorState, record_id: str, *, actor: str = "operator") -> OperatorState:
    return transition(state, record_id, "rejected", actor=actor, action="reject")


def finalize(state: OperatorState, record_id: str, *, actor: str = "operator") -> OperatorState:
    """Operator finalization: accepted -> published."""
    return transition(state, record_id, "published", actor=actor, action="finalize")


def finalization_summary(state: OperatorState) -> Dict[str, int]:
    counts = {s: 0 for s in STATUSES}
    for e in state.entries.values():
        counts[e.status] += 1
    return counts
