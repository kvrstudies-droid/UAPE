"""Studio state document (MVP 01 §7) — one source of truth.

Every UI control reads from and writes to exactly one path in this document.
Mutations go exclusively through :func:`apply_change` / :func:`reset_section`
so that every operator action is audited (INV-020) and no hidden state can
affect output (INV-017).  The audit trail is sequence-ordered and contains NO
wall-clock (byte-comparable deterministic state layer — existing discipline).
"""
from __future__ import annotations

import json
import warnings
from typing import Any, Dict, List, Optional, Tuple

warnings.filterwarnings("ignore", message='Field name "schema"')

from pydantic import BaseModel, Field

from .units import Length


# --------------------------------------------------------------------------
# Page / typography — schema 2.0.0 (typed lengths: {value, unit}; see
# docs/fde-report-page-setup-2026-12-19.md migration table).  One vocabulary:
# media/trim (sheet vs finished), margins inside/outside (+gutter), numbered
# enum formats.  page.header.*/page.footer.* REMOVED — Header/Footer tabs are
# the single owners (INV-038).
# --------------------------------------------------------------------------
class Trim(BaseModel):
    width: Length = Field(default_factory=lambda: Length(value=210.0, unit="mm"))
    height: Length = Field(default_factory=lambda: Length(value=297.0, unit="mm"))


class Margin(BaseModel):
    top: Length = Field(default_factory=lambda: Length(value=2.5, unit="cm"))
    bottom: Length = Field(default_factory=lambda: Length(value=2.5, unit="cm"))
    inside: Length = Field(default_factory=lambda: Length(value=2.0, unit="cm"))
    outside: Length = Field(default_factory=lambda: Length(value=2.0, unit="cm"))
    gutter: Length = Field(default_factory=lambda: Length(value=0.0, unit="mm"))
    sides_locked: bool = True


class Bleed(BaseModel):
    top: Length = Field(default_factory=lambda: Length(value=0.0, unit="mm"))
    bottom: Length = Field(default_factory=lambda: Length(value=0.0, unit="mm"))
    inside: Length = Field(default_factory=lambda: Length(value=0.0, unit="mm"))
    outside: Length = Field(default_factory=lambda: Length(value=0.0, unit="mm"))


class Numbering(BaseModel):
    format: str = "decimal"  # none|decimal|lower_roman|upper_roman|lower_alpha|upper_alpha
    start: int = 1


class Page(BaseModel):
    media: str = "a4"  # a4|a5|letter|legal|custom (the stock sheet)
    trim: Trim = Field(default_factory=Trim)
    orientation: str = "portrait"
    margin: Margin = Field(default_factory=Margin)
    bleed: Bleed = Field(default_factory=Bleed)
    bleed_preset: str = "none"  # none|standard|custom
    columns: int = 1
    facing: bool = False
    numbering: Numbering = Field(default_factory=Numbering)
    unit_display: str = "mm"  # mm|cm|in|pt (display only)


class Font(BaseModel):
    family: str = "Libertinus Serif"
    size: Length = Field(default_factory=lambda: Length(value=11.0, unit="pt"))


class Typography(BaseModel):
    font: Font = Field(default_factory=Font)
    line_spacing: float = 1.4  # multiplier; emitter converts to Typst leading
    lang: str = "en"
    lang_extras: List[str] = Field(default_factory=list)  # additional ISO 639-1 codes (te, hi, ta, ...)
    font_stack: List[str] = Field(default_factory=lambda: ["Libertinus Serif", "Noto Sans Telugu"])  # ordered fallback chain


class Template(BaseModel):
    id: str = "current"
    version: str = "1.0.0"
    applied_hash: str = ""  # sha256 of the template file at apply time (INV-042)
    overridden_fields: List[str] = Field(default_factory=list)  # operator fields that differ from the template layer


# --------------------------------------------------------------------------
# Import
# --------------------------------------------------------------------------
class LinkExtractionCfg(BaseModel):
    enabled: bool = True
    schemes: List[str] = Field(default_factory=lambda: ["http", "https", "mailto", "tel"])


class ClassificationCfg(BaseModel):
    rules_version: str = "1.0.0"


