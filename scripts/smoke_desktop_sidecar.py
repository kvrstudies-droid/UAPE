#!/usr/bin/env python3
"""End-to-end launch smoke test for the built Tauri externalBin sidecar binary.

Verifies on the target OS (e.g. Windows CI runner):
1. Launches the frozen executable on loopback 127.0.0.1:0.
2. Reads the first stdout JSON `ready` line (`port` + `token`).
3. Confirms `GET /health` -> 200, `GET /state` unauth -> 401, `GET /state` auth -> 200
   with canonical DTO keys (`import`, `doc_meta.title`).
4. Exercises `POST /control` and `POST /reset` -> 200.
5. Sends `shutdown\\n` on stdin and asserts clean process exit (code 0).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path


def _http_json(url: str, *, method: str = "GET", token: str | None = None, payload: dict | None = None):
    headers = {}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Smoke-test frozen uape-sidecar executable")
    ap.add_argument("binary", help="Path to built uape-sidecar executable")
    args = ap.parse_args()

    exe = Path(args.binary).resolve()
    if not exe.is_file():
        raise SystemExit(f"Sidecar binary not found: {exe}")

    with tempfile.TemporaryDirectory(prefix="uape-sidecar-smoke-") as tmpdir:
        state_file = Path(tmpdir) / "studio-state.json"
        proc = subprocess.Popen(
            [str(exe), "--host", "127.0.0.1", "--port", "0", "--state-file", str(state_file)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=tmpdir,
        )
        try:
            assert proc.stdout is not None and proc.stdin is not None
            raw_line = proc.stdout.readline().decode("utf-8", errors="replace").strip()
            ready = json.loads(raw_line)
            assert ready.get("event") == "ready", f"Unexpected ready line: {raw_line!r}"
            port = int(ready["port"])
            token = str(ready["token"])
            base = f"http://127.0.0.1:{port}"

            st_health, body_health = _http_json(f"{base}/health")
            assert st_health == 200 and body_health.get("status") == "ok"

            st_unauth, _ = _http_json(f"{base}/state")
            assert st_unauth == 401

            st_ok, state = _http_json(f"{base}/state", token=token)
            assert st_ok == 200 and "import" in state and "doc_meta" in state

            st_ctrl, _ = _http_json(
                f"{base}/control",
                method="POST",
                token=token,
                payload={"tab": "page_setup", "control": "page.media", "path": "page.media", "value": "a5"},
            )
            assert st_ctrl == 200

            st_reset, _ = _http_json(
                f"{base}/reset",
                method="POST",
                token=token,
                payload={"tab": "page_setup", "section": "page", "reason": "ci_smoke"},
            )
            assert st_reset == 200

            proc.stdin.write(b"shutdown\n")
            proc.stdin.flush()
            proc.stdin.close()
            rc = proc.wait(timeout=15)
            assert rc == 0, f"Sidecar exited with code {rc}"
            print(f"Sidecar smoke OK on port {port} (clean exit {rc})")
            return 0
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
