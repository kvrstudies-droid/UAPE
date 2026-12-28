"""Config and static validation tests for Windows MVP 01 packaging and CI."""
from __future__ import annotations

import ast
import importlib.util
import re
import socket
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SHA_PIN_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def test_windows_packaging_files_and_workflow_exist():
    assert (ROOT / "packaging/windows/studio_launcher.py").is_file()
    assert (ROOT / "packaging/windows/uape_studio.spec").is_file()
    assert (ROOT / "packaging/windows/uape_studio.iss").is_file()
    wf = yaml.safe_load((ROOT / ".github/workflows/windows-installer.yml").read_text(encoding="utf-8"))
    assert "windows-latest" in str(wf)
    assert "UAPE-Studio-MVP01-Setup.exe" in (ROOT / "packaging/windows/uape_studio.iss").read_text(encoding="utf-8")


def test_uape_studio_spec_defines_dual_executables_and_assets():
    spec_path = ROOT / "packaging/windows/uape_studio.spec"
    spec_text = spec_path.read_text(encoding="utf-8")
    # Spec must be valid Python syntax
    ast.parse(spec_text, filename=str(spec_path))

    for required_token in (
        "UAPE-Studio",
        "uape-render",
        "console=False",
        "console=True",
        "studio_launcher.py",
        "master.typ",
        "renderer-registry.json",
        "fonts",
        "vendor_typst_packages",
        "licensing",
        "admission",
        "attribution",
        "nicegui",
        "typst",
        "uharfbuzz",
        "pymupdf",
        "matplotlib",
        "cv2",
        "kiwisolver",
        "shapely",
        "openpyxl",
        "polars",
        "docx",
    ):
        assert required_token in spec_text, f"Missing {required_token!r} in uape_studio.spec"


def test_inno_setup_script_sections_shortcuts_and_tasks():
    iss_text = (ROOT / "packaging/windows/uape_studio.iss").read_text(encoding="utf-8")
    for section in ("[Setup]", "[Tasks]", "[Files]", "[Icons]", "[Registry]", "[Run]"):
        assert section in iss_text, f"Missing {section} in uape_studio.iss"
    for required in (
        "UAPE-Studio-MVP01-Setup",
        "UAPE-Studio.exe",
        "uape-render.exe",
        "desktopicon",
        "addtopath",
        "{uninstallexe}",
    ):
        assert required in iss_text, f"Missing {required!r} in uape_studio.iss"


def test_windows_workflow_pins_actions_and_smokes_bundle():
    wf = yaml.safe_load((ROOT / ".github/workflows/windows-installer.yml").read_text(encoding="utf-8"))
    assert wf["permissions"]["contents"] == "read"
    job = wf["jobs"]["build-windows-installer"]
    assert job["runs-on"] == "windows-latest"

    uses_values = [step["uses"] for step in job["steps"] if "uses" in step]
    assert uses_values, "Expected third-party actions in workflow steps"
    for uses_ref in uses_values:
        assert SHA_PIN_RE.match(uses_ref), f"Action not pinned to 40-char SHA: {uses_ref}"

    full_text = (ROOT / ".github/workflows/windows-installer.yml").read_text(encoding="utf-8")
    assert "PyInstaller" in full_text
    assert "uape_studio.spec" in full_text
    assert "uape_studio.iss" in full_text
    assert "uape-render.exe" in full_text
    assert "--preset" in full_text and "mobile" in full_text
    assert "UAPE-Studio-MVP01-Setup.exe" in full_text


def test_studio_launcher_port_selection_and_data_dir(monkeypatch, tmp_path):
    launcher_path = ROOT / "packaging/windows/studio_launcher.py"
    spec = importlib.util.spec_from_file_location("studio_launcher", launcher_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    monkeypatch.setenv("UAPE_DATA_DIR", str(tmp_path / "studio-data"))
    data_dir = mod.prepare_data_dir()
    assert data_dir == (tmp_path / "studio-data").resolve()
    assert data_dir.is_dir()

    # Bind a port and ensure find_free_port skips past it
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind(("127.0.0.1", 0))
        busy_port = occupied.getsockname()[1]
        chosen = mod.find_free_port("127.0.0.1", start_port=busy_port, max_attempts=10)
        assert chosen != busy_port
        assert chosen > busy_port

    # Simulate Windows console=False where sys.stdout / sys.stderr are None
    import sys

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    mod._redirect_stdio_if_missing(data_dir)
    try:
        assert sys.stdout is not None and sys.stderr is not None
        assert (data_dir / "logs" / "studio.log").is_file()
    finally:
        if sys.stdout is not None:
            sys.stdout.close()


def test_cli_entry_script_valid_and_freeze_safe():
    cli_entry = ROOT / "packaging/windows/cli_entry.py"
    assert cli_entry.is_file()
    text = cli_entry.read_text(encoding="utf-8")
    ast.parse(text, filename=str(cli_entry))
    assert "freeze_support" in text
    assert "uape_layout.cli" in text
