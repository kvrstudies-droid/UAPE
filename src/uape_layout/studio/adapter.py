"""OperatorStateAdapter — the only bridge between UI and backend (DoD).

load_state / save_state / derive / list_candidates / list_collisions /
list_tabs / classify_link.  No backend logic lives in the UI; INV-001..010
stay untouched (the studio modules import only stdlib + pydantic + the
existing pure state layers).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .classify import classify_link
from .metadata import (FallbackRecord, build_jsonld, build_og_tags, build_twitter_tags,
                       resolve_metadata, serp_preview, social_card_preview, validate)
from .render import emit_document_metadata, preview_strip_svg, render_header_footer_trace
from .state import StudioState, apply_change


class OperatorStateAdapter:
    def __init__(self, state_path: Optional[Path] = None):
        self.state_path = Path(state_path) if state_path else None
        self.state = StudioState()

    # ---- persistence (INV-017: UI state = persisted state) ----
    def load_state(self) -> StudioState:
        if self.state_path and self.state_path.exists():
            self.state = StudioState.model_validate(json.loads(self.state_path.read_text(encoding="utf-8")))
        return self.state

    def save_state(self, state: Optional[StudioState] = None) -> None:
        if state is not None:
            self.state = state
        if self.state_path:
            self.state_path.write_text(
                json.dumps(self.state.model_dump(mode="json", by_alias=True), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

    # ---- the single write gate ----
    def set_control(self, *, tab: str, control: str, path: str, value: Any) -> StudioState:
        self.state = apply_change(self.state, tab=tab, control=control, path=path, value=value)
        return self.state

    # ---- derive (INV-019: deterministic; INV-032 previews = resolved) ----
    def derive(self, *, document_title: str = "Untitled Document", excerpt: str = "",
               current_url: str = "", default_social_image: Optional[str] = None,
               template_rights: Optional[str] = None, document_author: Optional[str] = None,
               template_publisher: Optional[str] = None,
               content_text: str = "") -> Dict[str, Any]:
        resolved, records = resolve_metadata(
            self.state,
            document_title=document_title,
            excerpt=excerpt,
            current_url=current_url,
            default_social_image=default_social_image,
            template_rights=template_rights,
            document_author=document_author,
            template_publisher=template_publisher,
        )
        if content_text:
            resolved["schema.word_count"] = len(content_text.split())
        return {
            "resolved": resolved,
            "fallback_records": [r.model_dump() for r in records],
            "validation": validate(self.state).model_dump(),
            "og_tags": build_og_tags(resolved),
            "twitter_tags": build_twitter_tags(resolved),
            "jsonld": build_jsonld(resolved),
            "serp_preview": serp_preview(resolved),
            "social_card_preview": social_card_preview(resolved),
            "doc_metadata": emit_document_metadata(resolved),
            "header_trace": render_header_footer_trace(self.state, "header"),
            "footer_trace": render_header_footer_trace(self.state, "footer"),
            "header_strip_svg": preview_strip_svg(self.state, "header"),
            "footer_strip_svg": preview_strip_svg(self.state, "footer"),
        }

    # ---- candidate surfaces (link spine) ----
    def list_candidates(self) -> Dict[str, List[Dict[str, Any]]]:
        return {
            "marketing": [c.model_dump(mode="json") for c in self.state.marketing.candidates],
            "community": [c.model_dump(mode="json") for c in self.state.community.candidates],
        }

    def accepted_links(self) -> List[Dict[str, Any]]:
        """INV-025 source: the ONLY links a header/footer picker may show."""
        out = []
        for c in self.state.marketing.candidates:
            if c.state == "accepted":
                out.append({"id": c.id, "href": c.href, "label": c.anchor_text, "kind": "marketing"})
        for c in self.state.community.candidates:
            if c.state == "accepted":
                out.append({"id": c.id, "href": c.href, "label": c.label or c.anchor_text, "kind": "community"})
        return out

    def ingest_extraction(self, extracted: List[Dict[str, Any]]) -> StudioState:
        """Link spine: extracted links -> deterministic classification ->
        marketing/community candidate tables (every one a CANDIDATE)."""
        from .state import CommunityCandidate, MarketingCandidate

        state = self.state
        marketing, community = [], []
        for i, item in enumerate(extracted, start=1):
            cls = classify_link(
                href=item.get("href", ""),
                anchor_text=item.get("anchor_text", ""),
                rel=item.get("rel", ""),
                position=item.get("position", "inline"),
                source_id=item.get("source_id", ""),
            )
            common = {
                "source": item.get("source", f"import:anchor:{i}"),
                "anchor_text": item.get("anchor_text", ""),
                "href": item.get("href", ""),
                "state": "candidate",
                "order": i,
                "classification": {"hint": cls["hint"], "operator": cls["operator"]},
            }
            if cls["hint"] == "marketing":
                marketing.append(MarketingCandidate(id=f"m{i}", **common))
            elif cls["hint"] == "community":
                community.append(CommunityCandidate(id=f"c{i}", label=item.get("anchor_text", ""), **common))
            # informational links are NOT funnel/community candidates
        state = state.model_copy(update={
            "marketing": state.marketing.model_copy(update={"candidates": marketing}),
            "community": state.community.model_copy(update={"candidates": community}),
        })
        self.state = state
        return state

    # ---- arrange surfaces (PR #16-#19 backend bridges) ----
    def list_collisions(self, figures: List[Any]) -> List[Dict[str, Any]]:
        """Collision report rows from the PR #16 analyzer (original -> canonical)."""
        from ..import_integrity import analyze_import

        mapping, istate = analyze_import(figures, "src_studio")
        rows = []
        for rec in istate.records:
            rows.append({
                "original": rec.source_name,
                "canonical": rec.canonical_id,
                "kind": rec.kind,
                "status": rec.status,
                "detail": rec.detail,
            })
        return rows

    def list_tabs(self) -> List[Dict[str, Any]]:
        return list(self.state.arrange.tabs)
