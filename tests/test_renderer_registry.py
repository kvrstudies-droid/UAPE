"""Phase 2 contract: the renderer registry is machine-readable and queryable.

Renderer availability is never hard-coded: these tests pin the registry's
schema, the three-status model, and deterministic selection.
"""

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

from uape_layout.renderer_registry import (  # noqa: E402
    RendererRegistry,
    load_registry,
    select_renderer,
)


def test_registry_json_exists_and_loads() -> None:
    registry = load_registry()
    assert isinstance(registry, RendererRegistry)
    assert registry.schema_version == "1.0.0"
    assert registry.ir_version == "1.0.0"
    assert len(registry.entries) >= 30


def test_registry_json_is_the_generated_artifact() -> None:
    data = json.loads((REPO_ROOT / "renderer-registry.json").read_text(encoding="utf-8"))
    registry = RendererRegistry.model_validate(data)
    assert registry.entries == load_registry().entries


def test_default_artifact_ships_only_promoted_core() -> None:
    registry = load_registry()
    shipped = registry.shippable()
    ids = sorted(entry.renderer_id for entry in shipped)
    assert ids == ["fletcher-diagram", "python-stem", "vega-lite-bar"]
    for entry in shipped:
        assert entry.channel == "core"
        assert entry.promotion_status == "promoted"


def test_three_status_model_is_enforced() -> None:
    registry = load_registry()
    statuses = {entry.promotion_status for entry in registry.entries}
    assert {"promoted", "arena", "eligible", "blocked", "deferred"} <= statuses
    # No blocked renderer is selectable or shippable.
    for entry in registry.entries:
        if entry.channel == "blocked":
            assert entry.promotion_status in ("blocked", "deferred", "rejected")


def test_selection_prefers_core_then_stable_then_arena() -> None:
    assert select_renderer("fletcher").renderer_id == "fletcher-diagram"
    assert select_renderer("vega-lite").renderer_id == "vega-lite-bar"
    assert select_renderer("python-stem").renderer_id == "python-stem"
    assert select_renderer("lilaq").channel == "arena"


def test_blocked_fences_are_not_selectable() -> None:
    registry = load_registry()
    for fence in ("energy-dia", "bone", "typshade", "lcapy", "xenopict", "paperplot"):
        assert fence in registry.fence_index()
        assert fence not in registry.selectable_fences()
        with pytest.raises(KeyError):
            select_renderer(fence)


def test_every_entry_declares_the_full_contract() -> None:
    required = {
        "renderer_id",
        "domain",
        "channel",
        "ir_versions",
        "fence_types",
        "output_formats",
        "license",
        "execution_mode",
        "resource_limits",
        "supported_platforms",
        "fallback_policy",
        "test_fixtures",
        "owner",
        "promotion_status",
        "known_limitations",
    }
    for entry in load_registry().entries:
        dumped = entry.model_dump()
        assert required <= set(dumped), entry.renderer_id
        # IR contract: core/arena renderers ride IR "1.0.0"; computational
        # backends declare their own versioned IR (geometry.v1 / layout.v1 /
        # optimization.v1) introduced 2026-12-19.
        assert "1.0.0" in entry.ir_versions or all(v.endswith(".v1") for v in entry.ir_versions), entry.renderer_id
        assert entry.fence_types


def test_typst_entries_carry_vendor_records() -> None:
    for entry in load_registry().entries:
        if entry.execution_mode == "typst-native" and entry.promotion_status in ("arena", "admitted", "promoted"):
            assert entry.typst_package is not None, entry.renderer_id
            assert entry.typst_package.vendor_path


def test_admitted_entries_have_no_unverified_transitive_license_claims() -> None:
    for entry in load_registry().entries:
        if entry.promotion_status not in ("admitted", "promoted"):
            continue
        text = entry.transitive_license or ""
        assert "UNVERIFIED" not in text.upper(), f"{entry.renderer_id}: stale UNVERIFIED marker in transitive_license"
        assert "claim" not in text.lower(), f"{entry.renderer_id}: stale 'claim' marker in transitive_license"


def test_ortools_transitive_license_matches_b1_b2_pins() -> None:
    entry = load_registry().entry("ortools")
    text = entry.transitive_license or ""
    assert "EPL-2.0" in text
    assert "SCIP 10.0.0" in text
    assert "SoPlex 8.0.0" in text

