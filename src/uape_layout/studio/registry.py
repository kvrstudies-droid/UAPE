"""Registry layer (INV-036) — every select control's options come from a
registry call, never from an in-code list scattered through the UI.

Registries queried here:

* **Font registry** — the FA assured inventory from ``fonts/manifest.json``
  (via :mod:`uape_layout.font_assurance`): vendored families + typst-embedded
  families + the figure family.  Every family exposes ``scripts[]`` — the
  source of truth for the mixed-script warning rule (INV-035).  System fonts
  are excluded by contract (FA R-FA-7.1: never sourced from the operating
  system).
* **Template registry** — the document templates the distribution knows:
  the live working template (``current``), the shipped master template
  (``master.typ``), plus any ``*.typ`` templates discovered in the template
  directories (forward-compatible scan; nothing is hardcoded in the UI).
* **Language registry** — ISO 639-1 codes mapped to writing scripts, for the
  primary/additional-language controls and INV-035.
* **Schema enums** — declared fixed inventories (papers, orientations, …).
  They live HERE as data tables so the control registry never spells options
  inline.

Machine check ``INV-036`` (``checks.run_all``) asserts that every
select/multiselect control's options equal the registry call result.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel

REPO = Path(__file__).resolve().parents[3]

# ---------------------------------------------------------------------------
# Declared schema enums (fixed inventories — data, not UI literals)
# ---------------------------------------------------------------------------
PAPERS: Tuple[str, ...] = ("a4", "a5", "letter", "legal", "mobile", "custom")
MEDIA: Tuple[str, ...] = PAPERS  # sheet sizes (schema 2.0.0 name)
TRIM_DEFAULTS_MM: Dict[str, Tuple[float, float]] = {
    "a4": (210.0, 297.0),
    "a5": (148.0, 210.0),
    "letter": (215.9, 279.4),
    "legal": (215.9, 355.6),
    "mobile": (108.0, 192.0),
    "custom": (210.0, 297.0),
}
PAPER_DIMS_MM: Dict[str, Tuple[float, float]] = TRIM_DEFAULTS_MM
ORIENTATIONS: Tuple[str, ...] = ("portrait", "landscape")
NUMBERING_STYLES: Tuple[str, ...] = ("none", "arabic", "roman")  # legacy v1 names
NUMBERING_FORMATS: Tuple[str, ...] = (
    "none", "decimal", "lower_roman", "upper_roman", "lower_alpha", "upper_alpha",
)
NUMBERING_PATTERNS: Dict[str, str] = {
    "decimal": "1", "lower_roman": "i", "upper_roman": "I",
    "lower_alpha": "a", "upper_alpha": "A",
}
BLEED_PRESETS: Tuple[str, ...] = ("none", "standard", "custom")
STANDARD_BLEED_MM: float = 3.175  # 0.125 in print standard
UNITS: Tuple[str, ...] = ("mm", "cm", "in", "pt")
LENGTH_UNITS: Tuple[str, ...] = UNITS
DEDUPE_POLICIES: Tuple[str, ...] = ("report", "merge-candidates", "auto-by-hash")
COLLISION_POLICIES: Tuple[str, ...] = ("namespace", "hash-suffix", "literal-suffix")
LINK_SCHEMES: Tuple[str, ...] = ("http", "https", "mailto", "tel")
SEGMENT_ALIGNMENTS: Tuple[str, ...] = ("left", "center", "right")
LINK_TARGETS: Tuple[str, ...] = ("_blank", "_self")
FONT_WEIGHTS: Tuple[str, ...] = ("normal", "bold")
FONT_STYLES: Tuple[str, ...] = ("normal", "italic")
BORDER_STYLES: Tuple[str, ...] = ("none", "bottom", "top", "box")
VISIBILITY_PAGES: Tuple[str, ...] = ("all", "odd", "even")
SEGMENT_TOKENS: Tuple[str, ...] = ("page", "date", "title", "author", "section", "brand")
OG_TYPES: Tuple[str, ...] = ("article", "website", "profile")
TWITTER_CARDS: Tuple[str, ...] = ("summary", "summary_large_image")
EXPORT_FORMATS: Tuple[str, ...] = ("pdf", "pdfa-2u", "html")
MISSED_RUN_POLICIES: Tuple[str, ...] = ("skip", "catch-up-all", "coalesce-latest")
TOC_PLACEMENTS: Tuple[str, ...] = ("front", "back")
NAV_PLACEMENTS: Tuple[str, ...] = ("sidebar", "header", "footer")
TAB_TYPES: Tuple[str, ...] = ("brand", "website", "contact", "telegram", "whatsapp", "youtube", "custom")
CANDIDATE_STATES: Tuple[str, ...] = ("candidate", "accepted", "rejected")
FUNNEL_STAGES: Tuple[str, ...] = ("capture", "lead", "intent", "carry")
PLATFORM_HINTS: Tuple[str, ...] = ("x", "linkedin", "facebook", "instagram", "tiktok", "youtube", "pinterest", "other")
COMMUNITY_PLATFORMS: Tuple[str, ...] = ("discord", "telegram", "whatsapp", "youtube", "newsletter", "forum", "events", "other")
ICON_MODES: Tuple[str, ...] = ("platform", "custom")
SCHEMA_TYPES: Tuple[str, ...] = ("article", "blog_posting", "news_article", "web_page")
# state vocabulary is lowercase (INV-039); schema.org casing applied at emission
SCHEMA_TYPE_NAMES: Dict[str, str] = {"article": "Article", "blog_posting": "BlogPosting",
                                     "news_article": "NewsArticle", "web_page": "WebPage"}
VIEW_MODES: Tuple[str, ...] = ("thumbnails", "single", "continuous")
TARGET_PLATFORMS: Tuple[str, ...] = ("file", "web", "email")

# ---------------------------------------------------------------------------
# Language registry — ISO 639-1 code -> writing script (INV-035 source)
# ---------------------------------------------------------------------------
LANG_SCRIPTS: Dict[str, str] = {
    "en": "Latin",
    "fr": "Latin",
    "de": "Latin",
    "es": "Latin",
    "hi": "Devanagari",
    "te": "Telugu",
    "ta": "Tamil",
    "kn": "Kannada",
}


class LanguageInfo(BaseModel):
    code: str
    script: str


def list_languages() -> List[LanguageInfo]:
    return [LanguageInfo(code=code, script=script) for code, script in sorted(LANG_SCRIPTS.items())]


def list_language_codes() -> Tuple[str, ...]:
    return tuple(sorted(LANG_SCRIPTS))


def script_of_language(code: str) -> Optional[str]:
    return LANG_SCRIPTS.get(code)


# ---------------------------------------------------------------------------
# Font registry — FA assured inventory (fonts/manifest.json).  Every family
# exposes scripts[]; paths/licenses come from provenance records, never OS.
# ---------------------------------------------------------------------------
class FontInfo(BaseModel):
    family: str
    scripts: List[str]
    path: Optional[str] = None
    license: str = ""
    source: str = ""


# Role -> writing scripts for families whose manifest rows carry role but no
# explicit scripts[] (typst-embedded + figure families).  Vendored families
# always carry explicit scripts[] in the manifest (FA contract).
_ROLE_SCRIPTS: Dict[str, Tuple[str, ...]] = {
    "body-te": ("Telugu", "Latin"),
    "display-te": ("Telugu", "Latin"),
    "classical-te": ("Telugu", "Latin"),
    "body-latin": ("Latin",),
    "body-latin-alt": ("Latin",),
    "math": ("Latin",),
    "mono": ("Latin",),
    "figure-latin": ("Latin",),
}


def _font_assurance_manifest() -> Any:
    from uape_layout.font_assurance import load_manifest

    manifest, _issues = load_manifest()
    return manifest


def list_fonts() -> List[FontInfo]:
    """Full font registry: [{family, scripts, path, license, source}].

    Deduplicated by family (files under one family merge), deterministic
    order (manifest order: vendored, embedded, figure).
    """
    manifest = _font_assurance_manifest()
    rows: List[FontInfo] = []
    seen: Dict[str, FontInfo] = {}
    if manifest is None:
        return rows

    def add(family: str, scripts: Sequence[str], path: Optional[str], license_: str, source: str) -> None:
        if family in seen:
            row = seen[family]
            for s in scripts:
                if s not in row.scripts:
                    row.scripts.append(s)
            return
        row = FontInfo(family=family, scripts=list(scripts), path=path, license=license_, source=source)
        seen[family] = row
        rows.append(row)

    for entry in manifest.fonts:  # vendored (scripts + license recorded in manifest)
        add(entry.family, entry.scripts, f"fonts/{entry.file}", entry.license, "vendored")
    for entry in manifest.embedded_families:  # typst-embedded (provenance rows)
        add(entry.family, _ROLE_SCRIPTS.get(entry.role, ("Latin",)), None,
            f"{entry.source} ({entry.version_bound})", "typst-embedded")
    fl = manifest.figure_latin  # matplotlib-bundled figure family
    add(fl.family, _ROLE_SCRIPTS.get(fl.role, ("Latin",)), None,
        f"{fl.source} ({fl.version_bound})", "figure")
    return rows


def list_font_families() -> Tuple[str, ...]:
    return tuple(row.family for row in list_fonts())


def fonts_by_family() -> Dict[str, FontInfo]:
    return {row.family: row for row in list_fonts()}


def family_supports(family: str, script: str) -> bool:
    """INV-035 primitive: does `family` support `script` per the registry?"""
    row = fonts_by_family().get(family)
    return bool(row and script in row.scripts)


def stack_supports(font_stack: Sequence[str], script: str) -> bool:
    return any(family_supports(f, script) for f in font_stack)


def script_warnings(lang_codes: Sequence[str], font_stack: Sequence[str]) -> List[str]:
    """INV-035 (warn-only): for every declared extra language, the font stack
    must contain a registry font supporting that language's script."""
    warns: List[str] = []
    for code in lang_codes:
        script = script_of_language(code)
        if script is None:
            warns.append(f"language {code!r} has no script in the language registry (INV-035)")
            continue
        if not stack_supports(font_stack, script):
            warns.append(f"no font in the stack supports {script} (declared language {code!r}) "
                         f"— pick a registry font with scripts[] covering {script} (INV-035)")
    return warns


