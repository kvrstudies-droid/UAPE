"""Tests for OpenType + HarfBuzz font vertical metrics and pinned fonts/metrics.json."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from uape_layout.font_metrics import (
    aggregate_document_metrics,
    compute_font_vertical_metrics,
    load_vendored_metrics,
)

REPO = Path(__file__).resolve().parents[1]
FONTS_DIR = REPO / "fonts"


def test_vendored_metrics_json_matches_ttf_hashes() -> None:
    metrics = load_vendored_metrics()
    assert set(metrics) >= {"Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu"}
    tiro = metrics["Tiro Telugu"]
    assert tiro.hhea_span_em == 1.0
    assert tiro.glyph_span_em > tiro.hhea_span_em
    assert tiro.shaped_span_em > tiro.hhea_span_em
    assert tiro.use_typo is True


def test_aggregate_document_metrics_takes_max_across_fonts() -> None:
    agg = aggregate_document_metrics(["Noto Serif Telugu", "Tiro Telugu"])
    metrics = load_vendored_metrics()
    assert agg.glyph_span_em == max(
        metrics["Noto Serif Telugu"].glyph_span_em,
        metrics["Tiro Telugu"].glyph_span_em,
    )
    assert agg.hhea_span_em == max(
        metrics["Noto Serif Telugu"].hhea_span_em,
        metrics["Tiro Telugu"].hhea_span_em,
    )
    assert agg.shaped_span_em == max(
        metrics["Noto Serif Telugu"].shaped_span_em,
        metrics["Tiro Telugu"].shaped_span_em,
    )


def test_compute_font_vertical_metrics_matches_empirical_values() -> None:
    manifest = json.loads((FONTS_DIR / "manifest.json").read_text(encoding="utf-8"))
    by_file = {entry["file"]: entry for entry in manifest["fonts"]}

    sans = compute_font_vertical_metrics(FONTS_DIR / "NotoSansTelugu.ttf", "Noto Sans Telugu")
    assert sans.upm == 1000
    assert sans.hhea_span_em == 1.352
    assert sans.glyph_span_em == 1.336
    assert sans.shaped_span_em == 1.337
    assert sans.shaped_ymax_em == 0.869
    assert sans.shaped_ymin_em == -0.468
    assert sans.avg_advance_em == 0.635
    assert sans.akshara_advance_em == 0.9678
    assert sans.use_typo is True
    assert sans.harfbuzz_version
    assert sans.fonttools_version
    assert sans.source_hash == by_file["NotoSansTelugu.ttf"]["sha256"]

    serif = compute_font_vertical_metrics(FONTS_DIR / "NotoSerifTelugu.ttf", "Noto Serif Telugu")
    assert serif.hhea_span_em == 1.352
    assert serif.glyph_span_em == 1.312
    assert serif.shaped_span_em == 1.336
    assert serif.avg_advance_em == 0.6043
    assert serif.akshara_advance_em == 0.8918
    assert serif.source_hash == by_file["NotoSerifTelugu.ttf"]["sha256"]

    tiro_reg = compute_font_vertical_metrics(FONTS_DIR / "TiroTelugu-Regular.ttf", "Tiro Telugu")
    assert tiro_reg.hhea_span_em == 1.0
    assert tiro_reg.glyph_span_em == 1.572
    assert tiro_reg.shaped_span_em == 1.872
    assert tiro_reg.shaped_ymax_em == 1.189
    assert tiro_reg.shaped_ymin_em == -0.683
    assert tiro_reg.avg_advance_em == 0.7067
    assert tiro_reg.akshara_advance_em == 1.0366
    assert tiro_reg.source_hash == by_file["TiroTelugu-Regular.ttf"]["sha256"]


def test_metrics_json_is_pinned_and_deterministic() -> None:
    metrics_path = FONTS_DIR / "metrics.json"
    assert metrics_path.is_file(), "fonts/metrics.json must exist"
    raw_text = metrics_path.read_text(encoding="utf-8")
    payload = json.loads(raw_text)
    manifest = json.loads((FONTS_DIR / "manifest.json").read_text(encoding="utf-8"))

    assert "faces" in payload
    manifest_by_file = {entry["file"]: entry for entry in manifest["fonts"]}
    assert set(payload["faces"]) == set(manifest_by_file)

    for filename, entry in manifest_by_file.items():
        face = payload["faces"][filename]
        assert face["source_hash"] == entry["sha256"]

    for forbidden in ("generated_at", "timestamp", "created_at", "mtime"):
        assert forbidden not in raw_text


def test_load_vendored_metrics_runtime_fallback_on_stale_or_missing_json(tmp_path: Path) -> None:
    fonts_copy = tmp_path / "fonts"
    shutil.copytree(FONTS_DIR, fonts_copy)

    # Stale hash in metrics.json triggers runtime recomputation from manifest .ttf files.
    metrics_file = fonts_copy / "metrics.json"
    data = json.loads(metrics_file.read_text(encoding="utf-8"))
    data["faces"]["TiroTelugu-Regular.ttf"]["source_hash"] = "0" * 64
    metrics_file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    recomputed = load_vendored_metrics(fonts_dir=fonts_copy)
    assert recomputed["Tiro Telugu"].glyph_span_em == 1.572

    # Missing metrics.json also falls back cleanly to runtime computation.
    metrics_file.unlink()
    from_missing = load_vendored_metrics(fonts_dir=fonts_copy)
    assert from_missing["Noto Sans Telugu"].hhea_span_em == 1.352
    assert from_missing["Tiro Telugu"].shaped_span_em == 1.872


def test_load_vendored_metrics_rejects_tampered_ttf(tmp_path: Path) -> None:
    fonts_copy = tmp_path / "fonts"
    shutil.copytree(FONTS_DIR, fonts_copy)
    sans = fonts_copy / "NotoSansTelugu.ttf"
    buf = bytearray(sans.read_bytes())
    buf[100] ^= 0xFF
    sans.write_bytes(bytes(buf))

    with pytest.raises(ValueError, match="FA-PROV-001"):
        load_vendored_metrics(fonts_dir=fonts_copy)


def test_aggregate_document_metrics_handles_embedded_and_rejects_unknown() -> None:
    agg = aggregate_document_metrics(["Libertinus Serif", "Tiro Telugu"])
    assert agg.hhea_span_em == 1.0
    assert agg.glyph_span_em == 1.572

    with pytest.raises(ValueError):
        aggregate_document_metrics([])

    with pytest.raises(KeyError):
        aggregate_document_metrics(["Totally Unknown Font"])


def test_compute_font_vertical_metrics_latin_only_fallback() -> None:
    import matplotlib

    dejavu = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    metrics = compute_font_vertical_metrics(dejavu, "DejaVu Sans")
    assert metrics.upm > 0
    assert metrics.hhea_span_em > 0
    assert metrics.glyph_span_em > 0
    assert metrics.avg_advance_em > 0


def test_load_vendored_metrics_uses_cache_without_recomputing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import uape_layout.font_metrics as fm

    def _boom(*_args, **_kwargs):
        raise AssertionError("should not recompute when metrics.json is hash-verified")

    monkeypatch.setattr(fm, "compute_font_vertical_metrics", _boom)
    metrics = fm.load_vendored_metrics()
    assert metrics["Tiro Telugu"].glyph_span_em == 1.572

