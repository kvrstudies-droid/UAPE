"""Font Assurance (FA-1.0.0) machine gate.

Implements ``contracts/font-assurance-1.0.0.md``: manifest validation,
provenance (sha256 + git-blob), glyph coverage, HarfBuzz shaping controls,
metric rules, layout clipping probe, and PDF-standard probes. Exit codes:
0 = pass, 1 = one or more ``FA-*`` failures, 2 = usage/internal error.

The gate is offline by construction (R-FA-9.3): no network module is
imported here, and font files are read only from ``fonts/`` per the manifest
(R-FA-11.2).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator

REPO = Path(__file__).resolve().parents[2]


def _resolve_fonts_dir() -> Path:
    """Frozen bundle ``fonts/``, checkout ``fonts/``, then wheel-installed data directory."""
    import sysconfig
    from uape_layout.resources import is_frozen, resolve_data_path

    if is_frozen():
        return resolve_data_path("fonts")
    checkout = REPO / "fonts"
    if checkout.is_dir():
        return checkout
    installed = Path(sysconfig.get_path("data")) / "share" / "uape_layout" / "fonts"
    if installed.is_dir():
        return installed
    return resolve_data_path("fonts")


FONTS_DIR = _resolve_fonts_dir()
MANIFEST_PATH = FONTS_DIR / "manifest.json"
MAX_FONT_BYTES = 4 * 1024 * 1024  # R-FA-11.1

ROLES = {
    "body-te", "display-te", "classical-te", "body-latin", "body-latin-alt",
    "math", "mono", "figure-latin",
}

# Style/variable suffixes Typst trims when unifying families (R-FA-3.1).
_SUFFIX_RE = re.compile(
    r"[\s-]+(variable|var|vf|bold|italic|oblique|light|medium|semibold|"
    r"regular|condensed|expanded|narrow|wide|book|thin|black|heavy)$",
    re.IGNORECASE,
)

HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")

# R-FA-2.4: licenses admitted to the vendored set. GPL families are
# deferred-with-triggers by ADR-0004 (T1 byte provenance, T2 written
# wheel-redistribution clearance) and are rejected here until then.
ALLOWED_LICENSES: Set[str] = {"OFL-1.1"}

# Every failure code this contract defines (R-FA-10.3). Codes that are
# grep/assertion controls rather than gate emissions are listed too; the
# stability test asserts this set equals the codes named in the contract.
FAILURE_CODES: Set[str] = {
    "FA-FMT-001", "FA-PROV-001", "FA-COV-001", "FA-SHP-001",
    "FA-MET-001", "FA-MET-002", "FA-LAY-001",
    "FA-PDF-001", "FA-PDF-002", "FA-SYS-001", "FA-NET-001", "FA-DOC-001",
    "FA-LIC-001",
}


# --- Normative coverage sets (R-FA-5.1) -------------------------------------
# Explicit, frozen literals. NEVER derived from a font's cmap at check time
# (that would make the check circular). TELUGU_CORE = every *assigned*
# codepoint of the Telugu signs/vowels/consonants/matra/virama/length-mark/
# digit ranges (Unicode 18.0 chart U0C00) that both vendored fonts carry;
# U+0C0D, U+0C11, U+0C29 are unassigned and excluded. Frozen from the
# generator run recorded in ADR-0003 (86 codepoints).
TELUGU_CORE: Set[int] = {
    3073, 3074, 3075, 3077, 3078, 3079, 3080, 3081, 3082, 3083, 3084,
    3086, 3087, 3088, 3090, 3091, 3092, 3093, 3094, 3095, 3096, 3097,
    3098, 3099, 3100, 3101, 3102, 3103, 3104, 3105, 3106, 3107, 3108,
    3109, 3110, 3111, 3112, 3114, 3115, 3116, 3117, 3118, 3119, 3120,
    3121, 3122, 3123, 3124, 3125, 3126, 3127, 3128, 3129, 3134, 3135,
    3136, 3137, 3138, 3139, 3140, 3142, 3143, 3144, 3146, 3147, 3148,
    3149, 3157, 3158, 3160, 3161, 3162, 3168, 3169, 3170, 3171, 3174,
    3175, 3176, 3177, 3178, 3179, 3180, 3181, 3182, 3183,
}
LATIN_CORE: Set[int] = (
    set(range(0x20, 0x7F)) | set(range(0xA0, 0x100))
    | {0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D,
       0x2022, 0x2026, 0x20B9, 0x2212}
)
MATH_OPS: Set[int] = {
    0x2B, 0x3D, 0x3C, 0x3E, 0xD7, 0xF7, 0xB1,
    0x2212, 0x2213, 0x221A, 0x221B, 0x221C, 0x221D, 0x221E, 0x221F,
    0x2220, 0x2225, 0x222B, 0x222E, 0x2248, 0x2264, 0x2265,
    0x2211, 0x22EF, 0x2202, 0x2200, 0x2203, 0x2207, 0x2208,
    0x2192, 0x2190, 0x2194,
}

# Shaping probe strings (R-FA-4.2) — real Indic sequences.
TELUGU_SHAPING_PROBES: Dict[str, str] = {
    "conjunct_kssa": "క్ష",            # KA + virama + SSA
    "vattu_kra": "క్ర",              # KA + virama + RA
    "matra_paa": "పా",              # PA + AA matra
    "dead_consonant": "క్",            # KA + virama
    "anusvara_am": "అం",             # A + anusvara
    "zwj_sequence": "క్‍ష",     # KA + ZWJ + SSA
    "zwnj_sequence": "క్‍ర",     # KA + ZWNJ + RA
    "word_kshama": "క్షమ",
}


@dataclass(frozen=True)
class Issue:
    code: str
    detail: str

    def __str__(self) -> str:
        return f"{self.code}: {self.detail}"


# --- Manifest model (R-FA-2: the pydantic model IS the schema) --------------

class FontEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: str
    role: str
    file: str
    format: str
    static: bool
    variable_axes: List[str]
    version: str
    source_url: str
    upstream: Dict[str, str]
    git_blob_sha1: str
    sha256: str
    license: str
    license_file: str
    license_sha256: str
    scripts: List[str]
    fallback_order: int = Field(ge=1)
    embedding: str
    # R-FA-5.4: frozen per-family extras (never derived from this font's cmap)
    required_codepoints: List[int] = []
    # R-FA-6.4: family-scoped |desc|/asc bounds; None = default [0.40, 0.75]
    desc_asc_ratio_range: Optional[Tuple[float, float]] = None

    @field_validator("format")
    @classmethod
    def _format_ok(cls, v: str) -> str:
        if v not in {".ttf", ".otf"}:
            raise ValueError(f"format must be .ttf or .otf, got {v!r}")
        return v

    @field_validator("license")
    @classmethod
    def _license_ok(cls, v: str) -> str:
        # R-FA-2.4 / R-FA-9.5: OFL-only allowlist; GPL fonts are deferred
        # with triggers (ADR-0004) and must not enter the manifest.
        if v not in ALLOWED_LICENSES:
            raise ValueError(
                f"license {v!r} not in allowlist {sorted(ALLOWED_LICENSES)} (R-FA-2.4)"
            )
        return v

    @field_validator("required_codepoints")
    @classmethod
    def _codepoints_ok(cls, v: List[int]) -> List[int]:
        for cp in v:
            if not (0 < cp <= 0x10FFFF) or 0xD800 <= cp <= 0xDFFF:
                raise ValueError(f"invalid codepoint U+{cp:X} in required_codepoints")
        return v

    @field_validator("desc_asc_ratio_range")
    @classmethod
    def _range_ok(cls, v: Optional[Tuple[float, float]]) -> Optional[Tuple[float, float]]:
        if v is None:
            return v
        lo, hi = v
        if not (0 < lo < hi < 2):
            raise ValueError(f"desc_asc_ratio_range must satisfy 0 < lo < hi < 2, got {v}")
        return v

    @field_validator("role")
    @classmethod
    def _role_ok(cls, v: str) -> str:
        if v not in ROLES:
            raise ValueError(f"unknown role {v!r}")
        return v

    @field_validator("file")
    @classmethod
    def _file_ok(cls, v: str) -> str:
        if "/" in v or "\\" in v or v != Path(v).name:
            raise ValueError(f"file must be a bare filename: {v!r}")
        return v

    @field_validator("family")
    @classmethod
    def _family_ok(cls, v: str) -> str:
        if _SUFFIX_RE.search(v):
            raise ValueError(
                f"family {v!r} carries a style/variable suffix; reference "
                "clean family names (R-FA-3.1)"
            )
        return v

    @field_validator("sha256", "license_sha256")
    @classmethod
    def _sha_ok(cls, v: str) -> str:
        if not HEX64.match(v):
            raise ValueError("expected 64-hex sha256")
        return v

    @field_validator("git_blob_sha1")
    @classmethod
    def _blob_ok(cls, v: str) -> str:
        if not HEX40.match(v):
            raise ValueError("expected 40-hex git blob sha1")
        return v


class EmbeddedEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    family: str
    role: str
    source: str
    version_bound: str


class FigureLatin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    family: str
    role: str
    source: str
    version_bound: str
    note: str = ""


class FontManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manifest_version: str
    contract: str
    decision_record: str
    fonts: List[FontEntry]
    embedded_families: List[EmbeddedEntry]
    figure_latin: FigureLatin
    fallback_order: List[str]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1(path: Path) -> str:
    """git's blob object id: sha1(b'blob <size>\\0' + data)."""
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()