# ---------------------------------------------------------------------------
# Template registry — real templates only: the live working template, the
# shipped master template, and any *.typ found in the template directories.
# ---------------------------------------------------------------------------
class TemplateInfo(BaseModel):
    id: str
    version: str
    label: str
    path: Optional[str] = None


_TEMPLATE_DIRS: Tuple[Path, ...] = (
    REPO / "templates",
    Path(__import__("sysconfig").get_path("data")) / "share" / "uape_layout" / "templates",
)
_VERSIONED = re.compile(r"^(?P<name>.+?)[@-](?P<version>\d+\.\d+\.\d+)\.typ$")


def list_templates() -> List[TemplateInfo]:
    rows: List[TemplateInfo] = [
        TemplateInfo(id="current", version="1.0.0",
                     label="Current working template (live studio state)"),
        TemplateInfo(id="master", version="0.1.0",
                     label="Master document template (master.typ)", path="master.typ"),
    ]
    seen = {row.id for row in rows}
    for d in _TEMPLATE_DIRS:
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.typ")):
            m = _VERSIONED.match(f.name)
            tid = m.group("name") if m else f.stem
            version = m.group("version") if m else "1.0.0"
            if tid in seen:
                continue
            seen.add(tid)
            rows.append(TemplateInfo(id=tid, version=version,
                                     label=f"{tid} ({f.name})", path=str(f)))
    return rows


