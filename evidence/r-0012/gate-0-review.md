# Gate 0 review — inspection of committed report and raw logs

Date: 2026-12-18 · Reviewer: builder session on `arena/e2fdb779-uape` (working branch
assigned by Arena; status active). Method: read the committed files; no rerun of the suite
(per brief item 9 — builder raw report present and verifying).

## 1. Committed artifacts inspected (actual files, not memory)

| File (git ls-files) | Inspection result |
|---|---|
| `evidence/r-0012/gate-0-report.md` | present, committed at `f8f35a7` |
| `evidence/r-0012/logs/suite-run3.txt` | present — raw tail of acceptance run |
| `evidence/r-0012/logs/suite-run1.txt` | present — cold-run history retained |
| `evidence/r-0012/logs/suite-run2.txt` | present — intermediate run retained |
| `evidence/r-0012/logs/pip-list-freeze.txt` | present |
| `evidence/r-0012/logs/manifest-diff.txt` | present (0 lines) |
| `evidence/r-0012/logs/env-identity.txt`, `native-build-pins.txt`, `typst-registry-mirror-pin.txt` | present |

## 2. Final-run confirmation (brief item 5)

Raw content of `logs/suite-run3.txt`:

```
317 passed, 1 skipped in 72.66s (0:01:12)
ELAPSED=73s
```

Confirmed: **317 passed, 1 skipped, 0 failed, 0 xfailed, 72.66 seconds** (pytest-reported
elapsed 72.66 s; shell SECONDS 73 s — both recorded). Full run history retained:
run1 = 24 failed / 293 passed / 1 skipped / 44.18 s (cold typst + pip caches);
run2 = 3 failed / 314 passed / 1 skipped / 51.21 s (typst cache warm);
run3 = acceptance.

**Skip identity:** the single non-pass is `tests/test_stage2_stem.py:212` — the bwrap
control, message: "bwrap/prlimit not provisioned on this host (environment-conditional,
not a product defect: CI provisions bubblewrap and runs this test with
UAPE_REQUIRE_STRICT_TOOLS=1 …)" — verified by executing that file with `-rs`
(7 passed, 1 skipped) and by reading the skip block at lines 205–218.

## 3. Evidence classification (brief item 3)

- The suite **result** = **PROBED in the builder sandbox** (one recorded execution of the
  full suite in this workspace, 2026-12-18). It is not a cross-sandbox verified claim.
- The **report/log contents** above = inspected in the actual committed files (this
  review); where this review states a file fact, it is file-inspected.
- Package-version equality (manifest vs live env, equal SHA-256 `095e5575…`) = version
  constraint match only — **not** artifact identity and **not** reproducible builds.
- No validator/compile claims are made here (ADR-0010 amendment equivalences apply).

## 4. Rerun decision (brief item 9)

No suite rerun performed for this review: builder raw report is present and verifies.
A rerun is reserved for (a) final post-change verification after an *approved* change, or
(b) builder evidence failing review. It did not fail review.

## 5. One correction carried forward

This review found two counting errors in `gate-0-report.md` §5 (written from memory of a
prior loop): the file `evidence/adr-0010/logs/prechange-hashes.txt` has **15 rows / 14
unique paths**, not "14 entries", and **12 present unique paths match**, not "11".
Resolution table: `baseline-hash-reconciliation.md` (this supersedes §5's counts only;
the report is otherwise unchanged — no historical log was rewritten).