# --- R-FA-2/3/9: manifest + provenance --------------------------------------

def load_manifest(path: Path = MANIFEST_PATH) -> Tuple[Optional[FontManifest], List[Issue]]:
    issues: List[Issue] = []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [Issue("FA-PROV-001", f"manifest unreadable: {exc}")]
    try:
        manifest = FontManifest.model_validate(raw)
    except Exception as exc:  # pydantic ValidationError
        # R-FA-2.1/2.4: violations get precise codes where they matter.
        text = str(exc)
        if "not in allowlist" in text:
            code = "FA-LIC-001"
        elif ".format" in text or "format must" in text:
            code = "FA-FMT-001"
        else:
            code = "FA-PROV-001"
        return None, [Issue(code, f"manifest invalid: {exc}")]
    if manifest.contract != "FA-1.0.0":
        issues.append(Issue("FA-PROV-001", f"unexpected contract {manifest.contract!r}"))
    if not manifest.fonts:
        issues.append(Issue("FA-PROV-001", "manifest declares no vendored fonts"))
    return manifest, issues


def validate_provenance(manifest: FontManifest, fonts_dir: Optional[Path] = None) -> List[Issue]:
    fonts_dir = fonts_dir or FONTS_DIR  # runtime global so tests can patch
    issues: List[Issue] = []
    seen_files: Set[str] = set()
    for entry in manifest.fonts:
        if entry.file in seen_files:
            issues.append(Issue("FA-PROV-001", f"duplicate file {entry.file}"))
        seen_files.add(entry.file)
        path = fonts_dir / entry.file
        if not path.is_file():
            issues.append(Issue("FA-PROV-001", f"{entry.file}: missing"))
            continue
        size = path.stat().st_size
        if size > MAX_FONT_BYTES:
            issues.append(
                Issue("FA-PROV-001", f"{entry.file}: {size} bytes exceeds {MAX_FONT_BYTES} cap")
            )
            continue
        if size == 0:
            issues.append(Issue("FA-PROV-001", f"{entry.file}: empty file"))
            continue
        digest = sha256_file(path)
        if digest != entry.sha256:
            issues.append(
                Issue("FA-PROV-001", f"{entry.file}: sha256 {digest} != manifest {entry.sha256}")
            )
        blob = git_blob_sha1(path)
        if blob != entry.git_blob_sha1:
            issues.append(
                Issue("FA-PROV-001", f"{entry.file}: git blob {blob} != manifest {entry.git_blob_sha1}")
            )
        lic = fonts_dir / entry.license_file
        if not lic.is_file():
            issues.append(Issue("FA-PROV-001", f"license file {entry.license_file} missing"))
        else:
            lic_digest = sha256_file(lic)
            if lic_digest != entry.license_sha256:
                issues.append(
                    Issue("FA-PROV-001", f"{entry.license_file}: sha256 {lic_digest} != manifest")
                )
        if entry.license != "OFL-1.1":
            issues.append(Issue("FA-PROV-001", f"{entry.file}: license {entry.license!r} not approved"))
        # name-table identity (family + version) and embedding permission
        try:
            from fontTools.ttLib import TTFont
            font = TTFont(str(path), lazy=True)
            name = font["name"]
            def _nam(nid: int) -> str:
                rec = name.getName(nid, 3, 1, 0x409) or name.getName(nid, 1, 0, 0)
                return str(rec) if rec else ""
            fam = _nam(1)
            if fam != entry.family:
                issues.append(
                    Issue("FA-PROV-001", f"{entry.file}: name-table family {fam!r} != manifest {entry.family!r}")
                )
            ver = _nam(5)
            if entry.version not in ver:
                issues.append(
                    Issue("FA-PROV-001", f"{entry.file}: version {ver!r} does not contain {entry.version!r}")
                )
            fs_type = int(font["OS/2"].fsType)
            if fs_type & 0x0002:
                issues.append(
                    Issue("FA-PROV-001", f"{entry.file}: fsType 0x{fs_type:04X} restricts embedding")
                )
            has_fvar = "fvar" in font
            if entry.static and has_fvar:
                issues.append(Issue("FA-PROV-001", f"{entry.file}: declared static but has fvar"))
            if not entry.static and not has_fvar:
                issues.append(Issue("FA-PROV-001", f"{entry.file}: declared variable but has no fvar"))
            if not entry.static:
                fvar_axes = sorted(a.axisTag for a in font["fvar"].axes)
                if fvar_axes != sorted(entry.variable_axes):
                    issues.append(
                        Issue("FA-PROV-001", f"{entry.file}: fvar axes {fvar_axes} != {entry.variable_axes}")
                    )
            font.close()
        except Exception as exc:  # hostile/invalid font file (R-FA-11.1)
            issues.append(Issue("FA-PROV-001", f"{entry.file}: parse failure: {exc}"))
    return issues


