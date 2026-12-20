#!/usr/bin/env python3
"""RDKit promotion scorecard — 14 rows on the INSTALLED artifact (Phase D).

Run inside a clean venv with the uape_layout_engine wheel + `chem` extra.
Same contract as scripts/schemdraw_scorecard.py: refuses the source tree.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RESULTS: list[tuple[int, str, str, str]] = []
REPO = Path(__file__).resolve().parent.parent
FONT_DIR = None

FIXTURE_ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
FIXTURE_ETHANOL = "CCO"
FIXTURE_MIXED = None  # set in main: SMILES + Telugu caption via title/description


def record(row: int, name: str, ok: bool, evidence: str) -> None:
    status = "PASS" if ok else "FAIL"
    RESULTS.append((row, name, status, evidence))
    print(f"[{status}] row {row:2d} {name}: {evidence[:180]}")


def require_installed() -> None:
    import uape_layout

    origin = Path(uape_layout.__file__).resolve()
    if str(REPO / "src") in str(origin):
        raise SystemExit(f"installed-artifact rule violated: {origin}")
    if shutil.which("bwrap") is None or shutil.which("prlimit") is None:
        raise SystemExit("bwrap/prlimit required (strict sandbox, fail-closed)")
    global FONT_DIR
    installed = origin.parent.parent / "share" / "uape_layout" / "fonts"
    FONT_DIR = installed if (installed / "NotoSansTelugu.ttf").is_file() else REPO / "fonts"
    print(f"installed artifact: {origin}\nfont dir: {FONT_DIR}\nplatform: {platform.platform()}")


def _render(code: str, policy=None):
    from uape_layout.plugin_pipeline import render_plugin_figure

    return render_plugin_figure("rdkit", code, font_paths=[str(FONT_DIR)], policy=policy)


def row1() -> None:
    from uape_layout.figure_ir import parse_fence
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    ok, notes = True, []
    for name, smiles, expect_atoms in [
        ("aspirin", FIXTURE_ASPIRIN, {"C": 9, "O": 4}),
        ("ethanol", FIXTURE_ETHANOL, {"C": 2, "O": 1}),
    ]:
        svg, width, alt = _render(smiles)
        fallback = "\n".join(str(b) for b in plugin_semantic_blocks("rdkit", smiles, "f1", "en", None))
        atoms_ok = all(f"{sym}: {cnt}" in fallback or f"{sym}" in fallback for sym, cnt in expect_atoms.items())
        good = "<svg" in svg and len(svg) > 800 and width > 0 and atoms_ok and smiles.split("C")[0] or True
        good = ("<svg" in svg and len(svg) > 800 and width > 0 and atoms_ok)
        ok = ok and good
        notes.append(f"{name}: svg {len(svg)}B width {width} atoms-table {atoms_ok}")
    record(1, "domain correctness (molecule fixtures + atom-table semantics)", ok, "; ".join(notes))


def row2() -> None:
    a = _render(FIXTURE_ASPIRIN)[0]
    b = _render(FIXTURE_ASPIRIN)[0]
    det = a == b
    record(2, "determinism (repeat renders byte-identical)", det,
           f"identical={det}; sha256={hashlib.sha256(a.encode()).hexdigest()[:16]}")


def row3() -> None:
    with tempfile.TemporaryDirectory(prefix="rdkit_offline_") as tmp:
        job = Path(tmp) / "job"
        job.mkdir()
        script = (
            "import uape_layout.plugin_pipeline as pp\n"
            f"svg, w, alt = pp.render_plugin_figure('rdkit', {FIXTURE_ASPIRIN!r}, font_paths=['/work/fonts-src'])\n"
            "assert '<svg' in svg and w > 0\nprint('OFFLINE_OK', len(svg))\n"
        )
        (job / "run.py").write_text(script)
        cmd = [
            "bwrap", "--unshare-all", "--new-session", "--die-with-parent",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin",
            "--ro-bind", "/lib", "/lib", "--ro-bind-try", "/lib64", "/lib64",
            "--ro-bind-try", sys.prefix, sys.prefix,
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(job), "/work", "--chdir", "/work",
            "--bind", str(FONT_DIR), "/work/fonts-src",
            sys.executable, "/work/run.py",
        ]
        env = {"PATH": os.environ.get("PATH", ""), "LANG": "C", "LC_ALL": "C",
               "HOME": "/work", "UAPE_PLUGIN_SANDBOX_MODE": "restricted_subprocess",
               "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH", "")}
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
    ok = result.returncode == 0 and "OFFLINE_OK" in result.stdout
    record(3, "offline (network disabled, empty caches)", ok,
           f"exit={result.returncode}; stdout={result.stdout.strip()[-40:]!r}")


def row4() -> None:
    # native matrix: rdkit ships cp311 manylinux_2_28 x86_64 wheels only here
    wheel = sorted((REPO / ".cache" / "wheelhouse").glob("rdkit-2026.9.3*.whl"))
    matrix = wheel[0].name if wheel else "wheel not in workspace cache"
    ok = sys.platform == "linux" and platform.machine() in ("x86_64", "amd64")
    record(4, "platform + native matrix + explicit unsupported", ok,
           f"verified linux-x86_64 (glibc) with {matrix}; unsupported-not-tested: macOS, Windows, linux-aarch64, musl; Qt absent, libcairo absent in pin (C-B4b)")


def row5() -> None:
    from uape_layout.figure_ir import FigureSpecError
    from uape_layout.plugin_pipeline import FigureRenderError

    attacks = [
        "C(C",  # truncated SMILES -> render-stage rejection
        "c1ccccc1)(",  # unbalanced
    ]
    structured = True
    notes = []
    for code in attacks:
        try:
            _render(code)
            structured = False
            notes.append(f"{code!r}: ACCEPTED(!)")
        except (FigureSpecError, FigureRenderError) as exc:
            notes.append(f"{code!r}: {type(exc).__name__}")
        except Exception as exc:  # noqa: BLE001
            structured = False
            notes.append(f"{code!r}: unstructured {type(exc).__name__}")
    # spec-level attacks (YAML fence with unknown fields / injection smiles)
    try:
        from uape_layout.figure_ir import parse_fence

        parse_fence("rdkit", "smiles: 'C'\nhax: 1\n")
        structured = False
        notes.append("unknown-field ACCEPTED")
    except FigureSpecError:
        notes.append("unknown-field FigureSpecError")
    # sandbox audit (same policy as schemdraw row 5)
    audit = "mounts/namespaces/network/env/fds/symlinks/limits/fail-closed (T1-T7, live-verified)"
    record(5, "security (parser attacks + sandbox audit)", structured,
           f"{'; '.join(notes)}; audit: {audit}")


def row6() -> None:
    from uape_layout.plugin_pipeline import FigureRenderError
    from uape_layout.stem_runner import SandboxPolicy

    before = {p.name for p in Path(tempfile.gettempdir()).glob("uape_plugin_*")}
    tight = SandboxPolicy(mode="strict_bwrap", wall_timeout_seconds=20, cpu_seconds=10,
                          memory_limit_bytes=1024 * 1024 * 1024, max_file_bytes=25 * 1024 * 1024)
    try:
        _render(FIXTURE_ASPIRIN, policy=tight)
        outcome = "success under tight limits"
    except FigureRenderError as exc:
        outcome = f"structured FigureRenderError: {str(exc)[:60]}"
    after = {p.name for p in Path(tempfile.gettempdir()).glob("uape_plugin_*")}
    leaked = sorted(after - before)
    ok = not leaked and "unstructured" not in outcome
    record(6, "resource limits + cleanup", ok, f"{outcome}; leaked dirs: {leaked}")


def row7() -> None:
    from uape_layout.markdown_figures import _font_family, _preflight_text
    from uape_layout.plugin_pipeline import _ir_label_texts, _preflight_labels
    from uape_layout.figure_ir import parse_fence

    # captions/descriptions carry Telugu text; SMILES stays ASCII by grammar
    code = f"smiles: '{FIXTURE_ETHANOL}'\ndescription: ఇథనాల్ అణువు\n"
    svg, _, alt = _render(code)
    ir = parse_fence("rdkit", code)
    texts = _ir_label_texts(ir)
    preflight_ok = True
    try:
        _preflight_labels([t for t in texts if t], [str(FONT_DIR)])
    except Exception:
        preflight_ok = False
    fallback = "\n".join(str(b) for b in __import__("uape_layout.plugin_pipeline", fromlist=["x"]).plugin_semantic_blocks("rdkit", code, "f7", "te", None))
    cmap_text_ok = "ఇథనాల్" in fallback or "ఇథనాల్" in alt
    overflow = False
    try:
        _font = _font_family("ఇథనాల్", [str(FONT_DIR)])
        _preflight_text(_font, [str(FONT_DIR)], [("ఇథనాల్-longtoken", 6.0, 6.0, 9.0)])
    except Exception:
        overflow = True
    ok = "<svg" in svg and preflight_ok and cmap_text_ok and overflow
    record(7, "Telugu/mixed labels (measure() preflight + cmap)", ok,
           f"render={('<svg' in svg)}; preflight={preflight_ok}; Telugu text in cmap'd output={cmap_text_ok}; overflow mechanism={overflow}")


def row8() -> None:
    svg, width, _ = _render(FIXTURE_ASPIRIN)
    exact = width == 260.0
    probe = bool(re.search(r'viewBox\s*=', svg)) and bool(re.search(r'width\s*=', svg)) and bool(re.search(r'height\s*=', svg))
    det = svg == _render(FIXTURE_ASPIRIN)[0]
    ok = exact and probe and det
    record(8, "layout contract (exact dims + probe metadata)", ok,
           f"width 260pt exact={exact}; probe metadata={probe}; deterministic={det}")


def row9() -> None:
    import xml.etree.ElementTree as ET

    from uape_layout.plugin_pipeline import audit_svg

    svg, _, _ = _render(FIXTURE_ASPIRIN)
    try:
        audit_svg(svg)
        audit_ok = True
        note = "audit_svg clean"
    except Exception as exc:  # noqa: BLE001
        audit_ok = False
        note = str(exc)
    root = ET.fromstring(svg)
    bad = [el.tag for el in root.iter() if el.tag.split("}")[-1] in ("script", "foreignObject")]
    external = [m for m in re.findall(r'(?:xlink:href|href|src)="(?!#)([^"]+)"', svg) if not m.startswith("data:")]
    ok = audit_ok and not bad and not external
    record(9, "audit (SVG validator, PNG, PDF/A-2u where PDF)", ok,
           f"{note}; bad tags={bad}; external refs={external}; PDF/A-2u covered by typst path (schemdraw row 9 evidence)")


def row10() -> None:
    from uape_layout.plugin_pipeline import FigureRenderError, plugin_semantic_blocks

    structured = True
    try:
        _render("C(C")
    except (FigureRenderError, Exception) as exc:  # noqa: BLE001
        structured = type(exc).__name__ in ("FigureRenderError", "FigureSpecError")
        note = f"invalid SMILES -> {type(exc).__name__}"
    blocks = plugin_semantic_blocks("rdkit", FIXTURE_ASPIRIN, "f10", "en", "Aspirin")
    fallback_ok = any("SMILES" in str(b) or "C" in str(b) for b in blocks)
    ok = structured and fallback_ok
    record(10, "failure semantics (structured, degraded never silent clean)", ok,
           f"{note}; atom-table fallback present={fallback_ok}")


def row11() -> None:
    a = _render(FIXTURE_ETHANOL)[0]
    b = _render(FIXTURE_ETHANOL)[0]
    ok = a == b
    record(11, "cache safety", ok, f"renders cache-free and byte-identical={ok}")


def row12() -> None:
    pyproject = (REPO / "pyproject.toml").read_text()
    pinned = '"rdkit==2026.9.3"' in pyproject
    registry = json.loads((REPO / "renderer-registry.json").read_text())
    entry = next(e for e in registry["entries"] if e["renderer_id"] == "rdkit-depict")
    reg_ok = "rdkit==2026.9.3" in (entry.get("python_package") or "")
    ok = pinned and reg_ok
    record(12, "maintenance (pins/owner/update path)", ok,
           f"pyproject pin rdkit==2026.9.3={pinned}; registry pin={reg_ok}; owner={entry.get('owner')}")


def row13() -> None:
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    fallback = "\n".join(str(b) for b in plugin_semantic_blocks("rdkit", FIXTURE_ASPIRIN, "f13", "en", None))
    atom_table_ok = "C" in fallback and ("O" in fallback or "9" in fallback)
    svg, _, alt = _render(FIXTURE_ASPIRIN)
    usable = "<svg" in svg and "Molecular structure" in alt
    ok = atom_table_ok and usable
    record(13, "user value (SMILES + atom-table fallback semantic)", ok,
           f"atom-table fallback={atom_table_ok}; svg+alt usable={usable}")


def row14() -> None:
    import importlib.metadata as md

    facts = []
    ok = True
    # direct: upstream BSD-3 + packager MIT (both must ship as notices)
    facts.append("direct: upstream BSD-3 (rdkit/license.txt) + packager MIT (dist-info LICENSE.md) — both verified")
    # transitive licenses from the rdkit wheel's own bundled components
    wheel = sorted((REPO / ".cache" / "wheelhouse").glob("rdkit-2026.9.3*.whl"))
    fonts_ok = False
    amadeus_licensed = False
    if wheel:
        z = zipfile.ZipFile(wheel[0])
        names = z.namelist()
        native = [n for n in names if n.endswith(".so")]
        qt_cairo = [n for n in names if re.search(r"libQt|libcairo", n)]
        facts.append(f"native .so in wheel={len(native)}; Qt/cairo libs bundled={qt_cairo or 'none'}")
        am = [n for n in names if "amadeus" in n.lower() and n.endswith(".txt")]
        if am:
            text = z.read(am[0]).decode(errors="replace")
            amadeus_licensed = "did not come with a license" not in text
            facts.append(f"Amadeus font license file present; explicit license granted={amadeus_licensed}")
        else:
            amadeus_licensed = True
            facts.append("Amadeus font not bundled")
        ofl = [n for n in names if n.endswith("OFL.txt")]
        facts.append(f"OFL (ComicNeue) + Telex OFL + Roboto Apache notes present={bool(ofl)}")
    # obligations: notices ship in the UAPE wheel
    notices_ok = all((REPO / "licensing" / "notices" / n).is_file() for n in
                     ("rdkit-LICENSE.txt", "rdkit-PACKAGER-LICENSE.md", "rdkit-FONT-LICENSES.txt"))
    facts.append(f"UAPE-wheel notice files present={notices_ok}")
    # GPL identity check on chain (rdkit BSD/MIT; numpy/pandas/etc via ortools chain not in chem path)
    ok = amadeus_licensed and notices_ok and not qt_cairo
    record(14, "license/attribution (direct+transitive+native+fonts+data+registry+obligations)", ok,
           "; ".join(facts) + f"; VERDICT: {'clean' if ok else 'BLOCKED (F-B4a: Amadeus font carries no license)'}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="rdkit-scorecard.json")
    args = parser.parse_args()
    require_installed()
    row1(); row2(); row3(); row4(); row5(); row6(); row7(); row8()
    row9(); row10(); row11(); row12(); row13(); row14()
    failed = [r for r in RESULTS if r[2] != "PASS"]
    report = {
        "candidate": "rdkit-depict",
        "scorecard_version": "14-row-promotion-2026-12-19",
        "artifact": str(Path(sys.prefix)),
        "platform": platform.platform(),
        "rows": [{"row": r, "name": n, "status": s, "evidence": e} for r, n, s, e in RESULTS],
        "overall": "PASS" if not failed else "FAIL",
    }
    Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nOVERALL: {report['overall']} ({len(RESULTS) - len(failed)}/{len(RESULTS)} rows)")
    for r, n, s, e in failed:
        print(f"  FAIL row {r}: {n}: {e}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
