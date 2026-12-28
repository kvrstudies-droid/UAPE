"""Import pipeline (MVP 02 gap 1 — CRITICAL) — the FULL per-source run.

"Run import" executes this pipeline for every source in ``import.sources[]``:

1. **File validation** — format allowlist (``md``, ``typst``, ``html``,
   ``json`` — declared below), size ``<= MAX_SOURCE_SIZE`` (10 MB), UTF-8
   (binary rejected), filename rules (no ``..``, no absolute paths, no
   symlinks).  Failures are recorded as ``ValidationError{file, reason}``
   in the report's ``rejections`` — never dropped (INV-006/INV-033).
2. **AST guard** — every fenced code block in an executable fence language
   runs the existing :func:`uape_layout.ast_guard.validate_stem_ast`.
   Failures record ``ValidationError{file, block, reason}``.  Declared
   policy: non-executable fence dialects (typst, fletcher, smarts, json …)
   are not Python-AST-guarded — no code path executes them; their safety
   is parse-time sanitization + their declarative parsers.
3. **Link extraction** (PR #17) — hrefs, anchor text, rel, position through
   :func:`uape_layout.link_extraction.extract_links_from_manifest`; scheme
   allowlist (http, https, mailto, tel) with every rejection recorded.
   NO FETCH anywhere in this module (INV-008).
4. **Classification** (INV-023) — deterministic, fetch-free
   (:func:`uape_layout.studio.classify.classify_link`) populating
   marketing/community candidate rows (candidates only — INV-024).
5. **Collision detection** (PR #16) — figure names -> canonical IDs,
   suffix resolution via :func:`uape_layout.import_integrity.analyze_import`.
6. **Duplicate detection** — natural key + content hash (same analyzer;
   duplicates are recorded candidates, never auto-merged).
7. **Sandbox policy check** — ``bwrap`` + ``prlimit`` presence is recorded
   (fail-closed execution lives in ``stem_runner.SandboxPolicy`` strict
   mode; import never executes code).
8. **Candidate registration** — the caller (adapter) registers
   ``extracted_links`` into marketing/community as CANDIDATES.
9. **Validation report** — errors[], warnings[], rejections[], status
   ``clean | degraded`` (any error or rejection -> degraded, never clean;
   "never silently succeed").
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import shutil
import unicodedata
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Sequence, Tuple

import yaml
from pydantic import BaseModel, Field

from ..ast_guard import StemSecurityViolation, validate_stem_ast
from ..import_integrity import FigureRef, analyze_import
from ..link_extraction import extract_links_from_manifest
from ..schema import DocumentManifest, HeadingNode, ParagraphNode, TextSpan
from .state import ValidationEntry

# ---- declared limits (documented, machine-checked) ------------------------
MAX_SOURCE_SIZE = 10 * 1024 * 1024  # 10 MB per source
ALLOWED_FORMATS: Tuple[str, ...] = ("md", "typst", "html", "json", "docx", "csv", "xlsx")
_FORMAT_SUFFIXES: Dict[str, Tuple[str, ...]] = {
    "md": (".md", ".markdown"),
    "typst": (".typ",),
    "html": (".html", ".htm"),
    "json": (".json",),
    "docx": (".docx",),
    "csv": (".csv",),
    "xlsx": (".xlsx",),
}
_BINARY_FORMATS = frozenset({"docx", "xlsx"})
# Fence languages whose blocks EXECUTE in this pipeline -> AST-guarded.
GUARDED_FENCE_LANGS: Tuple[str, ...] = ("python", "py", "stem", "python-stem")
ALLOWED_SCHEMES: Tuple[str, ...] = ("http", "https", "mailto", "tel")

_FENCE_RE = re.compile(r"```([^\n`]*)\r?\n(.*?)```", re.S)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_HTML_A_RE = re.compile(r"<a\s[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
_TYPST_LINK_RE = re.compile(r'#link\("([^"]+)"\)(?:\[([^\]]*)\])?')
_JSON_LINK_RE = re.compile(r'"(?:href|url)"\s*:\s*"([^"]+)"')
_TAG_RE = re.compile(r"<[^>]+>")
_FRONT_MATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(\r?\n|\Z)", re.S)


class SourceResult(BaseModel):
    file: str
    format: str
    status: str  # clean | degraded | rejected
    links_found: int = 0
    figures_found: int = 0
    fences_guarded: int = 0


class ImportReport(BaseModel):
    errors: List[ValidationEntry] = Field(default_factory=list)
    warnings: List[ValidationEntry] = Field(default_factory=list)
    rejections: List[ValidationEntry] = Field(default_factory=list)
    status: str = "clean"  # clean | degraded
    files: List[SourceResult] = Field(default_factory=list)
    collision_report: List[Dict[str, Any]] = Field(default_factory=list)
    duplicate_report: List[Dict[str, Any]] = Field(default_factory=list)
    sandbox_policy: Dict[str, Any] = Field(default_factory=dict)
    extracted_links: List[Dict[str, Any]] = Field(default_factory=list)
    checks_run: Dict[str, int] = Field(default_factory=dict)  # category -> executions
    repairs: List[Dict[str, str]] = Field(default_factory=list)
    files_processed: int = 0
    links_extracted: int = 0
    figures_detected: int = 0

    def count_check(self, category: str, n: int = 1) -> None:
        self.checks_run[category] = self.checks_run.get(category, 0) + n

    def to_validation(self) -> Dict[str, Any]:
        """The state-shaped report (import.validation)."""
        return {
            "status": self.status,
            "errors": [e.model_dump() for e in self.errors],
            "warnings": [w.model_dump() for w in self.warnings],
            "rejections": [r.model_dump() for r in self.rejections],
            "files_processed": self.files_processed,
            "links_extracted": self.links_extracted,
            "figures_detected": self.figures_detected,
        }


class _Normalized(BaseModel):
    name: str
    fmt: str
    text: str
    content_hash: str


def _suffix_format(name: str) -> Optional[str]:
    suffix = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    for fmt, suffixes in _FORMAT_SUFFIXES.items():
        if suffix in suffixes:
            return fmt
    return None


def validate_source(source: Dict[str, Any]) -> Tuple[Optional[_Normalized], List[ValidationEntry]]:
    """Step 1 — file validation.  Returns (normalized, rejections)."""
    rejections: List[ValidationEntry] = []
    path = source.get("path")
    if path is not None:
        p = Path(path)
        name = str(source.get("name") or p.name)
        if p.is_symlink():
            rejections.append(ValidationEntry(file=name, reason="symlink sources are rejected (filename policy)"))
            return None, rejections
        if not p.is_file():
            rejections.append(ValidationEntry(file=name, reason=f"source file not found: {p}"))
            return None, rejections
        data = p.read_bytes()
    else:
        name = str(source.get("name") or "upload")
        raw = source.get("data")
        if raw is None and source.get("data_b64") is not None:
            import base64

            try:
                raw = base64.b64decode(source["data_b64"], validate=True)
            except Exception:  # noqa: BLE001
                rejections.append(ValidationEntry(file=name, reason="corrupt base64 payload"))
                return None, rejections
        if raw is None:
            content = source.get("content")
            data = (content or "").encode("utf-8")
        else:
            data = bytes(raw)

    # filename policy: no traversal, no absolute paths
    pure = PurePosixPath(name.replace("\\", "/"))
    if ".." in pure.parts:
        rejections.append(ValidationEntry(file=name, reason="filename contains '..' (path traversal rejected)"))
        return None, rejections
    if pure.is_absolute() or name.startswith("/"):
        rejections.append(ValidationEntry(file=name, reason="absolute filename rejected"))
        return None, rejections

    fmt = _suffix_format(name)
    if fmt not in ALLOWED_FORMATS:
        rejections.append(ValidationEntry(
            file=name,
            reason=f"format not in allowlist {ALLOWED_FORMATS} (declared, documented)",
        ))
        return None, rejections

    if len(data) > MAX_SOURCE_SIZE:
        rejections.append(ValidationEntry(
            file=name, reason=f"size {len(data)} exceeds MAX_SOURCE_SIZE {MAX_SOURCE_SIZE}"))
        return None, rejections

    if fmt in _BINARY_FORMATS:
        if not zipfile.is_zipfile(io.BytesIO(data)):
            rejections.append(ValidationEntry(
                file=name, reason=f"corrupt or non-ZIP {fmt} payload"))
            return None, rejections
        text = ""
    else:
        if b"\x00" in data:
            rejections.append(ValidationEntry(file=name, reason="binary content rejected (NUL byte found)"))
            return None, rejections
        try:
            text = data.decode("utf-8")  # strict — reject binary/non-UTF-8
        except UnicodeDecodeError as exc:
            rejections.append(ValidationEntry(file=name, reason=f"encoding is not UTF-8 ({exc.reason})"))
            return None, rejections

    return (_Normalized(name=name, fmt=fmt, text=text,
                        content_hash=hashlib.sha256(data).hexdigest()),
            rejections)


def extract_fences(text: str) -> List[Dict[str, str]]:
    """Fenced code blocks -> [{lang, name, body, ordinal}]."""
    out: List[Dict[str, str]] = []
    for i, m in enumerate(_FENCE_RE.finditer(text)):
        header = m.group(1).strip().split()
        lang = header[0].lower() if header else ""
        name = ""
        for token in header[1:]:
            for key in ("fig-id=", "name="):
                if token.startswith(key):
                    name = token[len(key):]
        out.append({"lang": lang, "name": name, "body": m.group(2), "ordinal": str(i)})
    return out


def _spans_for(text: str, fmt: str) -> List[TextSpan]:
    spans: List[TextSpan] = []
    if fmt in ("md", "html"):
        for m in _HTML_A_RE.finditer(text):
            spans.append(TextSpan(text=_TAG_RE.sub("", m.group(2)).strip(), link=m.group(1)))
        if fmt == "md":
            for m in _MD_LINK_RE.finditer(text):
                spans.append(TextSpan(text=m.group(1), link=m.group(2)))
    elif fmt == "typst":
        for m in _TYPST_LINK_RE.finditer(text):
            spans.append(TextSpan(text=(m.group(2) or m.group(1)).strip(), link=m.group(1)))
    elif fmt == "json":
        for m in _JSON_LINK_RE.finditer(text):
            spans.append(TextSpan(text=m.group(1), link=m.group(1)))
    return spans


def _figures_for(fences: Sequence[Dict[str, str]], source_name: str) -> List[FigureRef]:
    figures: List[FigureRef] = []
    for f in fences:
        seed = f"{source_name}\0{f['lang']}\0{f['body']}"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]
        figures.append(FigureRef(
            element_id=f"img_{int(f['ordinal']):04d}_{digest}",
            declared_name=f["name"] or None,
            lang=f["lang"] or "text",
            body=f["body"],
        ))
    return figures


def check_sandbox_policy() -> Dict[str, Any]:
    """Step 7 — sandbox policy: bwrap + prlimit configured?  Recorded always;
    execution-side enforcement is stem_runner strict mode (fail-closed)."""
    has_bwrap = shutil.which("bwrap") is not None
    has_prlimit = shutil.which("prlimit") is not None
    configured = has_bwrap and has_prlimit
    return {
        "configured": configured,
        "bwrap": has_bwrap,
        "prlimit": has_prlimit,
        "detail": ("bwrap+prlimit configured" if configured else
                   "bwrap/prlimit missing — stem_runner strict mode fails closed at execution"),
    }


def evaluate_wrapping(name: str, text: str) -> List[ValidationEntry]:
    """Wrapping syntax/schema evaluation (content-wrapping contract): JSON
    sources must be bare envelopes; every CW-* finding is recorded."""
    from ..content_wrapping import validate_text

    result, code = validate_text(text)
    if code == 0:
        return []
    out: List[ValidationEntry] = []
    for err in (result.get("errors") or [])[:8]:
        out.append(ValidationEntry(
            file=name,
            reason=f"wrapping schema {err.get('code', '?')} ({err.get('kind', 'schema')}): "
                   f"{err.get('message', err.get('detail', 'rejected'))}"))
    if not out:
        out.append(ValidationEntry(file=name,
                                   reason=f"wrapping schema evaluation rejected payload (exit {code})"))
    return out


def sanitize_front_matter(name: str, text: str) -> List[ValidationEntry]:
    """Parse-time sanitization (contract R-B3): front-matter keys outside the
    deny-by-default allowlist are rejected + recorded (hidden-instruction
    vectors)."""
    from ..content_wrapping import ALLOWED_FRONT_MATTER_KEYS

    m = _FRONT_MATTER_RE.match(text)
    if not m:
        return []
    out: List[ValidationEntry] = []
    try:
        parsed = yaml.safe_load(m.group(1))
    except yaml.YAMLError as exc:
        out.append(ValidationEntry(
            file=name,
            reason=f"invalid YAML front-matter: {exc}"))
        return out
    if parsed is None:
        return []
    if not isinstance(parsed, dict):
        out.append(ValidationEntry(
            file=name,
            reason="invalid YAML front-matter: top-level value must be a mapping"))
        return out
    for raw_key in parsed:
        key = str(raw_key)
        if key not in ALLOWED_FRONT_MATTER_KEYS:
            out.append(ValidationEntry(
                file=name,
                reason=f"front-matter key {key!r} not in allowlist {sorted(ALLOWED_FRONT_MATTER_KEYS)} "
                       f"(R-B3 hidden-instruction vector) — sanitized out"))
    return out


_TEXT_REPAIR_SUFFIXES = frozenset({".md", ".markdown", ".json", ".csv", ".typ", ".html", ".htm"})


def sanitize_source_text(name: str, text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Tier 1 lossless auto-sanitize/repair on a text source."""
    repairs: List[Dict[str, str]] = []
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
        repairs.append({"file": name, "rule": "strip_bom", "detail": "Stripped leading UTF-8 BOM"})
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        repairs.append({"file": name, "rule": "normalize_lf", "detail": "Converted CRLF/CR line endings to LF"})
    nfc = unicodedata.normalize("NFC", text)
    if nfc != text:
        text = nfc
        repairs.append({"file": name, "rule": "unicode_nfc", "detail": "Normalized Unicode to NFC"})
    if text and not text.endswith("\n"):
        text = text + "\n"
        repairs.append({"file": name, "rule": "trailing_newline", "detail": "Added trailing newline"})
    return text, repairs


