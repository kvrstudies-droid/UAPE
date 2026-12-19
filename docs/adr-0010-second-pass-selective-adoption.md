# ADR-0010: Second-Pass Verification and Selective Adoption

- **Status: PROPOSED — not accepted.** No designated ADR approver exists in
  repository governance (searched AGENTS.md, README.md, docs/, CODEOWNERS —
  see `evidence/adr-0010/00-baseline.md`). Per the mission gate, this pass
  delivers baseline + probes + this Proposed ADR + proposed diffs
  (`evidence/adr-0010/proposed-contract-register-diffs.md`) and **stops**.
  Production implementation is forbidden until a documented approver accepts
  this ADR.
- **Date:** 2026-12-14 (UTC) · **Branch:** `arena/0ef20f2a-uape`
- **Tip at gate:** `650adbaea5ce69abbdacb374b5246e037c52122c`
- **Evidence:** `evidence/adr-0010/` (baseline, citations, probe logs/JSON,
  probe sources). Every candidate below has a decision — none omitted.
- **Gate HOLD (first delivery received subject to amendments; this revision
  applies them):** Item 9 → **DEFER** (licence circularity removed — an ADR
  acceptance is *not* a licence clearance; added-value/no-Java trade-off;
  controls narrowed to demonstrated coverage + required pre-adoption set;
  offline evidence delivered at audit level with the isolation limitation
  recorded; no vendored wasm/npm); Item 10 → **PROPOSED independently**,
  wording limited to exact fixtures/environment; baseline split into
  *Resolved probe environment* vs *Repository reproducibility limitation*;
  four register narrowings (#8207 tag-ancestry, PDF/X↔ICC split, PDF/UA-2
  historical, EPUB tested-API-only) proposed but **not applied**; editorial
  fixes (PROBED spelling, measurement links, pagemaker requirement wording).
- **Does not reopen ADR-0002–0008 architecturally.** One factual
  contradiction is recorded (§5) with a proposed correction; capability
  statements for the pin remain intact.

## 1. Executive decision summary

| Outcome | Count | Items |
| --- | --- | --- |
| Adopt (proposed, gated) | **1** | #10 combined-standards wording + controls (**decoupled from #9**; wording limited to the exact fixtures/environment probed — a Java CI validator can reproduce the same CLI checks without any WASM dependency) |
| Reject | **1** | #5 typst-pagemaker |
| Defer (measurable trigger) | **8** | **#9 validator stack (gate HOLD: licence/policy clearance, use-case trade-off, narrowed controls, offline evidence)**, #1 procrustes, #2 baler, #3 oasis-align, #4 typst-lens, #6 tysty, #7 latexy-book (reference-only), #8 min-book (reference-only) |
| Silent omissions | **0** | — |

> **Amendment note (gate HOLD applied):** the first delivery proposed #9 as
> adopt-proposed; it is now **DEFERRED** on the conditions in §4 Item 9, and
> #10 is re-proposed **independently** with wording limited to exact fixtures.
> Items 1–8 dispositions are unchanged from the first delivery (among items
> 1–8 alone: 0 adopted, 1 rejected, 7 deferred; total defer count = 8 once #9
> is included). No production implementation is authorised; Phase 2/3
> remain blocked.

No candidate is adopted because it was previously missed. Adoption counts are
post-gate only; nothing in this pass changes production code, tests, CI,
contracts, templates, or goldens.

## 2. Baseline (Phase -1 summary)

Amended per gate HOLD — full record in `evidence/adr-0010/00-baseline.md`:

- **Resolved probe environment** (fully archived): tip `650adba` at baseline
  (delivery `274e456` = docs+evidence only); **typst-py 0.15.2 wheel SHA-256
  `99fe0916…5887a1`**; **Typst core 0.15.1 proven by the wheel's own CycloneDX
  SBOM** (`pkg:cargo/typst@0.15.1` + layout/library/pdf/render 0.15.1, 334
  components — archived `logs/typst-py-cyclonedx-sbom.json`; this supersedes
  the earlier build-path string inference); **58-package pip manifest**
  (`logs/env-manifest.txt`); Node v22.22.3 (`logs/node-version.txt`); npm
  validator install frozen by `logs/npm-package-lock.json` (18/18 packages
  with `integrity`); probe registry checkout pinned to typst/packages commit
  **`5839164c0dca76a80a8dfdad783630d3d324deb1`**.
- **Repository reproducibility limitation** (stated, not hidden): no Python
  lockfile in the repo (ranges only: `pymupdf>=1.25`, `pre-commit>=4.2`);
  no npm project in the repo; registry checkout tracks `main`. Probes are
  reproducible from the archived `logs/` manifests, not from `pyproject.toml`
  alone. No production lockfile was added by this ADR.
- Suite **317 passed, 1 skipped (bwrap, pre-existing identity recorded
  `tests/test_stage2_stem.py:212`), 0 failed/0 xfailed**, 84.8 s
  (`logs/baseline-suite.log`).
- Golden + showcase SHA-256 recorded (`logs/prechange-hashes.txt`, **14 unique
  files** — one duplicated showcase line noted) · pip-freeze digest
  `095e5575…adc6d79` · environment: Linux x86_64, Python 3.11.2, Node 22.22.3,
  **no cargo/rustc, no Java, no Ghostscript locally**.