# --- R-FA-5: coverage -------------------------------------------------------

def _cmap(path: Path) -> Set[int]:
    from fontTools.ttLib import TTFont
    return set(TTFont(str(path), lazy=True).getBestCmap() or {})


def check_coverage(manifest: FontManifest, fonts_dir: Optional[Path] = None) -> List[Issue]:
    fonts_dir = fonts_dir or FONTS_DIR
    """TELUGU_CORE: cmap of each vendored Telugu font (explicit literal set).

    Also enforces each entry's frozen ``required_codepoints`` (R-FA-5.4) —
    per-family extras recorded in the manifest, never derived from the font.
    """
    issues: List[Issue] = []
    telugu_roles = {"body-te", "display-te", "classical-te"}
    telugu_fonts = [e for e in manifest.fonts if e.role in telugu_roles]
    if not telugu_fonts:
        return [Issue("FA-COV-001", "no vendored Telugu font in manifest")]
    for entry in manifest.fonts:
        path = fonts_dir / entry.file
        if not path.is_file():
            if entry.role in telugu_roles:
                issues.append(Issue("FA-COV-001", f"{entry.file}: missing for coverage check"))
            continue
        cmap = _cmap(path)
        if entry.role in telugu_roles:
            missing = sorted(TELUGU_CORE - cmap)
            if missing:
                preview = ", ".join(f"U+{c:04X}" for c in missing[:8])
                more = f" (+{len(missing) - 8} more)" if len(missing) > 8 else ""
                issues.append(
                    Issue("FA-COV-001", f"{entry.file}: TELUGU_CORE missing {preview}{more}")
                )
        extra_missing = sorted(set(entry.required_codepoints) - cmap)
        if extra_missing:
            preview = ", ".join(f"U+{c:04X}" for c in extra_missing)
            issues.append(
                Issue(
                    "FA-COV-001",
                    f"{entry.file}: required_codepoints missing {preview} (R-FA-5.4)",
                )
            )
    return issues


