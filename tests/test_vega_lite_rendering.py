"""What a reader sees in a built-in ``vega-lite`` chart.

The checks read the finished SVG back: text is decoded from the drawn glyph
outlines and positions come from the drawn ink. Nothing here uses the
renderer's own geometry, so the tests can disagree with it.
"""
import functools
import io
import json
import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pytest
import typst
from PIL import Image

from uape_layout.markdown_figures import (
    CHART_MAX_HEIGHT, _font_paths, figure_expected_labels, figure_semantic_summary, render_markdown_figure,
)
from uape_layout.rendering_harness import FigureLayoutError, FigureRenderError, FigureSpecError

SVG = "{http://www.w3.org/2000/svg}"
HREF = "{http://www.w3.org/1999/xlink}href"
PAGE_WIDTH, MAX_HEIGHT = 420.0, 250.0  # largest printed figure; the height cap lives in master.typ


@dataclass(frozen=True)
class Ink:
    text: str  # "?" for a glyph outside ASCII
    size: float
    x0: float
    y0: float
    x1: float
    y1: float
    outlines: tuple = field(default=(), compare=False, repr=False)  # (path, x, y, flip)

    def overlaps(self, other):
        return min(self.x1, other.x1) - max(self.x0, other.x0) > 0.2 and min(self.y1, other.y1) - max(self.y0, other.y0) > 0.2


def _path_points(d):
    points, x, y, start = [], 0.0, 0.0, (0.0, 0.0)
    for command, body in re.findall(r"([MmLlHhVvQqCcZz])([^A-Za-z]*)", d):
        numbers = [float(n) for n in re.findall(r"-?\d*\.?\d+", body)]
        relative = command.islower()
        kind = command.upper()
        if kind == "Z":
            x, y = start
        elif kind in "HV":
            for n in numbers:
                if kind == "H":
                    x = x + n if relative else n
                else:
                    y = y + n if relative else n
                points.append((x, y))
        else:
            stride = {"M": 2, "L": 2, "Q": 4, "C": 6}[kind]
            for i in range(0, len(numbers), stride):
                pairs = list(zip(numbers[i:i + stride:2], numbers[i + 1:i + stride:2]))
                if relative:
                    pairs = [(x + dx, y + dy) for dx, dy in pairs]
                points.extend(pairs)
                x, y = pairs[-1]
                if kind == "M":
                    start = (x, y)
    return points


def _shape(points):
    """(outline scaled to unit size, original extent)."""
    extent = max(abs(v) for point in points for v in point)
    return [v / extent for point in points for v in point], extent


def _glyphs(svg):
    """(document, glyph id -> outline points)."""
    root = ET.fromstring(svg)
    return root, {s.get("id"): _path_points(s.find(f"{SVG}path").get("d")) for s in root.iter(f"{SVG}symbol") if s.find(f"{SVG}path") is not None}


@functools.lru_cache(maxsize=1)
def _alphabet():
    """(character, unit outline, extent at 100 pt) for printable ASCII in the chart fonts."""
    known = []
    for font in ("DejaVu Sans", "Noto Sans Telugu"):
        for char in map(chr, range(33, 127)):
            source = f'#set page(width: 300pt, height: 300pt)\n#text(font: "{font}", size: 100pt, {json.dumps(char)})'
            svg = typst.compile(source.encode(), format="svg", font_paths=_font_paths(None), ignore_system_fonts=True)
            points, = _glyphs(svg.decode())[1].values()
            known.append((char, *_shape(points)))
    return known


def _read(points):
    """(character, font size) of a drawn glyph; ("?", 0) when it is not ASCII."""
    outline, extent = _shape(points)
    for char, reference, reference_extent in _alphabet():
        if len(outline) == len(reference) and max(abs(a - b) for a, b in zip(outline, reference)) < 0.01:
            return char, 100 * extent / reference_extent
    return "?", 0.0


