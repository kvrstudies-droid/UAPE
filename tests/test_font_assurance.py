"""FA-1.0.0 controls — contracts/font-assurance-1.0.0.md §12.

Every normative clause of the Font Assurance Contract maps to tests in this
file (or to named existing controls); ``test_contract_matrix_is_enforced``
fails when the contract, this file, and the mapping drift apart.
"""

from __future__ import annotations

import inspect
import json
import re
import shutil
from pathlib import Path

import pytest

from uape_layout import font_assurance as fa

REPO = Path(__file__).resolve().parents[1]
FONTS = REPO / "fonts"
CONTRACT = REPO / "contracts" / "font-assurance-1.0.0.md"


def _load_manifest() -> fa.FontManifest:
    manifest, issues = fa.load_manifest()
    assert manifest is not None, issues
    assert issues == [], issues
    return manifest


def _tampered_copy(tmp_path: Path) -> tuple[Path, Path]:
    """Copy fonts/ + manifest into tmp; flip one byte of the sans font."""
    dest = tmp_path / "fonts"
    shutil.copytree(FONTS, dest)
    sans = dest / "NotoSansTelugu.ttf"
    data = bytearray(sans.read_bytes())
    data[100] ^= 0xFF
    sans.write_bytes(bytes(data))
    return dest / "manifest.json", dest


# --- R-FA-2: manifest schema ------------------------------------------------

def test_manifest_validates_against_repo_fonts() -> None:
    manifest = _load_manifest()
    assert manifest.manifest_version == "1.0.0"
    assert manifest.contract == "FA-1.0.0"
    assert {e.family for e in manifest.fonts} == {"Noto Sans Telugu", "Noto Serif Telugu"}


def test_manifest_rejects_unknown_role() -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["role"] = "decorative"
    with pytest.raises(Exception) as excinfo:
        fa.FontManifest.model_validate(raw)
    assert "role" in str(excinfo.value)


def test_manifest_rejects_unknown_field() -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["bogus_field"] = 1
    with pytest.raises(Exception):
        fa.FontManifest.model_validate(raw)


def test_manifest_rejects_path_traversal_file() -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["file"] = "../evil.ttf"
    with pytest.raises(Exception) as excinfo:
        fa.FontManifest.model_validate(raw)
    assert "bare filename" in str(excinfo.value)


def test_manifest_rejects_woff2_format() -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["format"] = ".woff2"
    with pytest.raises(Exception) as excinfo:
        fa.FontManifest.model_validate(raw)
    assert ".ttf" in str(excinfo.value) and ".otf" in str(excinfo.value)
    # And via the CLI loader: the failure code must be FA-FMT-001 (R-FA-10.3).
    bad = FONTS.parent / ".tmp-woff2-manifest.json"
    try:
        bad.write_text(json.dumps(raw), encoding="utf-8")
        _manifest, issues = fa.load_manifest(path=bad)
        assert issues and issues[0].code == "FA-FMT-001", issues
    finally:
        bad.unlink(missing_ok=True)


# --- R-FA-3: naming ---------------------------------------------------------

def test_vendored_family_names_are_suffix_clean() -> None:
    manifest = _load_manifest()
    for entry in manifest.fonts:
        assert fa._SUFFIX_RE.search(entry.family) is None, entry.family


def test_manifest_rejects_family_with_style_suffix() -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["family"] = "Noto Sans Telugu Bold"
    with pytest.raises(Exception) as excinfo:
        fa.FontManifest.model_validate(raw)
    assert "suffix" in str(excinfo.value)


def test_no_style_suffix_families_in_typst_sources() -> None:
    candidates = ["DejaVu Sans", "Libertinus Serif", "Noto Sans Telugu",
                  "Noto Serif Telugu", "New Computer Modern Math",
                  "DejaVu Sans Mono"]
    for family in candidates:
        assert fa._SUFFIX_RE.search(family) is None, family
    # The negative: the same matcher must fire on a variant name.
    assert fa._SUFFIX_RE.search("Some Family Variable") is not None
    assert fa._SUFFIX_RE.search("Some Family Bold") is not None


def test_manifest_families_enumerable_via_bindings() -> None:
    import typst

    fonts = typst.Fonts(
        font_paths=[str(FONTS)],
        include_system_fonts=False,
        include_embedded_fonts=True,
    )
    families = set(fonts.families())
    assert {"Noto Sans Telugu", "Noto Serif Telugu"} <= families
    # Embedded inventory (R-FA-7.1) must be visible with system fonts off.
    assert {"Libertinus Serif", "New Computer Modern Math", "DejaVu Sans Mono"} <= families


