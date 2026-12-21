"""P2 tests — validation matrix (INV-040), sanitization, injection fixtures (INV-037)."""
from __future__ import annotations

import pytest

from uape_layout.studio.i18n import EN
from uape_layout.studio.state import StudioState, set_path
from uape_layout.studio.units import LengthError, parse_length
from uape_layout.studio.validation import (ERROR, WARNING, export_blockers, sanitize_enum,
                                           sanitize_length, validate_field, validate_page_setup)


# ---------------------------------------------------------------- injection fixtures
# Operator text must NEVER reach Typst source: every one of these must be
# REJECTED by the typed parse layer (they are the INV-037 fixture set).
INJECTION_FIXTURES = [
    '11pt)#[#panic("pwned")]',
    '2.5cm\\',                      # trailing backslash escapes a closing quote
    '"; #set page(fill: red); "',
    "11pt, fill: red",
    "${jndi:ldap://x}",
    "11pt\n#set text(fill: red)",
    "'; import os; os.system('id'); '",
    "../../etc/passwd",
    "<script>alert(1)</script>",
    "11pt; let x = 1",
    "1e9999mm",
    "nan",
    "infmm",
]


@pytest.mark.parametrize("payload", INJECTION_FIXTURES)
def test_injection_fixture_rejected(payload):
    with pytest.raises(LengthError):
        parse_length(payload)


def test_enum_sanitization_allowlist_only():
    assert sanitize_enum("A4", ("a4", "a5"), "page.media") == "a4"
    with pytest.raises(ValueError):
        sanitize_enum("a4; #set page", ("a4", "a5"), "page.media")


def test_sanitize_length_round_trips_typed_value():
    assert sanitize_length("2.5cm") == {"value": 2.5, "unit": "cm"}
    assert sanitize_length({"value": 2.5, "unit": "cm"}) == {"value": 2.5, "unit": "cm"}


# ---------------------------------------------------------------- field rules
def test_every_rule_message_resolves():
    s = StudioState()
    cases = {
        "page.bleed.top": {"value": 50.0, "unit": "mm"},       # bleed_range
        "page.columns": 7,                                       # columns_range
        "page.numbering.start": -3,                             # numbering_start_range
        "typography.font.size": {"value": 200.0, "unit": "pt"},  # font_size_range
        "typography.line_spacing": 9.9,                         # line_spacing_range
        "typography.lang": "xx",                                # lang_iso
        "template.id": "nonexistent",                           # template_missing
    }
    for path, bad in cases.items():
        findings = validate_field(path, bad)
        assert findings, f"{path} must reject {bad!r}"
        for f in findings:
            assert f.message_key in EN, f.rule  # INV-040: named message exists
            assert f.severity in (ERROR, WARNING)


def test_field_rules_accept_valid_values():
    assert validate_field("page.bleed.top", {"value": 3.175, "unit": "mm"}) == []
    assert validate_field("page.columns", 2) == []
    assert validate_field("page.numbering.start", 0) == []
    assert validate_field("typography.font.size", {"value": 11.0, "unit": "pt"}) == []
    assert validate_field("typography.line_spacing", 1.4) == []
    assert validate_field("typography.lang_extras", ["te", "en"]) == []
    assert validate_field("page.media", "a4") == []
    assert validate_field("page.numbering.format", "lower_roman") == []


# ---------------------------------------------------------------- cross-field matrix
def test_trim_must_fit_media():
    s = set_path(StudioState(), "page.trim.width", {"value": 400.0, "unit": "mm"})
    rules = {f.rule for f in validate_page_setup(s)}
    assert "trim_le_media" in rules


def test_bleed_range_and_margin_range():
    s = set_path(StudioState(), "page.bleed.top", {"value": 25.0, "unit": "mm"})
    s = set_path(s, "page.margin.top", {"value": 20.0, "unit": "cm"})
    rules = {f.rule for f in validate_page_setup(s)}
    assert "bleed_range" in rules and "margin_range" in rules


def test_gutter_warning_not_error():
    s = set_path(StudioState(), "page.margin.gutter", {"value": 3.0, "unit": "cm"})
    findings = [f for f in validate_page_setup(s) if f.path == "page.margin.gutter"]
    assert findings and findings[0].severity == WARNING
    assert findings[0].rule == "gutter_gt_margin"
    assert export_blockers(findings) == []  # warnings never block export


def test_matrix_error_keys_resolve():
    s = set_path(StudioState(), "page.columns", 9)
    for f in validate_page_setup(s):
        assert f.message_key in EN


def test_defaults_are_valid():
    assert export_blockers(validate_page_setup(StudioState())) == []
