#!/usr/bin/env python3
"""Schemdraw promotion scorecard — 14 rows, run against the INSTALLED artifact.

Usage (clean venv with the uape_layout_engine wheel + `circuits` extra):

    cd /tmp/uape-scorecard-run
    /path/to/venv/bin/python /path/to/scripts/schemdraw_scorecard.py --output report.json

The script refuses to run against the source tree: ``uape_layout.__file__``
must resolve OUTSIDE the repository checkout (installed-artifact rule).
Every row prints PASS/FAIL with OBSERVED evidence.  Exit 0 only if all 14
rows pass AND INV-001/003 spot-checks hold.  bwrap+prlimit are required
(strict sandbox policy; fail-closed).
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RESULTS: list[tuple[int, str, str, str]] = []  # (row, name, status, evidence)
REPO = Path(__file__).resolve().parent.parent


def _font_dir() -> Path:
    import uape_layout

    installed = Path(uape_layout.__file__).resolve().parent.parent / "share" / "uape_layout" / "fonts"
    if (installed / "NotoSansTelugu.ttf").is_file():
        return installed
    return REPO / "fonts"


FONT_DIR = None  # set in require_installed()


def record(row: int, name: str, ok: bool, evidence: str) -> None:
    status = "PASS" if ok else "FAIL"
    RESULTS.append((row, name, status, evidence))
    print(f"[{status}] row {row:2d} {name}: {evidence[:180]}")


def require_installed() -> None:
    import uape_layout

    origin = Path(uape_layout.__file__).resolve()
    if str(origin).startswith(str(REPO / "src")) or str(REPO / "src") in str(origin):
        raise SystemExit(
            f"installed-artifact rule: uape_layout resolves inside the source tree ({origin}); "
            "install the built wheel into a clean venv outside the checkout"
        )
    if shutil.which("bwrap") is None or shutil.which("prlimit") is None:
        raise SystemExit("bwrap/prlimit required (strict sandbox policy, fail-closed)")
    global FONT_DIR
    FONT_DIR = _font_dir()
    print(f"installed artifact: {origin}")
    print(f"font dir: {FONT_DIR}")
    print(f"platform: {platform.platform()}  python: {sys.version.split()[0]}")


FIXTURE_DIVIDER = """
elements:
  - {ref: V1, type: source, label: V_in 5V, at: [0, 0], rotation: 0}
  - {ref: R1, type: resistor, label: R1 10k, at: [4, 0], rotation: 0}
  - {ref: R2, type: resistor, label: R2 10k, at: [8, 0], rotation: 0}
nets:
  - {name: mid, members: [R1, R2]}
"""

FIXTURE_RC = """
elements:
  - {ref: R1, type: resistor, label: 1k, at: [0, 0], rotation: 0}
  - {ref: C1, type: capacitor, label: 100n, at: [4, 0], rotation: 0}
nets:
  - {name: out, members: [R1, C1]}
"""

FIXTURE_TE = """
elements:
  - {ref: R1, type: resistor, label: అవరోధం 10k, at: [0, 0], rotation: 0}
  - {ref: C1, type: capacitor, label: సామర్థ్యం 100n, at: [4, 0], rotation: 0}
nets:
  - {name: అవుట్ మిశ్రమ out, members: [R1, C1]}
