# Figure rendering safeguards and agent harness

## FIG-CANOV-01: what was actually wrong

FIG-CANOV-01 is a four-node, four-edge directed acyclic graph: `A → B`, `A → C`, `B → D`, and `C → D`. The old native renderer emitted diagonal connectors from geometry that did not reliably meet the intended nodes. It also emitted four opaque white rectangles behind edge labels and placed the two `అమలు` labels in overlapping lanes. The SVG evidence showed duplicate edge translations and white masks at `(119.5,55)`, `(119.5,101)`, `(282.5,71)`, and `(282.5,85)`. The masks erased parts of the connectors; the overlapping labels were not a Telugu shaping defect.

The corrected native renderer assigns distinct ports, uses orthogonal adjacent-layer routes, puts arrowheads at destination boundaries, routes skip-layer edges outside the node field, and places edge labels in separate, checked lanes without opaque masks. The corrected SVG is byte-identical to the incident fix when rendered from the reader derivative. The original manuscript was not changed. The delivered reader PDF was not overwritten by this safeguard work.

This repository does **not** invoke the external Fletcher or Vega-Lite packages for Markdown fences. It implements explicit native subsets and uses Typst to shape and emit SVG. There is no evidence that an upstream Typst/Fletcher/Vega-Lite bug caused this incident. Telugu font availability and shaping were checked separately; they are not the confirmed cause. Browser/HTML SVG embedding and external renderer versions are not certified by these tests.

## Coverage by renderer

| Renderer | Guardrail | Fallback / failure behavior |
| --- | --- | --- |
| Native Fletcher (`fletcher`) | Strict YAML fields; LR DAG only; 60 nodes / 120 edges; duplicate and parallel edges, unknown nodes and cycles rejected; distinct ports; no node crossings, detached arrowheads, overlapping labels or connectors; Typst measures label fit | Runtime/layout failure can become a semantic node/edge list plus caption; malformed or unsupported specs are rejected in `auto` and `strict` |
| Native Vega-Lite (`vega-lite`) | Explicit v5 bar subset; inline values; nominal x / quantitative y; finite numeric values; unique categories; safe dimensions, radii and hex color; negative values use a zero baseline; Typst measures label fit; value labels keep clear of each other, the titles and the categories; the chart is laid out at its printed size (at most 420 × 250 pt), so text never prints below 5 pt; scripts no text font covers are refused, not drawn as boxes | Runtime/layout failure can become a semantic data table plus caption; unsupported marks/features are explicit errors |
| Matplotlib STEM (`python-stem`) | AST validation on every call, including cache hits; isolated worker; SVG/PNG validation before cache reuse; invalid cache outputs removed; empty axes rejected; the assured font stack (DejaVu Sans, then Noto Sans Telugu / Noto Serif Telugu / Tiro Telugu) is registered inside the worker; text in a script no assured font covers is refused, never drawn as boxes; more than one populated figure per block is refused; cache keys include a content fingerprint of the injected font stack | Diagnostic substitution; no raw stderr/source in the reader PDF; sandbox `auto` is not filesystem/network namespace isolation |
| Typst PDF | Every figure is checked against its own probe; vector drawings and raster images are considered; bounds, caption and PDF `/Alt` are checked | Strict mode fails before replacing an existing output; `auto`/`diagnostic` can replace only failed figures with caption/semantic summary or a generic reader message |
| HarfBuzz + Cairo card | Font coverage per script run; fallback fonts; missing shaped glyphs rejected; line planning around obstacles; overflow fails rather than truncating; SVG accessibility metadata; atomic output replacement | Opt-in `overflow_policy="unwrapped"` retries once without the obstacle; it never silently changes layout intent |
| Stage 3 image assets | Only local assets inside the Typst root or safe inline SVG; unsafe/external resources rejected; SVGs audited before composition | Caption preserved; generic diagnostic when no semantic fallback exists |

### python-stem font behaviour

