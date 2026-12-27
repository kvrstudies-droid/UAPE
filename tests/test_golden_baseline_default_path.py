"""R2: golden-baseline byte-identity drift test (default parse path).

Pins the default-path parse output against bytes captured from the
pre-``b4cedc9`` parser (the pre-ADE merge base of PR #77). Any drift in the
*shared* parse path fails closed here — ``test_default_path_byte_identity``
cannot detect that class of regression because both of its operands move
together. See ``docs/verification/golden-baseline/README.md``.
"""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "docs" / "verification" / "golden-baseline"

pytest.importorskip("yaml")
pytest.importorskip("markdown_it")


def _load_capture_module():
    """Load the corpus from the capture script (single source of truth)."""
    spec = importlib.util.spec_from_file_location(
        "capture_default_path_baseline", BASELINE / "capture_default_path_baseline.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


capture = _load_capture_module()

# default_lang overrides per fixture (kept in sync with the capture script run)
_LANGS = {"f03_telugu_doc": "te"}


def _serialize(blocks) -> bytes:
    """Canonical serialization — must match the capture script byte-for-byte."""
    payload = json.dumps(
        [b.model_dump() for b in blocks],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ) + "\n"
    return payload.encode("utf-8")


def test_manifest_covers_full_corpus():
    manifest = (BASELINE / "MANIFEST.sha256").read_text(encoding="utf-8")
    for name in sorted(capture.CORPUS):
        assert f"{name}.ir.json" in manifest, f"{name} missing from MANIFEST.sha256"


@pytest.mark.parametrize("name", sorted(capture.CORPUS))
def test_default_path_matches_pinned_golden_bytes(name):
    """R2: current default-path bytes == pinned pre-b4cedc9 bytes (fail closed)."""
    from uape_layout.parsers.markdown_parser import parse_markdown_to_ir

    golden = (BASELINE / "default-path" / f"{name}.ir.json").read_bytes()
    ir = parse_markdown_to_ir(
        capture.CORPUS[name], default_lang=_LANGS.get(name, "en")
    )
    current = _serialize(ir)
    assert current == golden, (
        f"R2 drift in {name}: current default-path bytes differ from the pinned "
        "pre-b4cedc9 golden baseline (docs/verification/golden-baseline)."
    )
    # belt-and-suspenders: recompute the manifest entry from the pinned bytes
    pinned = dict(
        line.split(maxsplit=1)[::-1] for line in
        (BASELINE / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
    )
    entry = pinned[f"default-path/{name}.ir.json"].strip()
    assert hashlib.sha256(golden).hexdigest() == entry


def test_default_path_emits_no_ade_only_node_types():
    """Guard: golden corpus stays within the pre-ADE node-type universe."""
    from uape_layout.parsers.markdown_parser import parse_markdown_to_ir

    allowed = {"heading", "paragraph", "list", "table", "image", "stem_plot", "diagnostic"}
    for name, text in capture.CORPUS.items():
        ir = parse_markdown_to_ir(text, default_lang=_LANGS.get(name, "en"))
        assert all(b.type in allowed for b in ir), f"{name}: ADE-only node leaked"
