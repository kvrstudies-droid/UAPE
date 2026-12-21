"""Schema migration — explicit, deterministic, recorded (never silent).

v1 (schema_version 1.0.0) -> v2 (2.0.0) renumbers the page/typography
vocabulary per the Page Setup mission target field model:

* ``page.paper``            -> ``page.media`` (trim defaults follow the sheet)
* ``page.margin.left/right``-> ``page.margin.inside/outside`` (documented
  LTR assumption: left = inside)
* ``page.margin.link``      -> ``page.margin.sides_locked`` (name fix)
* length strings            -> typed ``{value, unit}`` (units.parse_length)
* ``numbering.style``       -> ``numbering.format`` (none|arabic|roman ->
  none|decimal|lower_roman)
* ``typography.base_family/base_size/line_height`` -> ``typography.font.family/
  font.size/line_spacing``
* ``page.header.*/page.footer.*`` REMOVED (single owner = Header/Footer tabs;
  the values were legacy duplicates and are recorded as dropped, never reused)

Every step returns a record row; the adapter writes them into the audit trail
with ``actor="migration"``.  Unknown schema versions raise — legacy is never
auto-accepted.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .registry import TRIM_DEFAULTS_MM
from .units import LengthError, parse_length, parse_multiplier

CURRENT_SCHEMA_VERSION = "2.0.0"

# Deliverable 2 — machine-readable migration table (rendered in the FDE report).
MIGRATION_TABLE: List[Dict[str, str]] = [
    {"from": "schema_version=1.0.0", "to": "schema_version=2.0.0", "rule": "bump", "note": "page/typography vocabulary 2.0.0"},
    {"from": "page.paper", "to": "page.media", "rule": "rename+passthrough", "note": "media = stock sheet; trim follows TRIM_DEFAULTS_MM"},
    {"from": "(derived)", "to": "page.trim.{width,height}", "rule": "derive-from-media", "note": "finished size defaults per sheet; custom -> a4 dims"},
    {"from": "page.margin.top/bottom", "to": "page.margin.top/bottom", "rule": "parse-length", "note": "string -> {value, unit}"},
    {"from": "page.margin.left", "to": "page.margin.inside", "rule": "rename+parse-length", "note": "LTR assumption: left = binding side"},
    {"from": "page.margin.right", "to": "page.margin.outside", "rule": "rename+parse-length", "note": "LTR assumption: right = fore-edge"},
    {"from": "page.margin.link", "to": "page.margin.sides_locked", "rule": "rename", "note": "disambiguate from hyperlinks"},
    {"from": "(default)", "to": "page.margin.gutter", "rule": "default", "note": "0mm"},
    {"from": "page.bleed.*", "to": "page.bleed.*", "rule": "parse-length", "note": "string -> {value, unit}"},
    {"from": "(derived)", "to": "page.bleed_preset", "rule": "derive-from-bleed", "note": "all-zero=none; all-3.175mm=standard; else custom"},
    {"from": "page.numbering.style=none|arabic|roman", "to": "page.numbering.format=none|decimal|lower_roman",
     "rule": "enum-map", "note": "closed set gains upper/lower alpha + upper_roman"},
    {"from": "page.numbering.start", "to": "page.numbering.start", "rule": "passthrough", "note": ""},
    {"from": "(default)", "to": "page.unit_display", "rule": "default", "note": "mm (print standard)"},
    {"from": "typography.base_family", "to": "typography.font.family", "rule": "rename", "note": "one vocabulary"},
    {"from": "typography.base_size", "to": "typography.font.size", "rule": "parse-length", "note": "string -> {value, unit}"},
    {"from": "typography.line_height", "to": "typography.line_spacing", "rule": "parse-multiplier", "note": "misnomer fix; value stays a multiplier"},
    {"from": "typography.lang/lang_extras/font_stack", "to": "same", "rule": "passthrough", "note": ""},
    {"from": "template.id/version", "to": "same", "rule": "passthrough", "note": ""},
    {"from": "(default)", "to": "template.applied_hash", "rule": "default", "note": "INV-042: recorded when a template is applied"},
    {"from": "(default)", "to": "template.overridden_fields", "rule": "default", "note": "INV-042"},
    {"from": "page.header.*", "to": "(removed)", "rule": "drop-with-record", "note": "single owner = Header tab (INV-038)"},
    {"from": "page.footer.*", "to": "(removed)", "rule": "drop-with-record", "note": "single owner = Footer tab (INV-038)"},
    {"from": "schema.type (PascalCase)", "to": "schema.type (lowercase)", "rule": "enum-map",
     "note": "INV-039 lowercase vocabulary; schema.org casing at emission"},
    {"from": "(default)", "to": "revision", "rule": "default", "note": "optimistic-lock counter"},
]

_NUMBERING_MAP = {"none": "none", "arabic": "decimal", "roman": "lower_roman"}


def _len_dict(text: Any, default_unit: str = "mm") -> Dict[str, Any]:
    ln = parse_length(text, default_unit=default_unit)
    return {"value": ln.value, "unit": ln.unit}


def migrate_v1_to_v2(data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Deterministic v1 -> v2 migration.  Returns (new_data, records)."""
    records: List[Dict[str, Any]] = []

    def rec(path: str, before: Any, after: Any, rule: str) -> None:
        records.append({"path": path, "before": before, "after": after, "rule": rule})

    out = dict(data)
    page_in = dict(out.get("page") or {})
    typo_in = dict(out.get("typography") or {})
    templ_in = dict(out.get("template") or {})
    page: Dict[str, Any] = {}

    # media + trim
    media = page_in.pop("paper", "a4")
    page["media"] = media
    rec("page.media", media, media, "rename+passthrough from page.paper")
    tw, th = TRIM_DEFAULTS_MM.get(media, TRIM_DEFAULTS_MM["custom"])
    page["trim"] = {"width": {"value": tw, "unit": "mm"}, "height": {"value": th, "unit": "mm"}}
    rec("page.trim", None, page["trim"], "derive-from-media")

    page["orientation"] = page_in.pop("orientation", "portrait")

    # margins
    margin_in = dict(page_in.pop("margin") or {})
    margin: Dict[str, Any] = {}
    for side_old, side_new in (("top", "top"), ("bottom", "bottom"),
                               ("left", "inside"), ("right", "outside")):
        raw = margin_in.pop(side_old, None)
        if raw is None:
            continue
        try:
            margin[side_new] = _len_dict(raw, default_unit="cm")
        except LengthError as exc:
            margin[side_new] = {"value": 2.0 if side_new in ("inside", "outside") else 2.5, "unit": "cm"}
            rec(f"page.margin.{side_new}", raw, margin[side_new], f"parse-length fallback ({exc.code})")
            continue
        rec(f"page.margin.{side_new}", raw, margin[side_new], "parse-length")
    link = margin_in.pop("link", False)
    margin["sides_locked"] = bool(link)
    rec("page.margin.sides_locked", link, margin["sides_locked"], "rename from page.margin.link")
    margin["gutter"] = {"value": 0.0, "unit": "mm"}
    for k, v in margin_in.items():  # leftovers: recorded drops
        rec(f"page.margin.{k}", v, None, "drop-with-record (unknown v1 field)")
    page["margin"] = margin

    # bleed + preset
    bleed_in = dict(page_in.pop("bleed") or {})
    bleed: Dict[str, Any] = {}
    for side in ("top", "bottom", "inside", "outside"):
        raw = bleed_in.pop(side, "0mm")
        try:
            bleed[side] = _len_dict(raw)
        except LengthError as exc:
            bleed[side] = {"value": 0.0, "unit": "mm"}
            rec(f"page.bleed.{side}", raw, bleed[side], f"parse-length fallback ({exc.code})")
            continue
        rec(f"page.bleed.{side}", raw, bleed[side], "parse-length")
    page["bleed"] = bleed
    vals = [b["value"] * {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.0}[b["unit"]] for b in bleed.values()]
    if all(v == 0 for v in vals):
        preset = "none"
    elif all(abs(v - 3.175) < 1e-6 for v in vals):
        preset = "standard"
    else:
        preset = "custom"
    page["bleed_preset"] = preset
    rec("page.bleed_preset", None, preset, "derive-from-bleed")

    page["columns"] = int(page_in.pop("columns", 1))
    page["facing"] = bool(page_in.pop("facing", False))

    num_in = dict(page_in.pop("numbering") or {})
    style = num_in.pop("style", "arabic")
    fmt = _NUMBERING_MAP.get(style, "decimal")
    page["numbering"] = {"format": fmt, "start": int(num_in.pop("start", 1))}
    rec("page.numbering.format", style, fmt, "enum-map")
    page["unit_display"] = "mm"

    for k, v in page_in.items():
        if k in ("header", "footer"):
            rec(f"page.{k}", v, None, "drop-with-record (single owner = Header/Footer tab, INV-038)")
        else:
            rec(f"page.{k}", v, None, "drop-with-record (unknown v1 field)")

    # typography
    typo: Dict[str, Any] = {}
    fam = typo_in.pop("base_family", "Libertinus Serif")
    typo["font"] = {"family": fam, "size": {"value": 11.0, "unit": "pt"}}
    rec("typography.font.family", fam, fam, "rename from typography.base_family")
    raw_size = typo_in.pop("base_size", "11pt")
    try:
        typo["font"]["size"] = _len_dict(raw_size, default_unit="pt")
    except LengthError as exc:
        rec("typography.font.size", raw_size, typo["font"]["size"], f"parse-length fallback ({exc.code})")
    rec("typography.font.size", raw_size, typo["font"]["size"], "parse-length")
    raw_lh = typo_in.pop("line_height", "1.4")
    try:
        spacing = parse_multiplier(raw_lh)
    except LengthError:
        spacing = 1.4
        rec("typography.line_spacing", raw_lh, spacing, "parse-multiplier fallback")
    rec("typography.line_spacing", raw_lh, spacing, "parse-multiplier")
    typo["line_spacing"] = spacing
    for key in ("lang", "lang_extras", "font_stack"):
        if key in typo_in:
            typo[key] = typo_in.pop(key)
    for k, v in typo_in.items():
        rec(f"typography.{k}", v, None, "drop-with-record (unknown v1 field)")
    out["typography"] = typo

    # template layer (INV-042)
    template = {
        "id": templ_in.pop("id", "current"),
        "version": templ_in.pop("version", "1.0.0"),
        "applied_hash": "",
        "overridden_fields": [],
    }
    rec("template.applied_hash", None, "", "default (INV-042)")
    out["template"] = template

    out["page"] = page

    # schema.type vocabulary: v1 PascalCase -> v2 lowercase (INV-039), casing at emission
    schema_in = dict(out.get("schema") or {})
    if "type" in schema_in:
        _TYPE_MAP = {"Article": "article", "BlogPosting": "blog_posting",
                     "NewsArticle": "news_article", "WebPage": "web_page"}
        raw_type = schema_in["type"]
        new_type = _TYPE_MAP.get(raw_type, str(raw_type).lower())
        if new_type != raw_type:
            rec("schema.type", raw_type, new_type, "enum-map (lowercase vocabulary)")
            schema_in["type"] = new_type
            out["schema"] = schema_in

    out["revision"] = 0
    out["schema_version"] = CURRENT_SCHEMA_VERSION
    rec("schema_version", "1.0.0", CURRENT_SCHEMA_VERSION, "bump")
    return out, records


def ensure_current_schema(data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Pass v2 through; migrate v1 explicitly; refuse anything else."""
    version = str(data.get("schema_version") or "1.0.0")
    if version == CURRENT_SCHEMA_VERSION:
        return data, []
    if version == "1.0.0":
        return migrate_v1_to_v2(data)
    raise ValueError(f"unknown schema_version {version!r} — refusing to guess (explicit migration required)")
