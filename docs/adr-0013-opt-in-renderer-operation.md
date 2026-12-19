# ADR-0013 opt-in renderer operation (implementation preview)

This is the operating note for the bounded opt-in renderer work. It does not activate `contracts/stem-figure-1.0.0-DRAFT.md` and does not change the default figure set.

## Optional install groups

Install only the feature actually used:

```bash
python -m pip install '.[stem-electrical]' # schemdraw 0.23
python -m pip install '.[stem-chemistry]'  # rdkit 2026.9.3
python -m pip install '.[stem]'            # both
```

Lilaq is a pinned Typst Universe package, not a Python wheel. Provision the package closure offline into a local package root and set `UAPE_TYPST_PACKAGE_PATH` to that root. `batch_orchestrator.STEM_UNIVERSE_PACKAGES` is a separate opt-in list; pass it explicitly to `vendor_typst_packages`, together with `DEFAULT_UNIVERSE_PACKAGES`, to prepare a complete build root. The renderer refuses to fetch Lilaq from the network when the local pin is missing.

## Markdown figure declarations

`schemdraw` accepts only declarative YAML and a small component allowlist (not Python). `rdkit` accepts one SMILES line. `lilaq` accepts a data-only YAML line/scatter schema. All three require exact slot dimensions and authored alt text:

````markdown
```lilaq
title: Sample measurements
xlabel: Time (s)
ylabel: Temperature (C)
series:
  - label: Trial A
    kind: line
    x: [0, 1, 2]
    y: [20, 22, 25]
```
Fig-ID: PLOT-001
Alt-Text: Trial A temperature rises from 20 to 25 degrees Celsius over two seconds.
Caption: Trial A temperature series
Slot-Width-pt: 300
Slot-Height-pt: 180
````

For circuits, use fence info `schemdraw` with `elements` entries containing only `type` and optional plain-text `label`, plus optional direction `right`/`down`. Accepted component types are resistor, capacitor, inductor, battery, source_v, diode, led, ground, lamp, switch, and line. For chemistry use fence info `rdkit` and a single valid SMILES string. Do not include custom scripts or arbitrary Typst/Python in these fences.

The exact width/height describe the reserved figure slot. A renderer failure with both dimensions present produces a red, reader-visible **FIGURE PENDING — MANUAL INSERTION · ID** box at that declared size, retains the authored alt in the diagnostic record, and emits a structured diagnostic. The document/build is degraded; consuming deployments must gate it on `BookBuildResult.degraded` or set `raise_on_figure_diagnostics=True`. No slot dimensions means malformed input and fails closed rather than guessing.

## Validation state and release limit

- Verified in the temporary isolated Python 3.11 environment: approved renderer unit probes and target Markdown/Typst figure tests. Evidence must be refreshed on the commit where this implementation is proposed.
- The full repository baseline remains **UNVERIFIED** because Pycairo could not be imported during collection; Debian package endpoints were unreachable. Exact requirements/trigger are in `docs/adr-0013-cairo-prerequisite-proposal.md`.
- Therefore this work is not a releasable deployment yet. Do not make production/release claims, publish a wheel, or activate the draft figure contract until Cairo/Pycairo prerequisites are provisioned and the exact-tip full suite, PDF/accessibility structure, font, deterministic-output, and artifact-promotion gates pass.