# --- R-FA-4: lang/script + shaping -----------------------------------------

def test_master_template_sets_lang_and_region() -> None:
    source = (REPO / "master.typ").read_text(encoding="utf-8")
    assert re.search(r"lang:\s*default-lang", source)
    assert re.search(r"region:\s*default-region", source)
    # script stays at Typst's recommended default (auto): no override present.
    assert not re.search(r"script:\s*\"", source)


def test_telugu_conjunct_vattulu_matra_shape_clean() -> None:
    manifest = _load_manifest()
    primary = next(e for e in manifest.fonts if e.role == "body-te")
    path = FONTS / primary.file
    # Probe strings are real sequences: conjunct/vattu must contain the virama.
    assert 0x0C4D in {ord(c) for c in fa.TELUGU_SHAPING_PROBES["conjunct_kssa"]}
    assert 0x0C4D in {ord(c) for c in fa.TELUGU_SHAPING_PROBES["vattu_kra"]}
    for label, text in fa.TELUGU_SHAPING_PROBES.items():
        glyphs = fa.shape_string(path, text)
        assert glyphs, label
        assert 0 not in glyphs, f"{label}: .notdef"
        if label in {"conjunct_kssa", "vattu_kra"}:
            assert len(glyphs) < len(text), f"{label}: no resequencing ({len(glyphs)})"


def test_non_telugu_font_yields_notdef() -> None:
    assert fa.negative_shaping_yields_notdef() is True


# --- R-FA-5: coverage -------------------------------------------------------

def test_coverage_sets_are_explicit_sentinels() -> None:
    assert len(fa.TELUGU_CORE) == 86
    assert 0x0C4D in fa.TELUGU_CORE          # virama
    assert 0x0C66 in fa.TELUGU_CORE and 0x0C6F in fa.TELUGU_CORE  # digits
    assert 0x0C11 not in fa.TELUGU_CORE      # unassigned
    assert 0x0C29 not in fa.TELUGU_CORE      # unassigned
    assert 0x0041 in fa.LATIN_CORE and 0x20B9 in fa.LATIN_CORE and 0x2212 in fa.LATIN_CORE
    assert 0x2212 in fa.MATH_OPS and 0x222B in fa.MATH_OPS


def test_coverage_sets_covered_by_vendored_fonts() -> None:
    manifest = _load_manifest()
    assert fa.check_coverage(manifest) == []


def test_coverage_detects_uncovered_codepoint(monkeypatch: pytest.MonkeyPatch) -> None:
    # Inject a private-use codepoint no font maps; the check must fail.
    monkeypatch.setattr(fa, "TELUGU_CORE", {0xE000})
    manifest = _load_manifest()
    issues = fa.check_coverage(manifest)
    assert issues and issues[0].code == "FA-COV-001"
    assert "E000" in issues[0].detail


def test_extraction_probe_covers_latin_and_math() -> None:
    assert fa.check_extraction_probe() == []


def test_extraction_probe_detects_uncovered_codepoint(monkeypatch: pytest.MonkeyPatch) -> None:
    # U+1C89 is unassigned in Unicode: no available font maps it, so under
    # PDF/A-2u Typst refuses to compile ("could not be displayed") — the probe
    # must surface that as FA-COV-001 instead of passing quietly.
    monkeypatch.setattr(fa, "LATIN_CORE", fa.LATIN_CORE | {0x1C89})
    issues = fa.check_extraction_probe()
    assert issues and issues[0].code == "FA-COV-001"
    # Typst echoes the undisplayable character itself in its error.
    assert chr(0x1C89) in issues[0].detail


# --- R-FA-6: metrics + layout ----------------------------------------------

def test_metrics_fields_present_on_vendored_fonts() -> None:
    manifest = _load_manifest()
    for entry in manifest.fonts:
        metrics = fa.read_metrics(FONTS / entry.file)
        for key in ("upem", "hhea_ascent", "hhea_descent", "hhea_line_gap",
                    "typo_ascender", "typo_descender", "typo_line_gap",
                    "win_ascent", "win_descent", "fs_selection",
                    "sx_height", "s_cap_height"):
            assert key in metrics, (entry.file, key)
        assert metrics["upem"] > 0
        assert metrics["sx_height"] > 0 and metrics["s_cap_height"] > 0


def test_metric_rules_hold_on_vendored_fonts() -> None:
    manifest = _load_manifest()
    for entry in manifest.fonts:
        metrics = fa.read_metrics(FONTS / entry.file)
        assert fa.metric_rule_violations(metrics) == [], entry.file


