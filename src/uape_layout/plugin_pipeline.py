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
import textwrap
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
    GeometryIR,
    LayoutIR,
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
from uape_layout.resources import is_frozen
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


_MPL_VOLATILE_ID = re.compile(r"^(?:p|ga|m)[0-9a-f]{6,}$")


def _normalize_svg(svg: str) -> str:
    """Determinism control: strip volatile metadata (dates) from SVG output.

    Also remaps matplotlib's volatile object ids (clip-path/mask/gradient ids
    embed ``id(obj)`` and differ across processes) to stable sequential names.
    Only ids matching matplotlib's generated pattern are touched, so outputs of
    the established generators keep their bytes exactly.
    """
    svg = _DATE_ATTR_RE.sub("", _DC_DATE_RE.sub("", svg))
    mapping: Dict[str, str] = {}
    for id_value in re.findall(r'id="([^"]+)"', svg):
        if _MPL_VOLATILE_ID.match(id_value) and id_value not in mapping:
            mapping[id_value] = f"uape_g{len(mapping)}"
    for old, new in sorted(mapping.items(), key=lambda kv: -len(kv[0])):
        svg = svg.replace(f"#{old}", f"#{new}").replace(f'id="{old}"', f'id="{new}"')
    return svg


def _backend_policy(policy):
    """Import-heavy computational backends get a scoped CPU/wall budget.

    Everything else (memory, fsize, namespaces, seccomp, fail-closed mode)
    stays exactly as the caller set it — a recorded per-renderer resource
    limit (registry `resource_limits`), not a sandbox relaxation.
    """
    import dataclasses

    base = policy or _default_policy()
    return dataclasses.replace(
        base,
        cpu_seconds=max(base.cpu_seconds, 15),
        wall_timeout_seconds=max(base.wall_timeout_seconds, 30),
    )


def _font_inventory(font_paths: Optional[Sequence[Path]]) -> List[str]:
    from uape_layout.markdown_figures import _font_paths

    return _font_paths(font_paths)


_FONT_BOOTSTRAP = (
    "_UAPE_FONTS = os.environ.get('UAPE_FONT_DIR', '')\n"
    "if _UAPE_FONTS and os.path.isdir(_UAPE_FONTS):\n"
    "    from matplotlib import font_manager as _fm\n"
    "    for _f in sorted(os.listdir(_UAPE_FONTS)):\n"
    "        if _f.lower().endswith(('.ttf', '.otf')):\n"
    "            _fm.fontManager.addfont(os.path.join(_UAPE_FONTS, _f))\n"
    "    matplotlib.rcParams['font.family'] = ['Noto Sans Telugu', 'DejaVu Sans']\n"
)


def _ir_label_texts(ir: AnyFigureIR) -> List[str]:
    texts: List[str] = []
    for attr in ("title", "description", "x_label", "y_label", "caption"):
        value = getattr(ir, attr, None)
        if isinstance(value, str):
            texts.append(value)
    for attr in ("series", "nodes", "edges", "elements", "primitives", "sets", "premises", "rows", "columns", "labels"):
        for item in getattr(ir, attr, None) or []:
            if isinstance(item, str):
                texts.append(item)
            elif isinstance(item, dict):
                for key in ("label", "name", "ref", "id"):
                    value = item.get(key)
                    if isinstance(value, str):
                        texts.append(value)
            else:
                for key in ("label", "name", "ref", "id"):
                    value = getattr(item, key, None)
                    if isinstance(value, str):
                        texts.append(value)
    for net in getattr(ir, "nets", None) or []:
        name = getattr(net, "name", None)
        if isinstance(name, str):
            texts.append(name)
    for row in getattr(ir, "cells", None) or []:
        for cell in row or []:
            if isinstance(cell, str):
                texts.append(cell)
    return [t for t in texts if t]


