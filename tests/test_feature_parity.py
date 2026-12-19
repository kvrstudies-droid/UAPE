"""R-LCC-15 controls — feature completeness / zero-budget parity (ADR-0008).

One test per contract clause (amendment A3, §15): assembly primitives,
native table controls, variable-data channel, sheetwise print fixture,
external Ghostscript PDF/X path, and the hard-limit register. All tests
are deterministic, offline, and free of paid/cloud dependencies; no test
depends on Ghostscript being installed locally (the live conversion runs
in CI as a dedicated gate step).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import typst

from uape_layout import font_assurance as fa
from uape_layout import layout_composition as lcc
from uape_layout import print_preflight
from uape_layout.layout_composition import FAILURE_CODES, LccError, LccFailure
from uape_layout.print_preflight import convert_pdfx, pdfx_command

FIXTURE_PACKAGES = Path(__file__).resolve().parent / "fixtures" / "typst_packages"
MATRIX_PATH = Path(__file__).resolve().parents[1] / "docs" / "zero-budget-feature-matrix.md"
ADR_PATH = Path(__file__).resolve().parents[1] / "docs" / "adr-0008-feature-completeness.md"


def _compile(src: str, root: Path, *, sys_inputs=None, package_path=None) -> bytes:
    kwargs = {}
    if sys_inputs is not None:
        kwargs["sys_inputs"] = sys_inputs
    if package_path is not None:
        kwargs["package_path"] = str(package_path)
    return typst.compile(
        src.encode("utf-8"),
        format="pdf",
        root=str(root),
        font_paths=[str(fa.FONTS_DIR)],
        ignore_system_fonts=True,
        timestamp=lcc.EPOCH_ZERO,
        **kwargs,
    )


def _pdf_text(pdf_bytes: bytes) -> list[str]:
    import pymupdf

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    return [page.get_text() for page in doc]


def _normalized(text: str) -> str:
    return text.replace("\u00a0", " ").replace("\u202f", " ")


# --------------------------------------------------------------------------
# R-LCC-15.1: assembly primitives on the pinned Typst
# --------------------------------------------------------------------------


def test_assembly_primitives_render_on_pin(tmp_path):
    """outline + ref + footnote + bibliography/cite compile offline on 0.15.2."""
    (tmp_path / "refs.bib").write_text(
        "@book{knuth,\n"
        "  author = {Donald E. Knuth},\n"
        "  title = {The TeXbook},\n"
        "  year = {1984},\n"
        "  publisher = {Addison-Wesley}\n"
        "}\n",
        encoding="utf-8",
    )
    src = (
        "#set page(width: 400pt, height: 280pt, margin: 18pt)\n"
        "#set heading(numbering: \"1.\")\n"
        "#outline(depth: 1)\n"
        "= Intro <sec:intro>\n"
        "Body with note#footnote[Fayload payload in footnote.] "
        "and cite @knuth.\n"
        "Cross-ref: #ref(<sec:intro>).\n"
        "#bibliography(\"refs.bib\")\n"
    )
    pdf = _compile(src, tmp_path)
    assert pdf.startswith(b"%PDF")
    text = _normalized("".join(_pdf_text(pdf)))
    # outline + heading emit the section title
    assert "Intro" in text
    # footnote body lands on the page
    assert "payload in footnote" in text
    # resolved cross-reference ("Section 1", nbsp-normalised)
    assert "Section 1" in text
    # bibliography entry from the cited work
    assert "The TeXbook" in text


# --------------------------------------------------------------------------
# R-LCC-15.2 / 15.3: native table controls
# --------------------------------------------------------------------------


def test_table_header_repeats_across_pages(tmp_path):
    """Native table.header repeats on page >= 2 on the pinned Typst."""
    rows = "\n".join(f"[row {i}], [val {i}]," for i in range(60))
    src = (
        "#set page(width: 300pt, height: 190pt, margin: 10pt)\n"
        "#set text(size: 6pt)\n"
        "#table(columns: 2,\n"
        "  table.header[*Header Alpha*][*Header Beta*],\n"
        f"  {rows}\n"
        ")\n"
    )
    pdf = _compile(src, tmp_path)
    pages = _pdf_text(pdf)
    assert len(pages) >= 2, "fixture must span multiple pages"
    assert "Header Alpha" in _normalized(pages[1])
    assert "Header Beta" in _normalized(pages[1])


def test_table_colspan_rowspan_render(tmp_path):
    """colspan/rowspan cells compile and all spanned text is present."""
    src = (
        "#set page(width: 300pt, height: 200pt, margin: 10pt)\n"
        "#table(columns: 3,\n"
        "  table.cell(colspan: 3)[Spanned All],\n"
        "  table.cell(rowspan: 2)[Side], [b], [c],\n"
        "  [e], [f],\n"
        ")\n"
    )
    pdf = _compile(src, tmp_path)
    text = _normalized("".join(_pdf_text(pdf)))
    for token in ("Spanned All", "Side", "b", "c", "e", "f"):
        assert token in text, f"missing spanned cell text: {token!r}"


# --------------------------------------------------------------------------
# R-LCC-15.4: variable-data channel
# --------------------------------------------------------------------------


def test_sys_inputs_output_is_deterministic(tmp_path):
    """Identical sys.inputs -> identical bytes; changed input -> new bytes."""
    src = "#set page(width: 220pt, height: 80pt)\nTitle: #sys.inputs.doc_title\n"
    a1 = _compile(src, tmp_path, sys_inputs={"doc_title": "Alpha"})
    a2 = _compile(src, tmp_path, sys_inputs={"doc_title": "Alpha"})
    b1 = _compile(src, tmp_path, sys_inputs={"doc_title": "Beta"})
    assert a1 == a2, "identical inputs must produce identical bytes"
    assert a1 != b1, "changed doc_title input must change the output"
    assert "Alpha" in _normalized("".join(_pdf_text(a1)))
    assert "Beta" in _normalized("".join(_pdf_text(b1)))


def test_record_iteration_renders_all_records(tmp_path):
    """sys.inputs JSON record loop renders every record (N+1th absent)."""
    records = json.dumps([{"name": f"REC-{i:02d}"} for i in range(25)])
    src = (
        "#set page(width: 400pt, height: 640pt, margin: 15pt)\n"
        "#let data = json(bytes(sys.inputs.records_json))\n"
        "#for r in data [Record: #r.name; ]\n"
    )
    pdf = _compile(src, tmp_path, sys_inputs={"records_json": records})
    text = _normalized("".join(_pdf_text(pdf)))
    for i in range(25):
        assert f"REC-{i:02d}" in text, f"record {i} missing from render"
    assert "REC-25" not in text, "absent record must not render (negative)"


# --------------------------------------------------------------------------
# R-LCC-15.5: sheetwise print fixture (MIT, vendored, pinned)
# --------------------------------------------------------------------------


def test_sheetwise_imposition_fixture(tmp_path):
    """sheetwise 0.1.0 compiles an imposition sheet on the pinned Typst."""
    src = (
        "#import \"@preview/sheetwise:0.1.0\": impose, marks-only\n"
        "#impose(marks-only(regions: (\n"
        "  (x: 20mm, y: 20mm, width: 80mm, height: 50mm),\n"
        ")), paper: \"a4\")\n"
    )
    assert FIXTURE_PACKAGES.is_dir(), "sheetwise must be vendored in-repo"
    pdf = _compile(src, tmp_path, package_path=FIXTURE_PACKAGES)
    assert pdf.startswith(b"%PDF")


def test_sheetwise_invalid_job_fails_closed(tmp_path):
    """An invalid sheetwise job panics inside Typst -> compile fails."""
    src = (
        "#import \"@preview/sheetwise:0.1.0\": impose\n"
        "#impose(42)\n"
    )
    with pytest.raises(Exception) as ei:
        _compile(src, tmp_path, package_path=FIXTURE_PACKAGES)
    assert "sheetwise" in str(ei.value)
    assert "must be created with" in str(ei.value)


# --------------------------------------------------------------------------
# R-LCC-15.6: external Ghostscript PDF/X path
# --------------------------------------------------------------------------


def test_pdfx_command_construction():
    """Pure argv builder: pdfwrite + -dPDFX=true + optional ICC resources."""
    cmd = pdfx_command(
        Path("in.pdf"),
        Path("out.pdf"),
        icc_rgb=Path("srgb.icc"),
        icc_cmyk=Path("cmyk.icc"),
    )
    assert cmd[0] == "gs"
    assert "-sDEVICE=pdfwrite" in cmd
    assert "-dPDFX=true" in cmd
    assert "-dSAFER" in cmd
    assert "-sOutputFile=out.pdf" in cmd
    assert "-sDefaultRGBProfile=srgb.icc" in cmd
    assert "-sDefaultCMYKProfile=cmyk.icc" in cmd
    assert cmd[-1] == "in.pdf"
    # Without profiles the resource flags MUST be omitted (no fake paths).
    bare = pdfx_command(Path("in.pdf"), Path("out.pdf"))
    assert not any("Profile" in part for part in bare)


def test_pdfx_convert_fails_closed_without_gs(monkeypatch, tmp_path):
    """LCC-PRN-001 on gs missing, non-zero exit, or no PDF output."""
    assert LccFailure.PRN.value in FAILURE_CODES

    monkeypatch.setattr(print_preflight.shutil, "which", lambda name: None)
    with pytest.raises(LccError) as ei:
        convert_pdfx(tmp_path / "in.pdf", tmp_path / "out.pdf")
    assert ei.value.code is LccFailure.PRN
    assert "Ghostscript not found" in ei.value.detail

    # Non-zero exit (gs present but conversion fails).
    monkeypatch.setattr(
        print_preflight.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stderr="boom", stdout=""),
    )
    with pytest.raises(LccError) as ei:
        convert_pdfx(tmp_path / "in.pdf", tmp_path / "out.pdf", gs="gs")
    assert ei.value.code is LccFailure.PRN
    assert "exited 1" in ei.value.detail

    # Zero exit but no PDF produced -> fail closed too.
    monkeypatch.setattr(
        print_preflight.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stderr="", stdout=""),
    )
    with pytest.raises(LccError) as ei:
        convert_pdfx(tmp_path / "in.pdf", tmp_path / "out.pdf", gs="gs")
    assert ei.value.code is LccFailure.PRN
    assert "no PDF" in ei.value.detail


# --------------------------------------------------------------------------
# R-LCC-15.7: hard-limit register + ADR/matrix cross-reference
# --------------------------------------------------------------------------


def test_hard_limit_register_and_matrix_citations():
    """Register cites every hard limit with workaround/non-claim; every
    deferred item names a trigger; ADR-0008 and the matrix reference
    each other."""
    matrix = MATRIX_PATH.read_text(encoding="utf-8")
    adr = ADR_PATH.read_text(encoding="utf-8")

    # Cross-reference both directions (ADR-0008 references the matrix and
    # the matrix references ADR-0008).
    assert "docs/zero-budget-feature-matrix.md" in adr
    assert "docs/adr-0008-feature-completeness.md" in matrix

    # Hard-limit register citations (contract §15.7).
    for token in (
        "#3143",       # no native PDF/X / ICC
        "#8652",       # balanced: true unavailable on pin
        "#8207",       # unmerged balancing PR
        "#6948",       # wrap in place
        "#6325",       # bottom place cut-off
        "PDF/UA-2",    # planned upstream
        "-dPDFX",      # external gs path
        "cetz",        # markly rejection basis
        "LGPL",        # license class of the rejected chain
        "which gs",    # local gs absence recorded
    ):
        assert token in matrix, f"hard-limit register missing citation: {token}"

    # Every deferred item has a named trigger (matrix section 4).
    deferred_section = matrix.split("## 4. Deferred items", 1)[1]
    for item in (
        "outline/ref/footnote/bibliography",
        "Page floats",
        "hydra",
        "Index",
        "tablex",
        "markly",
        "PDF/UA-1",
        "PDF/X-4",
        "Learned energy weights",
        "Global pagination",
        "HTML export",
    ):
        assert item in deferred_section, f"deferred item missing trigger: {item}"
    assert "Trigger" in deferred_section
    # Deferred set stays honest: no commercial tool adopted anywhere.
    for commercial in ("Prince", "Antenna House", "InDesign", "speedata"):
        assert commercial in adr  # named as benchmark-only in the ADR
    assert "never" in adr.lower() and "adoption" in adr.lower()


def test_pdfx_stale_output_is_not_accepted(tmp_path, monkeypatch):
    destination = tmp_path / "old.pdf"
    destination.write_bytes(b"%PDF old output")
    monkeypatch.setattr(
        print_preflight.subprocess, "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stderr="", stdout=""),
    )
    with pytest.raises(LccError, match="no PDF"):
        convert_pdfx(tmp_path / "in.pdf", destination, gs="gs")
    assert destination.read_bytes() == b"%PDF old output"


def test_pdfx_success_replaces_existing_output(tmp_path, monkeypatch):
    destination = tmp_path / "old.pdf"
    destination.write_bytes(b"%PDF old output")
    def run(cmd, **kwargs):
        output_arg = next(arg for arg in cmd if arg.startswith("-sOutputFile="))
        Path(output_arg.split("=", 1)[1]).write_bytes(b"%PDF fresh output")
        return SimpleNamespace(returncode=0, stderr="", stdout="")
    monkeypatch.setattr(print_preflight.subprocess, "run", run)
    assert convert_pdfx(tmp_path / "in.pdf", destination, gs="gs") == destination
    assert destination.read_bytes() == b"%PDF fresh output"
