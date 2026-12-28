from __future__ import annotations

import json
import sys
from pathlib import Path

from uape_layout.resources import bundle_root, default_data_dir, resolve_data_path


def test_bundle_root_uses_meipass_when_frozen(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert bundle_root() == tmp_path.resolve()
    target = tmp_path / "master.typ"
    target.write_text("// ok", encoding="utf-8")
    assert resolve_data_path("master.typ") == target.resolve()


def test_bundle_root_dev_mode_points_to_repo_root(monkeypatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    root = bundle_root()
    assert (root / "master.typ").is_file()
    assert resolve_data_path("master.typ") == (root / "master.typ").resolve()


def test_default_data_dir_respects_env_and_frozen_localappdata(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("UAPE_DATA_DIR", str(tmp_path / "custom"))
    assert default_data_dir("UAPE-Studio") == (tmp_path / "custom").resolve()
    monkeypatch.delenv("UAPE_DATA_DIR")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))
    assert default_data_dir("UAPE-Studio") == (tmp_path / "LocalAppData" / "UAPE-Studio").resolve()


def test_default_data_dir_frozen_posix_fallback_and_dev_cwd(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("UAPE_DATA_DIR", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    assert default_data_dir("UAPE-Studio") == (tmp_path / ".local" / "share" / "UAPE-Studio").resolve()

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert default_data_dir("UAPE-Studio") == (tmp_path / "xdg" / "UAPE-Studio").resolve()

    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.chdir(tmp_path)
    assert default_data_dir("UAPE-Studio") == tmp_path.resolve()


def test_resolve_master_template_uses_frozen_bundle(monkeypatch, tmp_path: Path) -> None:
    import typst_renderer

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    bundled_master = tmp_path / "master.typ"
    bundled_master.write_text("// frozen master", encoding="utf-8")
    assert typst_renderer.resolve_master_template() == bundled_master.resolve()


def test_font_assurance_resolves_frozen_fonts_dir(monkeypatch, tmp_path: Path) -> None:
    from uape_layout import font_assurance

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    bundled_fonts = tmp_path / "fonts"
    bundled_fonts.mkdir()
    assert font_assurance._resolve_fonts_dir() == bundled_fonts.resolve()


def test_vendor_typst_packages_uses_frozen_bundle(monkeypatch, tmp_path: Path) -> None:
    import batch_orchestrator

    bundle_dir = tmp_path / "meipass"
    pkg_src = bundle_dir / "vendor_typst_packages" / "preview" / "mitex" / "0.2.8"
    pkg_src.mkdir(parents=True)
    (pkg_src / "typst.toml").write_text('[package]\nname = "mitex"\nversion = "0.2.8"\n', encoding="utf-8")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle_dir), raising=False)

    target_dir = tmp_path / "out_pkgs"
    vendored = batch_orchestrator.vendor_typst_packages(target_dir, packages=(("mitex", "0.2.8"),))
    expected = (target_dir / "preview" / "mitex" / "0.2.8").resolve()
    assert vendored == {"mitex:0.2.8": expected}
    assert (expected / "typst.toml").is_file()


def test_renderer_registry_uses_frozen_bundle(monkeypatch, tmp_path: Path) -> None:
    from uape_layout import renderer_registry

    monkeypatch.delenv("UAPE_RENDERER_REGISTRY", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    reg_path = tmp_path / "renderer-registry.json"
    reg_path.write_text(
        json.dumps(
            {
                "schema_version": renderer_registry.REGISTRY_SCHEMA_VERSION,
                "ir_version": "1.0.0",
                "generated": "test",
                "entries": [
                    {
                        "renderer_id": "frozen-probe",
                        "domain": "test",
                        "channel": "core",
                        "ir_versions": ["1.0.0"],
                        "fence_types": ["frozen-probe"],
                        "output_formats": ["svg"],
                        "license": "MIT",
                        "execution_mode": "declarative",
                        "promotion_status": "promoted",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    reg = renderer_registry.load_registry()
    assert reg.entry("frozen-probe").renderer_id == "frozen-probe"


def test_stem_runner_fails_fast_when_frozen(monkeypatch, tmp_path: Path) -> None:
    import subprocess
    import pytest
    from uape_layout import stem_runner

    monkeypatch.setattr(sys, "frozen", True, raising=False)

    def _boom(*_args, **_kwargs):
        raise AssertionError("subprocess must not be called when frozen")

    monkeypatch.setattr(subprocess, "run", _boom)
    monkeypatch.setattr(subprocess, "Popen", _boom)

    with pytest.raises(RuntimeError, match="frozen"):
        stem_runner._execute_worker(
            user_code="x = 1",
            out_svg=tmp_path / "out.svg",
            out_png=tmp_path / "out.png",
            palette_override=None,
            policy=stem_runner.SandboxPolicy(mode="auto"),
        )

    with pytest.raises(RuntimeError, match="frozen"):
        stem_runner._run_windows_job_bounded(
            cmd=[sys.executable, "script.py"],
            cwd=tmp_path,
            env={},
            wall_timeout=5,
            memory_limit_bytes=64 * 1024 * 1024,
        )


def test_plugin_pipeline_fails_fast_when_frozen(monkeypatch, tmp_path: Path) -> None:
    import subprocess
    import pytest
    from uape_layout import plugin_pipeline
    from uape_layout.rendering_harness import FigureRenderError
    from uape_layout.stem_runner import SandboxPolicy

    monkeypatch.setattr(sys, "frozen", True, raising=False)

    def _boom(*_args, **_kwargs):
        raise AssertionError("subprocess must not be called when frozen")

    monkeypatch.setattr(subprocess, "run", _boom)
    monkeypatch.setattr(subprocess, "Popen", _boom)

    with pytest.raises(FigureRenderError, match="frozen"):
        plugin_pipeline._run_worker(
            script="x = 1",
            out_svg=tmp_path / "out.svg",
            out_png=tmp_path / "out.png",
            validator="stem",
            policy=SandboxPolicy(mode="auto"),
        )

    with pytest.raises(FigureRenderError, match="frozen"):
        plugin_pipeline._sandbox_command(
            script="x = 1",
            sandbox_dir=tmp_path,
            policy=SandboxPolicy(mode="auto"),
        )
