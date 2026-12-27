---
name: color-engine
description: Design and enforce a deterministic automatic colour engine for a Python + Typst publishing pipeline — sRGB interchange, OKLCH generation, CIEDE2000/WCAG audit, CVD simulation, frozen presets, byte-identical defaults — with falsifiable gates instead of taste.
---

# Skill: color-engine

Reusable method used to produce ADR-0015 + CE-1.0.0 (UAPE). Use whenever a
document pipeline must *generate* colours automatically (themes, chart
palettes) and *prove* they are legible, colourblind-separable,
grayscale-safe and reproducible — evidence rather than taste. This is an
assurance contract, not a palette picker.

## Inputs (all required; stop and name gaps if missing)

1. **Inventory every existing colour site** (grep hex/RGB/`rgb(`/palette/
   contrast across `.py`, `.typ`, Studio code). Duplicated formulas are
   the usual finding — count implementations of ΔE and contrast first.
2. **The output constraints that actually bind:** PDF standard +
   colourspace allowlist (e.g. PDF/A-2u `DeviceRGB/ICCBased/DeviceGray`),
   pinned Typst/compiler version and its probe-verified limits
   (e.g. `cmyk()`+PDF/A failing on the pin), sandbox import rules.
3. **Real user stories** with failure modes: B/W photocopying,
   colourblind readers, adjacent-figure clashes, non-technical operators.
4. **Existing audit inputs** (dominant-colour telemetry, contrast gates
   already enforced) — consume, never fork.
5. Stop conditions: unknowable output profile · no deterministic seam
   into the template · a required colour space the pinned renderer
   cannot emit · no way to freeze/verify generated values.

## Decision matrix (weighted; score every option, highest wins)

Dimensions used in ADR-0015 (weights sum 100): determinism/offline (18) ·
hood integration (18) · accessibility guarantees (16) · dependency/
license weight (14) · print/PDF-A compatibility (12) · generation
quality (12) · reversibility (10).  Always include as candidates:
status-quo scatter · the biggest external colour library · renderer-
native colour functions only · plotting-library colormaps only · a new
in-hood engine · an AI/external service picking colours.  The external
options usually win on raw capability and lose on determinism — say so
explicitly, with the freeze argument ("capability we cannot freeze is
capability we cannot ship").

## Core architecture (the pattern, independent of stack)

| Concern | Rule |
|---|---|
| Interchange | One canonical form every consumer speaks (here: sRGB `#RRGGBB`) |
| Generation space | Perceptually uniform (OKLCH); never serialised into output |
| Audit space | The standard your critics already trust (CIELAB + CIEDE2000, WCAG 2.2) |
| Gamut | Chroma-reduction at constant L/H; channel clipping only in audit paths |
| CVD | Published simulation matrices (Machado); optimise worst-case ΔE over normal + the common deficiencies; report the rest |
| Contrast | Normative gate your repo already enforces; design target with margin (AA gate, AAA target for ink) |
| Sequential | Strictly monotonic luminance (grayscale = photocopy proof) |
| Frozen presets | Legacy values byte-for-byte; colour change ⇒ new preset name (cache-key discipline) |
| Template tokens | Optional `sys.inputs` JSON, legacy literals as fallback ⇒ default render byte-identical (prove by SHA-256 probe) |
| Dependencies | Stdlib-closed-form transforms beat a heavy colour library when determinism is the product; AST-test the import set |

## Method

1. Audit-state table first (file:symbol evidence, measured legacy
   shortfalls printed honestly — frozen does not mean faultless).
2. Parity-prove any replacement formula against the implementation it
   replaces (extract verbatim, seeded vectors, max-diff reported)
   *before* delegating call sites.
3. Hand-derive at least one known answer per formula family
   (achromatic CIEDE2000, WCAG greys, Ottosson OKLab red); never assert a
   remembered table value you cannot re-derive — development caught one
   such value in ADR-0015.
4. Generate → measure → freeze: run the generator, publish the metrics
   (ΔE floors per vision, min contrast, grayscale monotonicity), freeze
   hex literals, parity-test regeneration.
5. Wire seams one at a time, each default-compatible, each with a
   negative control (invalid hex fails closed; fallback re-render
   forwards tokens; duplicate-pair advisory never patches).
6. Ship an evidence bundle (report + labelled swatches + metrics JSON)
   regenerable by a `--check` script; swatches carry text labels —
   never colour alone, even in evidence.
7. Record follow-up triggers with owners-by-condition (Studio wiring,
   body-text tokens pending a conditional-`set` probe, CMYK pending an
   upstream profile path, APCA pending WCAG 3 normativity).

## Acceptance gates (all MUST pass)

```bash
PYTHONPATH=src:. .venv/bin/python -m uape_layout.color_engine check   # exit 0
PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_color_engine.py -q
PYTHONPATH=src:. .venv/bin/python scripts/color_engine_report.py --check
# byte-identity probe: default render (no tokens) == base-template SHA-256;
# themed render differs and carries the token colour in PDF strokes.
```

## Anti-patterns (each seen in the wild)

- Two WCAG implementations drifting apart (one per module).
- Magic ΔE bands inline in a critic instead of named constants.
- `oklch()` in the template but hex in Python issuing the audit —
  two truths, drifting silently.
- Emitting `cmyk()` because the template supports it while the pinned
  PDF/A exporter cannot carry a profile.
- Unfrozen generated palettes: "automatic" colours that change when a
  dependency upgrades, invalidating every stem cache and baseline.
- Asserting published colour-table values from memory instead of
  hand-derived known answers.
