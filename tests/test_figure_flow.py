"""Figure placement: page boundaries and the height cap."""

import pymupdf

from batch_orchestrator import build_archival_book, vendor_typst_packages
from uape_layout.parsers import parse_markdown_to_ir
from uape_layout.schema import DocumentManifest, ImageNode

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


def test_height_cap_applies_to_generated_figures_only(tmp_path):
    """An imported page scan keeps its size; a tall generated diagram is capped."""
    packages = tmp_path / "packages"
    vendor_typst_packages(packages)
    root = tmp_path / "root"
    root.mkdir()
    pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 300), False).save(root / "scan.png")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="300" viewBox="0 0 200 300">'
           '<rect width="200" height="300" fill="#ff0000"/></svg>')
    out = tmp_path / "book.pdf"
    build_archival_book(
        manifest=DocumentManifest(doc_title="Sizes", blocks=[
            ImageNode(id="scan", lang="en", asset_rel_path="scan.png", alt_text="scan"),
            ImageNode(id="diagram", lang="en", asset_rel_path="data:image/svg+xml," + svg, alt_text="diagram"),
        ]),
        typst_root_dir=root,
        cache_dir=tmp_path / "cache",
        output_pdf_path=out,
        package_path=packages,
    )
    with pymupdf.open(out) as doc:
        scans = [info["bbox"] for page in doc for info in page.get_image_info()]
        diagrams = [d["rect"] for page in doc for d in page.get_drawings() if d.get("fill") == (1.0, 0.0, 0.0)]
    assert [round(b[3] - b[1]) for b in scans] == [540]  # 360pt wide at 2:3
    assert [round(r.height) for r in diagrams] == [250]
