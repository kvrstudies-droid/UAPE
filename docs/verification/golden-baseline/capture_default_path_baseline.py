#!/usr/bin/env python3
"""R2 golden-baseline capture: default-path parse bytes for a fixed corpus.

Usage:
  python capture_golden_baseline.py --repo <checkout-root> --out <dir> [--default-lang en]

For each fixture in CORPUS, runs parse_markdown_to_ir(...) with the DEFAULT
path (no ade_typed argument -> ade_typed=False), serializes the block list
canonically, and writes <dir>/<fixture>.ir.json.

Canonical serialization (byte-stable):
  json.dumps([b.model_dump() for b in blocks], ensure_ascii=False,
             separators=(",", ":"), sort_keys=True) + "\n"   (UTF-8)
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CORPUS = {
    "f01_kitchen_sink_ade": (
        # Verbatim F3 fixture from tests/test_design_engine_phase2.py
        "# Chapter 1\n\n"
        "Source: NCERT Class X\n\n"
        "**Note:** Keep units consistent.\n\n"
        "```python\nx = 1\n```\n\n"
        "$$\nE = mc^2\n$$\n\n"
        "[Q1.] What is $R$?\n\n"
        "- A) $3\\,\\Omega$\n- B) $6\\,\\Omega$\n\n"
        "Ans: B\n\n"
        "By Ohm's law.\n\n"
        "## Follow Us\n\n"
        "- [Telegram](https://t.me/example)\n"
    ),
    "f02_promotion_window": (
        # Verbatim F6 fixture from tests/test_design_engine_phase2.py
        "## Join Our Community\n\n"
        "- [Telegram](https://t.me/example)\n\n"
        "Trailing closing paragraph.\n"
    ),
    "f03_telugu_doc": (
        "# అధ్యాయం 1: విద్యుత్ ప్రవాహం\n\n"
        "ఈ అధ్యాయంలో విద్యుత్ ప్రవాహం గురించి తెలుసుకుందాం.\n\n"
        "## ముఖ్యమైన భావాలు\n\n"
        "- వోల్టేజ్\n- ప్రవాహం\n- నిరోధం\n\n"
        "**గమనిక:** ప్రమాణాలు సరైనవిగా ఉంచండి.\n\n"
        "| పరికరం | ప్రమాణం |\n| --- | --- |\n"
        "| అమ్మీటర్ | ఆంపియర్ |\n| వోల్ట్‌మీటర్ | వోల్ట్ |\n\n"
        "Ans: సరి.\n"
    ),
    "f04_table_image_math": (
        "## Data Table\n\n"
        "| Component | Symbol | Unit |\n| --- | --- | --- |\n"
        "| Resistor | R | ohm |\n| Capacitor | C | farad |\n\n"
        "Inline math $V = IR$ appears here.\n\n"
        "- nested item\n  - nested child\n\n"
        "1. first\n2. second\n\n"
        "Source: NCERT Physics Part I\n"
    ),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="UAPE checkout root")
    ap.add_argument("--out", required=True, help="output directory for .ir.json files")
    ap.add_argument("--default-lang", default=None, help="override default_lang (default: per-fixture)")
    args = ap.parse_args()

    src = Path(args.repo) / "src"
    sys.path.insert(0, str(src))
    from uape_layout.parsers.markdown_parser import parse_markdown_to_ir  # noqa: E402

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    langs = {"f03_telugu_doc": "te"}

    for name, text in CORPUS.items():
        lang = args.default_lang or langs.get(name, "en")
        ir = parse_markdown_to_ir(text, default_lang=lang)
        payload = json.dumps(
            [b.model_dump() for b in ir],
            ensure_ascii=False, separators=(",", ":"), sort_keys=True,
        ) + "\n"
        data = payload.encode("utf-8")
        (out / f"{name}.ir.json").write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        types = [b.type for b in ir]
        print(f"{name}\tlang={lang}\tblocks={len(ir)}\tsha256={digest}\ttypes={','.join(types)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
