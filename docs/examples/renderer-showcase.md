---
document_title: "UAPE Renderer and Capability Showcase"
language_mode: "en-IN"
document_id: "UAPE-TESTDATA-2026-12"
---

# UAPE Renderer and Capability Showcase

This document is **synthetic test data**. It exercises every figure fence that can render in this build, together with the prose, table, mathematics and assessment features of the *Universal Content Wrapping Protocol*.

## 1. Prose, inline styles and lists

A paragraph can mix **bold**, *italic*, `inline code` and a [labelled link](https://example.org/uape). Currency is written without opening a math span: \$100.

- Ingestion: Markdown is parsed into a typed intermediate representation.
- Figures: each fence is validated before a renderer runs.
- Layout: Typst places text and figures, then the output is checked.

1. Write the content.
2. Build the book.
3. Review the PDF.

**Note:** Telugu text is shaped with vendored fonts. ఓమ్ నియమం ప్రకారం విద్యుత్ ప్రవాహం వోల్టేజ్‌కు అనులోమానుపాతంలో ఉంటుంది.

## 2. Mathematics

Inline mathematics such as $E = mc^2$ and $\omega_0 = \sqrt{k/m}$ sits inside a sentence. A display equation stands on its own:

$$
\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
$$

A matrix and a sum:

$$
A = \begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}, \qquad \sum_{n=1}^{N} n = \frac{N(N+1)}{2}
$$

## 3. Tables and code

| Quantity | Symbol | Unit | Value |
| :--- | :---: | :--- | ---: |
| Voltage | V | volt | 12.0 |
| Current | I | ampere | 2.0 |
| Resistance | R | ohm | 6.0 |

A code block without a figure language stays as plain monospace text:

```python
def resistance(voltage, current):
    return voltage / current
```

## 4. Core renderers

### 4.1 Flow diagram (fletcher)

```fletcher
direction: LR
nodes:
  - id: A
    label: Markdown
  - id: B
    label: ధృవీకరణ
  - id: C
    label: Layout
  - id: D
    label: PDF
edges:
  - from: A
    to: B
    label: parse
  - from: B
    to: C
    label: typed IR
  - from: C
    to: D
    label: compile
```
Fig-ID: FIG-FLOW-01
Alt-Text: Markdown is validated, laid out and compiled to PDF
Caption: Figure 1: Flow diagram rendered by fletcher

### 4.2 Bar chart (vega-lite)

```vega-lite
{"$schema":"https://vega.github.io/schema/vega-lite/v5.json","width":280,"height":160,"data":{"values":[{"branch":"CSE","pass":86},{"branch":"ECE","pass":79},{"branch":"MECH","pass":72},{"branch":"CIVIL","pass":68}]},"mark":{"type":"bar"},"encoding":{"x":{"field":"branch","type":"nominal","title":"Branch"},"y":{"field":"pass","type":"quantitative","title":"Pass (%)"}}}
```
Fig-ID: FIG-BAR-01
Alt-Text: Pass percentage for four branches, highest for CSE
Caption: Figure 2: Bar chart rendered by vega-lite (illustrative values)

### 4.3 Data plot (python-stem)

Figure 3 below is a sandboxed matplotlib plot of a damped oscillator, drawn as vector art with its own legend and axis labels.

```python-stem
import numpy as np
import matplotlib.pyplot as plt

t = np.linspace(0, 8, 250)
y = np.exp(-0.35 * t) * np.cos(2.5 * t)
fig, ax = plt.subplots(figsize=(3.6, 2.3))
ax.plot(t, y, color="#0072B2", linewidth=2, label="Underdamped")
ax.plot(t, np.exp(-0.35 * t), "--", color="#D55E00", label="Envelope")
ax.set_xlabel("t (s)")
ax.set_ylabel("x(t)")
ax.set_title("Figure 3: Damped response")
ax.legend()
```

## 5. Stable plugin renderers

### 5.1 Circuit (schemdraw)

```schemdraw
title: Series RC loop
elements:
  - {ref: V1, type: source, label: 12 V, at: [0, 0], rotation: 90}
  - {ref: R1, type: resistor, label: 6 ohm, at: [0, 1], rotation: 0}
  - {ref: C1, type: capacitor, label: 10 uF, at: [1, 1], rotation: 270}
  - {ref: W1, type: line, at: [1, 0], rotation: 180}
```
Fig-ID: FIG-CIRCUIT-01
Alt-Text: A source, resistor and capacitor connected in one loop
Caption: Figure 4: Circuit rendered by schemdraw

### 5.2 Molecule (rdkit)

```rdkit
title: Aspirin
smiles: CC(=O)Oc1ccccc1C(=O)O
width: 240
height: 180
```
Fig-ID: FIG-CHEM-01
Alt-Text: Two-dimensional structure of aspirin
Caption: Figure 5: Molecular structure rendered by rdkit

### 5.3 Constrained layout (ortools, layout dialect)

