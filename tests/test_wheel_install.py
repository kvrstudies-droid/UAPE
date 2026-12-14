import os
import subprocess
import sys
import textwrap
import venv
import zipfile
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]


def _run(command: list[str], *, cwd: Path) -> None:
    result = subprocess.run(
        command,
        cwd=cwd,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, f"{command}\n{result.stdout}\n{result.stderr}"


def test_installed_wheel_renders_with_bundled_template_outside_checkout(tmp_path: Path) -> None:
    wheelhouse = tmp_path / "wheelhouse"
    wheelhouse.mkdir()
    _run(
        [
            sys.executable,
            "-m",
            "pip",
            "--disable-pip-version-check",
            "wheel",
            "--no-deps",
            "--wheel-dir",
            str(wheelhouse),
            str(REPOSITORY),
        ],
        cwd=tmp_path,
    )
    wheels = list(wheelhouse.glob("uape_layout_engine-*.whl"))
    assert len(wheels) == 1
    wheel = wheels[0]
    with zipfile.ZipFile(wheel) as archive:
        templates = [name for name in archive.namelist() if name.endswith("/share/uape_layout/master.typ")]
        assert len(templates) == 1
        assert archive.read(templates[0]) == (REPOSITORY / "master.typ").read_bytes()

    environment = tmp_path / "clean-venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    _run(
        [str(python), "-m", "pip", "--disable-pip-version-check", "install", str(wheel)],
        cwd=tmp_path,
    )

    outside = tmp_path / "outside-checkout"
    outside.mkdir()
    assert not outside.is_relative_to(REPOSITORY)
    script = textwrap.dedent(
        """
        import sys
        from pathlib import Path

        import pymupdf
        import batch_orchestrator
        import typst_renderer
        import uape_layout
        from batch_orchestrator import build_archival_book
        from typst_renderer import resolve_master_template
        from uape_layout.parsers import parse_markdown_to_ir
        from uape_layout.schema import DocumentManifest

        environment = Path(sys.prefix).resolve()
        for module in (batch_orchestrator, typst_renderer, uape_layout):
            assert Path(module.__file__).resolve().is_relative_to(environment), module.__file__
        bundled = resolve_master_template()
        assert bundled.is_relative_to(environment), bundled
        assert bundled.parts[-3:] == ("share", "uape_layout", "master.typ"), bundled
        assert not Path("master.typ").exists()

        manifest = DocumentManifest(
            doc_title="Wheel template",
            blocks=parse_markdown_to_ir("# Wheel template\\n\\nInstalled rendering works."),
        )
        result = build_archival_book(
            manifest=manifest,
            typst_root_dir=Path("typst_root"),
            cache_dir=Path("cache"),
            output_pdf_path=Path("book.pdf"),
            sandbox_mode="auto",
            max_workers=1,
            max_outer_passes=1,
        )
        assert result.output_pdf_path.is_file()
        assert Path("typst_root/master.typ").read_bytes() == bundled.read_bytes()
        with pymupdf.open(str(result.output_pdf_path)) as pdf:
            assert len(pdf) == 1
            assert "Installed rendering works." in pdf[0].get_text()
        """
    )
    _run([str(python), "-I", "-c", script], cwd=outside)
