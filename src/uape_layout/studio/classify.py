"""Deterministic link classification (MVP 01 §5) — INV-023.

Classification uses ONLY extracted data (href, anchor text, rel, position,
source_id).  No network calls, no similarity merging, no fetch — ever.
Unclassified links default to ``informational``.  The operator can
reclassify; the override is recorded and wins.
"""
from __future__ import annotations

from typing import Optional
from urllib.parse import parse_qs, urlsplit

RULES_VERSION = "1.0.0"

MARKETING_DOMAINS = ("subscribe.", "newsletter.", "checkout.", "shop.", "affiliate.")
COMMUNITY_DOMAINS = ("discord.gg", "t.me", "wa.me", "chat.whatsapp.com", "youtube.com/@", "forum.", "events.")
INFORMATIONAL_DOMAINS = ("wikipedia.", ".gov", ".edu")

MARKETING_TEXT = ("subscribe", "buy", "offer", "discount", "sign up", "join the list")
COMMUNITY_TEXT = ("join", "community", "discord", "telegram", "whatsapp", "channel", "forum")
INFORMATIONAL_TEXT = ("source", "reference", "read more", "citation")

REL_MAP = {"sponsored": "marketing", "ugc": "community", "nofollow": "informational"}

# position classes supplied by the extraction context
POSITION_MARKETING = ("cta", "in-content-cta")
POSITION_COMMUNITY = ("footer-community", "sidebar-community")
POSITION_INFORMATIONAL = ("inline-citation", "inline")


def _score(hint: str, label: str, scores: dict) -> None:
    scores[label] = scores.get(label, 0) + 1


def classify_link(*, href: str, anchor_text: str = "", rel: str = "",
                  position: str = "inline", source_id: str = "",
                  operator_override: Optional[str] = None) -> dict:
    """Return {"hint": marketing|community|informational, "operator": override|None,
    "rules_version": RULES_VERSION, "signals": [...]}.

    Deterministic: identical inputs -> identical output (no clock, no net).
    Operator override always wins and is recorded in the result.
    """
    signals = []
    scores = {"marketing": 0, "community": 0, "informational": 0}

    href_l = (href or "").lower()
    anchor_l = (anchor_text or "").lower()
    rel_l = (rel or "").lower()
    parts = urlsplit(href or "")
    host = (parts.hostname or "").lower()
    host_path = f"{host}{parts.path}"
    query = parse_qs(parts.query)

    # Domain signals
    if any(d in href_l for d in MARKETING_DOMAINS) or "ref=" in href_l:
        scores["marketing"] += 2
        signals.append("domain:marketing")
    if any(d in host_path for d in COMMUNITY_DOMAINS):
        scores["community"] += 2
        signals.append("domain:community")
    if any(host.endswith(d) or d in href_l for d in INFORMATIONAL_DOMAINS):
        scores["informational"] += 2
        signals.append("domain:informational")

    # Anchor text signals
    if any(t in anchor_l for t in MARKETING_TEXT):
        scores["marketing"] += 1
        signals.append("anchor:marketing")
    if any(t in anchor_l for t in COMMUNITY_TEXT):
        scores["community"] += 1
        signals.append("anchor:community")
    if any(t in anchor_l for t in INFORMATIONAL_TEXT):
        scores["informational"] += 1
        signals.append("anchor:informational")

    # Rel flags
    for rel_token, hint in REL_MAP.items():
        if rel_token in rel_l:
            scores[hint] += 1
            signals.append(f"rel:{rel_token}")

    # Position
    if position in POSITION_MARKETING:
        scores["marketing"] += 1
        signals.append(f"position:{position}")
    elif position in POSITION_COMMUNITY:
        scores["community"] += 1
        signals.append(f"position:{position}")
    else:
        scores["informational"] += 1
        signals.append(f"position:{position}")

    # URL params
    if any(k.startswith("utm_") for k in query) or "ref" in query or any(
        "aff" in k or "affiliate" in k for k in query
    ):
        scores["marketing"] += 1
        signals.append("params:marketing")
    if "invite" in query:
        scores["community"] += 1
        signals.append("params:invite")

    # Deterministic winner: highest score; tie-break by fixed order
    order = ("marketing", "community", "informational")
    best = max(order, key=lambda h: (scores[h], -order.index(h)))
    hint = best if scores[best] > 0 else "informational"
    if scores[best] == 0:
        signals.append("default:informational")

    if operator_override:
        if operator_override not in ("marketing", "community", "informational"):
            raise ValueError(f"invalid override {operator_override!r}")
        signals.append(f"operator-override:{operator_override}")
        return {"hint": operator_override, "operator": operator_override,
                "rules_version": RULES_VERSION, "signals": signals}
    return {"hint": hint, "operator": None, "rules_version": RULES_VERSION, "signals": signals}