The `python-stem` worker registers the assured font stack **before** executing author code and runs `matplotlib` with `font.family = ["DejaVu Sans", "Noto Sans Telugu", "Noto Serif Telugu", "Tiro Telugu"]`. DejaVu Sans comes first, so Latin output is byte-identical to before Telugu support landed (1400-chart Latin corpus + spot check: 0 SVG/PNG mismatch against `main`); Telugu text (titles, axes labels, tick labels) draws from Noto Sans Telugu. Every character in every visible `Text` object is checked against the font stack with `FT2Font.get_char_index`; a script the stack does not cover (Tamil, Chinese, ...) is refused with a diagnostic rather than drawn as boxes. Invisible (`visible=False`) labels are exempt — nothing draws from them. Inside `$...$` mathtext the character must be covered by the DejaVu family (mathtext does not fall back to the Telugu stack), so Telugu inside mathtext is refused rather than drawn as boxes; Latin/digits/Greek/math symbols inside `$...$` render as before. A block that creates more than one populated figure is refused (the first would otherwise be silently lost); one populated figure with empty siblings still draws. Telugu inside mathtext `$...$` is not supported and is not promised. The printed-size guard/widening (minimum printed text size, width growth) is deliberately not part of this slice — it needs an owner refuse-vs-widen choice; see issue #59.

The SVG audit is static: it rejects active content, external references, unsafe DTDs/entities, dangling local references, hidden-only output and empty output. It does not rasterize or certify visual semantics. The PDF audit checks non-white vector ink inside each figure’s probe and does not rely on `get_images()` alone. Telugu caption extraction can contain duplicated vowel signs/bases in PyMuPDF; the audit compares a base-letter skeleton and retains ASCII anchors. This is a targeted extraction heuristic, not a claim of universal OCR or accessibility certification.

## Policy matrix

- `strict`: raise specification, runtime, layout and output failures. Use this in CI and for release builds.
- `auto`: reject malformed/unsupported specifications; degrade valid inputs that fail at runtime/layout/output. This is the Markdown parser and book-builder default.
- `diagnostic`: degrade malformed/unsupported specifications too, but never print raw source or stderr to readers.
- `build_archival_book(..., raise_on_figure_diagnostics=True)`: fail if any chapter or final-stage diagnostic was produced, even when a fallback preserved content.

Reader-visible diagnostics contain only: `Figure unavailable. The remaining content is retained.` When a semantic list, table or summary exists, the diagnostic is hidden from readers but remains available to agents. Captions are preserved. `Fig-ID` and `Alt-Text` are not reader-facing prose; `Fig-ID` is retained as internal metadata and `Alt-Text` is passed to the PDF image for assistive technology.

## Source-aware visual critic and fail-closed gates

The original incident passed every gate that existed at the time: Typst
exited 0, fonts were embedded, and the Tier-1 ink-collision audit only
compared body words against figure rectangles — it could not see inside a
figure. The critic now has source, intent, and an explicit verdict, and
every layer fails closed:

- **Expected labels from source.** The Markdown parser records each
  figure's exact source labels (Fletcher node/edge labels, Vega-Lite
  titles/categories/values) on `ImageNode.expected_labels`. Typst
  pathifies SVG-internal labels when embedding, so those strings are not
  extractable as PDF text: they are verified instead by the renderer's
  label-lane geometry (overlap/fit is a render-time error), the
  source-vs-render fidelity check below, and the VLM/baseline gates which
  see pixels. Captions — which are real PDF text — are asserted with the
  proven Telugu-tolerant matcher against the centered figure box, and a
  missing caption is a `missing_label` error, not a silent pass.
- **Deterministic PDF geometry audit** (`vision_critic.audit_pdf_text_geometry`):
  page-edge/safety-margin violations, text escaping a figure container
  (area-fraction gated so contour-wrapped text does not false-positive),
  colliding text runs (both-axes ≥2pt, so Telugu bbox padding from
  complex-script extraction cannot fail the build), U+FFFD tofu, silent
  font substitution (e.g. Telugu set in DejaVu), WCAG 1.4.3/1.4.11
  contrast, blank/broken figures, and downscale illegibility at the
  configured DPI. Figure boxes are centered exactly the way `master.typ`
  places non-contour images, matching `audit_pdf_figures`; drawing rects
  are padded so axis-aligned strokes (zero-height bboxes in PyMuPDF)
  count as ink.
