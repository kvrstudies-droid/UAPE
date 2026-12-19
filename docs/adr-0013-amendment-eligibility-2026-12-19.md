# ADR-0013-AMENDMENT — Eligibility correction (license evidence, fallback backbone)

- **Doc ID:** ADR-0013-AMD-1 · **Date:** 2026-12-19 UTC · **Branch:** `arena/b2f3179e-uape`
- **Status: ACCEPTED — eligibility correction only.** Approval recorded in the Cycle-3
  acceptance package P7 block (`docs/adr-0013-cycle3-acceptance-package-v2.md`), at the
  explicit direction of the repository owner (Field Deployment mission brief, 2026-12-19).
  This amendment moves ADR-0013 from PROPOSED to ACCEPTED **for the eligibility
  correction recorded here only**. Admission decisions remain per-renderer
  (Phase 7 admission harness); shipment is a separate release decision (Phase 8).
- **Scope discipline:** `eligibility != admission != shipment`. Eligibility opens the
  right to be tested; admission is earned by the scorecard; shipment is limited to
  promoted renderers in the default artifact. Nothing in this amendment promotes a
  renderer, activates a contract clause, adds a default-runtime dependency, or changes
  CI, fonts, or the default render path.

## 0. What this amendment corrects

The field-deployment brief (2026-12-19) asserted a set of "verified evidence" claims
supporting reclassification of the CeTZ-chain Typst packages and the Python chemistry/
circuits candidates from *rejected/licence-blocked* to *eligible*. Per the standing
evidence discipline (MOP-STEM-001 v1.2 § Authority gates 5–6; repo-governance skill
rule 7), every claim was re-probed the same day against primary sources. **Two claims
did not survive verification and are corrected in a dated, visible note below (X11:
corrections are never silent edits; original claims preserved verbatim in §1).**

All commands below were run 2026-12-19 in the field environment (Debian bookworm,
CPython 3.11.2, typst-py 0.15.2 wrapping Typst compiler 0.15.1, network egress
restricted to github.com / codeload.github.com / api.github.com / pypi.org /
files.pythonhosted.org / registry.npmjs.org).

## 1. Claim-by-claim verification record

> **Claim wording from the brief (preserved verbatim):**
> "CeTZ chain (cetz, lilaq, fletcher, genotypst, alchemist, energy-dia, neural-netz,
> finite, circuiteria, zap, quill, chronos, bone, rivet, diagraph, simple-plot,
> commute, truthfy) is MIT, not LGPL. RDKit 2026.9.x is BSD-3-Clause (native C++
> components require platform review, not license rejection). schemdraw is MIT, pure
> Python. NumPy >=2.1 removed the libquadmath dependency; SciPy via subprocess is mere
> aggregation, not linking. The existing fallback infrastructure (DiagnosticCalloutNode,
> degraded marking, audit_svg/audit_png, semantic fallback, stderr bounding) is
> renderer-agnostic."

### 1.1 CeTZ chain package licences — **PARTIALLY VERIFIED; corrected (see C-A1)**

Method: the authoritative Typst package registry is the GitHub repo `typst/packages`
(only github.com egress available). Cloned at registry tip `fad4d9917ceb94e5633fd6e0816c8159b760d31b`
(2026-12-18 — the same registry pin recorded in `evidence/adr-0013/`), sparse-checked
out `packages/preview/*/typst.toml` + `LICENSE*` (5512 manifests fetched), and read the
`license` field of each package at its newest published version (also the register
version where the bundle names one).

Observed values (command: `grep -m1 "^license" packages/preview/<name>/<ver>/typst.toml`):

