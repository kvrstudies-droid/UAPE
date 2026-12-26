# src/uape_layout/stem_runner.py
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Literal, Optional

import matplotlib
import numpy as np

from uape_layout.ast_guard import StemSecurityViolation, validate_stem_ast
from uape_layout.rendering_harness import FigureOutputError, audit_png, audit_svg, figure_fallback_blocks
from uape_layout.resources import is_frozen
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentBlock,
    DocumentManifest,
    StemPlotNode,
)

HARNESS_SCHEMA_VERSION = "3.0.0"
RENDER_DPI = 300

# CE-1.0.0 (ADR-0015): the preset registry lives in the colour engine.
# The three legacy presets are frozen there byte-for-byte, so existing
# palette_overrides and stem cache keys (preset name is in the cache
# payload) are unaffected; the generated uape_* presets become available
# to the same override path.  Colour changes require a new preset name.
# Loaded lazily (PEP 562) so `import uape_layout` does not pull the
# engine module in at package-init time (keeps `python -m
# uape_layout.color_engine` free of the runpy double-load warning).
def _palette_presets() -> Dict[str, List[str]]:
    from uape_layout.color_engine import PRESET_PALETTES

    return PRESET_PALETTES


def __getattr__(name: str):
    if name == "PALETTE_PRESETS":
        presets = _palette_presets()
        globals()[name] = presets
        return presets
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class SandboxEnvironmentError(RuntimeError):
    """Raised when strict OS containment is required but unavailable on the host."""


# Soft cap on the number of data points drawn per STEM figure. Exceeding it is
# an unsupported input: refusing it up front beats failing later with an opaque
# ``MemoryError``/OpenBLAS crash deep inside ``savefig``. Chosen to sit above
# legitimate dense-plot sizes (measured OK: 40k at 2x2, 50k in small figure)
# while staying well clear of the bounded render ceiling.
STEM_DATA_POINT_LIMIT: int = 100_000


@dataclass(frozen=True)
class SandboxPolicy:
    mode: Literal["strict_bwrap", "auto", "restricted_subprocess"] = "strict_bwrap"
    cpu_seconds: int = 5
    wall_timeout_seconds: int = 10
    memory_limit_bytes: int = 1024 * 1024 * 1024  # 1 GiB virtual address ceiling
    max_file_bytes: int = 25 * 1024 * 1024  # 25 MiB output ceiling
    fail_closed_to_diagnostic: bool = True


@dataclass(frozen=True)
class StemArtifactRecord:
    block_id: str
    cache_key: str
    svg_rel_path: str
    svg_abs_path: Path
    alpha_png_path: Path
    from_cache: bool
    elapsed_ms: float


@dataclass
class Stage2BatchResult:
    manifest: DocumentManifest
    artifacts: Dict[str, StemArtifactRecord]
    diagnostics: List[DiagnosticCalloutNode]


def _stem_font_files() -> List[Path]:
    """Vendored font files the STEM worker registers (the assured stack)."""
    from uape_layout.font_assurance import FONTS_DIR

    try:
        return sorted(
            path for path in Path(FONTS_DIR).iterdir()
            if path.is_file() and path.suffix.lower() in (".ttf", ".otf")
        )
    except OSError:
        return []


def _stem_font_fingerprint() -> str:
    """Content hash of the injected font stack, so a font change (or its
    absence) can never serve a stale cached rendering."""
    digest = hashlib.sha256()
    for path in _stem_font_files():
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        try:
            digest.update(path.read_bytes())
        except OSError:
            pass
        digest.update(b"\0")
    return digest.hexdigest()


def _inject_stem_fonts(sandbox_dir: Path) -> None:
    """Copy the assured fonts into the job dir (readable as ``fonts/`` beside
    the worker script in both sandbox layouts), mirroring the plugin
    pipeline. DejaVu comes from Matplotlib itself, bound inside the sandbox."""
    fonts_out = sandbox_dir / "fonts"
    for path in _stem_font_files():
        fonts_out.mkdir(exist_ok=True)
        target = fonts_out / path.name
        if not target.exists():
            target.write_bytes(path.read_bytes())


