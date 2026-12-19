"""Registry-driven plugin execution pipeline (Phases 3–6).

    raw fence -> parser -> validated semantic IR -> renderer selection
    -> adapter execution -> asset audit -> layout integration
    -> clean or degraded result + manifest entry.

Execution adapters:

* ``typst-native``  — figure compiled as an isolated Typst document against the
  hash-verified vendored package snapshot (``vendor_typst_packages/``), with a
  pinned ``@preview`` import, ``timestamp=0`` determinism control, FA font
  stack + cmap/measure preflight, SVG audit, and semantic fallback.  The
  default template (``master.typ``) is intentionally untouched so the default
  render path stays byte-identical (mission rule 6).
* ``sandboxed-subprocess`` — engine-generated worker code executed through the
  existing ast_guard -> bwrap -> prlimit pipeline (``stem_runner`` policy +
  scrubbed env; strict mode fails closed when bwrap/prlimit are absent), then
  ``audit_svg`` + ``audit_png``.  AST validation is defense-in-depth; the OS
  sandbox is the security boundary (mission 5F).

No renderer interprets raw fences (``figure_ir.parse_fence`` owns that), there
is no blind cascade, and every failure maps to a bounded, structured
``DiagnosticCalloutNode`` (600-char stderr excerpt at the parser layer).
"""

from __future__ import annotations

import hashlib
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from uape_layout.figure_ir import (
    AnyFigureIR,
    ChemistryIR,
    CircuitIR,
    DiagramIR,
    PatternMatrixIR,
    PlotIR,
    SyllogismIR,
    VennIR,
    expected_labels,
    fallback_blocks,
    parse_fence,
    semantic_summary,
)
from uape_layout.renderer_registry import RendererEntry, default_registry, select_renderer
from uape_layout.rendering_harness import FigureRenderError, FigureSpecError, audit_png, audit_svg
from uape_layout.schema import DocumentBlock

REPO_ROOT = Path(__file__).resolve().parents[2]
STDERR_BOUND = 600

_TypstLike = AnyFigureIR


# ---------------------------------------------------------------------------
# Vendor snapshot location (hash-verified; scripts/provision_typst_packages.py)
# ---------------------------------------------------------------------------

def vendor_typst_root() -> Path:
    """Resolve the vendored Typst package snapshot root.

    UAPE_VENDOR_TYPST=1/true/strict  -> enforce the repo snapshot (default).
    UAPE_VENDOR_TYPST=/abs/path      -> deployer-provided snapshot root.
    Unset                            -> repo snapshot (renders are always
                                        vendored-offline; the flag exists to
                                        make that enforcement explicit/testable).
    """
    override = os.environ.get("UAPE_VENDOR_TYPST", "").strip()
    if override and override not in ("1", "true", "strict", "yes"):
        return Path(override).resolve()
    for candidate in (REPO_ROOT / "vendor_typst_packages", REPO_ROOT / "vendored_packages"):
        if (candidate / "preview").is_dir():
            return candidate.resolve()
    raise FigureRenderError("vendored Typst package snapshot is not provisioned")


# ---------------------------------------------------------------------------
# Determinism + FA preflight helpers
# ---------------------------------------------------------------------------

_DC_DATE_RE = re.compile(r"<dc:date[^>]*>[^<]*</dc:date>|<dc:date[^>]*/>")
_DATE_ATTR_RE = re.compile(r"\s+date=\"[^\"]*\"")


def _normalize_svg(svg: str) -> str:
    """Determinism control: strip volatile metadata (dates) from SVG output."""
    return _DATE_ATTR_RE.sub("", _DC_DATE_RE.sub("", svg))


def _font_inventory(font_paths: Optional[Sequence[Path]]) -> List[str]:
    from uape_layout.markdown_figures import _font_paths

    return _font_paths(font_paths)


def _preflight_labels(texts: Sequence[str], font_paths: List[str]) -> None:
    """FA-1.0.0 cmap + measure() preflight for Telugu/mixed-script labels.

    The box is deliberately generous (the figure's layout is owned by the
    renderer; this preflight proves *shaping* — the label must be measurable
    in the assured font stack — and catches pathological runaway strings).
    """
    from uape_layout.markdown_figures import _font_family, _preflight_text

    for text in texts:
        if not text:
            continue
        font = _font_family(text, font_paths)
        width = max(48.0, 12.0 * len(text))
        _preflight_text(font, font_paths, [(text, width, 30.0, 9.0)])


