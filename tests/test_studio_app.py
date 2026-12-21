"""MVP 01 app-level checks — the studio renders all 10 tabs and every UI write
routes through the audited state layer (INV-017/020 at the UI boundary)."""
from __future__ import annotations

import pytest

pytest.importorskip("nicegui")

from nicegui import ui
from nicegui.testing import User

import studio_app
from studio_app import StudioUI
from uape_layout.studio.controls import CONTROLS


@pytest.mark.nicegui_main_file("studio_app.py")
async def test_all_ten_tabs_render(user: User) -> None:
    await user.open("/")
    await user.should_see("UAPE Operator Studio")
    for tab in ("1 Page Setup", "2 Import", "3 Arrange", "4 Header", "5 Footer",
                "6 Marketing", "7 Community", "8 SEO & Metadata", "9 Preview", "10 Publish"):
        user.find(tab)


def test_ui_writes_go_through_state_layer(tmp_path) -> None:
    from uape_layout.studio.adapter import OperatorStateAdapter

    studio = StudioUI(adapter=OperatorStateAdapter(state_path=tmp_path / "state.json"))
    before = studio.state.audit.sequence
    studio.write("page_setup", "page.media", "page.media", "a5")
    assert studio.state.page.media == "a5"
    assert studio.state.audit.sequence == before + 1  # audited
    rec = studio.state.audit.changes[-1]
    assert rec["before"] == "a4" and rec["after"] == "a5"
    studio.write("page_setup", "page_setup.reset", "page", {"_reset": True})
    assert studio.state.page.media == "a4"  # reset restores visible default
    assert studio.state.audit.changes[-1]["reason"]  # reset reason recorded


def test_every_registry_control_is_bindable() -> None:
    """The binder must know every state-bound control kind (no hidden gaps)."""
    known = {"text", "textarea", "select", "number", "length", "checkbox", "color", "toggle",
             "action", "read_only", "list_editor", "table", "multiselect", "tag",
             "date", "url", "button"}
    for c in CONTROLS:
        assert c.kind in known, c.control_id