def check_extraction_probe() -> List[Issue]:
    """LATIN_CORE + MATH_OPS via compile-and-extract with system fonts ignored.

    With ``ignore_system_fonts=True`` the only available fonts are the
    vendored set plus Typst's embedded set — exactly the assured inventory.
    A codepoint absent from that union renders as tofu and disappears from
    text extraction, which this probe detects (R-FA-5.2/5.3).
    """
    import typst
    import unicodedata

    # Escape Typst markup specials so the sample survives as literal text.
    # ('@' starts label references; '<' '>' start labels; '#' code; '$' math.)
    specials = set("#$[]\\*_`<>@")
    def _esc(text: str) -> str:
        return "".join("\\" + c if c in specials else c for c in text)

    # Typst markup legitimately transforms some codepoints; the probe asserts
    # the rendered equivalent instead of the literal (R-FA-5.2).
    substitution_equiv: Dict[int, Tuple[str, ...]] = {
        0x22: ("\u201c", "\u201d"),   # straight quote -> smart quotes
        0x27: ("\u2018", "\u2019"),   # apostrophe    -> single smart quotes
        0x7E: ("\u00a0",),            # '~' is NBSP in Typst markup
        0x2202: ("\u2202", "\U0001d715"),    # ∂ -> mathematical italic 𝜕 (U+1D715)
        0x221B: ("3\u221a",),         # ∛ renders as '3√'
        0x221C: ("4\u221a",),         # ∜ renders as '4√'
    }

    latin_sample = _esc("".join(chr(c) for c in sorted(LATIN_CORE) if c >= 0x20))
    # Root operators (√∛∜) require an operand in Typst math — give them one.
    roots = {0x221A, 0x221B, 0x221C}
    math_sample = " ".join(
        f"$ {chr(c)} 8 $" if c in roots else f"$ {chr(c)} $" for c in sorted(MATH_OPS)
    )
    source = (
        '#set text(font: ("Libertinus Serif", "Noto Sans Telugu"))\n'
        f"[{latin_sample}]\n{math_sample}\n"
    )
    try:
        data, _warnings = typst.compile_with_warnings(
            source.encode("utf-8"),
            format="pdf",
            font_paths=[str(FONTS_DIR)],
            ignore_system_fonts=True,
            pdf_standards=["a-2u"],
        )
    except Exception as exc:
        return [Issue("FA-COV-001", f"extraction probe failed to compile: {exc}")]
    import pymupdf

    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = "".join(page.get_text() for page in doc)
    except Exception as exc:
        return [Issue("FA-COV-001", f"extraction probe: cannot read pdf: {exc}")]
    issues: List[Issue] = []
    # Invisible/format codepoints (soft hyphen, …) may not survive extraction
    # regardless of coverage — only assert visible characters.
    def _visible(c: int) -> bool:
        return unicodedata.category(chr(c)) not in {"Cf", "Zs", "Zl", "Zp", "Cc"}

    def _found(c: int) -> bool:
        if c in substitution_equiv:
            return any(candidate in text for candidate in substitution_equiv[c])
        return chr(c) in text

    missing_latin = [c for c in sorted(LATIN_CORE) if _visible(c) and not _found(c)]
    missing_math = [c for c in sorted(MATH_OPS) if not _found(c)]
    if missing_latin:
        preview = ", ".join(f"U+{c:04X}" for c in missing_latin[:8])
        issues.append(Issue("FA-COV-001", f"LATIN_CORE not extractable: {preview}"))
    if missing_math:
        preview = ", ".join(f"U+{c:04X}" for c in missing_math[:8])
        issues.append(Issue("FA-COV-001", f"MATH_OPS not extractable: {preview}"))
    return issues


