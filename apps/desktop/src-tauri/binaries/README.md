# Sidecar binary bundle

Tauri v2 `externalBin` resolves platform triplets at bundle time. Place the
PyInstaller-built sidecar here with the standard target-triple suffix, e.g.:

```
binaries/uape-sidecar-x86_64-pc-windows-msvc.exe
binaries/uape-sidecar-aarch64-apple-darwin
binaries/uape-sidecar-x86_64-unknown-linux-gnu
```

Build the sidecar binary from the repository root with PyInstaller:

```bash
PYTHONPATH=src:.:. pyinstaller \
  --name uape-sidecar \
  --onefile \
  src/uape_layout/sidecar_server.py
```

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