def _shift(transform):
    match = re.fullmatch(r"(translate|matrix)\(([^)]*)\)", transform or "translate(0 0)")
    numbers = [float(n) for n in match[2].split()]
    return (numbers[4], numbers[5], numbers[3]) if match[1] == "matrix" else (numbers[0], numbers[1], 1.0)


def _drawn(svg):
    """(printed text lines, coloured bars, canvas width, canvas height)."""
    root, glyphs = _glyphs(svg)
    paths = {s.get("id"): s.find(f"{SVG}path").get("d") for s in root.iter(f"{SVG}symbol") if s.find(f"{SVG}path") is not None}
    width, height = (float(v) for v in root.get("viewBox").split()[2:])
    lines, bars = [], []

    def visit(node, dx, dy):
        runs = []  # Typst splits one printed line into several glyph groups
        for child in node:
            tx, ty, flip = _shift(child.get("transform"))
            uses = child.findall(f"{SVG}use")
            if uses:
                text, sizes, xs, ys, outlines = "", [], [], [], []
                for use in uses:
                    points = glyphs.get(use.get(HREF)[1:])
                    if not points:
                        continue
                    char, size = _read(points)
                    text += char
                    sizes.append(size)
                    outlines.append((paths[use.get(HREF)[1:]], dx + tx + float(use.get("x", 0)), dy + ty + flip * float(use.get("y", 0)), flip))
                    xs += [dx + tx + float(use.get("x", 0)) + x for x, _ in points]
                    ys += [dy + ty + flip * (float(use.get("y", 0)) + y) for _, y in points]
                if xs:
                    runs.append((dy + ty, Ink(text, max(sizes), min(xs), min(ys), max(xs), max(ys), tuple(outlines))))
            elif child.tag == f"{SVG}g":
                visit(child, dx + tx, dy + ty)
            elif child.tag == f"{SVG}path" and child.get("fill") not in ("none", "#ffffff"):
                points = _path_points(child.get("d"))
                xs, ys = [dx + tx + x for x, _ in points], [dy + ty + y for _, y in points]
                bars.append(Ink("bar", 0, min(xs), min(ys), max(xs), max(ys)))
        printed = []
        for baseline, run in sorted(runs, key=lambda item: item[0]):
            # Signs below a Telugu letter hang up to 3.5 pt under their own line.
            if printed and baseline - printed[-1][0] < 3.5:
                printed[-1][1].append(run)
            else:
                printed.append((baseline, [run]))
        for _, parts in printed:
            parts.sort(key=lambda r: r.x0)
            lines.append(Ink(
                "".join(r.text for r in parts), round(max(r.size for r in parts), 2),
                min(r.x0 for r in parts), min(r.y0 for r in parts), max(r.x1 for r in parts), max(r.y1 for r in parts),
                sum((r.outlines for r in parts), ()),
            ))

    visit(root, 0, 0)
    return lines, bars, width, height


def _chart(rows, x_title="Branch", y_title="Pass", mark=None, **extra):
    return json.dumps({
        "data": {"values": [{"k": k, "v": v} for k, v in rows]},
        "mark": mark or "bar",
        "encoding": {
            "x": {"field": "k", "type": "nominal", "title": x_title},
            "y": {"field": "v", "type": "quantitative", "title": y_title},
        },
        **extra,
    }, ensure_ascii=False)


def _render(rows, **options):
    svg, printed_width, alt = render_markdown_figure("vega-lite", _chart(rows, **options))
    lines, bars, width, height = _drawn(svg)
    scale = min(printed_width / width, MAX_HEIGHT / height)
    return lines, bars, scale, alt, (width, height)


def _overlapping(lines):
    return [(a.text, b.text) for i, a in enumerate(lines) for b in lines[i + 1:] if a.overlaps(b)]


