"""External print preflight path (ADR-0008, contract §15.6, amendment A3).

Typst 0.15.2 has NO native PDF/X or ICC support (typst/typst#3143 —
hard limit). The free stack's only PDF/X path is an EXTERNAL Ghostscript
conversion (`pdfwrite -dPDFX=true`, PDF/X-3 semantics) with optional ICC
profiles for the DefaultRGB/DefaultCMYK resources. This module:

- `pdfx_command(...)` — pure argv builder (no side effects, no shell);
- `convert_pdfx(...)` — runs the command and fails closed with
  `LccError(LccFailure.PRN)` when Ghostscript is absent, exits non-zero,
  or produces no PDF output. No silent fallback, no cloud, no paid tool.

Non-claims (contract §11 A3): PDF/X-3 semantics only; full PDF/X
conformance is NOT validated (no free PDF/X validator in the stack);
local conversion when `gs` is absent is not claimed — the CI gate
demonstrates the external path on a Typst-produced PDF/A-2b output.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Sequence

from uape_layout.layout_composition import LccError, LccFailure

__all__ = ["pdfx_command", "convert_pdfx"]

#: Executables tried, in order, when ``gs`` is not given explicitly.
GS_CANDIDATES: Sequence[str] = ("gs", "gswin64c", "gswin32c")


def pdfx_command(
    src: Path,
    dst: Path,
    *,
    gs: str = "gs",
    icc_rgb: Optional[Path] = None,
    icc_cmyk: Optional[Path] = None,
) -> List[str]:
    """Build the Ghostscript PDF/X-3 conversion argv (R-LCC-15.6).

    Pure function: no execution, no filesystem access. `-dPDFX=true` is
    the pdfwrite distiller parameter (PDF/X-3 semantics); the DefaultRGB/
    DefaultCMYK resources are supplied via profile flags when given.
    """
    cmd: List[str] = [
        gs,
        "-dBATCH",
        "-dNOPAUSE",
        "-dSAFER",
        "-sDEVICE=pdfwrite",
        "-dPDFX=true",
        f"-sOutputFile={dst}",
    ]
    if icc_rgb is not None:
        cmd.append(f"-sDefaultRGBProfile={icc_rgb}")
    if icc_cmyk is not None:
        cmd.append(f"-sDefaultCMYKProfile={icc_cmyk}")
    cmd.append(str(src))
    return cmd


def convert_pdfx(
    src: Path,
    dst: Path,
    *,
    gs: Optional[str] = None,
    icc_rgb: Optional[Path] = None,
    icc_cmyk: Optional[Path] = None,
    timeout_s: int = 120,
) -> Path:
    """Run the external PDF/X conversion, fail closed (R-LCC-15.6).

    Raises ``LccError(LccFailure.PRN)`` when no Ghostscript executable is
    found, the conversion exits non-zero, or ``dst`` is not a PDF.
    """
    src = Path(src)
    dst = Path(dst)
    if gs is None:
        gs = next((c for c in GS_CANDIDATES if shutil.which(c)), None)
    if gs is None:
        raise LccError(
            LccFailure.PRN,
            "Ghostscript not found on PATH (external PDF/X path unavailable; "
            "install gs or run the CI demo)",
        )
    try:
        # Never use the final path as proof of output: it may already contain
        # an older PDF. A private, fresh directory also keeps failures from
        # destroying a previous successful conversion.
        with tempfile.TemporaryDirectory(prefix=".pdfx-", dir=dst.parent) as work:
            output = Path(work) / "output.pdf"
            cmd = pdfx_command(src, output, gs=gs, icc_rgb=icc_rgb, icc_cmyk=icc_cmyk)
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout_s, check=False,
            )
            if proc.returncode != 0:
                tail = (proc.stderr or proc.stdout or "").strip()[-500:]
                raise LccError(LccFailure.PRN, f"Ghostscript exited {proc.returncode}: {tail}")
            if not output.is_file() or not output.read_bytes().startswith(b"%PDF"):
                raise LccError(LccFailure.PRN, f"Ghostscript produced no PDF at {dst}")
            output.replace(dst)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LccError(LccFailure.PRN, f"Ghostscript invocation failed: {exc}") from exc
    return dst