# --- R-FA-4: shaping --------------------------------------------------------

def shape_string(font_path: Path, text: str) -> List[int]:
    """Return glyph ids for ``text`` shaped by HarfBuzz (uharfbuzz)."""
    import uharfbuzz as hb

    blob = hb.Blob.from_file_path(str(font_path))
    face = hb.Face(blob)
    font = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf)
    return [info.codepoint for info in buf.glyph_infos]


def check_shaping(manifest: FontManifest, fonts_dir: Optional[Path] = None) -> List[Issue]:
    fonts_dir = fonts_dir or FONTS_DIR
    issues: List[Issue] = []
    primary = next((e for e in manifest.fonts if e.role == "body-te"), None)
    if primary is None:
        return [Issue("FA-SHP-001", "no body-te font in manifest")]
    path = fonts_dir / primary.file
    if not path.is_file():
        return [Issue("FA-SHP-001", f"{primary.file}: missing")]
    for label, text in TELUGU_SHAPING_PROBES.items():
        glyphs = shape_string(path, text)
        if not glyphs:
            issues.append(Issue("FA-SHP-001", f"{label}: shaping produced no glyphs"))
            continue
        if 0 in glyphs:
            issues.append(Issue("FA-SHP-001", f"{label}: .notdef (glyph 0) in output"))
        if label in {"conjunct_kssa", "vattu_kra"} and len(glyphs) >= len(text):
            issues.append(
                Issue(
                    "FA-SHP-001",
                    f"{label}: expected resequencing (glyphs {len(glyphs)} >= codepoints {len(text)})",
                )
            )
    return issues


def negative_shaping_yields_notdef() -> bool:
    """R-FA-4.3: DejaVu (no Telugu) MUST produce .notdef for Telugu probes."""
    import matplotlib

    dejavu = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    glyphs = shape_string(dejavu, "క్ష")
    return bool(glyphs) and all(g == 0 for g in glyphs)


