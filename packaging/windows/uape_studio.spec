# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir spec building dual Windows executables in dist/UAPE-Studio/:
  - UAPE-Studio.exe (console=False, NiceGUI Operator Studio GUI)
  - uape-render.exe (console=True, stdin->stdout & file PDF CLI)
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

REPO_ROOT = Path(SPECPATH).resolve().parents[1]

datas = [
    (str(REPO_ROOT / "master.typ"), "."),
    (str(REPO_ROOT / "renderer-registry.json"), "."),
    (str(REPO_ROOT / "fonts"), "fonts"),
    (str(REPO_ROOT / "vendor_typst_packages"), "vendor_typst_packages"),
    (str(REPO_ROOT / "licensing"), "licensing"),
    (str(REPO_ROOT / "admission"), "admission"),
    (str(REPO_ROOT / "attribution"), "attribution"),
]
binaries = []
hiddenimports = [
    "studio_app",
    "batch_orchestrator",
    "convergence_engine",
    "line_split_auditor",
    "pagination_dp",
    "qa_gate",
    "typst_renderer",
    "vector_card",
    "vision_critic",
    "nicegui",
    "typst",
    "uharfbuzz",
    "pymupdf",
    "fitz",
    "matplotlib",
    "matplotlib.backends.backend_agg",
    "matplotlib.backends.backend_svg",
    "cv2",
    "kiwisolver",
    "shapely",
    "openpyxl",
    "polars",
    "docx",
    "cairo",
    "pydantic",
    "markdown_it",
    "mdit_py_plugins",
    "yaml",
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "fastapi",
    "starlette",
    "python_multipart",
]


def _safe_collect_all(pkg_name: str) -> None:
    try:
        pkg_datas, pkg_bins, pkg_hidden = collect_all(pkg_name)
    except Exception:
        return
    datas.extend(pkg_datas)
    binaries.extend(pkg_bins)
    hiddenimports.extend(pkg_hidden)


for _pkg in ("nicegui", "matplotlib", "docx", "shapely", "cv2", "cairo", "pymupdf", "polars"):
    _safe_collect_all(_pkg)

for _sub_pkg in ("uape_layout", "uvicorn"):
    try:
        hiddenimports.extend(collect_submodules(_sub_pkg))
    except Exception:
        pass

try:
    datas.extend(collect_data_files("typst"))
except Exception:
    pass

hiddenimports = sorted(set(hiddenimports))
pathex = [str(REPO_ROOT), str(REPO_ROOT / "src")]
excludes = ["pytest", "_pytest", "hypothesis", "tkinter"]

a_studio = Analysis(
    [str(REPO_ROOT / "packaging" / "windows" / "studio_launcher.py")],
    pathex=list(pathex),
    binaries=list(binaries),
    datas=list(datas),
    hiddenimports=list(hiddenimports),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=list(excludes),
    noarchive=False,
)

a_cli = Analysis(
    [str(REPO_ROOT / "packaging" / "windows" / "cli_entry.py")],
    pathex=list(pathex),
    binaries=list(binaries),
    datas=list(datas),
    hiddenimports=list(hiddenimports),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=list(excludes),
    noarchive=False,
)

pyz_studio = PYZ(a_studio.pure)
pyz_cli = PYZ(a_cli.pure)

exe_studio = EXE(
    pyz_studio,
    a_studio.scripts,
    [],
    exclude_binaries=True,
    name="UAPE-Studio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

exe_cli = EXE(
    pyz_cli,
    a_cli.scripts,
    [],
    exclude_binaries=True,
    name="uape-render",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe_studio,
    a_studio.binaries,
    a_studio.datas,
    exe_cli,
    a_cli.binaries,
    a_cli.datas,
    strip=False,
    upx=False,
    name="UAPE-Studio",
)
