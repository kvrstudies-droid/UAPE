"""Import integrity — canonical figure IDs, duplicate detection, resolution records.

Scope (PR-A of Front-End Operator Controls & Import Integrity):
- Canonical ID mapping: declared figure names (fence metadata ``fig-id``) are
  normalized to a canonical slug; collisions are disambiguated with
  deterministic suffixes (``name``, ``name-2``, ``name-3``… in document order).
- Hash-based duplicate detection: figures with identical (lang, body) content
  hash are tagged as duplicate CANDIDATES — never auto-merged (rule 4).
- Source-ID tagging: every analyzed element maps to a deterministic source id
  (sidecar map; the DocumentManifest schema is NOT changed — single-import
  stays additive per Phase 0).
- Resolution records: every rename / duplicate / removal divergence carries a
  recorded ResolutionRecord (INV-006: no silent deletion). Records are
  deterministic (no timestamps) so re-import is byte-identical (INV-009).

State model (deliberately layered; Phase 5 formalizes the machine):
- Derived layer (regenerated every import, deterministic): canonical map +
  ResolutionRecords.  ``status`` values here are ``auto`` (pure normalization
  that preserves identity semantics) or ``candidate`` (needs operator action).
- Operator layer (persisted across re-imports): accepted/rejected/published/
  archived states keyed by ``record_id`` — added in Phase 5 (INV-010).

Published surfaces (INV-007): operator-facing derived output only — link
attribution, header/footer tab entries, navigation entries, figure-name
index.  Base document rendering is IMPORTED content, not a published
operator-element; document-level clean/degraded is NOT collapsed with
element-level finalization.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

SLUG_RE = re.compile(r"[^a-z0-9]+")

RESOLUTION_KINDS = ("rename", "duplicate", "removal")
RESOLUTION_STATUSES = ("auto", "candidate")


def slugify_name(name: str) -> str:
    """Deterministic canonical slug: lowercase, [a-z0-9] runs joined by '-'."""
    slug = SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return slug or "unnamed"


def derive_source_id(source_kind: str, source_content: bytes) -> str:
    """Deterministic source identifier: src_<sha256(kind + content)[:12]>."""
    digest = hashlib.sha256(source_kind.encode("utf-8") + b"\0" + source_content).hexdigest()
    return f"src_{digest[:12]}"


def content_hash(lang: str, body: str) -> str:
    """Duplicate-detection hash over (language, figure source body)."""
    return hashlib.sha256(lang.encode("utf-8") + b"\0" + body.encode("utf-8")).hexdigest()


def allocate_canonical(base: str, claimed: Dict[str, int]) -> Tuple[str, bool]:
    """Deterministic collision-safe canonical name allocation.

    First occurrence keeps ``base``; later occurrences get ``base-2``,
    ``base-3``…  A literal name that already looks like a suffix is never
    stolen (it is claimed up front when declared).  Returns
    ``(canonical, was_collision)``.
    """
    used_count = claimed.get(base, 0)
    claimed[base] = used_count + 1
    if used_count == 0:
        return base, False
    ordinal = used_count + 1
    candidate = f"{base}-{ordinal}"
    while candidate in claimed:
        ordinal += 1
        candidate = f"{base}-{ordinal}"
    claimed[candidate] = 1
    return candidate, True


class FigureRef(BaseModel):
    """One imported figure as seen by the import-integrity analyzer."""

    model_config = {"frozen": True}

    element_id: str  # block id (e.g. img_0001_ab12cd34) — stable identity
    declared_name: Optional[str] = None  # fence metadata fig-id, if any
    lang: str
    body: str


class ResolutionRecord(BaseModel):
    """A recorded resolution for one divergence (INV-006). Deterministic only."""

    model_config = {"frozen": True}

    record_id: str
    kind: str  # one of RESOLUTION_KINDS
    source_id: str
    source_name: str  # original declared name (or content hash for dups)
    canonical_id: str
    status: str = "candidate"  # one of RESOLUTION_STATUSES
    detail: str = ""
    content_hash: Optional[str] = None


class ImportState(BaseModel):
    """Derived import state (regenerated deterministically on re-import)."""

    source_id: str
    # declared name -> canonical id (only entries where mapping matters are
    # required to be present: every named figure gets an entry).
    canonical_map: Dict[str, str] = Field(default_factory=dict)
    # element id -> source id (source-ID tagging of imported elements)
    element_sources: Dict[str, str] = Field(default_factory=dict)
    # element id -> canonical id (identity for unnamed figures)
    element_canonical: Dict[str, str] = Field(default_factory=dict)
    records: List[ResolutionRecord] = Field(default_factory=list)

    def canonical_json(self) -> str:
        """Byte-stable serialization for re-import determinism checks (INV-009)."""
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _record_id(kind: str, source_id: str, source_name: str, canonical_id: str, ordinal: int) -> str:
    seed = f"{kind}\0{source_id}\0{source_name}\0{canonical_id}\0{ordinal}"
    return f"res_{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]}"


def analyze_import(figures: Sequence[FigureRef], source_id: str) -> Tuple[Dict[str, str], ImportState]:
    """Analyze imported figures in document order.

    Returns (canonical_by_element, state):
    - canonical_by_element: element_id -> canonical id for EVERY figure
      (named and unnamed); unnamed figures keep their generated element id
      semantics (prefix_hash) as canonical.
    - state: ImportState with source tags + resolution records.

    Rules:
    - Declared names slugify; first occurrence keeps the slug; later colliding
      occurrences get deterministic suffixes -2, -3, …  (document order).
    - A name whose slug differs from the declared name is a rename → record
      (status ``candidate``).
    - Identical (lang, body) hash seen more than once → duplicate record per
      repeat (status ``candidate``); figures are NEVER auto-merged.
    - Identity mappings (unique clean name, no duplicate) produce NO record.
    """
    canonical_by_element: Dict[str, str] = {}
    element_sources: Dict[str, str] = {}
    element_canonical: Dict[str, str] = {}
    records: List[ResolutionRecord] = []

    claimed: Dict[str, int] = {}  # canonical base -> next suffix ordinal
    seen_hash_first: Dict[str, str] = {}  # content hash -> first canonical id

    for fig in figures:
        element_sources[fig.element_id] = source_id

        # -- canonical id -----------------------------------------------
        if fig.declared_name:
            base = slugify_name(fig.declared_name)
            used_count = claimed.get(base, 0)
            canonical, was_collision = allocate_canonical(base, claimed)
            if was_collision:
                records.append(
                    ResolutionRecord(
                        record_id=_record_id("rename", source_id, fig.declared_name, canonical, used_count),
                        kind="rename",
                        source_id=source_id,
                        source_name=fig.declared_name,
                        canonical_id=canonical,
                        status="candidate",
                        detail=f"collision with earlier {base!r}; deterministic suffix applied",
                    )
                )
            if slugify_name(fig.declared_name) != fig.declared_name:
                # normalization itself is a rename (identity semantics change)
                records.append(
                    ResolutionRecord(
                        record_id=_record_id("rename", source_id, fig.declared_name, canonical, 0),
                        kind="rename",
                        source_id=source_id,
                        source_name=fig.declared_name,
                        canonical_id=canonical,
                        status="candidate",
                        detail="declared name normalized to canonical slug",
                    )
                )
            canonical_by_element[fig.element_id] = canonical
            element_canonical[fig.element_id] = canonical
        else:
            canonical = fig.element_id  # generated ids are already canonical
            canonical_by_element[fig.element_id] = canonical
            element_canonical[fig.element_id] = canonical

        # -- duplicate detection ----------------------------------------
        chash = content_hash(fig.lang, fig.body)
        if chash in seen_hash_first:
            records.append(
                ResolutionRecord(
                    record_id=_record_id("duplicate", source_id, chash, canonical, 0),
                    kind="duplicate",
                    source_id=source_id,
                    source_name=chash,
                    canonical_id=canonical,
                    status="candidate",
                    detail=f"identical content as {seen_hash_first[chash]!r}; NOT auto-merged",
                    content_hash=chash,
                )
            )
        else:
            seen_hash_first[chash] = canonical

    canonical_map: Dict[str, str] = {}
    for fig in figures:
        if fig.declared_name and fig.declared_name not in canonical_map:
            # first occurrence defines the declared name's canonical identity
            canonical_map[fig.declared_name] = canonical_by_element[fig.element_id]

    state = ImportState(
        source_id=source_id,
        canonical_map=canonical_map,
        element_sources=element_sources,
        element_canonical=element_canonical,
        records=records,
    )
    return canonical_by_element, state


def assert_no_silent_deletion(figures: Sequence[FigureRef], state: ImportState) -> None:
    """INV-006 runtime property: every figure survives analysis with either its
    identity or a recorded resolution; nothing disappears without a record."""
    for fig in figures:
        if fig.element_id not in state.element_canonical:
            raise AssertionError(f"INV-006 violated: {fig.element_id} vanished without a removal record")
    named = [f for f in figures if f.declared_name]
    for fig in named:
        canonical = state.element_canonical[fig.element_id]
        if canonical != fig.declared_name:
            matching = [r for r in state.records
                        if r.kind == "rename" and r.source_name == fig.declared_name
                        and r.canonical_id == canonical]
            if not matching:
                raise AssertionError(
                    f"INV-006 violated: {fig.element_id} renamed "
                    f"{fig.declared_name!r} -> {canonical!r} without a resolution record"
                )