def apply_tier1_repairs(sources: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """Run Tier 1 lossless auto-sanitize on all text sources in ``sources``."""
    updated: List[Dict[str, Any]] = []
    all_repairs: List[Dict[str, str]] = []
    for source in sources:
        s = dict(source)
        path_val = s.get("path")
        if path_val is not None:
            p = Path(path_val)
            name = str(s.get("name") or p.name)
            suffix = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
            if suffix in _TEXT_REPAIR_SUFFIXES and p.is_file() and not p.is_symlink():
                raw_bytes = p.read_bytes()
                try:
                    raw_text = raw_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    updated.append(s)
                    continue
                repaired, repairs = sanitize_source_text(name, raw_text)
                if repairs:
                    orig = Path(f"{p}.orig")
                    if not orig.exists():
                        orig.write_bytes(raw_bytes)
                    p.write_text(repaired, encoding="utf-8")
                    all_repairs.extend(repairs)
            updated.append(s)
            continue

        name = str(s.get("name") or "upload")
        suffix = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
        if suffix not in _TEXT_REPAIR_SUFFIXES:
            updated.append(s)
            continue

        if s.get("content") is not None:
            raw_text = str(s["content"])
            repaired, repairs = sanitize_source_text(name, raw_text)
            if repairs:
                s["content"] = repaired
                all_repairs.extend(repairs)
        elif s.get("data") is not None:
            try:
                raw_text = bytes(s["data"]).decode("utf-8")
            except UnicodeDecodeError:
                updated.append(s)
                continue
            repaired, repairs = sanitize_source_text(name, raw_text)
            if repairs:
                s["data"] = repaired.encode("utf-8")
                all_repairs.extend(repairs)
        elif s.get("data_b64") is not None:
            try:
                raw_bytes = base64.b64decode(s["data_b64"], validate=True)
                raw_text = raw_bytes.decode("utf-8")
            except Exception:  # noqa: BLE001
                updated.append(s)
                continue
            repaired, repairs = sanitize_source_text(name, raw_text)
            if repairs:
                s["data_b64"] = base64.b64encode(repaired.encode("utf-8")).decode("ascii")
                all_repairs.extend(repairs)
        updated.append(s)
    return updated, all_repairs


def run_import(sources: Sequence[Dict[str, Any]], *,
               schemes: Sequence[str] = ALLOWED_SCHEMES) -> ImportReport:
    """The full per-source pipeline (steps 1-9).  Pure: no state writes, no
    fetch, deterministic for identical inputs (INV-008/INV-019 discipline)."""
    report = ImportReport()
    allowed = tuple(s for s in schemes if s in ALLOWED_SCHEMES)
    all_links: List[Dict[str, Any]] = []

    for source in sources:
        normalized, rejections = validate_source(source)
        report.rejections.extend(rejections)
        if normalized is None:
            report.files.append(SourceResult(
                file=str(source.get("name") or source.get("path") or "upload"),
                format=str(source.get("format", "?")), status="rejected"))
            continue

        result = SourceResult(file=normalized.name, format=normalized.fmt, status="clean")
        source_id = f"src_{normalized.name}"
        report.count_check("validation")  # file validation executed for this source

        # step 2a — wrapping syntax/schema evaluation (content-wrapping contract)
        if normalized.fmt == "json":
            report.count_check("schema")
            for entry in evaluate_wrapping(normalized.name, normalized.text):
                report.errors.append(entry)
                result.status = "degraded"

        # step 2b — parse-time sanitization (front-matter deny-by-default, R-B3)
        report.count_check("sanitization")
        for entry in sanitize_front_matter(normalized.name, normalized.text):
            report.rejections.append(entry)
            result.status = "degraded"

        # step 2c — AST guard on executable fenced blocks (syntax + security)
        fences = extract_fences(normalized.text)
        for f in fences:
            if f["lang"] in GUARDED_FENCE_LANGS:
                report.count_check("syntax")
                report.count_check("security")
                try:
                    validate_stem_ast(f["body"])
                    result.fences_guarded += 1
                except StemSecurityViolation as exc:
                    report.errors.append(ValidationEntry(
                        file=normalized.name, block=f"```{f['lang']} #{f['ordinal']}",
                        reason=f"ast_guard: {exc}"))
                    result.status = "degraded"
        result.figures_found = len(fences)

        # step 3 — link extraction (PR #17; scheme allowlist; NO FETCH)
        spans = _spans_for(normalized.text, normalized.fmt)
        manifest = DocumentManifest.model_validate({
            "blocks": [{"type": "paragraph", "id": "p0000", "spans": [s.model_dump(mode="json") for s in spans]}],
        })
        extracted = extract_links_from_manifest(manifest, source_id)
        for rec in extracted.records:  # INV-006 recorded removals (bad schemes)
            report.rejections.append(ValidationEntry(
                file=normalized.name, reason=f"link rejected: {rec.detail}"))
            result.status = "degraded"
        link_index = 0
        for cand in extracted.candidates:
            if cand.scheme not in allowed:
                report.rejections.append(ValidationEntry(
                    file=normalized.name,
                    reason=f"link scheme {cand.scheme!r} not in configured schemes {tuple(allowed)}; rejected + recorded"))
                result.status = "degraded"
                continue
            link_index += 1
            all_links.append({
                "href": cand.url,
                "anchor_text": cand.provenance.anchor_text,
                "rel": "",
                "position": "inline",
                "source_id": cand.provenance.source_id,
                "source": f"{cand.provenance.source_id}:anchor:{cand.provenance.span_index}",
            })
        result.links_found = link_index
        report.count_check("sanitization", len(extracted.candidates))  # scheme-allowlist sanitization

        # steps 5+6 — collision + duplicate detection (PR #16)
        figures = _figures_for(fences, normalized.name)
        if figures:
            _mapping, istate = analyze_import(figures, source_id)
            for rec in istate.records:
                row = {"original": rec.source_name, "canonical": rec.canonical_id,
                       "kind": rec.kind, "status": rec.status, "detail": rec.detail,
                       "file": normalized.name}
                if rec.kind == "rename":
                    report.collision_report.append(row)
                elif rec.kind == "duplicate":
                    report.duplicate_report.append(row)
                else:  # removal-class divergences are rejections (recorded, never silent)
                    report.rejections.append(ValidationEntry(
                        file=normalized.name, reason=f"import_integrity: {rec.detail}"))
                    result.status = "degraded"

        report.files.append(result)
        report.files_processed += 1

    # step 7 — sandbox policy check (recorded; execution fails closed elsewhere)
    report.sandbox_policy = check_sandbox_policy()
    report.count_check("security")
    if not report.sandbox_policy["configured"] and os.environ.get("UAPE_REQUIRE_STRICT_TOOLS") == "1":
        report.warnings.append(ValidationEntry(
            file="", reason=f"sandbox policy: {report.sandbox_policy['detail']}"))

    report.extracted_links = all_links
    report.links_extracted = len(all_links)
    report.figures_detected = sum(f.figures_found for f in report.files)
    report.status = "degraded" if (report.errors or report.rejections) else "clean"
    return report
