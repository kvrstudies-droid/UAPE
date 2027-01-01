"""OpenType + HarfBuzz font vertical metrics reader and pinned ``fonts/metrics.json``.

Reads only font files registered in ``fonts/manifest.json`` (FA-1.0.0) and
verifies SHA-256 ``source_hash`` against the manifest before accepting cached
metrics from ``fonts/metrics.json``. Zero wall-clock fields or randomness.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from pydantic import BaseModel, ConfigDict

from uape_layout.font_assurance import (
    _resolve_fonts_dir,
    load_manifest,
    sha256_file,
)

TELUGU_RANGE_START = 0x0C00
TELUGU_RANGE_END = 0x0C7F
TELUGU_ADVANCE_CHARS: Tuple[str, ...] = ("అ", "క", "గ")
DEFAULT_TELUGU_PROOF_STRINGS: Tuple[str, ...] = (
    "ర్త్స్న్య",
    "క్ఖ",
    "జ్జ్వ",
    "క్కిం",
    "ప్ప",
    "తెలుగు",
    "ష్ట్ర",
    "క్ష",
)

_TELUGU_CONSONANTS: Tuple[str, ...] = tuple(
    [chr(cp) for cp in range(0x0C15, 0x0C3A) if cp != 0x0C29]
    + ["\u0c58", "\u0c59", "\u0c5a"]
)
_TELUGU_VOWEL_SIGNS: Tuple[str, ...] = tuple(
    [""]
    + [chr(cp) for cp in range(0x0C3E, 0x0C4D) if cp not in (0x0C45, 0x0C49)]
    + ["\u0c55", "\u0c56"]
)
_STACK_BASES: Tuple[str, ...] = ("క", "గ", "చ", "జ", "ట", "డ", "త", "ద", "న", "ప", "బ", "మ", "య", "ర", "ల", "వ", "శ", "ష", "స", "హ")
_STACK_SUBS: Tuple[str, ...] = ("క", "త", "న", "ప", "మ", "య", "ర", "ల", "వ", "స")


def build_exhaustive_telugu_inventory() -> Tuple[str, ...]:
    """Return exhaustive Telugu CV, CCV stacked ottu, and proof clusters."""
    clusters: List[str] = list(DEFAULT_TELUGU_PROOF_STRINGS)
    for c in _TELUGU_CONSONANTS:
        for v in _TELUGU_VOWEL_SIGNS:
            clusters.append(f"{c}{v}")
            clusters.append(f"{c}{v}\u0c02")
    for c1 in _STACK_BASES:
        for c2 in _STACK_SUBS:
            for v in ("", "\u0c3f", "\u0c40", "\u0c41", "\u0c42", "\u0c46", "\u0c47", "\u0c48", "\u0c4a", "\u0c4b", "\u0c4c"):
                clusters.append(f"{c1}\u0c4d{c2}{v}")
    return tuple(clusters)


class FontVerticalMetrics(BaseModel):
    """Vertical metrics and horizontal advance summary in em units."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    upm: int
    hhea_asc_em: float
    hhea_desc_em: float
    hhea_gap_em: float
    hhea_span_em: float
    typo_asc_em: float
    typo_desc_em: float
    typo_gap_em: float
    use_typo: bool
    win_asc_em: float
    win_desc_em: float
    glyph_ymax_em: float
    glyph_ymin_em: float
    glyph_span_em: float
    shaped_ymax_em: float = 0.0
    shaped_ymin_em: float = 0.0
    shaped_span_em: float
    avg_advance_em: float
    akshara_advance_em: float = 0.0
    harfbuzz_version: str = ""
    fonttools_version: str = ""
    source_hash: str


def _round_em(value: float) -> float:
    return round(float(value), 4)


def _measure_shaped_metrics_open(
    tt: object,
    font_path: Path,
    strings: Sequence[str],
) -> Optional[Tuple[float, float, float, float]]:
    """Return ``(shaped_ymax_em, shaped_ymin_em, shaped_span_em, akshara_adv_em)``."""
    from fontTools.pens.boundsPen import BoundsPen
    import uharfbuzz as hb

    upm = int(tt["head"].unitsPerEm)  # type: ignore[index]
    if upm <= 0:
        raise ValueError(f"{font_path}: invalid unitsPerEm {upm}")
    glyph_set = tt.getGlyphSet()  # type: ignore[attr-defined]

    blob = hb.Blob.from_file_path(str(font_path))
    face = hb.Face(blob)
    hb_font = hb.Font(face)

    s_ymax = float("-inf")
    s_ymin = float("inf")
    total_x_adv = 0
    shaped_count = 0
    found = False

    for text in strings:
        if not text:
            continue
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf)
        y_cursor = 0
        line_x_adv = 0
        has_non_notdef = False
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            line_x_adv += pos.x_advance
            if info.codepoint == 0:
                y_cursor += pos.y_advance
                continue
            has_non_notdef = True
            gname = tt.getGlyphName(info.codepoint)  # type: ignore[attr-defined]
            if gname in glyph_set:
                pen = BoundsPen(glyph_set)
                glyph_set[gname].draw(pen)
                if pen.bounds is not None:
                    found = True
                    y_off = y_cursor + pos.y_offset
                    s_ymax = max(s_ymax, pen.bounds[3] + y_off)
                    s_ymin = min(s_ymin, pen.bounds[1] + y_off)
            y_cursor += pos.y_advance
        if has_non_notdef:
            total_x_adv += line_x_adv
            shaped_count += 1

    if not found:
        return None
    akshara_adv = _round_em((total_x_adv / shaped_count) / upm) if shaped_count else 0.0
    return (
        _round_em(s_ymax / upm),
        _round_em(s_ymin / upm),
        _round_em((s_ymax - s_ymin) / upm),
        akshara_adv,
    )


