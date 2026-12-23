"""A wrappable figure with no text after it must survive a page boundary."""

import pymupdf

from batch_orchestrator import build_archival_book, vendor_typst_packages
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import DocumentManifest

MARKDOWN = """# Flow

{filler}

```python-stem
import matplotlib.pyplot as plt
plt.figure(figsize=(3, 2))
plt.plot([0, 1], [0, 1])
```

## Next section

Closing text.
"""


def test_stem_plot_near_a_page_boundary_is_not_dropped(tmp_path):
    packages = tmp_path / "packages"
    vendor_typst_packages(packages)
    (tmp_path / "root").mkdir()
    out = tmp_path / "book.pdf"
    # 38 one-line paragraphs leave too little room for the plot on page one.
    markdown = MARKDOWN.replace("{filler}", "\n\n".join(f"Filler line {i}." for i in range(38)))
    build_archival_book(
        manifest=DocumentManifest(doc_title="Flow", blocks=parse_markdown_to_ir(markdown)),
        typst_root_dir=tmp_path / "root",
        cache_dir=tmp_path / "cache",
        output_pdf_path=out,
        package_path=packages,
    )
    with pymupdf.open(out) as doc:
        text = "".join(page.get_text() for page in doc)
        assert "Figure unavailable" not in text
        assert "Closing text." in text
        assert sum(len(page.get_drawings()) for page in doc) > 10  # the plot itself
