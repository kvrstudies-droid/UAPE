import ctypes
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Literal, Optional, Tuple
import matplotlib
import numpy as np

from uape_layout.ast_guard import StemSecurityViolation, validate_stem_ast
from uape_layout.schema import (
    DiagnosticCalloutNode,
    DocumentBlock,
    DocumentManifest,
    StemPlotNode,
)

HARNESS_SCHEMA_VERSION = "2.0.0"
RENDER_DPI = 300

PALETTE_PRESETS: Dict[str, List[str]] = {
    "okabe_ito": [
        "#E69F00",
        "#56B4E9",
        "#009E73",
        "#F0E442",
        "#0072B2",
        "#D55E00",
        "#CC79A7",
        "#000000",
    ],
    "viridis_discrete": [
        "#440154",
        "#3B528B",
        "#21918C",
        "#5EC962",
        "#FDE725",
    ],
    "brand_harmonized": [
        "#1B365D",
        "#008080",
        "#D95F02",
        "#7570B3",
        "#66A61E",
        "#E7298A",
    ],
}


class SandboxEnvironmentError(RuntimeError):
    """Raised when strict OS containment is required but unavailable on the host."""


@dataclass(frozen=True)
class SandboxPolicy:
    mode: Literal["strict_bwrap", "auto", "restricted_subprocess"] = "strict_bwrap"
    cpu_seconds: int = 5
    wall_timeout_seconds: int = 10
    memory_limit_bytes: int = 512 * 1024 * 1024  # 512 MiB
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
) -> str:
    palette_colors = PALETTE_PRESETS.get(palette_override or "", None)
    palette_block = ""
    if palette_colors is not None:
        palette_block = (
            "from cycler import cycler\n"
            f"matplotlib.rcParams['axes.prop_cycle'] = cycler(color={json.dumps(palette_colors)})\n"
        )

    return f"""import os
import random
os.environ["MPLBACKEND"] = "Agg"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Deterministic RNG and vector/font invariants
random.seed(0)
np.random.seed(0)
matplotlib.rcParams["font.family"] = "DejaVu Sans"
matplotlib.rcParams["svg.fonttype"] = "path"
matplotlib.rcParams["svg.hashsalt"] = "uape_static_v1"
{palette_block}
# Prevent user code from prematurely destroying or displaying figures
_real_close = plt.close
plt.close = lambda *args, **kwargs: None
plt.show = lambda *args, **kwargs: None

exec(compile({json.dumps(user_code)}, "<stem_fence>", "exec"), {{"__name__": "__main__"}})

fignums = plt.get_fignums()
if not fignums:
    raise RuntimeError("STEM code did not create a Matplotlib figure.")

target_fig = None
for fnum in reversed(fignums):
    candidate = plt.figure(fnum)
    if candidate.get_axes():
        target_fig = candidate
        break

if target_fig is None:
    raise RuntimeError("STEM figure contains zero populated axes.")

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
    """
    Runs a child process on Windows inside an OS Job Object enforcing a hard
    per-process commit memory limit and automatic child termination on close.
    """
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

    has_bwrap = shutil.which("bwrap") is not None and shutil.which("prlimit") is not None
    if policy.mode == "strict_bwrap" and not has_bwrap:
        raise SandboxEnvironmentError(
            "Mandatory Linux sandbox binaries ('bwrap', 'prlimit') were not found on host."
        )

    use_bwrap = (policy.mode == "strict_bwrap") or (policy.mode == "auto" and has_bwrap)
    sandbox_dir = Path(tempfile.mkdtemp(prefix="uape_stem_"))
    try:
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
                    f"STEM execution exceeded {policy.wall_timeout_seconds}s wall / {policy.cpu_seconds}s CPU ceiling."
                ) from exc
            except subprocess.CalledProcessError as exc:
                raise RuntimeError(exc.stderr.strip() or "Sandboxed worker exited non-zero.") from exc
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
                    f"ulimit -t {int(policy.cpu_seconds)} -v {int(mem_kb)} -f {int(fsize_blocks)}; "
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
                    raise RuntimeError(exc.stderr.strip() or "Restricted worker exited non-zero.") from exc

        produced_svg = sandbox_dir / "out.svg"
        produced_png = sandbox_dir / "out_alpha.png"
        if not produced_svg.exists() or not produced_png.exists():
            raise RuntimeError("Worker completed without emitting both SVG and alpha PNG artifacts.")

        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_png.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(produced_svg), str(out_svg))
        shutil.move(str(produced_png), str(out_png))
    finally:
        shutil.rmtree(sandbox_dir, ignore_errors=True)


def render_stem_blocks(
    manifest: DocumentManifest,
    typst_root_dir: Path,
    cache_dir: Path,
    stem_subdir: str = "assets/stem",
    policy: Optional[SandboxPolicy] = None,
    palette_overrides: Optional[Dict[str, str]] = None,
) -> Stage2BatchResult:
    """
    Processes all StemPlotNode blocks in `manifest`, staging verified vector SVGs
    under `typst_root_dir / stem_subdir` and maintaining 300 DPI RGBA alpha masks
    for Stage 3 contour extraction. Failed blocks degrade non-fatally into
    DiagnosticCalloutNode blocks.
    """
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
            if cached_svg.exists() and cached_png.exists():
                shutil.copy2(cached_svg, staged_svg_abs)
                from_cache = True
            else:
                _execute_worker(
                    user_code=block.code,
                    out_svg=cached_svg,
                    out_png=cached_png,
                    palette_override=palette_name,
                    policy=active_policy,
                )
                shutil.copy2(cached_svg, staged_svg_abs)
                from_cache = False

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
            )
            diagnostics.append(diag)
            updated_blocks.append(diag)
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
            )
            diagnostics.append(diag)
            updated_blocks.append(diag)

    updated_manifest = manifest.model_copy(update={"blocks": updated_blocks})
    return Stage2BatchResult(
        manifest=updated_manifest,
        artifacts=artifacts,
        diagnostics=diagnostics,
    )
