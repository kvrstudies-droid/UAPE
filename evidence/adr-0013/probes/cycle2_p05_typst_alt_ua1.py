"""P-05 narrow Typst 0.15.2 alt / PDF-UA-1 control probe.

Uses a temporary directory and a tiny hand-authored SVG; no project output or
production renderer is touched. This does not validate PDF/UA conformance or
assistive-technology behavior beyond Typst's compile-time controls.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile

import typst

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10" fill="red"/></svg>'
CASES = {
    "figure_alt": '#set document(title: "ADR-0013 probe")\n#figure(alt: "A blue circle", circle(fill: blue, radius: 1cm), caption: [circle])',
    "figure_no_alt": '#set document(title: "ADR-0013 probe")\n#figure(circle(fill: blue, radius: 1cm), caption: [circle])',
    "image_alt": '#set document(title: "ADR-0013 probe")\n#image("tiny.svg", alt: "A red square")',
    "image_no_alt": '#set document(title: "ADR-0013 probe")\n#image("tiny.svg")',
}


def main() -> None:
    if typst.__version__ != "0.15.2":
        raise SystemExit(f"wrong Typst pin: {typst.__version__}")
    print(f"typst={typst.__version__}")
    with tempfile.TemporaryDirectory(prefix="uape-p05-") as directory:
        Path(directory, "tiny.svg").write_text(SVG, encoding="utf-8")
        for name, source in CASES.items():
            try:
                outputs = [
                    typst.compile(
                        source.encode("utf-8"),
                        format="pdf",
                        root=directory,
                        pdf_standards=["ua-1"],
                        ignore_system_fonts=True,
                        font_paths=[],
                    )
                    for _ in range(2)
                ]
            except Exception as error:
                if name not in {"figure_no_alt", "image_no_alt"}:
                    raise
                print(f"{name}=EXPECTED_FAIL {type(error).__name__}: {str(error).splitlines()[0]}")
                continue
            if name in {"figure_no_alt", "image_no_alt"}:
                raise SystemExit(f"negative control unexpectedly compiled: {name}")
            alt = b"A blue circle" if name == "figure_alt" else b"A red square"
            identical = outputs[0] == outputs[1]
            alt_bytes_present = alt in outputs[0]
            digest = hashlib.sha256(outputs[0]).hexdigest()
            print(
                f"{name}=PASS repeat_identical={identical} "
                f"alt_bytes_present={alt_bytes_present} sha256={digest}"
            )
            if not identical or not alt_bytes_present:
                raise SystemExit(f"positive control failed: {name}")


if __name__ == "__main__":
    main()
