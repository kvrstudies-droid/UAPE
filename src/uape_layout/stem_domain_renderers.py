"""Opt-in, data-only adapters for approved STEM figure renderers.

No user Python is evaluated here. Inputs are declarative YAML (circuits) or a
single SMILES string (molecules); output is audited static SVG.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

import typst

import yaml

from uape_layout.rendering_harness import FigureOutputError, FigureSpecError, audit_svg


_CIRCUIT_ELEMENTS = {
    "resistor": "Resistor",
    "capacitor": "Capacitor",
    "inductor": "Inductor",
    "battery": "Battery",
    "source_v": "SourceV",
    "diode": "Diode",
    "led": "LED",
    "ground": "Ground",
    "lamp": "Lamp",
    "switch": "Switch",
    "line": "Line",
}


def render_schemdraw(code: str) -> tuple[str, str]:
    """Render a restricted vertical/horizontal list circuit from YAML."""
    data: Any = yaml.safe_load(code)
    if not isinstance(data, dict) or set(data) - {"elements", "direction"}:
        raise FigureSpecError("schemdraw input must contain only 'elements' and optional 'direction'.")
    direction = data.get("direction", "right")
    if direction not in {"right", "down"}:
        raise FigureSpecError("schemdraw direction must be 'right' or 'down'.")
    elements = data.get("elements")
    if not isinstance(elements, list) or not elements or len(elements) > 64:
        raise FigureSpecError("schemdraw requires 1 to 64 declared elements.")

    try:
        import schemdraw
        import schemdraw.elements as elm
    except ImportError as exc:
        raise FigureOutputError("Optional 'stem-electrical' extra is not installed.") from exc

    drawing = schemdraw.Drawing(show=False)
    components: list[str] = []
    for index, spec in enumerate(elements):
        if not isinstance(spec, dict) or set(spec) - {"type", "label"}:
            raise FigureSpecError(f"schemdraw element {index} must contain only type and optional label.")
        kind = spec.get("type")
        if kind not in _CIRCUIT_ELEMENTS:
            raise FigureSpecError(f"Unsupported schemdraw element type at index {index}.")
        cls = getattr(elm, _CIRCUIT_ELEMENTS[kind], None)
        if cls is None:
            raise FigureSpecError(f"schemdraw element {kind!r} is unavailable in the pinned version.")
        label = spec.get("label", "")
        if not isinstance(label, str) or len(label) > 120 or any(ord(c) < 32 for c in label):
            raise FigureSpecError(f"schemdraw label at index {index} must be plain text up to 120 characters.")
        element = cls()
        if label:
            element = element.label(label)
            components.append(f"{kind} ({label})")
        else:
            components.append(str(kind))
        if direction == "down":
            element = element.down()
        drawing += element
    try:
        svg = drawing.get_imagedata("svg").decode("utf-8")
    except Exception as exc:
        raise FigureOutputError("Schemdraw failed to produce SVG.") from exc
    # Normalize Matplotlib's random SVG element IDs, including every matching
    # url(#...) reference. This is the approved byte-determinism control; leave
    # all drawing geometry and text untouched.
    ids: dict[str, str] = {}
    def stable_id(match: re.Match[str]) -> str:
        value = match.group(0)
        if value not in ids:
            ids[value] = f"p{len(ids):010d}"
        return ids[value]
    svg = re.sub(r"\bp[0-9a-f]{10}\b", stable_id, svg)
    svg = re.sub(r"<dc:date>.*?</dc:date>", "", svg, flags=re.DOTALL)
    audit_svg(svg)
    alt = "Electrical circuit diagram. Components in displayed order: " + ", ".join(components) + "."
    return svg, alt


def render_rdkit(code: str) -> tuple[str, str]:
    """Render a single SMILES molecule using the verified SVG API."""
    smiles = code.strip()
    if not smiles or len(smiles) > 4096 or "\n" in smiles:
        raise FigureSpecError("rdkit input must be one non-empty SMILES line up to 4096 characters.")
    try:
        from rdkit import Chem
        from rdkit.Chem import Draw
    except ImportError as exc:
        raise FigureOutputError("Optional 'stem-chemistry' extra is not installed.") from exc
    molecule = Chem.MolFromSmiles(smiles)
    if molecule is None:
        raise FigureSpecError("RDKit could not parse the supplied SMILES.")
    try:
        svg = Draw.MolToSVG(molecule, size=(480, 320), kekulize=True, addAtomIndices=False)
    except Exception as exc:
        raise FigureOutputError("RDKit failed to produce molecular SVG.") from exc
    audit_svg(svg)
    canonical = Chem.MolToSmiles(molecule, canonical=True, isomericSmiles=True)
    return svg, f"Molecular structure for canonical isomeric SMILES {canonical}."


def render_lilaq(code: str, width_pt: float, height_pt: float, package_path: Path | None = None) -> tuple[str, str]:
    """Render a bounded data-only line/scatter chart with pinned local Lilaq."""
    data: Any = yaml.safe_load(code)
    if not isinstance(data, dict) or set(data) - {"title", "xlabel", "ylabel", "series"}:
        raise FigureSpecError("lilaq input allows only title, xlabel, ylabel, and series.")
    series = data.get("series")
    if not isinstance(series, list) or not 1 <= len(series) <= 8:
        raise FigureSpecError("lilaq requires one to eight series.")
    def text_field(key: str) -> str:
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > 160 or any(ord(c) < 32 for c in value):
            raise FigureSpecError(f"lilaq {key} must be plain text up to 160 characters.")
        return value
    title, xlabel, ylabel = (text_field(key) for key in ("title", "xlabel", "ylabel"))
    package_root = package_path or (Path(os.environ["UAPE_TYPST_PACKAGE_PATH"]) if os.environ.get("UAPE_TYPST_PACKAGE_PATH") else None)
    if package_root is None or not (package_root / "preview/lilaq/0.6.0/typst.toml").is_file():
        raise FigureOutputError("Pinned local Lilaq 0.6.0 package snapshot is missing; no network fetch is attempted.")
    plots: list[str] = []
    all_labels: list[str] = []
    for idx, item in enumerate(series):
        if not isinstance(item, dict) or set(item) - {"label", "x", "y", "kind"}:
            raise FigureSpecError(f"lilaq series {idx} has unsupported fields.")
        xs, ys = item.get("x"), item.get("y")
        if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) != len(ys) or not 2 <= len(xs) <= 2000:
            raise FigureSpecError(f"lilaq series {idx} requires equally-sized x/y arrays (2..2000 points).")
        if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in xs + ys):
            raise FigureSpecError(f"lilaq series {idx} contains non-finite or non-numeric values.")
        kind = item.get("kind", "line")
        if kind not in {"line", "scatter"}:
            raise FigureSpecError("lilaq kind must be line or scatter.")
        label = item.get("label", f"Series {idx + 1}")
        if not isinstance(label, str) or not label or len(label) > 100:
            raise FigureSpecError(f"lilaq series {idx} label must be non-empty plain text up to 100 characters.")
        all_labels.append(label)
        xvals = ", ".join(repr(float(x)) for x in xs)
        yvals = ", ".join(repr(float(y)) for y in ys)
        plot_fn = "scatter" if kind == "scatter" else "plot"
        plots.append(f"lq.{plot_fn}(({xvals}), ({yvals}), label: text({json.dumps(label, ensure_ascii=False)}))")
    source = "\n".join([
        '#import "@preview/lilaq:0.6.0" as lq',
        f"#set page(width: {width_pt:.6f}pt, height: {height_pt:.6f}pt, margin: 0pt)",
        "#set text(size: 8pt)",
        "#lq.diagram(",
        f"  title: text({json.dumps(title, ensure_ascii=False)}),",
        f"  xlabel: text({json.dumps(xlabel, ensure_ascii=False)}),",
        f"  ylabel: text({json.dumps(ylabel, ensure_ascii=False)}),",
        "  " + ",\n  ".join(plots),
        ")",
    ])
    try:
        output = typst.compile(source.encode("utf-8"), format="svg", package_path=str(package_root), package_cache_path=str(package_root), ignore_system_fonts=True, timestamp=0)
    except Exception as exc:
        raise FigureOutputError("Lilaq rendering failed with the pinned local package snapshot.") from exc
    if isinstance(output, list):
        if len(output) != 1:
            raise FigureOutputError("Lilaq plot must produce exactly one SVG page.")
        output = output[0]
    if not isinstance(output, bytes):
        raise FigureOutputError("Lilaq did not return SVG bytes.")
    svg = output.decode("utf-8")
    audit_svg(svg)
    alt = f"{title + '. ' if title else ''}{len(series)} data series: " + "; ".join(all_labels) + f". Horizontal axis: {xlabel or 'not labeled'}; vertical axis: {ylabel or 'not labeled'}. Exact values are in the source data."
    return svg, alt


def render_approved_domain_figure(language: str, code: str) -> tuple[str, str]:
    if language == "schemdraw":
        return render_schemdraw(code)
    if language == "rdkit":
        return render_rdkit(code)
    if language == "lilaq":
        raise FigureSpecError("lilaq rendering requires explicit width, height, and local package snapshot.")
    raise FigureSpecError(f"No approved adapter for {language!r}.")