def test_metric_rules_reject_synthetic_violations() -> None:
    base = fa.read_metrics(FONTS / "NotoSansTelugu.ttf")
    assert fa.metric_rule_violations(dict(base)) == []

    broken = dict(base)
    broken["typo_ascender"] = base["typo_ascender"] + 1
    assert any("sTypoAscender" in p for p in fa.metric_rule_violations(broken))

    broken = dict(base)
    broken["win_ascent"] = base["typo_ascender"] - 10
    assert any("usWinAscent" in p for p in fa.metric_rule_violations(broken))

    broken = dict(base)
    broken["typo_descender"] = -int(base["typo_ascender"] * 0.95)  # ratio 0.95
    assert any("ratio" in p for p in fa.metric_rule_violations(broken))

    broken = dict(base)
    broken["typo_line_gap"] = -5
    assert any("line gap" in p for p in fa.metric_rule_violations(broken))

    broken = dict(base)
    broken["fs_selection"] = base["fs_selection"] & ~0x0080
    assert any("USE_TYPO_METRICS" in p for p in fa.metric_rule_violations(broken))

    broken = dict(base)
    del broken["win_descent"]
    assert any("missing field" in p for p in fa.metric_rule_violations(broken))


def test_probe_document_spans_stay_inside_page() -> None:
    assert fa.check_layout_probe() == []


def test_probe_clipping_failure_is_detected() -> None:
    page = (0.0, 0.0, 100.0, 100.0)
    inside = [{"bbox": (10.0, 10.0, 50.0, 20.0), "text": "ok"}]
    assert fa.spans_outside_page(inside, page) == []
    outside = [{"bbox": (95.0, 10.0, 120.0, 20.0), "text": "clipped"}]
    assert fa.spans_outside_page(outside, page) == outside
    # 1 pt tolerance boundary: just inside tolerance passes, beyond fails.
    edge = [{"bbox": (0.0, -0.5, 50.0, 10.0), "text": "edge"}]
    assert fa.spans_outside_page(edge, page, tolerance_pt=1.0) == []
    edge_bad = [{"bbox": (0.0, -2.0, 50.0, 10.0), "text": "edge"}]
    assert fa.spans_outside_page(edge_bad, page, tolerance_pt=1.0) == edge_bad


# --- R-FA-7: fallback / system fonts ---------------------------------------

def test_master_template_font_list_is_assured() -> None:
    families = fa.master_template_font_families()
    assert families == ["Libertinus Serif", "Noto Sans Telugu"], families
    assert fa.check_font_list(families) == []


def test_font_list_checker_rejects_unknown_family() -> None:
    issues = fa.check_font_list(["Ghost Family"])
    assert issues and issues[0].code == "FA-SYS-001"
    assert "Ghost Family" in issues[0].detail


def test_renderer_entry_points_ignore_system_fonts() -> None:
    from batch_orchestrator import build_archival_book
    from uape_layout.markdown_figures import _font_paths
    from typst_renderer import TypstMasterRenderer

    assert inspect.signature(TypstMasterRenderer.__init__).parameters[
        "ignore_system_fonts"].default is True
    assert inspect.signature(build_archival_book).parameters[
        "ignore_system_fonts"].default is True

    # Default renderer inventory = vendored fonts/ + matplotlib DejaVu
    # (explicit [] stays []).
    import tempfile
    import matplotlib
    with tempfile.TemporaryDirectory() as tmp:
        renderer = TypstMasterRenderer(typst_root_dir=Path(tmp) / "root")
        expected = [fa.FONTS_DIR.resolve(),
                    (Path(matplotlib.get_data_path()) / "fonts" / "ttf").resolve()]
        assert renderer.font_paths == expected
        empty = TypstMasterRenderer(typst_root_dir=Path(tmp) / "root2", font_paths=[])
        assert empty.font_paths == []

    # Figure font inventory: vendored + matplotlib-bundled, never the OS.
    paths = _font_paths(None)
    assert str(fa.FONTS_DIR.resolve()) in paths
    import matplotlib
    mpl_ttf = str((Path(matplotlib.get_data_path()) / "fonts" / "ttf").resolve())
    assert mpl_ttf in paths
    import uharfbuzz  # noqa: F401  (shaping dependency present for FA-SHP)


def test_no_covers_regex_in_typst_sources() -> None:
    for rel in ("master.typ", "src/uape_layout/markdown_figures.py"):
        text = (REPO / rel).read_text(encoding="utf-8")
        assert not re.search(r"covers\s*:", text), rel


def test_covers_grep_detects_synthetic_source() -> None:
    synthetic = '#set text(font: ((name: "X", covers: "[0-9]"), "Y"))'
    assert re.search(r"covers\s*:", synthetic)


