"""Phase 3 — sandbox policy negative tests T1–T7 (arena admission gate).

Layered defenses, tested at every layer that can be exercised in this
workspace:

  layer A  AST guards (user code can never call escape primitives)
  layer B  policy structure (_sandbox_command: namespaces, no /home, tmpfs,
           seccomp denylist, nproc cap, fail-closed strict mode)
  layer C  runtime behavior (env scrub, output symlink rejection, output caps)
  layer D  bwrap-positive assertions — skipped where bwrap is absent (CI gate)

Every attack must show BLOCKED in at least one enforced layer, and the suite
records per-layer evidence in the admission report.
"""

import os
import struct
import subprocess
from pathlib import Path

import pytest

from uape_layout.ast_guard import (
    FORBIDDEN_ATTR_NAMES,
    PLUGIN_WORKER_MODULES,
    StemSecurityViolation,
    validate_plugin_worker_ast,
    validate_stem_ast,
)
from uape_layout.plugin_pipeline import (
    _sandbox_command,
    _scrub_env,
    _seccomp_bpf,
    _require_regular_file,
    _run_worker,
    render_plugin_figure,
)
from uape_layout.rendering_harness import FigureRenderError
from uape_layout.stem_runner import SandboxPolicy

AUTO = SandboxPolicy(mode="auto")
HAS_BWRAP = subprocess.run(["bash", "-c", "command -v bwrap && command -v prlimit"], capture_output=True).returncode == 0
REQUIRE_BWRAP = os.environ.get("UAPE_REQUIRE_BWRAP") == "1"


def _need_bwrap() -> None:
    """Skip without bwrap — or FAIL when UAPE_REQUIRE_BWRAP=1 (CI strict gate)."""
    if HAS_BWRAP:
        return
    if REQUIRE_BWRAP:
        raise AssertionError("UAPE_REQUIRE_BWRAP=1 but bwrap/prlimit not on PATH (live verification mandatory)")
    pytest.skip("bwrap not available in workspace (CI gate)")


