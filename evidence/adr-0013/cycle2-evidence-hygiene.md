# STEM Cycle 2 — evidence hygiene and readiness

## Evidence levels and baseline

- Current repository tip checked before Cycle 2 edits: `46f5177dee23033a7c205abdb84aac334e178cf4` (`git rev-parse HEAD`).
- Baseline evidence status: **RECORDED; NOT-REVERIFIED; NOT CURRENT-TIP EVIDENCE**.
- Recorded suite result: **318 collected / 317 passed / 1 skipped**, bound to `arena/e2fdb779-uape @ c181903` (full commit hash not present in the run log); run timestamp `2026-12-18T10:34:18Z`. Source: `evidence/adr-0013/logs/baseline-suite.txt`; environment detail in `evidence/adr-0013/evidence-matrix.md`.
- The recorded skip is `tests/test_stage2_stem.py:212`, identified in `evidence/adr-0013/evidence-matrix.md` as the bwrap control; recorded environment says `bwrap=ABSENT`. Skip reason is therefore recorded as unavailable sandbox executable. This has not been independently reverified in Cycle 2.
- Do not cite the recorded count as a current-tip baseline or as VERIFIED-ON-TIP. A matching exact baseline cannot be collected because pytest and Typst are unavailable in the current execution environment.

## Tip-first state

The exact current tip was confirmed before Cycle 2 repository changes. No current-tip test count could be established. Therefore tip-first baseline confirmation is **BLOCKED**, and no baseline edits or renderer changes are permitted. This evidence note itself is documentation-only.

## Environment readiness checklist

| Requirement | Status | Evidence / reason |
|---|---|---|
| pytest | **READY in isolated temp venv; full baseline BLOCKED** | Pytest 8.4.2 provisioned outside the repository. Full collection from exact-tip archive reached 302 collected then stopped with two import errors because `cairo` is missing; Pycairo build failed because pkg-config/Cairo development files are absent. No full baseline result. |
| Typst | **READY in isolated temp venv at repository pin 0.15.2** | typst-py 0.15.2 installed outside the repository. Owner selected committed repository evidence as pin authority; directive's 0.15.1 assertion remains a discrepancy. |
| Warm package cache | **PARTIAL: lilaq dependency snapshot only** | Sparse Typst package registry snapshot at recorded Git commit is in `/tmp/uape-cycle2-typst-packages`; lilaq 0.6.0 compiled offline. Other package snapshots are not present. |
| Offline build path | **PARTIAL: lilaq fixture verified** | lilaq-only compile succeeded from local package snapshot with network unavailable to compiler. Full project build remains blocked by missing Pycairo/Cairo development tools. |
| FA fonts | **READY (repository inventory only)** | `fonts/manifest.json` and vendored font files are present. Font assurance was not run; this is not a claim that the font gate passed in this environment. |

System prerequisite installation was attempted with `sudo apt-get update`; Debian package hosts were unreachable under the sandbox's outbound-host restriction. No OS packages were installed. In particular, pkg-config and Cairo development headers/libraries remain unavailable, preventing Pycairo build and full-suite test collection.

No dependencies were installed into the repository or its declared environment. After owner authorization, pytest, Typst 0.15.2, the lilaq package snapshot, and the P-02/P-03 candidate packages were provisioned only in isolated temporary locations. Three limited smoke probes ran (P-01, P-02, P-03) as documented in `evidence/adr-0013/cycle2-probe-run-2026-12-19.md`; no repository dependency manifest was modified.
