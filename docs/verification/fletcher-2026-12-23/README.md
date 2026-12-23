# Fletcher verification, 2026-12-23

`fletcher-verification.pdf` covers the upstream Typst library (Fletcher 0.6.0)
and, separately, UAPE's built-in `fletcher` fence.

`data/` holds the inputs, results and scripts. The scripts are a record, not a
maintained tool: they hard-code `/tmp/fl`, which held a clone of
`Jollywatt/typst-fletcher` at `v0.6.0` (`src/`) and the Typst packages
fletcher 0.6.0, cetz 0.5.3, oxifmt 1.0.0 and tidy 0.4.3 (`pk/packages/`).