def _touching(svg):
    """Printed lines whose ink meets another line's ink, at 8 pixels per point.

    Boxes are too strict here: the signs under one Telugu line may sit in the
    gaps of the next without touching it.
    """
    lines, _, width, height = _drawn(svg)
    close = [(i, j) for i, a in enumerate(lines) for j, b in enumerate(lines[i + 1:], i + 1)
             if min(a.x1, b.x1) >= max(a.x0, b.x0) and min(a.y1, b.y1) >= max(a.y0, b.y0)]
    if not close:
        return []
    pages = []
    drawn = sorted({i for pair in close for i in pair})
    for line in (lines[i] for i in drawn):
        shapes = "".join(f'<path transform="translate({x} {y}) scale(1 {flip})" d="{d}"/>' for d, x, y, flip in line.outlines)
        page = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}pt" height="{height}pt">{shapes}</svg>'
        pages.append(f'#image(bytes({json.dumps(page)}), format: "svg", width: {width}pt)')
    source = f"#set page(width: {width}pt, height: {height}pt, margin: 0pt)\n" + "\n#pagebreak()\n".join(pages)
    images = typst.compile(source.encode(), format="png", ppi=576)
    ink = {i: np.asarray(Image.open(io.BytesIO(png)).convert("L")) < 110 for i, png in zip(drawn, images)}
    assert all(page.any() for page in ink.values())
    return [(lines[i].text, lines[j].text) for i, j in close if (ink[i] & ink[j]).any()]


BRANCHES = [("CSE", 86), ("ECE", 79), ("MECH", 72), ("CIVIL", 68)]
MONTHS = [("Jan", 1240), ("Feb", 1185), ("Mar", 1322), ("Apr", 1410), ("May", 1398), ("Jun", 1267),
          ("Jul", 1150), ("Aug", 1099), ("Sep", 1215), ("Oct", 1333), ("Nov", 1420), ("Dec", 1500)]
TELUGU = [("FY26 అంచనా", 7.4), ("Q1 FY27", 7.8), ("మధ్యకాలిక లక్ష్యం", 7.0)]


def test_the_reader_decodes_a_plain_chart():
    """Guard for the helper itself: known text, one bar per row, heights in proportion."""
    lines, bars, *_ = _render([("CSE", 80), ("ECE", 40)])
    assert {"Pass", "Branch", "CSE", "ECE", "0", "80"} <= {line.text for line in lines}
    assert len(bars) == 2
    assert bars[0].y1 - bars[0].y0 == pytest.approx(2 * (bars[1].y1 - bars[1].y0), abs=0.01)


def test_whole_numbers_print_without_an_added_decimal():
    lines, _, _, alt, _ = _render([("A", 82), ("B", 7.0), ("C", -2), ("D", 7.45)])
    assert {"82", "7.0", "-2", "7.45"} <= {line.text for line in lines}
    assert alt.endswith("A: 82, B: 7.0, C: -2, D: 7.45")
    code = _chart([("A", 82), ("B", 1250000)])
    assert figure_expected_labels("vega-lite", code)[-2:] == ["82", "1250000"]
    assert figure_semantic_summary("vega-lite", code) == "Branch / Pass: A: 82; B: 1250000"


@pytest.mark.parametrize("rows, expected", [
    ([("2023", 1250000), ("2024", 7800000)], {"2000000", "8000000", "7800000"}),
    ([("2023", 125000000), ("2024", 140000000)], {"150000000", "125000000"}),
    ([("A", -125000000), ("B", 90000000)], {"-200000000", "-125000000"}),
    ([("A", 0.00001), ("B", 0.00003)], {"0.00001", "0.00003"}),
])
def test_ordinary_magnitudes_are_drawn_in_plain_digits(rows, expected):
    lines, *_ = _render(rows)
    printed = {line.text for line in lines}
    assert expected <= printed
    assert not [text for text in printed if re.search(r"\de[+-]", text)]
    assert _overlapping(lines) == []