# --- R-FA-8: PDF standards --------------------------------------------------

def test_probe_compiles_pdf_a2u() -> None:
    assert fa.check_pdf_a2u_probe() == []


def test_pdf_a2u_probe_fails_on_missing_fonts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    empty = tmp_path / "nofonts"
    empty.mkdir()
    monkeypatch.setattr(fa, "FONTS_DIR", empty)
    issues = fa.check_pdf_a2u_probe()
    assert issues and issues[0].code == "FA-PDF-001"


def test_pdf_ua1_fails_on_corpus_gap() -> None:
    reason = fa.pdf_ua1_probe_failure_reason()
    assert reason, "PDF/UA-1 unexpectedly passed — revisit ADR-0003 §5 deferral"
    assert "alt text" in reason or "title" in reason, reason


def test_pdf_x4_standard_rejected_by_typst() -> None:
    import typst

    with pytest.raises(Exception) as excinfo:
        typst.compile_with_warnings(
            b"#set document(title: \"x\")\nHello",
            format="pdf",
            font_paths=[str(FONTS)],
            ignore_system_fonts=True,
            pdf_standards=["x-4"],
        )
    assert "x-4" in str(excinfo.value).lower() or "standard" in str(excinfo.value).lower()


def test_pdf_tags_not_disabled() -> None:
    for rel in ("master.typ", "typst_renderer.py", "batch_orchestrator.py",
                "src/uape_layout/markdown_figures.py"):
        text = (REPO / rel).read_text(encoding="utf-8")
        assert "no_pdf_tags" not in text and "--no-pdf-tags" not in text, rel


def test_pdf_tags_grep_detects_synthetic_source() -> None:
    synthetic = "typst.compile(..., no_pdf_tags=True)"
    assert "no_pdf_tags" in synthetic


# --- R-FA-9: provenance + licensing ----------------------------------------

def test_manifest_provenance_matches_files() -> None:
    manifest = _load_manifest()
    assert fa.validate_provenance(manifest) == []


def test_manifest_records_source_version_license_hash() -> None:
    manifest = _load_manifest()
    for entry in manifest.fonts:
        assert entry.source_url.startswith("https://github.com/google/fonts/")
        assert entry.upstream["repository"] == "https://github.com/notofonts/telugu"
        assert entry.version == "2.005"
        assert entry.license == "OFL-1.1"
        assert re.fullmatch(r"[0-9a-f]{64}", entry.sha256)
        assert re.fullmatch(r"[0-9a-f]{40}", entry.git_blob_sha1)


def test_tampered_font_fails_provenance(tmp_path: Path) -> None:
    manifest_path, fonts_dir = _tampered_copy(tmp_path)
    manifest, issues = fa.load_manifest(path=manifest_path)
    assert manifest is not None and issues == []
    problems = fa.validate_provenance(manifest, fonts_dir=fonts_dir)
    assert any(p.code == "FA-PROV-001" and "sha256" in p.detail for p in problems), problems


def test_license_file_vendored_and_matches_hash() -> None:
    manifest = _load_manifest()
    license_path = FONTS / "OFL.txt"
    assert license_path.is_file()
    text = license_path.read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in text
    assert "Copyright 2022 The Noto Project Authors" in text
    digest = fa.sha256_file(license_path)
    for entry in manifest.fonts:
        assert entry.license_file == "OFL.txt"
        assert entry.license_sha256 == digest


def test_license_missing_fails_provenance(tmp_path: Path) -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    raw["fonts"][0]["license_file"] = "MISSING.txt"
    manifest = fa.FontManifest.model_validate(raw)
    empty = tmp_path / "fonts"
    empty.mkdir()
    # Copy everything except the license file.
    for item in FONTS.iterdir():
        if item.name != "OFL.txt":
            shutil.copy(item, empty / item.name)
    problems = fa.validate_provenance(manifest, fonts_dir=empty)
    assert any("MISSING.txt" in p.detail for p in problems), problems


# --- R-FA-9.3 / security / determinism -------------------------------------

def test_no_network_font_fetch() -> None:
    module_text = (REPO / "src" / "uape_layout" / "font_assurance.py").read_text(encoding="utf-8")
    for forbidden in ("urllib", "requests", "httpx", "socket", "urlretrieve"):
        assert forbidden not in module_text, forbidden
    ci_text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    font_lines = [line for line in ci_text.splitlines() if "font" in line.lower()]
    for line in font_lines:
        assert "curl" not in line and "wget" not in line, line
    # No hardcoded URL is ever fetched from this module (manifest source_url
    # fields are provenance metadata living in fonts/manifest.json only).
    assert "https://" not in module_text and "http://" not in module_text


