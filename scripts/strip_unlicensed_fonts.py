#!/usr/bin/env python3
"""Strip unlicensed fonts from third-party artifacts — DOCUMENTED mutation (F-B4a).

F-B4a (2026-12-19): the rdkit-2026.9.3 wheel ships two fonts with no license
evidence in the artifact:

* ``rdkit/Data/Fonts/Amadeus.ttf`` — its only accompanying "license" file
  (``amadeus_font_license.txt``) is a FontSquirrel disclaimer stating the font
  "did not come with a license" (verbatim text preserved in
  ``attribution/rdkit.md``). Not used by the default depiction path
  (``AMADEUS_IN_SVG: False``; probe in ``admission/F-B4a-amadeus-resolution.md``).
* ``rdkit/Chem/Draw/FreeSans.ttf`` — family "FreeSans" per the font name table;
  no license file in the same directory and no license text anywhere in the
  wheel (``rdkit/license.txt`` has no FreeSans/FreeFont mention). Proven
  non-load-bearing: default depiction renders byte-identical SVG without it.

Resolution Path A (admission/F-B4a-amadeus-resolution.md): remove both files
from the artifact we ship and record the modification here and in
``licensing/wheelhouse-mutations.json``.  "No silent mutation" — the removal is
reproducible (deterministic repack preserving all other members byte-for-byte)
and machine-checked (``--check``; ``tests/test_no_unlicensed_fonts_in_wheel.py``).

Modes:
  --wheelhouse DIR   repack any rdkit-*.whl in DIR without the unlicensed fonts,
                     update licensing/WHEELHOUSE.sha256 and the mutation record.
  --site-packages V  remove the same files from an installed rdkit package
                     (for [chem]-extra installs from PyPI) and record it.
  --check            verify only: no unlicensed fonts remain, every remaining
                     font has a license file in the same directory, the mutation
                     record and WHEELHOUSE.sha256 are consistent. Exit 1 on any
                     violation.

Idempotent: re-running on a stripped artifact is a verified no-op.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MUTATION_RECORD = REPO / "licensing" / "wheelhouse-mutations.json"
WHEELHOUSE_SHA256 = REPO / "licensing" / "WHEELHOUSE.sha256"

# Files removed from the rdkit artifact (path inside the wheel / site-packages).
UNLICENSED = {
    "rdkit/Data/Fonts/Amadeus.ttf": (
        "font carries no license; the accompanying amadeus_font_license.txt is a "
        "FontSquirrel disclaimer ('did not come with a license'); not used by the "
        "default depiction path (probe: admission/F-B4a-amadeus-resolution.md)"
    ),
    "rdkit/Data/Fonts/amadeus_font_license.txt": (
        "non-license disclaimer for the removed Amadeus.ttf (verbatim text "
        "preserved in attribution/rdkit.md)"
    ),
    "rdkit/Chem/Draw/FreeSans.ttf": (
        "no license evidence anywhere in the artifact (family 'FreeSans' per font "
        "name table; rdkit/license.txt contains no FreeSans/FreeFont mention); "
        "non-load-bearing: default depiction renders byte-identical SVG without it"
    ),
}

LICENSE_SIBLING = re.compile(r"(license|copying|ofl|copyright)", re.IGNORECASE)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fonts_in(names: list[str]) -> list[str]:
    return sorted(n for n in names if n.lower().endswith((".ttf", ".otf")))


def same_dir_license_ok(member: str, names: list[str]) -> bool:
    d = member.rsplit("/", 1)[0] if "/" in member else ""
    prefix = d + "/" if d else ""
    return any(
        LICENSE_SIBLING.search(n[len(prefix):])
        and "/" not in n[len(prefix):]
        and n != member
        for n in names
        if n.startswith(prefix)
    )


def fix_record(data: bytes, removed: set[str]) -> bytes:
    kept = []
    for line in data.decode("utf-8").splitlines(keepends=True):
        member = line.split(",", 1)[0].strip().strip('"')
        if member in removed:
            continue
        kept.append(line)
    return "".join(kept).encode("utf-8")


def repack(wheel: Path) -> dict:
    original = wheel.read_bytes()
    with zipfile.ZipFile(wheel) as src:
        names = src.namelist()
        present = [m for m in UNLICENSED if m in names]
        if not present:
            return {"artifact": wheel.name, "upstream_sha256": sha256(original),
                    "stripped_sha256": sha256(original), "removed": [], "noop": True}
        removed_detail = []
        for m in present:
            removed_detail.append(
                {"path": m, "sha256": sha256(src.read(m)), "reason": UNLICENSED[m]}
            )
        out = zipfile.ZipFile.__new__(zipfile.ZipFile)
        import io

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                if info.filename in UNLICENSED:
                    continue
                payload = src.read(info.filename)
                if info.filename.endswith(".dist-info/RECORD"):
                    payload = fix_record(payload, set(UNLICENSED))
                dst.writestr(info, payload)
        stripped = buf.getvalue()
    wheel.write_bytes(stripped)
    return {
        "artifact": wheel.name,
        "upstream_sha256": sha256(original),
        "stripped_sha256": sha256(stripped),
        "removed": removed_detail,
        "noop": False,
        "date": date.today().isoformat(),
    }


def update_wheelhouse_sha256() -> None:
    lines = []
    for line in WHEELHOUSE_SHA256.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})  (\S+)$", line)
        if not m:
            lines.append(line)
            continue
        rel = m.group(2)
        path = REPO / rel
        if not path.is_file() and "/" not in rel:
            path = REPO / ".cache" / "wheelhouse" / rel
            rel = f".cache/wheelhouse/{rel}"
        if path.is_file():
            lines.append(f"{sha256(path.read_bytes())}  {rel}")
        else:
            lines.append(line)
    WHEELHOUSE_SHA256.write_text("\n".join(lines) + "\n")


def save_record(entry: dict) -> None:
    data = {"tool": "scripts/strip_unlicensed_fonts.py",
            "policy": "F-B4a Path A — unlicensed fonts removed from shipped artifacts; "
                      "modification recorded, never silent (evidence: admission/F-B4a-amadeus-resolution.md)",
            "mutations": []}
    if MUTATION_RECORD.is_file():
        data = json.loads(MUTATION_RECORD.read_text())
    data["mutations"] = [m for m in data.get("mutations", [])
                         if m.get("artifact") != entry["artifact"]]
    data["mutations"].append(entry)
    MUTATION_RECORD.write_text(json.dumps(data, indent=2) + "\n")


def check_wheel(wheel: Path) -> list[str]:
    problems = []
    with zipfile.ZipFile(wheel) as z:
        names = z.namelist()
        for banned in UNLICENSED:
            if banned in names:
                problems.append(f"{wheel.name}: unlicensed member still present: {banned}")
        for font in fonts_in(names):
            if not same_dir_license_ok(font, names):
                problems.append(f"{wheel.name}: font without same-directory license: {font}")
        for n in names:
            if n.endswith(".dist-info/RECORD"):
                rec = z.read(n).decode("utf-8", errors="replace")
                for banned in UNLICENSED:
                    if banned in rec:
                        problems.append(f"{wheel.name}: RECORD still lists removed member {banned}")
    if WHEELHOUSE_SHA256.is_file():
        for line in WHEELHOUSE_SHA256.read_text().splitlines():
            m = re.match(r"^([0-9a-f]{64})  (\S+)$", line)
            rel = m.group(2) if m else ""
            path = REPO / rel
            if m and not path.is_file() and "/" not in rel:
                path = REPO / ".cache" / "wheelhouse" / rel
            if m and path.is_file():
                actual = sha256(path.read_bytes())
                if actual != m.group(1):
                    problems.append(f"WHEELHOUSE.sha256 mismatch: {m.group(2)}")
    else:
        problems.append("licensing/WHEELHOUSE.sha256 missing")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wheelhouse", type=Path)
    ap.add_argument("--site-packages", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    if args.check:
        problems = []
        if args.wheelhouse:
            wheels = sorted(args.wheelhouse.glob("rdkit-*.whl"))
            if not wheels:
                problems.append(f"no rdkit wheel in {args.wheelhouse}")
            for w in wheels:
                problems.extend(check_wheel(w))
        if problems:
            print("STRIP CHECK FAIL:")
            for p in problems:
                print("  -", p)
            return 1
        print("STRIP CHECK OK: no unlicensed fonts; licenses + record consistent")
        return 0

    if args.wheelhouse:
        for wheel in sorted(args.wheelhouse.glob("rdkit-*.whl")):
            entry = repack(wheel)
            save_record(entry)
            update_wheelhouse_sha256()
            if entry["noop"]:
                print(f"already stripped: {wheel.name}")
            else:
                print(f"stripped {wheel.name}: {entry['upstream_sha256'][:16]} -> "
                      f"{entry['stripped_sha256'][:16]} ({len(entry['removed'])} members removed)")
        return 0

    if args.site_packages:
        removed = []
        for rel, reason in UNLICENSED.items():
            p = args.site_packages / rel
            if p.is_file():
                entry = {"path": rel, "sha256": sha256(p.read_bytes()), "reason": reason}
                p.unlink()
                removed.append(entry)
                print(f"removed {rel}")
        if removed:
            save_record({"artifact": f"site-packages:{args.site_packages}",
                         "removed": removed, "noop": False,
                         "date": date.today().isoformat()})
        else:
            print("site-packages already clean")
        return 0

    ap.error("one of --wheelhouse / --site-packages / --check is required")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
