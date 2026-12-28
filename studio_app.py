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
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from nicegui import app, run, ui

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.controls import CONTROLS, control_by_path
from uape_layout.studio.metadata import validate
from uape_layout.studio.render import page_diagram_svg, pdf_boxes, preview_strip_svg


class _RefreshHooks(list):
    """Hook list that pairs each hook with the NiceGUI client that registered it
    (registration always happens during a page build).  ``refresh`` then skips and
    prunes hooks of deleted clients so one dead session can never break ``write``
    for a live operator (zombie hooks previously raised mid-write)."""

    def append(self, hook):  # noqa: D102
        super().append((ui.context.client, hook))
from uape_layout.resources import default_data_dir
from uape_layout.studio.state import StudioState, get_path

CONTROLS_BY_ID = {c.control_id: c for c in CONTROLS}
_DATA_DIR = default_data_dir("UAPE-Studio")
EXPORT_DIR = _DATA_DIR / "studio-exports"
IMPORT_DIR = _DATA_DIR / ".cache" / "studio-imports"
# audit A2.3: image assets queue into IMPORT_DIR/assets/ (never import sources —
# the import format allowlist stays authoritative for source rows).
IMAGE_ASSET_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp"}


def _svg_uri(svg: str) -> str:
    import base64

    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


class StudioUI:
    def __init__(self, adapter: Optional[OperatorStateAdapter] = None):
        self.adapter = adapter or OperatorStateAdapter(
            state_path=default_data_dir("UAPE-Studio") / "studio-state.json"
        )
        self.adapter.load_state()
        self.refresh_hooks = _RefreshHooks()
        self.tab_switch = lambda name: None  # register_pages wires real tab navigation

    @property
    def state(self) -> StudioState:
        return self.adapter.state

    # ---- the single write gate (every widget funnels through here) ----
    def write(self, tab: str, control_id: str, path: str, value: Any) -> bool:
        old = self.adapter.state  # draft/commit: rollback on ANY failure (never a half-write)
        try:
            if value == {"_reset": True}:
                from uape_layout.studio.state import reset_section

                self.adapter.state = reset_section(self.adapter.state, tab=tab, section=path,
                                                   reason="operator reset via UI")
            else:
                self.adapter.set_control(tab=tab, control=control_id, path=path, value=value)
            geom = path == "page" or path == "typography" \
                or path.startswith("page.") or path.startswith("typography.")
            if geom and not self.state.preview.stale:
                self.adapter.set_control(tab="preview", control="system.geometry_changed",
                                         path="preview.stale", value=True)
            self.adapter.save_state()
        except Exception as exc:  # noqa: BLE001 — bounded message, no traceback to the operator
            self.adapter.state = old
            print(f"studio.write rolled back: {control_id}: {str(exc)[:160]}", file=sys.stderr)
            try:
                with ui.context.client:
                    ui.notify(f"{control_id}: {str(exc)[:160]}", type="negative")
            except RuntimeError:
                pass  # non-UI context (tests): rollback already logged
            return False
        self.refresh()
        return True

    def write_batch(self, tab: str, changes: List[tuple]) -> bool:
        """Apply several controls through the SAME audited gate (INV-017/020:
        every value still goes through ``OperatorStateAdapter.set_control``) but
        with ONE state save and ONE UI refresh — preset switches are atomic
        (all fields land together or none does, with the same rollback
        discipline as ``write``)."""
        old = self.adapter.state  # draft/commit: rollback on ANY failure (never a half-applied preset)
        try:
            for control_id, path, value in changes:
                self.adapter.set_control(tab=tab, control=control_id, path=path, value=value)
            geom = any(path == "page" or path == "typography"
                       or path.startswith("page.") or path.startswith("typography.")
                       for _cid, path, _val in changes)
            if geom and not self.state.preview.stale:
                self.adapter.set_control(tab="preview", control="system.geometry_changed",
                                         path="preview.stale", value=True)
            self.adapter.save_state()
        except Exception as exc:  # noqa: BLE001 — bounded message, no traceback to the operator
            self.adapter.state = old
            print(f"studio.write_batch rolled back: {tab}: {str(exc)[:160]}", file=sys.stderr)
            try:
                with ui.context.client:
                    ui.notify(f"{tab}: {str(exc)[:160]}", type="negative")
            except RuntimeError:
                pass  # non-UI context (tests): rollback already logged
            return False
        self.refresh()
        return True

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
        display_label = label or human_control_label(control_id)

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
            w = ui.input(label=display_label, value=value or "").classes("w-64").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "length":
            from uape_layout.studio.units import LengthError, parse_length

            if isinstance(value, dict) and "value" in value:
                shown = f"{value['value']}{value.get('unit', 'mm')}"
            else:
                shown = str(value or "")
            w = ui.input(label=display_label, value=shown,
                         placeholder="e.g. 2.5cm").classes("w-40").props(aria_label_prop(display_label))

            def commit_length(e):
                try:
                    ln = parse_length(e.value)
                except LengthError as exc:
                    with ui.context.client:
                        ui.notify(f"{display_label}: {exc}", type="negative")
                    return
                commit({"value": ln.value, "unit": ln.unit})

            w.on_value_change(commit_length)
            return w
        if c.kind == "textarea":
            w = ui.textarea(label=display_label, value=value or "").classes("w-96").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "select":
            options = list(c.options)
            if value is not None and value not in options:
                options.append(value)  # legacy state value: shown, switchable (never crash)
            w = ui.select(options=options, value=value, label=display_label).classes("w-56").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "number":
            lo, hi = (c.validation or "").split("-") if "-" in (c.validation or "") else ("0", "100000")
            try:
                lo_v, hi_v = float(lo), float(hi)
            except ValueError:
                lo_v, hi_v = 0.0, 100000.0
            w = ui.number(label=display_label, value=value, min=lo_v, max=hi_v,
                          step=1.0 if (isinstance(value, int) or value is None) else 0.1).classes("w-40").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind in ("checkbox", "toggle"):
            w = ui.checkbox(display_label, value=bool(value)).props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "multiselect":
            options = list(c.options)
            for v in (value or []):
                if v not in options:
                    options.append(v)  # legacy state value: shown, switchable (never crash)
            w = ui.select(options=options, value=value or [], label=display_label,
                          multiple=True).classes("w-64").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        if c.kind == "tag":
            w = ui.input(label=display_label, value=", ".join(value or []),
                         placeholder="comma-separated tags").classes("w-64").props(aria_label_prop(display_label))

            def commit_tags(v):
                commit([t.strip() for t in (v or "").split(",") if t.strip()])

            w.on_value_change(lambda e: commit_tags(e.value))
            return w
        if c.kind == "date":
            w = ui.input(label=display_label, value=value or "",
                         placeholder="YYYY-MM-DD").classes("w-48").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value or None))
            return w
        if c.kind == "url":
            w = ui.input(label=display_label, value=value or "",
                         placeholder="https://...").classes("w-96").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value or None))
            return w
        if c.kind == "color":
            w = ui.color_input(label=display_label, value=value or "#333333").classes("w-48").props(aria_label_prop(display_label))
            w.on_value_change(lambda e: commit(e.value))
            return w
        w = ui.label(f"{display_label}: {value}")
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

    def _swap_action(self, tab: str, kind: str, index: int, op: str, label: str):
        def run():
            client = ui.context.client
            live_rows = [c.model_dump(mode="json") for c in getattr(self.state, kind).candidates]
            self.write(tab, f"{kind}.candidates", f"{kind}.candidates",
                       swap_candidate_order(live_rows, index, op))
            with client:
                ui.notify(f"{label} recorded", type="positive")

        return ui.button(label, on_click=run)

    # ==================================================================
    # TAB 1 — Page Setup
    # ==================================================================
    def _field(self, control_id: str, *, commit_hook=None):
        """One labeled field: label above (i18n), helper text, inline error BELOW
        that replaces the helper until fixed (Material/Apple), validation on blur
        AND change (INV-040), role=alert error region (INV-041), icon+text error
        cue (never color alone).  Fail-closed: invalid values never enter state."""
        from uape_layout.studio.i18n import t as _t
        from uape_layout.studio.registry import UNITS as _UNITS
        from uape_layout.studio.units import LengthError, parse_length  # noqa: F401
        from uape_layout.studio.validation import validate_field

        c = CONTROLS_BY_ID[control_id]
        label = _t(c.i18n_key)
        help_text = _t(c.i18n_help_key) if c.i18n_help_key else ""
        path = c.path

        with ui.column().classes("gap-0 w-full max-w-xl mb-3"):
            ui.label(label + " *").classes("text-sm font-medium text-gray-900")
            state_val = get_path(self.state, path)

            helper = ui.label(help_text).classes("text-xs text-gray-600")
            err = ui.label("").classes("text-xs text-red-700 font-medium")
            err.props('role="alert" aria-live="assertive"')
            err.set_visibility(False)

            def set_error(findings):
                blocking = [f for f in findings if f.severity == "error"]
                if blocking:
                    err.set_text("\u26a0 " + _t(blocking[0].message_key) + f"  [{blocking[0].path}]")
                    err.set_visibility(True)
                    helper.set_visibility(False)
                else:
                    err.set_visibility(False)
                    helper.set_visibility(True)

            syncing = {"active": False}

            def commit(v):
                if syncing["active"]:
                    return
                findings = validate_field(path, v)
                set_error(findings)
                if any(f.severity == "error" for f in findings):
                    return  # fail closed (named message shown; nothing written)
                self.write(c.tab, control_id, path, v)
                if commit_hook:
                    commit_hook(v)

            if c.kind == "length":
                dv = state_val if isinstance(state_val, dict) else {"value": 0.0, "unit": "mm"}
                with ui.row().classes("items-center gap-1"):
                    num = ui.number(value=dv.get("value", 0.0)).classes("w-28")
                    num.props(f'aria-label="{label} value"')
                    unit = ui.select(options=list(_UNITS), value=dv.get("unit", "mm")).classes("w-24")
                    unit.props(f'aria-label="{label} unit"')

                def commit_pair(_e=None):
                    v = num.value if isinstance(num.value, (int, float)) else 0.0
                    commit({"value": float(v), "unit": unit.value or "mm"})

                def _sync_len():
                    cur = get_path(self.state, path)
                    if not isinstance(cur, dict):
                        return
                    cv = float(cur.get("value", 0.0))
                    cu = cur.get("unit", "mm")
                    if num.value != cv or unit.value != cu:
                        syncing["active"] = True
                        try:
                            num.set_value(cv)
                            unit.set_value(cu)
                        finally:
                            syncing["active"] = False

                num.on_value_change(commit_pair)
                unit.on_value_change(commit_pair)
                num.on("blur", lambda _e: set_error(validate_field(
                    path, {"value": float(num.value or 0), "unit": unit.value or "mm"})))
                self.refresh_hooks.append(_sync_len)
            elif c.kind == "select":
                options = list(c.options)
                if state_val is not None and state_val not in options:
                    options.append(state_val)
                w = ui.select(options=options, value=state_val).classes("w-64")
                w.props(f'aria-label="{label}"')
                w.on_value_change(lambda e: commit(e.value))
                w.on("blur", lambda _e: set_error(validate_field(path, w.value)))

                def _sync_sel():
                    cur = get_path(self.state, path)
                    if w.value != cur:
                        syncing["active"] = True
                        try:
                            w.set_value(cur)
                        finally:
                            syncing["active"] = False

                self.refresh_hooks.append(_sync_sel)
            elif c.kind == "multiselect":
                options = list(c.options)
                for v in (state_val or []):
                    if v not in options:
                        options.append(v)
                w = ui.select(options=options, value=state_val or [], multiple=True).classes("w-96")
                w.props(f'aria-label="{label}"')
                w.on_value_change(lambda e: commit(e.value))

                def _sync_multi():
                    cur = get_path(self.state, path) or []
                    if w.value != cur:
                        syncing["active"] = True
                        try:
                            w.set_value(cur)
                        finally:
                            syncing["active"] = False

                self.refresh_hooks.append(_sync_multi)
            elif c.kind == "number":
                lo, hi = 0.0, 100000.0
                if "-" in (c.validation or ""):
                    try:
                        lo, hi = [float(x) for x in c.validation.split("-", 1)]
                    except ValueError:
                        pass
                w = ui.number(value=state_val, min=lo, max=hi,
                              step=0.1 if isinstance(state_val, float) else 1.0).classes("w-40")
                w.props(f'aria-label="{label}"')
                w.on_value_change(lambda e: commit(e.value))
                w.on("blur", lambda _e: set_error(validate_field(path, w.value)))

                def _sync_num():
                    cur = get_path(self.state, path)
                    if w.value != cur:
                        syncing["active"] = True
                        try:
                            w.set_value(cur)
                        finally:
                            syncing["active"] = False

                self.refresh_hooks.append(_sync_num)
            elif c.kind == "toggle":
                w = ui.checkbox(value=bool(state_val)).props(f'aria-label="{label}"')
                w.on_value_change(lambda e: commit(e.value))

                def _sync_chk():
                    cur = bool(get_path(self.state, path))
                    if bool(w.value) != cur:
                        syncing["active"] = True
                        try:
                            w.set_value(cur)
                        finally:
                            syncing["active"] = False

                self.refresh_hooks.append(_sync_chk)
            else:
                w = ui.label(f"{label}: {state_val}").classes("text-sm")
                self.refresh_hooks.append(lambda w=w, p=path: w.set_text(f"{label}: {get_path(self.state, p)}"))

    def apply_media_preset(self, media: str) -> bool:
        """Apply a media preset atomically (audit A1): page.media + trim follow
        the sheet preset AND the current orientation, landing as ONE audited
        batch (single state save + single UI refresh) instead of per-field write storms."""
        from uape_layout.studio.registry import TRIM_DEFAULTS_MM

        if media not in TRIM_DEFAULTS_MM:
            return False
        w, h = TRIM_DEFAULTS_MM[media]
        if get_path(self.state, "page.orientation") == "landscape":
            w, h = h, w  # trim follows the sheet orientation (audit A1.2)
        updates = [
            ("page.media", "page.media", media),
            ("page.trim.width", "page.trim.width", {"value": w, "unit": "mm"}),
            ("page.trim.height", "page.trim.height", {"value": h, "unit": "mm"}),
        ]
        if media == "mobile":
            updates.extend([
                ("page.margin.top", "page.margin.top", {"value": 8.0, "unit": "mm"}),
                ("page.margin.bottom", "page.margin.bottom", {"value": 8.0, "unit": "mm"}),
                ("page.margin.inside", "page.margin.inside", {"value": 7.0, "unit": "mm"}),
                ("page.margin.outside", "page.margin.outside", {"value": 7.0, "unit": "mm"}),
                ("page.margin.gutter", "page.margin.gutter", {"value": 0.0, "unit": "mm"}),
                ("typography.font.size", "typography.font.size", {"value": 9.5, "unit": "pt"}),
            ])
        return self.write_batch("page_setup", updates)

    def add_manual_candidate(self, kind: str, href: str, label: str, stage: str) -> bool:
        """Record a manually entered link as a CANDIDATE (audit A3.2) — never
        auto-accepted (INV-007); scheme must be in the extraction allowlist.
        Returns True when the candidate was recorded."""
        from urllib.parse import urlsplit

        from uape_layout.studio.import_pipeline import ALLOWED_SCHEMES

        href = (href or "").strip()
        text = (label or "").strip()
        scheme = urlsplit(href).scheme.lower() if href else ""
        if scheme not in ALLOWED_SCHEMES:
            return False
        rows = [c.model_dump(mode="json") for c in getattr(self.state, kind).candidates]
        used = {str(r.get("id") or "") for r in rows}
        prefix = "m" if kind == "marketing" else "c"
        hint = len(rows) + 1
        while f"{prefix}{hint}" in used:
            hint += 1
        order = max([int(r.get("order") or 0) for r in rows], default=0) + 1
        if kind == "marketing":
            rows.append({
                "id": f"{prefix}{hint}", "source": "manual",
                "anchor_text": text or href, "href": href,
                "classification": {"hint": "marketing", "operator": None},
                "state": "candidate", "order": order,
                "funnel_stage": stage or "lead",
                "platform_hint": "other", "utm": {},
            })
        else:
            rows.append({
                "id": f"{prefix}{hint}", "source": "manual",
                "anchor_text": text or href, "href": href,
                "platform": stage or "other",
                "classification": {"hint": "community", "operator": None},
                "state": "candidate", "order": order,
                "icon": "platform", "label": text,
            })
        self.write(kind, f"{kind}.candidates", f"{kind}.candidates", rows)
        return True

    # ==================================================================
    # TAB 1 — Page Setup (P3 rebuild: single-column grouped sections)
    # ==================================================================
    def tab_page_setup(self):
        from uape_layout.studio.i18n import t as _t

        def _mirror(source_path: str, partner_path: str):
            def hook(v):
                if get_path(self.state, "page.margin.sides_locked"):
                    self.write("page_setup", partner_path.rsplit(".", 1)[-1], partner_path, v)
            return hook

        def _on_media(v):
            self.apply_media_preset(v)

        def _on_bleed_preset(v):
            val = {"none": 0.0, "standard": 3.175}.get(v)
            if val is None:
                return
            for side in ("top", "bottom", "inside", "outside"):
                self.write("page_setup", f"page.bleed.{side}", f"page.bleed.{side}",
                           {"value": val, "unit": "mm"})

        with ui.column().classes("gap-1 p-4 w-full"):
            ui.label(_t("studio.page_setup._title.label")).classes("text-xl font-bold")
            ui.label("* required — invalid values never enter state and block export until fixed."
                     ).classes("text-xs text-gray-600")
            # Audit A1.3: scope badge — these typed fields drive the studio's own
            # render path (live preview + PDF export via emit_typst_source and
            # pdf_boxes); full book builds from the import pipeline
            # (scripts/build_from_import.py) read master.typ defaults instead.
            with ui.row().classes("items-center gap-2"):
                ui.badge("SCOPE").classes("bg-slate-700 text-white")
                ui.label("Applies to: studio live preview and PDF export (typed geometry → Typst "
                         "page setup). Full book builds via scripts/build_from_import.py use "
                         "master.typ defaults.").classes("text-xs text-gray-600")

            ui.label(_t("studio.page_setup.section.page.title")).classes("text-lg font-semibold mt-2 border-b w-full")
            self._field("page.media", commit_hook=_on_media)
            self._field("page.trim.width")
            self._field("page.trim.height")
            self._field("page.orientation")
            self._field("page.bleed_preset", commit_hook=_on_bleed_preset)
            self._field("page.bleed.top")
            self._field("page.bleed.bottom")
            self._field("page.bleed.inside")
            self._field("page.bleed.outside")
            self._field("page.margin.top", commit_hook=_mirror("page.margin.top", "page.margin.bottom"))
            self._field("page.margin.bottom", commit_hook=_mirror("page.margin.bottom", "page.margin.top"))
            self._field("page.margin.inside", commit_hook=_mirror("page.margin.inside", "page.margin.outside"))
            self._field("page.margin.outside", commit_hook=_mirror("page.margin.outside", "page.margin.inside"))
            self._field("page.margin.gutter")
            self._field("page.margin.sides_locked")
            self._field("page.columns")
            self._field("page.facing")
            self._field("page.numbering.format")
            self._field("page.numbering.start")
            self._field("page.unit_display")

            diagram = ui.image("").classes("border")

            def redraw():
                diagram.set_source(_svg_uri(page_diagram_svg(self.state)))

            self.refresh_hooks.append(redraw)
            redraw()
            ui.label(_t("studio.page_setup.diagram.label") + " — " + _t("studio.page_setup.diagram.help")
                     ).classes("text-sm text-gray-500")
            with ui.row().classes("gap-2"):
                self.audited_action("page_setup", "page_setup.reset", "page", {"_reset": True},
                                    _t("studio.page_setup.reset.action"))
                self.audited_action("page_setup", "page_setup.reset_typography", "typography",
                                    {"_reset": True}, _t("studio.page_setup.reset_typography.action"))

            ui.label(_t("studio.page_setup.section.typography.title")).classes("text-lg font-semibold mt-4 border-b w-full")
            self._field("typography.font.family")
            self._field("typography.font_stack")
            self._field("typography.font.size")
            self._field("typography.line_spacing")
            self._field("typography.lang")
            self._field("typography.lang_extras")
            script_warn = ui.column()

            def redraw_script_warnings():
                script_warn.clear()
                with script_warn:
                    for wmsg in self.adapter.typography_warnings():
                        ui.label("\u26a0 " + wmsg).classes("text-sm text-amber-700")

            self.refresh_hooks.append(redraw_script_warnings)
            redraw_script_warnings()

            ui.label(_t("studio.page_setup.section.template.title")).classes("text-lg font-semibold mt-4 border-b w-full")
            self._field("template.id", commit_hook=lambda v: self._sync_template_version(v))
            with ui.column().classes("gap-0 text-sm text-gray-700 mb-2"):
                for cid in ("template.version", "template.applied_hash", "template.overridden_fields"):
                    key = CONTROLS_BY_ID[cid].i18n_key
                    lab = ui.label("")
                    self.refresh_hooks.append(lambda lab=lab, cid=cid: lab.set_text(
                        f"{_t(key)}: {get_path(self.state, CONTROLS_BY_ID[cid].path)}"))

            def reset_to_template():
                client = ui.context.client
                self.write("page_setup", "page_setup.reset", "page", {"_reset": True})
                self.write("page_setup", "page_setup.reset_typography", "typography", {"_reset": True})
                self.write("page_setup", "template.overridden_fields", "template.overridden_fields", [])
                self._sync_template_version(self.state.template.id)
                with client:
                    ui.notify("Reset to template recorded (audited)", type="positive")

            ui.button(_t("studio.page_setup.reset_to_template.action"), on_click=reset_to_template)

            ui.label(_t("studio.page_setup.section.header_footer.title")).classes("text-lg font-semibold mt-4 border-b w-full")
            with ui.card().classes("w-full max-w-xl p-3 bg-gray-50"):
                ui.label(_t("studio.page_setup.header_footer_card.label")).classes("font-semibold")
                ui.label(_t("studio.page_setup.header_footer_note.note")).classes("text-sm text-gray-600")
                with ui.row().classes("gap-2"):
                    ui.button(_t("studio.page_setup.go_header.action"),
                              on_click=lambda: self.tab_switch("4 Header"))
                    ui.button(_t("studio.page_setup.go_footer.action"),
                              on_click=lambda: self.tab_switch("5 Footer"))

    def _sync_template_version(self, template_id: str) -> None:
        """Template is a LAYER (INV-042): apply records version + applied_hash;
        overridden_fields = typed leaves differing from the template layer."""
        import hashlib
        from pathlib import Path as _Path
        for tpl in self.adapter.list_templates():
            if tpl["id"] == template_id:
                self.write("page_setup", "template.version", "template.version", tpl["version"])
                try:
                    data = _Path(tpl["path"]).read_bytes()
                    digest = hashlib.sha256(data).hexdigest()
                except OSError:
                    digest = ""
                self.write("page_setup", "template.applied_hash", "template.applied_hash", digest)
                self.write("page_setup", "template.overridden_fields", "template.overridden_fields",
                           self.adapter.template_overridden_fields(self.state))
                return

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
            upload = ui.upload(multiple=True, label="Queue import files (Markdown / DOCX / CSV / XLSX / Typst / HTML / JSON)",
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
                        elif s.get("path") and Path(s["path"]).is_file():
                            size = f"{Path(s['path']).stat().st_size} bytes"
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

                                suffix = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
                                is_text = suffix in {".md", ".markdown", ".json", ".csv", ".typ", ".html", ".htm"}
                                if is_text:
                                    def open_fix_dialog(idx=i, src=s, src_name=name):
                                        import base64 as _b64

                                        current_text = ""
                                        if src.get("path") and Path(src["path"]).is_file():
                                            current_text = Path(src["path"]).read_text(encoding="utf-8", errors="replace")
                                        elif src.get("content") is not None:
                                            current_text = str(src["content"])
                                        elif src.get("data") is not None:
                                            current_text = bytes(src["data"]).decode("utf-8", errors="replace")
                                        elif src.get("data_b64") is not None:
                                            try:
                                                current_text = _b64.b64decode(src["data_b64"]).decode("utf-8", errors="replace")
                                            except Exception:  # noqa: BLE001
                                                current_text = ""

                                        last_res = getattr(self, "_last_import_result", {}) or {}
                                        file_findings = []
                                        for bucket in ("errors", "rejections", "warnings"):
                                            for entry in last_res.get(bucket, []):
                                                if entry.get("file") == src_name:
                                                    file_findings.append((bucket[:-1].upper(), entry.get("reason", "")))

                                        with ui.dialog() as dlg, ui.card().classes("w-full max-w-3xl"):
                                            ui.label(f"Tier 2 Manual Fix — {src_name}").classes("text-lg font-bold")
                                            if file_findings:
                                                with ui.column().classes("gap-1 w-full bg-amber-50 p-2 rounded"):
                                                    for kind_lbl, reason in file_findings:
                                                        ui.label(f"[{kind_lbl}] {reason}").classes("text-xs text-red-800")
                                            editor = ui.textarea(label="Source text", value=current_text).classes("w-full font-mono").props("rows=18")

                                            def save_and_revalidate():
                                                new_text = editor.value or ""
                                                sources_copy = [dict(x) for x in self.state.import_.sources]
                                                if 0 <= idx < len(sources_copy):
                                                    target = dict(sources_copy[idx])
                                                    if target.get("path"):
                                                        Path(target["path"]).write_text(new_text, encoding="utf-8")
                                                    elif "data" in target and target["data"] is not None:
                                                        target["data"] = new_text.encode("utf-8")
                                                    elif "data_b64" in target and target["data_b64"] is not None:
                                                        target["data_b64"] = _b64.b64encode(new_text.encode("utf-8")).decode("ascii")
                                                    else:
                                                        target["content"] = new_text
                                                    sources_copy[idx] = target
                                                    self.write("import", "import.sources", "import.sources", sources_copy)
                                                dlg.close()
                                                run_import()

                                            with ui.row().classes("justify-end gap-2 w-full mt-2"):
                                                ui.button("Cancel", on_click=dlg.close).props("flat")
                                                ui.button("Save & Re-validate", on_click=save_and_revalidate).classes("bg-blue-600 text-white")
                                        dlg.open()

                                    ui.button("Fix", icon="edit", on_click=open_fix_dialog).classes("ml-2")

                                def delete_source(i=i):
                                    sources_now = [dict(x) for x in self.state.import_.sources]
                                    removed = sources_now[i] if 0 <= i < len(sources_now) else {}
                                    remaining = [x for j, x in enumerate(sources_now) if j != i]
                                    if self.write("import", "import.sources", "import.sources", remaining):
                                        _cleanup_staged_source(removed, remaining)  # audit A2.2: no orphaned disk files
                                    redraw_sources()

                                ui.button("Delete", icon="delete", on_click=delete_source,
                                          color="red").classes("ml-2")

            async def on_upload(e):
                sources = [dict(s) for s in self.state.import_.sources]
                staged_assets: List[str] = []
                for f in e.files:
                    name = getattr(f, "name", "upload") or "upload"
                    raw = await read_upload_bounded(f)
                    if Path(name).suffix.lower() in IMAGE_ASSET_SUFFIXES:
                        # audit A2.3: queue image assets into assets/ so Markdown
                        # relative references (assets/<name>) resolve in Typst root.
                        try:
                            staged_assets.append(stage_uploaded_asset(name, raw))
                        except ValueError as exc:
                            with ui.context.client:
                                ui.notify(str(exc), type="negative")
                        continue
                    try:
                        sources.append(stage_uploaded_source(name, raw))
                    except ValueError as exc:
                        with ui.context.client:
                            ui.notify(str(exc), type="negative")
                        continue
                self.write("import", "import.sources", "import.sources", sources)
                redraw_sources()
                if staged_assets:
                    with ui.context.client:
                        ui.notify("Asset(s) staged: " + ", ".join(staged_assets)
                                  + " — relative paths like assets/<name> now resolve", type="positive")


            def run_import():
                result = self.adapter.run_import()
                self.adapter.save_state()
                self._last_import_result = result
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
                    repairs = getattr(self, "_last_tier1_repairs", None) or result.get("repairs", [])
                    ui.label(f"Repairs Applied (Tier 1) ({len(repairs)})").classes("font-bold text-sm")
                    if not repairs:
                        ui.label("— none —").classes("text-sm text-gray-500")
                    for rep_row in repairs:
                        ui.label(f"{rep_row.get('file', '')} [{rep_row.get('rule', '')}]: {rep_row.get('detail', '')}").classes("text-sm text-blue-800")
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

            def run_tier1_sanitize():
                from uape_layout.studio.import_pipeline import apply_tier1_repairs

                updated_sources, repairs = apply_tier1_repairs(self.state.import_.sources)
                self._last_tier1_repairs = repairs
                if repairs:
                    self.write("import", "import.sources", "import.sources", updated_sources)
                    with ui.context.client:
                        ui.notify(f"Tier 1 applied {len(repairs)} lossless repair(s)", type="positive")
                else:
                    with ui.context.client:
                        ui.notify("Tier 1: all text sources already clean", type="info")
                run_import()

            upload.on_multi_upload(on_upload)  # NiceGUI 4.2: .files lives on the multi-upload event
            with ui.row().classes("gap-2"):
                ui.button("Run import (full pipeline)", on_click=run_import).classes("bg-blue-600 text-white")
                ui.button("Tier 1: Auto-Sanitize (Lossless)", on_click=run_tier1_sanitize).classes("bg-emerald-600 text-white")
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
                    ui.label("Link candidates (triage lives in Tabs 6 & 7)").classes("font-bold")
                    total_cands = len(self.state.marketing.candidates) + len(self.state.community.candidates)
                    if total_cands == 0:
                        ui.label("No link candidates yet — import sources in Tab 2 (Import) first.").classes("text-sm text-gray-500")
                    # audit A3.1: read-only summary here — Accept/Reject/Reorder is owned
                    # by Tabs 6 (Marketing) and 7 (Community); no duplicate triage surface.
                    for kind in ("marketing", "community"):
                        cands = getattr(self.state, kind).candidates
                        counts = {"candidate": 0, "accepted": 0, "rejected": 0}
                        for cand in cands:
                            counts[cand.state] = counts.get(cand.state, 0) + 1
                        ui.label(f"{kind.capitalize()}: {len(cands)} candidate(s) · "
                                 f"{counts['accepted']} accepted · {counts['rejected']} rejected · "
                                 f"{counts['candidate']} pending decision").classes("text-sm")
                    with ui.row().classes("gap-2"):
                        ui.button("Review in 6 Marketing",
                                  on_click=lambda: self.tab_switch("6 Marketing")).classes("bg-gray-200")
                        ui.button("Review in 7 Community",
                                  on_click=lambda: self.tab_switch("7 Community")).classes("bg-gray-200")
                    ui.label("Duplicate resolutions (recorded, never silent)").classes("font-bold")
                    if not self.state.arrange.duplicates.resolutions:
                        ui.label("No duplicates recorded yet.").classes("text-sm text-gray-500")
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
                                up_btn = self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                             _seg_list(cfg.segments, i, "up"), "Up")
                                down_btn = self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                               _seg_list(cfg.segments, i, "down"), "Down")
                                if len(cfg.segments) <= 1 or i == 0:
                                    up_btn.disable()
                                if len(cfg.segments) <= 1 or i >= len(cfg.segments) - 1:
                                    down_btn.disable()
                                rm_btn = self.audited_action(part, f"{part}.segments", f"{part}.segments",
                                                             _seg_list(cfg.segments, i, "remove"), "Remove")
                                if len(cfg.segments) <= 1:
                                    rm_btn.disable()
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
                                f"Reset {part} (audited)")

    # ==================================================================
    # TABS 6/7 — Marketing / Community (same builder)
    # ==================================================================
    def append_keyword(self, keyword: str = "new-keyword") -> None:
        """Append a keyword using LIVE state (never a page-load snapshot)."""
        self.write("seo", "seo.keywords", "seo.keywords", list(self.state.seo.keywords) + [keyword])

    def tab_link_candidates(self, kind: str):
        title = "Marketing Funneling" if kind == "marketing" else "Community Building"
        select_options = link_candidate_select_options(kind)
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
                            self._swap_action(kind, kind, i, "up", "Up")
                            self._swap_action(kind, kind, i, "down", "Down")
                        with ui.row().classes("items-center gap-2"):
                            sel = ui.select(options=select_options, value=getattr(c, stage_field, select_options[0]),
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
                                final = build_utm_url(c.href, c.utm)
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
                    if not cands:
                        ui.button("Go to 2 Import", on_click=lambda: self.tab_switch("2 Import")).classes("bg-gray-200")
                # audit A3.2: bounded manual link entry — recorded as a CANDIDATE
                # (never auto-accepted; INV-007/INV-025 keep operator ownership).
                with ui.card().classes("w-full p-2 bg-gray-50"):
                    ui.label("Add link manually (recorded as candidate — never auto-accepted)").classes("text-sm font-bold")
                    with ui.row().classes("items-center gap-2 w-full"):
                        href_in = ui.input(label="href (http / https / mailto / tel)",
                                           placeholder="https://example.org/channel").classes("w-72")
                        label_in = ui.input(label="label").classes("w-48")
                        stage_in = ui.select(options=select_options, value=select_options[0],
                                             label=stage_field).classes("w-40")

                    def add_manual_link():
                        recorded = self.add_manual_candidate(
                            kind=kind, href=href_in.value or "", label=label_in.value or "",
                            stage=stage_in.value or select_options[0])
                        if not recorded:
                            from uape_layout.studio.import_pipeline import ALLOWED_SCHEMES

                            ui.notify(f"href must use an allowed scheme {ALLOWED_SCHEMES}", type="negative")
                            return
                        ui.notify("Candidate recorded — accept it below before it can ship (INV-007)",
                                  type="positive")

                    ui.button("Add candidate", icon="add_link", on_click=add_manual_link)
                self.audited_action(kind, f"{kind}.reset", kind, {"_reset": True},
                                    f"Reset {kind} (audited)")

        self.refresh_hooks.append(redraw)
        redraw()

    # ==================================================================
    # TAB 8 — SEO & Metadata
    # ==================================================================
    def tab_seo(self):
        # audit A4.1: responsive CSS grid (1 col mobile, 2 cols md, 4 cols xl)
        # replaces the fixed 4 x w-96 row that forced horizontal scrolling on
        # 1366px/1440px screens.
        with ui.element("div").classes(
                "grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6 w-full p-4 items-start"):
            with ui.column().classes("gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("A · Search").classes("text-lg font-bold")
                    ui.badge("HTML export").classes("bg-slate-100 text-slate-800")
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
                            with ui.row().classes("items-center gap-1"):
                                self.bind(self, "seo.keywords", index=None,
                                          path_override=f"seo.keywords.{i}", label=f"keyword {i + 1}")

                                def remove_keyword(i=i):
                                    # audit A4.2: keywords are removable (live state, audited write)
                                    live = list(self.state.seo.keywords)
                                    if 0 <= i < len(live):
                                        live.pop(i)
                                        self.write("seo", "seo.keywords", "seo.keywords", live)

                                ui.button(icon="remove", on_click=remove_keyword).props(
                                    f'aria-label="Remove keyword {i + 1}"')

                self.refresh_hooks.append(redraw_keywords)
                redraw_keywords()
                ui.button("Add keyword", on_click=lambda: self.append_keyword())
                serp = ui.card().classes("w-full")

                validation = ui.column()

            with ui.column().classes("gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("B · Social").classes("text-lg font-bold")
                    ui.badge("HTML export").classes("bg-slate-100 text-slate-800")
                for cid in ("social.og.title", "social.og.description", "social.og.image",
                            "social.og.image_alt", "social.og.url", "social.og.type",
                            "social.twitter.card", "social.twitter.site", "social.twitter.creator",
                            "social.twitter.title", "social.twitter.description", "social.twitter.image"):
                    self.bind(self, cid)
                social = ui.card().classes("w-full")

            with ui.column().classes("gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("C · Structured Data").classes("text-lg font-bold")
                    ui.badge("HTML export").classes("bg-slate-100 text-slate-800")
                for cid in ("schema.type", "schema.headline", "schema.description", "schema.image",
                            "schema.author.name", "schema.author.url", "schema.publisher.name",
                            "schema.publisher.logo", "schema.date_published", "schema.date_modified",
                            "schema.main_entity", "schema.in_language"):
                    self.bind(self, cid)
                jsonld_box = make_json_box("JSON-LD preview")

            with ui.column().classes("gap-2"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("D · Document Metadata").classes("text-lg font-bold")
                    ui.badge("PDF + HTML").classes("bg-slate-100 text-slate-800")
                for cid in ("doc_meta.title", "doc_meta.description", "doc_meta.date",
                            "doc_meta.rights", "doc_meta.identifier", "doc_meta.pdfa"):
                    self.bind(self, cid)
                doc_box = make_json_box("Document metadata preview")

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
                                f"Reset {panel} (audited)")

    # ==================================================================
    # TAB 9 — Preview (READ-ONLY)
    # ==================================================================
    def tab_preview(self):
        col = ui.column().classes("gap-2 p-4 w-full")
        compile_state: Dict[str, Any] = {"gen": 0, "last_key": None, "last_ver": 0}
        client = ui.context.client

        def redraw():
            if getattr(client, "is_deleted", False):
                return
            compile_state["gen"] += 1
            my_gen = compile_state["gen"]
            col.clear()
            with col:
                ui.label("Preview (read-only — reflect resolved output)").classes("text-xl font-bold")
                out = self.adapter.derive(document_title=self.state.doc_meta.title or "Untitled Document",
                                          current_url=self.state.seo.canonical_url or "https://example.invalid/doc",
                                          default_social_image=self.state.social.og.image)
                rep = validate(self.state)
                n_errors = len(rep.errors)
                n_warnings = len(rep.warnings)
                source = build_typst_source(self.state, out["resolved"])
                pdfa = bool(self.state.doc_meta.pdfa or self.state.publish.export_format == "pdfa-2u")
                page_num = max(1, int(self.state.preview.page))
                sources_key = tuple(
                    (s.get("name"), s.get("path"), s.get("content"), s.get("data_b64"))
                    for s in self.state.import_.sources
                )
                compile_key = (source, pdfa, sources_key)
                cached_pdf = EXPORT_DIR / "preview.pdf"
                already_compiled = compile_state["last_key"] == compile_key and cached_pdf.exists()

                status_text = preview_status_banner(n_errors, True if already_compiled else None)
                status_label = ui.label(
                    f"Audit status: {self.state.audit.sequence} recorded actions · "
                    f"Diagnostics: {n_errors} errors / {n_warnings} warnings · "
                    f"Status: {status_text}"
                ).classes("text-sm")
                if self.state.preview.stale:
                    ui.label("⚠ Geometry changed since the last preview — output may be stale. "
                             "Compile or refresh to mark fresh.").classes(
                        "bg-amber-100 text-amber-800 p-2 text-sm")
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
                def _iframe_markup(ver: int) -> str:
                    # audit A5.1: zoom is wired to the PDF iframe (#zoom=<pct>)
                    pct = int(round(float(compile_state.get("zoom", 1.0)) * 100))
                    return (f'<iframe src="/studio-files/preview.pdf?v={ver}#page={page_num}&zoom={pct}" '
                            f'width="100%" height="480px" title="Compiled PDF preview"></iframe>')

                with ui.row().classes("items-center gap-4"):
                    # audit A5.1: the dead `view` selector is removed; `zoom` is
                    # wired to the iframe and persists across redraws.
                    zoom = ui.number(label="zoom", value=float(compile_state.get("zoom", 1.0)),
                                     min=0.5, max=2.0, step=0.1).classes("w-40")

                    def _apply_zoom(_e=None) -> None:
                        compile_state["zoom"] = float(zoom.value or 1.0)
                        if compile_state["last_key"] == compile_key and cached_pdf.exists():
                            pdf_frame.set_content(_iframe_markup(int(compile_state["last_ver"])))

                    zoom.on_value_change(_apply_zoom)
                    self.bind(self, "preview.page")

                    def page_delta(d: int):
                        self.write("preview", "preview.page", "preview.page",
                                   max(1, int(self.state.preview.page) + d))

                    ui.button("◀ Prev page", on_click=lambda: page_delta(-1))
                    ui.button("Next page ▶", on_click=lambda: page_delta(1))
                pdf_card = ui.card().classes("w-full")
                with pdf_card:
                    ui.label("Live compiled PDF (from resolved state)").classes("font-bold")
                    if already_compiled:
                        ver = compile_state["last_ver"]
                        pdf_frame = ui.html(_iframe_markup(int(ver))).classes("w-full")
                        return
                    pdf_frame = ui.html(
                        '<div class="text-sm text-gray-500 p-2">Compiling live PDF…</div>'
                    ).classes("w-full")

                def _compile_sync() -> bytes:
                    import tempfile

                    with tempfile.TemporaryDirectory(prefix="uape-preview-") as tmpdir:
                        pdf_bytes, _qa = render_studio_document_pdf(
                            self.state,
                            out["resolved"],
                            Path(tmpdir) / "preview.pdf",
                        )
                        return pdf_bytes

                def _write_pdf_atomic(pdf_bytes: bytes) -> None:
                    import os
                    import tempfile

                    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
                    fd, tmp_name = tempfile.mkstemp(prefix="preview-", suffix=".pdf.tmp", dir=EXPORT_DIR)
                    try:
                        with os.fdopen(fd, "wb") as fh:
                            fh.write(pdf_bytes)
                            fh.flush()
                            os.fsync(fh.fileno())
                        os.replace(tmp_name, EXPORT_DIR / "preview.pdf")
                    except Exception:
                        try:
                            os.unlink(tmp_name)
                        except OSError:
                            pass
                        raise

                async def _compile_async():
                    if my_gen != compile_state["gen"] or getattr(client, "is_deleted", False):
                        return
                    try:
                        pdf_bytes = await run.io_bound(_compile_sync)
                        if my_gen != compile_state["gen"] or getattr(client, "is_deleted", False):
                            return
                        _write_pdf_atomic(pdf_bytes)
                        compile_state["last_key"] = compile_key
                        compile_state["last_ver"] = my_gen
                        banner = preview_status_banner(n_errors, True)
                        status_label.set_text(
                            f"Audit status: {self.state.audit.sequence} recorded actions · "
                            f"Diagnostics: {n_errors} errors / {n_warnings} warnings · "
                            f"Status: {banner}"
                        )
                        pdf_frame.set_content(_iframe_markup(my_gen))
                        if self.state.preview.stale:
                            self.write("preview", "preview.refresh", "preview.stale", False)  # fresh now
                    except RuntimeError:
                        return
                    except Exception as exc:  # noqa: BLE001
                        if my_gen != compile_state["gen"] or getattr(client, "is_deleted", False):
                            return
                        from uape_layout.studio.render import map_compile_error

                        mapped = map_compile_error(str(exc), source)
                        banner = preview_status_banner(n_errors, False)
                        try:
                            status_label.set_text(
                                f"Audit status: {self.state.audit.sequence} recorded actions · "
                                f"Diagnostics: {n_errors} errors / {n_warnings} warnings · "
                                f"Status: {banner}"
                            )
                            pdf_frame.set_content(
                                f'<div class="text-orange-600">DEGRADED (no live PDF) near '
                                f'{html_mod.escape(mapped["control"])}: '
                                f'{html_mod.escape(mapped["message"])}</div>'
                            )
                        except RuntimeError:
                            return

                ui.timer(0.05, _compile_async, once=True)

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
                    if not self.state.publish.targets:
                        ui.label("No publish targets configured yet. Exports still write locally to "
                                 f"{EXPORT_DIR}/ with an evidence receipt.").classes("text-sm text-gray-500")
                    for i, t in enumerate(self.state.publish.targets):
                        with ui.row().classes("items-center gap-2"):
                            self.bind(self, "publish.targets[].enabled", index=i)
                            self.bind(self, "publish.targets[].platform", index=i)
                            self.bind(self, "publish.targets[].account", index=i)

            self.refresh_hooks.append(redraw_targets)
            redraw_targets()
            evidence = make_json_box("Export evidence receipt")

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
                            dest_hint.set_text(
                                f"-> {resolve_export_target(dir_in.value, name_in.value, allowed_root=EXPORT_DIR)}"
                            )
                        except ValueError as exc:
                            dest_hint.set_text(str(exc))

                    name_in.on_value_change(update_hint)
                    dir_in.on_value_change(update_hint)
                    update_hint()

                    def run_to():
                        source = ""
                        try:
                            target = resolve_export_target(dir_in.value, name_in.value, allowed_root=EXPORT_DIR)
                        except ValueError as exc:
                            ui.notify(str(exc), type="negative")
                            return
                        dialog.close()
                        target.parent.mkdir(parents=True, exist_ok=True)
                        try:
                            qa_report: Optional[dict] = None
                            qa_report_file: Optional[Path] = None
                            if fmt == "html":
                                html_doc = build_html_export(out)
                                target.write_text(html_doc, encoding="utf-8")
                            else:
                                qa_report_file = target.parent / "qa_report.json"
                                _pdf_bytes, qa_report = render_studio_document_pdf(
                                    self.state,
                                    out["resolved"],
                                    target,
                                    qa_report_path=qa_report_file,
                                )
                            qa_passed = qa_report.get("passed") if qa_report is not None else None
                            qa_issues = list(qa_report.get("issues", [])) if qa_report is not None else []
                            idem_key = out_idempotency_key(self.state)
                            payload = {
                                "export_format": fmt,
                                "artifact": str(target),
                                "artifact_sha256": sha256_file(target),
                                "idempotency_key": idem_key,
                                "resolved_metadata": out["resolved"],
                                "boxes": pdf_boxes(self.state),  # MediaBox/TrimBox/BleedBox from typed geometry
                                "fallback_records": out["fallback_records"],
                                "qa_passed": qa_passed,
                                "qa_issues": qa_issues,
                                "state": "draft",  # backend-owned; never advanced by the UI
                            }
                            if qa_report_file is not None and qa_report_file.is_file():
                                payload["qa_report"] = str(qa_report_file)
                            evidence_file = evidence_path_for(target.parent, idem_key)
                            evidence_file.write_text(json_dumps(payload), encoding="utf-8")
                            evidence.set_content(json_dumps(payload))
                            try:
                                rel = target.relative_to(EXPORT_DIR.resolve())
                                download_url = "/studio-files/" + str(rel).replace("\\", "/")
                            except ValueError:
                                download_url = None  # outside EXPORT_DIR: no static URL (path only)
                            if download_url:
                                last_export_box.clear()
                                with last_export_box:
                                    ui.link(f"Download {target.name}", download_url).classes(
                                        "text-blue-700 underline text-sm")
                                    ui.label(f"Saved to: {target}").classes("text-xs text-gray-500")
                            if qa_passed is False:
                                issue_preview = "; ".join(str(i) for i in qa_issues[:3])
                                suffix = f" ({issue_preview})" if issue_preview else ""
                                ui.notify(
                                    f"Export completed with QA issues (degraded): {target}{suffix} "
                                    f"(evidence: {evidence_file.name}; state remains backend-owned)",
                                    type="warning",
                                )
                            else:
                                ui.notify(
                                    f"Export complete: {target} (qa_passed={qa_passed}; "
                                    f"evidence: {evidence_file.name}; state remains backend-owned)",
                                    type="positive",
                                )
                        except Exception as exc:  # noqa: BLE001 — bounded + mapped, no raw traceback
                            from uape_layout.studio.render import map_compile_error
                            mapped = map_compile_error(str(exc), source)
                            evidence.set_content(json_dumps({"export_format": fmt, "status": "REJECTED",
                                                             "control": mapped["control"],
                                                             "detail": mapped["message"]}))
                            ui.notify(f"Export rejected near {mapped['control']}: {mapped['message']}",
                                      type="negative")

                    with ui.row():
                        ui.button("Cancel", on_click=dialog.close)
                        ui.button("Export here", on_click=run_to).classes("bg-green-600 text-white")
                dialog.open()

            ui.button("Export", on_click=do_export).classes("bg-green-600 text-white")
            # audit A5.3: download action on export completion (web equivalent of
            # "open export folder" — EXPORT_DIR is served at /studio-files).
            last_export_box = ui.column()

            def do_retry():
                ui.notify("Retry only valid when state=uncertain and re-query confirms non-receipt "
                          "(current state: draft — no retry possible)", type="warning")

            retry_btn = ui.button("Retry (uncertain only)", on_click=do_retry).props(
                'aria-label="Retry (only available when publication state is uncertain)"'
            )
            retry_btn.disable()
            retry_btn.tooltip("Available only when backend publication state is uncertain")
            # audit A5.3: clearly marked — no backend publication targets exist yet
            ui.label("Retry unavailable — backend publication targets are not configured yet "
                     "(exports still write locally with an evidence receipt).").classes(
                "text-xs text-gray-500")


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


async def read_upload_bounded(file_obj: Any, *, max_bytes: Optional[int] = None) -> bytes:
    """Read at most ``max_bytes + 1`` bytes from an upload handle so oversized
    payloads never exhaust RAM before the size check rejects them."""
    from uape_layout.studio.import_pipeline import MAX_SOURCE_SIZE

    limit = (MAX_SOURCE_SIZE if max_bytes is None else max_bytes) + 1
    if hasattr(file_obj, "content"):
        return file_obj.content.read(limit)
    return await file_obj.read(limit)


def stage_uploaded_source(name: str, raw: bytes, *, import_dir: Optional[Path] = None) -> Dict[str, str]:
    """Write an uploaded source file to disk (keeping base64 payloads out of
    studio-state.json), enforcing MAX_SOURCE_SIZE, symlink rejection, and
    basename sanitization."""
    import hashlib
    import os
    import tempfile

    from uape_layout.studio.import_pipeline import MAX_SOURCE_SIZE

    if len(raw) > MAX_SOURCE_SIZE:
        raise ValueError(f"upload '{name}' exceeds {MAX_SOURCE_SIZE} bytes limit ({len(raw)} bytes)")
    safe_name = Path((name or "upload").replace("\\", "/")).name
    if not safe_name or safe_name in (".", ".."):
        safe_name = "upload"
    target_dir = Path(import_dir) if import_dir is not None else IMPORT_DIR
    if target_dir.is_symlink():
        raise ValueError(f"upload directory must not be a symlink: {target_dir}")
    target_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = target_dir.resolve()
    digest = hashlib.sha256(raw).hexdigest()[:12]
    dest = target_dir / f"{digest}-{safe_name}"
    if not dest.resolve().is_relative_to(root_resolved):
        raise ValueError("upload target escaped import directory")
    fd, tmp_name = tempfile.mkstemp(dir=str(target_dir), prefix=".upload.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, dest)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return {"name": safe_name, "path": str(dest)}


def stage_uploaded_asset(name: str, raw: bytes, *, import_dir: Optional[Path] = None) -> str:
    """Stage an image asset into ``<import_dir>/assets/`` keeping its basename so
    Markdown relative references (``![alt](assets/bench_setup.svg)``) resolve in
    the Typst root during full-document renders (audit A2.3).  Same bounded
    upload discipline as ``stage_uploaded_source`` (size cap, symlink rejection,
    basename sanitization, atomic replace).  Re-uploading an asset with the same
    name replaces it (operator intent).  Returns the staged relative path."""
    import os
    import tempfile

    from uape_layout.studio.import_pipeline import MAX_SOURCE_SIZE

    if len(raw) > MAX_SOURCE_SIZE:
        raise ValueError(f"asset '{name}' exceeds {MAX_SOURCE_SIZE} bytes limit ({len(raw)} bytes)")
    safe_name = Path((name or "asset").replace("\\", "/")).name
    if not safe_name or safe_name in (".", ".."):
        safe_name = "asset"
    assets_dir = (Path(import_dir) if import_dir is not None else IMPORT_DIR) / "assets"
    if assets_dir.is_symlink() or assets_dir.parent.is_symlink():
        raise ValueError(f"asset directory must not be a symlink: {assets_dir}")
    assets_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = assets_dir.resolve()
    dest = assets_dir / safe_name
    if not dest.resolve().is_relative_to(root_resolved):
        raise ValueError("asset target escaped the assets directory")
    fd, tmp_name = tempfile.mkstemp(dir=str(assets_dir), prefix=".upload.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, dest)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return f"assets/{safe_name}"


def _cleanup_staged_source(removed: Dict[str, Any], remaining: List[Dict[str, Any]],
                           import_root: Optional[Path] = None) -> None:
    """Audit A2.2: deleting the LAST source row that references a staged file
    removes the staged file (and any ``.orig`` repair backup) from disk — no
    orphaned files linger in the import directory.  Files still referenced by
    another source row stay.  Best-effort: the audited state write already
    succeeded; deletion is confined to the staging root."""
    path_text = removed.get("path")
    if not path_text:
        return  # in-memory payload only (data_b64/content): nothing staged on disk
    if any(str(other.get("path") or "") == str(path_text) for other in remaining):
        return  # still referenced by another source row
    staged = Path(str(path_text))
    root = Path(import_root) if import_root is not None else IMPORT_DIR
    try:
        resolved = staged.resolve()
        root_resolved = root.resolve()
    except OSError:
        return
    if not resolved.is_relative_to(root_resolved):
        return  # never delete outside the staged import directory
    for candidate in (resolved, resolved.with_name(resolved.name + ".orig")):
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            pass  # best-effort cleanup; state is already consistent


def swap_candidate_order(candidates: List[Dict[str, Any]], index: int, op: str) -> List[Dict[str, Any]]:
    """Swap a candidate row with its adjacent neighbor and normalize order indices."""
    rows = [dict(r) for r in candidates]
    if op == "up" and 0 < index < len(rows):
        rows[index - 1], rows[index] = rows[index], rows[index - 1]
    elif op == "down" and 0 <= index < len(rows) - 1:
        rows[index + 1], rows[index] = rows[index], rows[index + 1]
    for pos, row in enumerate(rows):
        row["order"] = pos
    return rows


_LABEL_ACRONYMS = {"seo": "SEO", "og": "OG", "url": "URL", "pdfa": "PDF/A", "utm": "UTM", "id": "ID", "faq": "FAQ", "cta": "CTA"}


def aria_label_prop(label: str) -> str:
    """Return a safely escaped Quasar aria-label prop string."""
    single_line = " ".join(str(label).splitlines()).strip()
    return f'aria-label="{html_mod.escape(single_line, quote=True)}"'


def human_control_label(control_id: str) -> str:
    """Convert a dotted/bracketed control path into a readable WCAG label."""
    cleaned = control_id.replace("[]", "").replace(".", " · ").replace("_", " ").strip()
    parts: List[str] = []
    for raw_part in cleaned.split("·"):
        words = raw_part.strip().split()
        if not words:
            continue
        rendered = [
            _LABEL_ACRONYMS.get(w.lower(), w.capitalize() if i == 0 else w.lower())
            for i, w in enumerate(words)
        ]
        parts.append(" ".join(rendered))
    return " — ".join(parts) if parts else control_id


def preview_status_banner(validation_errors: int, pdf_ok: Optional[bool]) -> str:
    """Honest preview status: never READY until live PDF compilation succeeds."""
    if pdf_ok is None:
        return "COMPILING"
    if validation_errors > 0 or not pdf_ok:
        return "DEGRADED"
    return "READY"


def make_json_box(placeholder: str = ""):
    """Render escaped preformatted text without NiceGUI's code element (avoids NiceGUI 4.2.0 codehilite_*.css 404)."""
    def _markup(text: str) -> str:
        return (
            '<pre class="font-mono text-xs bg-gray-100 p-2 rounded border '
            f'overflow-auto max-h-64 whitespace-pre-wrap w-full">{html_mod.escape(text)}</pre>'
        )

    class _JsonBox:
        def __init__(self, initial: str) -> None:
            self._el = ui.html(_markup(initial)).classes("w-full")

        def set_content(self, text: str) -> None:
            self._el.set_content(_markup(text))

    return _JsonBox(placeholder)


def link_candidate_select_options(kind: str) -> List[str]:
    """Select options for Tab 6 (Marketing stages) vs Tab 7 (Community platforms),
    queried directly from uape_layout.studio.registry (INV-036 / INV-039)."""
    from uape_layout.studio.registry import COMMUNITY_PLATFORMS, FUNNEL_STAGES

    if kind == "marketing":
        return list(FUNNEL_STAGES)
    return list(COMMUNITY_PLATFORMS)


def build_utm_url(base_url: str, utm: Any) -> str:
    """Append URL-encoded UTM parameters while preserving existing query and #fragment."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    utm_pairs = [
        (k, str(v))
        for k, v in (
            ("utm_source", utm.source),
            ("utm_medium", utm.medium),
            ("utm_campaign", utm.campaign),
            ("utm_content", utm.content),
        )
        if v
    ]
    if not utm_pairs:
        return base_url
    parts = urlsplit(base_url)
    existing = parse_qsl(parts.query, keep_blank_values=True)
    new_query = urlencode(existing + utm_pairs)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def evidence_path_for(export_dir: Path, idempotency_key: str) -> Path:
    """Return a unique evidence receipt path scoped to the export idempotency key."""
    return export_dir / f"evidence-{idempotency_key}.json"


def resolve_export_target(directory: str, filename: str, *, allowed_root: Optional[Path] = None) -> Path:
    """Operator-chosen export destination (pure helper lives in studio.render)."""
    from uape_layout.studio.render import resolve_export_target as _resolve

    return _resolve(directory, filename, allowed_root=allowed_root)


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


_CONTENT_EXTENSIONS = frozenset({".md", ".markdown", ".docx", ".csv", ".xlsx", ".json"})


def _materialize_content_sources(sources: List[Dict[str, Any]], staging_dir: Path) -> List[Path]:
    """Resolve or materialize imported content sources (.md/.docx/.csv/.xlsx/.json)
    into ``staging_dir`` for ``collect_blocks_from_files``."""
    import base64

    paths: List[Path] = []
    for idx, s in enumerate(sources):
        raw_name = str(s.get("name") or s.get("path") or "")
        safe_name = Path(raw_name.replace("\\", "/")).name
        if not safe_name or safe_name in (".", ".."):
            continue
        suffix = Path(safe_name).suffix.lower()
        if suffix not in _CONTENT_EXTENSIONS:
            continue
        norm_suffix = ".md" if suffix == ".markdown" else suffix
        src_path = s.get("path")
        if src_path is not None:
            p = Path(src_path)
            if p.is_symlink() or not p.is_file():
                continue
            if norm_suffix == suffix:
                paths.append(p)
            else:
                staging_dir.mkdir(parents=True, exist_ok=True)
                dest = staging_dir / f"{idx:03d}_{Path(safe_name).stem}{norm_suffix}"
                dest.write_bytes(p.read_bytes())
                paths.append(dest)
            continue
        raw_bytes: Optional[bytes] = None
        if s.get("data") is not None:
            raw_bytes = bytes(s["data"])
        elif s.get("data_b64") is not None:
            raw_bytes = base64.b64decode(s["data_b64"], validate=True)
        elif s.get("content") is not None:
            raw_bytes = str(s["content"]).encode("utf-8")
        if raw_bytes is None:
            continue
        staging_dir.mkdir(parents=True, exist_ok=True)
        dest = staging_dir / f"{idx:03d}_{Path(safe_name).stem}{norm_suffix}"
        dest.write_bytes(raw_bytes)
        paths.append(dest)
    return paths


def render_studio_document_pdf(
    state: StudioState,
    resolved: Dict[str, Any],
    output_pdf_path: Path,
    qa_report_path: Optional[Path] = None,
) -> tuple[bytes, Optional[dict]]:
    """Render full imported document PDF via ``uape_layout.pipeline`` when content
    sources are present, falling back to metadata-only Typst compilation otherwise."""
    import tempfile

    out_pdf = Path(output_pdf_path)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="uape-studio-render-") as tmpdir:
        tmp = Path(tmpdir)
        staged_assets_dir = IMPORT_DIR / "assets"
        if staged_assets_dir.is_dir():
            import shutil

            shutil.copytree(staged_assets_dir, tmp / "assets", dirs_exist_ok=True)
        content_files = _materialize_content_sources(state.import_.sources, tmp / "sources")
        if content_files:
            from uape_layout.pipeline import collect_blocks_from_files, render_blocks_to_pdf

            resolved_qa_path = qa_report_path if qa_report_path is not None else (out_pdf.parent / "qa_report.json")
            try:
                blocks, _ingested, block_files = collect_blocks_from_files(
                    content_files,
                    assets_dir=tmp / "assets",
                    figure_policy="auto",
                )
                title = str(resolved.get("doc_meta.title") or state.doc_meta.title or "Untitled Document")
                page_preset = state.page.media if state.page.media != "custom" else None
                _result, qa_report = render_blocks_to_pdf(
                    blocks,
                    out_pdf,
                    title=title,
                    page_preset=page_preset,
                    typst_root_dir=tmp / "typst_root",
                    cache_dir=tmp / "cache",
                    qa_report_path=resolved_qa_path,
                    block_files=block_files,
                )
            except SystemExit as exc:
                raise ValueError(str(exc) or "Import pipeline rejected input") from exc
            return out_pdf.read_bytes(), qa_report

        from uape_layout.studio.render import compile_typst_pdf

        source = build_typst_source(state, resolved)
        typ_path = tmp / "document.typ"
        typ_path.write_text(source, encoding="utf-8")
        pdfa = bool(state.doc_meta.pdfa or state.publish.export_format == "pdfa-2u")
        pdf_bytes = compile_typst_pdf(typ_path, pdfa=pdfa, root=tmp)
        out_pdf.write_bytes(pdf_bytes)
        return pdf_bytes, None


def build_html_export(out: Dict[str, Any]) -> str:
    """HTML export emits ALL metadata from resolved values (every tag traced,
    HTML attributes and embedded JSON-LD escaped against script breakout)."""
    head = []
    for tag, value, trace in out["og_tags"] + out["twitter_tags"]:
        head.append(f'<meta property="{tag}" content="{html_mod.escape(str(value), quote=True)}" '
                    f'data-trace="{trace}">')
    for row in out["doc_metadata"]["html_meta"]:
        rel = "link" if row["name"] == "canonical" else "meta"
        if rel == "link":
            head.append(f'<link rel="canonical" href="{html_mod.escape(str(row["content"] or ""), quote=True)}" '
                        f'data-trace="{row["trace"]}">')
        else:
            head.append(f'<meta name="{row["name"]}" content="{html_mod.escape(str(row["content"] or ""), quote=True)}" '
                        f'data-trace="{row["trace"]}">')
    import json as _json

    jsonld_safe = (
        _json.dumps(out["jsonld"])
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    head.append('<script type="application/ld+json">' + jsonld_safe + "</script>")
    lang_safe = html_mod.escape(str(out["resolved"]["seo.lang"] or "en"), quote=True)
    body = f"<h1>{html_mod.escape(str(out['resolved']['doc_meta.title'] or 'Untitled'))}</h1>\n"
    body += f"<p>{html_mod.escape(str(out['resolved']['seo.description'] or ''))}</p>\n"
    return ('<!DOCTYPE html>\n<html lang="' + lang_safe + '">\n<head>\n'
            + "\n".join(head) + "\n</head>\n<body>\n" + body + "</body>\n</html>\n")


AUTHN_NOTICE = (
    "UAPE Operator Studio (MVP 01) has no built-in authentication. "
    "Bind to 127.0.0.1 for local use or place behind a reverse proxy "
    "enforcing SSO/mTLS/authentication before exposing on a network."
)


def is_non_loopback_host(host: str) -> bool:
    """Return True if ``host`` binds beyond local loopback."""
    h = (host or "").strip().lower()
    return h not in {"127.0.0.1", "localhost", "::1"}


def log_event(event: str, *, level: str = "INFO", **fields: Any) -> Dict[str, Any]:
    """Emit one compact structured JSON log line via stdlib logging."""
    import datetime as _dt
    import json as _json
    import logging as _logging

    norm_level = level.upper()
    if norm_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        norm_level = "INFO"
    payload: Dict[str, Any] = {
        **fields,
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "level": norm_level,
        "event": event,
    }
    logger = _logging.getLogger("uape.studio")
    log_level = getattr(_logging, norm_level, _logging.INFO)
    logger.log(log_level, _json.dumps(payload, default=str, ensure_ascii=False))
    return payload


def _is_dir_writable(path: Path) -> bool:
    import os
    import tempfile

    if not path.is_dir():
        return False
    probe_path: Optional[str] = None
    try:
        fd, probe_path = tempfile.mkstemp(dir=str(path), prefix=".ready-probe-")
        os.close(fd)
        return True
    except OSError:
        return False
    finally:
        if probe_path:
            try:
                os.unlink(probe_path)
            except OSError:
                pass


def check_readiness(export_dir: Path, import_dir: Path) -> tuple[bool, Dict[str, Any]]:
    """Evaluate readiness of Studio runtime dependencies."""
    try:
        import typst  # noqa: F401

        typst_ok = True
    except Exception:  # noqa: BLE001
        typst_ok = False

    try:
        from uape_layout.font_assurance import FONTS_DIR

        fonts_ok = Path(FONTS_DIR).is_dir()
    except Exception:  # noqa: BLE001
        fonts_ok = False

    checks = {
        "typst": typst_ok,
        "fonts_dir": fonts_ok,
        "export_dir_writable": _is_dir_writable(Path(export_dir)),
        "import_dir_writable": _is_dir_writable(Path(import_dir)),
    }
    return all(checks.values()), checks


def register_pages() -> StudioUI:
    studio = StudioUI()

    @ui.page("/")
    def index():
        ui.page_title("UAPE Operator Studio")
        ui.add_css(FOCUS_CSS)  # WCAG 2.4.7 visible focus ring (Quasar default is label-color only)
        with ui.header().classes("bg-slate-800 text-white"):
            ui.label("UAPE Operator Studio — MVP 01").classes("text-lg font-bold")
            ui.label("every action audited · nothing ships without operator decision").classes("text-sm opacity-80")
        with ui.tabs() as tabs:
            studio.tab_switch = lambda name: tabs.set_value(name)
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

    existing_paths = {getattr(r, "path", None) for r in app.routes}
    if "/health" not in existing_paths:
        @app.get("/health")
        def health_probe():
            return {"status": "ok", "service": "uape-operator-studio"}
    if "/ready" not in existing_paths:
        from fastapi.responses import JSONResponse

        @app.get("/ready")
        def ready_probe():
            ok, checks = check_readiness(EXPORT_DIR, IMPORT_DIR)
            if not ok:
                log_event("studio_ready_degraded", level="WARNING", checks=checks)
            return JSONResponse(
                status_code=200 if ok else 503,
                content={"status": "ready" if ok else "not_ready", "checks": checks},
            )

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    app.add_static_files("/studio-files", str(EXPORT_DIR))
    return studio


STUDIO = register_pages()  # pages register on import (test tooling serves them)


# WCAG 2.4.7: a visible focus ring on every focused field — Quasar's stock focus
# is only a label-color shift, which the UX bar rejects as a focus indicator.
FOCUS_CSS = """
.q-field--focused {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
  border-radius: 4px;
}
.q-field:has(:focus-visible) {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
}
"""


def main() -> None:
    import argparse
    import logging as _logging

    _logging.basicConfig(level=_logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser(description="UAPE Operator Studio (MVP 01)")
    ap.add_argument("--host", default="127.0.0.1",
                    help="bind address (default 127.0.0.1; there is no authentication)")
    ap.add_argument("--port", type=int, default=8080, help="port (default 8080)")
    ap.add_argument("--show", action=argparse.BooleanOptionalAction, default=False,
                    help="open the browser (disable in headless environments)")
    ap.add_argument("--reload", action=argparse.BooleanOptionalAction, default=False,
                    help="hot-reload on source edits (default off: stray build/sdist trees "
                         "at the repo root caused reload storms that took the preview down)")
    args, _extra = ap.parse_known_args()  # tolerate foreign argv (test harness runs this file as __main__)
    if __name__ == "__main__":
        if is_non_loopback_host(args.host):
            log_event("studio_authn_warning", level="WARNING", host=args.host, notice=AUTHN_NOTICE)
        log_event("studio_startup", host=args.host, port=args.port)
    # Preview stability: no hot-reload by default. Opt-in --reload still excludes the
    # known artifact trees (bare dir names become uvicorn exclude_dirs, the only filter
    # mechanism robust to uvicorn's right-anchored Path.match).
    ui.run(host=args.host, port=args.port, title="UAPE Operator Studio", show=args.show,
           reload=args.reload,
           uvicorn_reload_excludes=".*, .py[cod], .sw.*, ~*, build, dist-release")


if __name__ in {"__main__", "__mp_main__"}:
    main()