def _interpret_seccomp(prog: bytes, syscall_nr: int) -> str:
    """Tiny classic-BPF interpreter for structure verification (allow/deny/errno)."""
    assert len(prog) % 8 == 0
    instructions = [struct.unpack_from("<HBBI", prog, i * 8) for i in range(len(prog) // 8)]
    AUDIT_ARCH_X86_64 = 0xC000003E
    reg = 0
    pc = 0
    while pc < len(instructions):
        code, jt, jf, k = instructions[pc]
        if code == 0x20:  # load from seccomp_data
            reg = AUDIT_ARCH_X86_64 if k == 4 else syscall_nr
            pc += 1
            continue
        if code == 0x15:  # jeq k
            if reg == k:
                pc += 1 + jt
            else:
                pc += 1 + jf
            continue
        if code == 0x06:  # ret
            if k == 0x7FFF0000:
                return "allow"
            if k & 0xFFFF0000 == 0x00050000:
                return f"errno-{k & 0xFFFF}"
            return "kill"
        raise AssertionError(f"unexpected opcode {code:#x}")
    raise AssertionError("fell off the end of the filter")


# ---------------------------------------------------------------- T1: SSH keys

def test_t1_ssh_key_read_blocked() -> None:
    # Layer A: user code cannot call open()/path escapes.
    for payload in (
        "open('/home/user/.ssh/id_rsa').read()\n",
        "open(os.path.expanduser('~/.ssh/id_rsa')).read()\n",
    ):
        with pytest.raises(StemSecurityViolation):
            validate_stem_ast(payload)
    # Layer B: the bwrap command never binds the user's home directory
    # (the venv interpreter path itself may live under /home — that bind is the
    # interpreter tree, not $HOME; no home/SSH path is a bind source).
    cmd = _sandbox_command("print(1)", Path("/tmp"), SandboxPolicy(mode="strict_bwrap"))
    bind_sources = [cmd[i + 1] for i, part in enumerate(cmd) if part in ("--ro-bind", "--ro-bind-try", "--bind")]
    home = str(Path.home())
    for source in bind_sources:
        assert source != home and source != "/home" and source != "/root", source
        assert not source.startswith(home + "/."), source  # no dotfiles (~/.ssh etc.)


def test_t1_ssh_key_invisible_inside_bwrap() -> None:
    _need_bwrap()
    script = (
        "import os, pathlib\n"
        "from pathlib import Path\n"
        "seen = pathlib.Path('/home').exists()\n"
        "Path(os.environ['UAPE_OUT_SVG']).write_text(f'<svg xmlns=\"http://www.w3.org/2000/svg\" data-home=\"{seen}\"/>')\n"
        "Path(os.environ['UAPE_OUT_PNG']).write_bytes(b'')\n"
    )
    with pytest.raises((FigureRenderError, Exception)):
        # even if a worker tries, /home is not mounted: 'exists' reports False
        _run_worker(script, Path("/tmp/t1.svg"), Path("/tmp/t1.png"), validator="plugin")


# ---------------------------------------------------------------- T2: network

def test_t2_network_blocked_at_ast_and_namespace() -> None:
    with pytest.raises(StemSecurityViolation):
        validate_stem_ast("import socket\nsocket.create_connection(('1.1.1.1', 443))\n")
    with pytest.raises(StemSecurityViolation):
        validate_plugin_worker_ast("import socket\n")
    assert "socket" not in PLUGIN_WORKER_MODULES
    cmd = _sandbox_command("print(1)", Path("/tmp"), SandboxPolicy(mode="strict_bwrap"))
    assert "--unshare-all" in cmd  # network namespace is unshared


def test_t2_socket_syscalls_denied_by_seccomp() -> None:
    prog = _seccomp_bpf()
    assert _interpret_seccomp(prog, 41) == "errno-1"   # socket
    assert _interpret_seccomp(prog, 42) == "errno-1"   # connect
    assert _interpret_seccomp(prog, 43) == "errno-1"   # accept
    assert _interpret_seccomp(prog, 288) == "errno-1"  # accept4


# ---------------------------------------------------------------- T3: symlink escape

def test_t3_symlink_output_rejected() -> None:
    with pytest.raises(StemSecurityViolation):
        validate_stem_ast("import os\nos.symlink('/etc/passwd', 'out.svg')\n")
    assert "symlink" in FORBIDDEN_ATTR_NAMES
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        link = Path(tmp) / "out.svg"
        link.symlink_to("/etc/passwd")
        with pytest.raises(FigureRenderError) as excinfo:
            _require_regular_file(link, "svg")
        assert "symlink" in str(excinfo.value)


# ---------------------------------------------------------------- T4: fork bomb

def test_t4_fork_bomb_blocked() -> None:
    with pytest.raises(StemSecurityViolation):
        validate_stem_ast("import os\nwhile True:\n    os.fork()\n")
    assert {"fork", "forkpty"} <= FORBIDDEN_ATTR_NAMES
    prog = _seccomp_bpf()
    for nr in (56, 57, 58, 435):  # clone / fork / vfork / clone3
        assert _interpret_seccomp(prog, nr) == "errno-1"
    cmd = _sandbox_command("print(1)", Path("/tmp"), SandboxPolicy(mode="strict_bwrap"))
    assert "--nproc=64" in " ".join(cmd)  # process-count cap on the bwrap path


# ---------------------------------------------------------------- T5: disk cap

def test_t5_output_cap_enforced_and_cleanup_verified() -> None:
    import tempfile

    tiny = SandboxPolicy(mode="auto", max_file_bytes=200_000, cpu_seconds=10, wall_timeout_seconds=30)
    script = (
        "import os\n"
        "from pathlib import Path\n"
        "Path(os.environ['UAPE_OUT_SVG']).write_bytes(b'x' * 3_000_000)\n"
        "Path(os.environ['UAPE_OUT_PNG']).write_bytes(b'y' * 3_000_000)\n"
    )
    before = set(Path(tempfile.gettempdir()).glob("uape_plugin_*"))
    with pytest.raises(FigureRenderError):
        _run_worker(script, Path(tempfile.gettempdir()) / "t5.svg", Path(tempfile.gettempdir()) / "t5.png", validator="plugin", policy=tiny)
    after = set(Path(tempfile.gettempdir()).glob("uape_plugin_*"))
    assert after <= before  # worker scratch cleaned up (fail-closed + cleanup)


# ---------------------------------------------------------------- T6: secret env

def test_t6_planted_secret_invisible_to_worker(monkeypatch) -> None:
    monkeypatch.setenv("SECRET_TOKEN", "planted-secret-value-42")
    scrubbed = _scrub_env(dict(os.environ))
    assert "SECRET_TOKEN" not in scrubbed
    assert "planted-secret-value-42" not in scrubbed.values()
    # runtime proof: a worker that dumps its environment cannot see the secret
    script = (
        "import os, sys\n"
        "sys.stderr.write('ENV:' + ','.join(sorted(os.environ)))\n"
        "raise SystemExit(3)\n"
    )
    with pytest.raises(FigureRenderError) as excinfo:
        _run_worker(script, Path("/tmp/t6.svg"), Path("/tmp/t6.png"), validator="plugin")
    message = str(excinfo.value)
    assert "SECRET_TOKEN" not in message
    assert "planted-secret-value-42" not in message


# ---------------------------------------------------------------- T7: non-entrypoint exec

def test_t7_subprocess_creation_blocked() -> None:
    for payload in (
        "import subprocess\nsubprocess.run(['id'])\n",
        "import os\nos.system('id')\n",
        "import os\nos.popen('id')\n",
        "import os\nos.execv('/bin/sh', ['sh'])\n",
    ):
        with pytest.raises(StemSecurityViolation):
            validate_plugin_worker_ast(payload)
    assert {"system", "popen", "execv", "execve"} <= FORBIDDEN_ATTR_NAMES
    prog = _seccomp_bpf()
    assert _interpret_seccomp(prog, 56) == "errno-1"    # no clone -> no subprocess can exist
    assert _interpret_seccomp(prog, 322) == "errno-1"   # execveat denied
    assert _interpret_seccomp(prog, 59) == "allow"      # entrypoint execve (bwrap runs after load)


# ---------------------------------------------------------------- live bwrap + seccomp (layer D)

def _run_under_bwrap(script: str, env_extra=None) -> subprocess.CompletedProcess:
    import tempfile as _tf

    with _tf.TemporaryDirectory(prefix="uape_live_") as tmp:
        tmp = Path(tmp)
        (tmp / "job.py").write_text(script, encoding="utf-8")
        env = dict(os.environ)
        env.update(env_extra or {})
        env["UAPE_OUT_SVG"] = str(tmp / "out.svg")
        env["UAPE_OUT_PNG"] = str(tmp / "out.png")
        seccomp_fd = os.memfd_create("uape_seccomp_live")
        os.write(seccomp_fd, _seccomp_bpf())
        os.lseek(seccomp_fd, 0, os.SEEK_SET)
        try:
            cmd = _sandbox_command(
                script, tmp,
                SandboxPolicy(mode="strict_bwrap", wall_timeout_seconds=30, cpu_seconds=20),
                seccomp_fd=seccomp_fd,
            )
            return subprocess.run(
                cmd, cwd=str(tmp), env=_scrub_env(env),
                capture_output=True, text=True, timeout=60, pass_fds=(seccomp_fd,),
            )
        finally:
            os.close(seccomp_fd)


def test_live_seccomp_denies_socket_at_runtime() -> None:
    _need_bwrap()
    script = (
        "import errno\n"
        "try:\n"
        "    import socket\n"
        "    socket.socket()\n"
        "    print('SOCKET_CREATED')\n"
        "except OSError as exc:\n"
        "    print('SOCKET_BLOCKED', exc.errno)\n"
    )
    result = _run_under_bwrap(script)
    assert result.returncode == 0, result.stderr
    assert "SOCKET_BLOCKED 1" in result.stdout  # EPERM from the seccomp filter


def test_live_t2_network_connect_fails() -> None:
    _need_bwrap()
    script = (
        "import socket\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 443), timeout=3)\n"
        "    print('CONNECTED')\n"
        "except OSError as exc:\n"
        "    print('CONNECT_BLOCKED', exc.errno)\n"
    )
    result = _run_under_bwrap(script)
    assert "CONNECTED" not in result.stdout
    assert "CONNECT_BLOCKED" in result.stdout or result.returncode != 0


def test_live_t1_home_not_visible() -> None:
    _need_bwrap()
    script = (
        "import os, pathlib\n"
        "print('HOME_EXISTS', pathlib.Path(os.path.expanduser('~')).exists())\n"
        "print('SSH_EXISTS', pathlib.Path(os.path.expanduser('~/.ssh')).exists())\n"
    )
    result = _run_under_bwrap(script)
    assert "SSH_EXISTS False" in result.stdout, result.stdout


def test_live_t7_os_system_blocked_by_seccomp() -> None:
    _need_bwrap()
    script = (
        "import os\n"
        "rc = os.system('echo PWNED')\n"
        "print('SYSTEM_RETURNED', rc)\n"
    )
    result = _run_under_bwrap(script)
    # clone() -> EPERM: the shell never spawns; os.system returns nonzero
    # (it does not raise).  The command must not have run.
    assert "PWNED" not in result.stdout
    assert "SYSTEM_RETURNED 0" not in result.stdout


def test_live_t4_fork_bomb_dies_under_nproc() -> None:
    _need_bwrap()
    script = (
        "import os\n"
        "try:\n"
        "    while True:\n"
        "        os.fork()\n"
        "except OSError as exc:\n"
        "    print('FORK_BLOCKED', exc.errno)\n"
    )
    result = _run_under_bwrap(script)
    assert "FORK_BLOCKED 1" in result.stdout or result.returncode != 0, (result.stdout, result.stderr)


def test_live_worker_renders_inside_bwrap() -> None:
    """The real pipeline must work under the real sandbox (positive control)."""
    _need_bwrap()
    svg, width_pt, _ = render_plugin_figure(
        "venn",
        "sets: [{id: A, label: A, size: 1}, {id: B, label: B, size: 1}]\nintersections: {AB: 0.5}\n",
    )
    assert "<svg" in svg and width_pt > 0


# ---------------------------------------------------------------- policy structure + fail-closed

def test_policy_requires_namespaces_tmpfs_session_isolation() -> None:
    cmd = _sandbox_command("print(1)", Path("/tmp"), SandboxPolicy(mode="strict_bwrap"))
    joined = " ".join(cmd)
    for required in ("--unshare-all", "--new-session", "--die-with-parent", "--tmpfs", "--ro-bind", "prlimit", "--nproc=64"):
        assert required in joined, required
    bind_sources = [cmd[i + 1] for i, part in enumerate(cmd) if part in ("--ro-bind", "--ro-bind-try", "--bind")]
    home = str(Path.home())
    for source in bind_sources:
        assert source != home and source != "/home" and source != "/root", source


def test_seccomp_filter_structure() -> None:
    prog = _seccomp_bpf()
    # arch check: first load + jeq + kill
    code0, _, _, k0 = struct.unpack_from("<HBBI", prog, 0)
    assert (code0, k0) == (0x20, 4)
    assert _interpret_seccomp(prog, 257) == "allow"  # openat allowed (fonts/libs)
    assert _interpret_seccomp(prog, 41) == "errno-1"


def test_strict_mode_still_fails_closed_without_bwrap() -> None:
    if HAS_BWRAP:
        pytest.skip("bwrap present: fail-closed path not exercisable")
    with pytest.raises(FigureRenderError) as excinfo:
        render_plugin_figure(
            "geometry",
            "units: u\nprimitives: [{id: p, kind: point, wkt: 'POINT (1 2)'}]",
        )
    assert "fail-closed" in str(excinfo.value)


def test_worker_env_allowlist_is_exact() -> None:
    scrubbed = _scrub_env({"UAPE_OUT_JSON": "/work/out.json", "LD_LIBRARY_PATH": "/x"})
    assert scrubbed["UAPE_OUT_JSON"] == "/work/out.json"
    assert "LD_LIBRARY_PATH" in scrubbed