def _typst_content_escape(text: str) -> str:
    out = []
    for char in text:
        if char in "\\[]#$`_<>@~*\"":
            out.append("\\" + char)
        else:
            out.append(char)
    return "".join(out)


def _derive_alt(ir: AnyFigureIR) -> str:
    if isinstance(ir, PlotIR):
        head = f"Scientific plot: {ir.x_label} versus {ir.y_label}."
        tail = " Series: " + "; ".join(
            f"{s.label} ({len(s.points)} points, {s.kind})" for s in ir.series
        ) + "."
        return (ir.description + ". " if ir.description else "") + head + tail
    if isinstance(ir, DiagramIR):
        base = f"Diagram with {len(ir.nodes)} nodes and {len(ir.edges)} connections."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, CircuitIR):
        parts = ", ".join(f"{e.ref} ({e.type})" for e in ir.elements)
        base = f"Circuit schematic: {parts}."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, ChemistryIR):
        base = f"Molecular structure of {ir.smiles or 'SDF input'}."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, VennIR):
        parts = ", ".join(f"{s.label} ({s.size:g})" for s in ir.sets)
        base = f"Set diagram: {parts}."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, SyllogismIR):
        base = "Syllogism premises: " + " ".join(ir.premises) + "."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, PatternMatrixIR):
        base = f"Pattern matrix with rows {', '.join(ir.rows)} and columns {', '.join(ir.columns)}."
        return (ir.description + ". " if ir.description else "") + base
    return "Generated figure."


@dataclass(frozen=True)
class PluginRenderResult:
    svg: str
    width_pt: float
    alt: str
    renderer_id: str
    manifest_entry: Dict[str, object]


def _manifest(ir: AnyFigureIR, entry: RendererEntry) -> Dict[str, object]:
    return {
        "renderer_id": entry.renderer_id,
        "channel": entry.channel,
        "promotion_status": entry.promotion_status,
        "ir_version": ir.ir_version,
        "ir_kind": ir.kind,
        "execution_mode": entry.execution_mode,
        "input_sha256": hashlib.sha256(ir.model_dump_json().encode("utf-8")).hexdigest(),
        "license": entry.license,
    }


# ---------------------------------------------------------------------------
# Typst-native adapter (arena first)
# ---------------------------------------------------------------------------

def _lilaq_source(ir: PlotIR) -> str:
    series_parts = []
    for series in ir.series:
        xs = ", ".join(f"{x:.6g}" for x, _ in series.points)
        ys = ", ".join(f"{y:.6g}" for _, y in series.points)
        fn = "lq.scatter" if series.kind == "scatter" else "lq.plot"
        series_parts.append(
            f"  {fn}(({xs}), ({ys}), label: [{_typst_content_escape(series.label)}]),"
        )
    title = f"  title: [{_typst_content_escape(ir.title)}],\n" if ir.title else ""
    return (
        '#import "@preview/lilaq:0.6.0" as lq\n'
        f"#set page(width: {ir.width_pt + 12:g}pt, height: {ir.height_pt + 12:g}pt, margin: 2pt)\n"
        "#lq.diagram(\n"
        f"  width: {ir.width_pt:g}pt,\n  height: {ir.height_pt:g}pt,\n"
        f"{title}"
        f"  xlabel: [{_typst_content_escape(ir.x_label)}],\n"
        f"  ylabel: [{_typst_content_escape(ir.y_label)}],\n"
        + "\n".join(series_parts)
        + "\n)\n"
    )


