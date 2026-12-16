# Figure rendering safeguards and agent harness

## FIG-CANOV-01: what was actually wrong

FIG-CANOV-01 is a four-node, four-edge directed acyclic graph: `A → B`, `A → C`, `B → D`, and `C → D`. The old native renderer emitted diagonal connectors from geometry that did not reliably meet the intended nodes. It also emitted four opaque white rectangles behind edge labels and placed the two `అమలు` labels in overlapping lanes. The SVG evidence showed duplicate edge translations and white masks at `(119.5,55)`, `(119.5,101)`, `(282.5,71)`, and `(282.5,85)`. The masks erased parts of the connectors; the overlapping labels were not a Telugu shaping defect.

The corrected native renderer assigns distinct ports, uses orthogonal adjacent-layer routes, puts arrowheads at destination boundaries, routes skip-layer edges outside the node field, and places edge labels in separate, checked lanes without opaque masks. The corrected SVG is byte-identical to the incident fix when rendered from the reader derivative. The original manuscript was not changed. The delivered reader PDF was not overwritten by this safeguard work.

This repository does **not** invoke the external Fletcher or Vega-Lite packages for Markdown fences. It implements explicit native subsets and uses Typst to shape and emit SVG. There is no evidence that an upstream Typst/Fletcher/Vega-Lite bug caused this incident. Telugu font availability and shaping were checked separately; they are not the confirmed cause. Browser/HTML SVG embedding and external renderer versions are not certified by these tests.

## Coverage by renderer

| Renderer | Guardrail | Fallback / failure behavior |
| --- | --- | --- |
| Native Fletcher (`fletcher`) | Strict YAML fields; LR DAG only; 60 nodes / 120 edges; duplicate and parallel edges, unknown nodes and cycles rejected; distinct ports; no node crossings, detached arrowheads, overlapping labels or connectors; Typst measures label fit | Runtime/layout failure can become a semantic node/edge list plus caption; malformed or unsupported specs are rejected in `auto` and `strict` |
| Native Vega-Lite (`vega-lite`) | Explicit v5 bar subset; inline values; nominal x / quantitative y; finite numeric values; unique categories; safe dimensions, radii and hex color; negative values use a zero baseline; Typst measures label fit | Runtime/layout failure can become a semantic data table plus caption; unsupported marks/features are explicit errors |
| Matplotlib STEM (`python-stem`) | AST validation on every call, including cache hits; isolated worker; SVG/PNG validation before cache reuse; invalid cache outputs removed; empty axes rejected | Diagnostic substitution; no raw stderr/source in the reader PDF; sandbox `auto` is not filesystem/network namespace isolation |
| Typst PDF | Every figure is checked against its own probe; vector drawings and raster images are considered; bounds, caption and PDF `/Alt` are checked | Strict mode fails before replacing an existing output; `auto`/`diagnostic` can replace only failed figures with caption/semantic summary or a generic reader message |
| HarfBuzz + Cairo card | Font coverage per script run; fallback fonts; missing shaped glyphs rejected; line planning around obstacles; overflow fails rather than truncating; SVG accessibility metadata; atomic output replacement | Opt-in `overflow_policy="unwrapped"` retries once without the obstacle; it never silently changes layout intent |
| Stage 3 image assets | Only local assets inside the Typst root or safe inline SVG; unsafe/external resources rejected; SVGs audited before composition | Caption preserved; generic diagnostic when no semantic fallback exists |

The SVG audit is static: it rejects active content, external references, unsafe DTDs/entities, dangling local references, hidden-only output and empty output. It does not rasterize or certify visual semantics. The PDF audit checks non-white vector ink inside each figure’s probe and does not rely on `get_images()` alone. Telugu caption extraction can contain duplicated vowel signs/bases in PyMuPDF; the audit compares a base-letter skeleton and retains ASCII anchors. This is a targeted extraction heuristic, not a claim of universal OCR or accessibility certification.

## Policy matrix

- `strict`: raise specification, runtime, layout and output failures. Use this in CI and for release builds.
- `auto`: reject malformed/unsupported specifications; degrade valid inputs that fail at runtime/layout/output. This is the Markdown parser and book-builder default.
- `diagnostic`: degrade malformed/unsupported specifications too, but never print raw source or stderr to readers.
- `build_archival_book(..., raise_on_figure_diagnostics=True)`: fail if any chapter or final-stage diagnostic was produced, even when a fallback preserved content.

Reader-visible diagnostics contain only: `Figure unavailable. The remaining content is retained.` When a semantic list, table or summary exists, the diagnostic is hidden from readers but remains available to agents. Captions are preserved. `Fig-ID` and `Alt-Text` are not reader-facing prose; `Fig-ID` is retained as internal metadata and `Alt-Text` is passed to the PDF image for assistive technology.

## Agent-triggering harness

Install the checkout, then run:

```bash
python -m pip install -e '.[dev]'
uape-figure-harness \
  --markdown tests/fixtures/rendering_harness.md \
  --output-dir output/figure-harness \
  --report output/figure-harness/report.json
```

The command never executes `python-stem` code. It parses declarative fences, audits generated SVGs and writes machine-readable evidence. It exits `0` for clean input, `1` for failures/diagnostics, and `2` for usage errors. The JSON always includes `status`, `agent_trigger`, `errors`, `svg`, `pdf`, and `markdown`. On a trigger it includes `agent_action`. `--allow-diagnostics` changes the exit status for fallback diagnostics only; it does not clear `agent_trigger`.

To audit an existing SVG or PDF:

```bash
uape-figure-harness --svg path/to/figure.svg
uape-figure-harness --pdf path/to/book.pdf --manifest path/to/manifest.json --probes path/to/probes.json
```

The PDF command requires the serialized `DocumentManifest` and compiler probe JSON from the same build. It checks each figure independently, including vector ink, caption and `/Alt`. For a full production run, use `figure_policy="strict"` or `raise_on_figure_diagnostics=True` and inspect `BookBuildResult.diagnostics` / `ChapterExecutionSummary.diagnostics`.

CI runs the fixture harness, uploads its JSON and SVG evidence, and runs the regression suite. An agent should inspect the external `Fig-ID` when present, the failing renderer/code, SVG evidence and PDF probe, preserve the manuscript, fix the renderer or specification, add a regression, and rerun the same harness. Do not silently remove a figure to make the gate pass.

## Regression commands

```bash
python -m pytest -q tests/test_rendering_harness.py tests/test_markdown_figures.py
python -m pytest -q
```

The focused suite covers SVG safety, Fletcher geometry/skip edges/label fit, Vega-Lite negative values and unsupported features, semantic and generic fallbacks, PDF probe/ink/caption/alt checks, cache corruption, asset failures, batch diagnostics, mixed-script card fonts, overflow and atomic output. The wheel test verifies installation outside the checkout; Linux hosts need Cairo development headers and `pkg-config` when PyCairo is built from source.
