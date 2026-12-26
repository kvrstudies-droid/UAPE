# Fletcher verification, 2026-12-23

`fletcher-verification.pdf` covers the upstream Typst library (Fletcher 0.6.0)
and, separately, UAPE's built-in `fletcher` fence.

`data/` holds the inputs, results and scripts. The scripts are a record, not a
maintained tool. They default to `/tmp/fl`, which held a clone of
`Jollywatt/typst-fletcher` at `v0.6.0` (`src/`) and the Typst packages
fletcher 0.6.0, cetz 0.5.3, oxifmt 1.0.0 and tidy 0.4.3 (`pk/packages/`).
Set `FL_ROOT` to relocate that tree, and `UAPE_REPO_ROOT` for `build.py`'s
repository/fonts/output paths — no path is hard-coded any more (#53 cleanup,
2026-12-26). Defaults preserve the original record layout.