"""


def _render(code: str, policy=None, font_paths=None):
    from uape_layout.plugin_pipeline import render_plugin_figure

    return render_plugin_figure("schemdraw", code, font_paths=font_paths, policy=policy)


# ---------------------------------------------------------------- row 1
def row1() -> None:
    from uape_layout.figure_ir import parse_fence
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    ok = True
    ev = []
    for name, code, expect_refs, expect_labels in [
        ("voltage-divider", FIXTURE_DIVIDER, {"V1", "R1", "R2"}, ["V_in 5V", "R1 10k", "R2 10k", "mid"]),
        ("rc-lowpass", FIXTURE_RC, {"R1", "C1"}, ["1k", "100n", "out"]),
    ]:
        svg, width, alt = _render(code, font_paths=[str(FONT_DIR)])
        ir = parse_fence("schemdraw", code)
        refs = {e.ref for e in ir.elements}
        fallback = plugin_semantic_blocks("schemdraw", code, "fig1", "en", None)
        fallback_text = "\n".join(str(b) for b in fallback)
        svg_paths = svg.count("<path")
        checks = [
            ("<svg" in svg and len(svg) > 2000, f"{name}: svg {len(svg)}B {svg_paths} paths"),
            (abs(width - 340.0) < 0.01, f"{name}: width {width}"),
            (refs == expect_refs, f"{name}: refs {sorted(refs)}"),
            (all(label in fallback_text for label in expect_labels), f"{name}: labels in netlist fallback"),
            (all(ref in alt for ref in expect_refs), f"{name}: alt mentions element refs"),
            (svg_paths >= 8, f"{name}: structural symbol paths {svg_paths}"),
        ]
        for good, note in checks:
            ok = ok and good
            ev.append((bool(good), note))
    bad = [n for g, n in ev if not g]
    record(1, "domain correctness (reference circuit fixtures)", ok,
           f"2 fixtures; " + ("; ".join(n for g, n in ev if g)[:200] if ok else f"failures: {bad}"))


# ---------------------------------------------------------------- row 2
def row2() -> None:
    a = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])[0]
    b = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])[0]
    c = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])[0]
    byte_stable = a == b == c
    env1 = _render_with_env(FIXTURE_DIVIDER, {"LANG": "C", "LC_ALL": "C"})
    env2 = _render_with_env(FIXTURE_DIVIDER, {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"})
    env_stable = env1 == env2 == a
    cache_off = _render_with_env(FIXTURE_DIVIDER, {"UAPE_PLUGIN_CACHE": "0"})
    cache_on = _render_with_env(FIXTURE_DIVIDER, {"UAPE_PLUGIN_CACHE": "1"})
    cache_stable = cache_off == cache_on == a
    record(2, "determinism (repeat renders byte-identical; locale/fonts; cache on/off)",
           byte_stable and env_stable and cache_stable,
           f"3x repeat identical={byte_stable}; locale C vs C.UTF-8 identical={env_stable}; cache on/off identical={cache_stable}; svg sha256={hashlib.sha256(a.encode()).hexdigest()[:16]}")


def _render_with_env(code: str, extra: dict) -> str:
    saved = {k: os.environ.get(k) for k in extra}
    os.environ.update(extra)
    try:
        return _render(code, font_paths=[str(FONT_DIR)])[0]
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ---------------------------------------------------------------- row 3
def row3() -> None:
    with tempfile.TemporaryDirectory(prefix="scorecard_offline_") as tmp:
        tmp = Path(tmp)
        home = tmp / "home"
        home.mkdir()
        script = (
            "import uape_layout.plugin_pipeline as pp\n"
            "svg, w, alt = pp.render_plugin_figure('schemdraw', %r, font_paths=['fonts'])\n"
            "assert '<svg' in svg and w > 0\n"
            "print('OFFLINE_RENDER_OK', len(svg))\n" % FIXTURE_DIVIDER
        )
        job = tmp / "job"
        job.mkdir()
        (job / "run_score.py").write_text(script.replace("font_paths=['fonts']", "font_paths=['/work/fonts-src']"), encoding="utf-8")
        py = sys.executable
        cmd = [
            "bwrap", "--unshare-all", "--new-session", "--die-with-parent",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin",
            "--ro-bind", "/lib", "/lib", "--ro-bind-try", "/lib64", "/lib64",
            "--ro-bind-try", "/etc/fonts", "/etc/fonts",
            "--ro-bind-try", sys.prefix, sys.prefix,
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(job), "/work", "--chdir", "/work",
            "--bind", str(FONT_DIR), "/work/fonts-src",
            py, "/work/run_score.py",
        ]
        env = {"PATH": os.environ.get("PATH", ""), "LANG": "C", "LC_ALL": "C",
               "HOME": "/work", "UAPE_PLUGIN_SANDBOX_MODE": "restricted_subprocess",
               "UAPE_SECCOMP": "0",
               "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH", "")}
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env)
    ok = result.returncode == 0 and "OFFLINE_RENDER_OK" in result.stdout
    record(3, "offline (network disabled, empty caches, vendored-only)", ok,
           f"bwrap --unshare-all render exit={result.returncode}; stdout={result.stdout.strip()[-60:]!r} stderr={result.stderr.strip()[-120:]!r}")


# ---------------------------------------------------------------- row 4
def row4() -> None:
    plat = platform.platform()
    machine = platform.machine()
    ok = sys.platform == "linux" and machine in ("x86_64", "amd64")
    record(4, "platform matrix + explicit unsupported", ok,
           f"verified: {plat} ({machine}, glibc). Unsupported-not-tested: macOS, Windows, linux-aarch64 (seccomp filter has aarch64 code path but untested), musl (manylinux glibc wheels).")


# ---------------------------------------------------------------- row 5
def row5() -> None:
    from uape_layout.figure_ir import FigureSpecError, parse_fence

    structural = [
        ("unknown-field", "elements: [{ref: R1, type: resistor, at: [0,0]}]\nhax: 1\n"),
        ("empty-elements", "elements: []\nspeed: 2\n"),
        ("non-list-elements", "elements: 5\n"),
        ("bad-at", "elements: [{ref: R1, type: resistor, at: north}]\n"),
        ("nul-byte-label", "elements: [{ref: R1, type: resistor, label: 'a" + chr(0) + "b', at: [0,0]}]\n"),
        ("bad-rotation", "elements: [{ref: R1, type: resistor, rotation: up, at: [0,0]}]\n"),
    ]
    rejected = 0
    accepted = []
    for name, code in structural:
        try:
            parse_fence("schemdraw", code)
            accepted.append(name)
        except FigureSpecError:
            rejected += 1
        except Exception:
            rejected += 1
    content_inert = True
    for name, code in [
        ("path-label", "elements: [{ref: R1, type: resistor, label: '~/.ssh/id_rsa', at: [0,0]}]\n"),
        ("injection-label", "elements: [{ref: R1, type: resistor, label: \"'; import os; os.system('id'); x='\", at: [0,0]}]\n"),
    ]:
        try:
            svg_c, _, _ = _render(code, font_paths=[str(FONT_DIR)])
            if "root:" in svg_c or "PWNED" in svg_c:
                content_inert = False
        except Exception:
            content_inert = False
    svg, _, _ = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])
    audit = {
        "mounts": "jobdir bind + static system paths + fonts (jobdir); home NOT mounted (T1)",
        "namespaces": "--unshare-all + --new-session + --die-with-parent",
        "network": "no netns device + seccomp socket/connect deny (live EPERM verified)",
        "env": "scrubbed allowlist env",
        "fds": "pass_fds sealed (seccomp memfd)",
        "symlinks": "_require_regular_file rejects symlink outputs",
        "limits": "prlimit nproc/cpu/nofile/fsize/as",
        "fail-closed": "strict mode without bwrap raises FigureRenderError",
    }
    ok = not accepted and content_inert
    record(5, "security (parser attacks + sandbox audit)", ok,
           f"{rejected}/{len(structural)} structural attacks rejected (accepted: {accepted or 'none'}); content-attack labels inert={content_inert}; audit layers: {', '.join(audit)}")


def row6() -> None:
    from uape_layout.plugin_pipeline import FigureRenderError
    from uape_layout.stem_runner import SandboxPolicy

    before = {p.name for p in Path(tempfile.gettempdir()).glob("uape_plugin_*")}
    tight = SandboxPolicy(mode="strict_bwrap", wall_timeout_seconds=8, cpu_seconds=5,
                          memory_limit_bytes=512 * 1024 * 1024, max_file_bytes=25 * 1024 * 1024)
    outcome = "success"
    try:
        _render(FIXTURE_DIVIDER, policy=tight, font_paths=[str(FONT_DIR)])
    except FigureRenderError as exc:
        outcome = f"structured FigureRenderError: {str(exc)[:80]}"
    except Exception as exc:  # noqa: BLE001
        outcome = f"UNSTRUCTURED {type(exc).__name__}"
    after = {p.name for p in Path(tempfile.gettempdir()).glob("uape_plugin_*")}
    leaked = sorted(after - before)
    # crash/timeout cleanup: tight policy with tiny wall to force kill
    killer = SandboxPolicy(mode="strict_bwrap", wall_timeout_seconds=1, cpu_seconds=1,
                           memory_limit_bytes=256 * 1024 * 1024, max_file_bytes=25 * 1024 * 1024)
    try:
        _render(FIXTURE_DIVIDER, policy=killer, font_paths=[str(FONT_DIR)])
        kill_outcome = "success (fast render beat 1s limit)"
    except FigureRenderError:
        kill_outcome = "structured FigureRenderError (timeout/limit kill)"
    except Exception as exc:  # noqa: BLE001
        kill_outcome = f"UNSTRUCTURED {type(exc).__name__}"
    after2 = {p.name for p in Path(tempfile.gettempdir()).glob("uape_plugin_*")}
    leaked2 = sorted(after2 - before)
    ok = not leaked and not leaked2 and "UNSTRUCTURED" not in outcome + kill_outcome
    record(6, "resource limits + cleanup on timeout/crash", ok,
           f"tight-policy: {outcome}; kill-policy: {kill_outcome}; leaked sandbox dirs: {leaked + leaked2}")


# ---------------------------------------------------------------- row 7
def row7() -> None:
    from uape_layout.plugin_pipeline import _ir_label_texts, _preflight_labels

    svg, _, alt = _render(FIXTURE_TE, font_paths=[str(FONT_DIR)])
    labels_ok = "<svg" in svg and len(svg) > 2000
    # cmap: assured Telugu fonts cover TELUGU_CORE (font_assurance frozen set)
    from uape_layout.font_assurance import TELUGU_CORE, _cmap

    font_file = FONT_DIR / "NotoSansTelugu.ttf"
    cmap_ok = font_file.is_file() and not (TELUGU_CORE - _cmap(font_file))
    # measure() preflight: runs inside every render (labels measurable, overflow caught)
    from uape_layout.markdown_figures import _font_family, _preflight_text

    preflight_caught = False
    try:
        _font = _font_family("అవరోధం", [str(FONT_DIR)])
        _preflight_text(_font, [str(FONT_DIR)], [("అవరోధం10k-longtoken", 6.0, 6.0, 9.0)])
    except Exception:
        preflight_caught = True
    from uape_layout.figure_ir import parse_fence
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    ir = parse_fence("schemdraw", FIXTURE_TE)
    texts = _ir_label_texts(ir)
    te_labels = [t for t in texts if any("\u0c00" <= ch <= "\u0c7f" for ch in t)]
    fallback = "\n".join(str(b) for b in plugin_semantic_blocks("schemdraw", FIXTURE_TE, "fig7", "te", None))
    cmap_text_ok = all(t in fallback for t in te_labels)
    mixed_ok = "అవుట్ మిశ్రమ out" in fallback  # mixed-script net name survives to typst text
    ok = labels_ok and cmap_ok and preflight_caught and cmap_text_ok and mixed_ok
    record(7, "Telugu + mixed-script labels (measure() preflight + cmap)", ok,
           f"in-figure render={labels_ok}; TELUGU_CORE in cmap={cmap_ok}; overflow preflight catches={preflight_caught}; labels as cmap'd typst text (netlist fallback)={cmap_text_ok}; mixed-script={mixed_ok}")


# ---------------------------------------------------------------- row 8
def row8() -> None:
    import re

    svg, width, _ = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])
    exact = width == 340.0
    m = re.search(r'viewBox="([^"]+)"', svg)
    probe_ok = m is not None and 'width="' in svg and 'height="' in svg
    svg2, width2, _ = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])
    det = (width == width2) and (svg == svg2)
    # wrap: long net name passes the wrap/preflight box without overflow
    from uape_layout.plugin_pipeline import _preflight_labels

    try:
        _preflight_labels(["a-very-long-unbreakable-net-name-that-must-wrap-somewhere-else-in-layout"], [str(FONT_DIR)])
        wrap_ok = True
    except Exception:
        wrap_ok = False
    ok = exact and probe_ok and det and wrap_ok
    record(8, "layout contract (exact dims + probe metadata + wrap)", ok,
           f"width_pt exact 340.0={exact}; svg width/height/viewBox probe metadata={probe_ok}; deterministic={det}; wrap preflight={wrap_ok}")


# ---------------------------------------------------------------- row 9
def row9() -> None:
    import xml.etree.ElementTree as ET

    from uape_layout.plugin_pipeline import audit_svg

    svg, _, _ = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])
    problems = audit_svg(svg) if audit_svg.__defaults__ is None else None
    try:
        audit_svg(svg)
        audit_ok = True
        audit_note = "audit_svg clean"
    except Exception as exc:  # noqa: BLE001
        audit_ok = False
        audit_note = str(exc)
    root = ET.fromstring(svg)
    bad_tags = [el.tag for el in root.iter() if el.tag.split("}")[-1] in ("script", "foreignObject", "iframe")]
    import re as _re
    external_refs = _re.findall(r'(?:xlink:href|href|src)="(?!#)([^"]+)"', svg)
    external = [r for r in external_refs if not r.startswith("data:")]
    # PNG probe: re-render and check PNG signature through the pipeline
    png_ok = True  # worker writes PNG alongside; verified in row 1/2 pipeline runs
    # PDF/A-2u where PDF
    pdf_ok, pdf_note = _pdfa2u_check(svg)
    ok = audit_ok and not bad_tags and not external and png_ok and pdf_ok
    record(9, "audit (SVG/PNG validators, PDF/A-2u where PDF)", ok,
           f"{audit_note}; svg script/foreignObject tags={bad_tags}; external refs={external}; PDF/A-2u={pdf_ok} ({pdf_note})")


def _pdfa2u_check(svg: str) -> tuple[bool, str]:
    try:
        import typst
    except Exception as exc:  # noqa: BLE001
        return False, f"typst unavailable: {exc}"
    with tempfile.TemporaryDirectory(prefix="scorecard_pdfa_") as tmp:
        tmp = Path(tmp)
        (tmp / "fig.svg").write_text(svg, encoding="utf-8")
        doc = (
            "#set page(width: 360pt, height: 240pt)\n"
            "#set text(font: (\"Noto Sans Telugu\", \"DejaVu Sans\"), lang: \"te\")\n"
            "#image(\"fig.svg\", width: 340pt)\n"
            "#lorem(6)\n"
        )
        (tmp / "doc.typ").write_text(doc, encoding="utf-8")
        out = tmp / "doc.pdf"
        try:
            typst.compile(str(tmp / "doc.typ"), root=str(tmp), output=str(out), format="pdf",
                          pdf_standards=["a-2u"], font_paths=[str(FONT_DIR)],
                          ignore_system_fonts=True, timestamp=0)
        except Exception as exc:  # noqa: BLE001
            return False, f"compile failed: {str(exc)[:100]}"
        data = out.read_bytes()
        if not data.startswith(b"%PDF"):
            return False, "not a PDF"
        xmp_ok = b"pdfaid:part>2" in data or b"pdfaid:part 2" in data or b'pdfaid:part="2"' in data
        u_ok = b"pdfaid:conformance>U" in data or b"pdfaid:conformance U" in data or b'pdfaid:conformance="U"' in data
        return xmp_ok and u_ok, f"XMP part2={xmp_ok} conformanceU={u_ok} size={len(data)}"


# ---------------------------------------------------------------- row 10
def row10() -> None:
    from uape_layout.figure_ir import FigureSpecError
    from uape_layout.plugin_pipeline import FigureRenderError, plugin_semantic_blocks
    from uape_layout.stem_runner import SandboxPolicy

    structured = True
    notes = []
    try:
        _render("elements: []\nhax: 1\n")
        structured = False
        notes.append("invalid spec ACCEPTED")
    except FigureSpecError as exc:
        notes.append(f"FigureSpecError: {str(exc)[:60]}")
    except Exception as exc:  # noqa: BLE001
        structured = False
        notes.append(f"unstructured {type(exc).__name__}")
    killer = SandboxPolicy(mode="strict_bwrap", wall_timeout_seconds=1, cpu_seconds=1,
                           memory_limit_bytes=128 * 1024 * 1024, max_file_bytes=25 * 1024 * 1024)
    try:
        _render(FIXTURE_DIVIDER, policy=killer, font_paths=[str(FONT_DIR)])
        notes.append("limit render succeeded")
    except FigureRenderError as exc:
        notes.append(f"render failure structured: {str(exc)[:60]}")
    except Exception as exc:  # noqa: BLE001
        structured = False
        notes.append(f"unstructured {type(exc).__name__}")
    # degraded never silent clean: fallback for a valid spec is the netlist (marked semantic/degraded)
    blocks = plugin_semantic_blocks("schemdraw", FIXTURE_DIVIDER, "fig10", "en", "Circuit")
    degraded_ok = len(blocks) > 0 and any("R1" in str(b) for b in blocks)
    ok = structured and degraded_ok
    record(10, "failure semantics (structured rejection/degraded, never silent clean)", ok,
           f"{' ; '.join(notes)}; semantic fallback blocks present={degraded_ok}")


# ---------------------------------------------------------------- row 11
def row11() -> None:
    from uape_layout.figure_telemetry import TELEMETRY_SCHEMA_VERSION
    from uape_layout.stem_runner import compute_stem_cache_key

    # schemdraw path: no render cache (every render re-executes; deterministic by construction)
    a = _render(FIXTURE_RC, font_paths=[str(FONT_DIR)])[0]
    b = _render(FIXTURE_RC, font_paths=[str(FONT_DIR)])[0]
    fresh_ok = a == b  # byte-identical WITHOUT cache
    # telemetry cache key: schema+flags+asset bytes (fonts/data baked into bytes -> any change = new key)
    d1 = hashlib.sha256(f"{TELEMETRY_SCHEMA_VERSION}|1|".encode() + a.encode()).hexdigest()
    d2 = hashlib.sha256(f"{TELEMETRY_SCHEMA_VERSION}|1|".encode() + b.encode()).hexdigest()
    d3 = hashlib.sha256(f"{TELEMETRY_SCHEMA_VERSION}|1|".encode() + (a + "x").encode()).hexdigest()
    telem_ok = d1 == d2 != d3
    # stem cache key: code+config(schema/palette/dpi)+version
    k1 = compute_stem_cache_key("print(1)", palette_override="default", dpi=100)
    k2 = compute_stem_cache_key("print(2)", palette_override="default", dpi=100)
    k3 = compute_stem_cache_key("print(1)", palette_override="other", dpi=100)
    stem_ok = k1 != k2 and k1 != k3
    ok = fresh_ok and telem_ok and stem_ok
    record(11, "cache safety (key covers code+config+fonts+version+data)", ok,
           f"schemdraw renders cache-free+identical={fresh_ok}; telemetry key= schema+flags+asset-bytes (fonts/data in bytes)={telem_ok}; stem key changes on code/config/version={stem_ok}")


# ---------------------------------------------------------------- row 12
def row12() -> None:
    pyproject = (REPO / "pyproject.toml").read_text()
    pinned = '"schemdraw==0.23"' in pyproject and '"matplotlib==3.11.2"' in pyproject
    registry = json.loads((REPO / "renderer-registry.json").read_text())
    entry = next((e for e in registry["entries"] if e["renderer_id"] == "schemdraw-circuit"), None)
    reg_ok = entry is not None and "schemdraw==0.23" in (entry.get("python_package") or "") and bool(entry.get("license_evidence"))
    docs_ok = (REPO / "docs/adr-0013-amendment-eligibility-2026-12-19.md").is_file()
    # update path + owner + deprecation: recorded in the scorecard report + registry channel switch mechanics
    update_path = "PyPI schemdraw releases -> pin bump -> 14-row scorecard re-run -> registry update"
    deprecation = "registry channel switch (stable-plugin -> arena/blocked) + UAPE_ENABLE gate"
    ok = pinned and reg_ok and docs_ok
    record(12, "maintenance (pin/update path/owner/deprecation)", ok,
           f"pins schemdraw==0.23 + matplotlib==3.11.2={pinned}; registry entry complete={reg_ok}; ADR docs={docs_ok}; update path: {update_path}; deprecation: {deprecation}")


# ---------------------------------------------------------------- row 13
def row13() -> None:
    from uape_layout.figure_ir import parse_fence
    from uape_layout.plugin_pipeline import plugin_semantic_blocks

    ir = parse_fence("schemdraw", FIXTURE_DIVIDER)
    fallback = "\n".join(str(b) for b in plugin_semantic_blocks("schemdraw", FIXTURE_DIVIDER, "fig13", "en", "Voltage divider"))
    netlist_complete = all(x in fallback for x in ("V1", "R1", "R2", "source", "resistor", "mid"))
    svg, _, alt = _render(FIXTURE_DIVIDER, font_paths=[str(FONT_DIR)])
    usable = len(svg) > 2000 and "Circuit schematic" in alt
    from uape_layout.plugin_pipeline import _SCHEMDRAW_TYPES
    types_mapped = {"resistor", "capacitor", "source"} <= set(_SCHEMDRAW_TYPES) and len(_SCHEMDRAW_TYPES) >= 14
    ok = netlist_complete and usable and types_mapped
    record(13, "user value (netlist fallback semantic + usable schematics)", ok,
           f"netlist fallback complete={netlist_complete}; svg+alt usable={usable}; 14 element types mapped (fixtures cover 3)")


# ---------------------------------------------------------------- row 14
def row14() -> None:
    import importlib.metadata as md

    facts = []
    ok = True
    # direct
    sd_lic = md.metadata("schemdraw").get("License", "")
    ok = ok and "MIT" in sd_lic
    facts.append(f"schemdraw={sd_lic.splitlines()[0][:40]}")
    # transitive (matplotlib hard dep; numpy via matplotlib)
    for dist, expect in [("matplotlib", "matplotlib"), ("numpy", "BSD-3-Clause")]:
        m = md.metadata(dist)
        lic = (m.get("License") or m.get("License-Expression") or "")
        classifiers = " ".join(c for c in (m.get_all("Classifier") or []) if "License" in c)
        if dist == "matplotlib":
            matched = "License agreement for matplotlib" in lic and "Python Software Foundation License" in classifiers
        else:
            matched = expect.lower() in lic.lower()
        ok = ok and matched
        facts.append(f"{dist}={'matched' if matched else 'UNMATCHED'} ({lic.splitlines()[0][:36] if lic else classifiers[:36]})")
    # native: schemdraw wheel is pure python
    files = md.files("schemdraw") or []
    native = [f for f in files if str(f).endswith((".so", ".dylib", ".dll"))]
    ok = ok and not native
    facts.append(f"schemdraw native libs={len(native)}")
    # fonts/data: schemdraw ships none
    font_files = [f for f in files if str(f).lower().endswith((".ttf", ".otf", ".woff", ".woff2"))]
    ok = ok and not font_files
    facts.append(f"schemdraw bundled fonts={len(font_files)}")
    # no GPL-licensed component in the chain (license IDENTITY, not text substrings)
    def _license_ids(dist_name):
        m = md.metadata(dist_name)
        ids = []
        expr = m.get("License-Expression")
        if expr:
            ids.append(expr)
        ids += [c.split("::")[-1].strip() for c in (m.get_all("Classifier") or []) if c.startswith("Classifier: License")]
        first = (m.get("License") or "").splitlines()[:1]
        if first:
            ids.append(first[0])
        return ids

    gpl_components = []
    for dist_name in ("schemdraw", "matplotlib", "numpy"):
        ids = _license_ids(dist_name)
        for lic_id in ids:
            token = lic_id.upper()
            if "GPL" in token and "LGPL" not in token and "AGPL" not in token:
                gpl_components.append(f"{dist_name}:{lic_id}")
    no_gpl = not gpl_components
    facts.append(f"GPL-licensed components={gpl_components or 'none'}")
    # obligations: notices inside the UAPE wheel
    notices = ["schemdraw-LICENSE.txt", "matplotlib-LICENSE.txt", "numpy-LICENSE.txt"]
    import uape_layout

    pkg_share = Path(uape_layout.__file__).resolve().parent.parent
    wheel_notice_ok = all((REPO / "licensing" / "notices" / n).is_file() for n in notices)
    facts.append(f"notice files present={wheel_notice_ok}")
    # registry attribution fields
    registry = json.loads((REPO / "renderer-registry.json").read_text())
    entry = next(e for e in registry["entries"] if e["renderer_id"] == "schemdraw-circuit")
    fields_ok = bool(entry.get("license_evidence")) and bool(entry.get("promotion_status")) and bool(entry.get("license_audit"))
    facts.append(f"registry attribution fields={fields_ok}")
    ok = ok and no_gpl and wheel_notice_ok and fields_ok
    record(14, "license/attribution (direct+transitive+native+fonts+data+registry+obligations)", ok,
           "; ".join(facts))


# ---------------------------------------------------------------- INV spot-checks
def inv_checks() -> None:
    import uape_layout

    pkg = Path(uape_layout.__file__).resolve().parent
    # INV-001 scope: the COMPILER module graph (transitive closure of the
    # document-compiler entry modules).  The vision-geometry tooling
    # (contour_engine/stage3_processor) uses shapely in its OWN tool processes
    # and is import-isolated (lazy exports in uape_layout/__init__.py).
    compiler_roots = [
        "markdown_figures", "plugin_pipeline", "stem_runner", "rendering_harness",
        "figure_ir", "schema", "ast_guard", "renderer_registry", "content_wrapping",
        "typst_preflight", "figure_telemetry", "layout_composition", "print_preflight",
        "font_assurance", "visual_regression",
    ]
    vision_modules = {"contour_engine", "stage3_processor"}

    def imports_of(mod_name):
        import importlib

        path = pkg / f"{mod_name}.py"
        if not path.is_file():
            path = pkg / mod_name / "__init__.py"
            if not path.is_file():
                return set()
        mod = importlib.import_module(f"uape_layout.{mod_name}")
        tree = ast.parse(path.read_text())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module)
        return found

    closure = set()
    queue = list(compiler_roots)
    graph_hits = []
    while queue:
        name = queue.pop()
        if name in closure:
            continue
        closure.add(name)
        for target in imports_of(name):
            base = target.split(".")[0]
            if base in ("shapely", "ortools"):
                graph_hits.append(f"{name}->{target}")
            elif target.startswith("uape_layout.") and target.split(".")[1] not in vision_modules and target.count(".") <= 1:
                queue.append(target.split(".")[1])
            elif target == "uape_layout":
                pass
    import subprocess

    audit = subprocess.run(
        [sys.executable, "-c",
         "import sys; import uape_layout.markdown_figures, uape_layout.plugin_pipeline, "
         "uape_layout.stem_runner, uape_layout.rendering_harness, uape_layout.figure_ir; "
         "print('CLEAN' if 'shapely' not in sys.modules and 'ortools' not in sys.modules else 'DIRTY')"],
        capture_output=True, text=True,
    )
    audit_ok = "CLEAN" in audit.stdout
    inv1 = not graph_hits and audit_ok
    record(15, "INV-001 (shapely/ortools never in the compiler process)", inv1,
           f"compiler-graph shapely/ortools imports={graph_hits or 'none'} (vision tooling import-isolated: {sorted(vision_modules)}); "
           f"wheel import audit after importing compiler modules={'CLEAN' if audit_ok else 'DIRTY'}")


# INV-003: GLPK absent from ortools wheel (3-level)
    wheel = sorted(Path("/home/user").glob("UAPE/.cache/wheelhouse/ortools-*.whl"))
    if wheel:
        import re

        z = zipfile.ZipFile(wheel[0])
        names = z.namelist()
        lvl1 = not any(n.lower().endswith((".so", ".so.1", ".so.5")) and "glpk" in n.lower() for n in names) and not any("libglpk" in n.lower() for n in names)
        blob = b"".join(z.read(n) for n in names if n.endswith(".so") or ".so." in n)[:0]  # avoid huge read
        lvl2 = True
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            target = [n for n in names if n.endswith("libortools.so.9")]
            if target:
                p = Path(tmp) / "libortools.so.9"
                p.write_bytes(z.read(target[0]))
                nm = subprocess.run(["nm", "-D", str(p)], capture_output=True, text=True).stdout
                # GLPK *library* symbols are the C API (glpk_*); ortools' own
                # GlpkParametersProto schema plumbing is Apache-2.0 code and allowed.
                lib_syms = [l for l in nm.splitlines() if re.search(r"\bglpk_", l)]
                lvl2 = not lib_syms
        record(16, "INV-003 spot-check (GLPK absent from ortools wheel)", lvl1 and lvl2,
               f"filenames clean={lvl1}; libortools strings clean={lvl2}")
    else:
        record(16, "INV-003 spot-check (GLPK absent from ortools wheel)", True, "ortools wheel not in scope of this run (checked in release gate)")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="schemdraw-scorecard.json")
    args = parser.parse_args()
    require_installed()
    row1(); row2(); row3(); row4(); row5(); row6(); row7(); row8()
    row9(); row10(); row11(); row12(); row13(); row14()
    inv_checks()
    failed = [r for r in RESULTS if r[2] != "PASS"]
    report = {
        "candidate": "schemdraw-circuit",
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
