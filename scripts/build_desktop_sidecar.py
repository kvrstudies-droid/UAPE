"""Build and verify the Tauri v2 externalBin PyInstaller sidecar (F3).

Usage:
  python scripts/build_desktop_sidecar.py
  python scripts/build_desktop_sidecar.py --check   # verify any staged binaries are real executables
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARIES_DIR = ROOT / "apps/desktop/src-tauri/binaries"

_EXEC_MAGICS = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xca\xfe\xba\xbe")


def target_triple() -> str:
    sys_name = platform.system().lower()
    arch = platform.machine().lower()
    if sys_name == "windows":
        return "x86_64-pc-windows-msvc.exe"
    if sys_name == "darwin":
        return "aarch64-apple-darwin" if "arm" in arch or "aarch64" in arch else "x86_64-apple-darwin"
    return "aarch64-unknown-linux-gnu" if "aarch64" in arch else "x86_64-unknown-linux-gnu"


def is_real_executable(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 1024:
        return False
    head = path.read_bytes()[:4]
    return any(head.startswith(m) for m in _EXEC_MAGICS)


def check_staged_binaries() -> int:
    if not BINARIES_DIR.exists():
        return 0
    bad = [
        p for p in sorted(BINARIES_DIR.iterdir())
        if p.name != "README.md" and not p.name.startswith(".") and not is_real_executable(p)
    ]
    if bad:
        for p in bad:
            print(f"ERROR: non-executable sidecar artifact in binaries/: {p}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify staged binaries are real executables")
    args = parser.parse_args()
    if args.check:
        return check_staged_binaries()

    triple = target_triple()
    out_path = BINARIES_DIR / f"uape-sidecar-{triple}"
    dist_dir = ROOT / "build/sidecar-dist"
    work_dir = ROOT / "build/sidecar-work"
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--name", "uape-sidecar",
            "--onefile",
            "--paths", str(ROOT / "src"),
            "--collect-submodules", "uvicorn",
            "--collect-submodules", "uape_layout.studio",
            "--distpath", str(dist_dir),
            "--workpath", str(work_dir),
            str(ROOT / "src/uape_layout/sidecar_server.py"),
        ],
        cwd=str(ROOT),
        check=True,
    )
    built = dist_dir / ("uape-sidecar.exe" if triple.endswith(".exe") else "uape-sidecar")
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built, out_path)
    out_path.chmod(0o755)
    assert is_real_executable(out_path), f"Built sidecar is not a valid executable: {out_path}"
    print(f"Built and verified sidecar: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
