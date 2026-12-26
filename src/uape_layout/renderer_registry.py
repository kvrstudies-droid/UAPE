"""Versioned, machine-readable renderer registry (Phase 2).

The registry is the single source of truth for renderer availability.  It is
queried by the parser, the renderer selector, CI, the release-manifest
generator, the documentation generator, and the diagnostic system — renderer
availability is **never hard-coded**.  Each entry declares its contract:
identity, domain, channel, IR versions, fence dialects, output formats,
dependency/extra, Typst vendor record, native requirements, licence +
attribution, execution mode, resource limits, platforms, fallback policy,
test fixtures, owner, promotion status, and known limitations.

Three-status model (ADR-0013-AMD-1 §3): ``eligibility != admission !=
shipment``.  ``promotion_status`` values:
  promoted   — ships in the default artifact (core channel only)
  admitted   — passed the Phase-7 admission scorecard; installable via extras
  arena      — implemented behind the arena channel; gated on scorecard
  eligible   — licence evidence open; not yet probed
  deferred   — trigger-gated (register disposition preserved)
  rejected   — register REJECT (never a probe target)
  blocked    — licence/policy blocks eligibility (GPL, MPL, unverifiable)

Load with :func:`load_registry`.  ``renderer-registry.json`` ships with the
wheel (``share/uape_layout/renderer-registry.json``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Iterable, List, Literal, Optional, Sequence, Set

from pydantic import BaseModel, Field

Channel = Literal["core", "stable-plugin", "arena", "blocked"]
PromotionStatus = Literal["promoted", "admitted", "arena", "eligible", "deferred", "rejected", "blocked"]
ExecutionMode = Literal["declarative", "typst-native", "in-process", "sandboxed-subprocess"]

REGISTRY_SCHEMA_VERSION = "1.0.0"


class TypstVendorRecord(BaseModel):
    model_config = {"extra": "forbid"}

    package: str
    version: str
    vendor_path: str
    tree_sha256: Optional[str] = None
    license_file: Optional[str] = None
    transitive: List[str] = Field(default_factory=list)


class RendererEntry(BaseModel):
    model_config = {"extra": "forbid"}

    renderer_id: str
    domain: str
    channel: Channel
    ir_versions: List[str]
    fence_types: List[str]
    output_formats: List[str]
    python_package: Optional[str] = None
    python_extra: Optional[str] = None
    typst_package: Optional[TypstVendorRecord] = None
    native_requirements: List[str] = Field(default_factory=list)
    license: str
    license_evidence: str = ""
    attribution_record: Optional[str] = None
    execution_mode: ExecutionMode
    resource_limits: Dict[str, object] = Field(default_factory=dict)
    supported_platforms: List[str] = Field(default_factory=lambda: ["linux-x86_64"])
    fallback_policy: str = "IR-1.0.0 fallback order (admitted peer -> semantic table/list -> DiagnosticCallout -> strict rejection)"
    test_fixtures: List[str] = Field(default_factory=list)
    owner: str = "field-deployment"
    promotion_status: PromotionStatus
    known_limitations: List[str] = Field(default_factory=list)
    # --- additive 2026-12-19 (computational-backend admission): licensing fields
    transitive_license: Optional[str] = None
    copyleft_components: List[str] = Field(default_factory=list)
    lgpl_resolution: Optional[str] = None
    gpl_check: Optional[str] = None
    gui_license_exception: Optional[str] = None
    license_audit: Optional[str] = None


class RendererRegistry(BaseModel):
    model_config = {"extra": "forbid"}

    schema_version: str = REGISTRY_SCHEMA_VERSION
    ir_version: str = "1.0.0"
    generated: str = ""
    entries: List[RendererEntry]

    def entry(self, renderer_id: str) -> RendererEntry:
        for item in self.entries:
            if item.renderer_id == renderer_id:
                return item
        raise KeyError(f"unknown renderer_id {renderer_id!r}")

    def by_fence(self, fence: str) -> List[RendererEntry]:
        return [item for item in self.entries if fence in item.fence_types]

    def fence_index(self) -> Dict[str, List[RendererEntry]]:
        index: Dict[str, List[RendererEntry]] = {}
        for item in self.entries:
            for fence in item.fence_types:
                index.setdefault(fence, []).append(item)
        return index

    def fences(self, *, channel: Optional[Sequence[str]] = None, promotion: Optional[Sequence[str]] = None) -> Set[str]:
        out: Set[str] = set()
        for item in self.entries:
            if channel is not None and item.channel not in channel:
                continue
            if promotion is not None and item.promotion_status not in promotion:
                continue
            out.update(item.fence_types)
        return out

    def shippable(self) -> List[RendererEntry]:
        """Renderers the default artifact may use (core channel + promoted)."""
        return [item for item in self.entries if item.channel == "core" and item.promotion_status == "promoted"]

    def selectable_fences(self) -> Set[str]:
        """Fences the figure parser accepts for rendering (all non-blocked)."""
        return self.fences(channel=["core", "stable-plugin", "arena"])

    def attribution_entries(self) -> List[RendererEntry]:
        return [item for item in self.entries if item.attribution_record]


def _candidate_paths() -> List[Path]:
    from uape_layout.resources import is_frozen, resolve_data_path

    paths: List[Path] = []
    override = os.environ.get("UAPE_RENDERER_REGISTRY")
    if override:
        paths.append(Path(override))
    if is_frozen():
        paths.append(resolve_data_path("renderer-registry.json"))
        return paths
    paths.append(Path(__file__).resolve().parents[2] / "renderer-registry.json")
    # Installed wheel layout: share/uape_layout/ (same discovery as master.typ).
    try:
        import importlib.metadata as _metadata

        for entry in _metadata.files("uape-layout-engine") or []:
            if entry.parts and entry.parts[-1] == "renderer-registry.json":
                paths.append(Path(str(entry.locate())))
                break
    except Exception:  # pragma: no cover - metadata edge cases
        pass
    paths.append(Path("/usr/share/uape_layout/renderer-registry.json"))
    return paths


def load_registry(path: Optional[Path] = None) -> RendererRegistry:
    candidates = [Path(path)] if path is not None else _candidate_paths()
    for candidate in candidates:
        if candidate.is_file():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            registry = RendererRegistry.model_validate(data)
            if registry.schema_version != REGISTRY_SCHEMA_VERSION:
                raise ValueError(
                    f"renderer registry schema {registry.schema_version!r} != supported {REGISTRY_SCHEMA_VERSION!r}"
                )
            return registry
    raise FileNotFoundError(f"renderer-registry.json not found; searched: {[str(p) for p in candidates]}")


_DEFAULT: Optional[RendererRegistry] = None


def default_registry() -> RendererRegistry:
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = load_registry()
    return _DEFAULT


def select_renderer(fence: str, registry: Optional[RendererRegistry] = None) -> RendererEntry:
    """Deterministic renderer selection for a fence (no blind cascade).

    Preference order among *selectable* entries: core -> stable-plugin -> arena;
    within a channel, the entry whose ``fence_types`` declares the fence first
    in registry order (stable, documented).  Blocked/rejected entries are
    never selected.
    """
    reg = registry or default_registry()
    candidates = [item for item in reg.by_fence(fence) if item.channel in ("core", "stable-plugin", "arena")]
    if not candidates:
        raise KeyError(fence)
    channel_rank = {"core": 0, "stable-plugin": 1, "arena": 2}
    candidates.sort(key=lambda item: (channel_rank[item.channel], reg.entries.index(item)))
    return candidates[0]
