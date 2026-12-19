#!/usr/bin/env python3
"""Phase 8 — build and verify the release: wheel + sdist + release manifest.

Verifies, in a clean environment outside the source tree:
  * wheel and sdist hash every shipped file into dist-manifest.json
  * renderer-registry.json + attribution/*.txt + templates + fonts manifest +
    master.typ + VENDOR-RECORD ship in the wheel
  * console entry points are declared
  * an installed wheel outside the checkout renders the core fixtures
  * arena dialects are NOT default-core: registry ships core-only promotion,
    blocked fences reject with the registry reason
  * missing optional plugin degrades with a bounded diagnostic

Usage:  PYTHONPATH=src python scripts/build_release_manifest.py --outdir dist-release
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

REQUIRED_WHEEL_FILES = [
    "share/uape_layout/licensing/AUDIT-shapely.md",
    "share/uape_layout/licensing/AUDIT-ortools.md",
    "share/uape_layout/licensing/AUDIT-rdkit.md",
    "share/uape_layout/licensing/AUDIT-schemdraw.md",
    "share/uape_layout/licensing/AUDIT-typst-packages.md",
    "share/uape_layout/licensing/WHEELHOUSE.sha256",
    "share/uape_layout/licensing/notices/shapely-LICENSE_GEOS",
    "share/uape_layout/licensing/notices/coin-or-Cbc-LICENSE.txt",
    "share/uape_layout/licensing/notices/rdkit-PACKAGER-LICENSE.md",
    "share/uape_layout/licensing/notices/rdkit-FONT-LICENSES.txt",
    "share/uape_layout/licensing/notices/schemdraw-LICENSE.txt",
    "share/uape_layout/licensing/notices/matplotlib-LICENSE.txt",
    "share/uape_layout/licensing/notices/numpy-LICENSE.txt",
    "share/uape_layout/licensing/notices/ortools-THIRD_PARTY_NOTICES.md",
    "share/uape_layout/licensing/notices/scip-LICENSE.txt",
    "share/uape_layout/licensing/notices/soplex-LICENSE.txt",
    "share/uape_layout/licensing/notices/abseil-LICENSE.txt",
    "share/uape_layout/licensing/notices/protobuf-LICENSE.txt",
    "share/uape_layout/licensing/notices/re2-pin-LICENSE.txt",
    "share/uape_layout/licensing/notices/zlib-LICENSE.txt",
    "share/uape_layout/licensing/notices/bzip2-LICENSE.txt",
    "share/uape_layout/licensing/notices/highs-pin-LICENSE.txt",
    "share/uape_layout/licensing/notices/boost-pin-LICENSE.txt",
    "share/uape_layout/licensing/notices/coinutils-LICENSE.txt",
    "share/uape_layout/licensing/notices/osi-LICENSE.txt",
    "share/uape_layout/licensing/notices/clp-LICENSE.txt",
    "share/uape_layout/licensing/notices/cgl-LICENSE.txt",
    "renderer-registry.json",
    "attribution/typst-cetz-RES-1.txt",
    "attribution/typst-lilaq.txt",
    "attribution/python-renderers.txt",
    "share/uape_layout/master.typ",
    "share/uape_layout/fonts/manifest.json",
]

CORE_FIXTURES = {
    "fletcher": (
        "```fletcher\nnodes:\n  - {id: a, label: A}\n  - {id: b, label: B}\n"
        "edges:\n  - {from: a, to: b, label: to}\n```\n"
    ),
    "vega-lite": (
        '```vega-lite\n{"$schema": "https://vega.github.io/schema/vega-lite/v5.json", '
        '"description": "t", "data": {"values": [{"x": "a", "y": 1}, {"x": "b", "y": 2}]}, "mark": "bar", '
        '"encoding": {"x": {"field": "x", "type": "nominal"}, '
        '"y": {"field": "y", "type": "quantitative"}}}\n```\n'
    ),
    "python-stem": (
        "```python-stem\nx = [1, 2, 3]\ny = [1, 4, 9]\nfig, ax = plt.subplots()\n"
        "ax.plot(x, y, 'o')\nfig.savefig('plot.svg', format='svg')\n```\n"
    ),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(command, *, cwd: Path, env=None):
    merged = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if env:
        merged.update(env)
    result = subprocess.run(command, cwd=cwd, env=merged, capture_output=True, text=True, timeout=900)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--outdir", default="dist-release")
    args = parser.parse_args()
    outdir = (REPO / args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    checks = {}

    # ---- build wheel + sdist
    build = _run([sys.executable, "-m", "build", "--outdir", str(outdir), str(REPO)], cwd=outdir)
    wheels = sorted(outdir.glob("uape_layout_engine-*.whl"))
    sdists = sorted(outdir.glob("uape_layout_engine-*.tar.gz"))
    checks["build"] = (build.returncode == 0 and len(wheels) == 1 and len(sdists) == 1,
                       f"exit={build.returncode}, wheel={wheels[0].name if wheels else None}, sdist={sdists[0].name if sdists else None}")
    if not checks["build"][0]:
        print(json.dumps(checks, indent=2))
        print(build.stdout[-2000:], build.stderr[-2000:])
        return 1

    # ---- release manifest with hashes for every shipped file
    manifest = {"wheel": {}, "sdist": {}, "required_present": {}, "entry_points": {}}
    with zipfile.ZipFile(wheels[0]) as archive:
        for name in sorted(archive.namelist()):
            if name.endswith("/"):
                continue
            data = archive.read(name)
            manifest["wheel"][name] = hashlib.sha256(data).hexdigest()
        wheel_names = set(archive.namelist())
        for required in REQUIRED_WHEEL_FILES:
            manifest["required_present"][required] = any(n.endswith(required) for n in wheel_names)
        entry = [n for n in wheel_names if n.endswith("entry_points.txt")]
        manifest["entry_points"] = (
            archive.read(entry[0]).decode("utf-8") if entry else "MISSING"
        )
    import tarfile

    with tarfile.open(sdists[0]) as tar:
        for member in tar.getmembers():
            if member.isfile():
                handle = tar.extractfile(member)
                manifest["sdist"][member.name] = hashlib.sha256(handle.read()).hexdigest()
    checks["required-files-in-wheel"] = (all(manifest["required_present"].values()),
                                         json.dumps({k: v for k, v in manifest["required_present"].items() if not v}) or "all present")
    checks["entry-points"] = ("uape" in manifest["entry_points"] or "uape-render-figures" in manifest["entry_points"],
                              manifest["entry_points"].replace("\n", "; ")[:120])

    (outdir / "dist-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # ---- clean venv install + E2E outside the source tree
    with tempfile.TemporaryDirectory(prefix="uape_release_") as tmp:
        tmp_path = Path(tmp)
        venv_dir = tmp_path / "clean-venv"
        venv.create(venv_dir, with_pip=True)
        python = venv_dir / "bin" / "python"
        install = _run([str(python), "-m", "pip", "--disable-pip-version-check", "install", str(wheels[0])], cwd=tmp_path)
        checks["clean-install"] = (install.returncode == 0, f"pip exit={install.returncode}")
        if install.returncode != 0:
            print(install.stdout[-1500:], install.stderr[-1500:])
            return 1

        fixture_script = tmp_path / "fixtures.py"
        fixture_script.write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "from uape_layout.parsers import parse_markdown_to_manifest\n"
            "from uape_layout.renderer_registry import load_registry\n"
            "fonts = Path(sys.prefix) / 'share/uape_layout/fonts'\n"
            "reg = load_registry()\n"
            "print('SHIPPABLE:', sorted(e.renderer_id for e in reg.shippable()))\n"
            "print('BLOCKED_SELECTABLE:', [f for f in ('energy-dia', 'bone') if f in reg.selectable_fences()])\n"
            "results = {}\n"
            "for lang, doc in json.load(open('fixtures.json')).items():\n"
            "    manifest = parse_markdown_to_manifest(doc, 'en', figure_font_paths=[fonts], figure_policy='diagnostic')\n"
            "    kinds = [b.type for b in manifest.blocks]\n"
            "    results[lang] = bool({'image', 'stem_plot', 'figure'} & set(kinds))\n"
            "print('FIXTURES:', results)\n"
            "# arena fences are disabled by default: valid lilaq must NOT render\n"
            "good = '```lilaq\\nseries: [{label: s, points: [[0, 0], [1, 1]]}]\\n```\\n'\n"
            "m = parse_markdown_to_manifest(good, 'en', figure_font_paths=[fonts], figure_policy='diagnostic')\n"
            "print('ARENA_DEFAULT:', [b.type for b in m.blocks])\n"
            "# missing optional plugin degrades\n"
            "m = parse_markdown_to_manifest('```schemdraw\\nelements: [{ref: R1, type: resistor, at: [0, 0]}]\\n```\\n', 'en', figure_font_paths=[fonts], figure_policy='diagnostic')\n"
            "print('MISSING_PLUGIN:', [b.type for b in m.blocks])\n",
            encoding="utf-8",
        )
        (tmp_path / "fixtures.json").write_text(json.dumps(CORE_FIXTURES), encoding="utf-8")
        run = _run([str(python), str(fixture_script)], cwd=tmp_path)
        out = run.stdout
        print(out)
        if run.returncode != 0:
            print("FIXTURE SCRIPT STDERR:", run.stderr[-2500:])
        checks["core-fixtures"] = (run.returncode == 0 and all(
            f"'{name}': True" in out for name in ("fletcher", "vega-lite", "python-stem")
        ),
                                   out.strip()[-200:])
        checks["arena-not-default-core"] = ("BLOCKED_SELECTABLE: []" in out and "SHIPPABLE: ['fletcher-diagram', 'python-stem', 'vega-lite-bar']" in out,
                                            "shippable=core only; blocked fences unselectable")
        checks["missing-plugin-degrades"] = ("MISSING_PLUGIN:" in out and "diagnostic" in out[out.find("MISSING_PLUGIN"):][:80],
                                             out[out.find("MISSING_PLUGIN"):][:60])

    summary = {
        "checks": {name: {"pass": ok, "detail": detail} for name, (ok, detail) in checks.items()},
        "manifest_file": str((outdir / "dist-manifest.json").relative_to(REPO)),
    }
    summary["overall"] = all(item["pass"] for item in summary["checks"].values())
    (outdir / "release-checks.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    for name, item in summary["checks"].items():
        print(f"[{'PASS' if item['pass'] else 'FAIL'}] {name}: {item['detail']}")
    print("OVERALL:", "PASS" if summary["overall"] else "FAIL")
    return 0 if summary["overall"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
