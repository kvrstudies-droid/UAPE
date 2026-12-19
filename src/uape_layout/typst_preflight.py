"""Deterministic Typst preflight and package gates.

Typst exits 0 even when it emits warnings (e.g. an unknown font family), so a
green compile does not mean a clean document. This module turns those
warnings into fail-closed issues, checks that every codepoint in the
manifest is covered by an available font (missing glyphs / tofu, including
silent substitution such as DejaVu for Telugu), and validates Typst package
manifests without requiring the external ``typst-package-check`` binary.

When the ``typst-lens`` binary is present it is invoked with ``--strict`` for
layout preflight (clipped overflow, box/page overflow, text overlap, missing
glyphs, contrast). Its absence degrades to the Python checks here and is
reported explicitly; it never silently passes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, List, Optional, Sequence

import typst


@dataclass(frozen=True)
class PreflightIssue:
    code: str
    detail: str
    severity: str = "error"  # "error" | "warning"
    source: str = "typst-preflight"

    def to_dict(self) -> dict:
        return asdict(self)


# --- Typst compiler warnings -------------------------------------------------

_UNKNOWN_FONT_RE = re.compile(r"unknown font family", re.IGNORECASE)
_MISSING_GLYPH_RE = re.compile(r"missing glyph|no glyph|notdef|tofu", re.IGNORECASE)


#: Layout non-convergence (ADR-0007 P5). The pinned 0.15.2 emits
#: "document did not converge within five attempts"; older issue text
#: (#6175) read "layout did not converge within 5 attempts" — match both.
_NONCONVERGENCE_RE = re.compile(
    r"(?:document|layout) did not converge within (?:5|five) attempts",
    re.IGNORECASE,
)


def audit_typst_warnings(warnings: Iterable[Any]) -> List[PreflightIssue]:
    """Classify ``compile_with_warnings`` output into fail-closed issues.

    Unknown font families are errors: Typst silently substitutes a fallback
    font, which is exactly the DejaVu-for-Telugu failure mode. Every other
    warning is surfaced as an error too, because the compiler exits 0 on
    warnings and they otherwise ship unnoticed.
    """
    issues: List[PreflightIssue] = []
    for warning in warnings:
        message = getattr(warning, "message", None) or str(warning)
        message = str(message).strip()
        if not message:
            continue
        if _UNKNOWN_FONT_RE.search(message):
            issues.append(PreflightIssue("font/unknown-family", message))
        elif _MISSING_GLYPH_RE.search(message):
            issues.append(PreflightIssue("glyph/missing", message))
        elif _NONCONVERGENCE_RE.search(message):
            # R-VCC-7.1 fail-closed with a diagnosable code: exit codes are
            # blind to warnings (ADR-0007 P5), so this MUST be text-matched.
            issues.append(PreflightIssue("typst/layout-nonconvergence", message))
        else:
            issues.append(PreflightIssue("typst/warning", message))
    return issues


def compile_typst_source(
    source: bytes | str,
    *,
    font_paths: Optional[Sequence[Path]] = None,
    ignore_system_fonts: bool = False,
    package_path: Optional[Path] = None,
    root: Optional[Path] = None,
    fail_on_warnings: bool = True,
) -> tuple[bytes, List[PreflightIssue]]:
    """Compile Typst source bytes and fail closed on any compiler warning."""
    data = source.encode("utf-8") if isinstance(source, str) else source
    kwargs: dict[str, Any] = {"format": "pdf"}
    if font_paths is not None:
        kwargs["font_paths"] = [str(Path(p).resolve()) for p in font_paths]
    if ignore_system_fonts:
        kwargs["ignore_system_fonts"] = True
    if package_path is not None:
        kwargs["package_path"] = str(Path(package_path).resolve())
    if root is not None:
        kwargs["root"] = str(Path(root).resolve())
    try:
        pdf_bytes, warnings = typst.compile_with_warnings(data, **kwargs)
    except Exception as exc:  # TypstError and friends
        raise RuntimeError(f"Typst compilation failed: {exc}") from exc
    issues = audit_typst_warnings(warnings)
    if fail_on_warnings and issues:
        detail = "; ".join(f"{issue.code}: {issue.detail}" for issue in issues)
        raise RuntimeError(f"Typst preflight failed: {detail}")
    return pdf_bytes, issues


# --- Font coverage (missing glyphs / silent substitution) --------------------

def _font_cmaps(
    font_paths: Optional[Sequence[Path]] = None,
    ignore_system_fonts: bool = False,
) -> list[tuple[str, set[int]]]:
    """Return (family, cmap) for every font Typst can see."""
    from matplotlib.ft2font import FT2Font

    fonts = typst.Fonts(
        font_paths=[str(Path(p).resolve()) for p in (font_paths or [])],
        include_system_fonts=not ignore_system_fonts,
        include_embedded_fonts=True,
    )
    result: list[tuple[str, set[int]]] = []
    seen: set[tuple[str, str]] = set()
    for info in fonts.fonts():
        path = getattr(info, "path", None)
        family = str(getattr(info, "family", "unknown"))
        if not path:
            continue
        key = (family, str(path))
        if key in seen:
            continue
        seen.add(key)
        try:
            cmap = FT2Font(str(path)).get_charmap()
        except (OSError, RuntimeError, ValueError):
            continue
        result.append((family, set(cmap)))
    return result


def _needs_coverage(char: str) -> bool:
    if char.isspace():
        return False
    if unicodedata.category(char) == "Cf":
        return False
    return True


def audit_text_font_coverage(
    texts: Iterable[str],
    font_paths: Optional[Sequence[Path]] = None,
    ignore_system_fonts: bool = False,
) -> List[PreflightIssue]:
    """Fail when any codepoint has no covering font (tofu / substitution).

    A character is covered when at least one available font's cmap contains
    it. Combining marks are checked too, because Indic shaping needs them.
    """
    codepoints: set[int] = set()
    for text in texts:
        for char in text:
            if _needs_coverage(char):
                codepoints.add(ord(char))
    if not codepoints:
        return []
    cmaps = _font_cmaps(font_paths, ignore_system_fonts)
    if not cmaps:
        return [PreflightIssue("font/no-fonts", "No fonts are available for coverage checks.")]
    issues: List[PreflightIssue] = []
    for codepoint in sorted(codepoints):
        if not any(codepoint in cmap for _, cmap in cmaps):
            char = chr(codepoint)
            name = unicodedata.name(char, "<unnamed>")
            issues.append(
                PreflightIssue(
                    "glyph/missing",
                    f"No available font covers U+{codepoint:04X} ({name!r}); "
                    "the renderer would emit tofu or silently substitute.",
                )
            )
    return issues


def manifest_texts(blocks: Sequence[Any]) -> List[str]:
    """All reader-facing text in a manifest, for coverage checks."""
    from uape_layout.schema import ImageNode, StemPlotNode, TextSpan

    texts: List[str] = []
    for block in blocks:
        for attr in ("caption", "alt_text", "fallback_summary"):
            value = getattr(block, attr, None)
            if isinstance(value, str) and value:
                texts.append(value)
        if isinstance(block, ImageNode):
            texts.extend(block.expected_labels)
        if isinstance(block, StemPlotNode):
            texts.append(block.code)
        spans = getattr(block, "spans", None)
        if spans:
            texts.extend(span.text for span in spans if isinstance(span, TextSpan))
        items = getattr(block, "items", None)
        if items:
            for item in items:
                texts.extend(span.text for span in item if isinstance(span, TextSpan))
        headers = getattr(block, "headers", None)
        rows = getattr(block, "rows", None)
        if headers:
            for cell in headers:
                texts.extend(span.text for span in cell.spans if isinstance(span, TextSpan))
        if rows:
            for row in rows:
                for cell in row:
                    texts.extend(span.text for span in cell.spans if isinstance(span, TextSpan))
    return texts


# --- Package gate ------------------------------------------------------------

_PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9\-_]*$")
_PACKAGE_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.\-]+)?$")


def audit_typst_package(package_dir: Path) -> List[PreflightIssue]:
    """Validate a Typst package directory (manifest, entrypoint, license).

    This mirrors the deterministic subset of ``typst-package-check`` that
    matters for UAPE's vendored ``@preview`` packages: a parseable
    ``typst.toml`` with a valid name/version/license and an entrypoint that
    exists on disk. It never fetches from the network.
    """
    root = Path(package_dir).resolve()
    issues: List[PreflightIssue] = []
    manifest_path = root / "typst.toml"
    if not manifest_path.is_file():
        return [PreflightIssue("package/manifest-missing", f"No typst.toml in {root}.")]
    try:
        manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError) as exc:
        return [PreflightIssue("package/manifest-invalid", f"typst.toml is not parseable: {exc}")]
    package = manifest.get("package")
    if not isinstance(package, dict):
        return [PreflightIssue("package/manifest-invalid", "typst.toml has no [package] table.")]
    name = str(package.get("name", ""))
    version = str(package.get("version", ""))
    license_id = str(package.get("license", ""))
    entrypoint = str(package.get("entrypoint", ""))
    if not _PACKAGE_NAME_RE.match(name):
        issues.append(PreflightIssue("package/name-invalid", f"Invalid package name {name!r}."))
    if not _PACKAGE_VERSION_RE.match(version):
        issues.append(PreflightIssue("package/version-invalid", f"Invalid package version {version!r}."))
    if not license_id.strip():
        issues.append(PreflightIssue("package/license-missing", "Package license is missing."))
    if not entrypoint:
        issues.append(PreflightIssue("package/entrypoint-missing", "Package entrypoint is missing."))
    elif not (root / entrypoint).is_file():
        issues.append(
            PreflightIssue(
                "package/entrypoint-missing",
                f"Entrypoint {entrypoint!r} does not exist; the package would fail to compile.",
            )
        )
    return issues


def run_typst_package_check(package_dir: Path) -> tuple[str, List[PreflightIssue]]:
    """Run the official checker when installed; otherwise the local gate.

    Returns ("official" | "local" | "unavailable", issues). The official
    binary is never required: CI treats "local" as a pass only when the
    local gate is clean, and records which checker ran.
    """
    binary = shutil.which("typst-package-check")
    if binary is None:
        return "local", audit_typst_package(package_dir)
    try:
        proc = subprocess.run(
            [binary, "check", str(Path(package_dir).resolve())],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return "unavailable", [PreflightIssue("package/checker-failed", str(exc))]
    output = (proc.stdout or "") + (proc.stderr or "")
    issues: List[PreflightIssue] = []
    for line in output.splitlines():
        if line.strip().startswith(("error", "warning")):
            severity = "error" if line.strip().startswith("error") else "warning"
            issues.append(PreflightIssue("package/official", line.strip(), severity=severity))
    if proc.returncode not in (0, 1):
        issues.append(PreflightIssue("package/checker-failed", f"Exit code {proc.returncode}."))
    return "official", issues


# --- typst-lens (optional external preflight) --------------------------------

def run_typst_lens(source_path: Path, *, strict: bool = True) -> tuple[str, List[PreflightIssue], str]:
    """Run ``typst-lens check --strict`` when the binary is installed.

    Returns (status, issues, raw_output) where status is "official",
    "unavailable" (binary missing), or "failed" (could not run). A clean
    typst-lens report is a layout preflight pass, not a PDF/UA certification.
    """
    binary = shutil.which("typst-lens")
    if binary is None:
        return "unavailable", [], ""
    args = [binary, "check", str(Path(source_path).resolve()), "--format", "json"]
    if strict:
        args.append("--strict")
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=180, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return "failed", [PreflightIssue("lens/run-failed", str(exc))], ""
    raw = proc.stdout or ""
    issues: List[PreflightIssue] = []
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    diagnostics = payload.get("diagnostics", []) if isinstance(payload, dict) else []
    for item in diagnostics:
        if not isinstance(item, dict):
            continue
        code = str(item.get("code", "lens/finding"))
        message = str(item.get("message", ""))
        severity = str(item.get("severity", "error"))
        issues.append(PreflightIssue(code, message, severity=severity, source="typst-lens"))
    if proc.returncode == 2:
        return "failed", issues, raw
    return "official", issues, raw


def preflight_report(
    source_path: Optional[Path] = None,
    package_dir: Optional[Path] = None,
    texts: Optional[Iterable[str]] = None,
    font_paths: Optional[Sequence[Path]] = None,
    ignore_system_fonts: bool = False,
) -> dict:
    """One JSON-serializable preflight report for the agent harness."""
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "lens": {"status": "skipped", "issues": []},
        "package": {"status": "skipped", "issues": []},
        "font_coverage": [],
        "status": "pass",
    }
    if source_path is not None:
        status, issues, _ = run_typst_lens(source_path)
        report["lens"] = {"status": status, "issues": [i.to_dict() for i in issues]}
    if package_dir is not None:
        status, issues = run_typst_package_check(package_dir)
        report["package"] = {"status": status, "issues": [i.to_dict() for i in issues]}
    if texts is not None:
        report["font_coverage"] = [
            i.to_dict() for i in audit_text_font_coverage(texts, font_paths, ignore_system_fonts)
        ]
    all_issues = (
        report["lens"]["issues"] + report["package"]["issues"] + report["font_coverage"]
    )
    report["status"] = "fail" if any(i["severity"] == "error" for i in all_issues) else "pass"
    return report