# --- R-FA-6: metrics --------------------------------------------------------

def metric_rule_violations(
    metrics: dict, ratio_range: Optional[Tuple[float, float]] = None
) -> List[str]:
    """Pure metric rules (R-FA-6.2) — unit-testable with synthetic values.

    ``ratio_range`` overrides the default [0.40, 0.75] ``|desc|/asc`` bounds
    for families whose design metrics legitimately differ (R-FA-6.4); the
    override is recorded per family in the manifest, never computed here.
    """
    problems: List[str] = []
    required = (
        "upem", "hhea_ascent", "hhea_descent", "hhea_line_gap",
        "typo_ascender", "typo_descender", "typo_line_gap",
        "win_ascent", "win_descent", "fs_selection",
    )
    for key in required:
        if key not in metrics:
            problems.append(f"missing field {key}")
    if problems:
        return problems
    if metrics["upem"] <= 0:
        problems.append("upem must be positive")
    if metrics["typo_ascender"] != metrics["hhea_ascent"]:
        problems.append("sTypoAscender != hhea.ascent")
    if metrics["typo_descender"] != metrics["hhea_descent"]:
        problems.append("sTypoDescender != hhea.descent")
    if metrics["typo_line_gap"] != metrics["hhea_line_gap"]:
        problems.append("sTypoLineGap != hhea.lineGap")
    if metrics["typo_line_gap"] < 0:
        problems.append("negative line gap")
    if metrics["win_ascent"] < metrics["typo_ascender"]:
        problems.append("usWinAscent < sTypoAscender (clipping risk)")
    if metrics["win_descent"] < abs(metrics["typo_descender"]):
        problems.append("usWinDescent < |sTypoDescender| (clipping risk)")
    if not (0x0080 & metrics["fs_selection"]):
        problems.append("USE_TYPO_METRICS (fsSelection bit 7) not set")
    if metrics["typo_ascender"] > 0:
        lo, hi = ratio_range if ratio_range is not None else (0.40, 0.75)
        ratio = abs(metrics["typo_descender"]) / metrics["typo_ascender"]
        if not (lo <= ratio <= hi):
            problems.append(f"|desc|/asc ratio {ratio:.3f} outside [{lo:.2f}, {hi:.2f}]")
    return problems


def read_metrics(path: Path) -> dict:
    from fontTools.ttLib import TTFont
    font = TTFont(str(path), lazy=True)
    os2, hhea, head = font["OS/2"], font["hhea"], font["head"]
    out = {
        "upem": int(head.unitsPerEm),
        "hhea_ascent": int(hhea.ascent),
        "hhea_descent": int(hhea.descent),
        "hhea_line_gap": int(hhea.lineGap),
        "typo_ascender": int(os2.sTypoAscender),
        "typo_descender": int(os2.sTypoDescender),
        "typo_line_gap": int(os2.sTypoLineGap),
        "win_ascent": int(os2.usWinAscent),
        "win_descent": int(os2.usWinDescent),
        "fs_selection": int(os2.fsSelection),
        "sx_height": int(getattr(os2, "sxHeight", 0)),
        "s_cap_height": int(getattr(os2, "sCapHeight", 0)),
    }
    font.close()
    return out


def check_metrics(manifest: FontManifest, fonts_dir: Optional[Path] = None) -> List[Issue]:
    fonts_dir = fonts_dir or FONTS_DIR
    issues: List[Issue] = []
    for entry in manifest.fonts:
        path = fonts_dir / entry.file
        if not path.is_file():
            issues.append(Issue("FA-MET-001", f"{entry.file}: missing"))
            continue
        try:
            metrics = read_metrics(path)
        except Exception as exc:
            issues.append(Issue("FA-MET-001", f"{entry.file}: cannot read metrics: {exc}"))
            continue
        if metrics["sx_height"] == 0 or metrics["s_cap_height"] == 0:
            issues.append(
                Issue("FA-MET-001", f"{entry.file}: sxHeight/sCapHeight absent (OpenType >= v4 required)")
            )
        for problem in metric_rule_violations(metrics, entry.desc_asc_ratio_range):
            issues.append(Issue("FA-MET-002", f"{entry.file}: {problem}"))
    return issues


