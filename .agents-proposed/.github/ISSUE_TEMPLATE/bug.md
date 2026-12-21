---
name: Bug Report
about: Reproducible defect anchored to a failing regression test
title: "[bug] "
labels: ["type:bug", "status:needs-triage", "tier:1-bounded"]
---

## Reproduction Steps
1. `<exact command / input>`

## Expected vs Actual
- Expected: `<...>`
- Actual (verbatim output / exit code): `<...>`

## Environment
- Runtime / OS / Archetype: `<e.g., Python 3.12 / Linux / A2 Cloud Dev Container / A3 Sandbox>`
- Commit SHA: `<sha>`

## Acceptance Criterion (Regression Test)
- [ ] Failing test reproduces this bug before the fix, and passes after (`tdd` + `systematic-debugging`).
