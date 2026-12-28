"""Phase 3 Increment 6 controls: digital gradients, WCAG 4.5:1, INV-024, determinism, schema 20/20."""

import copy
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _ensure_uape_pkg():
    if "uape_layout" not in sys.modules:
        pkg = types.ModuleType("uape_layout")
        pkg.__path__ = [str(ROOT / "src/uape_layout")]
        sys.modules["uape_layout"] = pkg


def _load_module(name: str, rel_path: str):
    if name in sys.modules:
        return sys.modules[name]
    try:
        return importlib.import_module(name)
    except Exception:
        _ensure_uape_pkg()
        spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod


_load_module("uape_layout.color_engine", "src/uape_layout/color_engine.py")
_load_module("uape_layout.design_engine", "src/uape_layout/design_engine.py")
_load_module("uape_layout.design_engine_geometry", "src/uape_layout/design_engine_geometry.py")
tokens_mod = _load_module("uape_layout.design_engine_tokens", "src/uape_layout/design_engine_tokens.py")
de = sys.modules["uape_layout.design_engine"]
schema = _load_module("uape_layout.schema", "src/uape_layout/schema.py")


def test_digital_gradient_and_dark_vibrant_wcag_positive_and_negative():
    promo = schema.PromotionNode(
        id="prm_1",
        heading="Join Us",
        links=[[schema.TextSpan(text="Telegram", link="https://t.me/example")]],
    )
    tok_digital = tokens_mod.resolve_block_tokens(
        promo, page_preset="mobile", media_target="digital"
    )
    assert tok_digital.surface_mode == "dark_vibrant"
    assert tok_digital.gradient == {
        "start_colour_role": "grad_start",
        "end_colour_role": "grad_end",
        "angle_deg": 135,
    }
    assert tok_digital.corner_radius_pt == 6.0

    tok_print = tokens_mod.resolve_block_tokens(
        promo, page_preset="a4", media_target="print"
    )
    assert tok_print.surface_mode == "light"
    assert tok_print.gradient is None

    # Negative: failing WCAG 4.5:1 contrast on digital dark_vibrant/gradient
    bad_palette = dict(tokens_mod.DEFAULT_DARK_VIBRANT_PALETTE)
    bad_palette["ink"] = "#334155"  # low contrast on #0F172A / #1E293B
    with pytest.raises(de.AdeError) as exc_wcag:
        tokens_mod.resolve_block_tokens(
            promo, page_preset="mobile", media_target="digital", palette=bad_palette
        )
    assert exc_wcag.value.code == de.AdeFailure.CLS

    # Negative: digital-only tokens rejected under print
    with pytest.raises(de.AdeError) as exc_print:
        tokens_mod.validate_digital_contrast(tok_digital, media_target="print")
    assert exc_print.value.code == de.AdeFailure.CLS


def test_promotion_node_link_extraction_inv024():
    _load_module("uape_layout.import_integrity", "src/uape_layout/import_integrity.py")
    link_mod = _load_module("uape_layout.link_extraction", "src/uape_layout/link_extraction.py")

    promo = schema.PromotionNode(
        id="prm_1",
        heading="Community",
        links=[[schema.TextSpan(text="Telegram", link="https://t.me/uape_channel")]],
    )
    manifest_pos = schema.DocumentManifest(blocks=[promo])
    extracted = link_mod.extract_links_from_manifest(manifest_pos, source_id="doc_1")
    assert len(extracted.candidates) == 1
    assert extracted.candidates[0].url == "https://t.me/uape_channel"
    assert extracted.candidates[0].status == "candidate"  # INV-024 / INV-007

    manifest_neg = schema.DocumentManifest(
        blocks=[schema.ParagraphNode(id="p1", spans=[schema.TextSpan(text="No links here.")])]
    )
    extracted_neg = link_mod.extract_links_from_manifest(manifest_neg, source_id="doc_2")
    assert extracted_neg.candidates == []


