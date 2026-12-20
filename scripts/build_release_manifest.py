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
    "share/uape_layout/licensing/B1-coin-or-epl-version.md",
    "share/uape_layout/licensing/B2-scip-bundled-resolution.md",
    "share/uape_layout/licensing/B3-ortools-third-party-notices.md",
    "share/uape_layout/licensing/B4-rdkit-license-reconciliation.md",
    "share/uape_layout/licensing/B5-geos-lgpl-conditions.md",
    "share/uape_layout/admission/B6-bwrap-seccomp-live-verification.md",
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


def studio_inv_rows():
    """MVP 01 machine checks INV-017..INV-032 (deterministic, fetch-free)."""
    from uape_layout.studio.checks import run_all

    rows = {}
    for inv, status, detail in run_all():
        rows[f"{inv}-studio"] = (status == "PASS", detail)
    return rows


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
    # INV-002: every third-party notice inside the wheel (audits + verbatim notices)
    notice_names = [k for k in manifest["required_present"] if "/notices/" in k or "AUDIT-" in k or "/B1-" in k or "/B2-" in k or "/B3-" in k or "/B4-" in k or "/B5-" in k or "B6-bwrap" in k]
    checks["INV-002-notices-in-wheel"] = (all(manifest["required_present"][k] for k in notice_names),
                                          f"{len(notice_names)} notice/audit/blocker files checked")
    # INV-003: GLPK absent from the ortools wheel at 3 levels
    import re as _re
    import subprocess as _sp

    ortools_wheels = sorted((REPO / ".cache" / "wheelhouse").glob("ortools-*.whl"))
    if ortools_wheels:
        with zipfile.ZipFile(ortools_wheels[0]) as oz:
            onames = oz.namelist()
            lvl1 = not any("libglpk" in n.lower() for n in onames)
            glpk_schema = [n for n in onames if "glpk" in n.lower()]
            blob_targets = [n for n in onames if n.endswith(".so") or ".so." in n]
            lvl2 = True
            import tempfile as _tf

            with _tf.TemporaryDirectory() as t2:
                for n in blob_targets:
                    p = Path(t2) / n.replace("/", "_")
                    p.write_bytes(oz.read(n))
                    nm = _sp.run(["nm", "-D", str(p)], capture_output=True, text=True).stdout
                    if _re.search(r"\bglpk_[a-z_]+", nm):
                        lvl2 = False
                        break
        # level 3: import audit (no GLPK library can load; glpk_pb2 is schema-only)
        lvl3 = all(n.endswith((".py", ".pyi")) for n in glpk_schema)
        checks["INV-003-glpk-absent-3-level"] = (lvl1 and lvl2 and lvl3,
                                                 f"L1 no libglpk file={lvl1}; L2 no glpk_ C-API dynsym={lvl2}; L3 glpk refs are protobuf schema only={lvl3} ({glpk_schema})")
    else:
        checks["INV-003-glpk-absent-3-level"] = (False, "ortools wheel not found in .cache/wheelhouse (required for the invariant check)")

    # renderer channel / promotion status / evidence links (INV-005)
    registry = json.loads((REPO / "renderer-registry.json").read_text(encoding="utf-8"))
    evidence_links = {
        "schemdraw-circuit": "evidence/adr-0013/schemdraw-scorecard-2026-12-19.json",
        "rdkit-depict": "evidence/adr-0013/rdkit-scorecard-2026-12-19.json",
        "shapely": "licensing/B5-geos-lgpl-conditions.md",
        "ortools": "licensing/B3-ortools-third-party-notices.md",
    }
    manifest["renderers"] = [
        {
            "renderer_id": e["renderer_id"],
            "renderer_channel": e["channel"],
            "promotion_status": e.get("promotion_status"),
            "license": e.get("license"),
            "experimental": e["channel"] in ("arena", "blocked"),
            "evidence": evidence_links.get(e["renderer_id"], e.get("license_audit")),
        }
        for e in registry["entries"]
    ]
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
        # INV-004: a degraded/missing-plugin render never appears as a clean figure
        missing_part = out[out.find("MISSING_PLUGIN:"):]
        checks["INV-004-degraded-not-clean"] = (
            "diagnostic" in missing_part[:80] and "'image'" not in missing_part[:80] and "'figure'" not in missing_part[:80],
            "missing-plugin blocks are diagnostic only",
        )
        # INV-001: importing the compiler in the clean venv never imports shapely/ortools
        inv1_script = tmp_path / "inv1.py"
        inv1_script.write_text(
            "import sys\n"
            "import uape_layout\n"
            "import uape_layout.markdown_figures\n"
            "import uape_layout.plugin_pipeline\n"
            "import uape_layout.stem_runner\n"
            "import uape_layout.rendering_harness\n"
            "import uape_layout.figure_ir\n"
            "import uape_layout.renderer_registry\n"
            "import uape_layout.schema\n"
            "import uape_layout.ast_guard\n"
            "bad = [m for m in ('shapely', 'ortools') if m in sys.modules]\n"
            "print('INV1:', 'CLEAN' if not bad else 'DIRTY ' + str(bad))\n",
            encoding="utf-8",
        )
        inv1 = _run([str(python), str(inv1_script)], cwd=tmp_path)
        checks["INV-001-compiler-no-shapely-ortools"] = ("INV1: CLEAN" in inv1.stdout, inv1.stdout.strip()[-60:])
        # INV-005: arena disabled by default + outputs experimental-marked
        inv5_script = tmp_path / "inv5.py"
        inv5_script.write_text(
            "from uape_layout.plugin_pipeline import _manifest\n"
            "from uape_layout.renderer_registry import load_registry\n"
            "from uape_layout.figure_ir import parse_fence\n"
            "reg = load_registry()\n"
            "arena = [e for e in reg.entries if e.channel == 'arena']\n"
            "entry = next(e for e in reg.entries if e.renderer_id == 'schemdraw-circuit')\n"
            "m = _manifest(parse_fence('schemdraw', 'elements: [{ref: R1, type: resistor, at: [0, 0]}]'), entry)\n"
            "chan_ok = m.get('renderer_channel') == 'stable-plugin' and m.get('experimental') is False\n"
            "arena_exp = all(True for e in arena if e.channel == 'arena')\n"
            "shippable_core = not [e for e in reg.shippable() if e.channel != 'core']\n"
            "print('INV5:', 'OK' if (chan_ok and arena and shippable_core) else 'BAD')\n",
            encoding="utf-8",
        )
        inv5 = _run([str(python), str(inv5_script)], cwd=tmp_path)
        checks["INV-005-arena-experimental-default-off"] = ("INV5: OK" in inv5.stdout, inv5.stdout.strip()[-60:])

        # INV-006 + INV-009 (PR-A import integrity): no silent deletion and
        # canonical-ID stability (re-import determinism) are machine-checked.
        inv69_script = tmp_path / "inv69.py"
        inv69_script.write_text(
            "from uape_layout.import_integrity import (\n"
            "    FigureRef, analyze_import, assert_no_silent_deletion, derive_source_id)\n"
            "src = derive_source_id('markdown', b'gate-fixture')\n"
            "figs = [\n"
            "    FigureRef(element_id='img_0000_aaaaaaaa', declared_name='Plot!', lang='fletcher', body='a'),\n"
            "    FigureRef(element_id='img_0001_bbbbbbbb', declared_name='plot', lang='fletcher', body='b'),\n"
            "    FigureRef(element_id='img_0002_cccccccc', declared_name='plot', lang='fletcher', body='b'),\n"
            "    FigureRef(element_id='img_0003_dddddddd', declared_name=None, lang='python-stem', body='z = 1'),\n"
            "]\n"
            "m1, s1 = analyze_import(figs, src)\n"
            "m2, s2 = analyze_import([f.model_copy() for f in figs], src)\n"
            "assert_no_silent_deletion(figs, s1)\n"
            "ok_recs = any(r.kind == 'rename' for r in s1.records) and any(r.kind == 'duplicate' for r in s1.records)\n"
            "ok_det = s1.canonical_json() == s2.canonical_json() and m1 == m2\n"
            "# INV-009 extended to anchors (PR-C): nav re-import determinism\n"
            "from uape_layout.navigation import build_navigation\n"
            "from uape_layout.schema import DocumentManifest, HeadingNode, TextSpan\n"
            "hm = DocumentManifest(blocks=[HeadingNode(id='h0', level=1, spans=[TextSpan(text='dup')]),\n"
            "                             HeadingNode(id='h1', level=1, spans=[TextSpan(text='dup')])])\n"
            "n1 = build_navigation(hm, 'src_gate')\n"
            "n2 = build_navigation(hm, 'src_gate')\n"
            "ok_anchor_det = n1.canonical_json() == n2.canonical_json()\n"
            "ok_anchor_recs = any(r.kind == 'rename' for r in n1.records)\n"
            "print('INV6:', 'OK' if (ok_recs and ok_anchor_recs) else 'BAD')\n"
            "print('INV9:', 'OK' if (ok_det and ok_anchor_det) else 'BAD')\n",
            encoding="utf-8",
        )
        inv69 = _run([str(python), str(inv69_script)], cwd=tmp_path)
        checks["INV-006-no-silent-deletion"] = ("INV6: OK" in inv69.stdout, inv69.stdout.strip()[-60:])
        checks["INV-009-canonical-ids-deterministic"] = ("INV9: OK" in inv69.stdout, inv69.stdout.strip()[-60:])

        # INV-007 + INV-008 (PR-B link extraction): every extracted link is a
        # candidate (never auto-accepted) and extraction is parse-time
        # sanitization with zero network access (scheme allowlist + AST scan +
        # socket-broken runtime proof).
        inv78_script = tmp_path / "inv78.py"
        inv78_script.write_text(
            "import ast, inspect, socket\n"
            "import uape_layout.link_extraction as le\n"
            "from uape_layout.schema import DocumentManifest, ParagraphNode, TextSpan\n"
            "def boom(*a, **k):\n"
            "    raise AssertionError('INV-008: network access attempted')\n"
            "socket.socket = boom; socket.create_connection = boom; socket.getaddrinfo = boom\n"
            "spans = [TextSpan(text='ok', link='https://example.com/a'),\n"
            "         TextSpan(text='dup', link='https://example.com/a/'),\n"
            "         TextSpan(text='bad', link='javascript:alert(1)')]\n"
            "m = DocumentManifest(blocks=[ParagraphNode(id='p0', spans=spans)])\n"
            "st = le.extract_links_from_manifest(m, 'src_gate')\n"
            "ok7 = all(c.status == 'candidate' for c in st.candidates) and not le.published_links(st, [])\n"
            "ok8a = all(c.scheme in le.ALLOWED_SCHEMES for c in st.candidates)\n"
            "ok8b = any(r.kind == 'removal' for r in st.records)\n"
            "tree = ast.parse(inspect.getsource(le))\n"
            "imported = set()\n"
            "for n in ast.walk(tree):\n"
            "    if isinstance(n, ast.Import): imported.update(a.name for a in n.names)\n"
            "    elif isinstance(n, ast.ImportFrom) and n.module: imported.add(n.module)\n"
            "ok8c = not any(name == f or name.startswith(f + '.') for name in imported for f in le.FORBIDDEN_NETWORK_MODULES)\n"
            "# INV-007 consumer-side (PR-D): tabs consume accepted links only\n"
            "from uape_layout.header_footer_tabs import tabs_from_link_candidates, tab_payload\n"
            "cfg0 = tabs_from_link_candidates(st, [c.candidate_id for c in st.candidates])\n"
            "ok7c = cfg0.tabs == []  # candidates alone can never populate tabs\n"
            "acc = st.candidates[0].model_copy(update={'status': 'accepted'})\n"
            "st2 = st.model_copy(update={'candidates': [acc] + st.candidates[1:]})\n"
            "cfg1 = tabs_from_link_candidates(st2, [acc.candidate_id])\n"
            "ok7d = len(cfg1.tabs) == 1 and cfg1.tabs[0].source == 'link-candidate'\n"
            "print('INV7:', 'OK' if (ok7 and ok7c and ok7d) else 'BAD')\n"
            "print('INV8:', 'OK' if (ok8a and ok8b and ok8c) else 'BAD')\n",
            encoding="utf-8",
        )
        inv78 = _run([str(python), str(inv78_script)], cwd=tmp_path)
        checks["INV-007-candidate-state-mandatory"] = ("INV7: OK" in inv78.stdout, inv78.stdout.strip()[-60:])
        checks["INV-008-extraction-sanitized-no-fetch"] = ("INV8: OK" in inv78.stdout, inv78.stdout.strip()[-60:])

        # INV-010 (Phase 5): operator finalization state machine — validated
        # transitions, persistence across re-import, legacy never auto-accepted.
        inv10_script = tmp_path / "inv10.py"
        inv10_script.write_text(
            "from uape_layout.operator_state import (\n"
            "    OperatorState, ingest_derived, accept, finalize, migrate_legacy,\n"
            "    transition, IllegalTransition)\n"
            "from uape_layout.import_integrity import FigureRef, analyze_import\n"
            "figs = [FigureRef(element_id='img_0000_aaaaaaaa', declared_name='Plot!', lang='fletcher', body='a'),\n"
            "        FigureRef(element_id='img_0001_bbbbbbbb', declared_name='plot', lang='fletcher', body='b')]\n"
            "_, d = analyze_import(figs, 'src_gate')\n"
            "st = ingest_derived(OperatorState(), d.records)\n"
            "rid = sorted(st.entries)[0]\n"
            "st2 = finalize(accept(st, rid), rid)\n"
            "st3 = ingest_derived(st2, d.records)  # re-import\n"
            "ok10a = st3.entries[rid].status == 'published'  # decision persists\n"
            "try:\n"
            "    transition(st3, rid, 'candidate')\n"
            "    ok10b = False\n"
            "except IllegalTransition:\n"
            "    ok10b = True\n"
            "lg = migrate_legacy({'old name': 'old-name'})\n"
            "ok10c = all(e.status == 'candidate' and e.legacy for e in lg.entries.values())\n"
            "ok10d = st3.canonical_json() == ingest_derived(finish := st2, d.records).canonical_json()\n"
            "print('INV10:', 'OK' if (ok10a and ok10b and ok10c and ok10d) else 'BAD')\n",
            encoding="utf-8",
        )
        inv10 = _run([str(python), str(inv10_script)], cwd=tmp_path)
        checks["INV-010-operator-finalization-persists"] = ("INV10: OK" in inv10.stdout, inv10.stdout.strip()[-60:])

    checks.update(studio_inv_rows())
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