@pytest.mark.parametrize("rows, options", [
    ([("Low", 40), ("Peak", 100), ("Mid", 60)], {}),
    ([("Low", -40), ("Trough", -100), ("Mid", -60)], {}),
    ([("A", 100), ("Civil and Environ mental", -100), ("C", 5)], {"width": 130}),
    ([("Low", -40), ("Zero", 0), ("Mid", -60)], {}),
    (TELUGU, {"x_title": "ఆర్థిక కాలం", "y_title": "వాస్తవ GDP వృద్ధి (%)"}),
    (MONTHS, {"width": 300}),
    ([(f"Y{i}", 12000 + 137 * i) for i in range(10)], {}),
    ([("A", 86), ("B", 79)], {"title": "Pass percentage by branch, 2025-26 regular examinations"}),
    ([("A", 86), ("B", 100)], {"y_title": "Percentage of students who passed the final examination in 2025"}),
    ([("అ", 40), ("ఆ", 55)], {"title": "ఆంధ్రప్రదేశ్ మరియు తెలంగాణ రాష్ట్రాల వారీగా ఉత్తీర్ణత శాతం వివరాలు"}),
    ([(name, 30) for name in ("ఆంధ్రప్రదేశ్ రాష్ట్రం", "మధ్యకాలిక లక్ష్యం", "కర్ణాటక రాష్ట్రం", "తెలంగాణ రాష్ట్రం")], {"width": 200}),
])
def test_no_two_labels_overlap(rows, options):
    lines, bars, _, _, (width, height) = _render(rows, **options)
    assert _overlapping(lines) == []
    assert all(0 <= line.x0 and line.x1 <= width and 0 <= line.y0 and line.y1 <= height for line in lines)
    assert not [(line.text, bar) for line in lines for bar in bars if line.overlaps(bar)]


@pytest.mark.parametrize("title, width", [
    ("ఆంధ్రప్రదేశ్ మరియు తెలంగాణ రాష్ట్రాల వారీగా పదో తరగతి విద్యార్థుల ఉత్తీర్ణత శాతం వివరాలు", 160),
    ("2026 లో జరిగిన ప్రధాన జాతీయ, అంతర్జాతీయ, ఆర్థిక, శాస్త్ర-సాంకేతిక, పర్యావరణ మరియు ఆంధ్రప్రదేశ్–తెలంగాణ ప్రాంతీయ అంశాలను", 203),
])
def test_the_lines_of_a_long_telugu_title_do_not_touch(title, width):
    svg, _, _ = render_markdown_figure("vega-lite", _chart([("A", 40), ("B", 55)], title=title, width=width))
    assert _touching(svg) == []


def test_random_telugu_labels_do_not_touch():
    """Titles, axis titles and names built from words with deep and tall signs."""
    words = "ఆంధ్రప్రదేశ్ రాష్ట్రాల వారీగా ఉత్తీర్ణత శాతం స్త్రీ కృష్ణా విద్యార్థుల దృష్ట్యా GDP సాంస్కృతిక సంస్థ (%) వృద్ధి".split()
    rng = random.Random(20261224)
    drawn = 0
    for _ in range(25):
        title, y_title, name = (" ".join(rng.choices(words, k=rng.randint(low, high))) for low, high in ((6, 14), (4, 10), (1, 3)))
        options = {"width": rng.randint(120, 300), "title": title, "y_title": y_title}
        try:
            svg, _, _ = render_markdown_figure("vega-lite", _chart([(name, 100), ("B", 55)], **options))
        except FigureLayoutError:
            continue
        drawn += 1
        assert _touching(svg) == [], (name, options)
    assert drawn >= 20


def test_random_charts_stay_readable():
    rng = random.Random(20261223)
    drawn = 0
    for _ in range(60):
        magnitude = 10 ** rng.randint(0, 7)
        low = rng.choice([0, -1])
        rows = [(f"C{i}", round(rng.uniform(low, 1) * magnitude, rng.choice([0, 1, 2]))) for i in range(rng.randint(1, 14))]
        options = {"width": rng.randint(60, 900), "height": rng.randint(60, 700), "title": rng.choice(["", "Results"])}
        try:
            lines, bars, scale, _, _ = _render(rows, **options)
        except FigureLayoutError:
            continue
        drawn += 1
        assert _overlapping(lines) == [], (rows, options)
        assert 5 <= min(line.size for line in lines) * scale, (rows, options)
        tallest = max(rows, key=lambda row: abs(row[1]))[1]
        if tallest:
            heights = sorted(bar.y1 - bar.y0 for bar in bars)
            expected = sorted(abs(v / tallest) * heights[-1] for _, v in rows if v)
            assert heights == pytest.approx(expected, abs=0.05)
    assert drawn >= 45