def _compile_typst_svg(source: str, font_paths: List[str]) -> str:
    import typst

    vendor = vendor_typst_root()
    with tempfile.TemporaryDirectory(prefix="uape_typst_fig_") as tmp:
        root = Path(tmp)
        (root / "figure.typ").write_text(source, encoding="utf-8")
        out = root / "figure.svg"
        try:
            typst.compile(
                str(root / "figure.typ"),
                root=str(root),
                output=str(out),
                format="svg",
                font_paths=font_paths,
                ignore_system_fonts=True,
                package_path=str(vendor),
                package_cache_path=str(vendor),
                timestamp=0,
            )
        except Exception as exc:  # typst.TypstError and driver errors
            raise FigureRenderError(f"typst figure compile failed: {exc}"[:STDERR_BOUND]) from exc
        if not out.is_file():
            raise FigureRenderError("typst figure compile produced no SVG")
        return out.read_text(encoding="utf-8")


def _render_lilaq(ir: PlotIR, entry: RendererEntry, font_paths: Optional[Sequence[Path]]) -> PluginRenderResult:
    paths = _font_inventory(font_paths)
    _preflight_labels(
        [t for t in [ir.title, ir.x_label, ir.y_label, *[s.label for s in ir.series]] if t], paths
    )
    svg = _normalize_svg(_compile_typst_svg(_lilaq_source(ir), paths))
    audit_svg(svg)
    return PluginRenderResult(
        svg=svg,
        width_pt=min(420.0, max(240.0, (ir.width_pt + 12) * 1.2)),
        alt=_derive_alt(ir),
        renderer_id=entry.renderer_id,
        manifest_entry=_manifest(ir, entry),
    )


# ---------------------------------------------------------------------------
# Sandboxed-python workers (ast_guard -> bwrap -> prlimit; strict fail-closed)
# ---------------------------------------------------------------------------

def _scrub_env(env: Dict[str, str]) -> Dict[str, str]:
    from uape_layout.stem_runner import _scrubbed_worker_env

    scrubbed = _scrubbed_worker_env(env.get("MPLCONFIGDIR", "/tmp"))
    for key in ("LD_LIBRARY_PATH", "PATH", "UAPE_OUT_SVG", "UAPE_OUT_PNG", "MPLBACKEND"):
        if key in env:
            scrubbed[key] = env[key]
    return scrubbed