def check_variable_flags(manifest: FontManifest, fonts_dir: Optional[Path] = None) -> List[Issue]:
    """R-FA-3.4: manifest ``static``/``variable_axes`` must match the file.

    Ground truth is the font's ``fvar`` table: ``static == not has_fvar`` and
    ``variable_axes`` (as a set) must equal the fvar axis tags. Catches both
    a variable file recorded as static and vice versa.
    """
    from fontTools.ttLib import TTFont

    fonts_dir = fonts_dir or FONTS_DIR
    issues: List[Issue] = []
    for entry in manifest.fonts:
        path = fonts_dir / entry.file
        if not path.is_file():
            continue  # missing files are FA-PROV/FA-COV's finding
        try:
            font = TTFont(str(path), lazy=True)
            has_fvar = "fvar" in font
            axes = sorted(a.axisTag for a in font["fvar"].axes) if has_fvar else []
            font.close()
        except Exception as exc:
            issues.append(Issue("FA-PROV-001", f"{entry.file}: cannot inspect fvar: {exc}"))
            continue
        if entry.static == has_fvar:
            issues.append(
                Issue(
                    "FA-PROV-001",
                    f"{entry.file}: static={entry.static} contradicts fvar "
                    f"({'present' if has_fvar else 'absent'}) (R-FA-3.4)",
                )
            )
        elif sorted(entry.variable_axes) != axes:
            issues.append(
                Issue(
                    "FA-PROV-001",
                    f"{entry.file}: variable_axes {entry.variable_axes} != fvar axes {axes} "
                    "(R-FA-3.4)",
                )
            )
    return issues


# --- R-FA-6.3: layout clipping ---------------------------------------------

def spans_outside_page(
    spans: Sequence[dict], page_rect: Sequence[float], tolerance_pt: float = 1.0
) -> List[dict]:
    """Pure bbox containment check: span['bbox'] = (x0, y0, x1, y1)."""
    px0, py0, px1, py1 = page_rect
    outside = []
    for span in spans:
        x0, y0, x1, y1 = span["bbox"]
        if (
            x0 < px0 - tolerance_pt
            or y0 < py0 - tolerance_pt
            or x1 > px1 + tolerance_pt
            or y1 > py1 + tolerance_pt
        ):
            outside.append(span)
    return outside


def check_layout_probe() -> List[Issue]:
    """Compile a mixed Telugu/Latin/math probe and verify no span is clipped."""
    import pymupdf
    import typst

    source = (
        '#set text(lang: "te", region: "IN",\n'
        '  font: ("Libertinus Serif", "Noto Sans Telugu"))\n'
        "#set par(leading: 0.65em, justify: true)\n"
        "= పరీక్ష Probe Heading\n"
        "ఇది తెలుగు వాక్యం మరియు Latin sentence with digits 12345.\n"
        "Mixed line: Telugu అమలు + Latin + math $x^2 + y^2 = z^2$.\n"
        "$ integral_0^1 x dif x = 1/2 $\n"
        "క్షమ వాక్యం ZWJ పరీక్ష: క్షమ.\n"
    )
    try:
        data, _w = typst.compile_with_warnings(
            source.encode("utf-8"),
            format="pdf",
            font_paths=[str(FONTS_DIR)],
            ignore_system_fonts=True,
            pdf_standards=["a-2u"],
        )
    except Exception as exc:
        return [Issue("FA-LAY-001", f"layout probe failed to compile: {exc}")]
    issues: List[Issue] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            rect = (page.rect.x0, page.rect.y0, page.rect.x1, page.rect.y1)
            spans = []
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        spans.append({"bbox": tuple(span["bbox"]), "text": span["text"][:40]})
            clipped = spans_outside_page(spans, rect)
            for span in clipped:
                issues.append(
                    Issue("FA-LAY-001", f"span outside page: {span['text']!r} bbox={span['bbox']}")
                )
    return issues


# --- R-FA-8: PDF standard probes -------------------------------------------

def check_pdf_a2u_probe() -> List[Issue]:
    """FA-PDF-001: probe document compiles under PDF/A-2u with assured fonts."""
    import typst

    source = (
        '#set document(title: "FA probe")\n'
        '#set text(font: ("Libertinus Serif", "Noto Sans Telugu"))\n'
        "Probe $x + y = z$ and అమలు.\n"
    )
    try:
        data, _w = typst.compile_with_warnings(
            source.encode("utf-8"),
            format="pdf",
            font_paths=[str(FONTS_DIR)],
            ignore_system_fonts=True,
            pdf_standards=["a-2u"],
        )
    except Exception as exc:
        return [Issue("FA-PDF-001", f"a-2u probe failed: {exc}")]
    if not data or len(data) < 1000:
        return [Issue("FA-PDF-001", f"a-2u probe produced implausible output ({len(data)} bytes)")]
    return []