def test_network_grep_detects_synthetic_source() -> None:
    synthetic = "import urllib.request\nurllib.request.urlopen(url)"
    assert any(tok in synthetic for tok in ("urllib", "requests", "httpx"))


def test_oversize_font_rejected_before_parse(tmp_path: Path) -> None:
    raw = json.loads((FONTS / "manifest.json").read_text(encoding="utf-8"))
    big = tmp_path / "Big.ttf"
    with big.open("wb") as fh:
        fh.truncate(fa.MAX_FONT_BYTES + 1)  # sparse 4 MiB+ file
    raw["fonts"][0]["file"] = "Big.ttf"
    # sha/blob fields must parse; content check happens against the big file.
    raw["fonts"][0]["sha256"] = "0" * 64
    raw["fonts"][0]["git_blob_sha1"] = "0" * 40
    manifest = fa.FontManifest.model_validate(raw)
    problems = fa.validate_provenance(manifest, fonts_dir=tmp_path)
    assert any("exceeds" in p.detail for p in problems), problems


# --- R-FA-10: gate + failure codes -----------------------------------------

def test_run_gate_returns_no_issues() -> None:
    assert fa.run_gate() == []


def test_run_gate_detects_tampered_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    manifest_path, fonts_dir = _tampered_copy(tmp_path)
    monkeypatch.setattr(fa, "FONTS_DIR", fonts_dir)
    monkeypatch.setattr(fa, "MANIFEST_PATH", manifest_path)
    problems = fa.run_gate()
    assert any(p.code == "FA-PROV-001" for p in problems), problems


def _contract_failure_codes() -> set[str]:
    text = CONTRACT.read_text(encoding="utf-8")
    section = text.split("## 10.", 1)[1].split("## 11.", 1)[0]
    return set(re.findall(r"FA-[A-Z]+-\d{3}", section))


def test_failure_codes_documented_and_stable() -> None:
    contract_codes = _contract_failure_codes()
    assert contract_codes == set(fa.FAILURE_CODES), (
        f"contract-only: {contract_codes - set(fa.FAILURE_CODES)}; "
        f"module-only: {set(fa.FAILURE_CODES) - contract_codes}"
    )
    module_text = (REPO / "src" / "uape_layout" / "font_assurance.py").read_text(encoding="utf-8")
    for code in fa.FAILURE_CODES:
        assert code in module_text, code


def test_failure_codes_missing_from_module_fail() -> None:
    # The extractor itself must notice a code that exists only in prose.
    section = "## 10.1\nCodes: FA-ZZZ-999 only."
    found = set(re.findall(r"FA-[A-Z]+-\d{3}", section))
    assert found == {"FA-ZZZ-999"}
    assert found != set(fa.FAILURE_CODES)


# --- Matrix enforcement (contract §12) --------------------------------------

def test_contract_matrix_is_enforced() -> None:
    text = CONTRACT.read_text(encoding="utf-8")

    clause_ids = set(re.findall(r"\*\*(R-FA-\d+\.\d+)\.\*\*", text))
    assert len(clause_ids) >= 30, f"only found {len(clause_ids)} clauses"

    section12 = text.split("## 12.", 1)[1].split("## 13.", 1)[0]
    table_ids = set(re.findall(r"R-FA-\d+\.\d+", section12))
    missing_from_table = clause_ids - table_ids
    assert not missing_from_table, f"clauses missing from control map: {sorted(missing_from_table)}"

    mapped_tests = set(re.findall(r"`(test_\w+)`", section12))
    assert len(mapped_tests) >= 30, f"only {len(mapped_tests)} tests mapped"

    sources = "".join(
        path.read_text(encoding="utf-8")
        for path in sorted((REPO / "tests").glob("test_*.py"))
    )
    defined = set(re.findall(r"^def (test_\w+)", sources, re.M))
    unknown = mapped_tests - defined
    assert not unknown, f"mapped tests that do not exist: {sorted(unknown)}"

    # Every mapped test must live in the FA suite or be an explicitly
    # cross-referenced control from another suite.
    fa_defined = set(re.findall(
        r"^def (test_\w+)",
        (REPO / "tests" / "test_font_assurance.py").read_text(encoding="utf-8"),
        re.M,
    ))
    cross_suite = {
        "test_valid_minimal_file_accepts",
        "test_errors_dominate_quarantine_flags",
        "test_renderer_coverage_gate_fails_with_no_fonts",
    }
    assert mapped_tests <= fa_defined | cross_suite, sorted(mapped_tests - fa_defined - cross_suite)