def _measure_shaped_span_em_open(
    tt: object,
    font_path: Path,
    strings: Sequence[str],
) -> Optional[float]:
    """Compute max vertical span (in em) across HarfBuzz-shaped proof strings."""
    res = _measure_shaped_metrics_open(tt, font_path, strings)
    return res[2] if res is not None else None


def measure_shaped_span_em(
    font_path: Path,
    strings: Sequence[str] = DEFAULT_TELUGU_PROOF_STRINGS,
) -> Optional[float]:
    """Shape ``strings`` with HarfBuzz and return max vertical span in em."""
    from fontTools.ttLib import TTFont

    tt = TTFont(str(font_path), lazy=True)
    try:
        return _measure_shaped_span_em_open(tt, font_path, strings)
    finally:
        tt.close()


def compute_font_vertical_metrics(font_path: Path, family: str) -> FontVerticalMetrics:
    """Compute OpenType + HarfBuzz vertical metrics for a single ``.ttf`` face."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    path = Path(font_path)
    if not path.is_file():
        raise FileNotFoundError(f"Font file not found for {family!r}: {path}")

    source_hash = sha256_file(path)
    tt = TTFont(str(path), lazy=True)
    try:
        upm = int(tt["head"].unitsPerEm)
        if upm <= 0:
            raise ValueError(f"{path} ({family}): unitsPerEm must be positive, got {upm}")

        hhea = tt["hhea"]
        os2 = tt["OS/2"]

        hhea_asc_em = _round_em(int(hhea.ascent) / upm)
        hhea_desc_em = _round_em(int(hhea.descent) / upm)
        hhea_gap_em = _round_em(int(hhea.lineGap) / upm)
        hhea_span_em = _round_em((int(hhea.ascent) - int(hhea.descent)) / upm)

        typo_asc_em = _round_em(int(os2.sTypoAscender) / upm)
        typo_desc_em = _round_em(int(os2.sTypoDescender) / upm)
        typo_gap_em = _round_em(int(os2.sTypoLineGap) / upm)
        use_typo = bool(int(os2.fsSelection) & 0x0080)

        win_asc_em = _round_em(int(os2.usWinAscent) / upm)
        win_desc_em = _round_em(int(os2.usWinDescent) / upm)

        cmap = tt.getBestCmap() or {}
        glyph_set = tt.getGlyphSet()

        ymax = float("-inf")
        ymin = float("inf")
        for cp in range(TELUGU_RANGE_START, TELUGU_RANGE_END + 1):
            gname = cmap.get(cp)
            if gname and gname in glyph_set:
                pen = BoundsPen(glyph_set)
                glyph_set[gname].draw(pen)
                if pen.bounds is not None:
                    ymax = max(ymax, pen.bounds[3])
                    ymin = min(ymin, pen.bounds[1])

        if ymax == float("-inf"):
            for cp in range(0x0021, 0x007F):
                gname = cmap.get(cp)
                if gname and gname in glyph_set:
                    pen = BoundsPen(glyph_set)
                    glyph_set[gname].draw(pen)
                    if pen.bounds is not None:
                        ymax = max(ymax, pen.bounds[3])
                        ymin = min(ymin, pen.bounds[1])

        if ymax == float("-inf"):
            glyph_ymax_em = hhea_asc_em
            glyph_ymin_em = hhea_desc_em
            glyph_span_em = hhea_span_em
        else:
            glyph_ymax_em = _round_em(ymax / upm)
            glyph_ymin_em = _round_em(ymin / upm)
            glyph_span_em = _round_em((ymax - ymin) / upm)

        inventory = build_exhaustive_telugu_inventory()
        shaped_res = _measure_shaped_metrics_open(tt, path, inventory)
        if shaped_res is not None:
            shaped_ymax_em, shaped_ymin_em, shaped_span_em, _ = shaped_res
        else:
            shaped_ymax_em = glyph_ymax_em
            shaped_ymin_em = glyph_ymin_em
            shaped_span_em = glyph_span_em

        cv_clusters = [f"{c}{v}" for c in _TELUGU_CONSONANTS for v in _TELUGU_VOWEL_SIGNS]
        cv_res = _measure_shaped_metrics_open(tt, path, cv_clusters)
        akshara_advance_em = cv_res[3] if cv_res is not None else 0.0

        hmtx = tt["hmtx"]
        te_advances = [
            int(hmtx[cmap[ord(ch)]][0]) / upm
            for ch in TELUGU_ADVANCE_CHARS
            if ord(ch) in cmap and cmap[ord(ch)] in hmtx.metrics
        ]
        if te_advances:
            avg_advance_em = _round_em(sum(te_advances) / len(te_advances))
        elif ord("0") in cmap and cmap[ord("0")] in hmtx.metrics:
            avg_advance_em = _round_em(int(hmtx[cmap[ord("0")]][0]) / upm)
        else:
            avg_advance_em = 0.5
        if akshara_advance_em <= 0.0:
            akshara_advance_em = avg_advance_em
    finally:
        tt.close()

    import fontTools
    import uharfbuzz as hb

    return FontVerticalMetrics(
        upm=upm,
        hhea_asc_em=hhea_asc_em,
        hhea_desc_em=hhea_desc_em,
        hhea_gap_em=hhea_gap_em,
        hhea_span_em=hhea_span_em,
        typo_asc_em=typo_asc_em,
        typo_desc_em=typo_desc_em,
        typo_gap_em=typo_gap_em,
        use_typo=use_typo,
        win_asc_em=win_asc_em,
        win_desc_em=win_desc_em,
        glyph_ymax_em=glyph_ymax_em,
        glyph_ymin_em=glyph_ymin_em,
        glyph_span_em=glyph_span_em,
        shaped_ymax_em=shaped_ymax_em,
        shaped_ymin_em=shaped_ymin_em,
        shaped_span_em=shaped_span_em,
        avg_advance_em=avg_advance_em,
        akshara_advance_em=akshara_advance_em,
        harfbuzz_version=str(getattr(hb, "__version__", "")),
        fonttools_version=str(getattr(fontTools, "__version__", "")),
        source_hash=source_hash,
    )


def _merge_metrics(
    items: Sequence[FontVerticalMetrics],
    *,
    source_hash: Optional[str] = None,
) -> FontVerticalMetrics:
    if len(items) == 1 and source_hash is None:
        return items[0]
    if source_hash is None:
        joined = "|".join(sorted(m.source_hash for m in items))
        source_hash = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return FontVerticalMetrics(
        upm=max(m.upm for m in items),
        hhea_asc_em=max(m.hhea_asc_em for m in items),
        hhea_desc_em=min(m.hhea_desc_em for m in items),
        hhea_gap_em=max(m.hhea_gap_em for m in items),
        hhea_span_em=max(m.hhea_span_em for m in items),
        typo_asc_em=max(m.typo_asc_em for m in items),
        typo_desc_em=min(m.typo_desc_em for m in items),
        typo_gap_em=max(m.typo_gap_em for m in items),
        use_typo=all(m.use_typo for m in items),
        win_asc_em=max(m.win_asc_em for m in items),
        win_desc_em=max(m.win_desc_em for m in items),
        glyph_ymax_em=max(m.glyph_ymax_em for m in items),
        glyph_ymin_em=min(m.glyph_ymin_em for m in items),
        glyph_span_em=max(m.glyph_span_em for m in items),
        shaped_ymax_em=max(m.shaped_ymax_em for m in items),
        shaped_ymin_em=min(m.shaped_ymin_em for m in items),
        shaped_span_em=max(m.shaped_span_em for m in items),
        avg_advance_em=max(m.avg_advance_em for m in items),
        akshara_advance_em=max(m.akshara_advance_em for m in items),
        harfbuzz_version=next((m.harfbuzz_version for m in items if m.harfbuzz_version), ""),
        fonttools_version=next((m.fonttools_version for m in items if m.fonttools_version), ""),
        source_hash=source_hash,
    )


def _read_cached_faces(metrics_path: Path) -> Dict[str, dict]:
    if not metrics_path.is_file():
        return {}
    try:
        raw = json.loads(metrics_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    faces = raw.get("faces")
    return faces if isinstance(faces, dict) else {}


def load_vendored_metrics(
    fonts_dir: Optional[Path] = None,
) -> Dict[str, FontVerticalMetrics]:
    """Load hash-verified vendored font metrics from ``fonts/metrics.json``.

    Verifies every registered face's ``source_hash`` against ``fonts/manifest.json``
    (and disk ``.ttf`` SHA-256 when present) with runtime ``fontTools`` +
    ``uharfbuzz`` fallback if ``metrics.json`` is missing or stale.
    """
    resolved_dir = fonts_dir or _resolve_fonts_dir()
    manifest_path = resolved_dir / "manifest.json"
    manifest, issues = load_manifest(manifest_path)
    if manifest is None or issues:
        raise ValueError(f"Invalid font manifest at {manifest_path}: {issues}")

    cached_faces = _read_cached_faces(resolved_dir / "metrics.json")
    by_family: Dict[str, List[FontVerticalMetrics]] = {}

    for entry in manifest.fonts:
        ttf_path = resolved_dir / entry.file
        if ttf_path.is_file():
            disk_hash = sha256_file(ttf_path)
            if disk_hash != entry.sha256:
                raise ValueError(
                    f"FA-PROV-001: {entry.file} sha256 {disk_hash} != manifest {entry.sha256}"
                )

        face_metrics: Optional[FontVerticalMetrics] = None
        raw_cached = cached_faces.get(entry.file)
        if isinstance(raw_cached, dict):
            try:
                candidate = FontVerticalMetrics.model_validate(raw_cached)
                if candidate.source_hash == entry.sha256:
                    face_metrics = candidate
            except Exception:
                face_metrics = None

        if face_metrics is None:
            face_metrics = compute_font_vertical_metrics(ttf_path, entry.family)

        by_family.setdefault(entry.family, []).append(face_metrics)

    return {
        family: (
            faces[0]
            if len(faces) == 1
            else _merge_metrics(faces, source_hash=None)
        )
        for family, faces in by_family.items()
    }


def _embedded_latin_fallback_metrics(families: Sequence[str]) -> FontVerticalMetrics:
    key = "|".join(sorted(families))
    return FontVerticalMetrics(
        upm=1000,
        hhea_asc_em=0.85,
        hhea_desc_em=-0.25,
        hhea_gap_em=0.0,
        hhea_span_em=1.1,
        typo_asc_em=0.85,
        typo_desc_em=-0.25,
        typo_gap_em=0.0,
        use_typo=True,
        win_asc_em=0.85,
        win_desc_em=0.25,
        glyph_ymax_em=0.85,
        glyph_ymin_em=-0.25,
        glyph_span_em=1.1,
        shaped_span_em=1.1,
        avg_advance_em=0.5,
        source_hash=hashlib.sha256(key.encode("utf-8")).hexdigest(),
    )


def aggregate_document_metrics(
    families: Sequence[str],
    *,
    fonts_dir: Optional[Path] = None,
) -> FontVerticalMetrics:
    """Aggregate vertical metrics across active document font families (max envelope)."""
    if not families:
        raise ValueError("families must not be empty")

    resolved_dir = fonts_dir or _resolve_fonts_dir()
    manifest, issues = load_manifest(resolved_dir / "manifest.json")
    if manifest is None or issues:
        raise ValueError(f"Invalid font manifest: {issues}")

    known_embedded = {e.family for e in manifest.embedded_families} | {
        manifest.figure_latin.family
    }
    vendored = load_vendored_metrics(fonts_dir=resolved_dir)

    selected: List[FontVerticalMetrics] = []
    seen_families: set[str] = set()
    for fam in families:
        if fam in seen_families:
            continue
        seen_families.add(fam)
        if fam in vendored:
            selected.append(vendored[fam])
        elif fam not in known_embedded:
            raise KeyError(f"Unknown font family not registered in manifest: {fam!r}")

    if not selected:
        return _embedded_latin_fallback_metrics(families)

    return _merge_metrics(selected)


def generate_metrics_json(
    fonts_dir: Optional[Path] = None,
    output_path: Optional[Path] = None,
) -> Path:
    """Compute and write deterministic ``fonts/metrics.json`` from ``manifest.json``."""
    resolved_dir = fonts_dir or _resolve_fonts_dir()
    manifest, issues = load_manifest(resolved_dir / "manifest.json")
    if manifest is None or issues:
        raise ValueError(f"Invalid font manifest: {issues}")

    faces: Dict[str, dict] = {}
    for entry in manifest.fonts:
        ttf_path = resolved_dir / entry.file
        metrics = compute_font_vertical_metrics(ttf_path, entry.family)
        if metrics.source_hash != entry.sha256:
            raise ValueError(
                f"FA-PROV-001: {entry.file} sha256 {metrics.source_hash} != manifest {entry.sha256}"
            )
        faces[entry.file] = metrics.model_dump()

    payload = {
        "schema_version": "1.0.0",
        "contract": "FA-1.0.0",
        "faces": faces,
    }
    target = output_path or (resolved_dir / "metrics.json")
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


if __name__ == "__main__":
    out = generate_metrics_json()
    print(f"Wrote {out}")
