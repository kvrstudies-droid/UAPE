"""Control registry (MVP 01 §8) — every control as data.

One entry per state-bound control (path uses ``[]`` for list-item templates).
The pin-to-pin contract is machine-checked against this registry:

- INV-018: every registry path exists in the state schema; every schema leaf
  has exactly one state-bound control or an explicit ``no_ui`` annotation;
  no orphan controls, no orphan fields.
- INV-021: the registry carries every visible default (state defaults must
  agree with registry defaults).

``kind="read_only"`` binds a display to a state path without writing;
``kind="action"`` is a command whose effect is audited by the action handler.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel

from .registry import registry_options
from .state import StudioState
from .units import Length


@dataclass(frozen=True)
class Control:
    control_id: str
    tab: str
    path: str  # "" for actions
    kind: str  # select|toggle|text|textarea|number|length|color|multiselect|tag|date|url|table|list_editor|read_only|action|button
    default: Any = None
    options: Tuple[str, ...] = ()
    unit: str = ""
    validation: str = ""
    help: str = ""

    @property
    def i18n_key(self) -> str:
        """INV-039: one message key per control (label), by convention."""
        purpose = "action" if self.kind in ("action", "button") else "label"
        comp = self.control_id.replace("[]", "")
        if comp.startswith(self.tab + "."):
            comp = comp[len(self.tab) + 1:]
        return f"studio.{self.tab}.{comp}.{purpose}"

    @property
    def i18n_help_key(self) -> Optional[str]:
        if not self.help:
            return None
        comp = self.control_id.replace("[]", "")
        if comp.startswith(self.tab + "."):
            comp = comp[len(self.tab) + 1:]
        return f"studio.{self.tab}.{comp}.help"


def _hf_controls(prefix: str, tab: str, height_default: str, side: str) -> List[Control]:
    seg = f"{prefix}.segments[]"
    return [
        Control(f"{prefix}.enabled", tab, f"{prefix}.enabled", "toggle", True),
        Control(f"{prefix}.height", tab, f"{prefix}.height", "text", height_default, unit="length"),
        Control(f"{prefix}.{side}", tab, f"{prefix}.{side}", "text", "0.5cm", unit="length"),
        Control(f"{prefix}.background.color", tab, f"{prefix}.background.color", "color", "#ffffff"),
        Control(f"{prefix}.border.style", tab, f"{prefix}.border.style", "select", "none",
                options=registry_options(f"{prefix}.border.style")),
        Control(f"{prefix}.border.width", tab, f"{prefix}.border.width", "text", "0pt", unit="length"),
        Control(f"{prefix}.border.color", tab, f"{prefix}.border.color", "color", "#000000"),
        Control(f"{prefix}.visibility.first_page_only", tab, f"{prefix}.visibility.first_page_only", "toggle", False),
        Control(f"{prefix}.visibility.pages", tab, f"{prefix}.visibility.pages", "select", "all",
                options=registry_options(f"{prefix}.visibility.pages")),
        Control(f"{prefix}.segments", tab, f"{prefix}.segments", "list_editor", "one empty"),
        Control(f"{seg}.text", tab, f"{seg}.text", "text", ""),
        Control(f"{seg}.tokens", tab, f"{seg}.tokens", "multiselect", [],
                options=registry_options(f"{seg}.tokens")),
        Control(f"{seg}.link.href", tab, f"{seg}.link.href", "url", None, help="accepted links only or manual URL (audited)"),
        Control(f"{seg}.link.target", tab, f"{seg}.link.target", "select", "_blank", options=registry_options(f"{seg}.link.target")),
        Control(f"{seg}.image.path", tab, f"{seg}.image.path", "text", None),
        Control(f"{seg}.image.width", tab, f"{seg}.image.width", "text", None, unit="length"),
        Control(f"{seg}.align", tab, f"{seg}.align", "select", "left", options=registry_options(f"{seg}.align")),
        Control(f"{seg}.font.family", tab, f"{seg}.font.family", "select", "Libertinus Serif",
                options=registry_options(f"{seg}.font.family")),
        Control(f"{seg}.font.size", tab, f"{seg}.font.size", "text", "9pt", unit="length"),
        Control(f"{seg}.font.weight", tab, f"{seg}.font.weight", "select", "normal", options=registry_options(f"{seg}.font.weight")),
        Control(f"{seg}.font.style", tab, f"{seg}.font.style", "select", "normal", options=registry_options(f"{seg}.font.style")),
        Control(f"{seg}.color", tab, f"{seg}.color", "color", "#333333"),
        Control(f"{seg}.uppercase", tab, f"{seg}.uppercase", "toggle", False),
        Control(f"{seg}.letter_spacing", tab, f"{seg}.letter_spacing", "text", "0pt", unit="length"),
    ]


CONTROLS: List[Control] = [
    # ---- Tab 1 Page Setup (schema 2.0.0: typed lengths, media/trim, one vocabulary) ----
    Control("page.media", "page_setup", "page.media", "select", "a4",
            options=registry_options("page.media"), help="stock sheet size"),
    Control("page.trim.width", "page_setup", "page.trim.width", "length",
            {"value": 210.0, "unit": "mm"}, unit="length", help="finished page width (trim)"),
    Control("page.trim.height", "page_setup", "page.trim.height", "length",
            {"value": 297.0, "unit": "mm"}, unit="length", help="finished page height (trim)"),
    Control("page.orientation", "page_setup", "page.orientation", "select", "portrait",
            options=registry_options("page.orientation")),
    Control("page.bleed_preset", "page_setup", "page.bleed_preset", "select", "none",
            options=registry_options("page.bleed_preset"), help="standard = 0.125in (3.175mm)"),
    Control("page.bleed.top", "page_setup", "page.bleed.top", "length",
            {"value": 0.0, "unit": "mm"}, unit="length", help="0..20mm"),
    Control("page.bleed.bottom", "page_setup", "page.bleed.bottom", "length",
            {"value": 0.0, "unit": "mm"}, unit="length", help="0..20mm"),
    Control("page.bleed.inside", "page_setup", "page.bleed.inside", "length",
            {"value": 0.0, "unit": "mm"}, unit="length", help="0..20mm"),
    Control("page.bleed.outside", "page_setup", "page.bleed.outside", "length",
            {"value": 0.0, "unit": "mm"}, unit="length", help="0..20mm"),
    Control("page.margin.top", "page_setup", "page.margin.top", "length",
            {"value": 2.5, "unit": "cm"}, unit="length"),
    Control("page.margin.bottom", "page_setup", "page.margin.bottom", "length",
            {"value": 2.5, "unit": "cm"}, unit="length"),
    Control("page.margin.inside", "page_setup", "page.margin.inside", "length",
            {"value": 2.0, "unit": "cm"}, unit="length", help="binding side"),
    Control("page.margin.outside", "page_setup", "page.margin.outside", "length",
            {"value": 2.0, "unit": "cm"}, unit="length", help="fore-edge side"),
    Control("page.margin.gutter", "page_setup", "page.margin.gutter", "length",
            {"value": 0.0, "unit": "mm"}, unit="length", help="extra binding allowance"),
    Control("page.margin.sides_locked", "page_setup", "page.margin.sides_locked", "toggle", True,
            help="edit paired sides together"),
    Control("page.columns", "page_setup", "page.columns", "number", 1, validation="1-3",
            help="text columns (emitted as a columns block)"),
    Control("page.facing", "page_setup", "page.facing", "toggle", False,
            help="facing pages; margins use inside/outside (Typst binding)"),
    Control("page.numbering.format", "page_setup", "page.numbering.format", "select", "decimal",
            options=registry_options("page.numbering.format")),
    Control("page.numbering.start", "page_setup", "page.numbering.start", "number", 1,
            validation="0-100000"),
    Control("page.unit_display", "page_setup", "page.unit_display", "select", "mm",
            options=registry_options("page.unit_display"), help="display units"),
    Control("typography.font.family", "page_setup", "typography.font.family", "select",
            "Libertinus Serif", options=registry_options("typography.font.family")),
    Control("typography.font.size", "page_setup", "typography.font.size", "length",
            {"value": 11.0, "unit": "pt"}, unit="length", help="6..72pt"),
    Control("typography.line_spacing", "page_setup", "typography.line_spacing", "number", 1.4,
            validation="0.8-3.0", help="multiplier; emitter converts to Typst leading"),
    Control("typography.lang", "page_setup", "typography.lang", "select", "en",
            options=registry_options("typography.lang")),
    Control("typography.lang_extras", "page_setup", "typography.lang_extras", "multiselect", [],
            options=registry_options("typography.lang_extras"),
            help="additional ISO 639-1 languages (mixed-script, e.g. te + en)"),
    Control("typography.font_stack", "page_setup", "typography.font_stack", "multiselect",
            ["Libertinus Serif", "Noto Sans Telugu"], options=registry_options("typography.font_stack"),
            help="ordered fallback font chain (registry families; INV-035 checks script coverage)"),
    Control("template.id", "page_setup", "template.id", "select", "current",
            options=registry_options("template.id")),
    Control("template.version", "page_setup", "template.version", "read_only", "1.0.0"),
    Control("template.applied_hash", "page_setup", "template.applied_hash", "read_only", ""),
    Control("template.overridden_fields", "page_setup", "template.overridden_fields", "read_only", []),
    Control("page_setup.diagram", "page_setup", "", "read_only", None, help="live page diagram (derived)"),
    Control("page_setup.reset", "page_setup", "", "action", None, help="reset page.* (audited)"),
    Control("page_setup.reset_typography", "page_setup", "", "action", None,
            help="reset typography.* (audited)"),
    Control("page_setup.header_footer_card", "page_setup", "", "read_only", None,
            help="read-only ownership card linking to Header/Footer tabs (INV-038)"),

    # ---- Tab 2 Import ----
    Control("import.sources", "import", "import.sources", "table", []),
    Control("import.kind", "import", "import.kind", "text", "current-affairs"),
    Control("import.dedupe_policy", "import", "import.dedupe_policy", "select", "report",
            options=registry_options("import.dedupe_policy")),
    Control("import.collision_policy", "import", "import.collision_policy", "select", "namespace",
            options=registry_options("import.collision_policy")),
    Control("import.link_extraction.enabled", "import", "import.link_extraction.enabled", "toggle", True),
    Control("import.link_extraction.schemes", "import", "import.link_extraction.schemes", "multiselect",
            ["http", "https", "mailto", "tel"], options=registry_options("import.link_extraction.schemes")),
    Control("import.run", "import", "", "action", None, help="run import (audited)"),
    Control("import.progress", "import", "", "read_only", None),
    Control("import.validation_report", "import", "", "read_only", None),
    Control("import.collision_report", "import", "", "read_only", None),
    Control("import.accept_all_collisions", "import", "", "action", None,
            help="records acceptance in arrange.duplicates.resolutions (audited)"),
    Control("import.reject_all", "import", "", "action", None, help="leaves pending (degraded marker, audited)"),

    # ---- Tab 3 Arrange ----
    Control("header.segments[].id", "header", "header.segments[].id", "read_only", ""),
    Control("footer.segments[].id", "footer", "footer.segments[].id", "read_only", ""),
    Control("marketing.candidates[].id", "marketing", "marketing.candidates[].id", "read_only", ""),
    Control("marketing.candidates[].source", "marketing", "marketing.candidates[].source", "read_only", "manual"),
    Control("marketing.candidates[].anchor_text", "marketing", "marketing.candidates[].anchor_text", "read_only", ""),
    Control("marketing.candidates[].href", "marketing", "marketing.candidates[].href", "read_only", ""),
    Control("marketing.candidates[].classification", "marketing", "marketing.candidates[].classification", "read_only", {"hint": "marketing", "operator": None}),
    Control("community.candidates[].id", "community", "community.candidates[].id", "read_only", ""),
    Control("community.candidates[].source", "community", "community.candidates[].source", "read_only", "manual"),
    Control("community.candidates[].anchor_text", "community", "community.candidates[].anchor_text", "read_only", ""),
    Control("community.candidates[].href", "community", "community.candidates[].href", "read_only", ""),
    Control("community.candidates[].classification", "community", "community.candidates[].classification", "read_only", {"hint": "community", "operator": None}),
    Control("arrange.toc.depth", "arrange", "arrange.toc.depth", "number", 3),
    Control("arrange.toc.placement", "arrange", "arrange.toc.placement", "select", "front", options=registry_options("arrange.toc.placement")),
    Control("arrange.toc.label", "arrange", "arrange.toc.label", "text", "Contents"),
    Control("arrange.toc.visible", "arrange", "arrange.toc.visible", "toggle", True),
    Control("arrange.nav.enabled", "arrange", "arrange.nav.enabled", "toggle", True),
    Control("arrange.nav.placement", "arrange", "arrange.nav.placement", "select", "sidebar",
            options=registry_options("arrange.nav.placement")),
    Control("arrange.links.candidates", "arrange", "arrange.links.candidates", "table", []),
    Control("arrange.duplicates.resolutions", "arrange", "arrange.duplicates.resolutions", "table", []),
    Control("arrange.tabs", "arrange", "arrange.tabs", "list_editor", []),
    Control("arrange.tabs[].name", "arrange", "arrange.tabs[].name", "text", ""),
    Control("arrange.tabs[].type", "arrange", "arrange.tabs[].type", "select", "custom",
            options=registry_options("arrange.tabs[].type")),
    Control("arrange.tabs[].value", "arrange", "arrange.tabs[].value", "text", ""),
    Control("arrange.tabs[].enabled", "arrange", "arrange.tabs[].enabled", "toggle", True),
    Control("arrange.finalization", "arrange", "arrange.finalization", "table", {}),
    Control("arrange.reset", "arrange", "", "action", None, help="resets arrange.* (audited)"),

    # ---- Tab 4 Header / Tab 5 Footer ----
    *_hf_controls("header", "header", "1.2cm", "ascent"),
    Control("header.preview_strip", "header", "", "read_only", None, help="live header strip (derived)"),
    Control("header.reset", "header", "", "action", None, help="resets header.* (audited)"),
    *_hf_controls("footer", "footer", "1cm", "descent"),
    Control("footer.preview_strip", "footer", "", "read_only", None, help="live footer strip (derived)"),
    Control("footer.reset", "footer", "", "action", None, help="resets footer.* (audited)"),

    # ---- Tab 6 Marketing ----
    Control("marketing.candidates", "marketing", "marketing.candidates", "table", []),
    Control("marketing.candidates[].state", "marketing", "marketing.candidates[].state", "select", "candidate",
            options=registry_options("marketing.candidates[].state")),
    Control("marketing.candidates[].order", "marketing", "marketing.candidates[].order", "number", 1),
    Control("marketing.candidates[].funnel_stage", "marketing", "marketing.candidates[].funnel_stage", "select", "lead",
            options=registry_options("marketing.candidates[].funnel_stage")),
    Control("marketing.candidates[].platform_hint", "marketing", "marketing.candidates[].platform_hint", "select", "other",
            options=registry_options("marketing.candidates[].platform_hint")),
    Control("marketing.candidates[].utm.source", "marketing", "marketing.candidates[].utm.source", "text", None),
    Control("marketing.candidates[].utm.medium", "marketing", "marketing.candidates[].utm.medium", "text", None),
    Control("marketing.candidates[].utm.campaign", "marketing", "marketing.candidates[].utm.campaign", "text", None),
    Control("marketing.candidates[].utm.content", "marketing", "marketing.candidates[].utm.content", "text", None),
    Control("marketing.utm_preview", "marketing", "", "read_only", None),
    Control("marketing.add_manual", "marketing", "", "action", None, help="manual entry; source=manual (audited)"),
    Control("marketing.accepted_summary", "marketing", "", "read_only", None),
    Control("marketing.one_clear_action", "marketing", "", "read_only", None),
    Control("marketing.reset", "marketing", "", "action", None, help="resets marketing.* (audited)"),

    # ---- Tab 7 Community ----
    Control("community.candidates", "community", "community.candidates", "table", []),
    Control("community.candidates[].state", "community", "community.candidates[].state", "select", "candidate",
            options=registry_options("community.candidates[].state")),
    Control("community.candidates[].order", "community", "community.candidates[].order", "number", 1),
    Control("community.candidates[].platform", "community", "community.candidates[].platform", "select", "other",
            options=registry_options("community.candidates[].platform")),
    Control("community.candidates[].icon", "community", "community.candidates[].icon", "select", "platform",
            options=registry_options("community.candidates[].icon")),
    Control("community.candidates[].label", "community", "community.candidates[].label", "text", ""),
    Control("community.add_manual", "community", "", "action", None, help="manual entry; source=manual (audited)"),
    Control("community.accepted_summary", "community", "", "read_only", None),
    Control("community.coverage", "community", "", "read_only", None),
    Control("community.reset", "community", "", "action", None, help="resets community.* (audited)"),

    # ---- Tab 8 SEO & Metadata ----
    Control("seo.enabled", "seo", "seo.enabled", "toggle", True),
    Control("seo.title", "seo", "seo.title", "text", None, validation="title_len"),
    Control("seo.description", "seo", "seo.description", "textarea", None, validation="description_len"),
    Control("seo.keywords", "seo", "seo.keywords", "tag", [], validation="keywords_count"),
    Control("seo.canonical_url", "seo", "seo.canonical_url", "url", None, validation="canonical_url"),
    Control("seo.robots.index", "seo", "seo.robots.index", "toggle", True),
    Control("seo.robots.follow", "seo", "seo.robots.follow", "toggle", True),
    Control("seo.lang", "seo", "seo.lang", "select", "en", options=registry_options("seo.lang")),
    Control("seo.author", "seo", "seo.author", "text", None),
    Control("seo.publisher", "seo", "seo.publisher", "text", None),
    Control("seo.serp_preview", "seo", "", "read_only", None),
    Control("seo.reset", "seo", "", "action", None, help="resets seo.* (audited)"),
    Control("social.og.enabled", "seo", "social.og.enabled", "toggle", True),
    Control("social.og.title", "seo", "social.og.title", "text", None),
    Control("social.og.description", "seo", "social.og.description", "textarea", None),
    Control("social.og.image", "seo", "social.og.image", "text", None, validation="asset_exists"),
    Control("social.og.image_alt", "seo", "social.og.image_alt", "text", ""),
    Control("social.og.url", "seo", "social.og.url", "url", None, validation="url_syntax"),
    Control("social.og.type", "seo", "social.og.type", "select", "article",
            options=registry_options("social.og.type")),
    Control("social.twitter.enabled", "seo", "social.twitter.enabled", "toggle", True),
    Control("social.twitter.card", "seo", "social.twitter.card", "select", "summary_large_image",
            options=registry_options("social.twitter.card")),
    Control("social.twitter.site", "seo", "social.twitter.site", "text", "", validation="handle"),
    Control("social.twitter.creator", "seo", "social.twitter.creator", "text", "", validation="handle"),
    Control("social.twitter.title", "seo", "social.twitter.title", "text", None),
    Control("social.twitter.description", "seo", "social.twitter.description", "textarea", None),
    Control("social.twitter.image", "seo", "social.twitter.image", "text", None, validation="asset_exists"),
    Control("seo.social_card_preview", "seo", "", "read_only", None),
    Control("seo.social_reset", "seo", "", "action", None, help="resets social.* (audited)"),
    Control("schema.enabled", "seo", "schema.enabled", "toggle", True),
    Control("schema.type", "seo", "schema.type", "select", "blog_posting",
            options=registry_options("schema.type")),
    Control("schema.headline", "seo", "schema.headline", "text", None),
    Control("schema.description", "seo", "schema.description", "textarea", None),
    Control("schema.image", "seo", "schema.image", "text", None, validation="asset_exists"),
    Control("schema.author.name", "seo", "schema.author.name", "text", None),
    Control("schema.author.url", "seo", "schema.author.url", "url", None, validation="url_syntax"),
    Control("schema.publisher.name", "seo", "schema.publisher.name", "text", None),
    Control("schema.publisher.logo", "seo", "schema.publisher.logo", "text", None, validation="asset_exists"),
    Control("schema.date_published", "seo", "schema.date_published", "date", None, validation="iso_date"),
    Control("schema.date_modified", "seo", "schema.date_modified", "date", None, validation="iso_date"),
    Control("schema.main_entity", "seo", "schema.main_entity", "url", None, validation="url_syntax"),
    Control("schema.in_language", "seo", "schema.in_language", "select", None,
            options=registry_options("schema.in_language")),
    Control("schema.keywords", "seo", "schema.keywords", "tag", []),
    Control("schema.word_count", "seo", "schema.word_count", "read_only", None),
    Control("seo.jsonld_preview", "seo", "", "read_only", None),
    Control("seo.schema_reset", "seo", "", "action", None, help="resets schema.* (audited)"),
    Control("doc_meta.title", "seo", "doc_meta.title", "text", None),
    Control("doc_meta.authors", "seo", "doc_meta.authors", "tag", []),
    Control("doc_meta.description", "seo", "doc_meta.description", "textarea", None),
    Control("doc_meta.keywords", "seo", "doc_meta.keywords", "tag", []),
    Control("doc_meta.date", "seo", "doc_meta.date", "date", None, validation="iso_date"),
    Control("doc_meta.rights", "seo", "doc_meta.rights", "text", None),
    Control("doc_meta.identifier", "seo", "doc_meta.identifier", "text", None),
    Control("doc_meta.creator", "seo", "doc_meta.creator", "text", "UAPE Studio"),
    Control("doc_meta.producer", "seo", "doc_meta.producer", "read_only", None),
    Control("doc_meta.pdfa", "seo", "doc_meta.pdfa", "toggle", False),
    Control("seo.doc_meta_summary", "seo", "", "read_only", None),
    Control("seo.doc_meta_reset", "seo", "", "action", None, help="resets doc_meta.* (audited)"),

    # ---- Tab 9 Preview ----
    Control("preview.view_mode", "preview", "preview.view_mode", "select", "thumbnails",
            options=registry_options("preview.view_mode")),
    Control("preview.zoom", "preview", "preview.zoom", "number", 1.0),
    Control("preview.page", "preview", "preview.page", "number", 1),
    Control("preview.compile", "preview", "", "action", None, help="runs compile; updates preview"),
    Control("preview.audit_status", "preview", "", "read_only", None),
    Control("preview.diagnostics", "preview", "", "read_only", None),
    Control("preview.degraded_banner", "preview", "", "read_only", None),
    Control("preview.serp_preview", "preview", "", "read_only", None),
    Control("preview.social_card_preview", "preview", "", "read_only", None),
    Control("preview.refresh", "preview", "", "action", None, help="re-runs compile + audit"),

    # ---- Tab 10 Publish ----
    Control("publish.export_format", "publish", "publish.export_format", "select", "pdf",
            options=registry_options("publish.export_format")),
    Control("publish.export", "publish", "", "action", None, help="runs export; writes ExportRun record"),
    Control("publish.metadata_readiness", "publish", "", "read_only", None),
    Control("publish.targets", "publish", "publish.targets", "table", []),
    Control("publish.targets[].enabled", "publish", "publish.targets[].enabled", "toggle", False),
    Control("publish.targets[].platform", "publish", "publish.targets[].platform", "select", "file",
            options=registry_options("publish.targets[].platform")),
    Control("publish.targets[].account", "publish", "publish.targets[].account", "text", ""),
    Control("publish.target_state", "publish", "", "read_only", None),
    Control("publish.idempotency_key", "publish", "", "read_only", None),
    Control("publish.evidence", "publish", "", "read_only", None),
    Control("publish.retry", "publish", "", "action", None, help="only when uncertain + re-query confirms non-receipt"),
    Control("publish.missed_run_policy", "publish", "publish.missed_run_policy", "select", "catch-up-all",
            options=registry_options("publish.missed_run_policy")),
]

# ------------------------------------------------------------------
# Navigation-button (document tab) row ops — audited list mutations
# ------------------------------------------------------------------
def tab_list_op(tabs: Any, index: int, op: str) -> List[Dict[str, Any]]:
    """add / remove / up / down for arrange.tabs rows (navigation buttons)."""
    data = [t.model_dump(mode="json") if hasattr(t, "model_dump") else dict(t) for t in tabs]
    if op == "add":
        data.append({"name": f"nav-{len(data) + 1}", "type": "custom", "value": "", "enabled": True})
    elif op == "remove":
        data.pop(index)
    elif op == "up" and index > 0:
        data[index - 1], data[index] = data[index], data[index - 1]
    elif op == "down" and index < len(data) - 1:
        data[index + 1], data[index] = data[index], data[index + 1]
    return data


# State leaves with NO control — explicit annotations (INV-018 exemption list).
NO_UI: Dict[str, str] = {
    "schema_version": "system-owned version tag",
    "revision": "system-owned optimistic-lock counter",
    "preview.stale": "system-owned GeometryChanged marker (cleared by preview refresh/compile)",
    "audit.sequence": "system-owned audit trail (writes via apply_change only)",
    "audit.changes": "system-owned audit trail (writes via apply_change only)",
    "import.classification.rules_version": "version pin of the deterministic classifier",
    "import.validation.status": "import pipeline report (written by import.run action)",
    "import.validation.errors": "import pipeline report (written by import.run action)",
    "import.validation.warnings": "import pipeline report (written by import.run action)",
    "import.validation.rejections": "import pipeline report (written by import.run action)",
    "import.validation.files_processed": "import pipeline report (written by import.run action)",
    "import.validation.links_extracted": "import pipeline report (written by import.run action)",
    "import.validation.figures_detected": "import pipeline report (written by import.run action)",
    "import.validation.errors[].file": "import pipeline report entry (written by import.run action)",
    "import.validation.errors[].reason": "import pipeline report entry (written by import.run action)",
    "import.validation.errors[].block": "import pipeline report entry (written by import.run action)",
    "import.validation.warnings[].file": "import pipeline report entry (written by import.run action)",
    "import.validation.warnings[].reason": "import pipeline report entry (written by import.run action)",
    "import.validation.warnings[].block": "import pipeline report entry (written by import.run action)",
    "import.validation.rejections[].file": "import pipeline report entry (written by import.run action)",
    "import.validation.rejections[].reason": "import pipeline report entry (written by import.run action)",
    "import.validation.rejections[].block": "import pipeline report entry (written by import.run action)",
}


# --------------------------------------------------------------------------
# Schema-walk helpers (INV-018 / INV-021 machine checks)
# --------------------------------------------------------------------------
def schema_leaves() -> Dict[str, Any]:
    """Enumerate state-schema leaves as dotted paths (``[]`` for list items).

    Returns {path: default}.  List-of-model leaves use ``[]`` templates;
    list/dict primitives bind as one leaf (table/list_editor controls).
    """

    def walk(model: Any, prefix: str, out: Dict[str, Any]) -> None:
        for name, f in model.model_fields.items():
            key = f.alias or name  # serialization name (e.g. "import")
            path = f"{prefix}.{key}" if prefix else key
            ann = f.annotation
            origin = getattr(ann, "__origin__", None)
            args = getattr(ann, "__args__", ())
            try:
                default = f.get_default(call_default_factory=True)
            except Exception:  # noqa: BLE001
                default = None
            if origin in (list, List) and args and isinstance(args[0], type) and issubclass(args[0], BaseModel):
                out[path] = default  # collection leaf (list_editor/table controls)
                walk(args[0], f"{path}[]", out)
            elif ann is Length:
                out[path] = default.model_dump(mode="json") if isinstance(default, Length) else default
            elif isinstance(ann, type) and issubclass(ann, BaseModel):
                walk(ann, path, out)
            else:
                out[path] = default

    leaves: Dict[str, Any] = {}
    walk(StudioState, "", leaves)
    return leaves


def control_by_path() -> Dict[str, Control]:
    state_bound = [c for c in CONTROLS if c.path]
    mapping: Dict[str, Control] = {}
    for c in state_bound:
        if c.path in mapping:
            raise AssertionError(f"INV-018 violated: two controls bind {c.path!r}")
        mapping[c.path] = c
    return mapping


def check_control_coverage() -> List[str]:
    """INV-018 machine check.  Returns a list of violations (empty = PASS)."""
    problems: List[str] = []
    leaves = schema_leaves()
    bound = control_by_path()
    for path in bound:
        if path not in leaves:
            problems.append(f"orphan control {path!r} (no state field)")
    for path in leaves:
        if path in bound:
            continue
        if path in NO_UI:
            continue
        if path.replace("[]", "") in NO_UI:  # legacy scalar paths
            continue
        problems.append(f"orphan state field {path!r} (no control, no no_ui)")
    return problems
