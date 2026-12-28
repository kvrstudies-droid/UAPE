"""Phase 5 dual-channel verification (`typst.query` + `pymupdf`) & veraPDF gradient probe."""

import importlib
import importlib.util
import json
import shutil
import subprocess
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
de = _load_module("uape_layout.design_engine", "src/uape_layout/design_engine.py")
geo = _load_module("uape_layout.design_engine_geometry", "src/uape_layout/design_engine_geometry.py")
tokens_mod = _load_module("uape_layout.design_engine_tokens", "src/uape_layout/design_engine_tokens.py")
schema = _load_module("uape_layout.schema", "src/uape_layout/schema.py")


def test_dual_channel_positive_and_negative_controls():
    g = geo.resolve_page_geometry("a4")
    probes = [{"id": "b1", "page": 1, "x": 79.37, "width_pt": 400.0}]
    de.audit_ade_dual_channel(["b1"], probes, [(595.28, 841.89)], g)

    # Negative 1: missing probe
    with pytest.raises(de.AdeError) as exc1:
        de.audit_ade_dual_channel(["b1", "b2"], probes, [(595.28, 841.89)], g)
    assert exc1.value.code == de.AdeFailure.CLS

    # Negative 2: PyMuPDF page rect disagrees with PageGeometry (e.g. mobile vs a4)
    with pytest.raises(de.AdeError) as exc2:
        de.audit_ade_dual_channel(["b1"], probes, [(306.14, 544.25)], g)
    assert exc2.value.code == de.AdeFailure.CLS

    # Negative 3: probe overflows usable width
    bad_probes = [{"id": "b1", "page": 1, "x": 79.37, "width_pt": 500.0}]
    with pytest.raises(de.AdeError) as exc3:
        de.audit_ade_dual_channel(["b1"], bad_probes, [(595.28, 841.89)], g)
    assert exc3.value.code == de.AdeFailure.CLS


def test_phase5_live_dual_channel_and_verapdf_probe(tmp_path: Path):
    typst = pytest.importorskip("typst")
    fitz = pytest.importorskip("fitz")
    fonts_dir = ROOT / "fonts"

    blocks = [
        schema.TitleNode(id="tit_1", spans=[schema.TextSpan(text="Phase 5 Audit")], content_type="chapter"),
        schema.HeadingNode(id="hdg_1", level=1, spans=[schema.TextSpan(text="Verification")]),
        schema.ParagraphNode(id="par_1", spans=[schema.TextSpan(text="Dual-channel prose.")]),
        schema.PromotionNode(
            id="prm_1",
            heading="Community",
            links=[[schema.TextSpan(text="Telegram", link="https://t.me/uape")]],
        ),
    ]

    for preset, media in (("a4", "print"), ("mobile", "digital")):
        manifest = schema.DocumentManifest(doc_title="Phase 5 Audit", page_preset=preset, blocks=blocks)
        plan = tokens_mod.build_design_plan(manifest.blocks, content_type="chapter", page_preset=preset, media_target=media)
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
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_rects = [(float(p.rect.width), float(p.rect.height)) for p in doc]
        de.audit_ade_dual_channel(["tit_1", "hdg_1", "par_1", "prm_1"], probes, page_rects, plan["geometry"])

        verapdf_bin = shutil.which("verapdf")
        if verapdf_bin:
            pdf_path = tmp_path / f"ade_{preset}_{media}.pdf"
            pdf_path.write_bytes(pdf_bytes)
            proc = subprocess.run(
                [verapdf_bin, "--flavour", "2u", str(pdf_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"veraPDF 2u failed for {preset}/{media}: {proc.stdout}\n{proc.stderr}"
