"""Shipped-artifact font licensing gate (F-B4a, 2026-12-19).

Asserts that the artifacts UAPE ships contain no font without license evidence
in the same directory — and specifically no ``Amadeus.ttf``:

* the wheelhouse ``rdkit-*.whl`` (the dependency artifact the release installs
  from; strip policy + record: ``scripts/strip_unlicensed_fonts.py`` and
  ``licensing/wheelhouse-mutations.json``);
* the UAPE wheel's bundled ``fonts/`` set (data-files in ``pyproject.toml``).

Also pins the reproducibility record: the wheelhouse hash must match
``licensing/WHEELHOUSE.sha256``, and the mutation record must name the removed
members with their hashes.  The release gate re-checks the same policy at
release time; this test pins it in the regular suite.
"""

import re
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STRIP_TOOL = REPO / "scripts" / "strip_unlicensed_fonts.py"
WHEELHOUSE = REPO / ".cache" / "wheelhouse"
MUTATION_RECORD = REPO / "licensing" / "wheelhouse-mutations.json"
WHEELHOUSE_SHA256 = REPO / "licensing" / "WHEELHOUSE.sha256"

LICENSE_SIBLING = re.compile(r"(license|copying|ofl|copyright)", re.IGNORECASE)
BANNED = ("Amadeus.ttf", "amadeus_font_license.txt", "FreeSans.ttf")


def _wheelhouse_wheels() -> list[Path]:
    return sorted(WHEELHOUSE.glob("rdkit-*.whl"))


def test_wheelhouse_rdkit_wheel_has_no_unlicensed_fonts() -> None:
    wheels = _wheelhouse_wheels()
    if not wheels:
        import pytest

        pytest.skip("wheelhouse not provisioned (release gate runs the authoritative check)")
    res = subprocess.run(
        [sys.executable, str(STRIP_TOOL), "--check", "--wheelhouse", str(WHEELHOUSE)],
        capture_output=True, text=True, timeout=120,
    )
    assert res.returncode == 0, f"strip check failed:\n{res.stdout}\n{res.stderr}"
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as z:
            names = z.namelist()
            for banned in BANNED:
                assert not any(n.endswith(banned) for n in names), (
                    f"{wheel.name} still ships {banned}"
                )
            fonts = [n for n in names if n.lower().endswith((".ttf", ".otf"))]
            assert fonts, f"{wheel.name} ships no fonts at all (unexpected for rdkit)"
            for font in fonts:
                d = font.rsplit("/", 1)[0] if "/" in font else ""
                prefix = d + "/" if d else ""
                covered = any(
                    LICENSE_SIBLING.search(n[len(prefix):]) and "/" not in n[len(prefix):]
                    for n in names
                    if n.startswith(prefix) and n != font
                )
                assert covered, f"{wheel.name}: font without same-dir license: {font}"


def test_uape_shipped_fonts_have_same_dir_licenses() -> None:
    fonts_dir = REPO / "fonts"
    fonts = sorted(fonts_dir.glob("*.ttf")) + sorted(fonts_dir.glob("*.otf"))
    assert fonts, "fonts/ dir missing"
    for f in fonts:
        siblings = [p.name for p in fonts_dir.iterdir() if p.is_file() and p != f]
        assert any(LICENSE_SIBLING.search(s) for s in siblings), (
            f"fonts/{f.name} has no license file in the same directory"
        )
    # the shipped set (pyproject data-files) must carry the license files too
    toml = (REPO / "pyproject.toml").read_text()
    for lic in ("fonts/OFL.txt", "fonts/OFL-TiroTelugu.txt"):
        assert lic in toml, f"pyproject data-files must ship {lic}"


def test_strip_record_and_wheelhouse_hashes_are_consistent() -> None:
    wheels = _wheelhouse_wheels()
    if not wheels:
        import pytest

        pytest.skip("wheelhouse not provisioned")
    import json

    assert MUTATION_RECORD.is_file(), "licensing/wheelhouse-mutations.json missing"
    data = json.loads(MUTATION_RECORD.read_text())
    wheel_entries = [m for m in data["mutations"] if m["artifact"].endswith(".whl")]
    assert wheel_entries, "no wheel mutation recorded"
    entry = wheel_entries[-1]
    assert entry["upstream_sha256"] == (
        "e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef"
    ), f"unexpected upstream hash in record: {entry['upstream_sha256']}"
    removed = {r["path"] for r in entry["removed"]}
    assert removed == {
        "rdkit/Data/Fonts/Amadeus.ttf",
        "rdkit/Data/Fonts/amadeus_font_license.txt",
        "rdkit/Chem/Draw/FreeSans.ttf",
    }, f"unexpected removed set: {removed}"
    import hashlib

    actual = hashlib.sha256(wheels[0].read_bytes()).hexdigest()
    assert actual == entry["stripped_sha256"], (
        f"wheelhouse wheel hash {actual} != recorded stripped hash {entry['stripped_sha256']}"
    )
    # WHEELHOUSE.sha256 must pin the actual wheelhouse contents
    for line in WHEELHOUSE_SHA256.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})  (\S+)$", line)
        if not m:
            continue
        p = REPO / m.group(2)
        if p.is_file():
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            assert digest == m.group(1), f"WHEELHOUSE.sha256 mismatch for {m.group(2)}"