- **Figure fidelity** (`vision_critic.audit_figure_fidelity`): each
  non-contour inline-SVG figure is re-rendered from its editable source
  through the same Typst engine and SSIM-compared against its crop in the
  delivered PDF (error <0.90, warning <0.97). A label erased by a mask,
  clipped at embed time, or scaled out of its box makes the crop diverge
  from the source render even though no PDF text exists to inspect.
- **SVG mask audit** (`vision_critic.audit_svg_masks`): any opaque white
  fill smaller than the canvas is an `opaque_mask` error — the exact
  FIG-CANOV-01 signature of masks erasing connectors. A full-canvas white
  background is allowed.
- **Verdict plumbing.** `verdict_from_defects` maps defects to
  `pass`/`warn`/`fail`. `run_convergent_layout` folds error defects into
  the badness score, records an audit trail (including a SHA-256
  fingerprint of the VLM evidence), and reports
  `stop_reason="visual_defects_remain"` with `converged=False` instead of
  claiming a fixed point while error defects persist.
- **Full-resolution VLM packages.** The convergence engine now renders
  evidence at 300 DPI (not 108), builds a package per figure-bearing
  spread — not only "complex" spreads, because a single-figure spread was
  the incident blind spot — and carries editable source, expected labels,
  per-figure intents, native-resolution crops, and overlapping full-res
  tiles. The VLM judges the render against that intent, never pixels
  alone. Fingerprints are recorded for auditability.
- **Typst preflight** (`uape_layout.typst_preflight`): the pinned Typst
  has no `--strict`/deny-warnings flag and exits 0 on warnings, so the
  renderer uses `compile_with_warnings` and raises on any warning
  (unknown font family included). A font-coverage gate fails when any
  manifest codepoint has no covering font (tofu / silent substitution
  would otherwise ship). `typst-package-check` and `typst-lens --strict`
  are used when installed; their absence degrades to the local
  manifest/coverage checks and is recorded, never silently passed.
- **Visual regression** (`uape_layout.visual_regression`): dependency-free
  pixel diff + SSIM (global and local tiles) + 64-bit pHash against an
  approved baseline PDF. The verdict requires all gates to hold so a high
  global SSIM cannot mask a small defect; thresholds are documented
  starting points and must be calibrated on known-good/known-bad pairs.
  `run_prepress_qa_gate(..., visual_baseline_pdf=..., visual_critic=True)`
  wires both the critic and the baseline into the prepress gate.

`ChapterExecutionSummary.visual_defects` carries the defect list for every
chapter so batch builds can gate on it. QA reports never claim PDF/UA
certification: `verapdf_status` can be `tool_unavailable`, and a clean
`typst-lens` report is a layout preflight pass only.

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

## VCC-1.0.0 (vision critic hardening)

The critic's normative contract is `contracts/vision-critic-1.0.0.md`
(decision gate: `docs/adr-0006-vision-critic-hardening.md`), which
records the root cause of the FIG-CANOV-01 miss (no source/intent/
verdict channel, 108 dpi overviews, non-fatal warnings) and the current
14-kind taxonomy with per-class controls. Run the gate with
`python -m pytest tests/test_vision_critic_vcc.py tests/test_fig_canov_critic.py -q`.

## Regression commands

```bash
python -m pytest -q tests/test_rendering_harness.py tests/test_markdown_figures.py tests/test_vega_lite_rendering.py
python -m pytest -q
```

The focused suite covers SVG safety, Fletcher geometry/skip edges/label fit, Vega-Lite negative values and unsupported features, semantic and generic fallbacks, PDF probe/ink/caption/alt checks, cache corruption, asset failures, batch diagnostics, mixed-script card fonts, overflow and atomic output. The wheel test verifies installation outside the checkout; Linux hosts need Cairo development headers and `pkg-config` when PyCairo is built from source.
