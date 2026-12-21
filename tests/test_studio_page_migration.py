"""P1 tests — typed units, explicit migration v1→v2, naming conformance (INV-039),
and schema-2.0.0 field model (media/trim, inside/outside, numbering.format)."""
from __future__ import annotations

import json

import pytest

from uape_layout.studio.adapter import OperatorStateAdapter
from uape_layout.studio.controls import CONTROLS, check_control_coverage
from uape_layout.studio.i18n import coverage_problems
from uape_layout.studio.migration import (CURRENT_SCHEMA_VERSION, MIGRATION_TABLE,
                                          ensure_current_schema, migrate_v1_to_v2)
from uape_layout.studio.registry import NUMBERING_PATTERNS
from uape_layout.studio.state import StudioState, apply_change
from uape_layout.studio.units import Length, LengthError, format_length, parse_length, parse_multiplier


# ---------------------------------------------------------------- units
def test_parse_length_round_trip():
    for text in ("2.5cm", "30mm", "0.125in", "11pt", "2.5cm"):
        ln = parse_length(text)
        assert parse_length(format_length(ln)) == ln


def test_parse_length_bare_number_uses_default_unit():
    assert parse_length("30") == Length(value=30.0, unit="mm")
    assert parse_length("11", default_unit="pt").unit == "pt"


def test_parse_length_aliases_and_errors():
    assert parse_length("1 inches").unit == "in"
    for bad, code in (("", "length.empty"), ("abc", "length.format"),
                      ("10 furlong", "length.unit"), ("nan", "length.format")):
        with pytest.raises(LengthError) as exc:
            parse_length(bad)
        assert exc.value.code == code


def test_format_length_canonical():
    assert format_length(Length(value=2.5, unit="cm")) == "2.5cm"
    assert format_length(Length(value=11.0, unit="pt")) == "11pt"


def test_parse_multiplier():
    assert parse_multiplier("1.4") == 1.4
    assert parse_multiplier(2) == 2.0
    with pytest.raises(LengthError):
        parse_multiplier("1,4")


# ---------------------------------------------------------------- migration
def _v1_state():
    return json.loads(StudioState().model_dump(mode="json", by_alias=True))  # shaped below


def v1_fixture():
    """A realistic v1.0.0 state document (old vocabulary)."""
    return {
        "schema_version": "1.0.0",
        "page": {
            "paper": "a5",
            "orientation": "landscape",
            "margin": {"top": "3cm", "bottom": "3cm", "left": "15mm", "right": "15mm", "link": True},
            "bleed": {"top": "3.175mm", "bottom": "3.175mm", "inside": "3.175mm", "outside": "3.175mm"},
            "columns": 2,
            "facing": True,
            "numbering": {"style": "roman", "start": 3},
            "header": {"enabled": False, "height": "1cm", "content": "legacy"},
            "footer": {"enabled": True, "height": "1cm", "content": "legacy"},
        },
        "typography": {
            "base_family": "Libertinus Serif", "base_size": "12pt", "line_height": "1.5",
            "lang": "te", "lang_extras": ["en"], "font_stack": ["Libertinus Serif", "Noto Sans Telugu"],
        },
        "template": {"id": "master", "version": "1.2.0"},
    }


def test_migration_renames_and_typed_lengths():
    out, records = migrate_v1_to_v2(v1_fixture())
    page = out["page"]
    assert out["schema_version"] == CURRENT_SCHEMA_VERSION
    assert page["media"] == "a5"
    assert page["trim"]["width"] == {"value": 148.0, "unit": "mm"}  # a5 trim default
    assert page["margin"]["inside"] == {"value": 15.0, "unit": "mm"}  # left -> inside
    assert page["margin"]["outside"] == {"value": 15.0, "unit": "mm"}
    assert page["margin"]["sides_locked"] is True  # renamed from link
    assert page["bleed_preset"] == "standard"  # all sides 3.175mm
    assert page["numbering"] == {"format": "lower_roman", "start": 3}
    typo = out["typography"]
    assert typo["font"]["family"] == "Libertinus Serif"
    assert typo["font"]["size"] == {"value": 12.0, "unit": "pt"}
    assert typo["line_spacing"] == 1.5
    assert out["template"]["applied_hash"] == "" and out["template"]["overridden_fields"] == []
    assert "header" not in page and "footer" not in page  # single owner (INV-038)


def test_migration_records_every_step_deterministically():
    out1, rec1 = migrate_v1_to_v2(v1_fixture())
    out2, rec2 = migrate_v1_to_v2(v1_fixture())
    assert out1 == out2 and rec1 == rec2  # deterministic, byte-comparable
    paths = [r["path"] for r in rec1]
    assert "page.header" in paths and "page.footer" in paths  # drops are RECORDED (INV-006)
    assert all("rule" in r for r in rec1)


def test_migration_refuses_unknown_version():
    with pytest.raises(ValueError, match="unknown schema_version"):
        ensure_current_schema({"schema_version": "9.9.9"})
    same, recs = ensure_current_schema({"schema_version": CURRENT_SCHEMA_VERSION})
    assert recs == []


def test_migration_table_covers_v1_vocabulary():
    table = " ".join(r["from"] for r in MIGRATION_TABLE)
    for old in ("page.paper", "page.margin.left", "page.margin.link", "typography.base_size",
                "typography.line_height", "page.header.*", "page.footer.*"):
        assert old in table


# ---------------------------------------------------------------- naming (INV-039)
def test_inv039_every_control_key_resolves():
    keys = [c.i18n_key for c in CONTROLS] + [c.i18n_help_key for c in CONTROLS if c.i18n_help_key]
    assert coverage_problems(keys) == []


def test_inv039_no_synonyms_one_key_per_control():
    keys = [c.i18n_key for c in CONTROLS]
    assert len(keys) == len(set(keys))


# ---------------------------------------------------------------- field model
def test_inv018_still_green_after_rename():
    assert check_control_coverage() == []


def test_numbering_patterns_closed_set():
    assert NUMBERING_PATTERNS["decimal"] == "1"
    assert NUMBERING_PATTERNS["lower_roman"] == "i"
    assert NUMBERING_PATTERNS["upper_roman"] == "I"
    assert NUMBERING_PATTERNS["lower_alpha"] == "a"
    assert NUMBERING_PATTERNS["upper_alpha"] == "A"


def test_apply_change_bumps_revision():
    s = StudioState()
    s2 = apply_change(s, tab="page_setup", control="page.media", path="page.media", value="a5")
    assert s2.revision == 1 and s2.page.media == "a5"


def test_adapter_load_state_migrates_v1_file(tmp_path):
    p = tmp_path / "studio-state.json"
    p.write_text(json.dumps(v1_fixture()), encoding="utf-8")
    a = OperatorStateAdapter(state_path=p)
    a.load_state()
    assert a.state.schema_version == CURRENT_SCHEMA_VERSION
    assert a.state.page.media == "a5"
    mig = [c for c in a.state.audit.changes if c["actor"] == "migration"]
    assert mig, "migration must be recorded in the audit trail (never silent)"
    saved = json.loads(p.read_text(encoding="utf-8"))
    assert saved["schema_version"] == CURRENT_SCHEMA_VERSION  # explicit + persisted