def _inject_fonts(sandbox_dir: Path, font_paths: Optional[Sequence[Path]]) -> None:
    """Copy the assured font stack into the job dir (readable as /work/fonts)."""
    fonts_out = sandbox_dir / "fonts"
    copied = 0
    for raw in font_paths or []:
        path = Path(raw)
        if path.is_file() and path.suffix.lower() in (".ttf", ".otf"):
            fonts_out.mkdir(exist_ok=True)
            target = fonts_out / path.name
            if not target.exists():
                target.write_bytes(path.read_bytes())
                copied += 1
    return None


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
    if isinstance(ir, GeometryIR):
        parts = ", ".join(f"{p.label or p.id} ({p.kind})" for p in ir.primitives[:6])
        base = f"Geometry figure: {parts}."
        return (ir.description + ". " if ir.description else "") + base
    if isinstance(ir, LayoutIR):
        parts = ", ".join(node.label for node in ir.nodes[:8])
        base = f"Layout of nodes: {parts}."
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
    extras: Dict[str, str] = None  # backend sidecar payloads (normalized WKT / solver JSON)

    def __post_init__(self):
        if self.extras is None:
            object.__setattr__(self, "extras", {})


def _manifest(ir: AnyFigureIR, entry: RendererEntry) -> Dict[str, object]:
    return {
        "renderer_id": entry.renderer_id,
        "channel": entry.channel,
        "renderer_channel": entry.channel,
        "experimental": entry.channel in ("arena", "blocked"),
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
        # width/height size the plot AREA; ticks, labels and legend sit outside
        # it, so the page must size itself to the content or they are clipped.
        "#set page(width: auto, height: auto, margin: 2pt)\n"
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

# ---------------------------------------------------------------------------
# Sandbox policy hardening (2026-12-19, T1–T7 admission): seccomp denylist,
# session isolation, process-count caps, symlink-escape rejection.
# bwrap is not a security boundary by itself — the policy is (mission rule 6).
# ---------------------------------------------------------------------------

_SECCOMP_DENIED_X86_64: tuple = (
    # network (T2): complete socket API
    41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 288,
    # process creation (T4/T7): clone/fork/vfork/clone3 (+ execveat)
    56, 57, 58, 435, 322,
    # introspection / cross-process (T7 side effects)
    101,  # ptrace
    310, 311,  # process_vm_readv/writev
    # privilege / namespace / mount escapes
    155, 161, 165, 166, 169, 170, 171, 175, 176, 246, 272, 308, 313, 317,
    248, 249, 250,  # keyctl family
    321, 323, 425, 426, 427, 298, 303, 304,
)


def _seccomp_bpf() -> bytes:
    """Classic-BPF seccomp program: arch check + denylist -> EPERM.

    Loaded by bwrap *before* the entrypoint exec, so execve itself stays
    permitted (the mission's own parenthetical: "execve (beyond the render
    entrypoint)" is enforced by clone-denial — no new process can ever exist
    to run it — plus the AST denylist on exec* attributes).  Format: raw
    sock_filter instruction array, as bwrap --seccomp expects.
    """
    import struct

    SECCOMP_RET_KILL_PROCESS = 0x80000000
    SECCOMP_RET_ERRNO = 0x00050000
    SECCOMP_RET_ALLOW = 0x7FFF0000
    AUDIT_ARCH_X86_64 = 0xC000003E
    EPERM = 1

    def ins(code: int, jt: int = 0, jf: int = 0, k: int = 0) -> bytes:
        return struct.pack("<HBBI", code, jt, jf, k)

    prog = b""
    prog += ins(0x20, k=4)                              # BPF_LD|BPF_W|BPF_ABS: arch
    prog += ins(0x15, jt=1, jf=0, k=AUDIT_ARCH_X86_64)  # BPF_JMP|BPF_JEQ|BPF_K
    prog += ins(0x06, k=SECCOMP_RET_KILL_PROCESS)       # BPF_RET|BPF_K
    prog += ins(0x20, k=0)                              # syscall number
    for nr in _SECCOMP_DENIED_X86_64:
        prog += ins(0x15, jt=0, jf=1, k=nr)             # match -> fall through
        prog += ins(0x06, k=SECCOMP_RET_ERRNO | EPERM)  # denied -> EPERM
    prog += ins(0x06, k=SECCOMP_RET_ALLOW)
    return prog


def _require_regular_file(path: Path, label: str) -> Path:
    """T3: reject symlink/device worker outputs (output -> /etc/passwd escape)."""
    import stat as stat_mod

    info = os.lstat(path)
    if not stat_mod.S_ISREG(info.st_mode):
        raise FigureRenderError(f"worker output {label} is not a regular file (symlink/escape rejected)")
    return path


def _scrub_env(env: Dict[str, str]) -> Dict[str, str]:
    from uape_layout.stem_runner import _scrubbed_worker_env

    scrubbed = _scrubbed_worker_env(env.get("MPLCONFIGDIR", "/tmp"))
    for key in ("LD_LIBRARY_PATH", "PATH", "UAPE_OUT_SVG", "UAPE_OUT_PNG", "UAPE_OUT_JSON", "MPLBACKEND"):
        if key in env:
            scrubbed[key] = env[key]
    return scrubbed


def _sandbox_command(script: str, sandbox_dir: Path, policy, seccomp_fd: Optional[int] = None) -> List[str]:
    """bwrap + prlimit containment, identical in structure to stem_runner.

    Policy (2026-12-19 T1–T7 hardening): all namespaces, no /home, tmpfs
    scratch, session isolation, process-count cap, optional seccomp denylist
    (UAPE_SECCOMP=0 disables; default on).  bwrap sets NO_NEW_PRIVS itself.
    """
    if is_frozen():
        raise FigureRenderError(
            "Executable plugin worker subprocesses are not supported in frozen bundles."
        )
    script_path = sandbox_dir / "render_job.py"
    script_path.write_text(script, encoding="utf-8")
    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    use_bwrap = policy.mode == "strict_bwrap" or (policy.mode == "auto" and has_bwrap)
    if use_bwrap:
        cmd = [
            "bwrap",
            "--unshare-all",
            "--new-session",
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
        ]
        if seccomp_fd is not None:
            cmd += ["--seccomp", str(seccomp_fd)]
        cmd += [
            "prlimit",
            f"--cpu={policy.cpu_seconds}",
            f"--as={policy.memory_limit_bytes}",
            f"--fsize={policy.max_file_bytes}",
            "--nproc=64",
            sys.executable,
            "/work/render_job.py",
        ]
        return cmd
    mem_kb = max(65536, policy.memory_limit_bytes // 1024)
    fsize_blocks = max(1024, policy.max_file_bytes // 512)
    return [
        "/bin/sh",
        "-c",
        f"ulimit -t {int(policy.cpu_seconds)}; ulimit -v {int(mem_kb)}; ulimit -f {int(fsize_blocks)}; "
        f"(ulimit -u 64 2>/dev/null || true); "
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


def _run_worker(script: str, out_svg: Path, out_png: Path, *, validator: str, policy=None, out_json: Optional[Path] = None, font_paths: Optional[Sequence[Path]] = None) -> None:
    from uape_layout.ast_guard import validate_plugin_worker_ast, validate_stem_ast
    from uape_layout.stem_runner import SandboxEnvironmentError, SandboxPolicy

    # Defense-in-depth: engine-generated workers still pass the AST guard.
    if validator == "stem":
        validate_stem_ast(script)
    else:
        validate_plugin_worker_ast(script)
    if is_frozen():
        raise FigureRenderError(
            "Executable plugin worker subprocesses are not supported in frozen bundles."
        )

    active = policy or _default_policy()
    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    if active.mode == "strict_bwrap" and not has_bwrap:
        # Fail-closed: strict mode never silently downgrades (mission rule 4).
        raise FigureRenderError(
            "sandbox unavailable: bwrap/prlimit required for strict mode (fail-closed)"
        )

    sandbox_dir = Path(tempfile.mkdtemp(prefix="uape_plugin_"))
    _inject_fonts(sandbox_dir, font_paths)
    seccomp_fd = None
    pass_fds: tuple = ()
    try:
        use_seccomp = os.environ.get("UAPE_SECCOMP", "1") != "0"
        if use_seccomp and active.mode != "restricted_subprocess":
            try:
                seccomp_fd = os.memfd_create("uape_seccomp")
                os.write(seccomp_fd, _seccomp_bpf())
                os.lseek(seccomp_fd, 0, os.SEEK_SET)
                pass_fds = (seccomp_fd,)
            except (AttributeError, OSError):
                seccomp_fd = None  # kernel/python without memfd: run without filter
        cmd = _sandbox_command(script, sandbox_dir, active, seccomp_fd=seccomp_fd)
        env = dict(os.environ)
        env.setdefault("MPLBACKEND", "Agg")
        use_bwrap_layout = cmd[0] == "bwrap"
        env["UAPE_OUT_SVG"] = "/work/out.svg" if use_bwrap_layout else str(sandbox_dir / "out.svg")
        env["UAPE_OUT_PNG"] = "/work/out_alpha.png" if use_bwrap_layout else str(sandbox_dir / "out_alpha.png")
        env["UAPE_OUT_JSON"] = "/work/out.json" if use_bwrap_layout else str(sandbox_dir / "out.json")
        env["UAPE_FONT_DIR"] = "/work/fonts" if use_bwrap_layout else str(sandbox_dir / "fonts")
        try:
            result = subprocess.run(
                cmd,
                cwd=str(sandbox_dir),
                env=_scrub_env(env),
                capture_output=True,
                text=True,
                timeout=active.wall_timeout_seconds,
                check=False,
                pass_fds=pass_fds,
            )
        except subprocess.TimeoutExpired as exc:
            raise FigureRenderError(
                f"worker exceeded {active.wall_timeout_seconds}s wall ceiling"
            ) from exc
        if result.returncode != 0:
            raise FigureRenderError((result.stderr or "worker failed")[:STDERR_BOUND])
        produced_svg = _require_regular_file(sandbox_dir / "out.svg", "svg")
        produced_png = _require_regular_file(sandbox_dir / "out_alpha.png", "png")
        if not produced_svg.is_file() or not produced_png.is_file():
            raise FigureRenderError("worker completed without emitting SVG and PNG")
        audit_svg(produced_svg.read_bytes())
        audit_png(produced_png.read_bytes())
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced_svg), str(out_svg))
        shutil.move(str(produced_png), str(out_png))
        if out_json is not None:
            produced_json = _require_regular_file(sandbox_dir / "out.json", "json")
            if not produced_json.is_file():
                raise FigureRenderError("worker completed without emitting its JSON sidecar")
            shutil.move(str(produced_json), str(out_json))
    finally:
        if seccomp_fd is not None:
            try:
                os.close(seccomp_fd)
            except OSError:
                pass
        shutil.rmtree(sandbox_dir, ignore_errors=True)


# -- computational backends (geometry / layout) -------------------------------
#
# Shapely and OR-Tools run ONLY inside the sandboxed worker subprocess
# ("subprocess-only" per mission rule 2): this module never imports them.
# Codegen below is pure string building from already-validated IR
# (geometry.v1 / layout.v1), and the full worker script passes
# validate_plugin_worker_ast before execution.

_BACKEND_HEADER = (
    "import math\n"
    "import os\n"
    "import json\n"
    "os.environ['MPLBACKEND'] = 'Agg'\n"
    "os.environ['OPENBLAS_NUM_THREADS'] = '1'\n"
    "os.environ['OMP_NUM_THREADS'] = '1'\n"
    "import matplotlib\n"
    "matplotlib.use('Agg')\n"
    "import matplotlib.pyplot as plt\n"
    "from matplotlib.patches import Polygon as MplPolygon, Circle as MplCircle, Rectangle as MplRectangle\n"
    "from pathlib import Path\n"
    "OUT_SVG = os.environ['UAPE_OUT_SVG']\n"
    "OUT_PNG = os.environ['UAPE_OUT_PNG']\n"
    "OUT_JSON = os.environ.get('UAPE_OUT_JSON', '')\n"
)

_BACKEND_FOOTER = (
    "fig.savefig(OUT_SVG, format='svg', bbox_inches='tight', metadata={'Date': None})\n"
    "fig.savefig(OUT_PNG, format='png', dpi=300, transparent=True, bbox_inches='tight',\n"
    "            metadata={'Creation Time': None, 'Software': None})\n"
)


def _geometry_code(ir: GeometryIR) -> str:
    lines = ["import shapely", "from shapely import wkt as shapely_wkt", "g = {}", "_labels = {}"]
    for prim in ir.primitives:
        lines.append(f"g[{prim.id!r}] = shapely_wkt.loads({prim.wkt!r})")
        if prim.label:
            lines.append(f"_labels[{prim.id!r}] = {prim.label!r}")
    for op_index, op in enumerate(ir.operations):
        result_id = op.as_id or f"_op_{op_index}"
        if op.op == "buffer":
            lines.append(f"g[{result_id!r}] = shapely.buffer(g[{op.inputs[0]!r}], {op.distance!r})")
        elif op.op == "simplify":
            lines.append(f"g[{result_id!r}] = shapely.simplify(g[{op.inputs[0]!r}], {op.tolerance!r})")
        else:
            fn = {"union": "shapely.union", "intersection": "shapely.intersection", "difference": "shapely.difference"}[op.op]
            args = ", ".join(f"g[{ref!r}]" for ref in op.inputs)
            lines.append(f"g[{result_id!r}] = {fn}({args})")
    lines += [
        "fig, ax = plt.subplots(figsize=(4.4, 3.6))",
        "for _name, _geom in g.items():",
        "    _geoms = list(_geom.geoms) if hasattr(_geom, 'geoms') else [_geom]",
        "    for _part in _geoms:",
        "        _t = _part.geom_type",
        "        if _t == 'Polygon':",
        "            ax.add_patch(MplPolygon(list(_part.exterior.coords), closed=True, fill=False, lw=1.2))",
        "        elif _t == 'LineString':",
        "            _xs, _ys = zip(*_part.coords)",
        "            ax.plot(_xs, _ys, lw=1.2)",
        "        elif _t == 'Point':",
        "            ax.plot([_part.x], [_part.y], marker='o', ms=4)",
        "        elif _t == 'GeometryCollection':",
        "            pass",
        "ax.autoscale_view()",
        "ax.set_aspect('equal', adjustable='datalim')",
        "ax.grid(True, lw=0.3, alpha=0.5)",
        "ax.set_title(" + repr(ir.title or "Geometry figure") + ")",
        "_normalized = {str(_name): str(shapely.normalize(_geom).wkt) for _name, _geom in g.items()}",
        "if OUT_JSON:",
        "    Path(OUT_JSON).write_text(json.dumps({'normalized_wkt': _normalized}, sort_keys=True), encoding='utf-8')",
    ]
    return _BACKEND_HEADER + "\n".join(lines) + "\n" + _BACKEND_FOOTER


_LAYOUT_GAP = 5  # tenths of a layout unit left clear between two boxes

# An edge that would run behind a third box is bent around it, so it cannot be
# read as two other edges. If no bend clears, it is drawn over the boxes.
_LAYOUT_EDGE_HELPER = """
def _edge_path(source, target):
    (x1, y1), (x2, y2) = _pos[source], _pos[target]
    length = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = (y1 - y2) / length, (x2 - x1) / length
    for bend in [0] + [sign * step for step in range(1, 17) for sign in (1, -1)]:
        cx, cy = (x1 + x2) / 2 + nx * bend, (y1 + y2) / 2 + ny * bend
        ts = [t / 100 for t in range(101)]
        xs = [(1 - t) ** 2 * x1 + 2 * t * (1 - t) * cx + t * t * x2 for t in ts]
        ys = [(1 - t) ** 2 * y1 + 2 * t * (1 - t) * cy + t * t * y2 for t in ts]
        if not any(
            abs(x - _pos[other][0]) <= _size[other][0] / 2 + 0.1
            and abs(y - _pos[other][1]) <= _size[other][1] / 2 + 0.1
            for other in _pos if other not in (source, target)
            for x, y in zip(xs, ys)
        ):
            return xs, ys, 2
    return [x1, x2], [y1, y2], 3.5
"""


def _layout_code(ir: LayoutIR) -> str:
    lines = [
        "from ortools.sat.python import cp_model",
        "model = cp_model.CpModel()",
        "X = {}",
        "Y = {}",
        "_W = {}",
        "_H = {}",
    ]
    for node in ir.nodes:
        lines.append(f"_W[{node.id!r}] = {int(round(node.width * 10))}")
        lines.append(f"_H[{node.id!r}] = {int(round(node.height * 10))}")
        lines.append(f"X[{node.id!r}] = model.NewIntVar(0, 400, 'x_{node.id}')")
        lines.append(f"Y[{node.id!r}] = model.NewIntVar(0, 400, 'y_{node.id}')")
        if node.fixed is not None:
            lines.append(f"model.Add(X[{node.id!r}] == {int(round(node.fixed[0] * 10))})")
            lines.append(f"model.Add(Y[{node.id!r}] == {int(round(node.fixed[1] * 10))})")
    for idx, constraint in enumerate(ir.constraints):
        if constraint.type == "fixed-position" and constraint.position is not None:
            for ref in constraint.members:
                lines.append(f"model.Add(X[{ref!r}] == {int(round(constraint.position[0] * 10))})")
                lines.append(f"model.Add(Y[{ref!r}] == {int(round(constraint.position[1] * 10))})")
        elif constraint.type == "rank":
            rank_y = int(constraint.rank or 0) * 30
            for ref in constraint.members:
                lines.append(f"model.Add(Y[{ref!r}] == {rank_y})")
        elif constraint.type == "alignment":
            var = "X" if constraint.axis == "x" else "Y"
            members = constraint.members
            for other in members[1:]:
                lines.append(f"model.Add({var}[{members[0]!r}] == {var}[{other!r}])")
        elif constraint.type == "non-overlap":
            members = constraint.members or [node.id for node in ir.nodes]
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    a, b = members[i], members[j]
                    # Separation in ANY one direction is enough (left, right,
                    # below or above); requiring both axes forces a staircase.
                    # X/Y are box CENTRES, and the gap keeps the edge visible.
                    sides = []
                    for side, var, size, first, second in (
                        ("l", "X", "_W", a, b),
                        ("r", "X", "_W", b, a),
                        ("d", "Y", "_H", a, b),
                        ("u", "Y", "_H", b, a),
                    ):
                        name = f"_{side}{idx}_{i}_{j}"
                        apart = f"({size}[{first!r}] + {size}[{second!r}] + 1) // 2 + {_LAYOUT_GAP}"
                        lines.append(f"{name} = model.NewBoolVar('sep{name}')")
                        lines.append(
                            f"model.Add({var}[{first!r}] + {apart} <= {var}[{second!r}]).OnlyEnforceIf({name})"
                        )
                        sides.append(name)
                    lines.append(f"model.AddBoolOr([{', '.join(sides)}])")
    # objective: weighted Manhattan edge length
    lines.append("_costs = []")
    for idx, edge in enumerate(ir.edges):
        lines.append(f"_dx{idx} = model.NewIntVar(0, 400, 'dx{idx}')")
        lines.append(f"_dy{idx} = model.NewIntVar(0, 400, 'dy{idx}')")
        lines.append(f"model.AddAbsEquality(_dx{idx}, X[{edge.source!r}] - X[{edge.target!r}])")
        lines.append(f"model.AddAbsEquality(_dy{idx}, Y[{edge.source!r}] - Y[{edge.target!r}])")
        lines.append(f"_costs.append({edge.weight!r} * (_dx{idx} + _dy{idx}))")
    lines.append("model.Minimize(sum(_costs))")
    solver = ir.solver
    lines += [
        "solver = cp_model.CpSolver()",
        f"solver.parameters.random_seed = {int(solver.seed)}",
        f"solver.parameters.max_time_in_seconds = {float(solver.time_limit_s)!r}",
        f"solver.parameters.num_search_workers = {int(solver.workers)}",
        "status = solver.Solve(model)",
        "if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):",
        "    raise SystemExit('UAPE_LAYOUT_INFEASIBLE: no feasible placement for the given constraints')",
        "fig, ax = plt.subplots(figsize=(4.8, 3.8))",
        "_pos = {}",
    ]
    for node in ir.nodes:
        lines.append(f"_px, _py = solver.Value(X[{node.id!r}]) / 10.0, solver.Value(Y[{node.id!r}]) / 10.0")
        lines.append(f"_pos[{node.id!r}] = (_px, _py)")
        lines.append(
            f"ax.add_patch(MplRectangle((_px - {node.width / 2!r}, _py - {node.height / 2!r}), "
            f"{node.width!r}, {node.height!r}, facecolor='white', edgecolor='black', lw=1.2, zorder=3))"
        )
        lines.append(f"ax.text(_px, _py, {node.label!r}, ha='center', va='center', fontsize=8, zorder=4)")
    lines.append(_LAYOUT_EDGE_HELPER)
    lines.append("_size = {" + ", ".join(f"{n.id!r}: ({n.width!r}, {n.height!r})" for n in ir.nodes) + "}")
    for edge in ir.edges:
        style = "dashed" if edge.style == "dashed" else ("dotted" if edge.style == "dotted" else "solid")
        lines.append(f"_xs, _ys, _top = _edge_path({edge.source!r}, {edge.target!r})")
        lines.append(
            f"ax.plot(_xs, _ys, linestyle={style!r}, lw={0.6 + 0.4 * edge.weight!r}, color='0.3', zorder=_top)"
        )
    lines += [
        "ax.autoscale_view()",
        "ax.set_aspect('equal', adjustable='datalim')",
        "ax.grid(True, lw=0.3, alpha=0.5)",
        "ax.set_title(" + repr(ir.title or "Layout figure") + ")",
        "_status_name = 'optimal' if status == cp_model.OPTIMAL else 'feasible'",
        "if OUT_JSON:",
        "    Path(OUT_JSON).write_text(json.dumps({'status': _status_name, 'positions': "
        "{str(_k): [_v[0], _v[1]] for _k, _v in _pos.items()}}, sort_keys=True), encoding='utf-8')",
    ]
    return _BACKEND_HEADER + "\n".join(lines) + "\n" + _BACKEND_FOOTER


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
    + _FONT_BOOTSTRAP
    + "matplotlib.rcParams['svg.fonttype'] = 'path'\n"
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
    three = len(sets) == 3
    angles = [90.0, 210.0, 330.0] if three else [180.0, 0.0]
    # Equal radii and close centres guarantee every declared region exists;
    # set sizes are therefore written as text rather than drawn to scale.
    spread, radius = (0.75, 1.1) if three else (0.65, 1.1)

    def polar(distance: float, angle: float) -> Tuple[float, float]:
        return (distance * math.cos(math.radians(angle)), distance * math.sin(math.radians(angle)))

    from uape_layout.color_engine import VENN_COLOURS

    colours = list(VENN_COLOURS)
    lines = ["fig, ax = plt.subplots(figsize=(4.6, 4.2))"]
    centres = {}
    for s, angle, colour in zip(sets, angles, colours):
        x, y = polar(spread, angle)
        centres[s.id] = angle
        lines.append(
            f"ax.add_patch(plt.Circle(({x:.4f}, {y:.4f}), {radius}, alpha=0.22, color='{colour}'))"
        )
        lx, ly = polar(spread + 0.5, angle)
        label = f"{s.label}\n({s.size:g})"
        lines.append(f"ax.text({lx:.4f}, {ly:.4f}, {label!r}, ha='center', va='center', fontsize=10)")
    for key, value in sorted(ir.intersections.items()):
        if len(key) == 3 or len(sets) == 2:
            x, y = 0.0, 0.0
        else:
            # Bisector of the two sets, pushed away from the third one.
            missing = next(angle for name, angle in centres.items() if name not in key)
            x, y = polar(0.75, missing + 180.0)
        lines.append(
            f"ax.text({x:.4f}, {y:.4f}, '{value:g}', ha='center', va='center', fontsize=11, fontweight='bold')"
        )
    title = _escape(ir.title) if ir.title else "Set diagram"
    lines.append(f"ax.set_title('{title}')")
    lines.append("ax.set_xlim(-2.1, 2.1); ax.set_ylim(-1.8, 2.1); ax.set_aspect('equal'); ax.axis('off')")
    lines.append("fig.tight_layout()")
    return "\n".join(lines) + "\n"


_PREMISE = re.compile(r"^(All|No|Some)\s+((?:\w+\s+)?\S+)\s+(are not|is not|are|is)\s+(\S+?)\.?$", re.IGNORECASE)


def _syllogism_code(ir: SyllogismIR) -> str:
    """Draw one Euler diagram per premise; never combine them into a conclusion."""
    count = len(ir.premises)
    lines = [f"fig, axes = plt.subplots(1, {count}, figsize=({2.4 * count:.1f}, 2.7), squeeze=False)"]

    def circle(x: float, y: float, r: float) -> None:
        lines.append(f"ax.add_patch(plt.Circle(({x}, {y}), {r}, fill=False, linewidth=1.3))")

    def text(x: float, y: float, value: str, size: int = 9) -> None:
        lines.append(f"ax.text({x}, {y}, '{_escape(value)}', ha='center', va='center', fontsize={size})")

    for index, premise in enumerate(ir.premises):
        match = _PREMISE.match(premise.strip())
        if match is None:
            raise FigureRenderError("premise cannot be drawn: use All/No/Some <term> are [not] <term>.")
        quantifier, subject, verb, predicate = match.groups()
        quantifier = quantifier.lower()
        negated = verb.lower().endswith("not")
        lines.append(f"ax = axes[0][{index}]")
        if quantifier == "all" and not negated:
            circle(0, 0, 1.15)
            circle(0, -0.25, 0.7)
            text(0, -0.25, subject)
            text(0, 0.75, predicate)
        elif quantifier == "no" or (quantifier == "all" and negated):
            circle(-0.66, 0, 0.6)
            circle(0.66, 0, 0.6)
            text(-0.66, -0.85, subject)
            text(0.66, -0.85, predicate)
        else:
            circle(-0.4, 0, 0.8)
            circle(0.4, 0, 0.8)
            text(-0.6, -1.05, subject)
            text(0.6, -1.05, predicate)
            # The cross marks the member that the premise says exists.
            text(-0.8 if negated else 0, 0, "×", 15)
        sentence = textwrap.fill(premise.strip(), 30)
        lines.append(f"ax.set_title({sentence!r}, fontsize=9)")
        lines.append("ax.set_xlim(-1.35, 1.35); ax.set_ylim(-1.3, 1.25); ax.set_aspect('equal'); ax.axis('off')")
    if ir.title:
        lines.append(f"fig.suptitle('{_escape(ir.title)}')")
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
        _FONT_BOOTSTRAP,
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
    paths = _font_inventory(font_paths)
    _preflight_labels(_ir_label_texts(ir), paths)
    if isinstance(ir, GeometryIR):
        script, validator = _geometry_code(ir), "plugin"
    elif isinstance(ir, LayoutIR):
        script, validator = _layout_code(ir), "plugin"
    elif isinstance(ir, VennIR):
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
    wants_json = isinstance(ir, (GeometryIR, LayoutIR))
    with tempfile.TemporaryDirectory(prefix="uape_plugin_out_") as tmp:
        out_svg = Path(tmp) / "figure.svg"
        out_png = Path(tmp) / "figure_alpha.png"
        out_json = Path(tmp) / "out.json" if wants_json else None
        _run_worker(script, out_svg, out_png, validator=validator, policy=policy, out_json=out_json, font_paths=paths)
        svg = _normalize_svg(out_svg.read_text(encoding="utf-8"))
        extras = {}
        if out_json is not None:
            extras["sidecar_json"] = out_json.read_text(encoding="utf-8")
    audit_svg(svg)
    return PluginRenderResult(
        svg=svg,
        width_pt=min(420.0, max(240.0, width_pt)),
        alt=_derive_alt(ir),
        renderer_id=entry.renderer_id,
        manifest_entry=_manifest(ir, entry),
        extras=extras,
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


def _adapter_shapely(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 360.0, _backend_policy(policy))


def _adapter_ortools(ir, entry, paths, policy=None):
    return _render_sandboxed(ir, entry, paths, 380.0, _backend_policy(policy))


_ADAPTERS: Dict[str, Callable[..., PluginRenderResult]] = {
    "lilaq-plot": _adapter_lilaq,
    "schemdraw-circuit": _adapter_schemdraw,
    "rdkit-depict": _adapter_rdkit,
    "venn-sets": _adapter_venn,
    "syllogism-premises": _adapter_syllogism,
    "pattern-matrix": _adapter_pattern_matrix,
    "shapely": _adapter_shapely,
    "ortools": _adapter_ortools,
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
