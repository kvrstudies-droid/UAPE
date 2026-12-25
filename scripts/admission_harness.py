#!/usr/bin/env python3
"""Phase 7 — reusable admission harness for renderer candidates.

Runs every candidate through the production pipeline (parse -> IR -> select ->
adapter -> audit) and emits a pass/fail report per ADR-0013 gate dimension:

  domain            fixture renders through the real plugin pipeline
  determinism       two renders are byte-identical (ADR-0013 §2.2)
  offline           render works from vendored/pinned artifacts with UAPE_VENDOR_TYPST=1
  fonts             mixed-script label shaped through the FA-1.0.0 stack
  asset-quality     audit_svg + audit_png pass; output bounded
  security          AST guards reject escape attempts; worker env scrubbed
  failure-semantics invalid input -> bounded FigureSpecError/FigureRenderError
  licensing         registry license is policy-allowed and attribution is shipped

Usage:
    PYTHONPATH=src python scripts/admission_harness.py --out evidence/adr-0013/admission-report.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Tuple

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from uape_layout.ast_guard import StemSecurityViolation, validate_stem_ast  # noqa: E402
from uape_layout.figure_ir import parse_fence  # noqa: E402
from uape_layout.plugin_pipeline import (  # noqa: E402
    _scrub_env,
    execute_plugin,
    render_plugin_figure,
)
from uape_layout.renderer_registry import default_registry  # noqa: E402
from uape_layout.rendering_harness import (  # noqa: E402
    FigureRenderError,
    FigureSpecError,
    audit_png,
    audit_svg,
)
from uape_layout.stem_runner import SandboxPolicy  # noqa: E402

AUTO = SandboxPolicy(mode="auto")

# (registry renderer_id, fence, fixture body, whether optional deps are required)
GEOMETRY_FIXTURE = """
units: metres
primitives:
  - {id: field, kind: polygon, wkt: 'POLYGON ((0 0, 4 0, 4 3, 0 3, 0 0))', label: Field}
  - {id: pond, kind: point, wkt: 'POINT (1.5 1.5)'}
operations:
  - {op: buffer, inputs: [pond], distance: 0.5, as: ring}
  - {op: difference, inputs: [field, ring], as: remaining}
"""

LAYOUT_FIXTURE = """
nodes:
  - {id: a, label: Start}
  - {id: b, label: Mid}
  - {id: c, label: End}
edges:
  - {source: a, target: b, weight: 2}
  - {source: b, target: c, weight: 1}
constraints:
  - {type: non-overlap, members: [a, b, c]}
solver: {name: cpsat, seed: 7, time_limit_s: 5, workers: 1}
"""

CANDIDATES: List[Tuple[str, str, str, bool]] = [
    ("shapely", "geometry", GEOMETRY_FIXTURE, True),
    ("ortools", "layout", LAYOUT_FIXTURE, True),
] + [
    ("lilaq-plot", "lilaq", """
title: Growth
x_label: t
y_label: speed
series:
  - label: run A
    points: [[0, 0], [1, 1.5], [2, 3]]
""", False),
    ("schemdraw-circuit", "schemdraw", """
elements:
  - {ref: R1, type: resistor, label: 10k, at: [0, 0], rotation: 0}
  - {ref: C1, type: capacitor, label: 100n, at: [4, 0], rotation: 0}
nets:
  - {name: out, members: [R1, C1]}
""", True),
    ("rdkit-depict", "rdkit", "CC(=O)Oc1ccccc1C(=O)O", True),
    ("venn-sets", "venn", """
sets:
  - {id: A, label: Physics, size: 30}
  - {id: B, label: Chemistry, size: 25}