def _sandbox_command(script: str, sandbox_dir: Path, policy) -> List[str]:
    """bwrap + prlimit containment, identical in structure to stem_runner."""
    script_path = sandbox_dir / "render_job.py"
    script_path.write_text(script, encoding="utf-8")
    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    use_bwrap = policy.mode == "strict_bwrap" or (policy.mode == "auto" and has_bwrap)
    if use_bwrap:
        return [
            "bwrap",
            "--unshare-all",
            "--die-with-parent",
            "--ro-bind", "/usr", "/usr",
            "--ro-bind", "/bin", "/bin",
            "--ro-bind", "/lib", "/lib",
            "--ro-bind-try", "/lib64", "/lib64",
            "--ro-bind-try", "/etc/fonts", "/etc/fonts",
            "--ro-bind-try", sys.prefix, sys.prefix,
            "--proc", "/proc",
            "--dev", "/dev",
            "--tmpfs", "/tmp",
            "--bind", str(sandbox_dir), "/work",
            "--chdir", "/work",
            "prlimit",
            f"--cpu={policy.cpu_seconds}",
            f"--as={policy.memory_limit_bytes}",
            f"--fsize={policy.max_file_bytes}",
            sys.executable,
            "/work/render_job.py",
        ]
    mem_kb = max(65536, policy.memory_limit_bytes // 1024)
    fsize_blocks = max(1024, policy.max_file_bytes // 512)
    return [
        "/bin/sh",
        "-c",
        f"ulimit -t {int(policy.cpu_seconds)}; ulimit -v {int(mem_kb)}; ulimit -f {int(fsize_blocks)}; "
        f'exec "{sys.executable}" "{script_path}"',
    ]


def _default_policy():
    """Production default: strict_bwrap (fail-closed when bwrap is absent).

    Operators/CI may set UAPE_PLUGIN_SANDBOX_MODE=auto (bwrap when present) or
    restricted_subprocess — an explicit, recorded configuration choice, never a
    silent relaxation (mission rule 4).
    """
    from uape_layout.stem_runner import SandboxPolicy

    mode = os.environ.get("UAPE_PLUGIN_SANDBOX_MODE", "strict_bwrap")
    if mode not in ("strict_bwrap", "auto", "restricted_subprocess"):
        mode = "strict_bwrap"
    return SandboxPolicy(mode=mode)


def _run_worker(script: str, out_svg: Path, out_png: Path, *, validator: str, policy=None) -> None:
    from uape_layout.ast_guard import validate_plugin_worker_ast, validate_stem_ast
    from uape_layout.stem_runner import SandboxEnvironmentError, SandboxPolicy

    # Defense-in-depth: engine-generated workers still pass the AST guard.
    if validator == "stem":
        validate_stem_ast(script)
    else:
        validate_plugin_worker_ast(script)

    active = policy or _default_policy()
    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    if active.mode == "strict_bwrap" and not has_bwrap:
        # Fail-closed: strict mode never silently downgrades (mission rule 4).
        raise FigureRenderError(
            "sandbox unavailable: bwrap/prlimit required for strict mode (fail-closed)"
        )

    sandbox_dir = Path(tempfile.mkdtemp(prefix="uape_plugin_"))
    try:
        cmd = _sandbox_command(script, sandbox_dir, active)
        env = dict(os.environ)
        env.setdefault("MPLBACKEND", "Agg")
        use_bwrap_layout = cmd[0] == "bwrap"
        env["UAPE_OUT_SVG"] = "/work/out.svg" if use_bwrap_layout else str(sandbox_dir / "out.svg")
        env["UAPE_OUT_PNG"] = "/work/out_alpha.png" if use_bwrap_layout else str(sandbox_dir / "out_alpha.png")
        try:
            result = subprocess.run(
                cmd,
                cwd=str(sandbox_dir),
                env=_scrub_env(env),
                capture_output=True,
                text=True,
                timeout=active.wall_timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise FigureRenderError(
                f"worker exceeded {active.wall_timeout_seconds}s wall ceiling"
            ) from exc
        if result.returncode != 0:
            raise FigureRenderError((result.stderr or "worker failed")[:STDERR_BOUND])
        produced_svg = sandbox_dir / "out.svg"
        produced_png = sandbox_dir / "out_alpha.png"
        if not produced_svg.is_file() or not produced_png.is_file():
            raise FigureRenderError("worker completed without emitting SVG and PNG")
        audit_svg(produced_svg.read_bytes())
        audit_png(produced_png.read_bytes())
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced_svg), str(out_svg))
        shutil.move(str(produced_png), str(out_png))
    finally:
        shutil.rmtree(sandbox_dir, ignore_errors=True)


# -- matplotlib family (venn / syllogism / pattern-matrix) -------------------

_MATPLOTLIB_HEADER = (
    "import math\n"
    "import os\n"
    "os.environ['MPLBACKEND'] = 'Agg'\n"
    "os.environ['OPENBLAS_NUM_THREADS'] = '1'\n"
    "os.environ['OMP_NUM_THREADS'] = '1'\n"
    "import matplotlib\n"
    "matplotlib.use('Agg')\n"
    "import matplotlib.pyplot as plt\n"
    "plt.close = lambda *a, **k: None\n"
    "plt.show = lambda *a, **k: None\n"
    "matplotlib.rcParams['font.family'] = 'DejaVu Sans'\n"
    "matplotlib.rcParams['svg.fonttype'] = 'path'\n"
    "matplotlib.rcParams['svg.hashsalt'] = 'uape_static_v1'\n"
    "OUT_SVG = os.environ.get('UAPE_OUT_SVG', '/work/out.svg')\n"
    "OUT_PNG = os.environ.get('UAPE_OUT_PNG', '/work/out_alpha.png')\n"
)

_MATPLOTLIB_FOOTER = (
    "fig = plt.gcf()\n"
    "fig.savefig(OUT_SVG, format='svg', transparent=True, bbox_inches='tight', metadata={'Date': None})\n"
    "fig.savefig(OUT_PNG, format='png', dpi=300, transparent=True, bbox_inches='tight',\n"
    "            metadata={'Creation Time': None, 'Software': None})\n"
)


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


def _venn_code(ir: VennIR) -> str:
    sets = ir.sets
    angles = [90.0, 210.0, 330.0][: len(sets)]
    lines = ["fig, ax = plt.subplots(figsize=(4.2, 3.4))"]
    biggest = max(s.size for s in sets)
    for s, angle in zip(sets, angles):
        radius = max(0.35, min(1.0, math.sqrt(s.size / biggest)))
        x = 0.9 * math.cos(math.radians(angle))
        y = 0.9 * math.sin(math.radians(angle))
        lines.append(
            f"ax.add_patch(plt.Circle(({x:.4f}, {y:.4f}), {radius:.4f}, alpha=0.35))"
        )
        lines.append(
            f"ax.text({x:.4f}, {y:.4f}, '{_escape(s.label)}', ha='center', va='center', fontsize=11)"
        )
    for index, (key, value) in enumerate(sorted(ir.intersections.items())):
        lines.append(
            f"ax.text(0, {-1.55 - 0.18 * index:.3f}, 'overlap {key} = {value:g}', ha='center', fontsize=9)"
        )
    title = _escape(ir.title) if ir.title else "Set diagram"
    lines.append(f"ax.set_title('{title}')")
    lines.append("ax.set_xlim(-2.1, 2.1); ax.set_ylim(-2.2, 1.9); ax.set_aspect('equal'); ax.axis('off')")
    lines.append("fig.tight_layout()")
    return "\n".join(lines) + "\n"


def _syllogism_code(ir: SyllogismIR) -> str:
    lines = ["fig, ax = plt.subplots(figsize=(5.2, 2.2))"]
    for index, premise in enumerate(ir.premises):
        lines.append(
            f"ax.text(0.5, {0.80 - 0.22 * index:.2f}, '{_escape(premise)}', "
            "ha='center', va='center', fontsize=11, family='DejaVu Sans')"
        )
    lines.append(f"ax.text(0.5, 0.12, 'terms: {_escape(', '.join(ir.terms))}', ha='center', fontsize=9)")
    title = _escape(ir.title) if ir.title else "Premises"
    lines.append(f"ax.set_title('{title}')")
    lines.append("ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')")
    lines.append("fig.tight_layout()")
    return "\n".join(lines) + "\n"


def _pattern_matrix_code(ir: PatternMatrixIR) -> str:
    rows, columns, cells = ir.rows, ir.columns, ir.cells
    lines = [
        f"fig, ax = plt.subplots(figsize=({1.0 + 0.7 * len(columns):.2f}, {1.2 + 0.5 * len(rows):.2f}))",
        f"ax.set_xlim(-1.6, {len(columns) - 0.5:.1f})",
        f"ax.set_ylim(-1.2, {len(rows) - 0.5:.1f})",
        "ax.invert_yaxis(); ax.axis('off')",
    ]
    for j, column in enumerate(columns):
        lines.append(f"ax.text({j}, -0.85, '{_escape(column)}', ha='center', va='center', fontsize=10)")
    for i, row in enumerate(rows):
        lines.append(f"ax.text(-1.15, {i}, '{_escape(row)}', ha='right', va='center', fontsize=10)")
        for j, mark in enumerate(cells[i]):
            lines.append(
                f"ax.add_patch(plt.Rectangle(({j - 0.42}, {i - 0.42}), 0.84, 0.84, fill=False, linewidth=0.8))"
            )
            if mark:
                lines.append(f"ax.text({j}, {i}, '{_escape(mark)}', ha='center', va='center', fontsize=13)")
    if ir.title:
        lines.append(f"ax.set_title('{_escape(ir.title)}')")
    lines.append("fig.tight_layout()")
    return "\n".join(lines) + "\n"


# -- schemdraw worker -------------------------------------------------------

_SCHEMDRAW_TYPES = {
    "resistor": "elm.Resistor",
    "capacitor": "elm.Capacitor",
    "inductor": "elm.Inductor",
    "diode": "elm.Diode",
    "led": "elm.LED",
    "source": "elm.SourceV",
    "battery": "elm.BatteryCell",
    "ground": "elm.Ground",
    "dot": "elm.Dot",
    "switch": "elm.Switch",
    "opamp": "elm.Opamp",
    "fuse": "elm.Fuse",
    "lamp": "elm.Lamp",
    "line": "elm.Line",
}


def _schemdraw_code(ir: CircuitIR) -> str:
    lines = [
        "import os",
        "OUT_SVG = os.environ.get('UAPE_OUT_SVG', '/work/out.svg')",
        "OUT_PNG = os.environ.get('UAPE_OUT_PNG', '/work/out_alpha.png')",
        "import matplotlib",
        "matplotlib.use('Agg')",
        "import matplotlib.pyplot as plt",
        "matplotlib.rcParams['svg.fonttype'] = 'path'",
        "matplotlib.rcParams['svg.hashsalt'] = 'uape_static_v1'",
        "import schemdraw",
        "import schemdraw.elements as elm",
        "schemdraw.use('matplotlib')",
        "d = schemdraw.Drawing(unit=2.0)",
    ]
    for element in ir.elements:
        cls = _SCHEMDRAW_TYPES[element.type]
        chain = f"d.add({cls}().at(({element.at[0] * 2}, {element.at[1] * 2})).theta({element.rotation})"
        if element.label:
            chain += f".label('{_escape(element.label)}')"
        chain += ")"
        lines.append(chain)
    members = {element.ref: element for element in ir.elements}
    for index, net in enumerate(ir.nets):
        name = net.name or f"n{index + 1}"
        a, b = members[net.members[0]], members[net.members[1]]
        mx = a.at[0] * 2 + b.at[0] * 2
        my = a.at[1] * 2 + b.at[1] * 2
        lines.append(f"d.add(elm.Label().at(({mx}, {my})).label('{_escape(name)}'))")
    lines += [
        "sfig = d.draw(show=False)",
        "sfig.fig.savefig(OUT_SVG, format='svg', transparent=True, bbox_inches='tight', metadata={'Date': None})",
        "sfig.fig.savefig(OUT_PNG, format='png', dpi=300, transparent=True, bbox_inches='tight',",
        "                metadata={'Creation Time': None, 'Software': None})",
    ]
    return "\n".join(lines) + "\n"


# -- rdkit worker ------------------------------------------------------------

def _rdkit_code(ir: ChemistryIR) -> str:
    if ir.smiles is not None:
        load = f"mol = Chem.MolFromSmiles({ir.smiles!r})"
    else:
        load = f"mol = Chem.MolFromMolBlock({ir.sdf!r}, sanitize=True, removeHs=False)"
    return (
        "import os\n"
        "from pathlib import Path\n"
        "OUT_SVG = os.environ.get('UAPE_OUT_SVG', '/work/out.svg')\n"
        "OUT_PNG = os.environ.get('UAPE_OUT_PNG', '/work/out_alpha.png')\n"
        "from rdkit import Chem\n"
        "from rdkit.Chem import Draw\n"
        f"{load}\n"
        "if mol is None:\n"
        "    raise RuntimeError('invalid molecular input')\n"
        "svg = Draw.MolToSVG(mol)\n"
        "if not isinstance(svg, str) or '<svg' not in svg:\n"
        "    raise RuntimeError('depiction produced no SVG')\n"
        "Path(OUT_SVG).write_text(svg, encoding='utf-8')\n"
        f"img = Draw.MolToImage(mol, size=({int(ir.width_pt * 3)}, {int(ir.height_pt * 3)}))\n"
        "img.save(OUT_PNG, dpi=(300, 300))\n"
    )


def _render_sandboxed(
    ir: AnyFigureIR, entry: RendererEntry, font_paths: Optional[Sequence[Path]], width_pt: float, policy=None
) -> PluginRenderResult:
    body = None
    if isinstance(ir, VennIR):
        body = _venn_code(ir)
    elif isinstance(ir, SyllogismIR):
        body = _syllogism_code(ir)
    elif isinstance(ir, PatternMatrixIR):
        body = _pattern_matrix_code(ir)
    elif isinstance(ir, CircuitIR):
        script, validator = _schemdraw_code(ir), "plugin"
    elif isinstance(ir, ChemistryIR):
        script, validator = _rdkit_code(ir), "plugin"
    else:
        raise FigureRenderError(f"no sandbox adapter for {type(ir).__name__}")
    if body is not None:
        # matplotlib family: user-influenced body passes the EXISTING STEM
        # AST guard (defense-in-depth); the engine header/footer is validated
        # with the plugin worker rules (sandbox is the security boundary).
        from uape_layout.ast_guard import validate_stem_ast

        validate_stem_ast(body)
        script, validator = _MATPLOTLIB_HEADER + body + _MATPLOTLIB_FOOTER, "plugin"
    with tempfile.TemporaryDirectory(prefix="uape_plugin_out_") as tmp:
        out_svg = Path(tmp) / "figure.svg"
        out_png = Path(tmp) / "figure_alpha.png"
        _run_worker(script, out_svg, out_png, validator=validator, policy=policy)
        svg = _normalize_svg(out_svg.read_text(encoding="utf-8"))
    audit_svg(svg)
    return PluginRenderResult(
        svg=svg,
        width_pt=min(420.0, max(240.0, width_pt)),
        alt=_derive_alt(ir),
        renderer_id=entry.renderer_id,
        manifest_entry=_manifest(ir, entry),
    )


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def _adapter_lilaq(ir, entry, paths, policy=None):
    return _render_lilaq(ir, entry, paths)


def _adapter_schemdraw(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 340.0, policy)


def _adapter_rdkit(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, ir.width_pt if isinstance(ir, ChemistryIR) else 260.0, policy)


def _adapter_venn(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 320.0, policy)


def _adapter_syllogism(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 360.0, policy)


def _adapter_pattern_matrix(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 340.0, policy)


_ADAPTERS: Dict[str, Callable[..., PluginRenderResult]] = {
    "lilaq-plot": _adapter_lilaq,
    "schemdraw-circuit": _adapter_schemdraw,
    "rdkit-depict": _adapter_rdkit,
    "venn-sets": _adapter_venn,
    "syllogism-premises": _adapter_syllogism,
    "pattern-matrix": _adapter_pattern_matrix,
}


def render_plugin_figure(
    language: str, code: str, font_paths: Optional[Sequence[Path]] = None, policy=None
) -> Tuple[str, float, str]:
    """Parse -> select -> execute -> audit.  Returns (svg, width_pt, alt)."""
    result = execute_plugin(language, code, font_paths, policy=policy)
    return result.svg, result.width_pt, result.alt


def execute_plugin(
    language: str, code: str, font_paths: Optional[Sequence[Path]] = None, policy=None
) -> PluginRenderResult:
    registry = default_registry()
    try:
        entry = select_renderer(language, registry)
    except KeyError:
        known = registry.by_fence(language)
        if known:
            blocked = known[0]
            reason = blocked.license_evidence or blocked.known_limitations[0] if blocked.known_limitations else "not available"
            raise FigureSpecError(
                f"Markdown figure language {language!r} is registered as "
                f"{blocked.promotion_status} ({reason}); not renderable in this build."
            ) from None
        raise FigureSpecError(f"Unsupported Markdown figure language {language!r}.") from None
    ir = parse_fence(language, code)  # FigureSpecError on unknown fields (rule 7)
    adapter = _ADAPTERS.get(entry.renderer_id)
    if adapter is None:
        raise FigureRenderError(
            f"renderer {entry.renderer_id!r} is registered but has no execution adapter in this build"
        )
    return adapter(ir, entry, font_paths, policy)


def plugin_semantic_blocks(
    language: str, code: str, figure_id: str, lang: str, caption: Optional[str]
) -> List[DocumentBlock]:
    """Semantic fallback for a *valid* spec that could not be drawn (ladder (b))."""
    try:
        ir = parse_fence(language, code)
    except FigureSpecError:
        return []
    return fallback_blocks(ir, figure_id, lang, caption)


def plugin_semantic_summary(language: str, code: str) -> Optional[str]:
    try:
        ir = parse_fence(language, code)
    except FigureSpecError:
        return None
    return semantic_summary(ir)


def plugin_expected_labels(language: str, code: str) -> List[str]:
    try:
        ir = parse_fence(language, code)
    except FigureSpecError:
        return []
    return expected_labels(ir)
