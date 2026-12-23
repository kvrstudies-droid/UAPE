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
from .state import StudioState, apply_change, rotate_audit_changes

MAX_AUDIT_CHANGES = 500


class OperatorStateAdapter:
    def __init__(self, state_path: Optional[Path] = None, *, max_audit_changes: int = MAX_AUDIT_CHANGES):
        self.state_path = Path(state_path) if state_path else None
        self.max_audit_changes = max_audit_changes
        self.state = StudioState()

    # ---- persistence (INV-017: UI state = persisted state) ----
    def load_state(self) -> StudioState:
        if self.state_path and self.state_path.exists():
            from .migration import ensure_current_schema

            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            data, records = ensure_current_schema(data)  # explicit + recorded; never silent
            if records:
                audit = data.setdefault("audit", {"sequence": 0, "changes": []})
                for rec in records:
                    audit["sequence"] = int(audit.get("sequence", 0)) + 1
                    audit["changes"].append({
                        "sequence": audit["sequence"],
                        "tab": "migration",
                        "control": "schema.v1_to_v2",
                        "path": rec["path"],
                        "before": rec["before"],
                        "after": rec["after"],
                        "actor": "migration",
                        "reason": rec["rule"],
                    })
            self.state = StudioState.model_validate(data)
            if records:
                self.save_state()  # persist the migrated document (original values remain in the audit trail)
        return self.state

    def save_state(self, state: Optional[StudioState] = None) -> None:
        target_state = self.state if state is None else state
        rotated, evicted = rotate_audit_changes(target_state, max_entries=self.max_audit_changes)
        if self.state_path:
            import os
            import tempfile

            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            if evicted:
                archive_path = self.state_path.with_name(f"{self.state_path.stem}-audit-archive.jsonl")
                batch = "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in evicted)
                with archive_path.open("a", encoding="utf-8") as afh:
                    afh.write(batch)
                    afh.flush()
                    os.fsync(afh.fileno())
            payload = json.dumps(
                rotated.model_dump(mode="json", by_alias=True), indent=2, ensure_ascii=False
            ) + "\n"
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.state_path.parent),
                prefix=f".{self.state_path.name}.",
                suffix=".tmp",
            )
            tmp_path = Path(tmp_name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(payload)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp_path, self.state_path)
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
        self.state = rotated

    # ---- the single write gate ----
    def set_control(self, *, tab: str, control: str, path: str, value: Any) -> StudioState:
        self.state = apply_change(self.state, tab=tab, control=control, path=path, value=value)
        return self.state

    # ---- template layer (INV-042): overrides = typed leaves differing from the layer ----
    @staticmethod
    def template_overridden_fields(state: StudioState) -> List[str]:
        from .controls import schema_leaves

        defaults = StudioState().model_dump(mode="json", by_alias=True)
        current = state.model_dump(mode="json", by_alias=True)

        def leaves_of(node: Any, prefix: str, out: Dict[str, Any]) -> None:
            if isinstance(node, dict) and set(node) == {"value", "unit"}:
                out[prefix] = node  # typed Length — ONE leaf (never descend)
            elif isinstance(node, dict):
                for k, v in node.items():
                    leaves_of(v, f"{prefix}.{k}" if prefix else k, out)
            else:
                out[prefix] = node

        cur: Dict[str, Any] = {}
        base: Dict[str, Any] = {}
        leaves_of(current.get("page", {}), "page", cur)
        leaves_of(current.get("typography", {}), "typography", cur)
        leaves_of(defaults.get("page", {}), "page", base)
        leaves_of(defaults.get("typography", {}), "typography", base)
        return sorted(k for k in cur if k in base and cur[k] != base[k])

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

    # ---- registries (INV-036: queried, never hardcoded) ----
    def list_fonts(self) -> List[Dict[str, Any]]:
        """Font registry rows: [{family, scripts[], path, license, source}]."""
        from .registry import list_fonts

        return [row.model_dump() for row in list_fonts()]

    def list_templates(self) -> List[Dict[str, Any]]:
        """Template registry rows: [{id, version, label, path}]."""
        from .registry import list_templates

        return [row.model_dump() for row in list_templates()]

    def typography_warnings(self) -> List[str]:
        """INV-035 warn-only surface: declared scripts vs the font stack."""
        from .registry import script_warnings

        t = self.state.typography
        return script_warnings(t.lang_extras, t.font_stack)

    # ---- import pipeline (MVP 02 gap 1) ----
    def run_import(self, *, tab: str = "import", control: str = "import.run") -> Dict[str, Any]:
        """Run the FULL per-source pipeline over ``import.sources[]`` and
        persist the validation report through the audited write path.
        Returns the report dict (steps 1-9 — see import_pipeline)."""
        from .import_pipeline import run_import as _run
        from .state import apply_change

        cfg = self.state.import_
        report = _run(cfg.sources, schemes=cfg.link_extraction.schemes)
        # step 8 — candidate registration (candidates only; operator decision
        # required before anything ships — INV-024).  Re-import is a fresh,
        # deterministic registration (same sources -> same candidate rows).
        if cfg.link_extraction.enabled and report.extracted_links:
            self.ingest_extraction(report.extracted_links)
        # step 9 — validation report into state (audited action effect)
        self.state = apply_change(self.state, tab=tab, control=control,
                                  path="import.validation", value=report.to_validation())
        return report.model_dump()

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
        prev_marketing: Dict[str, List[MarketingCandidate]] = {}
        for c in state.marketing.candidates:
            prev_marketing.setdefault(c.href, []).append(c)
        prev_community: Dict[str, List[CommunityCandidate]] = {}
        for c in state.community.candidates:
            prev_community.setdefault(c.href, []).append(c)

        used_m_ids = {c.id for c in state.marketing.candidates}
        used_c_ids = {c.id for c in state.community.candidates}

        def _next_id(prefix: str, used: set[str], hint_i: int) -> str:
            cand_id = f"{prefix}{hint_i}"
            while cand_id in used:
                hint_i += 1
                cand_id = f"{prefix}{hint_i}"
            used.add(cand_id)
            return cand_id

        m_items: List[Tuple[int, int, MarketingCandidate]] = []
        c_items: List[Tuple[int, int, CommunityCandidate]] = []
        for i, item in enumerate(extracted, start=1):
            href = item.get("href", "")
            cls = classify_link(
                href=href,
                anchor_text=item.get("anchor_text", ""),
                rel=item.get("rel", ""),
                position=item.get("position", "inline"),
                source_id=item.get("source_id", ""),
            )
            common = {
                "source": item.get("source", f"import:anchor:{i}"),
                "anchor_text": item.get("anchor_text", ""),
                "href": href,
                "state": "candidate",
                "order": i,
                "classification": {"hint": cls["hint"], "operator": cls["operator"]},
            }
            if cls["hint"] == "marketing":
                queue = prev_marketing.get(href)
                if queue:
                    prior = queue.pop(0)
                    common["state"] = prior.state
                    common["order"] = prior.order
                    m_items.append((0, prior.order, MarketingCandidate(
                        id=prior.id,
                        funnel_stage=prior.funnel_stage,
                        platform_hint=prior.platform_hint,
                        utm=prior.utm,
                        **common,
                    )))
                else:
                    m_items.append((1, i, MarketingCandidate(id=_next_id("m", used_m_ids, i), **common)))
            elif cls["hint"] == "community":
                queue_c = prev_community.get(href)
                if queue_c:
                    prior_c = queue_c.pop(0)
                    common["state"] = prior_c.state
                    common["order"] = prior_c.order
                    c_items.append((0, prior_c.order, CommunityCandidate(
                        id=prior_c.id,
                        platform=prior_c.platform,
                        icon=prior_c.icon,
                        label=prior_c.label or item.get("anchor_text", ""),
                        **common,
                    )))
                else:
                    c_items.append((1, i, CommunityCandidate(
                        id=_next_id("c", used_c_ids, i),
                        label=item.get("anchor_text", ""),
                        **common,
                    )))
            # informational links are NOT funnel/community candidates

        m_items.sort(key=lambda row: (row[0], row[1]))
        c_items.sort(key=lambda row: (row[0], row[1]))
        marketing = [row[2].model_copy(update={"order": pos}) for pos, row in enumerate(m_items)]
        community = [row[2].model_copy(update={"order": pos}) for pos, row in enumerate(c_items)]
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
