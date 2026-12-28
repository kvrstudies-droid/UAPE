# Sidecar binary bundle

Tauri v2 `externalBin` resolves platform triplets at bundle time. Never commit
comment stubs or non-executable placeholders here (`F3`).

Build and verify the real target-triple PyInstaller sidecar from the repository root:

```bash
python scripts/build_desktop_sidecar.py
python scripts/build_desktop_sidecar.py --check
```

This produces and verifies the target-triple executable, e.g.:
- `binaries/uape-sidecar-x86_64-pc-windows-msvc.exe`
- `binaries/uape-sidecar-aarch64-apple-darwin`
- `binaries/uape-sidecar-x86_64-unknown-linux-gnu`

Lifecycle contract (Track B §B2):

1. Rust spawns the sidecar via `shell().sidecar("uape-sidecar")`.
2. The sidecar prints one JSON `ready` line on stdout
   (`{"event":"ready","port":...,"token":...}`); the Rust core parses it and
   emits the Tauri `sidecar-ready` IPC event — the bearer token never enters
   the JS bundle.
3. On window close, Rust writes `shutdown` to the child's stdin (see
   `src/main.rs`), the sidecar's stdin watcher exits uvicorn cleanly, and only
   then does Rust fall back to `kill()` — avoiding zombie PyInstaller
   bootloader process trees on Windows.