@pytest.mark.parametrize("size", [(800, 300), (240, 600), (400, 300), (2000, 2000), (100, 400), (60, 60)])
def test_text_prints_at_a_readable_size_whatever_size_is_asked_for(size):
    lines, bars, scale, _, _ = _render([("CSE", 86), ("ECE", 79)], width=size[0], height=size[1])
    printed = [line.size * scale for line in lines]
    assert 7 <= min(printed) and max(printed) <= 13
    assert len(bars) == 2


def test_a_wide_chart_keeps_the_width_its_labels_need():
    """Ten long names do not fit the page at full text size, but do at a smaller one."""
    names = ["Mathematics", "Electronics", "Mechanical", "Humanities", "Management",
             "Economics", "Philosophy", "Statistics", "Accounting", "Psychology"]
    lines, _, scale, _, _ = _render([(name, 40 + i) for i, name in enumerate(names)], width=900)
    assert set(names) <= {line.text for line in lines}
    assert min(line.size for line in lines) * scale >= 5


def test_a_narrow_chart_with_long_headings_is_widened_instead_of_refused():
    title = "ఆంధ్రప్రదేశ్ మరియు తెలంగాణ రాష్ట్రాల వారీగా పదో తరగతి విద్యార్థుల ఉత్తీర్ణత శాతం వివరాలు"
    options = {"title": title, "y_title": title, "width": 60, "height": 100}
    svg, _, _ = render_markdown_figure("vega-lite", _chart([("A", 40), ("B", 55)], **options))
    lines, _, scale, _, (width, _) = _render([("A", 40), ("B", 55)], **options)
    assert _touching(svg) == []
    assert _overlapping(lines) == []
    assert min(line.size for line in lines if line.size) * scale >= 5  # size is read from ASCII ticks and values
    assert width < PAGE_WIDTH  # only as wide as it needs


def test_long_category_names_widen_the_chart_instead_of_refusing_it():
    names = ["Visakhapatnam", "Vizianagaram", "Srikakulam", "Anantapuramu",
             "Mahabubnagar", "Sangareddy", "Kothagudem", "Peddapalli"]
    lines, _, scale, _, _ = _render([(name, 60 + i) for i, name in enumerate(names)], width=150)
    assert set(names) <= {line.text for line in lines}
    assert _overlapping(lines) == []
    assert min(line.size for line in lines) * scale >= 5


@pytest.mark.parametrize("rows, options, message", [
    ([(f"C{i}", 10 + i) for i in range(40)], {"width": 1000}, "too narrow"),
    ([(f"C{i}", 1234567 + i / 8) for i in range(20)], {"width": 240}, "value labels"),
    ([("A", 3), ("B", 5)], {"height": 12}, "height"),
])
def test_a_chart_that_cannot_be_read_is_refused(rows, options, message):
    with pytest.raises(FigureLayoutError, match=message):
        _render(rows, **options)


@pytest.mark.parametrize("label", ["தமிழ்", "বাংলা", "中文", "हिन्दी"])
def test_scripts_without_a_font_are_refused_not_printed_as_boxes(label):
    """Hindi prints as broken letters rather than boxes: only a maths font has its characters."""
    with pytest.raises(FigureRenderError, match=label[0]):
        _render([(label, 40), ("B", 30)])


@pytest.mark.parametrize("label", ["₹ Lakh", "10² − 5", "𝑥 ≤ 5", "మోడల్స్\u200cను", "Crème"])
def test_scripts_with_a_font_are_still_drawn(label):
    assert len(_render([(label, 40), ("B", 30)])[1]) == 2


