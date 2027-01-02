"""Playwright E2E tests for the unified React Studio served from Python sidecar."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = REPO_ROOT / "apps" / "desktop" / "dist"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_http(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:
            last_err = exc
        time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def _browser_executable() -> str | None:
    for candidate in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def test_react_studio_served_from_python_end_to_end() -> None:
    playwright_sync = pytest.importorskip("playwright.sync_api")
    if not (DIST_DIR / "index.html").is_file():
        pytest.skip("apps/desktop/dist/index.html not built — run npm run build in apps/desktop")

    port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{REPO_ROOT / 'src'}{os.pathsep}{REPO_ROOT}"

    with tempfile.TemporaryDirectory(prefix="uape-pw-e2e-") as tmpdir:
        state_file = Path(tmpdir) / "studio-state.json"
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uape_layout.sidecar_server",
                "--serve-ui",
                "--ui-dist",
                str(DIST_DIR),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--state-file",
                str(state_file),
                "--no-stdin-watcher",
            ],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            base_url = f"http://127.0.0.1:{port}"
            _wait_http(f"{base_url}/health", timeout=20.0)

            with playwright_sync.sync_playwright() as p:
                exe = _browser_executable()
                launch_kwargs: dict = {
                    "headless": True,
                    "args": ["--no-sandbox", "--disable-gpu"],
                }
                if exe:
                    launch_kwargs["executable_path"] = exe

                browser = p.chromium.launch(**launch_kwargs)
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()

                page_errors: list[str] = []
                console_errors: list[str] = []
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    and "favicon.ico" not in (msg.location.get("url") or "")
                    and "404 (Not Found)" not in msg.text
                    else None,
                )

                page.goto(base_url, wait_until="networkidle", timeout=25000)

                # 1. Verify all 6 sections navigate cleanly
                for nav_label in (
                    "Page & Typography",
                    "Import & Tier-1/2 Fix",
                    "Links & Navigation",
                    "Header & Footer",
                    "SEO & Metadata",
                    "Export & QA",
                ):
                    btn = page.get_by_role("button", name=nav_label).first
                    btn.wait_for(state="visible", timeout=10000)
                    btn.click()

                # 2. Verify Page & Typography parity controls
                page.get_by_role("button", name="Page & Typography").first.click()
                page.get_by_text("Primary font (FA-1.0.0)").wait_for(state="visible", timeout=5000)
                page.get_by_text("Line spacing").wait_for(state="visible", timeout=5000)

                # 3. Verify Links & Navigation (Arrange TOC/Nav) parity card
                page.get_by_role("button", name="Links & Navigation").first.click()
                page.get_by_text("Table of Contents & Navigation (Arrange)").wait_for(
                    state="visible", timeout=5000
                )

                # 4. Real Import checking: stage repo import/ folder, run Tier-1 sanitize, run full import
                page.get_by_role("button", name="Import & Tier-1/2 Fix").first.click()
                folder_input = page.get_by_label("Content folder path")
                folder_input.wait_for(state="visible", timeout=5000)
                folder_input.fill(str(REPO_ROOT / "import"))
                page.get_by_role("button", name="Stage folder").click()
                page.get_by_text("01-oscillators.md").wait_for(state="visible", timeout=10000)
                page.get_by_role("button", name="Run Tier-1 sanitize").click()
                page.get_by_role("button", name="Run import (full pipeline)").click()
                page.get_by_text("Import status:", exact=False).wait_for(state="visible", timeout=15000)

                # 5. Verify Header & Footer Left/Middle/Right channel slots + persistence across reload
                page.get_by_role("button", name="Header & Footer").first.click()
                page.get_by_text("Channels & Furniture", exact=False).first.wait_for(
                    state="visible", timeout=5000
                )
                page.locator("#header-left-preset").click()
                page.get_by_role("option", name="YouTube").click()
                page.locator('input[maxlength="28"]').first.fill("@kvrstudies")
                page.locator("#header-left-url").fill("https://youtube.com/@kvrstudies")
                page.get_by_role("button", name="Apply header slots").click()
                page.get_by_role("status").first.wait_for(state="visible", timeout=5000)

                # Reload page and confirm hydrated state keeps @kvrstudies and staged sources
                page.reload(wait_until="networkidle", timeout=25000)
                page.get_by_role("button", name="Header & Footer").first.click()
                page.get_by_text("@kvrstudies").first.wait_for(state="visible", timeout=10000)

                # 6. Trigger live PDF Preview render and verify Preview READY + Export PDF receipt
                page.get_by_role("button", name="Sync state + preview").click()
                page.get_by_text("READY").first.wait_for(state="visible", timeout=15000)

                page.get_by_role("button", name="Export & QA").first.click()
                page.get_by_role("button", name="Export PDF").click()
                page.get_by_text("Export complete", exact=False).first.wait_for(state="visible", timeout=15000)

                assert not page_errors, f"Uncaught page errors: {page_errors}"
                assert not console_errors, f"Console errors: {console_errors}"
                ctx.close()
                browser.close()
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