- **Untracked files disclosed (were previously summarised as “clean except two
  allowlisted files”):** `showcase/november_2026_showcase.PDF`
  (sha256 `3f187804…2086`) and `.zip` (`a7b13a8d…3fca1`) — pre-existing,
  inert (no test opens any `showcase/` path), **not in commit `274e456`**,
  hashes re-recorded in `logs/untracked-showcase-hashes.txt`.

## 3. Evidence / probe matrix (one row per candidate)

Evidence states: REPORTED = second-pass report only · SOURCE-VERIFIED =
canonical source inspected · PROBED = executed on the pin · ADOPTED = only
via accepted ADR-0010 (none yet) · VALIDATED = named validator + profile +
artifact.

| # | Candidate | Version probed | Licence | Evidence state | Probe outcome (command summary) | Runtime |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | procrustes | 0.1.0 | Apache-2.0 (EUPL claim not found — unverified) | SOURCE-VERIFIED + PROBED | `typst.compile` fixtures via `package_path=/tmp/typstpk2/packages`: one-col flush (gap +2.18→−2.21 pt to margin line), two-col full page (default 427.92 → flush 442.21 = margin line 440+descenders, both columns), pagebreak/last page untouched, sparse single-para no-op, asymmetric non-full column untouched (59.91), page counts unchanged (5=5), no ink outside page, gap-sum +4.40 pt distributed, max line gap 6.46→7.34 | 0.45 s suite |
| 2 | baler | 0.1.0 | MPL-2.0 | SOURCE-VERIFIED + PROBED | `baled-table`/`baled-grid` compile; min/max column measured 101.7 pt ∈ [40,120] via stroke extraction; fixed 70.0 pt honoured; impossible (200,100) **rejected with intended diagnostic** ("Expected minimum value ≤ maximum"); narrow page clamps to available width, ink in-page; double compile byte-identical | included |
| 3 | oasis-align | 0.4.1 | MIT | SOURCE-VERIFIED + PROBED | side rect heights equal (74.8 = taller side's box; narrow case 67.6) — "equal height" = the two side **content-box heights**, measured via PDF drawings; ink in-page | included |
| 4 | typst-lens | v0.1.0 | Apache-2.0 | SOURCE-VERIFIED, **PROBE BLOCKED** | source cloned (rules/exit codes/SARIF/Cargo.lock sha256 `908ea759…eec7c` recorded); execution impossible: release assets redirect to blocked host (curl exit 35), no cargo, crates.io blocked. Known-good/bad fixtures bundled but **not run** → no detection claim made | n/a |
| 5 | typst-pagemaker | 0.3.0 (PyPI wheel) | MIT | SOURCE-VERIFIED + PROBED | function-level `inject_output_intent` → `ok=False reason='gs missing'` (fail-closed at function); **CLI discards result** (`cli.py:797/1106`) while printing success from compile result → pipeline not fail-closed; **no demonstrated need**: native Typst a-2b output VALIDATED compliant (item 9); `fontdownloader` = network font fetching | 0.1 s |
| 6 | tysty | 0.2.0 | Apache-2.0 | SOURCE-VERIFIED + PROBED | PDF: chrome/entry/outline/cross-lookup fixture compiles, text checks pass (2 pp); HTML: `format="html"` accepted (4,505 B, contains entry content); HTML ≠ EPUB ≠ full-book claims | 109 ms + HTML |
| 7 | latexy-book | 0.0.4 | MIT-0 | SOURCE-VERIFIED + PROBED | representative fixture (front/main/back matter, parts, chapters, TOC, `ref`, IEEE bibliography, appendix) — **all checks pass**, 10 pp, 127 ms; optional mode-wheel feature imports **cetz 0.5.2 LGPL-3.0-or-later** (function-local) → feature must never be used if ever adopted; reference-only | 127 ms |
| 8 | min-book | 1.5.1 | MIT-0 (dep suboutline 0.3.0 = **GPL-3.0-only**, lazy) | SOURCE-VERIFIED + PROBED | fixture with chapters/sections/`ref`/`appendices[…]` — checks pass, 13 pp, 43 ms; first fixture attempt failed with intended API error ("missing argument: body" — `appendices` requires body; corrected to body-block form); dep graph source-mapped (all external imports lazy/function-local except theme files) | 43 ms |
| 9 | veraPDF WASM via `@typfolio/dev-tools` | dev-tools 0.9.0 + verapdf-wasm 0.1.0 (veraPDF **1.30.3**) | Apache-2.0 wrapper + **MPL-2.0** (veraPDF) + **Oracle GFTC** (GraalVM) — package: dev/test/CI use within terms, not open source as a whole | SOURCE-VERIFIED + PROBED + **VALIDATED (per artifact/profile; narrow)** — **item DEFERRED by gate HOLD** | see §3.1 + `probes/deeper-negatives.log` | first case 1.69 s, then 18–55 ms |
| 10 | combined PDF standards | typst-py 0.15.2 CLI | n/a | PROBED (CLI acceptance); validation evidence from item 9's probe — **claim itself decoupled from item 9** | see §3.2 | <0.5 s |

### 3.1 Validator probe (known-good + **identification-level** known-bad controls; scope narrowed per gate HOLD)

> The earlier heading “profile-relevant known-bad” overstated coverage and is
> not used as a completeness claim. Demonstrated controls are exactly:
> identification-level known-bads (rows below), **plus a structure-level
> control** (declared-UA-1 artifact with structure stripped → `compliant=false`,
> 3 failed rules at ISO 14289-1:2014 §6.2/§7.1 — sha256
> `3d8f3d08…f9698`, log `probes/deeper-negatives.log`), **plus fail-closed
> controls** (corrupt wasm → throws; missing peer package → throws; both
> recorded in the same log). Still-required pre-adoption controls not yet
> demonstrated: an **a-2a-level violation**, a **2u Unicode-mapping defect**,
> **a-4 defects** (if a-4 claims are made), and **malformed-report /
> nonzero-exit / crash / timeout** fail-closed cases.

| Artifact (sha256 in `probes/wasm-validation-results.json`) | Flavour | Result |
| --- | --- | --- |
| Typst `a-2b` output | `2b` | **compliant=true**, 620 assertions, 0 failed, 0 logs |
| Typst `a-2b,ua-1` output | `2b` + `ua1` | **compliant=true** both (640 / 132 assertions) |
| Typst `a-2a,ua-1` output | `2a` + `ua1` | **compliant=true** both (697 / 132); `detectFlavours` = `["2a","ua1"]` |
| Typst `a-2u,ua-1` output | `2u` | compliant=true (676) |
| Typst `a-4` output | `4` | compliant=true (199) |
| **Known-bad:** a-2b with `pdf_tags=false` | `ua1` | **compliant=false**, 5 failed rules, first = ISO 14289-1:2014 clause 5 (PDF/UA identification schema) |
| **Known-bad:** plain output (no `pdf_standards`) | `2b` | **compliant=false**, ISO 19005-2:20116.6.4 (PDF/A identification schema) |
| plain output | `ua1` | compliant=false (identification schema) |

- Repeat-run stability: compliant/failed-rule counts/assertions identical
  across two runs (glyph check-contexts documented by the API as potentially
  run-varying; identical in this run).
- Engine correlation: veraPDF **1.30.3** = the exact version pinned for the
  CI Java validator → shared engine, correlated failure modes; this is an
  **additional checker**, never an independent oracle.
- A validator pass = machine-checkable rules of one flavour only; manual
  accessibility obligations and unvalidated semantic requirements remain
  explicit residual risks (also stated by the package itself).
- **Offline evidence (gate HOLD):** `unshare -n` network-namespace isolation
  is **unavailable in this sandbox (Operation not permitted)** — recorded, not
  hidden. Substitute audit evidence delivered: `NODE_DEBUG=net,http,https,tls,dns`
  during a full validation run → **zero** network trace lines;
  `WebAssembly.Module.imports(verapdf.wasm)` → host modules only
  `{interop, jsbody, compat, convert}` (GraalVM bridge; **no socket/connect
  imports**); static scan of the validate graph → no `fetch`/`XMLHttpRequest`/
  `WebSocket`/`sendBeacon`. A future adoption environment MUST repeat the
  isolation proof where the sandbox permits. Log: `probes/deeper-negatives.log`.

### 3.2 Combined-standards probe (CLI acceptance recorded separately from validation)

- Exact commands: `typst.compile(src, format="pdf", pdf_standards=[...])`
  with `#set document(title: "Combined Standards Probe")` (log:
  `probes/combined-standards.log`; artifact sha256 in
  `combined-standards-results.json`).
- Accepted: `["a-2a","ua-1"]` (11,551 B), `["a-2b","ua-1"]`,
  `["a-2u","ua-1"]` — **CLI acceptance only until validated**; all three
  artifacts then passed the corresponding profiles + `ua1` via item 9
  (VALIDATED, exact artifacts only).
- Without a document title the same combinations are rejected with
  "PDF/UA-1 error: missing document title" (not an incompatibility).
- Rejected: `["a-4","ua-1"]` with the pinned CLI's own primary message:
  "PDF/A-4 and PDF/UA-1 are mutually incompatible because they do not have
  any overlapping PDF versions; PDF/A-4 requires version PDF 2.0; PDF/UA-1
  requires a version between PDF 1.4 and PDF 1.7". Single-standard `a-4`
  alone is accepted and validated compliant against profile `4`.
- No generalisation beyond these tested combinations.
- **Decoupling (gate HOLD):** this item's claim needs **no validator at all** —
  it is a statement about the pinned CLI's behaviour on the named fixtures
  (commands + hashes above). A **Java CI validator can reproduce the same CLI
  checks**; item 9 (deferred) is not a dependency of this item. The extra
  validator evidence (via item 9's probe) remains valid as *narrow* evidence
  for those exact artifacts, but the register wording must not require it.

## 4. Per-item decisions (Phase 1 — ten required fields each)

### Item 1 — procrustes 0.1.0 → **DEFER**

1. Evidence: SOURCE-VERIFIED + PROBED (matrix row 1; `probes/abc-probes.log`).
2. Version probed: 0.1.0 (only registry version), compiler field 0.15.0.
3. Requirement/clause: none current. ADR-0008 matrix and LCC have no
   flush-bottom requirement; §14 energy does not measure page flush.
4. Closes (narrowly, if ever adopted): flush-bottom **vertical
   justification** of full pages/columns (leftover space distributed over
   inter-block glue; measured: full two-col page 427.92→margin line;
   non-full/short columns untouched; page breaks unchanged).
5. Does not close: general column balancing (#466/#8652 on the pin),
   equalisation of short columns, content redistribution across columns,
   shrinking (stretch-only), underfull warnings, EPUB/other outputs.
6. Licence/supply chain: Apache-2.0, self-contained (no @preview deps),
   no binaries. (REPORTED EUPL-1.2 not found in manifest — recorded
   unverified.)
7. Default path/rollback: opt-in show rule only; default documents
   unchanged; rollback = remove import.
8. CI placement: none proposed (deferred); future cost ~15–70 ms/fixture.
9. Failure behaviour: package has no fail-closed contract of its own;
   ink-in-page check used in probe (passed) would be the control.
10. Residual risks/non-claims: demonstrated fixture behaviour only; no
    "balanced columns" claim; no #466 closure claim.
    **Trigger:** an approved document specification explicitly requiring
    flush-bottom parity, plus licence record at adoption.

### Item 2 — baler 0.1.0 → **DEFER**

1. SOURCE-VERIFIED + PROBED (row 2).
2. 0.1.0 (only version), MPL-2.0.
3. Requirement: none current — our tables use fixed `1fr` widths
   (ADR-0008 audit); native `table.header`/spans already validated (15.2/15.3).
4. Closes (if adopted): dynamic grid/**table column sizing** with min/max
   constraints (measured: bounded column ∈ [40,120] pt; impossible
   constraints rejected with intended diagnostic; byte-deterministic).
5. Does not close: page/column balancing; colspan/rowspan/header-repeat/
   page-breaking semantics of baled tables (not tested — not inferred);
   every table's correctness.
6. Licence: MPL-2.0 (file-level copyleft) — notice + source-availability
   obligations must be recorded at adoption; repo has no code-copyleft
   policy (gap recorded).
7. Default path/rollback: opt-in functions; rollback = remove import.
8. CI: none proposed (deferred); future ~30–50 ms/fixture.
9. Failure: baler's own input validation fails closed (probed); overflow
   clamp behaviour measured.
10. Non-claims: tested grids/tables only.
    **Trigger:** an approved requirement for automatic/min-max table or
    grid column sizing (e.g. data-catalogue tables with variable content)
    + MPL obligation record.

### Item 3 — oasis-align 0.4.1 → **DEFER**

1. SOURCE-VERIFIED + PROBED (row 3). 2. 0.4.1 confirmed canonical.
3. Requirement: none — no equal-height side-by-side need exists in
   templates or contracts (mission: defer rather than speculative dep).
4. Closes (if adopted): equal **side content-box heights** (measured via
   PDF drawing rects: 74.8/74.8 and 67.6/67.6).
5. Does not close: page balance, text flow, wrap correctness, EPUB.
6. Licence: MIT, self-contained.
7–8. Opt-in; no CI placement proposed; ~15 ms/fixture if ever adopted.
9. No package fail-closed contract; probe checked ink bounds (passed).
10. Fixture-only claims.
    **Trigger:** an approved layout requirement for equal-height
    side-by-side blocks.

### Item 4 — typst-lens 0.1.0 → **DEFER (probe blocked; not rejected on merit)**

1. SOURCE-VERIFIED; execution PROBE BLOCKED (environment, not candidate
   fault — recorded per "failure to find ≠ does not exist" discipline:
   the tool exists and looks well-formed; this environment cannot run it).
2. v0.1.0 (2026-12-12), Apache-2.0, Cargo.lock sha256 recorded; rust ≥1.92.
3. Requirement: would map to VCC DefectKind surface as an **additional
   checker** (provisional map §6) — no coverage claimed yet.
4. Would close (only after a successful probe): JSON/SARIF layout
   preflight for its six rules — **nothing is closed today**.
5. Does not close: independence (shares Typst core 0.15.1 with our pin —
   same core line), the 8 VCC classes it has no rule for, compile
   correctness, semantic accessibility.
6. Licence: Apache-2.0 (clean); supply chain: prebuilt musl binary +
   SHA256SUMS available upstream but unreachable here; source build needs
   crates.io.
7–8. Would be a locally invoked pinned binary (never an unpinned action);
   no CI cost until adopted.
9. Exit-code design source-verified (0/1/2) but **not executed** →
   fail-closed behaviour unproven.
10. No detection claim of any kind in this ADR.
    **Trigger:** an environment where either (a) the release asset can be
    fetched from an approved mirror and sha256-verified, or (b) an isolated
    pinned Rust 1.92 toolchain with crates.io access builds the committed
    Cargo.lock reproducibly — followed by the full known-good/known-bad
    probe battery (each defect class, JSON/SARIF parse, exit codes,
    determinism, timeout).

### Item 5 — typst-pagemaker 0.3.0 → **REJECT**

1. SOURCE-VERIFIED + PROBED (row 5).
2. PyPI 0.3.0 wheel (MIT).
3. Requirement: OutputIntent injection — **need not established**:
   **no demonstrated repository requirement justifies rewriting** the
   package (one valid fixture proves only that fixture, not all future
   cases); native Typst a-2b output already passes PDF/A-2b validation
   (item 9 evidence), so no rewriting stage is justified (mission:
   establish native compliance first — done).
4. Closes: nothing we need. Its gs-based injection is function-level
   fail-closed but **pipeline-level silent** (CLI discards the result —
   unacceptable fallback pattern), Ghostscript absent locally, and the
   package is an org-mode→HTML→Typst system with a network font
   downloader — architecturally unrelated to our IR pipeline.
5–6. N/A beyond MIT + transitive `fontdownloader` network behaviour.
7. Rejection changes nothing (no integration existed).
8–9. No CI/test cost; would have required gs sandboxing never justified.
10. Non-claim: OutputIntent presence ≠ PDF/A conformance (and native
    output already validated).
    **Reopen trigger:** a demonstrated native-validation failure on a
    required profile that OutputIntent injection fixes, with a fail-closed
    CLI adopted and network font fetching removed.

### Item 6 — tysty 0.2.0 → **DEFER**

1. SOURCE-VERIFIED + PROBED (row 6). 2. 0.2.0, Apache-2.0, compiler 0.15.0.
3. Requirement: none — outline/ref/footnote/bib primitives already verified
   for our template (ADR-0008 R-LCC-15.1); no scoped HTML/website
   deliverable exists.
4. Closes (if adopted): notes-platform navigation/outline/chrome + HTML
   output for its own entry model (probed).
5. Does not close: EPUB (absent on pin — probed), HTML accessibility, output
   parity with our IR path, full-book support.
6. Licence: Apache-2.0, self-contained (no @preview deps).
7–8. Would be opt-in; no CI proposed.
9. No fail-closed contract probed beyond compile success.
10. HTML output ≠ EPUB export; no cross-format equivalence claimed.
    **Trigger:** an approved requirement to publish the same content as an
    HTML/static site (separate scope + baseline decision).

### Item 7 — latexy-book 0.0.4 → **DEFER as reference-only (never a runtime dependency)**

1. SOURCE-VERIFIED + PROBED (row 7). 2. 0.0.4, MIT-0, compiler 0.14.0.
3. Requirement: none — book structure lives in `master.typ` + IR; no
   template-replacement scope exists.
4. Closes (as reference): evidence that a LaTeX-style part/chapter/front-
   matter/TOC/ref/bib/appendix model compiles on the pin (10 pp fixture).
5. Does not close: general book-class completeness; it is a template, not
   a conformance implementation; must not be copied into runtime without a
   separate scope + licence decision (mission G).
6. Licence: MIT-0; **optional feature `mode-wheel` imports cetz 0.5.2
   (LGPL-3.0-or-later)** → if this reference is ever used, that feature is
   prohibited (LGPL chain).
7–8. No integration, no CI cost.
9. Fixture compile only.
10. Reference evidence only.
    **Trigger:** an approved project to rebuild the book template, at which
    point a separate licence/scope ADR covers any code reuse.

### Item 8 — min-book 1.5.1 → **DEFER as reference-only (never a runtime dependency)**

1. SOURCE-VERIFIED + PROBED (row 8). 2. 1.5.1, MIT-0, compiler 0.15.0.
3. Requirement: none (same as item 7).
4. Closes (as reference): chapters/sections/`ref`/appendices model compiles
   on the pin (13 pp fixture, all checks).
5. Does not close: book completeness; theme system pulls **suboutline
   0.3.0 = GPL-3.0-only** (lazily, elegance theme `part-toc`) → GPL
   obligation would require written clearance (T2 precedent) before any
   use of that path.
6. Licence: MIT-0 + lazy GPL dep recorded.
7–10. As item 7 (reference only, no CI, compile evidence only).
    **Trigger:** as item 7.

### Item 9 — `@typfolio/dev-tools@0.9.0` + `@typfolio/verapdf-wasm@0.1.0` → **DEFER (gate HOLD)**

> **Deferral conditions — all must be satisfied before any future adoption
> proposal:**
>
> 1. **Licence/policy clearance** explicitly covering CI/local-development use,
>    caching, vendoring/redistribution, release-image inclusion, and
>    contributor/downstream obligations for the mixed Apache-2.0 / MPL-2.0 /
>    Oracle GFTC terms. **An ADR acceptance is not a licence clearance** — the
>    first delivery's circular wording (“this ADR acceptance must double as the
>    written clearance record”) is **withdrawn**; the T2 precedent is evidence
>    of prior use, not policy; an architectural ADR approver is not a licence
>    authority. **No vendoring of wasm/npm without that clearance** (verified:
>    no `.wasm`/`node_modules`/archives in commit `274e456`).
> 2. **Stated added-value / no-Java use-case trade-off**: Node ≥22 runtime,
>    ~124 MB install, supply-chain surface, mixed licence terms — weighed
>    against the fact that the artifact embeds **the same veraPDF 1.30.3
>    engine the CI Java validator already runs** (shared-engine disclosure;
>    not independent coverage).
> 3. **Controls narrowed to demonstrated coverage** (identification-level
>    known-bads + structure-level control + corrupt/missing-runtime
>    fail-closed — all done, §3.1) **plus the required pre-adoption set**:
>    declared-UA-1 lacking structure (done), an a-2a-level violation, a 2u
>    Unicode-mapping defect, a-4 defects if claimed, and malformed-report /
>    nonzero-exit / crash / timeout fail-closed (not yet demonstrated).
> 4. **Offline validation evidence**: audit-level delivered (§3.1);
>    namespace isolation unavailable here — repeat where the sandbox permits.
> 5. **No vendored wasm/npm in any pushed commit** (standing rule).
> 6. Validator shorthand always names **validator + version + artifact +
>    profile** — never bare “compliant”.
>
> Evidence below is retained as PROBED/narrowly-VALIDATED input for a future
> proposal; **no CI step, dependency, or register change from this item is
> authorised**.

1. SOURCE-VERIFIED + PROBED + VALIDATED per artifact/profile (§3.1).
2. Versions + sha512 integrity pins in `01-citations.md`; provenance:
   veraPDF 1.30.3 artifacts with per-artifact sha256 in the package's
   `provenance.json`.
3. Requirement/clause affected: closes the *validator-availability* gap in
   the hard-limit register (today: "no free PDF/UA validator in the stack"
   scoped statements) and enables local (no-Java) validation controls for
   FA/LCC PDF claims; proposed as new controls (see Diff 4 + proposed
   post-gate tests: good/bad pairs per claimed profile, malformed-output
   fail-closed, runtime-error-not-a-pass).
4. Closes (narrowly): machine-checkable PDF/A-2b/2a/2u and PDF/UA-1 rule
   validation of **named artifacts** without Java or network, on Node ≥22,
   dev/test/CI use.
5. Does not close: complete accessibility conformance (manual obligations
   remain), independence (same veraPDF version as CI Java validator),
   PDF/X conformance (no PDF/X artifact exists), PDF/UA-2, any universal
   correctness claim, documents-never-leaving-machine claims beyond local
   execution (execution IS local — no upload path exists in the tool).
6. Licence/supply chain: wrapper Apache-2.0; veraPDF MPL-2.0 (file-level
   copyleft — notices + MPL source obligations for modified files if any);
   GraalVM portions under **Oracle GFTC** (dev/test/CI use within terms
   per package LICENSE; redistribution-for-fee restricted; "not open source
   as a whole"); **repository has no code-copyleft/GFTC policy — explicit
   licence/policy clearance from an authorised licence authority is a
   PRECONDITION of any future adoption (gate HOLD; the prior “ADR
   acceptance = clearance” wording is withdrawn; T2 precedent is evidence,
   not policy)**.
   No LGPL, no paid dependency, no cloud/telemetry, no document upload.
7. Default path/rollback: validator runs beside the pipeline, never
   rewrites artifacts; rollback = remove the dev-dependency + tests.
8. CI placement (post-gate): dedicated step after the LCC gate; needs
   Node ≥22 pinned (actions/setup-node by full commit SHA if used, or
   runner-provided node ≥22 verified at step start) — fail closed if node
   missing; estimated cost: 9 s install (124 MB cacheable) + ~2 s
   validations. Added tests (post-gate estimate): good/bad per profile +
   fail-closed ≈ 6–8.
9. Failure behaviour required: missing node/wasm/package, malformed report,
   non-zero/unexpected status → fail closed (never skip/success); validator
   crash/timeout → fail closed; "validator error ≠ compliance".
10. Residual risks/non-claims: correlated engine with CI Java veraPDF;
    GFTC redistribution limits; pass = machine rules of named profile only;
    glyph-context nondeterminism documented by API.

### Item 10 — combined PDF/A + PDF/UA standards (register wording + controls) → **PROPOSED independently (decoupled from item 9; wording limited to exact fixtures/environment)**

1. PROBED (CLI acceptance — §3.2); supporting validation evidence for the
   same artifacts came from item 9's probe but **is not a dependency**:
   a **Java CI validator can reproduce the CLI checks**, and the register
   wording requires only the pinned CLI + named fixtures + environment.
2. Exact CLI: typst-py 0.15.2 (core 0.15.1 per wheel SBOM); exact artifacts +
   sha256 in `combined-standards-results.json`.
3. Requirement: register precision (mission correction: distinguish CLI
   acceptance from validation; do not generalise combinations).
4. Closes (narrowly): documented, evidenced statements that (a) the pinned
   CLI accepts `a-2a,ua-1` (and `a-2b,ua-1`, `a-2u,ua-1`) with a document
   title, (b) the produced artifacts passed the corresponding veraPDF 1.30.3
   profiles, (c) `a-4,ua-1` is rejected by the pinned CLI with an explicit
   version-overlap reason (primary: the CLI's own message).
5. Does not close: arbitrary combinations (only tested ones), PDF/UA-2,
   PDF/X, accessibility completeness, conformance beyond tested artifacts.
6. **No new dependency** — not even item 9 (decoupled per gate HOLD): the
   claim is pure pinned-CLI behaviour; a Java CI validator may reproduce the
   checks if validation evidence is ever wanted.
7–8. Wording-only diffs in `proposed-contract-register-diffs.md`; CI cost zero.
9. Controls: acceptance test (CLI accepts/rejects exactly as probed —
   titleless rejection and `a-4,ua-1` rejection recorded); any validation
   statement names validator + version + artifact + profile separately.
10. Non-claims: "CLI accepts" ≠ "conforms"; "validator passed" ≠ "accessible";
    no document-independent combination claim; exact fixtures/env only.

## 5. Recorded contradiction (stop-and-record rule)

Prior repository text says "PR #8207 unmerged" (contract §11 A3, ADR-0008
matrix, ADR-0007 wording). Primary source: **#8207 merged 2026-07-17T17:14:20Z**
— six hours after the v0.15.1 core tag; #466 closed-completed the same
minute; #8652 still open; **no core release contains the merge**; our pin
(core 0.15.1) still rejects `balanced` (probed this pass and in ADR-0007).
Capability statements for the pin remain TRUE; the "unmerged" citation is
WRONG. Proposed corrections: `proposed-contract-register-diffs.md` Diffs 1–3.
**Separate follow-up, not applied here; ADR-0007/0008 are not reopened.**

## 6. Provisional typst-lens → VCC coverage map (NOT a detection claim)

Evidence state for every cell: **rule inventory SOURCE-VERIFIED; behaviour
NOT probed (execution blocked)** → no "detects" claim may be made until the
item-4 trigger fires. Mapping is by rule semantics only:

| lens rule (source) | VCC DefectKind | Provisional relation |
| --- | --- | --- |
| `layout/clipped-overflow` | `clipped_text` (R-VCC-2.3, ≥4 pt band semantics) | partially detects (different threshold model — unproven) |
| `layout/box-overflow` | `text_outside_container` (R-VCC-2.2, 40 % band) | partially detects (unproven) |
| `layout/page-overflow` | `page_edge_overflow` (R-VCC-2.1, 6 pt) | partially detects (margin model differs — unproven) |
| `layout/text-overlap` | `text_collision` (R-VCC-2.4, both axes ≥2 pt) | partially detects (run vs word-box model — unproven) |
| `glyph/missing` | `missing_glyph` (R-VCC-2.5, U+FFFD/NUL) | partially detects (font-cmap vs .notdef evidence — unproven) |
| `a11y/contrast` | `low_contrast` (R-VCC-2.7, WCAG vs white) | partially detects (raw-block/solid-bg model — unproven) |
| — (no rule) | `font_substitution`, `illegible_downscale`, `blank_figure`, `broken_image`, `opaque_mask`, `missing_label`, `misplaced_figure`, `declaration_mismatch` | **does not establish absence** (8 VCC classes uncovered) |

## 7. Upstream-blocked register (record, do not implement)

| Capability | (a) upstream status (2026-12-14) | (b) capability in pinned release (typst-py 0.15.2 / core 0.15.1) | (c) integrated repository capability | Revisit trigger |
| --- | --- | --- | --- | --- |
| Native PDF/X export | **no PDF/X variant in `typst-pdf`’s `enum PdfStandard`** (crates/typst-pdf/src/format.rs:727 ff., accessed 2026-12-14 — **separate PDF/X citation; #3143 below is ICC-only**) | absent — CLI probe: `pdf_standards=["pdf/x-1a"]`/`["x-1a"]`/`["pdfx"]` → `unknown pdf standard` | external gs `-dPDFX=true` CI demo only (`LCC-PRN-001`); no PDF/X artifact validated | upstream ships PDF/X on a version we pin (re-probe enum + CLI) |
| PDF/UA-2 | **REPORTED / HISTORICAL — not reverified this pass** (prior-session note; no primary re-fetched; repo-root CHANGELOG fetch → 404 on 2026-12-14, recorded) | absent — CLI probe: `pdf_standards=["ua-2"]` → `unknown pdf standard: ua-2` | non-claim | primary UA-2 doc fetched + pin accepts `ua-2` (re-probe) |
| Native ICC output profiles | #3143 **open** (ICC/colour-management citation only) | absent | none (OutputIntent injection rejected — item 5) | #3143 closes **and** lands in a pin bump |
| General page/column balancing | #466 **closed-completed**; PR #8207 **merged** 2026-07-17 (merge commit `8949517…`; **tag-ancestry: compare `v0.15.1...merge` → diverged, ahead_by=61 → not reachable from the v0.15.1 tag; newest release = v0.15.1 → no current release contains #8207**; **no claim about future release-branch content**); #8652 **open** | **absent** — `balanced` rejected (probed) | `columns=1` fail-closed (LCC-CST-001) + non-claims; procrustes workaround **deferred** (item 1) | pin bump to a core release containing #8207 (then re-probe) and/or item-1 trigger |
| Floats breaking across pages | not re-verified this pass (labelled unverified) | figures block-level in `master.typ` (ADR-0008 audit) | deferred with baseline trigger (ADR-0008 §4.2) | approved layout change + baseline regen |
| EPUB export | **“tested API rejected `format=\"epub\"`”** (probe, typst-py 0.15.2, this pass) — **no upstream-status claim** (supported-format docs not fetched) | absent (probed) | HTML output exists only in deferred item 6; **HTML ≠ EPUB** | pin accepts `epub` (re-probe) + scoped requirement |
| Ghostscript interpreter/security | **not an upstream Typst status** — external tool constraint: absent locally, CI-installed for the PDF/X demo; `-dSAFER` used; sandbox/least-privilege obligations recorded if ever deepened | n/a | external-path demo CI-only; fail-closed when absent | gs policy decision in a follow-up if the external path is formalised |

## 8. Implementation plan (Phase 3 — FORBIDDEN until ADR-0010 accepted)

1. Apply Diffs 1–3 (factual corrections) + Diff 4 (manifest) — contract
   change check re-derived; version stays 1.0.0 (non-semantic amendment
   pattern A1–A3 → A4).
2. Add controls **only for item 10** (item 9 is DEFERRED — its CI step,
   dependency and tests are forbidden until its deferral conditions clear):
   CLI acceptance/rejection tests (titleless rejection, `a-4,ua-1` rejection)
   on the exact fixtures; **no artifact rewriting**; no network validation
   service; no Node dependency for item 10.
3. No procrustes/baler/oasis/tysty/latexy/min-book code enters the tree.
4. CI authoritative; pre-commit convenience only; no new skips/xfails;
   goldens untouched (hash re-check in Phase 4).

## 9. Full-verification plan (Phase 4 — post-implementation)

- Suite before/after: **317 passed + 1 skipped** (this pass, unchanged —
  re-run recorded in `logs/postcheck-*.log`) → post-gate target enumerated
  as added tests only; skip identity unchanged.
- Golden/showcase/master.typ hashes must equal
  `logs/prechange-hashes.txt` (re-run: `logs/postcheck-hashes.txt`).
- Each adopted control: known-good passes, known-bad fails for the intended
  diagnostic, clean path shows no false failure, tool-failure control shows
  fail-closed.
- Stale-claim sweep (grep + manual): "column balancing not supported"
  without core/package distinction; universal "no free PDF/UA validator";
  "PDF/A and PDF/UA cannot combine"; "no table column balancing";
  unsupported "verified/independent/compliant/secure/95%+".

## 10. Reproduction instructions

```bash
# Baseline
git rev-parse HEAD && git status --short
.venv/bin/python -m pytest -q -rs            # expect 317 passed, 1 skipped
sha256sum tests/baselines/* tests/baselines/*/* showcase/november_2026_showcase.PDF

# Package sources (registry)
git clone --depth 1 --filter=blob:none --sparse https://github.com/typst/packages /tmp/typstpk2
cd /tmp/typstpk2 && git sparse-checkout set packages/preview/{procrustes,baler,oasis-align,tysty,min-book,latexy-book,numbly,nexus-tools,transl,min-manual,catppuccin,datify,drafting,heroic,suboutline,zeitline,cetz}

# Probes A/B/C + follow-ups (python env from repo)
.venv/bin/python evidence/adr-0010/probes/abc_probes.py
.venv/bin/python evidence/adr-0010/probes/followup_probes.py   # after moving to /tmp paths as logged
# combined standards + wasm validation: see probes/combined-standards.log and probes/validate-probe.mjs
mkdir -p /tmp/probes2/npmval && cd /tmp/probes2/npmval && npm init -y
npm install @typfolio/dev-tools@0.9.0 @typfolio/verapdf-wasm@0.1.0 pdfjs-dist@6.3.289
node evidence/adr-0010/probes/validate-probe.mjs   # requires /tmp/probes2/pdfs inputs (see log)

# typst-lens (blocked here)
curl -sfL -O https://github.com/juvenile454/typst-lens/releases/download/v0.1.0/SHA256SUMS.txt   # fails: exit 35 in this sandbox
```

Exact inputs, artifact sha256s, and outputs are in the adjacent `.log` /
`.json` files; no undocumented local state is required beyond the package
clone and npm install above.

**Amendment-pass additions (gate HOLD):**

```bash
# Typst core version (wheel SBOM — stronger than build-path strings)
sha256sum /tmp/typstpkg/typst-0.15.2-*.whl     # matches logs/typst-py-dist-hashes.txt
unzip -p /tmp/typstpkg/typst-0.15.2-*.whl "typst-0.15.2.dist-info/sboms/typst-py.cyclonedx.json" | head
# archived copy: evidence/adr-0010/logs/typst-py-cyclonedx-sbom.json (pkg:cargo/typst@0.15.1)

# Full environment + npm lock + Node (all archived)
cat evidence/adr-0010/logs/env-manifest.txt     # 58 pins
cat evidence/adr-0010/logs/npm-package-lock.json # 18/18 integrity
node --version                                   # v22.22.3

# Offline + fail-closed + structure-level controls
cat evidence/adr-0010/probes/deeper-negatives.log

# Upstream narrowings (primary, access 2026-12-14)
#   PR 8207: merge_commit_sha=89495172a5b6a697cbf2d6c560efb2da9dfd173b
#   compare v0.15.1...8949517… -> status=diverged, ahead_by=61 (tag not an ancestor)
#   releases -> newest v0.15.1 (no release contains #8207)
#   pin probes: pdf_standards=["pdf/x-1a"] / ["ua-2"] -> unknown pdf standard
#   typst-pdf format.rs enum PdfStandard -> no PDF/X, no UA_2 variant

# Registry sources at the exact commit used
git -C /tmp/typstpk2 rev-parse HEAD              # 5839164c0dca76a80a8dfdad783630d3d324deb1

# Untracked-file disclosure (must remain untracked, inert, outside commits)
sha256sum showcase/november_2026_showcase.{PDF,zip}   # matches logs/untracked-showcase-hashes.txt
```

Suite re-run for the amendment pass: **317 passed, 1 skipped (79.33 s)** —
`logs/amendment-suite.log`; the 14-file hash list re-verified identical —
`logs/postcheck-hashes.txt`.
