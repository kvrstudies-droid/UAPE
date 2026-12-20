"""UAPE Operator Studio — MVP 01 (NiceGUI, MIT).

Ten tabs.  Every control binds 1:1 to a state path through
``OperatorStateAdapter.set_control`` (the only write gate — INV-017/020).
Every default is visible (INV-021).  Header/footer picker shows ACCEPTED
links only (INV-025); manual URLs are recorded.  Previews reflect RESOLVED
metadata (INV-032).  Publish state is backend-owned: the UI exposes export,
target toggles, and retry policy — never a state mutation.

Run:  PYTHONPATH=src:.:. python3 studio_app.py
"""
from __future__ import annotations

import html as html_mod
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from nicegui import app, ui

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.controls import CONTROLS, control_by_path
from uape_layout.studio.metadata import validate
from uape_layout.studio.render import page_diagram_svg, preview_strip_svg
from uape_layout.studio.state import StudioState, get_path

CONTROLS_BY_ID = {c.control_id: c for c in CONTROLS}
EXPORT_DIR = Path("studio-exports")


def _svg_uri(svg: str) -> str:
    import base64

    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


class StudioUI:
    def __init__(self, adapter: Optional[OperatorStateAdapter] = None):
        self.adapter = adapter or OperatorStateAdapter(state_path=Path("studio-state.json"))
        self.adapter.load_state()
        self.refresh_hooks: List[Any] = []

    @property
    def state(self) -> StudioState:
        return self.adapter.state

    # ---- the single write gate (every widget funnels through here) ----
    def write(self, tab: str, control_id: str, path: str, value: Any) -> None:
        if value == {"_reset": True}:
            from uape_layout.studio.state import reset_section

            self.adapter.state = reset_section(self.adapter.state, tab=tab, section=path,
                                               reason="operator reset via UI")
        else:
            self.adapter.set_control(tab=tab, control=control_id, path=path, value=value)
        self.adapter.save_state()
        self.refresh()

    def refresh(self) -> None:
        for hook in self.refresh_hooks:
            hook()

    # ---- generic binder: widget factory per control kind ----
    def bind(self, parent, control_id: str, *, label: Optional[str] = None,
             path_override: Optional[str] = None, index: Optional[int] = None):
        c = CONTROLS_BY_ID[control_id]
        path = path_override or (c.path if index is None else c.path.replace("[]", f".{index}"))
        value = get_path(self.state, path) if "[]" not in path else None
        if value is None and c.default is not None and not isinstance(c.default, (dict, list)):
            value = get_path(self.state, path) if "[]" not in c.path else c.default
        tab_name = c.tab

        def commit(v):
            self.write(tab_name, control_id, path, v)

        if c.kind == "text":
            w = ui.input(label=label or c.control_id, value=value or "").classes("w-64")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "textarea":
            w = ui.textarea(label=label or c.control_id, value=value or "").classes("w-96")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "select":
            options = list(c.options)
            if value is not None and value not in options:
                options.append(value)  # legacy state value: shown, switchable (never crash)
            w = ui.select(options=options, value=value, label=label or c.control_id).classes("w-56")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "number":
            lo, hi = (c.validation or "").split("-") if "-" in (c.validation or "") else ("0", "100000")
            try:
                lo_v, hi_v = float(lo), float(hi)
            except ValueError:
                lo_v, hi_v = 0.0, 100000.0
            w = ui.number(label=label or c.control_id, value=value, min=lo_v, max=hi_v,
                          step=1.0 if (isinstance(value, int) or value is None) else 0.1).classes("w-40")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind in ("checkbox", "toggle"):
            w = ui.checkbox(label or c.control_id, value=bool(value))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "multiselect":
            options = list(c.options)
            for v in (value or []):
                if v not in options:
                    options.append(v)  # legacy state value: shown, switchable (never crash)
            w = ui.select(options=options, value=value or [], label=label or c.control_id,
                          multiple=True).classes("w-64")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "tag":
            w = ui.input(label=label or c.control_id, value=", ".join(value or []),
                         placeholder="comma-separated tags").classes("w-64")

            def commit_tags(v):
                commit([t.strip() for t in (v or "").split(",") if t.strip()])

            w.on_value_change(lambda e: commit_tags(e.value))
            return w
        if c.kind == "date":
            w = ui.input(label=label or c.control_id, value=value or "",
                         placeholder="YYYY-MM-DD").classes("w-48")
            w.on_value_change(lambda e: commit(e.value or None))
            return w
        if c.kind == "url":
            w = ui.input(label=label or c.control_id, value=value or "",
                         placeholder="https://...").classes("w-96")
            w.on_value_change(lambda e: commit(e.value or None))
            return w
        if c.kind == "color":
            w = ui.color_input(label=label or c.control_id, value=value or "#333333").classes("w-48")
            w.on_value_change(lambda e: commit(e.value))
            return w
        w = ui.label(f"{c.control_id}: {value}")
        return w

    # ---- action controls (audited through the same gate) ----
    def audited_action(self, tab: str, control_id: str, path: str, value: Any, label: str,
                       confirm: Optional[str] = None):
        def run():
            self.write(tab, control_id, path, value)
            ui.notify(f"{label} recorded", type="positive")

        return ui.button(label, on_click=run)

    # ==================================================================
    # TAB 1 — Page Setup
    # ==================================================================
    def tab_page_setup(self):
        with ui.column().classes("gap-2 p-4"):
            ui.label("Page Setup").classes("text-xl font-bold")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.paper")
                self.bind(self, "page.orientation")
                self.bind(self, "page.numbering.style")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.margin.top")
                self.bind(self, "page.margin.bottom")
                self.bind(self, "page.margin.left")
                self.bind(self, "page.margin.right")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.bleed.top")
                self.bind(self, "page.bleed.bottom")
                self.bind(self, "page.bleed.inside")
                self.bind(self, "page.bleed.outside")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.columns")
                self.bind(self, "page.facing")
                self.bind(self, "page.numbering.start")
                template_select = self.bind(self, "template.id")

                def sync_template_version(e):
                    self.write("page_setup", "template.id", "template.id", e.value)
                    for t in self.adapter.list_templates():
                        if t["id"] == e.value:
                            self.write("page_setup", "template.version", "template.version", t["version"])

                template_select.on_value_change(sync_template_version)
            with ui.row().classes("gap-4"):
                self.bind(self, "typography.base_family")
                self.bind(self, "typography.base_size")
                self.bind(self, "typography.line_height")
                self.bind(self, "typography.lang")
            with ui.row().classes("gap-4"):
                self.bind(self, "typography.lang_extras")
                self.bind(self, "typography.font_stack")
            script_warn = ui.column()

            def redraw_script_warnings():
                script_warn.clear()
                with script_warn:
                    for w in self.adapter.typography_warnings():
                        ui.label(f"INV-035 warning: {w}").classes("text-sm text-amber-700")

            self.refresh_hooks.append(redraw_script_warnings)
            redraw_script_warnings()
            diagram = ui.image("").classes("border")
            def redraw():
                diagram.set_source(_svg_uri(page_diagram_svg(self.state)))
            self.refresh_hooks.append(redraw)
            redraw()
            ui.label("Page diagram (live, computed from margin/bleed/paper state)").classes("text-sm text-gray-500")
            self.audited_action("page_setup", "page_setup.reset", "page", {"_reset": True},
                                "Reset page (audited reason recorded)")

    # ==================================================================
    # TAB 2 — Import
    # ==================================================================
    def tab_import(self):
        with ui.column().classes("gap-2 p-4"):
            ui.label("Import").classes("text-xl font-bold")
            self.bind(self, "import.dedupe_policy")
            self.bind(self, "import.collision_policy")
            with ui.row():
                self.bind(self, "import.link_extraction.enabled")
            self.bind(self, "import.link_extraction.schemes")
            upload = ui.upload(multiple=True, label="Import files (HTML / Markdown / text)",
                               auto_upload=True).classes("w-full max-w-xl")
            report = ui.column()
            summary = ui.label("No import run yet.")

            def on_upload(e):
                import base64

                from uape_layout.studio.import_pipeline import MAX_SOURCE_SIZE, ALLOWED_FORMATS

                sources = [dict(s) for s in self.state.import_.sources]
                rows: List[str] = []
                for f in e.files:
                    name = getattr(f, "name", "upload")
                    raw = f.content.read() if hasattr(f, "content") else b""
                    sources.append({
                        "name": name,
                        "data_b64": base64.b64encode(raw).decode("ascii"),
                    })
                    rows.append(f"queued source: {name} ({len(raw)} bytes)")
                self.write("import", "import.sources", "import.sources", sources)
                report.clear()
                with report:
                    for r in rows:
                        ui.label(r).classes("text-sm")
                    ui.label("Sources queued. Press \"Run import\" to run the full pipeline "
                             f"(format allowlist {ALLOWED_FORMATS}, max {MAX_SOURCE_SIZE // (1024 * 1024)} MB "
                             "per file; every failure is recorded — nothing is dropped).").classes("text-sm font-bold")

            def run_import():
                result = self.adapter.run_import()
                self.adapter.save_state()
                self.refresh()
                report.clear()
                with report:
                    status = result["status"]
                    ui.label(f"Validation report — status: {status}").classes(
                        "text-lg font-bold " + ("text-green-700" if status == "clean" else "text-amber-700"))
                    ui.label(f"files processed: {result['files_processed']} · links extracted: "
                             f"{result['links_extracted']} · figures detected: {result['figures_detected']} "
                             f"· candidates now: marketing={len(self.state.marketing.candidates)}, "
                             f"community={len(self.state.community.candidates)}").classes("text-sm")
                    for fr in result["files"]:
                        ui.label(f"[{fr['status']}] {fr['file']} ({fr['format']}) — "
                                 f"{fr['links_found']} links, {fr['figures_found']} figures, "
                                 f"{fr['fences_guarded']} AST-guarded fences").classes("text-sm")
                    for title, key in (("Errors", "errors"), ("Warnings", "warnings"),
                                       ("Rejections", "rejections")):
                        ui.label(f"{title} ({len(result[key])})").classes("font-bold text-sm")
                        if not result[key]:
                            ui.label("— none recorded —").classes("text-sm text-gray-500")
                        for entry in result[key]:
                            block = f" [{entry['block']}]" if entry.get("block") else ""
                            ui.label(f"{entry['file']}{block}: {entry['reason']}").classes("text-sm text-red-800"
                                                                                         if key != "warnings"
                                                                                         else "text-sm text-amber-800")
                    ui.label("Collision report (PR #16 — recorded, never silent)").classes("font-bold text-sm")
                    for row in result["collision_report"]:
                        ui.label(f"{row['original']} -> {row['canonical']} ({row['detail']})").classes("text-sm")
                    if not result["collision_report"]:
                        ui.label("— none —").classes("text-sm text-gray-500")
                    ui.label("Duplicate report (natural key + content hash)").classes("font-bold text-sm")
                    for row in result["duplicate_report"]:
                        ui.label(f"{row['original']} == {row['canonical']} ({row['detail']})").classes("text-sm")
                    if not result["duplicate_report"]:
                        ui.label("— none —").classes("text-sm text-gray-500")
                    sp = result["sandbox_policy"]
                    ui.label(f"Sandbox policy: {sp['detail']}").classes("text-sm")
                    ui.label("All extracted links are CANDIDATES — accept/reject in Marketing/Community "
                             "(operator decision required before any link ships).").classes("text-sm font-bold")

            ui.button("Run import (full pipeline)", on_click=run_import).classes("bg-blue-600 text-white")
            upload = ui.upload(multiple=True, label="Queue import files (Markdown / Typst / HTML / JSON)",
                               auto_upload=True).classes("w-full max-w-xl")
            report = ui.column()
            summary = ui.label("No import run yet.")

            upload.on_upload(on_upload)
            self.refresh_hooks.append(lambda: summary.set_text(
                f"Import state: kind={self.state.import_.kind}, "
                f"marketing={len(self.state.marketing.candidates)}, "
                f"community={len(self.state.community.candidates)}"))

    # ==================================================================
    # TAB 3 — Arrange
    # ==================================================================
    def tab_arrange(self):
        with ui.column().classes("gap-2 p-4"):
            ui.label("Arrange").classes("text-xl font-bold")
            with ui.row().classes("gap-4"):
                self.bind(self, "arrange.toc.depth")
                self.bind(self, "arrange.toc.placement")
                self.bind(self, "arrange.toc.label")
                self.bind(self, "arrange.toc.visible")
            with ui.row().classes("gap-4"):
                self.bind(self, "arrange.nav.enabled")
                self.bind(self, "arrange.nav.placement")
            tables = ui.column()

            def redraw_tables():
                tables.clear()
                with tables:
                    ui.label("Link candidates (operator decision mandatory)").classes("font-bold")
                    for kind in ("marketing", "community"):
                        for i, cand in enumerate(getattr(self.state, kind).candidates):
                            with ui.row().classes("items-center gap-2 text-sm"):
                                ui.label(f"[{kind[:4]}] {cand.anchor_text or cand.href}").classes("w-64 truncate")
                                ui.label(cand.state).classes("w-20 text-gray-600")
                                self.audited_action("arrange", f"{kind}.candidates[].state",
                                                    f"{kind}.candidates.{i}.state", "accepted", "Accept")
                                self.audited_action("arrange", f"{kind}.candidates[].state",
                                                    f"{kind}.candidates.{i}.state", "rejected", "Reject")
                                self.audited_action("arrange", f"{kind}.candidates[].order",
                                                    f"{kind}.candidates.{i}.order", max(cand.order - 1, 0), "Up")
                                self.audited_action("arrange", f"{kind}.candidates[].order",
                                                    f"{kind}.candidates.{i}.order", cand.order + 1, "Down")
                    ui.label("Duplicate resolutions (recorded, never silent)").classes("font-bold")
                    for i, res in enumerate(self.state.arrange.duplicates.resolutions):
                        ui.label(f"{res.get('original')} -> {res.get('canonical')} ({res.get('status')})").classes("text-sm")
                    ui.label("Tab fields").classes("font-bold")
                    for i, t in enumerate(self.state.arrange.tabs):
                        with ui.row().classes("items-center gap-2"):
                            self.bind(self, "arrange.tabs[].name", index=i)
                            self.bind(self, "arrange.tabs[].type", index=i)
                            self.bind(self, "arrange.tabs[].value", index=i)
                            self.bind(self, "arrange.tabs[].enabled", index=i)

            self.refresh_hooks.append(redraw_tables)
            redraw_tables()

    # ==================================================================
    # TABS 4/5 — Header / Footer (same builder)
    # ==================================================================
    def tab_header_footer(self, part: str):
        cfg_path = part
        with ui.column().classes("gap-2 p-4"):
            ui.label(part.capitalize()).classes("text-xl font-bold")
            with ui.row().classes("gap-4"):
                self.bind(self, f"{part}.enabled")
                self.bind(self, f"{part}.height")
                self.bind(self, f"{part}.ascent" if part == "header" else f"{part}.descent")
                self.bind(self, f"{part}.background.color")
            with ui.row().classes("gap-4"):
                self.bind(self, f"{part}.border.style")
                self.bind(self, f"{part}.border.width")
                self.bind(self, f"{part}.border.color")
                self.bind(self, f"{part}.visibility.first_page_only")
                self.bind(self, f"{part}.visibility.pages")
            strip = ui.image("").classes("border w-full")

            segments_box = ui.column().classes("w-full")

            def redraw_segments():
                strip.set_source(_svg_uri(preview_strip_svg(self.state, part, width=720, height=44)))
                segments_box.clear()
                cfg = self.state.header if part == "header" else self.state.footer
                with segments_box:
                    ui.label("Segments (add / remove / reorder)").classes("font-bold")
                    for i, seg in enumerate(cfg.segments):
                        with ui.card().classes("w-full p-2"):
                            with ui.row().classes("items-center gap-2"):
                                ui.label(f"Segment {i + 1}").classes("font-bold w-24")
                                self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                    _seg_list(cfg.segments, i, "up"), "Up")
                                self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                    _seg_list(cfg.segments, i, "down"), "Down")
                                self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                    _seg_list(cfg.segments, i, "remove"), "Remove")
                            with ui.row().classes("items-center gap-2"):
                                self.bind(self, f"{part}.segments[].text", index=i)
                                self.bind(self, f"{part}.segments[].tokens", index=i)
                                self.bind(self, f"{part}.segments[].align", index=i)
                                self.bind(self, f"{part}.segments[].color", index=i)
                                self.bind(self, f"{part}.segments[].uppercase", index=i)
                            with ui.row().classes("items-center gap-2"):
                                self.bind(self, f"{part}.segments[].font.family", index=i)
                                self.bind(self, f"{part}.segments[].font.size", index=i)
                                self.bind(self, f"{part}.segments[].font.weight", index=i)
                                self.bind(self, f"{part}.segments[].font.style", index=i)
                                self.bind(self, f"{part}.segments[].letter_spacing", index=i)
                            with ui.row().classes("items-center gap-2"):
                                self.bind(self, f"{part}.segments[].link.href", index=i,
                                          label="link href (manual URL recorded)")
                                self.bind(self, f"{part}.segments[].link.target", index=i)
                                self.bind(self, f"{part}.segments[].image.path", index=i)
                                self.bind(self, f"{part}.segments[].image.width", index=i)
                            with ui.row().classes("items-center gap-2"):
                                accepted = self.adapter.accepted_links()
                                picker = ui.select(
                                    options=[(a["id"], f"{a['label'] or a['href']} ({a['kind']})") for a in accepted],
                                    label="Accepted link picker (accepted only — INV-025)",
                                    value=None,
                                ).classes("w-96")

                                def pick(e, i=i):
                                    if e.value:
                                        for a in self.adapter.accepted_links():
                                            if a["id"] == e.value:
                                                self.write(part, f"{part}.segments[].link.href",
                                                           f"{part}.segments.{i}.link.href", a["href"])
                                picker.on_value_change(pick)
                    self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                        _seg_list(cfg.segments, 0, "add"), "Add segment")

            self.refresh_hooks.append(redraw_segments)
            redraw_segments()
            self.audited_action(part, f"{part}.reset", part, {"_reset": True},
                                f"Reset {part} (audited reason recorded)")

    # ==================================================================
    # TABS 6/7 — Marketing / Community (same builder)
    # ==================================================================
    def tab_link_candidates(self, kind: str):
        title = "Marketing Funneling" if kind == "marketing" else "Community Building"
        stages = ["capture", "lead", "intent", "carry"]
        platforms = (["X", "LinkedIn", "Facebook", "Instagram", "TikTok", "YouTube", "Pinterest", "other"]
                     if kind == "marketing" else
                     ["Discord", "Telegram", "WhatsApp", "YouTube", "Newsletter", "Forum", "Events", "Other"])
        stage_field = "funnel_stage" if kind == "marketing" else "platform"
        box = ui.column().classes("gap-2 p-4 w-full")

        def redraw():
            box.clear()
            with box:
                ui.label(title).classes("text-xl font-bold")
                cands = getattr(self.state, kind).candidates
                accepted_leads = [c for c in cands
                                  if c.state == "accepted" and getattr(c, "funnel_stage", "lead") == "lead"]
                if kind == "marketing" and len(accepted_leads) > 1:
                    ui.label(f"One clear action: {len(accepted_leads)} lead-stage links accepted — "
                             f"editorial guidance: reduce to a single primary action.").classes("text-orange-600 font-bold")
                for i, c in enumerate(cands):
                    with ui.card().classes("w-full p-2"):
                        with ui.row().classes("items-center gap-2 text-sm"):
                            ui.label(f"{c.anchor_text or c.href}").classes("w-72 truncate")
                            ui.label(c.classification.get("hint", "")).classes("w-24 text-gray-500")
                            ui.label(c.state).classes("w-20")
                            self.audited_action(kind, f"{kind}.candidates[].state",
                                                f"{kind}.candidates.{i}.state", "accepted", "Accept")
                            self.audited_action(kind, f"{kind}.candidates[].state",
                                                f"{kind}.candidates.{i}.state", "rejected", "Reject")
                            self.audited_action(kind, f"{kind}.candidates[].order",
                                                f"{kind}.candidates.{i}.order", max(c.order - 1, 0), "Up")
                            self.audited_action(kind, f"{kind}.candidates[].order",
                                                f"{kind}.candidates.{i}.order", c.order + 1, "Down")
                        with ui.row().classes("items-center gap-2"):
                            sel = ui.select(options=stages, value=getattr(c, stage_field, stages[0]),
                                            label=stage_field).classes("w-40")

                            def set_stage(e, i=i):
                                self.write(kind, f"{kind}.candidates[].{stage_field}",
                                           f"{kind}.candidates.{i}.{stage_field}", e.value)
                            sel.on_value_change(set_stage)
                            if kind == "marketing":
                                self.bind(self, "marketing.candidates[].platform_hint", index=i)
                                with ui.row().classes("items-center gap-1"):
                                    self.bind(self, "marketing.candidates[].utm.source", index=i)
                                    self.bind(self, "marketing.candidates[].utm.medium", index=i)
                                    self.bind(self, "marketing.candidates[].utm.campaign", index=i)
                                    self.bind(self, "marketing.candidates[].utm.content", index=i)
                                utm = c.utm
                                final = c.href
                                params = "&".join(f"{k}={v}" for k, v in
                                                  [("utm_source", utm.source), ("utm_medium", utm.medium),
                                                   ("utm_campaign", utm.campaign), ("utm_content", utm.content)]
                                                  if v)
                                if params:
                                    final += ("&" if "?" in final else "?") + params
                                ui.label(f"Final URL: {final}").classes("text-xs text-gray-600 break-all")
                            else:
                                self.bind(self, "community.candidates[].icon", index=i)
                                self.bind(self, "community.candidates[].label", index=i)
                ui.label("Accepted summary").classes("font-bold")
                accepted = [c for c in cands if c.state == "accepted"]
                for c in accepted:
                    ui.label(f"✓ {c.href}").classes("text-sm text-green-700")
                if not accepted:
                    ui.label("No links accepted — nothing ships (candidates are never auto-published).").classes("text-sm")
                self.audited_action(kind, f"{kind}.reset", kind, {"_reset": True},
                                    f"Reset {kind} (audited reason recorded)")

        self.refresh_hooks.append(redraw)
        redraw()

    # ==================================================================
    # TAB 8 — SEO & Metadata
    # ==================================================================
    def tab_seo(self):
        with ui.row().classes("p-4 gap-8 items-start"):
            with ui.column().classes("gap-2 w-96"):
                ui.label("A · Search").classes("text-lg font-bold")
                self.bind(self, "seo.title")
                self.bind(self, "seo.description")
                self.bind(self, "seo.canonical_url")
                self.bind(self, "seo.lang")
                self.bind(self, "seo.author")
                self.bind(self, "seo.publisher")
                with ui.row():
                    self.bind(self, "seo.robots.index")
                    self.bind(self, "seo.robots.follow")
                keywords_box = ui.row()

                def redraw_keywords():
                    keywords_box.clear()
                    with keywords_box:
                        for i, _kw in enumerate(self.state.seo.keywords):
                            self.bind(self, "seo.keywords", index=None,
                                      path_override=f"seo.keywords.{i}", label=f"keyword {i + 1}")

                self.refresh_hooks.append(redraw_keywords)
                redraw_keywords()
                self.audited_action("seo", "seo.keywords", "seo.keywords",
                                    self.state.seo.keywords + ["new-keyword"], "Add keyword")
                serp = ui.card().classes("w-full")

                validation = ui.column()

            with ui.column().classes("gap-2 w-96"):
                ui.label("B · Social").classes("text-lg font-bold")
                for cid in ("social.og.title", "social.og.description", "social.og.image",
                            "social.og.image_alt", "social.og.url", "social.og.type",
                            "social.twitter.card", "social.twitter.site", "social.twitter.creator",
                            "social.twitter.title", "social.twitter.description", "social.twitter.image"):
                    self.bind(self, cid)
                social = ui.card().classes("w-full")

            with ui.column().classes("gap-2 w-96"):
                ui.label("C · Structured Data").classes("text-lg font-bold")
                for cid in ("schema.type", "schema.headline", "schema.description", "schema.image",
                            "schema.author.name", "schema.author.url", "schema.publisher.name",
                            "schema.publisher.logo", "schema.date_published", "schema.date_modified",
                            "schema.main_entity", "schema.in_language"):
                    self.bind(self, cid)
                jsonld_box = ui.code("").classes("text-xs w-full bg-gray-100")

            with ui.column().classes("gap-2 w-96"):
                ui.label("D · Document Metadata").classes("text-lg font-bold")
                for cid in ("doc_meta.title", "doc_meta.description", "doc_meta.date",
                            "doc_meta.rights", "doc_meta.identifier", "doc_meta.pdfa"):
                    self.bind(self, cid)
                doc_box = ui.code("").classes("text-xs w-full bg-gray-100")

        def redraw_previews():
            out = self.adapter.derive(document_title=self.state.doc_meta.title or "Untitled Document",
                                      current_url=self.state.seo.canonical_url or "https://example.invalid/doc")
            sp = out["serp_preview"]
            serp.clear()
            with serp:
                ui.label("SERP preview (resolved values)").classes("font-bold")
                ui.label(sp["title"]).classes("text-blue-700 text-lg")
                ui.label(sp["url"]).classes("text-green-700 text-sm")
                ui.label(sp["description"]).classes("text-sm")
            card = out["social_card_preview"]
            social.clear()
            with social:
                ui.label("Social card preview (resolved values)").classes("font-bold")
                ui.label(f"{card['card']} · {card['site'] or '@site'}").classes("text-sm text-gray-500")
                ui.label(card["title"]).classes("font-bold")
                ui.label(card["description"]).classes("text-sm")
                if card["image"]:
                    ui.image(card["image"]).classes("w-full")
            jsonld_box.set_content(json_dumps(out["jsonld"]))
            doc_box.set_content(json_dumps(out["doc_metadata"]))
            validation.clear()
            with validation:
                rep = validate(self.state)
                for e in rep.errors:
                    ui.label(f"✖ {e['field']}: {e['message']}").classes("text-red-600 text-sm")
                for w in rep.warnings:
                    ui.label(f"⚠ {w['field']}: {w['message']}").classes("text-orange-600 text-sm")
                if not rep.errors and not rep.warnings:
                    ui.label("✓ No authoring-time validation issues").classes("text-green-700 text-sm")

        self.refresh_hooks.append(redraw_previews)
        redraw_previews()
        for panel, path, rid in (("A", "seo", "seo.reset"), ("B", "social", "seo.social_reset"),
                                 ("C", "schema", "seo.schema_reset"), ("D", "doc_meta", "seo.doc_meta_reset")):
            self.audited_action("seo", rid, path, {"_reset": True},
                                f"Reset panel {panel} (audited)")

    # ==================================================================
    # TAB 9 — Preview (READ-ONLY)
    # ==================================================================
    def tab_preview(self):
        col = ui.column().classes("gap-2 p-4 w-full")
        state_row = ui.row()

        def redraw():
            col.clear()
            with col:
                ui.label("Preview (read-only — reflect resolved output)").classes("text-xl font-bold")
                out = self.adapter.derive(document_title=self.state.doc_meta.title or "Untitled Document",
                                          current_url=self.state.seo.canonical_url or "https://example.invalid/doc",
                                          default_social_image=self.state.social.og.image)
                rep = validate(self.state)
                banner = "DEGRADED" if rep.errors else "READY"
                with state_row:
                    pass
                ui.label(f"Audit status: {self.state.audit.sequence} recorded actions · "
                         f"Diagnostics: {len(rep.errors)} errors / {len(rep.warnings)} warnings · "
                         f"Status: {banner}").classes("text-sm")
                if rep.errors:
                    ui.label("DEGRADED: validation errors block publish.").classes("bg-orange-100 text-orange-800 p-2")
                with ui.row().classes("w-full"):
                    ui.image(_svg_uri(out["header_strip_svg"])).classes("border w-full")
                with ui.row().classes("w-full"):
                    ui.image(_svg_uri(out["footer_strip_svg"])).classes("border w-full")
                with ui.row().classes("gap-4"):
                    ui.image(_svg_uri(page_diagram_svg(self.state))).classes("border")
                    with ui.column():
                        sp = out["serp_preview"]
                        ui.label("SERP (resolved)").classes("font-bold")
                        ui.label(sp["title"]).classes("text-blue-700")
                        ui.label(sp["url"]).classes("text-green-700 text-sm")
                        ui.label(sp["description"]).classes("text-sm")
                        card = out["social_card_preview"]
                        ui.label("Social card (resolved)").classes("font-bold")
                        ui.label(card["title"])
                        ui.label(card["description"]).classes("text-sm")
                with ui.row():
                    view = ui.select(options=["thumbnails", "single", "continuous"], value="single",
                                     label="view mode (preview-only)").classes("w-48")
                    zoom = ui.number(label="zoom (preview-only)", value=1.0, min=0.5, max=2.0, step=0.1).classes("w-40")
                    self.bind(self, "preview.page")
                pdf_card = ui.card().classes("w-full")
                with pdf_card:
                    ui.label("Live compiled PDF (from resolved state)").classes("font-bold")
                    pdf_frame = ui.html("").classes("w-full")

                def compile_pdf():
                    try:
                        EXPORT_DIR.mkdir(exist_ok=True)
                        import typst

                        source = build_typst_source(self.state, out["resolved"])
                        (EXPORT_DIR / "preview.typ").write_text(source, encoding="utf-8")
                        pdf_bytes = typst.compile(str(EXPORT_DIR / "preview.typ"))
                        (EXPORT_DIR / "preview.pdf").write_bytes(pdf_bytes)
                        pdf_frame.set_content(
                            f'<iframe src="/studio-files/preview.pdf" width="100%" height="480px"></iframe>')
                    except Exception as exc:  # noqa: BLE001
                        pdf_frame.set_content(f'<div class="text-orange-600">DEGRADED (no live PDF): '
                                              f'{html_mod.escape(str(exc))[:200]}</div>')

                compile_pdf()
        self.refresh_hooks.append(redraw)
        redraw()

    # ==================================================================
    # TAB 10 — Publish (backend-owned state; export + toggles + retry only)
    # ==================================================================
    def tab_publish(self):
        with ui.column().classes("gap-2 p-4 w-full"):
            ui.label("Publish").classes("text-xl font-bold")
            ui.label("Publication state is backend-owned. The studio exposes export, target toggles, "
                     "and retry policy only. Current state: draft").classes("text-sm text-gray-600")
            with ui.row().classes("gap-4"):
                self.bind(self, "publish.export_format")
                self.bind(self, "publish.missed_run_policy")
            targets_box = ui.column()

            def redraw_targets():
                targets_box.clear()
                with targets_box:
                    ui.label("Targets").classes("font-bold")
                    for i, t in enumerate(self.state.publish.targets):
                        with ui.row().classes("items-center gap-2"):
                            self.bind(self, "publish.targets[].enabled", index=i)
                            self.bind(self, "publish.targets[].platform", index=i)
                            self.bind(self, "publish.targets[].account", index=i)

            self.refresh_hooks.append(redraw_targets)
            redraw_targets()
            evidence = ui.code("").classes("text-xs bg-gray-100 w-full")

            def do_export():
                EXPORT_DIR.mkdir(exist_ok=True)
                out = self.adapter.derive(
                    document_title=self.state.doc_meta.title or "Untitled Document",
                    current_url=self.state.seo.canonical_url or "https://example.invalid/doc")
                fmt = self.state.publish.export_format
                try:
                    if fmt == "html":
                        html_doc = build_html_export(out)
                        (EXPORT_DIR / "export.html").write_text(html_doc, encoding="utf-8")
                        artifact = EXPORT_DIR / "export.html"
                        verified = True
                    else:
                        import typst

                        source = build_typst_source(self.state, out["resolved"])
                        (EXPORT_DIR / "export.typ").write_text(source, encoding="utf-8")
                        pdf_bytes = typst.compile(str(EXPORT_DIR / "export.typ"))
                        artifact = EXPORT_DIR / "export.pdf"
                        artifact.write_bytes(pdf_bytes)
                        verified = True  # live compile is the runtime check
                    payload = {
                        "export_format": fmt,
                        "artifact": str(artifact),
                        "artifact_sha256": sha256_file(artifact),
                        "idempotency_key": out_idempotency_key(self.state),
                        "resolved_metadata": out["resolved"],
                        "fallback_records": out["fallback_records"],
                        "state": "draft",  # backend-owned; never advanced by the UI
                    }
                    (EXPORT_DIR / "evidence.json").write_text(json_dumps(payload), encoding="utf-8")
                    evidence.set_content(json_dumps(payload))
                    ui.notify(f"Export complete: {artifact} (state remains backend-owned)", type="positive")
                except Exception as exc:  # noqa: BLE001
                    evidence.set_content(json_dumps({"export_format": fmt, "status": "REJECTED",
                                                  "detail": str(exc)}))
                    ui.notify(f"Export rejected: {exc}", type="negative")

            ui.button("Export", on_click=do_export).classes("bg-green-600 text-white")

            def do_retry():
                ui.notify("Retry only valid when state=uncertain and re-query confirms non-receipt "
                          "(current state: draft — no retry possible)", type="warning")

            ui.button("Retry (uncertain only)", on_click=do_retry)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _seg_list(segments, index: int, op: str) -> List[Dict[str, Any]]:
    data = [s.model_dump(mode="json") for s in segments]
    if op == "add":
        data.append({**data[-1], "id": f"s{len(data) + 1}", "text": ""} if data else {"id": "s1", "text": ""})
    elif op == "remove":
        if len(data) > 1:
            data.pop(index)
    elif op == "up" and index > 0:
        data[index - 1], data[index] = data[index], data[index - 1]
    elif op == "down" and index < len(data) - 1:
        data[index + 1], data[index] = data[index], data[index + 1]
    return data


