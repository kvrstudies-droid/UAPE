# CI strict-external QA gate failure on figure-bearing end-to-end books — pre-existing, root cause unverified in sandbox

**Date:** 2026-12-19
**Status:** BLOCKED — root cause not verifiable from this sandbox (GitHub Actions
log/artifact hosts unreachable). Smallest next action recorded below.
**Onset:** PR #12 (`2c2681b` "Renderer admission Phases 0-9"), NOT this mission.

## OBSERVED facts (command / file:line / exit)

1. **The failing step is `Run all six stages and wheel test (strict external tools required)`
   in the Six-Stage Verification Gate.** `gh run view <id> --json jobs` shows this step
   failing in every branch run (50539626953, 50538967538, 50540679208, 50541150224,
   50541989755, 50542421129, 50542521322, 50542551766 ...), exit code 1.
2. **It is NOT a regression from this mission's baseline (321 rule satisfied).**
   The same step fails at the branch base `7e8f7c4` (and at `2c2681b`, PR #12 head).
   Local reproduction at `7e8f7c4` (clean worktree, same venv): identical
   `test_full_stage1_to_stage6_end_to_end_book_build` failure.
3. **Onset is the PR #12 merge.** `gh run list --branch main`: run 50515857644
   (2026-12-18, headSha `1bb5316` = PR #11 merge) = SUCCESS; run 50528702111
   (PR #12 merge `d750b12`) = FAILURE; every main run since = FAILURE.
   The strict QA test and `qa_gate.py` were last touched at `1bb5316`
   (`git log --oneline -- tests/test_stage6_batch.py qa_gate.py`) — PR #12 did not
   change them (`git diff --stat 1bb5316 7e8f7c4 -- batch_orchestrator.py qa_gate.py
   src/uape_layout/font_assurance.py tests/test_stage6_batch.py` = empty for those
   paths; PR #12 touched `ast_guard.py, figure_ir.py, markdown_figures.py,
   markdown_parser.py, plugin_pipeline.py, renderer_registry.py`).
   ⇒ PR #12's figure-pipeline changes altered the figure-bearing book build such
   that the **strict-only** QA checks started failing in CI.
4. **The failing assertion** (identifiable locally under `UAPE_REQUIRE_STRICT_TOOLS=1`):
   `tests/test_stage6_batch.py:234` `assert strict.passed is True` inside
   `test_full_stage1_to_stage6_end_to_end_book_build`. The assertion message now
   carries the QA issues verbatim (improved in this branch, commit `c51e319`).
5. **Local strict-mode failure mechanism is environmental** (not the CI mechanism):
   `issues == ["Mandatory external tool 'pdffonts' not found on PATH.",
   "Mandatory external tool 'verapdf' not found on PATH."]`, `verapdf_status=tool_unavailable`.
   Full suite under `UAPE_REQUIRE_STRICT_TOOLS=1` locally: 1 failed (this test),
   379 passed, 2 skipped. Without the env var: 380 passed, 2 skipped.
6. **CI has both tools**: `.github/workflows/ci.yml` `Install official veraPDF 1.30.3`
   (verified `verapdf --version` exit 0 in the step log) and `Install poppler-utils
   (pdffonts CLI)` (verified `pdffonts -v`). `UAPE_VERAPDF_PROVENANCE` is set at
   workflow level and `_verapdf_provenance()` (qa_gate.py:19-22) echoes it verbatim.
7. **The strict-only delta vs the passing non-strict gate** (`qa_gate.py:255-281`):
   `pdffonts` CLI rows (tail-anchored regex, robust to column shifts —
   qa_gate.py:137-155) and `verapdf --flavour 2u --format text`
   (compliance detected via `isCompliant="true"` / `PASS` marker — the same
   parser passed on main at `1bb5316`, so the marker contract itself is intact).
8. **The book PDF itself carries intact PDF/A-2u markers** (local build of the same
   test book, `--basetemp=/tmp/keepbook`): `pdfaid:part>2`, `pdfaid:conformance>U`,
   `GTS_PDFA1` OutputIntent, XMP present (39 405 bytes). Fonts =
   subsetted Type0/Identity-H Libertinus + NewCMMath, all embedded per pymupdf audit
   (the non-strict gate asserts fonts embedded + ToUnicode on the same PDF and passes).
9. **GitHub's log and artifact hosts are unreachable from this sandbox** (egress
   allowlist): `gh run view --log`, `gh api .../jobs/{id}/logs` and
   `gh run download <id> --name pytest-full-log` all fail with
   `results-receiver.actions.githubusercontent.com ... EOF` /
   `productionresultssa11.blob.core.windows.net ... EOF` (retried ≥ 8 times).
   `pypi.org` has no veraPDF distribution; `software.verapdf.org` / Maven are
   unreachable, so veraPDF cannot be run locally to reproduce the CI verdict.

## Consequence

The **CI sub-cause** (which strict check fails with the tools present: veraPDF
2u verdict on the figure-bearing book, or a pdffonts exit anomaly) is
**UNVERIFIED** and must not be guessed. The failure is a **pre-existing PR #12-era
defect on the strict-external QA path for figure-bearing end-to-end books**, not a
regression introduced by this mission's baseline work (branch base reproduces it).

## Smallest next action (owner: repo maintainer with normal network)

1. Open the failing run's log in the GitHub Actions UI (or run
   `gh run view 50542551766 --log` outside the sandbox) and read the
   `test_full_stage1_to_stage6_end_to_end_book_build` assertion message — this
   branch's improved assertion prints `strict.issues` verbatim.
2. If `issues` contains `veraPDF 2u validation failed: ...` → fix the figure
   pipeline's PDF/A-2u contribution (PR #12's `figure_ir`/`markdown_figures`
   embedding path) — likely a PDF/A-2u structural rule violation in the embedded
   figure graphics. If it contains `pdffonts CLI returned non-zero` → investigate
   the poppler invocation on the runner.
3. Re-run the Six-Stage Verification Gate; the diagnostic channels added on this
   branch (failure excerpt in the assertion message, `::error::` annotations,
   `pytest-full-log` artifact upload, diagnostic check-run attempt) will keep the
   failure observable even while the log receiver is down.

## Correction C-CI1a (2026-12-19) — run 50543089426 was NOT CI-1

Triage of the red check marks (per review request) found that the most recent
red runs failed with *"This run likely failed because of a workflow file
issue"* — zero jobs ran (OBSERVED: `gh api .../actions/runs/<id>/jobs` →
`total_count: 0` for 50542421129, 50542521322, 50542551766, 50543089426,
50598632353; jobs=1 for 50541989755). Two parse breakers were introduced by
the CI-diagnostic work in THIS mission (not CI-1):

1. commit `bc1246d` inserted a **duplicate top-level `permissions:` key** (the
   workflow already had `permissions: contents: read` after `on:`; GitHub's
   workflow parser rejects duplicate mapping keys — pyyaml silently accepts
   them, which is why local validation missed it). First broken run:
   50542421129 (jobs=0; parent run 50541989755 had jobs=1).
2. commit `45673c5` additionally placed a zero-indent multiline `python3 -c`
   block inside the `run: |` literal scalar.

Both are fixed by the current commit: the two `permissions:` blocks are merged
into one (`contents: read` + `statuses: write` + `checks: write`), the
diagnostic is single-line shell + `jq`, and a duplicate-key-aware YAML check
passes. All runs that DID execute jobs (50538967538 … 50541989755) fail only
in the strict-external QA step = CI-1. Repository triage fact: the repo has
exactly **one** workflow (`.github/workflows/ci.yml`, "Six-Stage Verification
Gate"), so "several red workflows" in the Actions list = several red runs of
one workflow — one root cause wearing several badges (plus the two
workflow-file parse failures above, which ran no jobs at all).

## Correction C-CI1b (2026-12-19) — root cause read; prior attribution was WRONG

The `-e` abort fix (commit `1e14874`) made the failure-path report block run for
the first time. Its diagnostic check-run (`pytest-failure-diagnostic` on
`1e14874`, readable via the checks API) contains the full failure set —
**exactly one failing test**:

    E    File "/work/render_job.py", line 17, in <module>
    E      import schemdraw
    E   ModuleNotFoundError: No module named 'schemdraw'
    FAILED tests/test_plugin_renderers.py::test_label_injection_is_inert

**Root cause: CI's "Install Python dependencies" step installed only `.[dev]`**
— no renderer extras. All schemdraw tests skip-guard
(`skipif not HAS_SCHEMDRAW`) except the label-injection *security* test
(tests/test_plugin_renderers.py:184), which is rightly unguarded now that
schemdraw is a promoted stable-plugin.

**The prior attribution (strict-external QA on the figure-bearing book /
veraPDF PDF/A-2u) was wrong.** The strict book test PASSES in CI — the strict
block runs there with real veraPDF 1.30.3 + pdffonts and does not appear in
the failure set. The local `UAPE_REQUIRE_STRICT_TOOLS=1` failure (tools absent
from the sandbox) is a different, environmental failure mode and misled the
attribution; the base-commit reproduction reproduced that local mode, not the
CI failure. OBSERVED facts that survive the correction: onset at the PR #12
merge (50528702111) — exactly when `tests/test_plugin_renderers.py` was added
— green at `1bb5316` (before the file existed), one workflow, one failing
step, B6/sandbox gate green.

**Fix:** the install step now installs
`.[dev,circuits,chem,arena-geometry,arena-optimization]` and hard-asserts
`schemdraw, rdkit, shapely, ortools` are importable (promoted renderers are
tested in CI, not skipped). Root cause read from the run log-equivalent
(check-run payload), decision-tree branch: "workflow config issue — install
what the step needs".