def template_ids() -> Tuple[str, ...]:
    return tuple(t.id for t in list_templates())


# ---------------------------------------------------------------------------
# Select-option dispatch — the ONE place that answers "what options does
# control X show?"  INV-036 checks every select/multiselect against this.
# ---------------------------------------------------------------------------
_ENUM_OPTIONS: Dict[str, Tuple[str, ...]] = {
    "page.media": MEDIA,
    "page.orientation": ORIENTATIONS,
    "page.numbering.format": NUMBERING_FORMATS,
    "page.bleed_preset": BLEED_PRESETS,
    "page.unit_display": UNITS,
    "import.dedupe_policy": DEDUPE_POLICIES,
    "import.collision_policy": COLLISION_POLICIES,
    "import.link_extraction.schemes": LINK_SCHEMES,
    "typography.lang": tuple(sorted(LANG_SCRIPTS)),
    "typography.lang_extras": tuple(sorted(LANG_SCRIPTS)),
    "seo.lang": tuple(sorted(LANG_SCRIPTS)),
    "schema.in_language": tuple(sorted(LANG_SCRIPTS)),
    "template.id": (),  # registry-dispatched (below)
    "typography.font.family": (),  # registry-dispatched (fonts)
    "typography.font_stack": (),  # registry-dispatched (fonts)
    "header.border.style": BORDER_STYLES,
    "footer.border.style": BORDER_STYLES,
    "header.visibility.pages": VISIBILITY_PAGES,
    "footer.visibility.pages": VISIBILITY_PAGES,
    "header.segments[].tokens": SEGMENT_TOKENS,
    "footer.segments[].tokens": SEGMENT_TOKENS,
    "header.segments[].link.target": LINK_TARGETS,
    "footer.segments[].link.target": LINK_TARGETS,
    "header.segments[].align": SEGMENT_ALIGNMENTS,
    "footer.segments[].align": SEGMENT_ALIGNMENTS,
    "header.segments[].font.family": (),  # registry-dispatched (fonts)
    "footer.segments[].font.family": (),  # registry-dispatched (fonts)
    "header.segments[].font.weight": FONT_WEIGHTS,
    "footer.segments[].font.weight": FONT_WEIGHTS,
    "header.segments[].font.style": FONT_STYLES,
    "footer.segments[].font.style": FONT_STYLES,
    "arrange.toc.placement": TOC_PLACEMENTS,
    "arrange.nav.placement": NAV_PLACEMENTS,
    "arrange.tabs[].type": TAB_TYPES,
    "marketing.candidates[].state": CANDIDATE_STATES,
    "community.candidates[].state": CANDIDATE_STATES,
    "marketing.candidates[].funnel_stage": FUNNEL_STAGES,
    "marketing.candidates[].platform_hint": PLATFORM_HINTS,
    "community.candidates[].platform": COMMUNITY_PLATFORMS,
    "community.candidates[].icon": ICON_MODES,
    "social.og.type": OG_TYPES,
    "social.twitter.card": TWITTER_CARDS,
    "schema.type": SCHEMA_TYPES,
    "preview.view_mode": VIEW_MODES,
    "publish.export_format": EXPORT_FORMATS,
    "publish.targets[].platform": TARGET_PLATFORMS,
    "publish.missed_run_policy": MISSED_RUN_POLICIES,
}

_FONT_CONTROLS = frozenset({
    "typography.font.family", "typography.font_stack",
    "header.segments[].font.family", "footer.segments[].font.family",
})


def registry_options(control_id: str) -> Tuple[str, ...]:
    """The registry call result for one select/multiselect control."""
    if control_id in _FONT_CONTROLS:
        return list_font_families()
    if control_id == "template.id":
        return template_ids()
    if control_id in _ENUM_OPTIONS:
        return _ENUM_OPTIONS[control_id]
    raise KeyError(f"no registry declared for select control {control_id!r}")


def select_registry_coverage(control_ids: Sequence[str]) -> List[str]:
    """INV-036 helper: control ids with no registry call (empty list = covered)."""
    return [cid for cid in control_ids if cid not in _FONT_CONTROLS and cid not in _ENUM_OPTIONS]