def pdf_ua1_probe_failure_reason() -> str:
    """Run the PDF/UA-1 probe; return '' if it unexpectedly SUCCEEDS.

    R-FA-8.2 defers UA-1 because the corpus cannot pass it (equations have no
    alt-text channel). This helper lets tests assert the deferral reason is
    still real; an empty string means the gap closed and the ADR must be
    revisited.
    """
    import typst

    source = (
        '#set document(title: "FA ua-1 probe")\n'
        '#set text(font: ("Libertinus Serif", "Noto Sans Telugu"))\n'
        "$ integral_0^1 x dif x = 1/2 $ equations lack alt text.\n"
    )
    try:
        typst.compile_with_warnings(
            source.encode("utf-8"),
            format="pdf",
            font_paths=[str(FONTS_DIR)],
            ignore_system_fonts=True,
            pdf_standards=["a-2u", "ua-1"],
        )
        return ""
    except Exception as exc:
        return str(exc)


# --- R-FA-2.3 / 7.1: document font lists -----------------------------------

def assured_families(manifest: Optional[FontManifest] = None) -> Set[str]:
    """Every family name a document may reference (manifest ∪ embedded ∪ figure)."""
    if manifest is None:
        manifest, _issues = load_manifest()
    if manifest is None:
        return set()
    names = {e.family for e in manifest.fonts}
    names |= {e.family for e in manifest.embedded_families}
    names.add(manifest.figure_latin.family)
    return names


def check_font_list(families: Sequence[str]) -> List[Issue]:
    """R-FA-2.3: document font lists may only name assured families."""
    allowed = assured_families()
    issues: List[Issue] = []
    for family in families:
        if family not in allowed:
            issues.append(
                Issue("FA-SYS-001", f"family {family!r} is outside the assured inventory")
            )
    return issues


_FONT_LIST_RE = re.compile(r"font:\s*\(([^)]*)\)")
_QUOTED_RE = re.compile(r'"([^"]+)"')


def master_template_font_families(template_path: Optional[Path] = None) -> List[str]:
    """Extract the family names a template can put into its font list.

    ``master.typ`` builds the list in its ``te-fonts`` block (ADR-0004
    opt-in wiring); a literal ``font: (…)`` list is still accepted. The
    extracted names (deduplicated, order preserved) are validated against
    the assured inventory by ``check_font_list`` (R-FA-2.3).
    """
    path = template_path or (REPO / "master.typ")
    text = path.read_text(encoding="utf-8")
    start = text.find("#let te-fonts")
    if start != -1:
        end = text.find("#set text(", start)
        segment = text[start:end] if end != -1 else text[start:]
        names: List[str] = []
        for match in _QUOTED_RE.finditer(segment):
            # Skip dict-key strings: `"font_primary_te" in manifest`.
            if segment[match.end():].startswith(" in manifest"):
                continue
            if match.group(1) not in names:
                names.append(match.group(1))
        return names
    match = _FONT_LIST_RE.search(text)
    if not match:
        return []
    return _QUOTED_RE.findall(match.group(1))


# --- R-FA-10: full gate + CLI ----------------------------------------------

def run_gate() -> List[Issue]:
    issues: List[Issue] = []
    manifest, load_issues = load_manifest()
    issues.extend(load_issues)
    if manifest is None:
        return issues
    issues.extend(validate_provenance(manifest))
    issues.extend(check_variable_flags(manifest))
    issues.extend(check_coverage(manifest))
    issues.extend(check_extraction_probe())
    issues.extend(check_shaping(manifest))
    issues.extend(check_metrics(manifest))
    issues.extend(check_layout_probe())
    issues.extend(check_pdf_a2u_probe())
    issues.extend(check_font_list(master_template_font_families()))
    return issues


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] != ["check"] or len(argv) != 1:
        print("usage: python -m uape_layout.font_assurance check", file=sys.stderr)
        return 2
    try:
        issues = run_gate()
    except Exception as exc:  # fail closed on internal errors
        print(f"internal error: {exc}", file=sys.stderr)
        return 2
    for issue in issues:
        print(str(issue))
    if issues:
        print(f"FA gate: FAIL ({len(issues)} issue(s))")
        return 1
    print("FA gate: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