@pytest.mark.parametrize("value", [10 ** 400, 1.7e308, -1.7e308, 1e-320])
def test_a_number_outside_the_drawable_range_is_a_spec_error(value):
    with pytest.raises(FigureSpecError, match="finite number"):
        _render([("A", value), ("B", 1), ("C", -value)])


def test_the_chart_height_limit_matches_the_page_template():
    template = (Path(__file__).parents[1] / "master.typ").read_text(encoding="utf-8")
    assert re.findall(r"max-figure-height\s*=\s*([\d.]+)pt", template) == [f"{CHART_MAX_HEIGHT:.0f}"] == [f"{MAX_HEIGHT:.0f}"]


def test_a_chart_that_was_already_clear_keeps_its_layout():
    """Canvas, printed width and bar positions of the showcase chart, as first released."""
    _, bars, _, _, canvas = _render(BRANCHES, width=280, height=160)
    assert canvas == (340, 235)
    assert render_markdown_figure("vega-lite", _chart(BRANCHES, width=280, height=160))[1] == 408
    assert [(round(b.x0, 1), round(b.y0, 1), round(b.x1, 1), round(b.y1, 1)) for b in bars] == [
        (56.7, 45.4, 97.3, 183), (126.7, 56.6, 167.3, 183), (196.7, 67.8, 237.3, 183), (266.7, 74.2, 307.3, 183),
    ]


def _hchart(rows, x_title="Pass", y_title="Branch", mark=None, **extra):
    """The usual Vega-Lite horizontal form: quantitative x, nominal y."""
    return json.dumps({
        "data": {"values": [{"k": k, "v": v} for k, v in rows]},
        "mark": mark or "bar",
        "encoding": {
            "x": {"field": "v", "type": "quantitative", "title": x_title},
            "y": {"field": "k", "type": "nominal", "title": y_title},
        },
        **extra,
    }, ensure_ascii=False)


def _render_h(rows, **options):
    svg, printed_width, alt = render_markdown_figure("vega-lite", _hchart(rows, **options))
    lines, bars, width, height = _drawn(svg)
    scale = min(printed_width / width, MAX_HEIGHT / height)
    return lines, bars, scale, alt, (width, height)


def test_a_horizontal_chart_draws_bars_for_its_names():
    """Quantitative x with nominal y: names down the left, bars running right."""
    lines, bars, *_ = _render_h([("CSE", 80), ("ECE", 40)])
    assert {"Branch", "Pass", "CSE", "ECE", "40", "80"} <= {line.text for line in lines}
    assert len(bars) == 2
    assert bars[0].y0 < bars[1].y0  # data order runs down the page
    assert bars[0].x1 - bars[0].x0 == pytest.approx(2 * (bars[1].x1 - bars[1].x0), abs=0.01)


def test_seven_horizontal_rows_fit_the_figure_height():
    """The requested height is a preference: rows grow it up to the page cap."""
    rows = [(f"Category {i}", 100 - i * 9) for i in range(7)]
    lines, bars, scale, _, (width, height) = _render_h(rows)
    assert len(bars) == 7
    assert _overlapping(lines) == []
    assert min(line.size for line in lines if line.size) * scale >= 5
    assert height <= MAX_HEIGHT


@pytest.mark.parametrize("rows, options, message", [
    ([(f"C{i}", 10 + i) for i in range(20)], {"height": 300}, "too short"),
    ([(f"C{i}", 10 + i) for i in range(8)], {"height": 2000}, "too short"),
])
def test_a_horizontal_chart_that_cannot_fit_its_rows_is_refused(rows, options, message):
    with pytest.raises(FigureLayoutError, match=message):
        _render_h(rows, **options)