class ValidationEntry(BaseModel):
    """One recorded validation finding (INV-006/INV-033: never silent)."""
    file: str = ""
    reason: str = ""
    block: Optional[str] = None


class ImportValidation(BaseModel):
    """Validation report of the last import run (visible in the Import tab)."""
    status: str = "clean"  # clean | degraded  (INV-004: any error -> degraded, never clean)
    errors: List[ValidationEntry] = Field(default_factory=list)
    warnings: List[ValidationEntry] = Field(default_factory=list)
    rejections: List[ValidationEntry] = Field(default_factory=list)
    files_processed: int = 0
    links_extracted: int = 0
    figures_detected: int = 0


class ImportCfg(BaseModel):
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    kind: str = "current-affairs"
    dedupe_policy: str = "report"  # report | merge-candidates | auto-by-hash
    collision_policy: str = "namespace"  # namespace | hash-suffix | literal-suffix
    link_extraction: LinkExtractionCfg = Field(default_factory=LinkExtractionCfg)
    classification: ClassificationCfg = Field(default_factory=ClassificationCfg)
    validation: ImportValidation = Field(default_factory=ImportValidation)


# --------------------------------------------------------------------------
# Arrange
# --------------------------------------------------------------------------
class Toc(BaseModel):
    depth: int = 3
    placement: str = "front"
    label: str = "Contents"
    visible: bool = True


class Nav(BaseModel):
    enabled: bool = True
    placement: str = "sidebar"


class LinksCfg(BaseModel):
    candidates: List[Dict[str, Any]] = Field(default_factory=list)


class DuplicatesCfg(BaseModel):
    resolutions: List[Dict[str, Any]] = Field(default_factory=list)


class TabField(BaseModel):
    name: str = ""
    type: str = "custom"
    value: str = ""
    enabled: bool = True


class Arrange(BaseModel):
    toc: Toc = Field(default_factory=Toc)
    nav: Nav = Field(default_factory=Nav)
    links: LinksCfg = Field(default_factory=LinksCfg)
    duplicates: DuplicatesCfg = Field(default_factory=DuplicatesCfg)
    tabs: List[TabField] = Field(default_factory=list)
    finalization: Dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------
# Header / Footer
# --------------------------------------------------------------------------
class SegmentLink(BaseModel):
    href: Optional[str] = None
    target: str = "_blank"


class SegmentImage(BaseModel):
    path: Optional[str] = None
    width: Optional[str] = None


class SegmentFont(BaseModel):
    family: str = "Libertinus Serif"
    size: str = "9pt"
    weight: str = "normal"
    style: str = "normal"


class Segment(BaseModel):
    id: str = ""
    text: str = ""
    tokens: List[str] = Field(default_factory=list)
    link: SegmentLink = Field(default_factory=SegmentLink)
    image: SegmentImage = Field(default_factory=SegmentImage)
    align: str = "left"
    font: SegmentFont = Field(default_factory=SegmentFont)
    color: str = "#333333"
    uppercase: bool = False
    letter_spacing: str = "0pt"


class Background(BaseModel):
    color: str = "#ffffff"


class Border(BaseModel):
    style: str = "none"
    width: str = "0pt"
    color: str = "#000000"


class Visibility(BaseModel):
    first_page_only: bool = False
    pages: str = "all"


class Header(BaseModel):
    enabled: bool = True
    height: str = "1.2cm"
    ascent: str = "0.5cm"
    background: Background = Field(default_factory=Background)
    border: Border = Field(default_factory=Border)
    visibility: Visibility = Field(default_factory=Visibility)
    segments: List[Segment] = Field(default_factory=lambda: [Segment(id="h1", text="Brand",
                                                                    font=SegmentFont(family="Libertinus Serif", size="9pt", weight="bold"))])


class Footer(BaseModel):
    enabled: bool = True
    height: str = "1cm"
    descent: str = "0.5cm"
    background: Background = Field(default_factory=Background)
    border: Border = Field(default_factory=Border)
    visibility: Visibility = Field(default_factory=Visibility)
    segments: List[Segment] = Field(default_factory=lambda: [Segment(id="f1", text="Page", tokens=["page"],
                                                                    align="center",
                                                                    font=SegmentFont(family="Libertinus Serif", size="8pt", weight="normal"),
                                                                    color="#666666")])


