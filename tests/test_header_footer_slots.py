"""Tests for optional Left/Middle/Right header & footer channel slots."""

from __future__ import annotations

from pathlib import Path
import sys

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from uape_layout.header_footer_slots import (
    MAX_SLOT_LABEL_CHARS,
    ChannelSlot,
    HeaderFooterBand,
    HeaderFooterSpec,
    parse_slot_arg,
)
from uape_layout.parsers.markdown_parser import parse_markdown_to_ir
from uape_layout.pipeline import render_blocks_to_pdf


def test_all_fields_optional_and_limits_enforced() -> None:
    empty = HeaderFooterSpec()
    assert empty.header.has_content() is False
    assert empty.footer.has_content() is False

    ok = ChannelSlot(preset="youtube", label="x" * MAX_SLOT_LABEL_CHARS, url="https://youtube.com/@kvr")
    assert ok.effective_label() == "x" * MAX_SLOT_LABEL_CHARS

    with pytest.raises(ValueError):
        ChannelSlot(preset="youtube", label="x" * (MAX_SLOT_LABEL_CHARS + 1))

    with pytest.raises(ValueError):
        ChannelSlot(preset="website", label="Site", url="javascript:alert(1)")

    parsed = parse_slot_arg("Telegram: @KVR|https://t.me/kvr")
    assert parsed.label == "Telegram: @KVR"
    assert parsed.url == "https://t.me/kvr"


def test_header_footer_clickable_links_on_a4_and_mobile(tmp_path: Path) -> None:
    hf = HeaderFooterSpec(
        header=HeaderFooterBand(
            left=ChannelSlot(preset="title"),
            middle=ChannelSlot(preset="website", label="kvrstudies.com", url="https://kvrstudies.com"),
            right=ChannelSlot(preset="page"),
        ),
        footer=HeaderFooterBand(
            left=ChannelSlot(preset="youtube", label="YT: @KVRStudies", url="https://youtube.com/@kvrstudies"),
            middle=ChannelSlot(preset="whatsapp", label="WhatsApp: Join", url="https://wa.me/919999999999"),
            right=ChannelSlot(preset="telegram", label="Telegram: KVR", url="https://t.me/kvrstudies"),
        ),
    )
    blocks = parse_markdown_to_ir("# Sample Chapter\n\nBody paragraph for header/footer test.", ade_typed=True)

    a4_pdf = tmp_path / "hf_a4.pdf"
    _, rep_a4 = render_blocks_to_pdf(
        blocks, a4_pdf, title="Study Guide", page_preset="a4",
        ade=True, typography_profile="auto", header_footer=hf,
    )
    assert rep_a4["passed"] is True
    with pymupdf.open(a4_pdf) as doc:
        links = [lnk.get("uri") for p in doc for lnk in p.get_links() if lnk.get("uri")]
        txt = "".join(p.get_text() for p in doc)
    assert "https://kvrstudies.com" in links
    assert "https://youtube.com/@kvrstudies" in links
    assert "https://wa.me/919999999999" in links
    assert "https://t.me/kvrstudies" in links
    assert "Page 1 of 1" in txt

    mob_pdf = tmp_path / "hf_mobile.pdf"
    _, rep_mob = render_blocks_to_pdf(
        blocks, mob_pdf, title="Study Guide", page_preset="mobile",
        ade=True, typography_profile="auto", header_footer=hf,
    )
    assert rep_mob["passed"] is True
    with pymupdf.open(mob_pdf) as doc:
        mob_links = [lnk.get("uri") for p in doc for lnk in p.get_links() if lnk.get("uri")]
    # On narrow mobile (< 320pt), Left + Right remain clickable and Middle collapses cleanly
    assert "https://youtube.com/@kvrstudies" in mob_links
    assert "https://t.me/kvrstudies" in mob_links