def test_negative_horizontal_bars_run_left_from_zero():
    lines, bars, *_ = _render_h([("A", -30), ("B", 50), ("C", -10)])
    assert len(bars) == 3
    assert bars[0].x1 <= bars[1].x0 and bars[2].x1 <= bars[1].x0  # negatives end at the zero line
    assert bars[1].x1 - bars[1].x0 == pytest.approx(5 * (bars[2].x1 - bars[2].x0), abs=0.01)
    assert _overlapping(lines) == []


def test_horizontal_semantic_summary_and_labels_name_the_axes():
    code = _hchart([("CSE", 86), ("ECE", 79)])
    assert figure_semantic_summary("vega-lite", code) == "Branch / Pass: CSE: 86; ECE: 79"
    assert figure_expected_labels("vega-lite", code) == ["Branch", "Pass", "CSE", "ECE", "86", "79"]
    _, _, _, alt, _ = _render_h([("CSE", 86), ("ECE", 79)])
    assert alt == "Bar chart: Branch versus Pass; CSE: 86, ECE: 79"


@pytest.mark.parametrize("x_type, y_type", [("quantitative", "quantitative"), ("nominal", "nominal"), ("ordinal", "quantitative")])
def test_mismatched_encodings_are_a_spec_error(x_type, y_type):
    code = json.dumps({
        "data": {"values": [{"k": "A", "v": 1}]}, "mark": "bar",
        "encoding": {"x": {"field": "v", "type": x_type}, "y": {"field": "k", "type": y_type}},
    })
    with pytest.raises(FigureSpecError, match="requires nominal x"):
        render_markdown_figure("vega-lite", code)


def test_telugu_horizontal_names_do_not_touch():
    svg, _, _ = render_markdown_figure("vega-lite", _hchart(TELUGU))
    assert _touching(svg) == []


def test_random_horizontal_charts_stay_readable():
    rng = random.Random(20261223)
    drawn = 0
    for _ in range(40):
        magnitude = 10 ** rng.randint(0, 6)
        low = rng.choice([0, -1])
        rows = [(f"C{i}", round(rng.uniform(low, 1) * magnitude, rng.choice([0, 1]))) for i in range(rng.randint(1, 7))]
        options = {"width": rng.randint(120, 700), "height": rng.randint(80, 400), "title": rng.choice(["", "Results"])}
        try:
            lines, bars, scale, _, _ = _render_h(rows, **options)
        except FigureLayoutError:
            continue
        drawn += 1
        assert _overlapping(lines) == [], (rows, options)
        assert 5 <= min(line.size for line in lines if line.size) * scale, (rows, options)
        tallest = max(rows, key=lambda row: abs(row[1]))[1]
        if tallest:
            lengths = sorted(bar.x1 - bar.x0 for bar in bars)
            expected = sorted(abs(v / tallest) * lengths[-1] for _, v in rows if v)
            assert lengths == pytest.approx(expected, abs=0.05), (rows, options)
    assert drawn >= 30


def test_value_labels_print_at_the_floor_after_rounding():
    """The 5 pt guard is applied to the rounded size the reader will see.

    Review follow-up of #56: the guard previously ran on the unrounded size,
    so the floor could hold only to ~0.001 pt (closest observed: 5.0006 pt
    for 9 bars with values 1234567.0005).
    """
    rows = [(f"Branch number {i} with a long name", 1234567.0005) for i in range(9)]
    lines, _, scale, _, _ = _render(rows, width=240, height=150)
    values = [line for line in lines if "1234567" in line.text]
    assert values, "expected value labels to be printed"
    assert min(line.size for line in values) * scale >= 5


def test_a_final_refusal_does_not_suggest_enlarging_the_figure():
    """Review follow-up of #56: the re-raised error is stale advice.

    The width loop has already tried every width up to the page limit, so
    the message must not tell the reader to "enlarge the figure".
    """
    rows = [(f"C{i}", 1234567 + i / 8) for i in range(20)]
    with pytest.raises(FigureLayoutError) as exc:
        _render(rows, width=240)
    message = str(exc.value)
    assert "enlarge the figure" not in message
    assert "use fewer categories" in message