def test_plan_reproducible_bytes_and_layout_state_determinism():
    blocks = [
        schema.HeadingNode(id="hdg_1", level=1, spans=[schema.TextSpan(text="Unit 1")]),
        schema.ParagraphNode(id="par_1", spans=[schema.TextSpan(text="Body text")]),
        schema.PromotionNode(
            id="prm_1",
            heading="Follow Us",
            links=[[schema.TextSpan(text="YouTube", link="https://youtube.com/@uape")]],
        ),
    ]
    p1 = tokens_mod.build_design_plan(blocks, page_preset="mobile")
    p2 = tokens_mod.build_design_plan(blocks, page_preset="mobile")
    assert tokens_mod.plan_reproducible_bytes(p1) == tokens_mod.plan_reproducible_bytes(p2)
    assert p1["media_target"] == "digital"

    ls = tokens_mod.design_plan_to_layout_state(p1)
    assert set(ls["overrides"].keys()) == {"hdg_1", "par_1", "prm_1"}
    assert ls["ade_plan"]["ir_sha256"] == p1["ir_sha256"]


def test_schema_parity_and_20_case_matrix():
    schema_doc = json.loads(
        (ROOT / "contracts/design-engine-1.0.0.schema.json").read_text(encoding="utf-8")
    )
    token_props = set(schema_doc["$defs"]["DesignTokens"]["properties"].keys())
    sample_tok = tokens_mod.resolve_role_tokens("body").to_dict()
    assert set(sample_tok.keys()) == token_props

    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft202012Validator(schema_doc)
    jsonschema.Draft202012Validator.check_schema(schema_doc)

    blocks = [
        schema.HeadingNode(id="hdg_1", level=1, spans=[schema.TextSpan(text="Unit 1")]),
        schema.PromotionNode(
            id="prm_1",
            heading="Community",
            links=[[schema.TextSpan(text="Telegram", link="https://t.me/uape")]],
        ),
    ]
    digital_plan = tokens_mod.build_design_plan(blocks, page_preset="mobile", media_target="digital")
    print_plan = tokens_mod.build_design_plan(blocks, page_preset="a4", media_target="print")

    # 7 positive instances
    positives = [
        digital_plan,
        print_plan,
        tokens_mod.build_design_plan(blocks, page_preset="a5", media_target="print"),
        tokens_mod.build_design_plan(blocks, page_preset="letter", media_target="print"),
        tokens_mod.build_design_plan(blocks, page_preset="legal", media_target="print"),
        tokens_mod.build_design_plan(blocks, page_preset="a4", content_type="chapter", media_target="print"),
        tokens_mod.build_design_plan(blocks, page_preset="mobile", lang="te", media_target="digital"),
    ]
    for pos in positives:
        validator.validate(pos)

    # 13 negative instances (incl. print+gradient, print+dark_vibrant, bad enums, bad sha)
    negatives = []
    for mut in (
        {"media_target": "web"},
        {"ade_version": "2.0.0"},
        {"ir_sha256": "bad"},
        {"content_type": "book"},
        {"lang": "x"},
    ):
        d = copy.deepcopy(digital_plan)
        d.update(mut)
        negatives.append(d)

    for tok_mut in (
        {"role": "sidebar"},
        {"corner_radius_pt": -1.0},
        {"surface_mode": "neon"},
        {"gradient": {"start_colour_role": "grad_start", "end_colour_role": "grad_end", "angle_deg": 400}},
        {"gradient": {"start_colour_role": "grad_start", "angle_deg": 90}},
    ):
        d = copy.deepcopy(digital_plan)
        d["block_tokens"]["prm_1"].update(tok_mut)
        negatives.append(d)

    # F7 coupling negatives (print + gradient, print + dark_vibrant, both)
    d_pg = copy.deepcopy(print_plan)
    d_pg["block_tokens"]["prm_1"]["gradient"] = {"start_colour_role": "paper", "end_colour_role": "paper", "angle_deg": 90}
    negatives.append(d_pg)

    d_pd = copy.deepcopy(print_plan)
    d_pd["block_tokens"]["prm_1"]["surface_mode"] = "dark_vibrant"
    negatives.append(d_pd)

    d_both = copy.deepcopy(print_plan)
    d_both["block_tokens"]["prm_1"]["surface_mode"] = "dark_vibrant"
    d_both["block_tokens"]["prm_1"]["gradient"] = {"start_colour_role": "grad_start", "end_colour_role": "grad_end", "angle_deg": 135}
    negatives.append(d_both)

    assert len(positives) == 7 and len(negatives) == 13
    for neg in negatives:
        with pytest.raises(jsonschema.ValidationError):
            validator.validate(neg)
