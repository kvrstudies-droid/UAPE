"""P3 tests — rebuilt Page Setup UI: i18n labels (never raw keys), sections,
inline-error contract elements, and the single-column field model."""
from __future__ import annotations

import pytest

pytest.importorskip("nicegui")

from nicegui.testing import User

from uape_layout.studio.controls import CONTROLS
from uape_layout.studio.i18n import EN, t


def test_no_label_is_a_raw_control_key():
    """INV-039: visible labels come from the dictionary, never the state key."""
    for c in CONTROLS:
        if c.tab != "page_setup":
            continue
        label = t(c.i18n_key)
        assert label != c.control_id
        assert not label.startswith("page.") and not label.startswith("typography.")
        assert label.strip()


def test_page_setup_error_messages_are_actionable():
    """INV-040: every page_setup error message names a fix (non-empty, distinct key)."""
    keys = [k for k in EN if k.startswith("studio.page_setup.errors.")]
    assert len(keys) >= 15
    for k in keys:
        assert EN[k].strip() and len(EN[k]) > 10


@pytest.mark.nicegui_main_file("studio_app.py")
async def test_page_setup_sections_and_field_labels_render(user: User) -> None:
    await user.open("/")
    await user.should_see("UAPE Operator Studio")
    for text in ("1 Page", "2 Typography", "3 Template", "Header / Footer",
                 "Media (sheet size)", "Trim width", "Line spacing (multiplier)",
                 "Reset to template (audited)", "Open Header tab"):
        user.find(text)