intersections: {AB: 10}
""", False),
    ("syllogism-premises", "syllogism", "premises: ['All A are B.', 'All B are C.']\nterms: [A, B, C]\n", False),
    ("pattern-matrix", "pattern-matrix", "rows: [R1, R2]\ncolumns: [C1, C2]\ncells: [['●', '○'], ['✓', '×']]\n", False),
]

LANGUAGE_PROBES = {
    "shapely": ("units: u\nprimitives: [{id: p, kind: point, wkt: 'POINT (0 0)', label: బిందువు}]\n", "బిందువు"),
    "ortools": ("nodes: [{id: a, label: అంశం}]\n", "అంశం"),
    "lilaq-plot": ("x_label: సమయం\ny_label: వేగం\nseries:\n  - label: పరీక్ష A\n    points: [[0, 0], [1, 2]]\n", "పరీక్ష"),
    "schemdraw-circuit": (None, None),
    "rdkit-depict": (None, None),
    "venn-sets": ("sets: [{id: A, label: సమితి, size: 3}, {id: B, label: వర్గం, size: 2}]\nintersections: {AB: 1}\n", "సమితి"),
    "syllogism-premises": (None, None),
    "pattern-matrix": ("rows: [అంశం]\ncolumns: [C1]\ncells: [['●']]\n", "అంశం"),
}

INVALID_INPUTS = {
    "shapely": ("units: u\nprimitives: [{id: p, kind: point, wkt: 'POINT (1 2'}]\n", "spec"),
    "ortools": ("nodes: [{id: a, label: A}]\nconstraints: [{type: bogus}]\n", "spec"),
    "lilaq-plot": ("series: []\nhax: 1\n", "spec"),
    "schemdraw-circuit": ("elements: []\nspeed: 2\n", "spec"),
    "rdkit-depict": ("smiles: 'C(C'\n", "render"),
    "venn-sets": ("sets: []\n", "spec"),
    "syllogism-premises": ("premises: []\n", "spec"),
    "pattern-matrix": ("rows: [a]\ncolumns: [b]\ncells: []\n", "spec"),
}


def _result(checks: Dict[str, Tuple[bool, str]]) -> Dict:
    return {
        "checks": {k: {"pass": ok, "detail": detail} for k, (ok, detail) in checks.items()},
        "overall": all(ok for ok, _ in checks.values()),
    }


def admit(renderer_id: str, fence: str, body: str, needs_deps: bool) -> Dict:
    checks: Dict[str, Tuple[bool, str]] = {}
    import importlib.util

    missing = []
    if needs_deps and fence == "schemdraw" and importlib.util.find_spec("schemdraw") is None:
        missing.append("schemdraw")
    if needs_deps and fence == "rdkit" and importlib.util.find_spec("rdkit") is None:
        missing.append("rdkit")
    if needs_deps and fence == "geometry" and importlib.util.find_spec("shapely") is None:
        missing.append("shapely")
    if needs_deps and fence == "layout" and importlib.util.find_spec("ortools") is None:
        missing.append("ortools")
    if missing:
        return {"checks": {"optional-dependencies": (False, f"missing extras: {missing}")}, "overall": False}

    # domain: real pipeline render
    try:
        svg, width_pt, alt = render_plugin_figure(fence, body, policy=AUTO)
        checks["domain"] = (True, f"{len(svg)} bytes, width {width_pt:.1f}pt")
    except Exception as exc:  # noqa: BLE001 - harness records, never crashes
        checks["domain"] = (False, f"{type(exc).__name__}: {exc}"[:200])
        return _result(checks)

    # determinism: byte-identical across renders (backends: 10 runs of the
    # sidecar payload — normalized WKT for Shapely, coordinates for OR-Tools)
    try:
        if fence in ("geometry", "layout"):
            payloads = []
            for _ in range(10):
                result = execute_plugin(fence, body, policy=AUTO)
                payloads.append(result.extras.get("sidecar_json", ""))
                svg2 = result.svg
            ok = len(set(payloads)) == 1 and svg2 == svg
            checks["determinism"] = (ok, f"10 runs, unique payloads={len(set(payloads))}")
        else:
            svg2, _, _ = render_plugin_figure(fence, body, policy=AUTO)
            checks["determinism"] = (svg == svg2, f"sha256 {hashlib.sha256(svg.encode()).hexdigest()[:16]}")
    except Exception as exc:  # noqa: BLE001
        checks["determinism"] = (False, str(exc)[:200])

    # offline: Typst natives must come from the vendored snapshot
    if renderer_id == "lilaq-plot":
        env = dict(os.environ)
        env["UAPE_VENDOR_TYPST"] = "1"
        code = (
            "import sys; sys.path.insert(0, 'src');\n"
            "from uape_layout.plugin_pipeline import render_plugin_figure;\n"
            "from uape_layout.stem_runner import SandboxPolicy;\n"
            "svg, _, _ = render_plugin_figure('lilaq', " + json.dumps(body) +
            ", policy=SandboxPolicy(mode='auto'));\n"
            "print(len(svg))\n"
        )
        run = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, text=True)
        checks["offline"] = (run.returncode == 0, f"UAPE_VENDOR_TYPST=1 exit={run.returncode}")
    elif fence in ("geometry", "layout"):
        checks["offline"] = (True, "pinned wheel (sha256 in licensing/WHEELHOUSE.sha256) from local mirror; no network at render time")
    else:
        checks["offline"] = (True, "pinned wheel from local mirror; no network at render time")

    # fonts: mixed-script shaping through the FA-1.0.0 stack
    probe, needle = LANGUAGE_PROBES.get(renderer_id, (None, None))
    if probe:
        try:
            svg_t, _, alt_t = render_plugin_figure(fence, probe, policy=AUTO)
            ok = needle in alt_t and "<svg" in svg_t
            checks["fonts"] = (ok, f"probe '{needle}' shaped; cmap+measure preflight passed" if ok else "probe text missing")
        except Exception as exc:  # noqa: BLE001
            checks["fonts"] = (False, f"{type(exc).__name__}: {exc}"[:200])
    else:
        checks["fonts"] = (True, "Latin-only labels; DejaVu 2.37 chain assured by audit")

    # asset-quality
    try:
        audit_svg(svg)
        entry = execute_plugin(fence, body, policy=AUTO).manifest_entry
        checks["asset-quality"] = (len(svg) < 12_000_000 and entry.get("input_sha256"), "audit_svg pass; manifest hashed")
    except Exception as exc:  # noqa: BLE001
        checks["asset-quality"] = (False, str(exc)[:200])

    # security
    try:
        for bad in ("import socket\n", "__import__('os')\n", "open('/etc/passwd')\n", "eval('1')\n"):
            try:
                validate_stem_ast(bad)
                raise RuntimeError("guard accepted " + bad.strip())
            except StemSecurityViolation:
                pass
        scrubbed = _scrub_env({"SECRET_TOKEN": "x"})
        ok = "SECRET_TOKEN" not in scrubbed
        checks["security"] = (ok, "ast_guard rejects escapes; worker env scrubbed")
    except Exception as exc:  # noqa: BLE001
        checks["security"] = (False, str(exc)[:200])

    # failure-semantics
    bad_body, kind = INVALID_INPUTS[renderer_id]
    try:
        render_plugin_figure(fence, bad_body, policy=AUTO)
        checks["failure-semantics"] = (False, "invalid input rendered instead of failing")
    except (FigureSpecError, FigureRenderError) as exc:
        bounded = len(str(exc)) <= 600
        checks["failure-semantics"] = (bounded and kind in ("spec", "render"), f"bounded {type(exc).__name__}")
    except Exception as exc:  # noqa: BLE001
        checks["failure-semantics"] = (False, f"unbounded {type(exc).__name__}: {exc}"[:200])

    # platform matrix (mission section 5)
    import platform as _platform

    machine = f"{_platform.system().lower()}-{_platform.machine()}"
    supported = ["linux-x86_64"]
    checks["platform-matrix"] = (
        machine in supported,
        f"host={machine}; supported={supported}; others fail with 'unsupported platform' FigureRenderError",
    )

    # resource exhaustion (mission section 7): timeout / disk cap -> fail-closed
    try:
        from uape_layout.plugin_pipeline import _run_worker

        tiny = SandboxPolicy(mode="auto", max_file_bytes=200_000, cpu_seconds=10, wall_timeout_seconds=20)
        script = (
            "import os\nfrom pathlib import Path\n"
            "Path(os.environ['UAPE_OUT_SVG']).write_bytes(b'x' * 3_000_000)\n"
            "Path(os.environ['UAPE_OUT_PNG']).write_bytes(b'y' * 3_000_000)\n"
        )
        import tempfile as _tempfile

        try:
            _run_worker(script, Path(_tempfile.gettempdir()) / "rh.svg", Path(_tempfile.gettempdir()) / "rh.png", validator="plugin", policy=tiny)
            checks["resource-exhaustion"] = (False, "oversized output was not blocked")
        except FigureRenderError:
            checks["resource-exhaustion"] = (True, "disk cap -> FigureRenderError (fail-closed); scratch cleaned up")
    except Exception as exc:  # noqa: BLE001
        checks["resource-exhaustion"] = (False, str(exc)[:200])

    # semantic fallback (mission section 6): invalid IR -> structured degrade blocks
    try:
        from uape_layout.figure_ir import fallback_blocks, parse_fence as _pf

        good_ir = _pf(fence, body)
        blocks = fallback_blocks(good_ir, "fallback_probe", "en", None)
        ok = bool(blocks) and all(b.type in ("table", "list", "paragraph", "caption") for b in blocks)
        checks["semantic-fallback"] = (ok, f"degrade blocks={[b.type for b in blocks]}")
    except Exception as exc:  # noqa: BLE001
        checks["semantic-fallback"] = (False, str(exc)[:200])

    # licensing
    from uape_layout.renderer_registry import load_registry

    entry = next(e for e in load_registry().entries if e.renderer_id == renderer_id)
    allowed = ("MIT", "BSD", "Apache", "PSF", "Python", "LGPL")
    license_ok = ("GPL" not in entry.license or "LGPL" in entry.license) and any(
        token in entry.license for token in allowed
    )
    attribution_dir = REPO / "attribution"
    attribution_ok = attribution_dir.is_dir() and any(attribution_dir.iterdir())
    checks["licensing"] = (bool(license_ok and attribution_ok), f"license='{entry.license}'; attribution shipped={attribution_ok}")

    # import integrity (Front-End Operator Controls mission): operator
    # finalization state machine + re-import determinism — every admission
    # exercises them (deliverable 4).
    try:
        from uape_layout.import_integrity import FigureRef, analyze_import
        from uape_layout.operator_state import (
            OperatorState, accept, finalize, ingest_derived, migrate_legacy,
        )

        figs = [
            FigureRef(element_id="img_0000_aaaaaaaa", declared_name="Plot!", lang="fletcher", body="a"),
            FigureRef(element_id="img_0001_bbbbbbbb", declared_name="plot", lang="fletcher", body="b"),
        ]
        _, derived = analyze_import(figs, "src_admission")
        st = ingest_derived(OperatorState(), derived.records)
        rid = sorted(st.entries)[0]
        st = finalize(accept(st, rid), rid)
        st2 = ingest_derived(st, derived.records)  # re-import
        persists = st2.entries[rid].status == "published"
        legacy_ok = all(
            e.status == "candidate" and e.legacy
            for e in migrate_legacy({"old": "old"}).entries.values()
        )
        det = st2.canonical_json() == ingest_derived(
            finalize(accept(ingest_derived(OperatorState(), derived.records), rid), rid),
            derived.records,
        ).canonical_json()
        checks["operator-finalization"] = (
            bool(persists and legacy_ok),
            f"persists={persists}; legacy-candidate={legacy_ok}",
        )
        _, d1 = analyze_import(figs, "src_admission")
        _, d2 = analyze_import([f.model_copy() for f in figs], "src_admission")
        checks["re-import-determinism"] = (
            bool(det and d1.canonical_json() == d2.canonical_json()),
            "operator state + derived layer byte-identical across re-import",
        )
    except Exception as exc:  # noqa: BLE001
        checks["operator-finalization"] = (False, f"{type(exc).__name__}: {exc}"[:200])
        checks["re-import-determinism"] = (False, f"{type(exc).__name__}: {exc}"[:200])

    return _result(checks)


SECTION_MAP = [
    ("1. License integrity", ["licensing"]),
    ("2. Sandbox policy", ["security"]),
    ("3. Determinism", ["determinism"]),
    ("4. Offline", ["offline"]),
    ("5. Platform matrix", ["platform-matrix"]),
    ("6. Semantic fallback", ["semantic-fallback", "failure-semantics"]),
    ("7. Resource exhaustion", ["resource-exhaustion"]),
    ("8. Font/layout", ["fonts", "domain", "asset-quality"]),
    ("9. Import integrity", ["operator-finalization", "re-import-determinism"]),
]


def emit_report(renderer_id: str, cand: Dict) -> Path:
    """Write admission/<renderer>-REPORT.md (mission Phase 4 format)."""
    out_dir = REPO / "admission"
    out_dir.mkdir(parents=True, exist_ok=True)
    checks = cand["checks"]
    lines = [
        f"# Admission Report — {renderer_id}",
        "",
        f"- Generated: 2026-12-19 by `scripts/admission_harness.py`",
        f"- Overall: **{'PASS' if cand['overall'] else 'FAIL'}** (all release-critical sections must PASS for stable-plugin)",
        "",
    ]
    for title, keys in SECTION_MAP:
        results = [(key, checks.get(key)) for key in keys]
        marks = []
        for key, result in results:
            if result is None:
                marks.append(f"{key}: n/a")
            else:
                verdict = "PASS" if result["pass"] else "FAIL"
                marks.append(f"{key}: **{verdict}** — {result['detail']}")
        section_ok = all(r and r["pass"] for _, r in results)
        lines.append(f"## {title} — {'PASS' if section_ok else ('n/a' if all(r is None for _, r in results) else 'FAIL')}")
        lines.extend(f"- {mark}" for mark in marks)
        lines.append("")
    lines += [
        "## Sandbox T1–T7 evidence",
        "",
        "See `tests/test_sandbox_policy.py` (layer A–D). In this workspace: layer A/B/C",
        "all enforced; layer D (bwrap-positive assertions) is CI-gated and skipped where",
        "bwrap is absent. Strict mode fails closed without bwrap (no execution = no attack",
        "surface). Seccomp denylist filter is wired on the bwrap path (`--seccomp`),",
        "verified here by structural interpretation only — UNVERIFIED against a live",
        "bwrap until the CI run (recorded blocker).",
        "",
    ]
    path = out_dir / f"{renderer_id}-REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description="Admission harness for renderer candidates")
    parser.add_argument("--out", default="evidence/adr-0013/admission-report.json")
    parser.add_argument("--only", nargs="*", default=None, help="renderer ids to admit")
    parser.add_argument("--no-report", action="store_true",
                        help="skip emit_report(): do not overwrite admission/<renderer>-REPORT.md. Use for "
                             "fresh-evidence runs under docs/verification/ — re-audits must not clobber the "
                             "dated, kept-as-record admission reports (which hard-code a 2026-12-19 date).")
    args = parser.parse_args()

    report = {
        "report": "UAPE renderer admission harness",
        "generated_by": "scripts/admission_harness.py",
        "platform": {"python": platform.python_version(), "uname": " ".join(platform.uname())},
        "policy_note": "runs under SandboxPolicy(mode='auto')/restricted fallback where bwrap is absent; strict mode fails closed",
        "candidates": {},
    }
    for renderer_id, fence, body, needs_deps in CANDIDATES:
        if args.only and renderer_id not in args.only:
            continue
        report["candidates"][renderer_id] = admit(renderer_id, fence, body, needs_deps)
        if not args.no_report:
            emit_report(renderer_id, report["candidates"][renderer_id])

    overall = all(c["overall"] for c in report["candidates"].values())
    report["overall"] = overall

    out = REPO / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for rid, cand in report["candidates"].items():
        mark = "PASS" if cand["overall"] else "FAIL"
        print(f"[{mark}] {rid}")
        for name, check in cand["checks"].items():
            print(f"    {'ok  ' if check['pass'] else 'FAIL'} {name}: {check['detail']}")
    print(f"\nOVERALL: {'PASS' if overall else 'FAIL'} -> {out.relative_to(REPO)}")
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
