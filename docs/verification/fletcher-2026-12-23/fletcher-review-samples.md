---
document_title: "Fletcher Review Samples"
language_mode: "en-IN"
document_id: "UAPE-FLETCHER-REVIEW"
---

# Fletcher Review Samples

Sample diagrams drawn by the UAPE `fletcher` renderer. Judge each one: is it readable, and is every label clearly tied to its arrow?

## 1. Simple process

A straight flow with labelled steps.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Voltage and current"}
  - {id: B, label: "Apply Ohm's law"}
  - {id: C, label: "Resistance"}
edges:
  - {from: A, to: B, label: "V, I"}
  - {from: B, to: C, label: "R = V/I"}
```
Fig-ID: FIG-REV-01
Alt-Text: Simple process
Caption: Figure 1: Simple process

## 2. Branch and merge

A decision that splits and joins again.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Read the question"}
  - {id: B, label: "Numerical"}
  - {id: C, label: "Theory"}
  - {id: D, label: "Write the answer"}
edges:
  - {from: A, to: B, label: "has data"}
  - {from: A, to: C, label: "no data"}
  - {from: B, to: D, label: "calculate"}
  - {from: C, to: D, label: "explain"}
```
Fig-ID: FIG-REV-02
Alt-Text: Branch and merge
Caption: Figure 2: Branch and merge

## 3. One step to four

Before the fix, these labels were stacked away from their arrows.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Energy source"}
  - {id: B, label: "Heat"}
  - {id: C, label: "Light"}
  - {id: D, label: "Sound"}
  - {id: E, label: "Motion"}
edges:
  - {from: A, to: B, label: "heater"}
  - {from: A, to: C, label: "bulb"}
  - {from: A, to: D, label: "speaker"}
  - {from: A, to: E, label: "motor"}
```
Fig-ID: FIG-REV-03
Alt-Text: One step to four
Caption: Figure 3: One step to four

## 4. Arrows that skip a step

Before the fix, graphs like this were often refused.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Sunlight"}
  - {id: B, label: "Leaf"}
  - {id: C, label: "Glucose"}
  - {id: D, label: "Plant growth"}
  - {id: E, label: "Oxygen"}
  - {id: F, label: "Animals"}
edges:
  - {from: A, to: B}
  - {from: B, to: C}
  - {from: B, to: E}
  - {from: C, to: D}
  - {from: A, to: D, label: "warmth"}
  - {from: C, to: F, label: "food"}
  - {from: E, to: F, label: "breathing"}
```
Fig-ID: FIG-REV-04
Alt-Text: Arrows that skip a step
Caption: Figure 4: Arrows that skip a step

## 5. Telugu labels

Telugu text in boxes and on arrows.

```fletcher
direction: LR
nodes:
  - {id: A, label: "విద్యుత్ ప్రవాహం"}
  - {id: B, label: "నిరోధం"}
  - {id: C, label: "ఉష్ణం"}
  - {id: D, label: "కాంతి"}
edges:
  - {from: A, to: B, label: "వాహకం"}
  - {from: B, to: C, label: "వేడి"}
  - {from: B, to: D, label: "వెలుగు"}
  - {from: A, to: D, label: "నేరుగా"}
```
Fig-ID: FIG-REV-05
Alt-Text: Telugu labels
Caption: Figure 5: Telugu labels

## 6. Dense diagram

Eight boxes with many connections: the hard case.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Step 1"}
  - {id: B, label: "Step 2"}
  - {id: C, label: "Step 3"}
  - {id: D, label: "Step 4"}
  - {id: E, label: "Step 5"}
  - {id: F, label: "Step 6"}
  - {id: G, label: "Step 7"}
  - {id: H, label: "Step 8"}
edges:
  - {from: A, to: B}
  - {from: A, to: C}
  - {from: B, to: D}
  - {from: C, to: D}
  - {from: A, to: E}
  - {from: D, to: F}
  - {from: E, to: F}
  - {from: B, to: G}
  - {from: F, to: H}
  - {from: G, to: H}
```
Fig-ID: FIG-REV-06
Alt-Text: Dense diagram
Caption: Figure 6: Dense diagram

## 7. Seven-step chain

A medium chain.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Stage 1"}
  - {id: B, label: "Stage 2"}
  - {id: C, label: "Stage 3"}
  - {id: D, label: "Stage 4"}
  - {id: E, label: "Stage 5"}
  - {id: F, label: "Stage 6"}
  - {id: G, label: "Stage 7"}
edges:
  - {from: A, to: B}
  - {from: B, to: C}
  - {from: C, to: D}
  - {from: D, to: E}
  - {from: E, to: F}
  - {from: F, to: G}
```
Fig-ID: FIG-REV-07
Alt-Text: Seven-step chain
Caption: Figure 7: Seven-step chain

## 8. Thirteen-step chain

The longest straight chain that renders. Note how small the text is.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Stage 1"}
  - {id: B, label: "Stage 2"}
  - {id: C, label: "Stage 3"}
  - {id: D, label: "Stage 4"}
  - {id: E, label: "Stage 5"}
  - {id: F, label: "Stage 6"}
  - {id: G, label: "Stage 7"}
  - {id: H, label: "Stage 8"}
  - {id: I, label: "Stage 9"}
  - {id: J, label: "Stage 10"}
  - {id: K, label: "Stage 11"}
  - {id: L, label: "Stage 12"}
  - {id: M, label: "Stage 13"}
edges:
  - {from: A, to: B}
  - {from: B, to: C}
  - {from: C, to: D}
  - {from: D, to: E}
  - {from: E, to: F}
  - {from: F, to: G}
  - {from: G, to: H}
  - {from: H, to: I}
  - {from: I, to: J}
  - {from: J, to: K}
  - {from: K, to: L}
  - {from: L, to: M}
```
Fig-ID: FIG-REV-08
Alt-Text: Thirteen-step chain
Caption: Figure 8: Thirteen-step chain

## 9. Fourteen-step chain

One step too long. This one is refused, and you see what a reader would get.

```fletcher
direction: LR
nodes:
  - {id: A, label: "Stage 1"}
  - {id: B, label: "Stage 2"}
  - {id: C, label: "Stage 3"}
  - {id: D, label: "Stage 4"}
  - {id: E, label: "Stage 5"}
  - {id: F, label: "Stage 6"}
  - {id: G, label: "Stage 7"}
  - {id: H, label: "Stage 8"}
  - {id: I, label: "Stage 9"}
  - {id: J, label: "Stage 10"}
  - {id: K, label: "Stage 11"}
  - {id: L, label: "Stage 12"}
  - {id: M, label: "Stage 13"}
  - {id: N, label: "Stage 14"}
edges:
  - {from: A, to: B}
  - {from: B, to: C}
  - {from: C, to: D}
  - {from: D, to: E}
  - {from: E, to: F}
  - {from: F, to: G}
  - {from: G, to: H}
  - {from: H, to: I}
  - {from: I, to: J}
  - {from: J, to: K}
  - {from: K, to: L}
  - {from: L, to: M}
  - {from: M, to: N}
```
Fig-ID: FIG-REV-09
Alt-Text: Fourteen-step chain
Caption: Figure 9: Fourteen-step chain

