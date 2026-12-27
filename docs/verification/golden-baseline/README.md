# Golden baseline — default-path parse bytes (R2)

Pins the **default parse path** output of `parse_markdown_to_ir(...)` (i.e.
`ade_typed=False`) as byte-exact evidence, per the R2 residual of finding F3
([#78](https://github.com/kvrstudies-droid/UAPE/issues/78) §A/§C) and the
Phase 3 exit gate "golden-baseline byte-identity drift test" (developer
instructions §3).

## Why this exists

`tests/test_design_engine_phase2.py::test_default_path_byte_identity`
compares the default path against `ade_typed=False` **within the same code**;
both operands move together, so a drift introduced into the *shared* parse
path is invisible to it. The strongest form of the control — required by R2 —
pins bytes produced by the **pre-`b4cedc9` parser** (the merge base of PR #77,
i.e. the last pre-ADE state of `main`) and fails closed if the current parser
ever diverges from them.

## What is pinned

Corpus: 4 fixtures defined in `capture_default_path_baseline.py::CORPUS`
(single source of truth, imported by the drift test):

| Fixture | lang | Blocks | Exercises |
| --- | --- | --- | --- |
| `f01_kitchen_sink_ade` | en | 11 | verbatim F3 fixture: `$$…$$` math, fenced code, `[Q1.]` MCQ, `**Note:**` callout, `Source:`, end-of-doc promo |
| `f02_promotion_window` | en | 3 | verbatim F6 fixture: promo heading + link list + trailing block (stays unclassified) |
| `f03_telugu_doc` | te | 7 | Telugu headings/paragraphs/list/callout + pipe table + `Ans:` (non-ASCII byte identity) |
| `f04_table_image_math` | en | 6 | pipe table, inline math, nested lists, ordered list, `Source:` |

Canonical serialization (byte-stable): for the parsed block list,

```
json.dumps([b.model_dump() for b in blocks], ensure_ascii=False,
           separators=(",", ":"), sort_keys=True) + "\n"    # UTF-8
```

One `.ir.json` per fixture under `default-path/`; `MANIFEST.sha256` carries
the SHA-256 of each file (`sha256sum -c MANIFEST.sha256` from this directory).

## Provenance (capture session 2026-12-28)

1. **Capture**: parser at `main@b4cedc9` (pre-ADE base of PR #77), checked out
   in a throwaway `git worktree`; default path run over the corpus.
2. **Re-verification**: the same corpus run against the parser at
   `main@8220a72` (post PR #77/#79 squash merges) default path.
3. **Result**: all four outputs **byte-identical** (`cmp` clean, identical
   SHA-256):

| Fixture | SHA-256 |
| --- | --- |
| `f01_kitchen_sink_ade.ir.json` | `e6afe43d210347dde3f8ea076a4a826dbdda08d04aec2ecee12c30eefa2018f0` |
| `f02_promotion_window.ir.json` | `58fdea74e50d222531e831dd816f1e638145b54b6bec41f1ace690c9850885c7` |
| `f03_telugu_doc.ir.json` | `34055bd67fcd1fdd2e60be3ca6665219c244f400b62c24f1bb045734a7b2a6bd` |
| `f04_table_image_math.ir.json` | `aba4d3c84451e7384a82a3c0e09a60012cb3e7f2460b35dac1485b480824c2e0` |

Supporting static evidence: `git diff b4cedc9..8220a72 --
src/uape_layout/parsers/markdown_parser.py` is +331/−14 and **additive only**
— every behavioral change sits behind `if ade_typed:` (the six removed lines
in the `math_block` arm and six in the code-fence arm are reproduced verbatim
in the `else:` arms; the two remaining deletions are argument-list reformats
of the `_parse_markdown_body_to_ir` call sites, with `line_offset` preserved
and `ade_typed` passed through with default `False`). The byte agreement
above is the empirical confirmation of that analysis.

Capture environment: Python 3.12.16; pydantic 2.12.5; markdown-it-py 4.0.0;
mdit-py-plugins 0.8.0; polars 2.2.0 and typst 0.15.2 present because the
package imports them transitively at import time — the default parse path
itself invokes neither. No network access, no environment variables consulted
by the parse path.

## Drift test

`tests/test_golden_baseline_default_path.py` (added on
`feat/ade-phase3-token-resolver`): for every corpus fixture it re-parses with
the default path, re-serializes canonically, and asserts **byte equality**
against the pinned `.ir.json` and coverage by `MANIFEST.sha256`. Any drift in
the shared parse path — the class of regression the in-code F3 test cannot
see — fails closed here.

## Reproduction

```bash
# from any checkout whose default-path output should be compared
python docs/verification/golden-baseline/capture_default_path_baseline.py \
    --repo <checkout-root> --out /tmp/golden-current
# then diff /tmp/golden-current/*.ir.json against default-path/*.ir.json
sha256sum -c MANIFEST.sha256   # from this directory
pytest tests/test_golden_baseline_default_path.py
```

Refs: #78 (F3 residual R2, §C Phase 3 gates) · PR #79 §3 · PR #77 (merged
`4831288`).
