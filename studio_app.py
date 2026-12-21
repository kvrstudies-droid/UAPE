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


class _RefreshHooks(list):
    """Hook list that pairs each hook with the NiceGUI client that registered it
    (registration always happens during a page build).  ``refresh`` then skips and
    prunes hooks of deleted clients so one dead session can never break ``write``
    for a live operator (zombie hooks previously raised mid-write)."""

    def append(self, hook):  # noqa: D102
        super().append((ui.context.client, hook))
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
        self.refresh_hooks = _RefreshHooks()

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
        alive = []
        for entry in self.refresh_hooks:
            owner, hook = entry
            if owner.is_deleted:
                continue  # disconnected session — drop its hook
            try:
                hook()
                alive.append(entry)
            except RuntimeError as exc:
                if "has been deleted" not in str(exc):
                    raise  # real bug — never swallow
                print(f"studio.refresh: dropped stale hook ({exc})", file=sys.stderr)
                continue
        self.refresh_hooks[:] = alive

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
            from uape_layout.studio.validation import validate_field

            findings = validate_field(path, v)
            blocking = [f for f in findings if f.severity == "error"]
            if blocking:
                with ui.context.client:
                    from uape_layout.studio.i18n import t as _t
                    ui.notify(_t(blocking[0].message_key), type="negative")
                return  # fail closed: invalid values never enter state
            self.write(tab_name, control_id, path, v)
            for f in findings:  # warnings inform, never block
                with ui.context.client:
                    from uape_layout.studio.i18n import t as _t
                    ui.notify(_t(f.message_key), type="warning")

        if c.kind == "text":
            w = ui.input(label=label or c.control_id, value=value or "").classes("w-64")
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "length":
            from uape_layout.studio.units import LengthError, parse_length

            if isinstance(value, dict) and "value" in value:
                shown = f"{value['value']}{value.get('unit', 'mm')}"
            else:
                shown = str(value or "")
            w = ui.input(label=label or c.control_id, value=shown,
                         placeholder="e.g. 2.5cm").classes("w-40")

            def commit_length(e):
                try:
                    ln = parse_length(e.value)
                except LengthError as exc:
                    with ui.context.client:
                        ui.notify(f"{label or c.control_id}: {exc}", type="negative")
                    return
                commit({"value": ln.value, "unit": ln.unit})

            w.on_value_change(commit_length)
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
            client = ui.context.client  # capture BEFORE write() rebuilds this button's slot
            self.write(tab, control_id, path, value)
            with client:  # notify via the live client root — survives element deletion
                ui.notify(f"{label} recorded", type="positive")

        return ui.button(label, on_click=run)

    # ==================================================================
    # TAB 1 — Page Setup
    # ==================================================================
    def tab_page_setup(self):
        with ui.column().classes("gap-2 p-4"):
            ui.label("Page Setup").classes("text-xl font-bold")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.media")
                self.bind(self, "page.trim.width")
                self.bind(self, "page.trim.height")
                self.bind(self, "page.orientation")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.bleed_preset")
                self.bind(self, "page.bleed.top")
                self.bind(self, "page.bleed.bottom")
                self.bind(self, "page.bleed.inside")
                self.bind(self, "page.bleed.outside")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.margin.top")
                self.bind(self, "page.margin.bottom")
                self.bind(self, "page.margin.inside")
                self.bind(self, "page.margin.outside")
                self.bind(self, "page.margin.gutter")
                self.bind(self, "page.margin.sides_locked")
            with ui.row().classes("gap-4"):
                self.bind(self, "page.columns")
                self.bind(self, "page.facing")
                self.bind(self, "page.numbering.format")
                self.bind(self, "page.numbering.start")
                self.bind(self, "page.unit_display")
                template_select = self.bind(self, "template.id")

                def sync_template_version(e):
                    self.write("page_setup", "template.id", "template.id", e.value)
                    for t in self.adapter.list_templates():
                        if t["id"] == e.value:
                            self.write("page_setup", "template.version", "template.version", t["version"])

                template_select.on_value_change(sync_template_version)
            with ui.row().classes("gap-4"):
                self.bind(self, "typography.font.family")
                self.bind(self, "typography.font.size")
                self.bind(self, "typography.line_spacing")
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
                                "Reset page (audited)")
            self.audited_action("page_setup", "page_setup.reset_typography", "typography",
                                {"_reset": True}, "Reset typography (audited)")

    # ==================================================================
    # TAB 2 — Import
    # ==================================================================
    def tab_import(self):
        with ui.column().classes("gap-2 p-4"):
            ui.label("Import").classes("text-xl font-bold")
            with ui.row().classes("gap-4"):
                self.bind(self, "import.dedupe_policy")
                self.bind(self, "import.collision_policy")
                self.bind(self, "import.link_extraction.enabled")
            self.bind(self, "import.link_extraction.schemes")
            upload = ui.upload(multiple=True, label="Queue import files (Markdown / Typst / HTML / JSON)",
                               auto_upload=True).classes("w-full max-w-xl")
            sources_box = ui.column().classes("w-full")
            report = ui.column().classes("w-full")
            summary = ui.label("No import run yet.")

            def redraw_sources():
                sources_box.clear()
                with sources_box:
                    sources = self.state.import_.sources
                    ui.label(f"Import sources ({len(sources)})").classes("font-bold")
                    if not sources:
                        ui.label("— no sources queued —").classes("text-sm text-gray-500")
                    last = getattr(self, "_last_import_files", {})
                    for i, s in enumerate(sources):
                        name = s.get("name") or s.get("path") or f"source {i + 1}"
                        if s.get("data_b64") is not None:
                            size = f"{3 * len(s['data_b64']) // 4} bytes"
                        elif s.get("content") is not None:
                            size = f"{len(s['content'].encode('utf-8'))} bytes"
                        else:
                            size = "on disk"
                        status = last.get(name)
                        with ui.card().classes("w-full p-2"):
                            with ui.row().classes("items-center gap-3 w-full"):
                                ui.icon("description")
                                ui.label(name).classes("font-mono text-sm flex-1")
                                ui.label(size).classes("text-xs text-gray-500")
                                if status:
                                    color = {"clean": "text-green-700", "degraded": "text-amber-700"}.get(status, "text-red-700")
                                    ui.label(status).classes(f"text-xs font-bold {color}")

                                def delete_source(i=i):
                                    remaining = [dict(x) for j, x in enumerate(self.state.import_.sources) if j != i]
                                    self.write("import", "import.sources", "import.sources", remaining)
                                    redraw_sources()

                                ui.button("Delete", icon="delete", on_click=delete_source,
                                          color="red").classes("ml-2")

            async def on_upload(e):
                import base64

                sources = [dict(s) for s in self.state.import_.sources]
                for f in e.files:
                    name = getattr(f, "name", "upload") or "upload"
                    raw = f.content.read() if hasattr(f, "content") else await f.read()
                    sources.append({"name": name, "data_b64": base64.b64encode(raw).decode("ascii")})
                self.write("import", "import.sources", "import.sources", sources)
                redraw_sources()


            def run_import():
                result = self.adapter.run_import()
                self.adapter.save_state()
                self._last_import_files = {fr["file"]: fr["status"] for fr in result["files"]}
                self.refresh()
                redraw_sources()
                report.clear()
                with report:
                    status = result["status"]
                    ui.label(f"Validation report — status: {status}").classes(
                        "text-lg font-bold " + ("text-green-700" if status == "clean" else "text-amber-700"))
                    ui.label("Checks executed: " + " · ".join(
                        f"{cat}×{n}" for cat, n in sorted(result.get("checks_run", {}).items()))
                    ).classes("text-sm font-mono")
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
                            ui.label(f"{entry['file']}{block}: {entry['reason']}").classes(
                                "text-sm text-red-800" if key != "warnings" else "text-sm text-amber-800")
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

            upload.on_multi_upload(on_upload)  # NiceGUI 4.2: .files lives on the multi-upload event
            ui.button("Run import (full pipeline)", on_click=run_import).classes("bg-blue-600 text-white")
            self.refresh_hooks.append(redraw_sources)
            redraw_sources()
            self.refresh_hooks.append(lambda: summary.set_text(
                f"Import state: kind={self.state.import_.kind}, "
                f"sources={len(self.state.import_.sources)}, "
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
                    ui.label("Navigation buttons / Tab fields (document tab bar)").classes("font-bold")

                    def add_from_accepted():
                        client = ui.context.client  # captured before write() rebuilds this slot
                        accepted = self.adapter.accepted_links()
                        if not accepted:
                            ui.notify("No accepted links yet — accept candidates in Marketing/Community first "
                                      "(INV-007: only accepted links become navigation buttons)", type="warning")
                            return
                        rows = [t.model_dump(mode="json") for t in self.state.arrange.tabs]
                        existing = {t.get("value") for t in rows}
                        for a in accepted:
                            if a["href"] in existing:
                                continue
                            href = a["href"]
                            if "t.me" in href:
                                ntype = "telegram"
                            elif "wa.me" in href or "whatsapp" in href:
                                ntype = "whatsapp"
                            elif "youtube" in href:
                                ntype = "youtube"
                            elif a["kind"] == "marketing":
                                ntype = "website"
                            else:
                                ntype = "custom"
                            rows.append({"name": a["label"] or href, "type": ntype,
                                         "value": href, "enabled": True})
                        self.write("arrange", "arrange.tabs", "arrange.tabs", rows)
                        with client:
                            ui.notify(f"{len(rows)} navigation button(s) now in the tab bar "
                                      f"({len(accepted)} accepted link(s) consumed)", type="positive")

                    for i, tf in enumerate(self.state.arrange.tabs):
                        with ui.row().classes("items-center gap-2"):
                            self.bind(self, "arrange.tabs[].name", index=i)
                            self.bind(self, "arrange.tabs[].type", index=i)
                            self.bind(self, "arrange.tabs[].value", index=i)
                            self.bind(self, "arrange.tabs[].enabled", index=i)
                            self.audited_action("arrange", "arrange.tabs", "arrange.tabs",
                                                _tab_list(self.state.arrange.tabs, i, "up"), "Up")
                            self.audited_action("arrange", "arrange.tabs", "arrange.tabs",
                                                _tab_list(self.state.arrange.tabs, i, "down"), "Down")
                            self.audited_action("arrange", "arrange.tabs", "arrange.tabs",
                                                _tab_list(self.state.arrange.tabs, i, "remove"), "Delete")
                    with ui.row().classes("gap-2"):
                        self.audited_action("arrange", "arrange.tabs", "arrange.tabs",
                                            _tab_list(self.state.arrange.tabs, 0, "add"),
                                            "Add navigation button")
                        ui.button("Add from accepted links", on_click=add_from_accepted,
                                  icon="add_link")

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

                    def page_delta(d: int):
                        self.write("preview", "preview.page", "preview.page",
                                   max(1, int(self.state.preview.page) + d))

                    ui.button("◀ Prev page", on_click=lambda: page_delta(-1))
                    ui.button("Next page ▶", on_click=lambda: page_delta(1))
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
                out = self.adapter.derive(
                    document_title=self.state.doc_meta.title or "Untitled Document",
                    current_url=self.state.seo.canonical_url or "https://example.invalid/doc")
                fmt = self.state.publish.export_format
                default_name = "export.html" if fmt == "html" else "export.pdf"

                with ui.dialog() as dialog, ui.card().classes("w-96"):
                    ui.label("Export destination").classes("text-lg font-bold")
                    ui.label("Choose the file location and file name before exporting "
                             "(publication state stays backend-owned).").classes("text-sm text-gray-600")
                    name_in = ui.input(label="file name", value=default_name).classes("w-full")
                    dir_in = ui.input(label="directory", value=str(EXPORT_DIR)).classes("w-full")
                    dest_hint = ui.label("").classes("text-xs text-gray-500")

                    def update_hint():
                        try:
                            dest_hint.set_text(f"-> {resolve_export_target(dir_in.value, name_in.value)}")
                        except ValueError as exc:
                            dest_hint.set_text(str(exc))

                    name_in.on_value_change(update_hint)
                    dir_in.on_value_change(update_hint)
                    update_hint()

                    def run_to():
                        try:
                            target = resolve_export_target(dir_in.value, name_in.value)
                        except ValueError as exc:
                            ui.notify(str(exc), type="negative")
                            return
                        dialog.close()
                        target.parent.mkdir(parents=True, exist_ok=True)
                        try:
                            if fmt == "html":
                                html_doc = build_html_export(out)
                                target.write_text(html_doc, encoding="utf-8")
                            else:
                                import typst

                                source = build_typst_source(self.state, out["resolved"])
                                typ_path = target.with_suffix(".typ")
                                typ_path.write_text(source, encoding="utf-8")
                                pdf_bytes = typst.compile(str(typ_path))
                                target.write_bytes(pdf_bytes)
                            payload = {
                                "export_format": fmt,
                                "artifact": str(target),
                                "artifact_sha256": sha256_file(target),
                                "idempotency_key": out_idempotency_key(self.state),
                                "resolved_metadata": out["resolved"],
                                "fallback_records": out["fallback_records"],
                                "state": "draft",  # backend-owned; never advanced by the UI
                            }
                            (target.parent / "evidence.json").write_text(json_dumps(payload), encoding="utf-8")
                            evidence.set_content(json_dumps(payload))
                            ui.notify(f"Export complete: {target} (state remains backend-owned)", type="positive")
                        except Exception as exc:  # noqa: BLE001
                            evidence.set_content(json_dumps({"export_format": fmt, "status": "REJECTED",
                                                             "detail": str(exc)}))
                            ui.notify(f"Export rejected: {exc}", type="negative")

                    with ui.row():
                        ui.button("Cancel", on_click=dialog.close)
                        ui.button("Export here", on_click=run_to).classes("bg-green-600 text-white")
                dialog.open()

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


def _tab_list(tabs, index: int, op: str) -> List[Dict[str, Any]]:
    """Navigation-button (document tab) rows: add / delete / reorder — audited."""
    from uape_layout.studio.controls import tab_list_op

    return tab_list_op(tabs, index, op)


def resolve_export_target(directory: str, filename: str) -> Path:
    """Operator-chosen export destination (pure helper lives in studio.render)."""
    from uape_layout.studio.render import resolve_export_target as _resolve

    return _resolve(directory, filename)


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
    """Thin wrapper: the emitter lives in uape_layout.studio.render (pure,
    nicegui-free so CI machine-checks can exercise it)."""
    from uape_layout.studio.render import emit_typst_source

    return emit_typst_source(state, resolved)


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
        tab_names = ["1 Page Setup", "2 Import", "3 Arrange", "4 Header", "5 Footer",
                     "6 Marketing", "7 Community", "8 SEO & Metadata", "9 Preview", "10 Publish"]

        def nav_row(idx: int):
            with ui.row().classes("w-full justify-between p-2 border-t"):
                if idx > 0:
                    prev_name = tab_names[idx - 1]
                    ui.button(f"← {prev_name}",
                              on_click=lambda n=prev_name: tabs.set_value(n)).classes("bg-gray-200")
                else:
                    ui.label("")
                if idx < len(tab_names) - 1:
                    next_name = tab_names[idx + 1]
                    ui.button(f"{next_name} →",
                              on_click=lambda n=next_name: tabs.set_value(n)).classes("bg-gray-200")

        with ui.tab_panels(tabs, value=t1).classes("w-full"):
            with ui.tab_panel(t1):
                studio.tab_page_setup()
                nav_row(0)
            with ui.tab_panel(t2):
                studio.tab_import()
                nav_row(1)
            with ui.tab_panel(t3):
                studio.tab_arrange()
                nav_row(2)
            with ui.tab_panel(t4):
                studio.tab_header_footer("header")
                nav_row(3)
            with ui.tab_panel(t5):
                studio.tab_header_footer("footer")
                nav_row(4)
            with ui.tab_panel(t6):
                studio.tab_link_candidates("marketing")
                nav_row(5)
            with ui.tab_panel(t7):
                studio.tab_link_candidates("community")
                nav_row(6)
            with ui.tab_panel(t8):
                studio.tab_seo()
                nav_row(7)
            with ui.tab_panel(t9):
                studio.tab_preview()
                nav_row(8)
            with ui.tab_panel(t10):
                studio.tab_publish()
                nav_row(9)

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
