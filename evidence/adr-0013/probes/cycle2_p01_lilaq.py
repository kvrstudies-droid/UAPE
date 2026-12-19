"""Compile the local, pinned Lilaq fixture twice using Typst 0.15.2."""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile

import typst

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(__file__).with_suffix(".typ")
PACKAGE_PATH = Path("/tmp/uape-cycle2-typst-packages/packages")


def main() -> None:
    if typst.__version__ != "0.15.2":
        raise SystemExit(f"wrong Typst pin: {typst.__version__}")
    source = SOURCE.read_bytes()
    with tempfile.TemporaryDirectory(prefix="lilaq-pin-") as temporary:
        results = []
        for _ in range(2):
            pdf = typst.compile(
                source,
                format="pdf",
                root=temporary,
                font_paths=[str(ROOT / "fonts")],
                ignore_system_fonts=True,
                package_path=str(PACKAGE_PATH),
                package_cache_path=str(PACKAGE_PATH),
            )
            results.append(hashlib.sha256(pdf).hexdigest())
    print(f"typst={typst.__version__}")
    print(f"lilaq=0.6.0 registry_commit=fad4d9917ceb94e5633fd6e0816c8159b760d31b")
    print(f"pdf_sha256={results}")
    print(f"byte_identical={results[0] == results[1]}")
    if results[0] != results[1]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
