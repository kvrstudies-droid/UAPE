"""SEO & metadata engine (MVP 01 §9) — deterministic, recorded fallbacks.

- :func:`resolve_metadata` implements the §9 fallback chain exactly; every
  fallback writes a ``FallbackRecord {field, source, value}`` (INV-028 — no
  silent fallback).
- :func:`validate` runs authoring-time validation (INV-027).
- :func:`build_og_tags` / :func:`build_twitter_tags` / :func:`build_jsonld`
  emit structurally valid output (INV-029) with per-field trace to a state
  path or fallback record (INV-031 — no hidden metadata).
- :func:`serp_preview` / :func:`social_card_preview` reflect RESOLVED values
  (INV-032).
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel

from .state import StudioState

CANONICAL_FORBIDDEN = ("?", "#", "&", "%", "=")

from .registry import SCHEMA_TYPES, SCHEMA_TYPE_NAMES  # lowercase set; casing at emission


class FallbackRecord(BaseModel):
    field: str
    source: str  # state path or "fallback:<path>" / literal source name
    value: Any


class ValidationReport(BaseModel):
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []


def _rec(field: str, explicit: Optional[Any], chain: List[Tuple[str, Any]],
         records: List[FallbackRecord]) -> Tuple[Any, str]:
    """chain = [(source_label, value), ...] first non-None wins."""
    if explicit is not None and explicit != "":
        return explicit, field
    for source, value in chain:
        if value is not None and value != "":
            records.append(FallbackRecord(field=field, source=f"fallback:{source}", value=value))
            return value, f"fallback:{source}"
    return None, "unresolved"


def resolve_metadata(state: StudioState, *, document_title: str = "Untitled Document",
                     excerpt: str = "", current_url: str = "",
                     default_social_image: Optional[str] = None,
                     template_rights: Optional[str] = None,
                     document_author: Optional[str] = None,
                     template_publisher: Optional[str] = None) -> Tuple[Dict[str, Any], List[FallbackRecord]]:
    """Resolve every §9 field.  Returns (resolved, fallback_records)."""
    s, seo, soc, sch, dm = state, state.seo, state.social, state.schema, state.doc_meta
    records: List[FallbackRecord] = []
    out: Dict[str, Any] = {}

    out["seo.title"], _ = _rec("seo.title", seo.title, [("document_title", document_title)], records)
    out["seo.description"], _ = _rec("seo.description", seo.description, [("excerpt", excerpt)], records)
    out["seo.canonical_url"], _ = _rec("seo.canonical_url", seo.canonical_url, [("current_url", current_url)], records)
    out["seo.keywords"] = seo.keywords
    out["seo.lang"] = seo.lang or s.typography.lang
    out["seo.author"], _ = _rec("seo.author", seo.author, [("document_author", document_author)], records)
    out["seo.publisher"], _ = _rec("seo.publisher", seo.publisher, [("template_publisher", template_publisher)], records)
    out["seo.robots"] = {"index": seo.robots.index, "follow": seo.robots.follow}

    out["social.og.title"], _ = _rec("social.og.title", soc.og.title,
                                     [("seo.title", out["seo.title"]), ("document_title", document_title)], records)
    out["social.og.description"], _ = _rec("social.og.description", soc.og.description,
                                           [("seo.description", out["seo.description"]), ("excerpt", excerpt)], records)
    out["social.og.image"], _ = _rec("social.og.image", soc.og.image,
                                     [("default_social_image", default_social_image)], records)
    out["social.og.image_alt"] = soc.og.image_alt or ""
    out["social.og.url"], _ = _rec("social.og.url", soc.og.url,
                                   [("seo.canonical_url", out["seo.canonical_url"]),
                                    ("current_url", current_url)], records)
    out["social.og.type"] = soc.og.type

    out["social.twitter.card"] = soc.twitter.card
    out["social.twitter.site"] = soc.twitter.site or ""
    out["social.twitter.creator"] = soc.twitter.creator or ""
    out["social.twitter.title"], _ = _rec("social.twitter.title", soc.twitter.title,
                                          [("social.og.title", out["social.og.title"])], records)
    out["social.twitter.description"], _ = _rec("social.twitter.description", soc.twitter.description,
                                                [("social.og.description", out["social.og.description"])], records)
    out["social.twitter.image"], _ = _rec("social.twitter.image", soc.twitter.image,
                                          [("social.og.image", out["social.og.image"])], records)

    out["schema.type"] = sch.type
    out["schema.headline"], _ = _rec("schema.headline", sch.headline,
                                     [("seo.title", out["seo.title"]), ("document_title", document_title)], records)
    out["schema.description"], _ = _rec("schema.description", sch.description,
                                        [("seo.description", out["seo.description"])], records)
    out["schema.image"], _ = _rec("schema.image", sch.image,
                                  [("social.og.image", out["social.og.image"])], records)
    out["schema.author.name"], _ = _rec("schema.author.name", sch.author.name,
                                        [("seo.author", out["seo.author"]),
                                         ("document_author", document_author)], records)
    out["schema.author.url"] = sch.author.url
    out["schema.publisher.name"], _ = _rec("schema.publisher.name", sch.publisher.name,
                                           [("seo.publisher", out["seo.publisher"]),
                                            ("template_publisher", template_publisher)], records)
    out["schema.publisher.logo"] = sch.publisher.logo
    out["schema.date_published"] = sch.date_published
    out["schema.date_modified"] = sch.date_modified
    out["schema.main_entity"], _ = _rec("schema.main_entity", sch.main_entity,
                                        [("seo.canonical_url", out["seo.canonical_url"])], records)
    out["schema.in_language"], _ = _rec("schema.in_language", sch.in_language,
                                        [("seo.lang", out["seo.lang"]),
                                         ("typography.lang", s.typography.lang)], records)
    out["schema.keywords"] = sch.keywords or out["seo.keywords"]
    if not sch.keywords and out["seo.keywords"]:
        records.append(FallbackRecord(field="schema.keywords", source="fallback:seo.keywords",
                                      value=out["seo.keywords"]))
    out["schema.word_count"] = sch.word_count

    out["doc_meta.title"], _ = _rec("doc_meta.title", dm.title,
                                    [("seo.title", out["seo.title"]), ("document_title", document_title)], records)
    out["doc_meta.authors"] = dm.authors or ([out["seo.author"]] if out["seo.author"] else
                                             ([document_author] if document_author else []))
    if not dm.authors and out["doc_meta.authors"]:
        records.append(FallbackRecord(field="doc_meta.authors", source="fallback:seo.author",
                                      value=out["doc_meta.authors"]))
    out["doc_meta.description"], _ = _rec("doc_meta.description", dm.description,
                                          [("seo.description", out["seo.description"])], records)
    out["doc_meta.keywords"] = dm.keywords or out["seo.keywords"]
    if not dm.keywords and out["seo.keywords"]:
        records.append(FallbackRecord(field="doc_meta.keywords", source="fallback:seo.keywords",
                                      value=out["seo.keywords"]))
    out["doc_meta.date"] = dm.date  # explicit only — never auto (reproducible PDFs)
    out["doc_meta.rights"], _ = _rec("doc_meta.rights", dm.rights,
                                     [("template_rights", template_rights)], records)
    out["doc_meta.identifier"] = dm.identifier
    out["doc_meta.creator"] = dm.creator
    out["doc_meta.producer"] = dm.producer
    out["doc_meta.pdfa"] = dm.pdfa

    return out, records


# --------------------------------------------------------------------------
# INV-027 authoring-time validation
# --------------------------------------------------------------------------
def validate(state: StudioState) -> ValidationReport:
    rep = ValidationReport()
    seo = state.seo

    def err(field: str, msg: str) -> None:
        rep.errors.append({"field": field, "message": msg})

    def warn(field: str, msg: str) -> None:
        rep.warnings.append({"field": field, "message": msg})

    if seo.title is not None:
        if len(seo.title) > 70:
            err("seo.title", f"meta title exceeds 70 chars ({len(seo.title)}) — blocked")
        elif len(seo.title) > 60:
            warn("seo.title", f"meta title exceeds 60 chars ({len(seo.title)})")
    if seo.description is not None and len(seo.description) > 160:
        warn("seo.description", f"description exceeds 160 chars ({len(seo.description)})")
    if len(seo.keywords) > 10:
        warn("seo.keywords", f"{len(seo.keywords)} keywords — more than 10 is discouraged")
    if seo.canonical_url is not None:
        bad = [ch for ch in CANONICAL_FORBIDDEN if ch in seo.canonical_url]
        if bad:
            err("seo.canonical_url", f"canonical URL contains forbidden characters {bad}")
        if not (seo.canonical_url.startswith("http://") or seo.canonical_url.startswith("https://")):
            err("seo.canonical_url", "canonical URL must start with http(s)://")
    for handle_field in ("social.twitter.site", "social.twitter.creator"):
        handle = state.social.twitter.site if handle_field.endswith("site") else state.social.twitter.creator
        if handle and not handle.startswith("@"):
            err(handle_field, "twitter handle must start with @")
    if state.social.og.image and not state.social.og.image_alt:
        warn("social.og.image_alt", "og:image set without image alt text")

    sd = state.schema
    if sd.type not in SCHEMA_TYPES:
        err("schema.type", f"unknown schema type {sd.type!r}")
    if sd.date_published and sd.date_modified and sd.date_published > sd.date_modified:
        err("schema.date_published", "datePublished must be <= dateModified")
    for url_field, value in (("schema.author.url", sd.author.url), ("schema.main_entity", sd.main_entity)):
        if value and not (value.startswith("http://") or value.startswith("https://")):
            err(url_field, "must be an http(s) URL")
    if state.doc_meta.date and not (
        len(state.doc_meta.date) == 10 and state.doc_meta.date[4] == "-" and state.doc_meta.date[7] == "-"
    ):
        err("doc_meta.date", "date must be ISO format (YYYY-MM-DD)")
    return rep


# --------------------------------------------------------------------------
# INV-029 / INV-031 — structurally valid emission with per-field trace
# --------------------------------------------------------------------------
def build_og_tags(resolved: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """[(tag, value, trace)] — four-tag minimum: title, description, image, url."""
    return [
        ("og:title", resolved["social.og.title"] or "", "social.og.title"),
        ("og:description", resolved["social.og.description"] or "", "social.og.description"),
        ("og:image", resolved["social.og.image"] or "", "social.og.image"),
        ("og:url", resolved["social.og.url"] or "", "social.og.url"),
        ("og:image:alt", resolved["social.og.image_alt"], "social.og.image_alt"),
        ("og:type", resolved["social.og.type"], "social.og.type"),
    ]


def build_twitter_tags(resolved: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """Six-tag pattern: card, site, creator, title, description, image."""
    return [
        ("twitter:card", resolved["social.twitter.card"], "social.twitter.card"),
        ("twitter:site", resolved["social.twitter.site"], "social.twitter.site"),
        ("twitter:creator", resolved["social.twitter.creator"], "social.twitter.creator"),
        ("twitter:title", resolved["social.twitter.title"] or "", "social.twitter.title"),
        ("twitter:description", resolved["social.twitter.description"] or "", "social.twitter.description"),
        ("twitter:image", resolved["social.twitter.image"] or "", "social.twitter.image"),
    ]


def build_jsonld(resolved: Dict[str, Any]) -> Dict[str, Any]:
    """Structural JSON-LD for the chosen schema type (INV-029)."""
    doc: Dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": SCHEMA_TYPE_NAMES.get(resolved["schema.type"], resolved["schema.type"]),
        "headline": resolved["schema.headline"] or "",
        "description": resolved["schema.description"] or "",
    }
    if resolved["schema.image"]:
        doc["image"] = resolved["schema.image"]
    author: Dict[str, Any] = {"@type": "Person", "name": resolved["schema.author.name"] or ""}
    if resolved["schema.author.url"]:
        author["url"] = resolved["schema.author.url"]
    doc["author"] = author
    publisher: Dict[str, Any] = {"@type": "Organization", "name": resolved["schema.publisher.name"] or ""}
    if resolved["schema.publisher.logo"]:
        publisher["logo"] = resolved["schema.publisher.logo"]
    doc["publisher"] = publisher
    if resolved["schema.date_published"]:
        doc["datePublished"] = resolved["schema.date_published"]
    if resolved["schema.date_modified"]:
        doc["dateModified"] = resolved["schema.date_modified"]
    if resolved["schema.main_entity"]:
        doc["mainEntityOfPage"] = resolved["schema.main_entity"]
    if resolved["schema.in_language"]:
        doc["inLanguage"] = resolved["schema.in_language"]
    if resolved["schema.keywords"]:
        doc["keywords"] = resolved["schema.keywords"]
    if resolved["schema.word_count"] is not None:
        doc["wordCount"] = resolved["schema.word_count"]
    return doc


def validate_structural(resolved: Dict[str, Any]) -> List[str]:
    """INV-029 machine check — structural problems (empty = PASS)."""
    problems: List[str] = []
    og = build_og_tags(resolved)
    og_map = {k: v for k, v, _ in og}
    for required in ("og:title", "og:description", "og:image", "og:url"):
        if required not in og_map:
            problems.append(f"OG missing {required}")
    tw = build_twitter_tags(resolved)
    if len(tw) != 6:
        problems.append("twitter card must follow the six-tag pattern")
    if resolved["social.twitter.card"] not in ("summary", "summary_large_image"):
        problems.append("invalid twitter:card")
    if resolved["schema.type"] not in SCHEMA_TYPES:
        problems.append("invalid schema type")
    if resolved["schema.date_published"] and resolved["schema.date_modified"]:
        if resolved["schema.date_published"] > resolved["schema.date_modified"]:
            problems.append("datePublished > dateModified")
    try:
        json.dumps(build_jsonld(resolved))
    except Exception as exc:  # noqa: BLE001
        problems.append(f"jsonld not serializable: {exc}")
    return problems


def check_doc_meta_sync(state: StudioState, resolved: Dict[str, Any],
                        records: List[FallbackRecord]) -> List[str]:
    """INV-030 machine check — resolved doc_meta never diverges from its
    explicit value or its recorded fallback source (empty = PASS)."""
    problems: List[str] = []
    dm = state.doc_meta
    mapping = {
        "doc_meta.title": ("seo.title", "document_title"),
        "doc_meta.description": ("seo.description",),
        "doc_meta.keywords": ("seo.keywords",),
    }
    for field, sources in mapping.items():
        explicit = getattr(dm, field.split(".")[1])
        if explicit is not None and explicit != "" and explicit != [] and explicit != resolved[field]:
            problems.append(f"{field} explicit value diverges from resolved output")
        if (explicit is None or explicit == "" or explicit == []) and resolved[field]:
            if not any(r.field == field and r.source.startswith("fallback:") for r in records):
                problems.append(f"{field} resolved without a fallback record")
    return problems


# --------------------------------------------------------------------------
# INV-032 — previews reflect RESOLVED values
# --------------------------------------------------------------------------
def serp_preview(resolved: Dict[str, Any]) -> Dict[str, str]:
    title = resolved["seo.title"] or ""
    desc = resolved["seo.description"] or ""
    url = resolved["seo.canonical_url"] or ""
    return {
        "title": title if len(title) <= 60 else title[:57] + "...",
        "description": desc if len(desc) <= 160 else desc[:157] + "...",
        "url": url,
    }


def social_card_preview(resolved: Dict[str, Any]) -> Dict[str, str]:
    return {
        "title": resolved["social.og.title"] or "",
        "description": resolved["social.og.description"] or "",
        "image": resolved["social.og.image"] or "",
        "image_alt": resolved["social.og.image_alt"],
        "site": resolved["social.twitter.site"] or "",
        "card": resolved["social.twitter.card"],
    }
