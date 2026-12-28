"""Phase 4 probe-gated tests for master.typ ADE consumption & CE mapping."""

import hashlib
import importlib
import importlib.util
import json
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EPOCH_ZERO = datetime.fromtimestamp(0, timezone.utc)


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
schema = _load_module("uape_layout.schema", "src/uape_layout/schema.py")


def test_phase4_master_typ_has_ade_guards():
    src = (ROOT / "master.typ").read_text(encoding="utf-8")
    assert "#let has-ade =" in src
    assert "#let ade-tokens =" in src
    assert "ade-contour-ok" in src
    assert "gradient.linear(" in src
    assert 'block.type == "mcq"' in src
    assert 'block.type == "promotion"' in src


def _sample_ade_manifest(preset: str):
    blocks = [
        schema.TitleNode(id="tit_1", spans=[schema.TextSpan(text="Physics Unit 1")], content_type="chapter"),
        schema.HeadingNode(id="hdg_1", level=1, spans=[schema.TextSpan(text="Ohm's Law")]),
        schema.SourceAttributionNode(id="src_1", spans=[schema.TextSpan(text="NCERT Class X")]),
        schema.CalloutNode(id="cal_1", kind="warning", title="Warning", spans=[schema.TextSpan(text="Check units.")]),
        schema.CodeBlockNode(id="cod_1", code="v = 12\ni = 2\nprint(v / i)", language="python"),
        schema.MathBlockNode(id="mth_1", latex=r"R = \frac{V}{I}"),
        schema.McqNode(
            id="mcq_1",
            kind="single",
            question_number="Q1",
            stem=[schema.TextSpan(text="Resistance for 12 V, 2 A:")],
            options=[
                schema.McqOption(label="A", content=[schema.TextSpan(text="3 ohm")]),
                schema.McqOption(label="B", content=[schema.TextSpan(text="6 ohm")]),
                schema.McqOption(label="C", content=[schema.TextSpan(text="12 ohm")]),
                schema.McqOption(label="D", content=[schema.TextSpan(text="24 ohm")]),
            ],
            answers=["B"],
            explanation=[[schema.TextSpan(text="R = 12 / 2 = 6 ohm.")]],
        ),
        schema.PromotionNode(
            id="prm_1",
            heading="Community",
            links=[[schema.TextSpan(text="Telegram", link="https://t.me/uape")]],
        ),
    ]
    return schema.DocumentManifest(doc_title="Physics Unit 1", page_preset=preset, blocks=blocks)


def test_phase4_default_path_byte_identity_a4_and_mobile():
    typst = pytest.importorskip("typst")
    fonts_dir = ROOT / "fonts"
    for preset in ("a4", "mobile"):
        manifest = schema.DocumentManifest(
            doc_title="Baseline",
            page_preset=preset,
            blocks=[
                schema.HeadingNode(id="h1", level=1, spans=[schema.TextSpan(text="Intro")]),
                schema.ParagraphNode(id="p1", spans=[schema.TextSpan(text="Default prose.")]),
            ],
        )
        ir_json = manifest.model_dump_json()
        pdf1 = typst.compile(
            str(ROOT / "master.typ"),
            root=str(ROOT),
            font_paths=[str(fonts_dir)],
            ignore_system_fonts=True,
            timestamp=EPOCH_ZERO,
            sys_inputs={"ir_json": ir_json},
        )
        pdf2 = typst.compile(
            str(ROOT / "master.typ"),
            root=str(ROOT),
            font_paths=[str(fonts_dir)],
            ignore_system_fonts=True,
            timestamp=EPOCH_ZERO,
            sys_inputs={"ir_json": ir_json, "layout_state": ""},
        )
        assert hashlib.sha256(pdf1).hexdigest() == hashlib.sha256(pdf2).hexdigest()


def test_phase4_ade_opt_in_renders_all_new_nodes_and_adaptive_mcq():
    typst = pytest.importorskip("typst")
    fonts_dir = ROOT / "fonts"

    heights = {}
    for preset, media in (("a4", "print"), ("mobile", "digital")):
        manifest = _sample_ade_manifest(preset)
        plan = tokens_mod.build_design_plan(
            manifest.blocks,
            content_type="chapter",
            page_preset=preset,
            media_target=media,
        )
        ls = tokens_mod.design_plan_to_layout_state(plan)
        sys_inputs = {
            "ir_json": manifest.model_dump_json(),
            "layout_state": json.dumps(ls, sort_keys=True, separators=(",", ":")),
            "color_tokens": json.dumps(
                tokens_mod.DEFAULT_DARK_VIBRANT_PALETTE if media == "digital" else tokens_mod.DEFAULT_LIGHT_PALETTE,
                sort_keys=True,
            ),
        }
        pdf_bytes = typst.compile(
            str(ROOT / "master.typ"),
            root=str(ROOT),
            font_paths=[str(fonts_dir)],
            ignore_system_fonts=True,
            pdf_standards=["a-2u"],
            sys_inputs=sys_inputs,
        )
        assert len(pdf_bytes) > 1000
        probes = json.loads(
            typst.query(
                str(ROOT / "master.typ"),
                "<probe>",
                root=str(ROOT),
                font_paths=[str(fonts_dir)],
                ignore_system_fonts=True,
                sys_inputs=sys_inputs,
                field="value",
                format="json",
            )
        )
        by_id = {p["id"]: p for p in probes}
        assert {"tit_1", "hdg_1", "src_1", "cal_1", "cod_1", "mth_1", "mcq_1", "prm_1"}.issubset(by_id.keys())
        heights[preset] = by_id["mcq_1"]["height_pt"]

    # Adaptive 2-up/4-up MCQ on A4 is shorter than 1-up MCQ on mobile
    assert heights["a4"] < heights["mobile"]
