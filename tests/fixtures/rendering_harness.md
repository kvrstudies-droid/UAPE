# Cross-renderer figure harness

```fletcher
direction: LR
nodes:
  - id: A
    label: Start
  - id: B
    label: Upper
  - id: C
    label: Lower
  - id: D
    label: Finish
edges:
  - from: A
    to: B
    label: branch
  - from: A
    to: C
    label: branch
  - from: B
    to: D
    label: join
  - from: C
    to: D
    label: join
```
Fig-ID: HARNESS-FLETCHER-01
Alt-Text: Start branches to Upper and Lower, then joins at Finish.
Caption: Figure 1: Branch and join

```vega-lite
{
  "width": 240,
  "height": 150,
  "data": {"values": [{"period": "A", "growth": 7.4}, {"period": "B", "growth": -2}]},
  "mark": {"type": "bar", "cornerRadiusTopLeft": 3, "cornerRadiusTopRight": 3},
  "encoding": {
    "x": {"field": "period", "type": "nominal", "title": "Period"},
    "y": {"field": "growth", "type": "quantitative", "title": "Growth"}
  }
}
```
Fig-ID: HARNESS-VEGA-01
Alt-Text: Period A has growth 7.4; period B has growth minus 2.
Caption: Figure 2: Positive and negative values
