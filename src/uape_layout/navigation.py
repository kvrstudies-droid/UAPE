"""TOC + in-page navigation (PR-C) — stable anchors, collision-safe, a11y-aware.

- Heading hierarchy -> nested TOC.  Anchors are slugified heading text with
  the SAME deterministic collision suffixes as figures (PR-A's
  ``allocate_canonical``) — INV-009 extended to anchors: same import -> same
  anchors -> same TOC (re-import determinism is a test).
- Figure anchors reference PR-A canonical IDs (``fig-<canonical-id>``) —
  stable after collision resolution.
- Duplicate anchors produce recorded renames (INV-006: no silent deletion;
  status ``candidate`` — renamed navigation entries never skip candidate
  status).  Old anchors are preserved as aliases so references resolve after
  collision resolution; truly broken references are detected and listed.
- Operator depth/visibility controls (``max_depth``, ``include_levels``):
  excluded entries are an explicit configuration, NOT deletion — excluded
  entries produce no resolution records (documented, tested).
- a11y acceptance criteria (checked by ``a11y_report``): unique anchors,
  non-empty entry text, no skipped heading levels, figure alt-text present.
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Set, Tuple

from pydantic import BaseModel, Field

from .import_integrity import ResolutionRecord, _record_id, allocate_canonical, slugify_name
from .schema import DocumentManifest, HeadingNode, ImageNode, TextSpan


class TocEntry(BaseModel):
    model_config = {"frozen": True}

    level: int
    anchor: str
    text: str
    block_id: str
    figure_canonical: Optional[str] = None
    children: Tuple["TocEntry", ...] = ()


class NavigationState(BaseModel):
    anchors: Dict[str, str] = Field(default_factory=dict)  # block_id -> anchor
    anchor_aliases: Dict[str, str] = Field(default_factory=dict)  # old/base -> canonical anchor
    toc: Tuple[TocEntry, ...] = ()
    broken_references: List[dict] = Field(default_factory=list)
    records: List[ResolutionRecord] = Field(default_factory=list)

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _heading_text(spans: Sequence[object]) -> str:
    parts = [s.text for s in spans if isinstance(s, TextSpan)]
    return " ".join(p for p in parts if p).strip()


def build_navigation(
    manifest: DocumentManifest,
    source_id: str,
    *,
    figure_canonical: Optional[Dict[str, str]] = None,  # element_id -> canonical (PR-A)
    max_depth: int = 6,
    include_levels: Optional[Set[int]] = None,
    include_figures: bool = False,
) -> NavigationState:
    """Build TOC + anchors deterministically (document order)."""
    claimed: Dict[str, int] = {}
    anchors: Dict[str, str] = {}
    aliases: Dict[str, str] = {}
    records: List[ResolutionRecord] = []

    # collect heading/figure entries first (flat, deterministic)
    flat: List[Tuple[int, str, str, str, Optional[str]]] = []  # level, anchor, text, block_id, fig_canonical
    for block in manifest.blocks:
        if isinstance(block, HeadingNode):
            if block.level > max_depth:
                continue
            if include_levels is not None and block.level not in include_levels:
                continue  # operator visibility config — NOT deletion; no record
            text = _heading_text(block.spans)
            base = slugify_name(text) if text else "untitled"
            used_count = claimed.get(base, 0)
            anchor, was_collision = allocate_canonical(base, claimed)
            diverged = was_collision or not text or slugify_name(text) != text
            if diverged:
                if was_collision:
                    detail = f"duplicate heading anchor; deterministic suffix applied (base {base!r})"
                elif not text:
                    detail = "empty heading text given deterministic 'untitled' anchor"
                else:
                    detail = "heading text normalized to canonical slug"
                records.append(
                    ResolutionRecord(
                        record_id=_record_id("rename", source_id, text or "(empty)", anchor, used_count),
                        kind="rename",
                        source_id=source_id,
                        source_name=text or "(empty)",
                        canonical_id=anchor,
                        status="candidate",  # rule 4: renamed nav entries need candidate status
                        detail=detail,
                    )
                )
                if text and not was_collision:
                    # one-to-one rename: the raw declared form resolves via alias
                    aliases[text] = anchor
            anchors[block.id] = anchor
            flat.append((block.level, anchor, text or "(untitled)", block.id, None))
        elif isinstance(block, ImageNode) and include_figures and figure_canonical:
            canonical = figure_canonical.get(block.id)
            if canonical:
                anchor = f"fig-{canonical}"
                claimed.setdefault(anchor, 1)
                anchors[block.id] = anchor
                flat.append((2, anchor, block.caption or block.alt_text or canonical, block.id, canonical))

    # nest flat entries into a tree by level (frozen pydantic — build via dicts)
    def build_tree(flat_entries: List[Tuple[int, str, str, str, Optional[str]]]) -> Tuple[TocEntry, ...]:
        root_list: List[dict] = []
        stack_lists: List[List[dict]] = [root_list]
        stack_levels: List[int] = [0]
        for level, anchor, text, block_id, fig_can in flat_entries:
            node = {"level": level, "anchor": anchor, "text": text, "block_id": block_id,
                    "figure_canonical": fig_can, "children": []}
            while len(stack_levels) > 1 and stack_levels[-1] >= level:
                stack_lists.pop()
                stack_levels.pop()
            stack_lists[-1].append(node)
            stack_lists.append(node["children"])
            stack_levels.append(level)

        def freeze(nodes: List[dict]) -> Tuple[TocEntry, ...]:
            return tuple(
                TocEntry(
                    level=n["level"], anchor=n["anchor"], text=n["text"], block_id=n["block_id"],
                    figure_canonical=n["figure_canonical"], children=freeze(n["children"]),
                )
                for n in nodes
            )

        return freeze(root_list)

    toc = build_tree(flat)

    # broken reference detection: internal #fragment links must resolve
    broken: List[dict] = []
    known = set(anchors.values()) | set(aliases.keys()) | set(aliases.values())
    for block in manifest.blocks:
        spans = getattr(block, "spans", None) or []
        for span in spans:
            if isinstance(span, TextSpan) and span.link and span.link.startswith("#"):
                frag = span.link[1:]
                if frag not in known:
                    broken.append({"block_id": block.id, "reference": span.link, "anchor_text": span.text})

    return NavigationState(
        anchors=anchors,
        anchor_aliases=aliases,
        toc=toc,
        broken_references=broken,
        records=records,
    )


class A11yReport(BaseModel):
    unique_anchors: bool
    non_empty_text: bool
    no_level_skips: bool
    figure_alt_present: bool
    issues: List[str] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.unique_anchors and self.non_empty_text and self.no_level_skips and self.figure_alt_present


def a11y_report(nav: NavigationState, manifest: DocumentManifest) -> A11yReport:
    """a11y acceptance criteria for the navigation surface."""
    issues: List[str] = []

    anchors = list(nav.anchors.values())
    unique = len(anchors) == len(set(anchors))
    if not unique:
        issues.append("duplicate anchors present")

    def check_text(entries: Sequence[TocEntry]) -> bool:
        ok = True
        for e in entries:
            if not e.text.strip() or e.text.strip() in ("(untitled)",):
                ok = False
                issues.append(f"empty/untitled TOC entry at anchor {e.anchor!r}")
            ok = check_text(e.children) and ok
        return ok

    non_empty = check_text(nav.toc)

    # heading level continuity across the flattened TOC (no h1 -> h3 skip)
    def flat_levels(entries: Sequence[TocEntry], out: List[int]) -> List[int]:
        for e in entries:
            out.append(e.level)
            flat_levels(e.children, out)
        return out

    levels = flat_levels(nav.toc, [])
    no_skips = True
    prev = 0
    for lv in levels:
        if prev and lv > prev + 1:
            no_skips = False
            issues.append(f"heading level skip: h{prev} -> h{lv}")
        prev = lv

    alt_ok = True
    for block in manifest.blocks:
        if isinstance(block, ImageNode) and not (block.alt_text or "").strip():
            alt_ok = False
            issues.append(f"figure {block.id} missing alt text")

    return A11yReport(
        unique_anchors=unique,
        non_empty_text=non_empty,
        no_level_skips=no_skips,
        figure_alt_present=alt_ok,
        issues=issues,
    )
