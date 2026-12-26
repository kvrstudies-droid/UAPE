"""#36 (owner decision, 2026-12-26): UAPE is distributed under Apache-2.0.

Supersedes the earlier absence-only licence spot check (#53: "only checks
two words are absent") with positive, content-pinned assertions: the
canonical license text, the declared license in the packaging metadata, and
the third-party notice files that must travel with any distribution.
"""
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

LICENSE_MARKERS = (
    "Apache License",
    "Version 2.0, January 2004",
    "http://www.apache.org/licenses/",
    "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION",
    "APPENDIX: How to apply the Apache License to your work",
)

REQUIRED_THIRD_PARTY_NOTICES = (
    # fonts (OFL-1.1) ship with the wheel (pyproject data-files)
    "fonts/OFL.txt",
    "fonts/OFL-TiroTelugu.txt",
    # LGPL-2.1 GEOS inside shapely — conditions + evidence must be stated
    "licensing/B5-geos-lgpl-conditions.md",
    "licensing/B5-geos-lgpl-evidence.md",
    "licensing/notices/shapely-LICENSE_GEOS",
    # EPL COIN-OR inside ortools
    "licensing/B1-coin-or-epl-version.md",
    "licensing/B3-ortools-third-party-notices.md",
    "licensing/notices/coin-or-Cbc-LICENSE.txt",
    # vendored Typst packages + Python renderer attribution
    "licensing/AUDIT-typst-packages.md",
    "attribution/typst-lilaq.txt",
    "attribution/python-renderers.txt",
)


def test_license_file_is_canonical_apache_2() -> None:
    text = (REPO / "LICENSE").read_text(encoding="utf-8")
    for marker in LICENSE_MARKERS:
        assert marker in text, f"LICENSE is missing the canonical marker {marker!r}"


def test_pyproject_declares_the_license_file() -> None:
    data = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["license"] == {"file": "LICENSE"}


def test_required_third_party_notices_exist() -> None:
    for rel in REQUIRED_THIRD_PARTY_NOTICES:
        assert (REPO / rel).is_file(), f"{rel} must ship with the distribution"