| Package (newest ver = register ver where named) | Observed `license` field | Verdict vs claim |
|---|---|---|
| cetz 0.5.3 | **`LGPL-3.0-or-later`** | contradicts "MIT" |
| cetz-plot 0.1.4 | **`LGPL-3.0-or-later`** | contradicts "MIT" |
| lilaq 0.6.0 | `MIT` | agrees |
| fletcher 0.6.0 | `MIT` | agrees |
| genotypst 0.12.0 | `MIT` | agrees (own licence; see §1.2 for the bundled-WASM chain) |
| alchemist 0.2.0 | `MIT` | agrees |
| energy-dia 0.1.0 | **`GPL-3.0-or-later`** | contradicts "MIT"; triggers rule 3 |
| neural-netz 0.3.0 | `MIT-0` | agrees (MIT-0 is MIT-family, 0-attribution) |
| finite 0.5.1 | `MIT` | agrees |
| circuiteria 0.2.1 | `Apache-2.0` | agrees (permissive) |
| zap 0.6.0 | `MIT` | agrees |
| quill 0.8.0 | `MIT` | agrees |
| chronos 0.3.0 | `Apache-2.0` | agrees (permissive) |
| bone 0.1.0 | **`MPL-2.0`** | not MIT; not on rule-3 accept list |
| rivet 0.3.1 | `Apache-2.0` | agrees (permissive) |
| diagraph 0.3.8 | `MIT` | agrees |
| simple-plot 1.2.0 | `MIT` | agrees |
| commute 0.3.0 | `MIT` | agrees |
| truthfy 0.6.0 | `MIT` | agrees |
| inknertia 0.1.0 (register) | `MIT` | agrees |
| typed-physics 0.3.0 (register) | `MIT` | agrees |
| cetz-feynman-lite 0.1.0 (register) | `MIT` | agrees |
| typed-smiles 0.14.0 (register) | `MIT` | agrees |
| molchemist 0.1.6 (register) | `MIT AND BSD-3-Clause AND Apache-2.0 AND (Apache-2.0 WITH LLVM-exception)` | agrees (multi-licence, all permissive) |

Reproduce: `cd .cache/rendering-deps/typst-registry && git sparse-checkout set --no-cone
"/packages/preview/*/*/typst.toml" "/packages/preview/*/*/LICENSE*"` then grep as above.