def json_dumps(obj: Any) -> str:
    import json

    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str)


def sha256_file(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def out_idempotency_key(state: StudioState) -> str:
    import hashlib

    return "idem-" + hashlib.sha256(state.canonical_json().encode()).hexdigest()[:16]


def build_typst_source(state: StudioState, resolved: Dict[str, Any]) -> str:
    """Typst source with #set document(...) from RESOLVED metadata (reproducible:
    date emitted only when explicitly set)."""
    dm = resolved
    authors = dm["doc_meta.authors"] or []
    lines = [
        "#set document(title: " + repr(dm["doc_meta.title"] or "").replace("'", '"') + ",",
        "  author: (" + ", ".join('"' + a.replace('"', "") + '"' for a in authors) + "),",
    ]
    if dm["doc_meta.date"]:
        lines.append(f'  date: datetime(year: {int(dm["doc_meta.date"][:4])}, '
                     f'month: {int(dm["doc_meta.date"][5:7])}, day: {int(dm["doc_meta.date"][8:10])}),')
    font_stack = list(state.typography.font_stack) or [state.typography.base_family]
    font_tuple = "(" + ", ".join('"' + f.replace('"', "") + '"' for f in font_stack) + ")"
    lines += [
        "  keywords: (" + ", ".join('"' + k.replace('"', "") + '"' for k in dm["doc_meta.keywords"]) + "))",
        "#set page(paper: \"" + state.page.paper + "\", flipped: " +
        ("true" if state.page.orientation == "landscape" else "false") + ")",
        "#set text(lang: \"" + state.typography.lang + "\", font: " + font_tuple +
        ", size: " + str(state.typography.base_size) + ")",
        "#align(center)[#text(size: 18pt, weight: \"bold\")[\"" + (dm["doc_meta.title"] or "Untitled") + "\"]]",
        "",
        dm["seo.description"] or "",
    ]
    return "\n".join(lines)


def build_html_export(out: Dict[str, Any]) -> str:
    """HTML export emits ALL metadata from resolved values (every tag traced)."""
    head = []
    for tag, value, trace in out["og_tags"] + out["twitter_tags"]:
        head.append(f'<meta property="{tag}" content="{html_mod.escape(str(value))}" '
                    f'data-trace="{trace}">')
    for row in out["doc_metadata"]["html_meta"]:
        rel = "link" if row["name"] == "canonical" else "meta"
        if rel == "link":
            head.append(f'<link rel="canonical" href="{html_mod.escape(str(row["content"] or ""))}" '
                        f'data-trace="{row["trace"]}">')
        else:
            head.append(f'<meta name="{row["name"]}" content="{html_mod.escape(str(row["content"] or ""))}" '
                        f'data-trace="{row["trace"]}">')
    import json as _json

    head.append('<script type="application/ld+json">' + _json.dumps(out["jsonld"]) + "</script>")
    body = f"<h1>{html_mod.escape(str(out['resolved']['doc_meta.title'] or 'Untitled'))}</h1>\n"
    body += f"<p>{html_mod.escape(str(out['resolved']['seo.description'] or ''))}</p>\n"
    return ("<!DOCTYPE html>\n<html lang=\"" + str(out["resolved"]["seo.lang"] or "en") + "\">\n<head>\n"
            + "\n".join(head) + "\n</head>\n<body>\n" + body + "</body>\n</html>\n")


# --------------------------------------------------------------------------
def register_pages() -> StudioUI:
    studio = StudioUI()

    @ui.page("/")
    def index():
        ui.page_title("UAPE Operator Studio")
        with ui.header().classes("bg-slate-800 text-white"):
            ui.label("UAPE Operator Studio — MVP 01").classes("text-lg font-bold")
            ui.label("every action audited · nothing ships without operator decision").classes("text-sm opacity-80")
        with ui.tabs() as tabs:
            t1 = ui.tab("1 Page Setup")
            t2 = ui.tab("2 Import")
            t3 = ui.tab("3 Arrange")
            t4 = ui.tab("4 Header")
            t5 = ui.tab("5 Footer")
            t6 = ui.tab("6 Marketing")
            t7 = ui.tab("7 Community")
            t8 = ui.tab("8 SEO & Metadata")
            t9 = ui.tab("9 Preview")
            t10 = ui.tab("10 Publish")
        with ui.tab_panels(tabs, value=t1).classes("w-full"):
            with ui.tab_panel(t1):
                studio.tab_page_setup()
            with ui.tab_panel(t2):
                studio.tab_import()
            with ui.tab_panel(t3):
                studio.tab_arrange()
            with ui.tab_panel(t4):
                studio.tab_header_footer("header")
            with ui.tab_panel(t5):
                studio.tab_header_footer("footer")
            with ui.tab_panel(t6):
                studio.tab_link_candidates("marketing")
            with ui.tab_panel(t7):
                studio.tab_link_candidates("community")
            with ui.tab_panel(t8):
                studio.tab_seo()
            with ui.tab_panel(t9):
                studio.tab_preview()
            with ui.tab_panel(t10):
                studio.tab_publish()

    EXPORT_DIR.mkdir(exist_ok=True)
    app.add_static_files("/studio-files", str(EXPORT_DIR))
    return studio


STUDIO = register_pages()  # pages register on import (test tooling serves them)


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description="UAPE Operator Studio (MVP 01)")
    ap.add_argument("--host", default="0.0.0.0", help="bind address (default 0.0.0.0)")
    ap.add_argument("--port", type=int, default=8080, help="port (default 8080)")
    ap.add_argument("--show", action=argparse.BooleanOptionalAction, default=False,
                    help="open the browser (disable in headless environments)")
    args, _extra = ap.parse_known_args()  # tolerate foreign argv (test harness runs this file as __main__)
    ui.run(host=args.host, port=args.port, title="UAPE Operator Studio", show=args.show)


if __name__ in {"__main__", "__mp_main__"}:
    main()
