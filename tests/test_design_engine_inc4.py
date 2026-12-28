"""Phase 3 Increment 4 controls: modular 0.25pt scale, Telugu leading, Gestalt, table widths."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_load_module("uape_layout.design_engine", "src/uape_layout/design_engine.py")
_load_module("uape_layout.design_engine_geometry", "src/uape_layout/design_engine_geometry.py")
tokens_mod = _load_module("uape_layout.design_engine_tokens", "src/uape_layout/design_engine_tokens.py")
de = sys.modules["uape_layout.design_engine"]
schema = _load_module("uape_layout_schema_inc4", "src/uape_layout/schema.py")


def test_modular_scale_quarter_pt_and_monotonic_across_presets():
    for preset in ("a4", "a5", "letter", "legal", "mobile"):
        title = tokens_mod.resolve_role_tokens("title", "section", page_preset=preset)
        h1 = tokens_mod.resolve_role_tokens("heading", "heading-1", page_preset=preset)
        h2 = tokens_mod.resolve_role_tokens("subheading", "heading-2", page_preset=preset)
        h3 = tokens_mod.resolve_role_tokens("subheading", "heading-3", page_preset=preset)
        h4 = tokens_mod.resolve_role_tokens("subheading", "heading-4", page_preset=preset)
        h5 = tokens_mod.resolve_role_tokens("subheading", "heading-5", page_preset=preset)
        h6 = tokens_mod.resolve_role_tokens("subheading", "heading-6", page_preset=preset)
        body = tokens_mod.resolve_role_tokens("body", page_preset=preset)
        src = tokens_mod.resolve_role_tokens("source-attribution", page_preset=preset)

        chain = [title, h1, h2, h3, h4, h5, h6, body, src]
        for tok in chain:
            assert (tok.font_size_pt * 4.0) % 1 == 0, f"{preset} {tok.role} not 0.25pt grid: {tok.font_size_pt}"

        assert (
            title.font_size_pt
            > h1.font_size_pt
            > h2.font_size_pt
            > h3.font_size_pt
            > h4.font_size_pt
            > h5.font_size_pt
            > h6.font_size_pt
            == body.font_size_pt
            > src.font_size_pt
        )


def test_telugu_optical_leading_positive_and_negative():
    for preset in ("a4", "mobile"):
        te_body = tokens_mod.resolve_role_tokens("body", lang="te", page_preset=preset)
        en_body = tokens_mod.resolve_role_tokens("body", lang="en", page_preset=preset)
        assert te_body.leading_mult == 1.15
        assert en_body.leading_mult == 1.0


def test_gestalt_proximity_positive_and_negative():
    h1 = tokens_mod.resolve_role_tokens("heading", "heading-1")
    h2 = tokens_mod.resolve_role_tokens("subheading", "heading-2")
    assert h1.gap_before_pt >= 1.5 * h1.gap_after_pt
    assert h2.gap_before_pt >= 1.5 * h2.gap_after_pt
    tokens_mod.validate_gestalt_proximity(h1)
    tokens_mod.validate_gestalt_proximity(h2)

    bad = tokens_mod.DesignTokens(
        role="heading",
        sub_role="heading-1",
        font_size_pt=17.75,
        weight="bold",
        slant="normal",
        leading_mult=1.0,
        gap_before_pt=8.0,
        gap_after_pt=10.0,
        alignment="left",
        keep_together=True,
        page_break_policy="sticky_with_next",
        colour_role="ink",
    )
    with pytest.raises(de.AdeError) as exc:
        tokens_mod.validate_gestalt_proximity(bad)
    assert exc.value.code == de.AdeFailure.CLS


def test_proportional_table_column_widths_mixed_and_equal():
    mixed_headers = [
        schema.TableCell(spans=[schema.TextSpan(text="ID")], is_header=True),
        schema.TableCell(spans=[schema.TextSpan(text="Detailed Description of Resistance")], is_header=True),
    ]
    mixed_rows = [[
        schema.TableCell(spans=[schema.TextSpan(text="1")]),
        schema.TableCell(spans=[schema.TextSpan(text="Ohm's law relates voltage and current linearly.")]),
    ]]
    w_mixed = tokens_mod.compute_proportional_column_widths(mixed_headers, mixed_rows)
    assert len(w_mixed) == 2
    assert w_mixed[0] == 1.0
    assert w_mixed[1] > w_mixed[0]

    equal_headers = [
        schema.TableCell(spans=[schema.TextSpan(text="ColA")], is_header=True),
        schema.TableCell(spans=[schema.TextSpan(text="ColB")], is_header=True),
        schema.TableCell(spans=[schema.TextSpan(text="ColC")], is_header=True),
    ]
    equal_rows = [[
        schema.TableCell(spans=[schema.TextSpan(text="1234")]),
        schema.TableCell(spans=[schema.TextSpan(text="5678")]),
        schema.TableCell(spans=[schema.TextSpan(text="9012")]),
    ]]
    w_equal = tokens_mod.compute_proportional_column_widths(equal_headers, equal_rows)
    assert w_equal == [1.0, 1.0, 1.0]