# --------------------------------------------------------------------------
# Marketing / Community
# --------------------------------------------------------------------------
class Utm(BaseModel):
    source: Optional[str] = None
    medium: Optional[str] = None
    campaign: Optional[str] = None
    content: Optional[str] = None


class MarketingCandidate(BaseModel):
    id: str = ""
    source: str = "manual"
    anchor_text: str = ""
    href: str = ""
    classification: Dict[str, Any] = Field(default_factory=lambda: {"hint": "marketing", "operator": None})
    state: str = "candidate"  # candidate | accepted | rejected
    order: int = 1
    funnel_stage: str = "lead"  # capture | lead | intent | carry
    platform_hint: str = "other"
    utm: Utm = Field(default_factory=Utm)


class Marketing(BaseModel):
    candidates: List[MarketingCandidate] = Field(default_factory=list)


class CommunityCandidate(BaseModel):
    id: str = ""
    source: str = "manual"
    anchor_text: str = ""
    href: str = ""
    platform: str = "other"
    classification: Dict[str, Any] = Field(default_factory=lambda: {"hint": "community", "operator": None})
    state: str = "candidate"
    order: int = 1
    icon: str = "platform"
    label: str = ""


class Community(BaseModel):
    candidates: List[CommunityCandidate] = Field(default_factory=list)


# --------------------------------------------------------------------------
# SEO & Metadata
# --------------------------------------------------------------------------
class Robots(BaseModel):
    index: bool = True
    follow: bool = True


class Seo(BaseModel):
    enabled: bool = True
    title: Optional[str] = None
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    canonical_url: Optional[str] = None
    robots: Robots = Field(default_factory=Robots)
    lang: str = "en"
    author: Optional[str] = None
    publisher: Optional[str] = None


class Og(BaseModel):
    enabled: bool = True
    title: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    image_alt: str = ""
    url: Optional[str] = None
    type: str = "article"


class Twitter(BaseModel):
    enabled: bool = True
    card: str = "summary_large_image"
    site: str = ""
    creator: str = ""
    title: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None


class Social(BaseModel):
    og: Og = Field(default_factory=Og)
    twitter: Twitter = Field(default_factory=Twitter)


class SchemaAuthor(BaseModel):
    name: Optional[str] = None
    url: Optional[str] = None


class SchemaPublisher(BaseModel):
    name: Optional[str] = None
    logo: Optional[str] = None


class Schema(BaseModel):
    enabled: bool = True
    type: str = "blog_posting"
    headline: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    author: SchemaAuthor = Field(default_factory=SchemaAuthor)
    publisher: SchemaPublisher = Field(default_factory=SchemaPublisher)
    date_published: Optional[str] = None
    date_modified: Optional[str] = None
    main_entity: Optional[str] = None
    in_language: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    word_count: Optional[int] = None  # read-only computed


class DocMeta(BaseModel):
    title: Optional[str] = None
    authors: List[str] = Field(default_factory=list)
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    date: Optional[str] = None  # explicit — not auto (reproducible PDFs)
    rights: Optional[str] = None
    identifier: Optional[str] = None
    creator: str = "UAPE Studio"
    producer: Optional[str] = None  # read-only from Typst
    pdfa: bool = False


# --------------------------------------------------------------------------
# Preview / Publish / Audit
# --------------------------------------------------------------------------
class Preview(BaseModel):
    view_mode: str = "thumbnails"
    zoom: float = 1.0
    page: int = 1
    stale: bool = False  # GeometryChanged marker: page/typography changed since last preview


class PublishTarget(BaseModel):
    enabled: bool = False
    platform: str = "file"
    account: str = ""


class Publish(BaseModel):
    export_format: str = "pdf"
    targets: List[PublishTarget] = Field(default_factory=list)
    missed_run_policy: str = "catch-up-all"


class Audit(BaseModel):
    sequence: int = 0
    changes: List[Dict[str, Any]] = Field(default_factory=list)


