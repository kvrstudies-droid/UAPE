# ADR-0010 Evidence — Canonical Sources, Versions, Licences, Integrity

All URLs accessed **2026-12-14 (UTC)**. Evidence states per mission taxonomy:
REPORTED (second-pass report only) → SOURCE-VERIFIED (this file) → PROBED
(`probes/`) → ADOPTED (only via accepted ADR-0010 — not yet) → VALIDATED
(named validator + profile + artifact).

## Registry identities (Typst Universe, via github.com/typst/packages)

| Package | Canonical source | Version probed | Licence (typst.toml) | Compiler field | Repo |
| --- | --- | --- | --- | --- | --- |
| procrustes | https://github.com/typst/packages/tree/main/packages/preview/procrustes/0.1.0 | 0.1.0 (only version) | **Apache-2.0** (REPORTED "Apache-2.0/EUPL-1.2" — EUPL NOT found in the package manifest; treated as unverified) | 0.15.0 | https://github.com/alexanderkoller/procrustes |
| baler | https://github.com/typst/packages/tree/main/packages/preview/baler/0.1.0 | 0.1.0 (only version) | **MPL-2.0** | (none stated) | https://github.com/yana-zhabura/baler.git |
| oasis-align | https://github.com/typst/packages/tree/main/packages/preview/oasis-align/0.4.1 | **0.4.1** (REPORTED version confirmed) | **MIT** | (none stated) | https://github.com/jdpieck/oasis-align |
| tysty | https://github.com/typst/packages/tree/main/packages/preview/tysty/0.2.0 | 0.2.0 (latest) | **Apache-2.0** | 0.15.0 | https://github.com/mujiu555/tysty |
| min-book | https://github.com/typst/packages/tree/main/packages/preview/min-book/1.5.1 | **1.5.1** (REPORTED version confirmed) | **MIT-0** | 0.15.0 | https://github.com/mayconfmelo/min-book |
| latexy-book | https://github.com/typst/packages/tree/main/packages/preview/latexy-book/0.0.4 | 0.0.4 (latest; REPORTED had no version) | **MIT-0** | 0.14.0 (≥ pin satisfied) | https://github.com/maobin-xu/latexy-book |

Transitive packages resolved for the book probes (all MIT/MIT-0/Unlicense at
the versions used, except where noted): numbly 0.1.0 (MIT), nexus-tools 0.1.0
(MIT-0), transl 0.2.0 (MIT-0), drafting 0.2.2 (Unlicense), heroic 0.1.2 (MIT),
datify 1.0.0 (MIT), zeitline 0.1.1 (MIT), catppuccin 1.0.1 (MIT), suboutline
**0.3.0 = GPL-3.0-only** (loaded lazily only via elegance theme `part-toc`),
min-manual (registry max = 0.3.0; the `min-manual:1.4.0` string inside
min-book is **documentation text, not an import** — source-verified),
cetz 0.5.2 = **LGPL-3.0-or-later** (imported function-locally by latexy-book's
optional mode-wheel feature only).

## Non-Universe candidates

### typst-lens

- Source: https://github.com/juvenile454/typst-lens (clone, default branch `main`), release **v0.1.0** published 2026-12-12.
- Licence: **Apache-2.0** (`Cargo.toml` `license`, repo LICENSE); NOTICE + THIRD_PARTY_NOTICES present.
- Build requirements: `rust-version = "1.92"`, edition 2024; **Cargo.lock committed**, sha256 `908ea759a0f4ad54a51d52fd48da891b71a0eb980c7f136fd5b9155aec6dee7c`.
- Engine coupling: depends on `typst = "=0.15.1"`, `typst-layout = "=0.15.1"`, `typst-kit = "=0.15.1"` → same core line as our pin (typst-py 0.15.2 embeds core 0.15.1) → **shared-engine-lineage additional checker, not an independent oracle**.
- Rules (source inventory, `src/rules/`): `layout/clipped-overflow`, `layout/box-overflow`, `layout/page-overflow`, `layout/text-overlap`, `glyph/missing`, `a11y/contrast` (warning by default).
- Outputs: short/JSON/SARIF 2.1.0 (`src/output/sarif.rs`); exit codes: 0 clean, 1 findings, 2 error/config/internal (README + `src/main.rs`).
- Bundled fixtures: `examples/broken-report.typ` (expected fail), `examples/fixed-report.typ` (expected pass), `examples/typst-lens.toml`.
- Prebuilt assets exist (x86_64-unknown-linux-musl tar.xz + SHA256SUMS.txt) but download **fails in this environment**: `curl` exit 35 — GitHub release assets redirect to `objects.githubusercontent.com`, which is outside this session's allowed hosts. Source build impossible: no cargo/rustc, crates.io outside allowed hosts. **Execution PROBE BLOCKED (environment), recorded not hidden.**
- `action.yml` references `github/codeql-action/upload-sarif@819595899d1cfe1cc8699600736abce75d59edb3` (SHA-pinned upstream action); adoption mechanism, if ever approved, MUST be a locally invoked pinned binary, not an action.