def compute_stem_cache_key(
    code: str,
    palette_override: Optional[str] = None,
    dpi: int = RENDER_DPI,
) -> str:
    payload = "|".join(
        [
            HARNESS_SCHEMA_VERSION,
            matplotlib.__version__,
            np.__version__,
            str(dpi),
            palette_override or "default",
            _stem_font_fingerprint(),
            code,
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _build_harness_script(
    user_code: str,
    svg_target: str,
    png_target: str,
    palette_override: Optional[str],
    dpi: int,
    stem_data_point_limit: int = STEM_DATA_POINT_LIMIT,
) -> str:
    palette_colors = _palette_presets().get(palette_override or "", None)
    palette_block = ""
    if palette_colors is not None:
        colors_json = json.dumps(palette_colors)
        palette_block = (
            "from cycler import cycler\n"
            f"matplotlib.rcParams['axes.prop_cycle'] = cycler(color={colors_json})\n"
        )

    return f"""import os
import random
# Fontconfig needs a writable HOME/cache; without it the worker prints
# "No writable cache directories" noise before its real output.
os.environ["HOME"] = os.environ.get("MPLCONFIGDIR", "/tmp")
os.environ["XDG_CACHE_HOME"] = os.environ.get("MPLCONFIGDIR", "/tmp")
os.environ["MPLBACKEND"] = "Agg"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

random.seed(0)
np.random.seed(0)

_FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
_VENDORED_FONTS = []
if os.path.isdir(_FONTS_DIR):
    from matplotlib import font_manager as _fm
    for _f in sorted(os.listdir(_FONTS_DIR)):
        if _f.lower().endswith((".ttf", ".otf")):
            _fm.fontManager.addfont(os.path.join(_FONTS_DIR, _f))
            _VENDORED_FONTS.append(os.path.join(_FONTS_DIR, _f))

matplotlib.rcParams["font.family"] = [
    "DejaVu Sans", "Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu"
]
matplotlib.rcParams["svg.fonttype"] = "path"
matplotlib.rcParams["svg.hashsalt"] = "uape_static_v1"
{palette_block}
_real_close = plt.close
plt.close = lambda *args, **kwargs: None
plt.show = lambda *args, **kwargs: None

exec(compile({json.dumps(user_code)}, "<stem_fence>", "exec"), {{"__name__": "__main__"}})

fignums = plt.get_fignums()
if not fignums:
    raise RuntimeError("STEM code did not create a Matplotlib figure.")

def _populated(_candidate):
    return any(
        ax.has_data() or ax.images or ax.collections or ax.patches or ax.texts or ax.tables or ax.artists
        for ax in _candidate.get_axes()
    )

_populated = [_fnum for _fnum in fignums if _populated(plt.figure(_fnum))]
if not _populated:
    raise RuntimeError("STEM figure contains zero populated axes or drawable artists.")
if len(_populated) > 1:
    raise RuntimeError(
        f"STEM code creates more than one populated figure ({{len(_populated)}}); "
        "only one populated figure renders per block."
    )
target_fig = plt.figure(_populated[-1])

_STEM_DATA_POINT_LIMIT = {stem_data_point_limit}

_data_points = 0
for _ax in target_fig.axes:
    for _line in _ax.lines:
        try:
            _data_points += len(_line.get_xdata())
        except Exception:
            pass
    for _coll in _ax.collections:
        try:
            _offsets = _coll.get_offsets()
            if _offsets is not None:
                _data_points += len(_offsets)
            else:
                _sz = _coll.get_sizes()
                if _sz is not None and np.ndim(_sz) > 0:
                    _data_points += len(_sz)
        except Exception:
            pass
    _data_points += len(_ax.patches)
    for _img in _ax.images:
        try:
            _arr = _img.get_array()
            _data_points += int(np.prod(_arr.shape)) if _arr.shape else 0
        except Exception:
            pass
if _data_points > _STEM_DATA_POINT_LIMIT:
    raise RuntimeError(
        "STEM plot carries %d data points (> %d limit); aggregate or reduce the data before rendering."
        % (_data_points, _STEM_DATA_POINT_LIMIT)
    )

from matplotlib import font_manager as _cov_fm
from matplotlib.ft2font import FT2Font as _FT2Font
from matplotlib.text import Text as _Text
import re as _re

_stack_files = list(_VENDORED_FONTS)
for _fnt in _cov_fm.fontManager.ttflist:
    if _fnt.name == "DejaVu Sans" and _fnt.fname and _fnt.fname not in _stack_files:
        _stack_files.append(_fnt.fname)
_coverage_fonts = []
for _file in _stack_files:
    try:
        _coverage_fonts.append(_FT2Font(_file))
    except Exception:
        continue

_dejavu_fonts = []
for _fnt in _cov_fm.fontManager.ttflist:
    if _fnt.name == "DejaVu Sans" and _fnt.fname:
        try:
            _dejavu_fonts.append(_FT2Font(_fnt.fname))
        except Exception:
            pass

def _char_covered(_cp):
    for _font in _coverage_fonts:
        try:
            if _font.get_char_index(_cp):
                return True
        except Exception:
            pass
    return False

_uncovered = []
_seen_uncovered = set()
for _text in target_fig.findobj(_Text):
    if not _text.get_visible():
        continue
    _segment_ranges = []
    for _m in _re.finditer(r"\$([^$]*)\$", _text.get_text()):
        _segment_ranges.append((_m.start(), _m.end()))

    def _in_mathtext(_i):
        for _a, _b in _segment_ranges:
            if _a <= _i < _b:
                return True
        return False

    for _i, _ch in enumerate(_text.get_text()):
        _cp = ord(_ch)
        if _cp <= 32 or _ch in ("$", chr(92)) or 0x200B <= _cp <= 0x200F or _cp == 0xFEFF:
            continue
        if _in_mathtext(_i):
            # Mathtext renders with the DejaVu family, not the Telugu stack.
            _ok = False
            for _font in _dejavu_fonts:
                try:
                    if _font.get_char_index(_cp):
                        _ok = True
                        break
                except Exception:
                    pass
            _covered = _ok
        else:
            _covered = _char_covered(_cp)
        if not _covered and _ch not in _seen_uncovered:
            _seen_uncovered.add(_ch)
            _uncovered.append(_ch)

if _uncovered:
    raise RuntimeError(
        "STEM text contains characters no assured font covers: "
        + " ".join(repr(_ch) for _ch in _uncovered)
        + "; refusing to render them as boxes."
    )

target_fig.savefig(
    {json.dumps(svg_target)},
    format="svg",
    transparent=True,
    bbox_inches="tight",
    metadata={{"Date": None}},
)
target_fig.savefig(
    {json.dumps(png_target)},
    format="png",
    dpi={int(dpi)},
    transparent=True,
    bbox_inches="tight",
    metadata={{"Creation Time": None, "Software": None}},
)
_real_close("all")
"""


def _scrubbed_worker_env(mpl_config_dir: str) -> Dict[str, str]:
    env: Dict[str, str] = {
        "MPLBACKEND": "Agg",
        "MPLCONFIGDIR": mpl_config_dir,
        "PYTHONHASHSEED": "0",
        "PYTHONDONTWRITEBYTECODE": "1",
        "MALLOC_ARENA_MAX": "2",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    }
    if "PATH" in os.environ:
        env["PATH"] = os.environ["PATH"]
    if sys.platform == "win32":
        for win_key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP"):
            if win_key in os.environ:
                env[win_key] = os.environ[win_key]
    return env


def _run_windows_job_bounded(
    cmd: List[str],
    cwd: Path,
    env: Dict[str, str],
    wall_timeout: int,
    memory_limit_bytes: int,
) -> None:
    if is_frozen():
        raise RuntimeError(
            "Executable STEM worker subprocesses are not supported in frozen bundles."
        )
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    JobObjectExtendedLimitInformation = 9

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(f"c{i}", ctypes.c_uint64) for i in range(6)]

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.POINTER(ctypes.c_ulong)),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise RuntimeError("Failed to create Windows Job Object for sandbox isolation.")

    try:
        info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        info.BasicLimitInformation.LimitFlags = (
            JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        info.ProcessMemoryLimit = memory_limit_bytes
        kernel32.SetInformationJobObject(
            job,
            JobObjectExtendedLimitInformation,
            ctypes.byref(info),
            ctypes.sizeof(info),
        )

        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        kernel32.AssignProcessToJobObject(job, int(proc._handle))  # type: ignore[attr-defined]
        try:
            _, stderr = proc.communicate(timeout=wall_timeout)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            proc.communicate()
            raise RuntimeError(
                f"STEM execution exceeded {wall_timeout}s wall-clock ceiling."
            ) from exc

        if proc.returncode != 0:
            raise RuntimeError(stderr.strip() or f"Worker exited with code {proc.returncode}.")
    finally:
        kernel32.CloseHandle(job)


def _execute_worker(
    user_code: str,
    out_svg: Path,
    out_png: Path,
    palette_override: Optional[str],
    policy: SandboxPolicy,
) -> None:
    validate_stem_ast(user_code)
    if is_frozen():
        raise RuntimeError(
            "Executable STEM worker subprocesses are not supported in frozen bundles."
        )

    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    if policy.mode == "strict_bwrap" and not has_bwrap:
        raise SandboxEnvironmentError(
            "Mandatory Linux sandbox binaries ('bwrap', 'prlimit') were not found on host."
        )

    use_bwrap = (policy.mode == "strict_bwrap") or (policy.mode == "auto" and has_bwrap)
    sandbox_dir = Path(tempfile.mkdtemp(prefix="uape_stem_"))
    try:
        _inject_stem_fonts(sandbox_dir)
        script_path = sandbox_dir / "render_job.py"
        if use_bwrap:
            harness = _build_harness_script(
                user_code=user_code,
                svg_target="/work/out.svg",
                png_target="/work/out_alpha.png",
                palette_override=palette_override,
                dpi=RENDER_DPI,
            )
            script_path.write_text(harness, encoding="utf-8")
            cmd = [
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
            try:
                subprocess.run(
                    cmd,
                    env=_scrubbed_worker_env("/tmp"),
                    capture_output=True,
                    text=True,
                    timeout=policy.wall_timeout_seconds,
                    check=True,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(
                    f"STEM execution exceeded {policy.wall_timeout_seconds}s ceiling."
                ) from exc
            except subprocess.CalledProcessError as exc:
                raise RuntimeError(
                    exc.stderr.strip() or "Sandboxed worker exited non-zero."
                ) from exc
        else:
            mpl_tmp = sandbox_dir / "mplconfig"
            mpl_tmp.mkdir(parents=True, exist_ok=True)
            local_svg = sandbox_dir / "out.svg"
            local_png = sandbox_dir / "out_alpha.png"
            harness = _build_harness_script(
                user_code=user_code,
                svg_target=str(local_svg),
                png_target=str(local_png),
                palette_override=palette_override,
                dpi=RENDER_DPI,
            )
            script_path.write_text(harness, encoding="utf-8")
            env = _scrubbed_worker_env(str(mpl_tmp))

            if sys.platform == "win32":
                _run_windows_job_bounded(
                    cmd=[sys.executable, str(script_path)],
                    cwd=sandbox_dir,
                    env=env,
                    wall_timeout=policy.wall_timeout_seconds,
                    memory_limit_bytes=policy.memory_limit_bytes,
                )
            else:
                mem_kb = max(65536, policy.memory_limit_bytes // 1024)
                fsize_blocks = max(1024, policy.max_file_bytes // 512)
                shell_cmd = (
                    f"ulimit -t {int(policy.cpu_seconds)} "
                    f"-v {int(mem_kb)} -f {int(fsize_blocks)}; "
                    f'exec "{sys.executable}" "{script_path}"'
                )
                try:
                    subprocess.run(
                        ["/bin/sh", "-c", shell_cmd],
                        cwd=str(sandbox_dir),
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=policy.wall_timeout_seconds,
                        check=True,
                    )
                except subprocess.TimeoutExpired as exc:
                    raise RuntimeError(
                        f"STEM execution exceeded {policy.wall_timeout_seconds}s ceiling."
                    ) from exc
                except subprocess.CalledProcessError as exc:
                    raise RuntimeError(
                        exc.stderr.strip() or "Restricted worker exited non-zero."
                    ) from exc

        produced_svg = sandbox_dir / "out.svg"
        produced_png = sandbox_dir / "out_alpha.png"
        if not produced_svg.exists() or not produced_png.exists():
            raise RuntimeError("Worker completed without emitting both SVG and alpha PNG.")
        _validate_stem_outputs(produced_svg, produced_png)

        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced_svg), str(out_svg))
        shutil.move(str(produced_png), str(out_png))
    finally:
        shutil.rmtree(sandbox_dir, ignore_errors=True)


def _validate_stem_outputs(svg: Path, png: Path) -> None:
    audit_svg(svg.read_bytes())
    audit_png(png.read_bytes())


def render_stem_blocks(
    manifest: DocumentManifest,
    typst_root_dir: Path,
    cache_dir: Path,
    stem_subdir: str = "assets/stem",
    policy: Optional[SandboxPolicy] = None,
    palette_overrides: Optional[Dict[str, str]] = None,
) -> Stage2BatchResult:
    active_policy = policy or SandboxPolicy()
    overrides = palette_overrides or {}
    typst_root = typst_root_dir.resolve()
    cache_root = cache_dir.resolve()
    stage_dir = typst_root / stem_subdir
    stage_dir.mkdir(parents=True, exist_ok=True)
    cache_root.mkdir(parents=True, exist_ok=True)

    updated_blocks: List[DocumentBlock] = []
    artifacts: Dict[str, StemArtifactRecord] = {}
    diagnostics: List[DiagnosticCalloutNode] = []

    for block in manifest.blocks:
        if not isinstance(block, StemPlotNode):
            updated_blocks.append(block)
            continue

        t0 = time.perf_counter()
        palette_name = overrides.get(block.id)
        cache_key = compute_stem_cache_key(block.code, palette_override=palette_name)
        cached_svg = cache_root / f"{cache_key}.svg"
        cached_png = cache_root / f"{cache_key}_alpha.png"

        staged_svg_name = f"{block.id}.svg"
        staged_svg_abs = stage_dir / staged_svg_name
        staged_svg_rel = f"{stem_subdir.strip('/')}/{staged_svg_name}"

        try:
            # AST validation must run even for a pre-existing content-addressed cache hit.
            validate_stem_ast(block.code)
            if palette_name is not None and palette_name not in _palette_presets():
                raise ValueError(f"Unknown STEM palette preset {palette_name!r}.")
            from_cache = False
            if cached_svg.exists() and cached_png.exists():
                try:
                    _validate_stem_outputs(cached_svg, cached_png)
                except (OSError, FigureOutputError):
                    cached_svg.unlink(missing_ok=True)
                    cached_png.unlink(missing_ok=True)
                else:
                    from_cache = True
            if not from_cache:
                _execute_worker(
                    user_code=block.code,
                    out_svg=cached_svg,
                    out_png=cached_png,
                    palette_override=palette_name,
                    policy=active_policy,
                )
            shutil.copy2(cached_svg, staged_svg_abs)

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            updated_node = block.model_copy(update={"svg_rel_path": staged_svg_rel})
            updated_blocks.append(updated_node)
            artifacts[block.id] = StemArtifactRecord(
                block_id=block.id,
                cache_key=cache_key,
                svg_rel_path=staged_svg_rel,
                svg_abs_path=staged_svg_abs,
                alpha_png_path=cached_png,
                from_cache=from_cache,
                elapsed_ms=elapsed_ms,
            )
        except SandboxEnvironmentError:
            if not active_policy.fail_closed_to_diagnostic:
                raise
            diag = DiagnosticCalloutNode(
                id=f"diag_{block.id}",
                lang=block.lang,
                source_id=block.id,
                severity="error",
                summary="Strict sandbox containment unavailable on host; execution blocked.",
                stderr_excerpt="bwrap/prlimit required when SandboxPolicy.mode == 'strict_bwrap'.",
                reader_message="Figure unavailable. The remaining content is retained.",
            )
            fallback, diag = figure_fallback_blocks(block, diag)
            diagnostics.append(diag)
            updated_blocks.extend(fallback)
        except (StemSecurityViolation, Exception) as exc:
            summary = (
                "STEM block rejected by static AST security policy."
                if isinstance(exc, StemSecurityViolation)
                else "STEM plotting worker failed; diagnostic block substituted."
            )
            diag = DiagnosticCalloutNode(
                id=f"diag_{block.id}",
                lang=block.lang,
                source_id=block.id,
                severity="error",
                summary=summary,
                stderr_excerpt=str(exc)[:600],
                reader_message="Figure unavailable. The remaining content is retained.",
            )
            fallback, diag = figure_fallback_blocks(block, diag)
            diagnostics.append(diag)
            updated_blocks.extend(fallback)

    updated_manifest = manifest.model_copy(update={"blocks": updated_blocks})
    return Stage2BatchResult(
        manifest=updated_manifest,
        artifacts=artifacts,
        diagnostics=diagnostics,
    )