class StudioState(BaseModel):
    """The one source of truth (MVP 01 §7)."""

    schema_version: str = "2.0.0"
    revision: int = 0  # optimistic-lock counter (backend coordination)
    template: Template = Field(default_factory=Template)
    page: Page = Field(default_factory=Page)
    typography: Typography = Field(default_factory=Typography)
    import_: ImportCfg = Field(default_factory=ImportCfg, alias="import")
    arrange: Arrange = Field(default_factory=Arrange)
    header: Header = Field(default_factory=Header)
    footer: Footer = Field(default_factory=Footer)
    marketing: Marketing = Field(default_factory=Marketing)
    community: Community = Field(default_factory=Community)
    seo: Seo = Field(default_factory=Seo)
    social: Social = Field(default_factory=Social)
    schema: Schema = Field(default_factory=Schema)
    doc_meta: DocMeta = Field(default_factory=DocMeta)
    preview: Preview = Field(default_factory=Preview)
    publish: Publish = Field(default_factory=Publish)
    audit: Audit = Field(default_factory=Audit)

    model_config = {"populate_by_name": True, "protected_namespaces": ()}

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json", by_alias=True), sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------
# Mutation path: apply_change / reset_section (the ONLY writers)
# --------------------------------------------------------------------------
def _split_path(path: str) -> List[str]:
    return path.split(".")


def get_path(state: StudioState, path: str) -> Any:
    node: Any = state.model_dump(mode="json", by_alias=True)
    for part in _split_path(path):
        if part.isdigit():
            node = node[int(part)]
        else:
            node = node[part]
    return node


def set_path(state: StudioState, path: str, value: Any) -> StudioState:
    """Return a NEW state with `path` set (immutable update)."""
    data = state.model_dump(mode="json", by_alias=True)
    node = data
    parts = _split_path(path)
    for part in parts[:-1]:
        node = node[int(part)] if part.isdigit() else node[part]
    leaf = parts[-1]
    if leaf.isdigit():
        node[int(leaf)] = value
    else:
        node[leaf] = value
    return StudioState.model_validate(data)


def apply_change(state: StudioState, *, tab: str, control: str, path: str,
                 value: Any, actor: str = "operator") -> StudioState:
    """The single write gate: every control change is audited with before/after
    in the sequence-ordered trail (INV-020).  No wall-clock."""
    before = get_path(state, path)
    if before == value:
        return state
    state = set_path(state, path, value)
    change = {
        "sequence": state.audit.sequence + 1,
        "tab": tab,
        "control": control,
        "path": path,
        "before": before,
        "after": value,
        "actor": actor,
    }
    state = set_path(state, "audit.sequence", state.audit.sequence + 1)
    state = set_path(state, "audit.changes", [*state.audit.changes, change])
    state = set_path(state, "revision", state.revision + 1)
    return state


def rotate_audit_changes(state: StudioState, max_entries: int = 500) -> tuple[StudioState, List[Dict[str, Any]]]:
    """Bound ``audit.changes`` to the newest ``max_entries`` entries without
    altering the monotonic ``audit.sequence`` counter or adding wall-clock data.
    Returns ``(rotated_state, evicted_entries)``."""
    if max_entries <= 0:
        raise ValueError(f"max_entries must be > 0, got {max_entries}")
    changes = list(state.audit.changes)
    if len(changes) <= max_entries:
        return state, []
    evicted = changes[:-max_entries]
    kept = changes[-max_entries:]
    return set_path(state, "audit.changes", kept), evicted


def reset_section(state: StudioState, *, tab: str, section: str, reason: str,
                  actor: str = "operator") -> StudioState:
    """Reset `section` (e.g. "page", "header") to its VISIBLE defaults and
    write one audited record carrying the reason (INV-021)."""
    defaults = StudioState().model_dump(mode="json", by_alias=True)
    data = state.model_dump(mode="json", by_alias=True)
    if section in ("page.typography", "typography"):
        data["typography"] = defaults["typography"]
    else:
        data[section] = defaults[section]
    record = {
        "sequence": data["audit"]["sequence"] + 1,
        "tab": tab,
        "control": f"reset.{section}",
        "path": section,
        "before": "section",
        "after": "defaults",
        "actor": actor,
        "reason": reason,
    }
    data["audit"]["sequence"] += 1
    data["audit"]["changes"].append(record)
    data["revision"] = data.get("revision", 0) + 1
    return StudioState.model_validate(data)