### typst-pagemaker

- PyPI: https://pypi.org/pypi/typst-pagemaker/json — **0.3.0**, wheel `typst_pagemaker-0.3.0-py3-none-any.whl`, sdist sha256-prefix `d8cba4e51ac4c0c5`.
- Licence: wheel METADATA `License-Expression: MIT` (PyPI `license` field null).
- Repo: https://github.com/sanderboer/typst-pagemaker.
- Deps: `fontdownloader`, `fonttools>=4.0`, `beautifulsoup4>=4.12.0` — **fontdownloader performs network font fetching** (offline determinism conflict if used).
- OutputIntent path (source-verified in wheel): `pagemaker/generation/pdf_postprocess.py` runs `gs -sDEVICE=pdfwrite -dCompatibilityLevel=1.7 … -sOutputICCProfile=…`; function-level returns `ok=False` for `gs missing` (PROBED), but **both CLI call sites discard the result** (`cli.py:797`, `:1106` — no check, no warning) while `PDF build success=True` is printed from the compile result alone.

### @typfolio/dev-tools + @typfolio/verapdf-wasm (veraPDF WASM artifact)

- npm: https://registry.npmjs.org/@typfolio/dev-tools → **0.9.0**, Apache-2.0, integrity `sha512-/0qjGAUeovSJ6EG0CVasCnUujKqWKsbsEVSXQbe2/+n+GK68OtF1HkGP/y3WWS3CY9CPaar2hQj54J7jdOOE5A==` (shasum `afebe3405b1f5e3dd966ba00ae44d3b1d16fa6d3`), engines node ≥22, repo https://github.com/HelioCampus/typfolio (`packages/dev-tools`).
- npm: https://registry.npmjs.org/@typfolio/verapdf-wasm → **0.1.0**, integrity `sha512-yH0pT0ae/8boleo9RPEZhmnHZ3EPGBVBb6mv+qDavg4iVp+518zdz4a9S9650Z21VMGosaGbDGRbSrN1EK5CBA==` (shasum `360542c6d85b20a3e065dbeb17bd599fbf958fcf`), `verapdf.wasm` = 30,975,783 bytes, unpacked 31,498,038 B / 33 files, engines node ≥22.
- **Provenance (package-shipped `generated/provenance.json`):** veraPDF **1.30.3** (`org.verapdf` core/parser/pdf-model/validation-model/… all 1.30.3, MPL-2.0, per-artifact sha256 recorded) + `org.mozilla:rhino:1.7.15.1` (MPL-2.0). This is **the same veraPDF version our CI pins for the Java validator** (ci.yml installs veraPDF 1.30.3) → shared engine, correlated failure modes; NOT an independent second oracle.
- Licence structure (package LICENSE): (1) wrapper code Apache-2.0; (2) veraPDF inside the wasm under **MPL-2.0** (upstream dual GPL-3+/MPL-2, used under MPL) + one modified veraPDF file MPL-2.0; (3) GraalVM runtime portions under **Oracle GFTC** (GraalVM Free Terms and Conditions) — package states the wasm as a whole is **not open source**, that dev/test/CI use is within the terms, and redistribution for a fee is restricted; (4) bundled font data/notices in `generated/THIRD_PARTY_NOTICES.md`.
- Relationship to upstream veraPDF: "veraPDF … compiled to WebAssembly with GraalVM Web Image" (package description) + provenance pinning of upstream artifacts. Name used in evidence: **`@typfolio/verapdf-wasm0.1.0 (veraPDF1.30.3 core)** — never bare "veraPDF" without version/profile.
- Install graph probed: `dev-tools → @typfolio/core0.8.0 (Apache-2.0) → @typfolio/typst-wasm0.4.0`; peer `verapdf-wasm0.1.0`; optional peer `pdfjs-dist` NOT needed for the validate entry (import graph: `validate.js → core (TypstPdfError) + ./validation.js` which imports nothing; wasm loaded lazily from the peer package). Total probe install: 124 MB, 9 s.
- Profiles exposed (source-verified `validation.d.ts`): `1a,1b,2a,2b,2u,3a,3b,3u,4,4e,4f,ua1,ua2,wt1a,wt1r` — includes PDF/X-1a/R flavours (no PDF/X artifact exists in our stack to validate; noted, not claimed).

## Upstream primary sources (all accessed 2026-12-14 UTC)

| Claim | Primary source | State as of access date |
| --- | --- | --- |
| Column balancing issue | https://github.com/typst/typst/issues/466 ("Balancing the contents of multiple columns to the same vertical space") | **closed, state_reason=completed, closed_at 2026-07-17T17:14:21Z** |
| Column balancing PR | https://github.com/typst/typst/pulls/8207 ("Implement column balancing") | **merged 2026-07-17T17:14:20Z** by laurmaedje, base `main` |
| Balancing follow-up | https://github.com/typst/typst/issues/8652 ("Column balancing improvement") | **open** |
| Color management / ICC | https://github.com/typst/typst/issues/3143 ("Profile-based Color Management for Preview and PDF export") | **open** |
| Newest core release | https://api.github.com/repos/typst/typst/releases | **v0.15.1 published 2026-07-17T11:12:06Z**; no later release exists |
| Pin behaviour | local probe (ADR-0007 P2 + this pass) | `columns(balanced: true)` → `unexpected argument: balanced` on typst-py 0.15.2 (core 0.15.1) |
| `pdf_standards` combination | pinned CLI probes (`probes/combined-standards.log`) | `a-2a,ua-1` / `a-2b,ua-1` / `a-2u,ua-1` accepted **with `set document(title: …)`** (rejected earlier only for "missing document title"); `a-4,ua-1` rejected: "PDF/A-4 and PDF/UA-1 are mutually incompatible … A-4 requires PDF 2.0, UA-1 requires 1.4–1.7" |
| EPUB | pinned CLI probe (this pass) | `format="epub"` → rejected (unsupported format; error text empty) |

**Contradiction recorded (mission stop-and-record rule):** prior repository
text (contract §11 A3, ADR-0008 matrix, ADR-0007 §B wording) says
"PR #8207 unmerged". Primary source now shows **#8207 merged 2026-07-17**,
six hours **after** the v0.15.1 core tag (11:12Z) — so no Typst core release
contains it, our pin (core 0.15.1) does not expose `balanced` (probed), and
the *capability* statements remain true for the pin; only the "unmerged"
citation is wrong. Proposed correction is in
`proposed-contract-register-diffs.md`; a separate follow-up (ADR-0010 §
contradiction) owns it. Not silently edited.

## 4. Upstream issues (api.github.com, accessed 2026-12-14)

- **#466** — "Support vertical justification and page/column balancing",
  https://github.com/typst/typst/issues/466 — **closed, `completed` at
  2026-07-17T09:50:18Z**; maintainer closing comment points at `@typst/flush`
  (bottom-margin zeroing) and **does not claim page/column balancing**.
- **#3143** — "Profile-based Color Management",
  https://github.com/typst/typst/issues/3143 — **open, milestone none**.
  **This is the ICC / colour-management citation only — not the PDF/X citation**
  (PDF/X has its own source citation in §6).
- **PR #8207** — "Add page balancing", https://github.com/typst/typst/pull/8207 —
  **MERGED 2026-07-17T17:14:20Z**, merge commit
  `89495172a5b6a697cbf2d6c560efb2da9dfd173b` (author `Andrew-D-Watson`,
  reviewer `laurmaedje`, base `main`). **Release-content evidence (tag
  ancestry):** `GET /compare/v0.15.1...8949517…` → `status=diverged,
  ahead_by=61, behind_by=35` → the merge commit is **not reachable from the
  `v0.15.1` tag**; `GET /releases` newest = **v0.15.1 (2026-07-17T11:12:06Z)**
  → **no current release contains #8207**. Narrow wording only: *merged to
  `main` after the v0.15.1 tag (tag not an ancestor; no newer release exists);
  absent from the pinned core (probed)*. Content absence from future release
  branches is **not** claimed. This supersedes the earlier timing-only wording.
- **PR #8206** — "Handle multiple bibliographies",
  https://github.com/typst/typst/pull/8206 — **MERGED 2026-07-10**; closes #8039.
- **Issue #8039** — "Allow references to point to multiple bibliographies",
  https://github.com/typst/typst/issues/8039 — closed by #8206.

## 5. Typst core sources (fetched 2026-12-14)

- **Typst Book / Layout: Columns** — https://typst.app/docs/layout/columns/
  — `page(columns: 2)` creates multi-column pages; `column()` manual span;
  **no column-balancing primitive documented** (checked §Columns and §Layout
  index).
- **Typst Changelog** — https://typst.app/changelog (accessed 2026-12-14):
  v0.14.0 adds **PDF/UA-1** as first-class standard (`pdf_standards` /
  `--pdf-standard`); v0.14.0 adds **`table.header` / `table.footer` repeat**;
  v0.15.0 multiple bibliographies (#8039/#8206) and improved footnote tagging.
  v0.14.0 documents `page(bleed:)`.
- **Typst API index** — https://typst.app/docs/api/ (accessed 2026-12-14):
  `figure(placement: "auto")`, `place`, `float` listed (floats are 0.12-era;
  presence in index is not re-probed here).
- **PDF/UA-2 planned-features note**: recorded as **REPORTED / HISTORICAL —
  NOT reverified in this pass** (prior-session source not re-fetched;
  `GET /repos/typst/typst/contents/CHANGELOG.md` → 404 at repo root on
  2026-12-14, not retried). Only current claim: pin rejects `ua-2` (§6 probe).

## 6. PDF/X absence — separate primary citation (independent of #3143)

- **Source:** https://github.com/typst/typst/blob/main/crates/typst-pdf/src/format.rs
  — `enum PdfStandard` (line 727 ff.): variants `V_1_4…V_2_0, A_1a, A_1b, A_2a,
  A_2b, A_2u, A_3a, A_3b, A_3u, A_4, A_4f, A_4e, UA_1` (+ `is_archival` /
  `is_access` tables in `format.rs`/`lib.rs`). **No PDF/X variant; no UA_2
  variant** (fetched 2026-12-14 from `main`).
- **Pin-primary negative probes (2026-12-14, typst-py 0.15.2, core per wheel
  SBOM = 0.15.1):** `pdf_standards=["pdf/x-1a"]` / `["x-1a"]` / `["pdfx"]` →
  `unknown pdf standard: …`; `pdf_standards=["ua-2"]` / `["UA-2"]` →
  `unknown pdf standard: ua-2`. Commands and exact messages in
  `logs/env-digest.txt` probe section + this file.

## 7. veraPDF WASM offline / fail-closed evidence (2026-12-14)

- **Network denied probes:** `unshare -n` unavailable in sandbox
  (`Operation not permitted`) — recorded, not hidden. Substitute evidence:
  (a) `NODE_DEBUG=net,http,https,tls,dns` during a full validation run →
  **zero** NET/HTTP/HTTPS/TLS/DNS trace lines; (b) `WebAssembly.Module.imports`
  of `verapdf.wasm` → host modules only `{interop, jsbody, compat, convert}`
  (GraalVM JS bridge; **no socket/connect/net imports**; "prefetchedLibrary"
  names are filesystem-initializer functions); (c) static scan of
  `validate.js`/`validation.js`/verapdf dist → no `fetch`/`XMLHttpRequest`/
  `WebSocket`/`sendBeacon`. Evidence: `probes/deeper-negatives.log`.
- **Fail-closed controls:** corrupt wasm bytes → `TypstPdfError … expected magic
  word` (throws); peer package removed → `TypstPdfError … could not load
  @typfolio/verapdf-wasm … optional peer dependency` (throws); declared-UA-1
  artifact with structure stripped (XMP `pdfuaid` kept, `StructTreeRoot`/
  `MarkInfo` nulled, sha256 `3d8f3d087441399753cf59c1a27eee295b5714dda84f26fb7d800fb9d7af9698`)
  → **compliant=false, 3 failed rules** at ISO 14289-1:2014 §6.2 / §7.1
  (structure-level, beyond identification). Log: `probes/deeper-negatives.log`.

## 8. Access dates

All URLs above: **2026-12-14**. Local probes executed 2026-12-14 in the
environment recorded in `00-baseline.md` (archived manifests: `logs/`).