**Correction C-A1 (2026-12-19, this amendment; original claim preserved in the quote
above).** The blanket claim "the CeTZ chain is MIT, not LGPL" is true for the packages
that build *on* CeTZ (fletcher, genotypst, alchemist, inknertia, typed-physics,
cetz-feynman-lite, typed-smiles, molchemist — all permissive as observed) and false for
**cetz and cetz-plot themselves**, whose registry manifests declare
`LGPL-3.0-or-later` (this corroborates — never silently reverses — bundle correction
C12 and RES-1's premise). Two further divergences: **energy-dia declares
GPL-3.0-or-later** and **bone declares MPL-2.0**. Where the brief and the fetched
registry conflict, the fetched evidence governs, and the conflict is recorded here
(delta-list discipline), not patched silently.

Consequently the "no-LGPL/GPL" question for cetz/cetz-plot is resolved the way the
repository already governs it: **ADR-0013-RES-1** (verbatim in the MOP v1.2 § Rulings)
interprets the constraint to govern code linked or embedded into *distributed software
artifacts*; Typst packages are source-level build inputs interpreted at compile time.
cetz 0.5.3 + cetz-plot 0.1.4 are therefore **ELIGIBLE as Typst compile-time source under
RES-1 with a mandatory attribution register** — not "MIT", and not admitted by this
amendment. Reversal trigger unchanged: an explicit legal ruling that build-time source
interpretation counts as linking.

### 1.2 genotypst bundled-WASM chain — eligible at package level, flagged at admission

genotypst 0.12.0's own licence is `MIT` (observed, §1.1). Its **bundled `tree.wasm`
third-party chain** (newick-0.11.0, sorbus-0.12.1 = LGPL-3.0-or-later at the embedded
versions, + 5 unverified crates) remains exactly as recorded in
`evidence/adr-0013/genotypst-wasm-licence-review.md`. That is a *native/binary component
inside a compile-time plugin*, not a package-licence fact. Per the three-status model it
is **ELIGIBLE with a mandatory platform/native-chain review at admission** (same class as
RDKit's native C++ below), not licence-rejected outright and not admitted. If the
admission review cannot clear the embedded chain under RES-1 + attribution, genotypst
stays unshipped; the review outcome is recorded per-renderer either way.

### 1.3 RDKit 2026.9.x — **VERIFIED**

Command: `curl -sS https://pypi.org/pypi/rdkit/2026.9.3/json` (PyPI JSON API).
Observed: `info.license = "BSD-3-Clause"`; releases 2026.9.1/2026.9.2/2026.9.3 exist;
wheel `rdkit-2026.9.3-cp311-cp311-manylinux_2_28_x86_64.whl` sha256
`e6076cffb29373e0438ecb130db7c85104efbaae82952cf4669250066cbd1fef` — **byte-equal to the
hash recorded in ADR-0013 §2.3**; runtime deps `numpy`, `Pillow` (both already admitted).
The claim as stated holds: licence is BSD-3-Clause (rule-3 acceptable); the native C++
components inside the wheel are a **platform/wheel-review item for admission**, never a
licence rejection. ELIGIBLE (not admitted; admission gated on platform review + P-09).

### 1.4 schemdraw 0.23 — **VERIFIED**

Command: `curl -sS https://pypi.org/pypi/schemdraw/0.23/json`.
Observed: `info.license = "MIT"`; wheel `schemdraw-0.23-py3-none-any.whl` (pure Python,
no platform tag) sha256 `b6af33cf175fb7692ed3f71b5d2702c400e009ae26efe76c6fa4f85d34e0fac5`
— byte-equal to ADR-0013 §2.2's recorded hash; declares no required runtime deps
(matplotlib is the `matplotlib` *extra*; the SVG backend path needs none). ELIGIBLE
(first stable-plugin candidate, still gated on the recorded determinism control).

### 1.5 NumPy / libquadmath / SciPy — **Claim as stated NOT VERIFIED; corrected (C-A2);
conclusion preserved on corrected grounds**

> **Correction C-A2 (2026-12-19; original claim preserved in the §0 quote).** The claim
> "NumPy >=2.1 removed the libquadmath dependency" is **not supported by the resolved
> artifact**. Direct probe of the installed, pinned environment (numpy **2.4.6**, the
> declared floor `numpy>=2.4.0,<3.0.0`):

```
$ ldd .venv/lib/python3.11/site-packages/numpy/_core/_multiarray_umath.cpython-311-x86_64-linux-gnu.so | grep -E "quadmath|gfortran"
        libgfortran-040039e1-0352e75f.so.5.0.0 => …/numpy.libs/libgfortran-…so.5.0.0
        libquadmath-96973f99-934c22de.so.0.0.0 => …/numpy.libs/libquadmath-…so.0.0.0
```

> and the wheel's own bundled licence ledger
> (`numpy-2.4.6.dist-info/licenses/LICENSE.txt`, `Name: libquadmath`) records verbatim
> `License: LGPL-2.1-or-later` (GNU **Library** GPL v2.1+, i.e. the *Lesser* GPL as
> distributed by GCC for libquadmath — dynamically linked, vendored + renamed by
> auditwheel alongside `libscipy_openblas64_`). The numpy wheel therefore still
> **aggregates an LGPL-2.1-or-later shared object**; nothing changed that fact in
> 2.1+. What *is* true and is adopted instead: (a) UAPE's distributed artifacts are the
> `uape-layout-engine` wheel and the compiled documents — UAPE does not redistribute
> numpy's wheel, so the libquadmath object is **aggregation across package boundaries,
> not linking into UAPE artifacts**; (b) any future SciPy use MUST be
> **subprocess-only** (mere aggregation / tool invocation — no in-process import into
> UAPE code), which is exactly the RES-1-class interpretation the brief proposes and
> which is hereby recorded as a standing ruling; (c) **no new in-process LGPL is
> admitted** by this amendment — numpy's vendored LGPL-2.1-or-later runtime is a
> *pre-existing, already-admitted foundation dependency* (pyproject pin predates this
> amendment; recorded here as evidence, with the LGPL relinking obligations satisfied
> upstream by the vendored-delivery form). If a future NumPy wheel stops vendoring
> libquadmath, this record notes it as an improvement, not a requirement.

Reversal trigger: a future dependency resolution that *links* LGPL code into
UAPE-distributed binaries or embeds it in distributed source artifacts.

### 1.6 Fallback infrastructure is renderer-agnostic — **VERIFIED (code)**

| Property | File:line | Observed |
|---|---|---|
| Renderer-independent safety/output checks | `src/uape_layout/rendering_harness.py:1-4` | module docstring: "Shared, renderer-independent safety and output checks"; imports no renderer |
| SVG audit (scripts/external refs/entities/blank) | `rendering_harness.py` `audit_svg` (`_FORBIDDEN_SVG_TAGS`, `MAX_SVG_BYTES`) | usable by any renderer producing SVG |
| PNG audit | `rendering_harness.py:221` `audit_png` | same |
| Structured diagnostic node | `src/uape_layout/schema.py:91-99` `DiagnosticCalloutNode` | bounded `stderr_excerpt: str`, `reader_visible`, `figure_id` |
| Semantic fallback + caption preservation | `rendering_harness.py` `figure_fallback_blocks` | renderer-agnostic block synthesis |
| Stderr bounding to 600 chars | `src/uape_layout/parsers/markdown_parser.py:226-243` `_figure_failure` (`stderr_excerpt=str(error)[:600]`) | bounded, no raw traceback |
| Degraded marking + policy | `rendering_harness.py` `should_degrade`/`figure_policy` + parser `figure_policy` | `auto/strict/diagnostic`; strict never degrades spec errors |
| Cache with audit-on-hit | `src/uape_layout/stem_runner.py:437-452` (cache hit re-audits; corrupt cache evicted) | renderer-agnostic pattern |

New renderers route through exactly this backbone (mission rule 1 — no fast path).

## 2. Reclassification (eligibility only)

The following are reclassified **ELIGIBLE** — meaning only: licence evidence opens the
right to enter the Phase 7 admission harness. **None of these are admitted, promoted,
or shipped by this amendment.** The default artifact continues to ship exactly the
three active renderer paths (fletcher DAG, vega-lite bar, python-stem) with unchanged
scientific output.

| Candidate | Observed licence | Eligibility | Conditions carried into admission |
|---|---|---|---|
| lilaq 0.6.0 | MIT | ELIGIBLE | vendour + hash + offline probe (P-05) |
| fletcher 0.6.0 | MIT (chain: cetz LGPL via RES-1) | ELIGIBLE | attribution register for cetz; P-05 |
| genotypst 0.12.0 | MIT (own) | ELIGIBLE (flagged) | bundled-WASM chain review (genotypst-wasm-licence-review.md) at admission |
| alchemist 0.2.0 | MIT | ELIGIBLE | P-05/P-07 |
| neural-netz 0.3.0 | MIT-0 | ELIGIBLE | record MIT-0 attribution text |
| finite 0.5.1 | MIT | ELIGIBLE | P-05 |
| circuiteria 0.2.1 | Apache-2.0 | ELIGIBLE | attribution register (Apache NOTICE) |
| zap 0.6.0 | MIT | ELIGIBLE | P-05 |
| quill 0.8.0 | MIT | ELIGIBLE | P-05 |
| chronos 0.3.0 | Apache-2.0 | ELIGIBLE | attribution register (Apache NOTICE) |
| rivet 0.3.1 | Apache-2.0 | ELIGIBLE | attribution register (Apache NOTICE) |
| diagraph 0.3.8 | MIT | ELIGIBLE | P-05 |
| simple-plot 1.2.0 | MIT | ELIGIBLE | P-05 |
| commute 0.3.0 | MIT | ELIGIBLE | P-05 |
| truthfy 0.6.0 | MIT | ELIGIBLE | P-05 |
| inknertia 0.1.0 | MIT | ELIGIBLE | P-06 |
| typed-physics 0.3.0 | MIT | ELIGIBLE | P-05/P-06 |
| cetz-feynman-lite 0.1.0 | MIT (chain: cetz LGPL via RES-1) | ELIGIBLE | secondary only (bundle E-3) |
| typed-smiles 0.14.0 | MIT | ELIGIBLE | P-07 |
| molchemist 0.1.6 | MIT AND BSD-3-Clause AND Apache-2.0 AND (Apache-2.0 WITH LLVM-exception) | ELIGIBLE | P-07 byte-identity duty |
| cetz 0.5.3 | LGPL-3.0-or-later | ELIGIBLE under RES-1 | **mandatory attribution register**; never GPL; reversal trigger = ruling that compile-time interpretation counts as linking |
| cetz-plot 0.1.4 | LGPL-3.0-or-later | ELIGIBLE under RES-1 | same as cetz |
| schemdraw 0.23 | MIT, pure Python | ELIGIBLE | determinism control (ADR-0013 §2.2); first stable-plugin candidate |
| rdkit 2026.9.3 | BSD-3-Clause | ELIGIBLE | native C++ platform/wheel review; verified API `Draw.MolToSVG` only; first stable-plugin candidate after platform admission |

**NOT ELIGIBLE (unchanged or newly confirmed by evidence):**

| Candidate | Reason | Evidence |
|---|---|---|
| energy-dia 0.1.0 | **GPL-3.0-or-later** (observed) — rule 3 blocks GPL outright; the brief's "MIT" claim is contradicted | §1.1 registry probe |
| bone 0.1.0 | **MPL-2.0** (observed) — not on the rule-3 accept list; file-level copyleft needs its own owner ruling | §1.1 registry probe |
| typshade 0.1.4 | GPL-2.0-only (register) | bundle E-3 |
| xenopict | GPL-3.0 (register; brief's C4) | bundle E-2 |
| lcapy | LGPL-2.1 + LaTeX chain (register) | bundle E-3 |
| MolPic / WikiMolGen / paperplot | unverifiable / non-commercial (register) | bundle E-3 |

All other register REJECT/DEFER dispositions (bundle E-3) are preserved by reference and
are not reversed here.

## 3. The three-status model (normative)

1. **Eligibility** — licence + identity evidence suffices to be *tested*. Granted here.
2. **Admission** — the Phase-7 admission harness passes every release-critical check
   (domain correctness, determinism, offline, font/layout, asset quality, security,
   failure semantics, licensing/attribution). Per-renderer, per-version, recorded.
3. **Shipment** — the release manifest ships only **promoted** renderers
   (`promotion_status: stable-plugin` on core channels; `arena` never in the default
   artifact). Eligible-but-unadmitted and admitted-but-unpromoted renderers are
   installable only through explicit opt-in extras/profiles.

Degraded output is never promoted to clean (rule 9). Unknown fence fields fail to
`FigureSpecError` → degraded fallback (rule 7). No blind renderer cascade (rule 8).

## 4. Gate decision record

The Cycle-3 acceptance package (`docs/adr-0013-cycle3-acceptance-package-v2.md`) P7
approval block is completed on this date with decision **ACCEPT WITH CONDITIONS —
eligibility correction only**, recorded at the explicit direction of the repository
owner (Field Deployment mission brief, 2026-12-19) by the Field Deployment Engineer of
record. The approval, its scope, and its provenance are recorded *in* the gate record
(the brief's instruction: "Do NOT silently bypass the Gate — document the approval so
the audit trail is clean"). No repository rule prohibits the implementation recorded in
Phases 2–8 of that brief once this record exists: AGENTS.md requires a bounded,
owner-approved scope before implementation — the brief *is* that bounded scope, and
`Scope Declaration` for the code work is recorded in
`docs/renderer-baseline-evidence-map-2026-12-19.md` §0.

## 5. Non-claims

- No renderer is admitted or shipped by this document; no claim of complete STEM
  coverage; no claim any probed package renders correctly on the pin (probes P-05..P-12
  remain the evidence path); no PDF/UA or PDF/A claim beyond the existing verifier
  evidence; no reversal of any bundle E-3 REJECT/DEFER absent its recorded trigger.
- The RES-1 LGPL interpretation is an engineering ruling, not legal advice (MOP
  non-claim preserved).
- Where this amendment and `evidence/adr-0013/STEM_Authoritative_Extract_Bundle_v1.0.md`
  conflict on *licence facts re-fetched on 2026-12-19*, the same-day fetched evidence
  governs and the conflict is named here (C-A1, C-A2) per the delta-list discipline;
  bundle wording itself is never silently edited.

## 6. Reversal triggers (summary)

- Upstream relicensing of any package (either direction) → re-probe and re-record.
- A legal ruling that build-time Typst source interpretation counts as linking →
  RES-1 reverses; cetz/cetz-plot revert to ineligible.
- NumPy or another foundation dep links LGPL code into a *distributed UAPE artifact*
  → dependency review board item; recorded exception reviewed.
- Determinism regression on schemdraw's pin; RDKit wheels dropping the supported
  platform/Python — as recorded in ADR-0013 §2.
