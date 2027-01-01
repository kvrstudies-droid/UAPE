"""Header & Footer Left/Middle/Right channel-branding schema for UAPE.

All fields are optional. Empty bands/slots render nothing (and when no
HeaderFooterSpec is supplied, master.typ uses its frozen default layout).
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

MAX_SLOT_LABEL_CHARS = 28
MAX_SLOT_URL_CHARS = 256

ChannelPreset = Literal[
    "none",
    "youtube",
    "whatsapp",
    "telegram",
    "website",
    "title",
    "page",
    "custom",
]

PRESET_DEFAULT_LABELS: dict[str, str] = {
    "none": "",
    "youtube": "YouTube",
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
    "website": "Website",
    "title": "{{title}}",
    "page": "Page {{page}} of {{total_pages}}",
    "custom": "",
}

_SAFE_URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)


class ChannelSlot(BaseModel):
    model_config = {"frozen": True}

    preset: ChannelPreset = "none"
    label: Optional[str] = Field(default=None, max_length=MAX_SLOT_LABEL_CHARS)
    url: Optional[str] = Field(default=None, max_length=MAX_SLOT_URL_CHARS)

    @field_validator("label", mode="before")
    @classmethod
    def _clean_label(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip()
        if not s:
            return None
        if len(s) > MAX_SLOT_LABEL_CHARS:
            raise ValueError(
                f"Header/footer slot label exceeds {MAX_SLOT_LABEL_CHARS} chars ({len(s)})"
            )
        return s

    @field_validator("url", mode="before")
    @classmethod
    def _clean_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        s = str(v).strip()
        if not s:
            return None
        if not _SAFE_URL_RE.match(s):
            raise ValueError(f"Header/footer URL must start with http:// or https:// (got {s!r})")
        return s

    def effective_label(self) -> str:
        if self.label:
            return self.label
        return PRESET_DEFAULT_LABELS.get(self.preset, "")


class HeaderFooterBand(BaseModel):
    model_config = {"frozen": True}

    enabled: bool = True
    left: ChannelSlot = Field(default_factory=ChannelSlot)
    middle: ChannelSlot = Field(default_factory=ChannelSlot)
    right: ChannelSlot = Field(default_factory=ChannelSlot)

    def has_content(self) -> bool:
        return self.enabled and any(
            bool(slot.effective_label()) for slot in (self.left, self.middle, self.right)
        )


class HeaderFooterSpec(BaseModel):
    model_config = {"frozen": True}

    header: HeaderFooterBand = Field(default_factory=HeaderFooterBand)
    footer: HeaderFooterBand = Field(default_factory=HeaderFooterBand)

    def to_typst_dict(self) -> dict:
        def _slot_dict(s: ChannelSlot) -> dict:
            return {
                "preset": s.preset,
                "label": s.effective_label(),
                "url": s.url,
            }

        def _band_dict(b: HeaderFooterBand) -> dict:
            return {
                "enabled": b.enabled,
                "has_content": b.has_content(),
                "left": _slot_dict(b.left),
                "middle": _slot_dict(b.middle),
                "right": _slot_dict(b.right),
            }

        return {
            "header": _band_dict(self.header),
            "footer": _band_dict(self.footer),
        }


def parse_slot_arg(raw: Optional[str], *, default_preset: ChannelPreset = "custom") -> ChannelSlot:
    """Parse CLI 'Label|https://...' or plain 'Label' into a ChannelSlot."""
    if raw is None or not raw.strip():
        return ChannelSlot()
    s = raw.strip()
    if "|" in s:
        lbl, url = s.split("|", 1)
        return ChannelSlot(preset=default_preset, label=lbl.strip() or None, url=url.strip() or None)
    return ChannelSlot(preset=default_preset, label=s)
