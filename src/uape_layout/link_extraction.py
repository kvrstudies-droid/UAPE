"""Link extraction + provenance (PR-B) — parse-time sanitization, NO FETCH.

Security rules (mission rules 4 + 5):
- Extraction is parse-time sanitization only: scheme allowlist
  (http, https, mailto, tel).  Anything else is REJECTED and recorded as a
  ``removal`` resolution record (INV-006 — no silent deletion).
- Extraction NEVER fetches: no socket, no urllib.request, no HTTP client of
  any kind is imported or called (INV-008 — machine-checked by AST scan +
  socket-blocked test).  Shortlink resolution is explicitly forbidden.
- Every extracted link is a CANDIDATE (status ``candidate``); operator
  acceptance is required before any link reaches a published surface
  (INV-007).  Nothing is auto-accepted.

Duplicate-link resolution reuses PR-A's ResolutionRecord model: identical
normalized URLs and lexical near-duplicates (difflib — pure Python, no new
dependency) produce ``duplicate`` records (status ``candidate``), never an
auto-merge.

The link attribution surface (deliverable 6) is DEFINED here: it lists
operator-ACCEPTED links only and may render empty (and does, until the
operator layer lands in Phase 5).
"""
from __future__ import annotations

import difflib
import re
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, Field

from .import_integrity import ResolutionRecord, _record_id, content_hash
from .schema import DocumentManifest, TextSpan

ALLOWED_SCHEMES = ("http", "https", "mailto", "tel")
NEAR_DUPLICATE_RATIO = 0.92

# INV-008 machine check: these modules must NEVER appear in this package's
# extraction path (AST scan target list).
FORBIDDEN_NETWORK_MODULES = ("socket", "urllib.request", "http.client", "requests", "aiohttp", "urllib3")


class LinkProvenance(BaseModel):
    model_config = {"frozen": True}

    source_id: str
    block_id: str
    span_index: int
    anchor_text: str


class LinkCandidate(BaseModel):
    model_config = {"frozen": True}

    candidate_id: str
    url: str  # verbatim, as authored
    normalized_url: str
    scheme: str
    status: str = "candidate"  # INV-007: extraction never sets accepted
    provenance: LinkProvenance


class LinkExtractionState(BaseModel):
    source_id: str
    candidates: List[LinkCandidate] = Field(default_factory=list)
    records: List[ResolutionRecord] = Field(default_factory=list)

    def canonical_json(self) -> str:
        import json

        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def normalize_url(url: str) -> str:
    """Lexical normalization ONLY — never resolves redirects (no fetch).
    Lowercases scheme + host, removes default ports, collapses duplicate
    slashes in the path, strips a trailing slash (except root)."""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    netloc = host
    if parts.port and not ((scheme == "http" and parts.port == 80) or (scheme == "https" and parts.port == 443)):
        netloc = f"{host}:{parts.port}"
    path = re.sub(r"/{2,}", "/", parts.path)
    if path.endswith("/") and len(path) > 1:
        path = path.rstrip("/")
    return urlunsplit((scheme, netloc, path, parts.query, parts.fragment))


def scheme_of(url: str) -> str:
    return urlsplit(url.strip()).scheme.lower()


def _block_inline_spans(block: object) -> List[object]:
    spans = list(getattr(block, "spans", None) or [])
    if getattr(block, "type", None) == "promotion":
        for item in getattr(block, "links", None) or []:
            spans.extend(item)
    return spans


def extract_links_from_manifest(manifest: DocumentManifest, source_id: str) -> LinkExtractionState:
    """Parse/import-time link harvest.  Pure string work — INV-008: no fetch."""
    state = LinkExtractionState(source_id=source_id)
    first_seen: Dict[str, str] = {}  # normalized url -> candidate_id of first occurrence
    candidates: List[LinkCandidate] = []

    for block in manifest.blocks:
        spans: Sequence[object] = _block_inline_spans(block)
        for span_index, span in enumerate(spans):
            if not isinstance(span, TextSpan) or not span.link:
                continue
            url = span.link.strip()
            scheme = scheme_of(url)
            if scheme not in ALLOWED_SCHEMES:
                # INV-006: a dropped link is a recorded removal, never silent.
                state.records.append(
                    ResolutionRecord(
                        record_id=_record_id("removal", source_id, content_hash("url", url), "rejected", 0),
                        kind="removal",
                        source_id=source_id,
                        source_name=url,
                        canonical_id="rejected",
                        status="candidate",
                        detail=f"scheme {scheme!r} not in allowlist {ALLOWED_SCHEMES}; link rejected at extraction",
                    )
                )
                continue
            normalized = normalize_url(url)
            candidate_id = f"link_{content_hash('link', normalized)[:16]}"
            provenance = LinkProvenance(
                source_id=source_id,
                block_id=block.id,
                span_index=span_index,
                anchor_text=span.text,
            )
            candidates.append(
                LinkCandidate(
                    candidate_id=candidate_id,
                    url=url,
                    normalized_url=normalized,
                    scheme=scheme,
                    status="candidate",
                    provenance=provenance,
                )
            )
            if normalized in first_seen:
                state.records.append(
                    ResolutionRecord(
                        record_id=_record_id("duplicate", source_id, normalized, candidate_id, 0),
                        kind="duplicate",
                        source_id=source_id,
                        source_name=normalized,
                        canonical_id=candidate_id,
                        status="candidate",
                        detail=f"identical link as {first_seen[normalized]!r}; NOT auto-merged",
                        content_hash=content_hash("link", normalized),
                    )
                )
            else:
                first_seen[normalized] = candidate_id

    # lexical near-duplicates (difflib; pure Python — no new dependency)
    seen_keys = list(first_seen.keys())
    for i, key_a in enumerate(seen_keys):
        for key_b in seen_keys[i + 1:]:
            ratio = difflib.SequenceMatcher(None, key_a, key_b).ratio()
            if ratio >= NEAR_DUPLICATE_RATIO:
                state.records.append(
                    ResolutionRecord(
                        record_id=_record_id("duplicate", source_id, key_a + "\0" + key_b, "near", 0),
                        kind="duplicate",
                        source_id=source_id,
                        source_name=key_b,
                        canonical_id=first_seen[key_b],
                        status="candidate",
                        detail=f"near-duplicate of {first_seen[key_a]!r} (difflib ratio={ratio:.3f}); NOT auto-merged",
                    )
                )

    state.candidates = candidates
    return state


def published_links(state: LinkExtractionState, accepted_ids: Sequence[str]) -> List[LinkCandidate]:
    """INV-007 consumer-side: only operator-accepted links reach a published
    surface.  Extraction candidates can never appear here by themselves."""
    accepted = set(accepted_ids)
    return [c for c in state.candidates if c.status == "accepted" and c.candidate_id in accepted]


def attribution_surface(state: LinkExtractionState, accepted_ids: Sequence[str]) -> List[dict]:
    """The link attribution surface (deliverable 6): one row per accepted link
    with its provenance.  Empty initially — until the operator layer records
    acceptances (Phase 5), nothing is published."""
    rows = []
    for c in published_links(state, accepted_ids):
        rows.append(
            {
                "url": c.url,
                "anchor_text": c.provenance.anchor_text,
                "source_id": c.provenance.source_id,
                "block_id": c.provenance.block_id,
            }
        )
    return rows
