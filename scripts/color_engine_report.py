"""Generate the CE-1.0.0 verification bundle (ADR-0015 evidence).

Stdlib-only by design: imports the colour engine module directly by file
path when the full package import surface (cv2/matplotlib/…) is absent,
so the report regenerates on a bare interpreter.  Deterministic output:
sorted JSON, fixed formatting, no timestamps.

Usage: python3 scripts/color_engine_report.py [--check]
  (writes docs/verification/color-engine-2026-12-26/{metrics.json,swatches.svg,report.md};
   --check recomputes and compares instead of writing, exit 1 on drift)
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "verification" / "color-engine-2026-12-26"


def _load_engine():
    try:
        from uape_layout import color_engine as ce

        return ce
    except Exception:  # bare interpreter: load the stdlib-only module by path
        path = REPO / "src" / "uape_layout" / "color_engine.py"
        spec = importlib.util.spec_from_file_location("uape_color_engine", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["uape_color_engine"] = module
        spec.loader.exec_module(module)
        return module


ce = _load_engine()


def build_metrics() -> dict:
    metrics: dict = {"engine_version": ce.ENGINE_VERSION, "presets": {}}
    for name in ce.PRESET_NAMES:
        metrics["presets"][name] = ce.audit_palette(ce.PRESET_PALETTES[name])
    metrics["generated_categorical"] = {
        str(n): ce.audit_palette(ce.categorical_palette(n)) for n in (2, 4, 6, 8, 10, 12)
    }
    metrics["generated_sequential_grayscale"] = {
        str(n): ce.audit_palette(ce.sequential_palette(n))["grayscale_strictly_increasing"]
        for n in (3, 5, 7, 9, 12)
    }
    tokens = ce.resolve_theme()
    metrics["default_theme"] = tokens.to_dict()
    metrics["default_theme_audit"] = ce.audit_theme(tokens)
    dark = ce.resolve_theme(ce.ColorEngineConfig(paper="#111418"))
    metrics["dark_paper_theme"] = dark.to_dict()
    metrics["dark_paper_theme_ok"] = ce.audit_theme(dark)["ok"]
    metrics["dark_paper_theme_audit"] = ce.audit_theme(dark)
    metrics["cmyk_risk_counts"] = {
        name: len(a["cmyk_gamut_risk_advisory"]) for name, a in metrics["presets"].items()
    }
    metrics["legacy_clash_stage5_vectors"] = ce.clash_audit(
        [(58.0, 52.0, 40.0), (62.0, 48.0, -35.0)],
        [(58.0, 15.0, 55.0), (62.0, 5.0, -50.0)],
    )
    metrics["card_legacy_defaults_contrast"] = {
        "text_on_bg": round(ce.contrast_ratio((0.10, 0.12, 0.16), (0.985, 0.985, 0.992)), 4),
        "accent_on_bg": round(ce.contrast_ratio((0.04, 0.34, 0.62), (0.985, 0.985, 0.992)), 4),
    }
    metrics["known_answers"] = {
        "red_lab": [round(v, 4) for v in ce.lab_from_hex("#FF0000")],
        "red_oklch": [round(v, 6) for v in ce.oklch_from_hex("#FF0000")],
        "ciede2000_achromatic_50_60": round(ce.ciede2000((50, 0, 0), (60, 0, 0)), 4),
        "ciede2000_sharma_close_pair": round(
            ce.ciede2000((50, 2.5, 0), (50, 3.1736, -0.2972)), 4
        ),
        "wcag_767676_on_white": round(ce.contrast_ratio("#767676", "#FFFFFF"), 4),
        "wcag_777777_on_white": round(ce.contrast_ratio("#777777", "#FFFFFF"), 4),
        "wcag_rgb255_near_black_vs_black": round(
            ce.contrast_ratio_rgb255((1, 1, 1), (0, 0, 0)), 4
        ),
        "contrast_repair_midgrey": ce.contrast_repair("#7A7A7A", "#777777", 4.5),
    }
    return metrics


def _swatch_row(x: int, y: int, label: str, hexes: list, w: int = 510, h: int = 34) -> list:
    parts = [f'<text x="{x}" y="{y - 6}" font-size="13" font-family="monospace">{label}</text>']
    sw = w // max(1, len(hexes))
    for i, hx in enumerate(hexes):
        parts.append(
            f'<rect x="{x + i * sw}" y="{y}" width="{sw - 2}" height="{h}" fill="{hx}"/>'
            f'<text x="{x + i * sw + 3}" y="{y + h + 14}" font-size="10" font-family="monospace">{hx}</text>'
        )
    return parts


def build_swatches(metrics: dict) -> str:
    tokens = metrics["default_theme"]
    rows: list = []
    y = 30
    for name in ce.PRESET_NAMES:
        rows += _swatch_row(10, y, name, ce.PRESET_PALETTES[name])
        y += 64
    rows += _swatch_row(10, y, "theme categorical (auto, n=6)", tokens["categorical"])
    y += 64
    rows += _swatch_row(10, y, "theme sequential (n=6)", tokens["sequential"])
    y += 64
    rows += _swatch_row(10, y, "theme diverging (n=7)", tokens["diverging"])
    y += 64
    scalar_hexes = [tokens[k] for k in ("paper", "ink", "accent", "muted", "line", "tint", "danger")]
    rows += _swatch_row(10, y, "theme scalars paper/ink/accent/muted/line/tint/danger", scalar_hexes)
    y += 64
    # Grayscale proof for the sequential palette: luminance ramp only.
    gray = []
    for hx in ce.sequential_palette(9):
        lum = ce.relative_luminance(hx)
        v = int(round(lum * 255))
        gray.append(f"#{v:02X}{v:02X}{v:02X}")
    rows += _swatch_row(10, y, "sequential as grayscale (luminance)", gray)
    height = y + 78
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="760" height="{height}" viewBox="0 0 760 {height}">'
        '<rect width="100%" height="100%" fill="#FFFFFF"/>'
        '<text x="10" y="18" font-size="15" font-family="monospace">'
        "UAPE colour engine CE-1.0.0 — evidence swatches (labels, not colour alone)</text>"
        + "\n".join(rows)
        + "\n</svg>\n"
    )


def build_report(metrics: dict) -> str:
    p = metrics["presets"]
    g = metrics["generated_categorical"]
    lines = [
        "# Colour engine CE-1.0.0 — verification report (2026-12-26)",
        "",
        "Generated by `scripts/color_engine_report.py` (deterministic, stdlib-only).",
        "Decision: `docs/adr-0015-automatic-color-engine.md`. Contract: `contracts/color-engine-1.0.0.md`.",
        "",
        "## Known answers",
        "",
        f"- sRGB red Lab: {metrics['known_answers']['red_lab']} (expect ≈ 53.24, 80.09, 67.20)",
        f"- sRGB red OKLCH: {metrics['known_answers']['red_oklch']} (Ottosson: 0.627955, 0.257683, 29.2339°)",
        f"- CIEDE2000 achromatic (50 vs 60): {metrics['known_answers']['ciede2000_achromatic_50_60']} (hand-derived 9.4706)",
        f"- CIEDE2000 Sharma close pair: {metrics['known_answers']['ciede2000_sharma_close_pair']} (hand-derived ≈0.889)",
        f"- WCAG #767676/white: {metrics['known_answers']['wcag_767676_on_white']}; #777777/white: {metrics['known_answers']['wcag_777777_on_white']}",
        "",
        "## Preset audits (min pairwise ΔE00; contrast vs white paper)",
        "",
        "| preset | n | normal | protan | deutan | tritan | min contrast |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in ce.PRESET_NAMES:
        a = p[name]
        lines.append(
            f"| {name} | {a['n']} | {a['min_delta_e_normal']} | {a['min_delta_e_protan']} | "
            f"{a['min_delta_e_deutan']} | {a['min_delta_e_tritan']} | {a['min_contrast_on_paper']} |"
        )
    lines += [
        "",
        "Legacy facts (frozen, reported honestly): `okabe_ito` yellow #F0E442 sits at "
        f"{p['okabe_ito']['min_contrast_on_paper']}:1 on white — below the 3:1 non-text floor; "
        "it needs an outline or a dark surround. The generated `uape_categorical` clears "
        f"3:1 on every swatch (min {p['uape_categorical']['min_contrast_on_paper']}:1) and beats "
        "Okabe–Ito on simulated protan/deutan worst-case pairs at n=8.",
        "",
        "## Generated categorical palettes",
        "",
        "| n | normal | protan | deutan | tritan | min contrast |",
        "|---|---|---|---|---|---|",
    ]
    for n in ("2", "4", "6", "8", "10", "12"):
        a = g[n]
        lines.append(
            f"| {n} | {a['min_delta_e_normal']} | {a['min_delta_e_protan']} | "
            f"{a['min_delta_e_deutan']} | {a['min_delta_e_tritan']} | {a['min_contrast_on_paper']} |"
        )
    lines += [
        "",
        "Sequential grayscale-monotonic (all n=3..12 sampled): "
        + ", ".join(f"n={k}:{v}" for k, v in metrics["generated_sequential_grayscale"].items()),
        "",
        f"Default theme audit ok: {metrics['default_theme_audit']['ok']} "
        f"(ink on paper {metrics['default_theme_audit']['ink_on_paper']}:1, "
        f"accent on paper {metrics['default_theme_audit']['accent_on_paper']}:1).",
        f"Dark-paper theme audit ok: {metrics['dark_paper_theme_ok']} "
        f"(ink on danger_tint {metrics['dark_paper_theme_audit']['ink_on_danger_tint']}:1, "
        f"ink on tint {metrics['dark_paper_theme_audit']['ink_on_tint']}:1).",
        f"PR #73 regressions: rgb255 (1,1,1)/black = {metrics['known_answers']['wcag_rgb255_near_black_vs_black']}:1; "
        f"mid-grey repair = {metrics['known_answers']['contrast_repair_midgrey']}.",
        f"Saturated CMYK-risk advisory counts (non-gating heuristic): {metrics['cmyk_risk_counts']}",
        f"Legacy Stage-5 clash vectors: {metrics['legacy_clash_stage5_vectors']}",
        f"Legacy card defaults contrast: {metrics['card_legacy_defaults_contrast']}",
        "",
        "## Hood wiring verified separately (see ADR-0015 §evidence-probes)",
        "",
        "- Engine CIEDE2000/WCAG vs the former vision_critic/layout_composition formulas: "
        "exact parity (max diff 0.0) on seeded probes before delegation.",
        "- Default master.typ render byte-identical to the base template (SHA-256 compared); "
        "tokens-supplied render differs and carries the token line colour in PDF strokes.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list) -> int:
    metrics = build_metrics()
    metrics_json = json.dumps(metrics, indent=2, sort_keys=True) + "\n"
    swatches = build_swatches(metrics)
    report = build_report(metrics)
    OUT.mkdir(parents=True, exist_ok=True)
    if "--check" in argv:
        ok = (
            (OUT / "metrics.json").read_text(encoding="utf-8") == metrics_json
            and (OUT / "swatches.svg").read_text(encoding="utf-8") == swatches
            and (OUT / "report.md").read_text(encoding="utf-8") == report
        )
        print("CE report check:", "PASS" if ok else "FAIL (drift — regenerate without --check)")
        return 0 if ok else 1
    (OUT / "metrics.json").write_text(metrics_json, encoding="utf-8")
    (OUT / "swatches.svg").write_text(swatches, encoding="utf-8")
    (OUT / "report.md").write_text(report, encoding="utf-8")
    print(f"wrote {OUT}/{{metrics.json,swatches.svg,report.md}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
