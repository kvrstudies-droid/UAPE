"""Wave 3 UX, preview accuracy, non-blocking status, and WCAG 2.2 regression tests."""
from __future__ import annotations

from uape_layout.studio.render import page_diagram_svg, preview_strip_svg
from uape_layout.studio.state import StudioState, set_path


def test_preview_strip_svg_separates_text_and_tokens_with_space() -> None:
    state = StudioState()  # default footer has text="Page", tokens=["page"]
    svg = preview_strip_svg(state, "footer")
    assert "Page[page]" not in svg
    assert "Page [page]" in svg


def test_page_diagram_svg_reflects_landscape_and_gutter() -> None:
    portrait = page_diagram_svg(StudioState())
    s_land = set_path(StudioState(), "page.orientation", "landscape")
    landscape = page_diagram_svg(s_land)
    assert "landscape" in landscape
    assert landscape != portrait
    # Paper rect width must exceed height for landscape.
    import re

    m = re.search(r'<rect data-role="paper" x="[^"]+" y="[^"]+" width="([^"]+)" height="([^"]+)"', landscape)
    assert m is not None, landscape
    assert float(m.group(1)) > float(m.group(2))

    # Gutter renders when > 0.
    s_gut = set_path(StudioState(), "page.margin.gutter", {"value": 8.0, "unit": "mm"})
    gut_svg = page_diagram_svg(s_gut)
    assert 'data-role="gutter"' in gut_svg


def test_preview_status_banner_never_reports_ready_without_pdf() -> None:
    import studio_app

    assert studio_app.preview_status_banner(validation_errors=0, pdf_ok=None) == "COMPILING"
    assert studio_app.preview_status_banner(validation_errors=0, pdf_ok=False) == "DEGRADED"
    assert studio_app.preview_status_banner(validation_errors=1, pdf_ok=True) == "DEGRADED"
    assert studio_app.preview_status_banner(validation_errors=0, pdf_ok=True) == "READY"


def test_no_ui_code_used_in_studio_app_avoids_codehilite_mime_error() -> None:
    from pathlib import Path

    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert "ui.code(" not in src


def test_human_control_label_avoids_raw_schema_keys() -> None:
    import studio_app

    lbl = studio_app.human_control_label("import.dedupe_policy")
    assert "." not in lbl
    assert "[]" not in lbl
    assert "dedupe" in lbl.lower()

    seg_lbl = studio_app.human_control_label("header.segments[].font.weight")
    assert "[]" not in seg_lbl
    assert "weight" in seg_lbl.lower()

    assert "SEO" in studio_app.human_control_label("seo.canonical_url")
    assert "URL" in studio_app.human_control_label("seo.canonical_url")


def test_aria_label_prop_escapes_quotes_and_html() -> None:
    import studio_app

    prop = studio_app.aria_label_prop('Width "mm" <x>&\nline2')
    assert prop.startswith('aria-label="') and prop.endswith('"')
    inner = prop[len('aria-label="') : -1]
    assert '"' not in inner
    assert "<" not in inner
    assert "\n" not in inner
    assert "&quot;" in inner
    assert "&lt;" in inner
    assert "&amp;" in inner


def test_studio_app_no_raw_aria_label_interpolation() -> None:
    from pathlib import Path

    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert 'aria-label="{display_label}"' not in src


def test_tab_preview_guards_client_deletion_and_cache_busts_pdf_iframe() -> None:
    from pathlib import Path

    src = Path("studio_app.py").read_text(encoding="utf-8")
    assert "is_deleted" in src
    assert "?v=" in src
    assert "last_key" in src
    assert "os.replace" in src

