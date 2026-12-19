#!/usr/bin/env python3
"""Provision and verify the vendored Typst package snapshot.

Single source of truth: ``vendor_typst_packages/`` (tracked in git, with
``VENDOR-RECORD.json`` holding per-file SHA-256 evidence).  This script

1. verifies every vendored file against the record (fail-closed), and
2. provisions the two runtime locations that Typst resolves offline:

   * ``vendored_packages/preview/<name>/<version>/`` — the explicit
     ``package_path`` used by the figure/markdown test harness, and
   * ``$XDG_CACHE_HOME/typst/packages/preview/<name>/<version>/`` — the
     default Typst package cache used by compiles with no explicit path
     (BUILD.md §6 "registry-by-git" offline provisioning).

The ``preview/`` namespace directory is mandatory in both layouts (BUILD.md
§6 trap).  No network access is used or required.

Usage:
    python scripts/provision_typst_packages.py verify     # hash check only
    python scripts/provision_typst_packages.py provision  # verify + copy
    python scripts/provision_typst_packages.py record     # regenerate record
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VENDOR_ROOT = REPO_ROOT / "vendor_typst_packages"
RECORD_PATH = VENDOR_ROOT / "VENDOR-RECORD.json"

# Provenance of the snapshot (typst/packages registry mirror tip; matches the
# registry pin recorded in evidence/adr-0013).
REGISTRY_REPOSITORY = "https://github.com/typst/packages"
REGISTRY_COMMIT = "fad4d9917ceb94e5633fd6e0816c8159b760d31b"
REGISTRY_COMMIT_DATE = "2026-12-18T10:08:14+01:00"
SNAPSHOT_DATE = "2026-12-19"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_package_dirs() -> list[Path]:
    preview = VENDOR_ROOT / "preview"
    if not preview.is_dir():
        raise SystemExit(f"missing vendored snapshot: {preview}")
    return sorted(
        p for p in preview.glob("*/*") if p.is_dir() and (p / "typst.toml").is_file()
    )


def _parse_typst_toml(path: Path) -> dict:
    """Tiny regex-based reader for the flat keys this record needs.

    The full typst.toml files stay authoritative in the snapshot; this avoids
    adding a TOML dependency just for the provenance record.
    """
    text = path.read_text(encoding="utf-8")
    out: dict = {}
    for key in ("name", "version", "entrypoint", "license", "repository"):
        match = re.search(rf'^{key}\s*=\s*"([^"]*)"', text, re.MULTILINE)
        if match:
            out[key] = match.group(1)
    return out


def build_record() -> dict:
    packages = []
    for pkg_dir in _iter_package_dirs():
        meta = _parse_typst_toml(pkg_dir / "typst.toml")
        license_file = None
        for candidate in sorted(pkg_dir.glob("LICENSE*")):
            license_file = candidate.name
            break
        files = {}
        for file in sorted(pkg_dir.rglob("*")):
            if file.is_file():
                files[str(file.relative_to(pkg_dir)).replace(os.sep, "/")] = _sha256(file)
        tree = hashlib.sha256(
            "\n".join(f"{name} {digest}" for name, digest in sorted(files.items())).encode()
        ).hexdigest()
        packages.append(
            {
                "name": meta.get("name"),
                "version": meta.get("version"),
                "license": meta.get("license"),
                "license_file": license_file,
                "repository": meta.get("repository"),
                "entrypoint": meta.get("entrypoint"),
                "tree_sha256": tree,
                "files": files,
            }
        )
    return {
        "schema_version": "1.0.0",
        "snapshot_date": SNAPSHOT_DATE,
        "registry_repository": REGISTRY_REPOSITORY,
        "registry_commit": REGISTRY_COMMIT,
        "registry_commit_date": REGISTRY_COMMIT_DATE,
        "layout": "preview/<name>/<version>/ (namespace directory mandatory)",
        "packages": packages,
    }


def verify() -> dict:
    if not RECORD_PATH.is_file():
        raise SystemExit(f"missing vendor record: {RECORD_PATH} (run 'record' first)")
    record = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    problems = []
    seen = set()
    for pkg in record["packages"]:
        pkg_dir = VENDOR_ROOT / "preview" / pkg["name"] / pkg["version"]
        seen.add((pkg["name"], pkg["version"]))
        if not pkg_dir.is_dir():
            problems.append(f"missing package dir {pkg_dir}")
            continue
        for name, digest in pkg["files"].items():
            file = pkg_dir / name
            if not file.is_file():
                problems.append(f"missing file {pkg['name']}/{pkg['version']}/{name}")
            elif _sha256(file) != digest:
                problems.append(f"hash mismatch {pkg['name']}/{pkg['version']}/{name}")
    for pkg_dir in _iter_package_dirs():
        key = (pkg_dir.parent.name, pkg_dir.name)
        if key not in seen:
            problems.append(f"unrecorded package {key[0]}/{key[1]} (run 'record')")
    if problems:
        raise SystemExit("vendor record verification FAILED:\n  " + "\n  ".join(problems))
    return record


def provision(record: dict) -> None:
    cache_home = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    targets = [REPO_ROOT / "vendored_packages", cache_home / "typst" / "packages"]
    for pkg in record["packages"]:
        src = VENDOR_ROOT / "preview" / pkg["name"] / pkg["version"]
        for target in targets:
            dst = target / "preview" / pkg["name"] / pkg["version"]
            if dst.exists():
                shutil.rmtree(dst)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst)
        print(f"provisioned {pkg['name']} {pkg['version']} ({pkg['license']})")
    for target in targets:
        preview = target / "preview"
        print(f"layout OK: {preview} ({len(list(preview.glob('*/*')))} packages)")


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else "provision"
    if mode == "record":
        record = build_record()
        RECORD_PATH.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {RECORD_PATH} ({len(record['packages'])} packages)")
        return 0
    record = verify()
    print(f"vendor record verified ({len(record['packages'])} packages)")
    if mode == "provision":
        provision(record)
        return 0
    if mode == "verify":
        return 0
    raise SystemExit(f"unknown mode {mode!r}; use verify | provision | record")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