```layout
title: Build stages
nodes:
  - {id: src, label: Source, width: 2, height: 1}
  - {id: ir, label: IR, width: 2, height: 1}
  - {id: fig, label: Figures, width: 2, height: 1}
  - {id: pdf, label: PDF, width: 2, height: 1}
edges:
  - {source: src, target: ir}
  - {source: ir, target: fig}
  - {source: fig, target: pdf}
constraints:
  - {type: rank, members: [src], rank: 0}
  - {type: rank, members: [ir], rank: 1}
  - {type: rank, members: [fig], rank: 2}
  - {type: rank, members: [pdf], rank: 3}
  - {type: non-overlap}
```
Fig-ID: FIG-LAYOUT-01
Alt-Text: Four build stages arranged in ranks
Caption: Figure 6: Ranked layout solved by ortools

### 5.4 Optimised placement (ortools, optimization dialect)

```optimization
title: Review dependencies
nodes:
  - {id: a, label: Draft, width: 1.6, fixed: [3, 6]}
  - {id: b, label: Check, width: 1.6, fixed: [3, 3]}
  - {id: c, label: Fix, width: 1.6, fixed: [0, 3]}
  - {id: d, label: Ship, width: 1.6, fixed: [3, 0]}
edges:
  - {source: a, target: b}
  - {source: b, target: c, style: dashed}
  - {source: b, target: d}
  - {source: c, target: d}
constraints:
  - {type: non-overlap}
solver: {name: cpsat, seed: 0, time_limit_s: 5, workers: 1}
```
Fig-ID: FIG-OPT-01
Alt-Text: Draft, check, fix and ship with their dependencies
Caption: Figure 7: Optimised placement solved by ortools

## 6. Arena preview renderers

These fences are experimental and are included here as test renderings.

### 6.1 Scientific plot (lilaq)

```lilaq
title: Growth comparison
x_label: n
y_label: operations
width: 320
height: 200
series:
  - label: linear
    kind: line
    points: [[1, 1], [2, 2], [3, 3], [4, 4], [5, 5]]
  - label: quadratic
    kind: scatter
    points: [[1, 1], [2, 4], [3, 9], [4, 16]]
```
Fig-ID: FIG-LILAQ-01
Alt-Text: Linear and quadratic growth for n from one to five
Caption: Figure 8: Line and scatter plot rendered by lilaq

### 6.2 Set overlap (venn)

```venn
title: Students by subject
sets:
  - {id: A, label: Maths, size: 40}
  - {id: B, label: Physics, size: 30}
  - {id: C, label: Chemistry, size: 25}
intersections: {AB: 12, AC: 8, BC: 6, ABC: 3}
```
Fig-ID: FIG-VENN-01
Alt-Text: Overlap of students taking maths, physics and chemistry
Caption: Figure 9: Three-set diagram rendered by venn

### 6.3 Premises (syllogism)

```syllogism
title: Premises
premises:
  - All squares are rectangles.
  - All rectangles are parallelograms.
terms: [squares, rectangles, parallelograms]
```
Fig-ID: FIG-SYL-01
Alt-Text: Two premises linking squares, rectangles and parallelograms
Caption: Figure 10: Premise diagram rendered by syllogism

### 6.4 Pattern matrix

```pattern-matrix
title: Shape pattern
rows: [Row 1, Row 2, Row 3]
columns: [P, Q, R]
cells:
  - ["●", "○", "◆"]
  - ["○", "◆", "●"]
  - ["◆", "●", "○"]
```
Fig-ID: FIG-MATRIX-01
Alt-Text: A three by three rotating shape pattern
Caption: Figure 11: Matrix rendered by pattern-matrix

### 6.5 Geometry (shapely)

```geometry
title: Buffer and intersection
units: cm
primitives:
  - {id: sq, kind: polygon, wkt: "POLYGON ((0 0, 6 0, 6 4, 0 4, 0 0))", label: Plate}
  - {id: tri, kind: polygon, wkt: "POLYGON ((4 1, 10 2, 5 7, 4 1))", label: Wedge}
  - {id: rod, kind: line, wkt: "LINESTRING (0 6, 3 7)", label: Rod}
operations:
  - {op: intersection, inputs: [sq, tri], as: overlap}
  - {op: buffer, inputs: [rod], distance: 0.4, as: halo}
```
Fig-ID: FIG-GEOM-01
Alt-Text: A plate and wedge with their overlap, and a buffered rod
Caption: Figure 12: Geometry computed by shapely

## 7. Assessment

Two short questions close the document.

[Q1.] A 12 V battery drives 2 A through a lamp. Its resistance is:

- A) $3\,\Omega$
- B) $6\,\Omega$
- C) $12\,\Omega$
- D) $24\,\Omega$

Ans: B

By Ohm's law, $R = \frac{V}{I} = \frac{12}{2} = 6\,\Omega$.

[Q2.] Which sum equals $\sum_{n=1}^{4} n$?

- A) 6
- B) 10
- C) 16
- D) 24

Ans: B

## 8. Links

[UAPE repository](https://github.com/kvrstudies-droid/UAPE)

[Example community page](https://example.org/community)
