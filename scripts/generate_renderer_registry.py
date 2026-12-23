#!/usr/bin/env python3
"""Deterministic generator for renderer-registry.json (Phase 2).

Single source of authoring for the machine-readable renderer registry.
Run:  python scripts/generate_renderer_registry.py
The generated ``renderer-registry.json`` (repo root) is the runtime artifact
consumed by the parser, selector, CI, release manifest, docs, and diagnostics.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

FALLBACK = (
    "IR-1.0.0 fallback order: (a) another admitted renderer for the same IR "
    "(b) semantic text/table representation (c) bounded DiagnosticCallout "
    "(d) strict-mode document rejection"
)

CORE_LIMITS = {"max_svg_bytes": 4 * 1920 * 1024, "wall_seconds": 10, "cpu_seconds": 5}
TYPST_LIMITS = {"max_svg_bytes": 4 * 1024 * 1024, "compile_wall_seconds": 30, "page_pt": [300, 220]}
SANDBOX_LIMITS = {
    "wall_seconds": 10,
    "cpu_seconds": 5,
    "memory_bytes": 1024 * 1024 * 1024,
    "max_file_bytes": 25 * 1024 * 1024,
    "policy": "strict_bwrap (fail-closed when bwrap/prlimit absent)",
}

FA = "OFL-1.1 vendored FA-1.0.0 stack (Noto Sans/Serif Telugu, Tiro Telugu; figure Latin = matplotlib DejaVu)"


def core_entry(**kw):
    base = dict(
        ir_versions=["1.0.0"],
        output_formats=["svg", "png", "pdf"],
        license="PSF-2.0 (matplotlib) + MIT (UAPE)",
        license_evidence="pyproject dependency pins; UAPE-owned code",
        resource_limits=CORE_LIMITS,
        supported_platforms=["linux-x86_64", "macos", "windows"],
        fallback_policy=FALLBACK,
        owner="field-deployment",
        promotion_status="promoted",
    )
    base.update(kw)
    return base


def main() -> None:
    entries = []

    # ------------------------------------------------------------------ core
    entries.append(
        core_entry(
            renderer_id="fletcher-diagram",
            domain="diagram",
            channel="core",
            fence_types=["fletcher"],
            python_package=None,
            execution_mode="declarative",
            license="MIT (UAPE)",
            license_evidence="in-repo declarative renderer (markdown_figures.py)",
            native_requirements=[FA],
            test_fixtures=["tests/test_markdown_figures.py"],
            known_limitations=["LR DAGs only; no parallel edges; no cycles"],
        )
    )
    entries.append(
        core_entry(
            renderer_id="vega-lite-bar",
            domain="plotting",
            channel="core",
            fence_types=["vega-lite"],
            execution_mode="declarative",
            license="MIT (UAPE)",
            license_evidence="in-repo declarative renderer (markdown_figures.py)",
            native_requirements=[FA],
            test_fixtures=["tests/test_markdown_figures.py"],
            known_limitations=["bar mark subset only; nominal x + quantitative y"],
        )
    )
    entries.append(
        core_entry(
            renderer_id="python-stem",
            domain="plotting",
            channel="core",
            fence_types=["python-stem"],
            python_package="matplotlib>=3.9.0,<4.0.0",
            python_extra="core",
            execution_mode="sandboxed-subprocess",
            license="PSF-2.0 (matplotlib) + MIT (UAPE)",
            license_evidence="pyproject pin; harness in-repo",
            native_requirements=["matplotlib Agg (no display)"],
            resource_limits=SANDBOX_LIMITS,
            test_fixtures=["tests/test_stage2_stem.py"],
            known_limitations=["matplotlib subset via AST deny-list; bwrap absent -> strict mode fails closed"],
        )
    )

    # ------------------------------------------------------ arena (implemented)
    def arena_entry(**kw):
        base = dict(
            ir_versions=["1.0.0"],
            channel="arena",
            promotion_status="arena",
            fallback_policy=FALLBACK,
            owner="field-deployment",
            supported_platforms=["linux-x86_64"],
        )
        base.update(kw)
        return base

    entries.append(
        arena_entry(
            renderer_id="lilaq-plot",
            domain="plotting",
            fence_types=["lilaq"],
            output_formats=["svg", "png", "pdf"],
            typst_package={
                "package": "lilaq",
                "version": "0.6.0",
                "vendor_path": "vendor_typst_packages/preview/lilaq/0.6.0",
                "tree_sha256": None,  # filled from VENDOR-RECORD.json at release time
                "license_file": "LICENSE",
                "transitive": [
                    "elembic@1.1.1 (MIT OR Apache-2.0)",
                    "komet@0.1.0 (MIT)",
                    "komet@0.2.0 (MIT)",
                    "suiji@0.5.1 (MIT)",
                    "tiptoe@0.4.0 (MIT)",
                    "zero@0.6.1 (MIT)",
                ],
            },
            license="MIT",
            license_evidence="typst/packages registry typst.toml @ fad4d991 (2026-12-19 probe)",
            attribution_record="attribution/typst-lilaq.txt (chain incl. MIT-OR-Apache elembic)",
            execution_mode="typst-native",
            resource_limits=TYPST_LIMITS,
            native_requirements=[FA, "Typst compiler 0.15.1 (typst-py 0.15.2 binding)"],
            test_fixtures=["tests/test_typst_native.py"],
            known_limitations=["line/scatter series only; Telugu labels shaped via FA stack preflight"],
        )
    )
    entries.append(
        arena_entry(
            renderer_id="schemdraw-circuit",
            domain="circuits",
            fence_types=["schemdraw"],
            output_formats=["svg", "png"],
            # PROMOTED 2026-12-19: 14-row scorecard + INV-001/003 passed on the
            # INSTALLED artifact (evidence/adr-0013/schemdraw-scorecard.json).
            channel="stable-plugin",
            promotion_status="admitted",
            python_package="schemdraw==0.23",
            python_extra="circuits",
            license="MIT",
            license_audit="licensing/AUDIT-schemdraw.md",
            transitive_license="matplotlib PSF-2.0 (rendering layer, in core already)",
            license_evidence="PyPI schemdraw 0.23 wheel sha256 b6af33cf… (2026-12-19 probe; = ADR-0013 record)",
            execution_mode="sandboxed-subprocess",
            resource_limits=SANDBOX_LIMITS,
            native_requirements=["python3 + schemdraw (pure Python; optional matplotlib extra not used)"],
            test_fixtures=["tests/test_plugin_renderers.py"],
            known_limitations=[
                "declarative element/netlist dialect (no user Python)",
                "SVG metadata normalized for byte-determinism (ADR-0013 §2.2 condition)",
            ],
        )
    )
    entries.append(
        arena_entry(
            renderer_id="rdkit-depict",
            domain="chemistry",
            fence_types=["rdkit"],
            output_formats=["svg", "png"],
            # PROMOTED 2026-12-19 (F-B4a resolved, Path A): Amadeus.ttf +
            # amadeus_font_license.txt (FontSquirrel non-license disclaimer) and
            # unlicensed Chem/Draw/FreeSans.ttf stripped from the shipped wheel
            # (scripts/strip_unlicensed_fonts.py; record: licensing/wheelhouse-mutations.json);
            # default depiction never used either font and renders byte-identical
            # output (admission/F-B4a-amadeus-resolution.md). 14-row scorecard
            # 14/14 on the INSTALLED artifact incl. row 14
            # (evidence/adr-0013/rdkit-scorecard-2026-12-19-RESOLUTION.json).
            channel="stable-plugin",
            promotion_status="admitted",
            python_package="rdkit==2026.9.3",
            python_extra="chem",
            license="BSD-3-Clause",
            license_audit="licensing/AUDIT-rdkit.md",
            transitive_license="Boost 1.85 BSL-1.0 (bundled in rdkit.libs); Cairo NOT linked in this wheel (AUDIT-rdkit.md)",
            copyleft_components=[],
            gui_license_exception="Qt-based GUI components are GPL and must never be imported; headless drawing only (verified absent: no Qt libs, no DT_NEEDED)",
            known_limitations=[
                "verified API only (Draw.MolToSVG class path on the pin)",
                "invalid SMILES fails closed to semantic fallback",
                "multi-arch: only linux-x86_64 (glibc, manylinux_2_28 cp311 wheel) is verified; macOS, Windows, linux-aarch64, musl are declared explicit-unsupported (scorecard row 4)",
                "dist-info LICENSE.md is the packager MIT text; core BSD-3 notice shipped from upstream (AUDIT-rdkit.md); unlicensed fonts stripped from the shipped wheel (attribution/rdkit.md)",
            ],
            license_evidence="PyPI rdkit 2026.9.3 upstream wheel sha256 e6076cff…; UAPE-shipped repack sha256 188df10e… (unlicensed fonts stripped, licensing/wheelhouse-mutations.json; attribution/rdkit.md)",
            execution_mode="sandboxed-subprocess",
            resource_limits=SANDBOX_LIMITS,
            native_requirements=["native C++ (manylinux_2_28 wheel) — platform/wheel review at admission"],
            test_fixtures=["tests/test_plugin_renderers.py"],
        )
    )
    entries.append(
        arena_entry(
            renderer_id="shapely",
            domain="geometry",
            ir_versions=["geometry.v1"],
            fence_types=["geometry"],
            output_formats=["svg", "png", "json"],
            python_package="shapely==2.2.0",
            python_extra="arena-geometry",
            license="BSD-3-Clause",
            license_audit="licensing/AUDIT-shapely.md",
            transitive_license="LGPL-2.1 (GEOS 3.14.1, bundled in wheel)",
            copyleft_components=["GEOS: LGPL-2.1, bundled, subprocess-only"],
            lgpl_resolution="subprocess isolation via bwrap; GEOS .so (shapely.libs/libgeos-*.so.*) remains replaceable inside sandbox; LICENSE_GEOS preserved in artifact",
            execution_mode="sandboxed-subprocess",
            resource_limits=dict(SANDBOX_LIMITS, cpu_seconds=15, wall_timeout_seconds=30),
            native_requirements=["GEOS (bundled in wheel: libgeos-d1e818bb.so.3.14.1, libgeos_c-ac38a227.so.1.20.5)"],
            fallback_policy="semantic-wkt-geojson",
            test_fixtures=["tests/test_sandbox_policy.py", "scripts/admission_harness.py"],
            known_limitations=[
                "never import in document-compiler process",
                "GEOS license notice required",
                "determinism fixture must compare normalized WKT not bytes",
                "computational backend feeding semantic IR (not a renderer)",
            ],
        )
    )
    _e = arena_entry(
            renderer_id="ortools",
            domain="layout/optimization",
            ir_versions=["layout.v1", "optimization.v1"],
            fence_types=["layout", "optimization"],
            output_formats=["svg", "png", "json"],
            python_package="ortools==9.15.6755",
            python_extra="arena-optimization",
            license="Apache-2.0",
            license_audit="licensing/AUDIT-ortools.md",
            transitive_license="EPL-2.0 (COIN-OR Cbc 2.10.12 / Cgl 0.60.9 / Clp 1.17.10 / CoinUtils 2.11.12 / Osi 0.108.11; legal sign-off pending in licensing/B1-coin-or-epl-version.md); BSD-3-Clause (protobuf, re2); Apache-2.0 (abseil, SCIP 10.0.0, SoPlex 8.0.0); MIT (HiGHS)",
            copyleft_components=[
                "CBC/CLP/Cgl/CoinUtils/Osi: EPL, bundled, subprocess-only",
                "GMP/MPFR: LGPL-3.0+, NOT present in wheel (verified absent)",
            ],
            lgpl_resolution="subprocess isolation via bwrap; bundled .so files remain replaceable; COIN-OR EPL notices shipped in licensing/notices/ (wheel itself ships none)",
            gpl_check="GLPK must be ABSENT or disabled; verified ABSENT 2026-12-19 (no lib file, zero glpk_/glp_ dynsym, 'GLPK is not available' compiled-out string)",
            execution_mode="sandboxed-subprocess",
            resource_limits=dict(SANDBOX_LIMITS, cpu_seconds=15, wall_timeout_seconds=30),
            native_requirements=["abseil", "protobuf", "re2", "COIN-OR CBC/CLP/CoinUtils/Cgl/Osi", "SCIP", "HiGHS"],
            fallback_policy="semantic-table",
            test_fixtures=["tests/test_sandbox_policy.py", "scripts/admission_harness.py"],
            known_limitations=[
                "solver determinism requires pinned seed/time/workers",
                "platform wheel matrix must be verified offline",
                "GLPK/GLP is GPLv3 and must never be enabled",
                "COIN-OR Cbc: EPL-2.0 — B1 RESOLVED 2026-12-19 (provenance-verified notice: Mizux/Cbc cmake/2.10.12 = the exact wheel pin, cross-checked coin-or/Cbc releases/2.10.12; text in licensing/notices/coin-or-Cbc-LICENSE.txt)",
                "computational backend feeding semantic IR (not a renderer)",
            ],
        )
    # PROMOTED 2026-12-19 (Resolution Edition): CI-1 cleared (run 50604764119
    # green); admission harness OVERALL PASS on the installed artifact
    # (admission/ortools-REPORT.md refreshed 2026-12-19); INV-001/002/003 hold
    # (release gate 12/12); B1 resolved (Cbc EPL-2.0, provenance-verified).
    _e["channel"] = "stable-plugin"
    _e["promotion_status"] = "admitted"
    _e.setdefault("known_limitations", []).insert(
        0, "PROMOTED 2026-12-19: CI-1 cleared (run 50604764119) + 14 rows PASS "
           "(admission/ortools-REPORT.md) + INV pins hold (release gate 12/12)")
    entries.append(_e)
    for fence, rid, domain, note in [
        ("venn", "venn-sets", "reasoning", "2–3 set proportional circles"),
        ("syllogism", "syllogism-premises", "reasoning", "premise-only Euler figures (no answer key)"),
        ("pattern-matrix", "pattern-matrix", "assessment", "verbal/non-verbal matrix items"),
    ]:
        entries.append(
            arena_entry(
                renderer_id=rid,
                domain=domain,
                fence_types=[fence],
                output_formats=["svg", "png"],
                python_package="matplotlib>=3.9.0,<4.0.0",
                python_extra="arena",
                execution_mode="sandboxed-subprocess",
                license="MIT (UAPE codegen) + PSF-2.0 (matplotlib)",
                license_evidence="in-repo codegen + existing matplotlib pin",
                resource_limits=SANDBOX_LIMITS,
                native_requirements=["matplotlib Agg"],
                test_fixtures=["tests/test_plugin_renderers.py"],
                known_limitations=[note, "arena: promote after semantic fixtures pass"],
            )
        )

    # --------------------------------------------- eligible (registered, unprobed)
    def eligible_entry(rid, domain, fence, license_, evidence, mode="typst-native", extra=None):
        entry = {
            "renderer_id": rid,
            "domain": domain,
            "channel": "arena",
            "ir_versions": ["1.0.0"],
            "fence_types": [fence],
            "output_formats": ["svg", "pdf"],
            "typst_package": {
                "package": fence,
                "version": "*",
                "vendor_path": "vendor_typst_packages/preview/<name>/<version>",
                "tree_sha256": None,
                "license_file": "LICENSE",
                "transitive": [],
            },
            "license": license_,
            "license_evidence": evidence,
            "execution_mode": mode,
            "resource_limits": TYPST_LIMITS,
            "supported_platforms": ["linux-x86_64"],
            "fallback_policy": FALLBACK,
            "test_fixtures": [],
            "owner": "field-deployment",
            "promotion_status": "eligible",
            "known_limitations": ["eligible only (ADR-0013-AMD-1 §3); unprobed; not vendored yet"],
        }
        if extra:
            entry.update(extra)
        return entry

    registry_probe = "typst/packages registry typst.toml @ fad4d991 (2026-12-19 probe, AMD-1 §1.1)"
    for rid, domain, fence, license_ in [
        ("genotypst-bio", "biology", "genotypst", "MIT (own; bundled-WASM chain flagged)"),
        ("alchemist-chem", "chemistry", "alchemist", "MIT"),
        ("finite-math", "mathematics", "finite", "MIT"),
        ("circuiteria-circuits", "circuits", "circuiteria", "Apache-2.0"),
        ("zap-circuits", "circuits", "zap", "MIT"),
        ("quill-diagrams", "diagram", "quill", "MIT"),
        ("chronos-timeline", "diagram", "chronos", "Apache-2.0"),
        ("rivet-diagrams", "diagram", "rivet", "Apache-2.0"),
        ("diagraph-graphs", "diagram", "diagraph", "MIT"),
        ("simple-plot-plotting", "plotting", "simple-plot", "MIT"),
        ("commute-diagrams", "diagram", "commute", "MIT"),
        ("truthfy-logic", "reasoning", "truthfy", "MIT"),
        ("neural-netz-ml", "diagram", "neural-netz", "MIT-0"),
        ("inknertia-physics", "physics", "inknertia", "MIT"),
        ("typed-physics-physics", "physics", "typed-physics", "MIT"),
        ("cetz-feynman-lite", "physics", "cetz-feynman-lite", "MIT (chain: cetz LGPL via RES-1)"),
        ("typed-smiles-chem", "chemistry", "typed-smiles", "MIT"),
        ("molchemist-chem", "chemistry", "molchemist", "MIT AND BSD-3-Clause AND Apache-2.0 AND (Apache-2.0 WITH LLVM-exception)"),
        ("fletcher-pkg", "diagram", "fletcher-pkg", "MIT (chain: cetz 0.5.3 LGPL-3.0-or-later via RES-1)"),
    ]:
        entries.append(eligible_entry(rid, domain, fence, license_, registry_probe))

    # cetz foundation (compile-time source under RES-1 + attribution register)
    entries.append(
        eligible_entry(
            "cetz-foundation",
            "foundational",
            "cetz",
            "LGPL-3.0-or-later",
            registry_probe + "; ELIGIBLE under RES-1 with mandatory attribution register",
            extra={
                "promotion_status": "eligible",
                "attribution_record": "attribution/typst-cetz-RES-1.txt (mandatory)",
                "known_limitations": ["RES-1 interpretation; reversal trigger = legal ruling that compile-time interpretation counts as linking"],
            },
        )
    )
    entries.append(
        eligible_entry(
            "cetz-plot-plotting",
            "plotting",
            "cetz-plot",
            "LGPL-3.0-or-later",
            registry_probe + "; ELIGIBLE under RES-1 with mandatory attribution register",
            extra={
                "promotion_status": "eligible",
                "attribution_record": "attribution/typst-cetz-RES-1.txt (mandatory)",
            },
        )
    )

    # ------------------------------------------------------------ blocked/rejected
    def blocked_entry(rid, domain, fence, license_, reason):
        return {
            "renderer_id": rid,
            "domain": domain,
            "channel": "blocked",
            "ir_versions": ["1.0.0"],
            "fence_types": [fence],
            "output_formats": [],
            "license": license_,
            "license_evidence": reason,
            "execution_mode": "typst-native",
            "resource_limits": {},
            "supported_platforms": [],
            "fallback_policy": FALLBACK,
            "test_fixtures": [],
            "owner": "field-deployment",
            "promotion_status": "blocked",
            "known_limitations": [reason],
        }

    entries.append(
        blocked_entry(
            "energy-dia", "diagram", "energy-dia", "GPL-3.0-or-later",
            "observed GPL-3.0-or-later (registry probe 2026-12-19) — rule 3 blocks GPL; brief's 'MIT' claim contradicted (AMD-1 C-A1)",
        )
    )
    entries.append(
        blocked_entry(
            "bone-diagrams", "diagram", "bone", "MPL-2.0",
            "observed MPL-2.0 (registry probe 2026-12-19) — not on rule-3 accept list; owner ruling required (AMD-1 C-A1)",
        )
    )
    entries.append(blocked_entry("typshade", "biology", "typshade", "GPL-2.0-only", "register REJECT (licence)"))
    entries.append(blocked_entry("xenopict", "chemistry", "xenopict", "GPL-3.0", "register REJECT (licence)"))
    entries.append(
        blocked_entry(
            "lcapy", "circuits", "lcapy", "LGPL-2.1 + LaTeX chain",
            "register REJECT (licence + LaTeX output chain)",
        )
    )
    entries.append(
        {
            **blocked_entry("molpic", "chemistry", "molpic", "unverifiable", "register REJECT (no verifiable artifact)"),
            "execution_mode": "sandboxed-subprocess",
        }
    )
    entries.append(
        {
            **blocked_entry("paperplot", "plotting", "paperplot", "unverifiable", "register REJECT (licence unverifiable)"),
            "execution_mode": "sandboxed-subprocess",
        }
    )

    # --------------------------------------------------------------- deferred
    def deferred_entry(rid, domain, fence, license_, trigger, mode="sandboxed-subprocess"):
        return {
            "renderer_id": rid,
            "domain": domain,
            "channel": "blocked",
            "ir_versions": ["1.0.0"],
            "fence_types": [fence],
            "output_formats": ["svg"],
            "license": license_,
            "license_evidence": f"register DEFER; trigger: {trigger}",
            "execution_mode": mode,
            "resource_limits": {},
            "supported_platforms": [],
            "fallback_policy": FALLBACK,
            "test_fixtures": [],
            "owner": "field-deployment",
            "promotion_status": "deferred",
            "known_limitations": [f"DEFER trigger: {trigger}"],
        }

    entries.append(deferred_entry("cnsplots", "plotting", "cnsplots", "BSD-3-Clause", "licence-clean dependency resolution (D-2)"))
    entries.append(deferred_entry("biopython-phylo", "biology", "bio-phylo", "Biopython License", "licence clearance"))
    entries.append(deferred_entry("dna-features-viewer", "biology", "dna-features-viewer", "MIT (chain includes Biopython)", "Biopython licence clearance"))
    entries.append(deferred_entry("iplotx", "biology", "iplotx", "MIT", "named user need + dependency approval"))
    entries.append(deferred_entry("pyvista-vector", "3D", "pyvista-vector", "MIT", "native-mass + pooch remote-helper review"))
    entries.append(deferred_entry("figworks", "circuits", "figworks", "MIT", "pure-SVG circuit path evidenced (RES-3)"))
    entries.append(deferred_entry("vecwire", "circuits", "vecwire", "MIT", "Python >=3.12 + maturity"))
    entries.append(deferred_entry("gatefold", "quantum", "gatefold", "MIT", "first quantum-content intake"))
    entries.append(deferred_entry("floe", "layout", "floe", "MIT", "layout-system rebuild scheduled"))

    registry = {
        "schema_version": "1.0.0",
        "ir_version": "1.0.0",
        "generated": "2026-12-19 (scripts/generate_renderer_registry.py)",
        "entries": entries,
    }
    out = REPO_ROOT / "renderer-registry.json"
    out.write_text(json.dumps(registry, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(entries)} entries)")


if __name__ == "__main__":
    main()
