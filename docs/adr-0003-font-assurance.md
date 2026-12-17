# ADR-0003: Font assurance decision gate

- **Status:** Accepted (2026-12-17)
- **Decision:** **C — Hybrid font assurance contract**, confidence **high**
- **Supersedes:** nothing; complements ADR-0002 (content wrapping) and must not
  alter CWC v1.0.0 semantics.
- **Branch note:** work pinned by the harness to `arena/0ef20f2a-uape`
  (recorded per ADR-0002 §9 convention).

## 1. Question

Is the repository's current font handling adequate, should the external font
reference be adopted as-is, or does a font assurance contract need to be
designed and implemented?

## 2. Weighted decision matrix

Weights are requirement points (sum 100); scores 1–10; weighted = Σ(w×s).

| Criterion (weight) | A. Current handling adequate | B. Adopt external reference wholesale | **C. Hybrid FA contract (chosen)** | D. Change/reduce the font set |
| --- | --- | --- | --- | --- |
| Provenance & licensing (14) | 1 — no manifest, no hashes, no license files | 8 — pins but re-sources fonts | **10 — byte-verified google/fonts provenance, OFL vendored** | 3 — re-sourcing risk, gaps remain |
| Determinism across machines (14) | 2 — system fonts allowed by default; figure font picked from system availability | 8 — pins fonts, weaker on system-font ban | **10 — `ignore_system_fonts`, repo `fonts/`, embedded + matplotlib-bundled sources only** | 3 — unchanged non-determinism |
| Shaping correctness (Telugu) (12) | 3 — substitution detection only; no conjunct/vattulu/ZWJ controls | 9 | **10 — uharfbuzz controls incl. negative control on non-Telugu font** | 4 |
| Glyph coverage (10) | 5 — generic cmap audit exists, no per-role sets | 9 | **10 — role codepoint sets + `.notdef` detection** | 6 |
| Metrics & layout (10) | 4 — no metric rules, no clipping control | 8 | **9 — OS/2/hhea consistency, ratios, in-page bbox control** | 5 |
| PDF & accessibility (10) | 6 — PDF/A-2u enforced, tagging on by default; UA/X-4 undetermined | 7 — pushes UA-1 now (incompatible: math alt text) | **8 — A-2u kept; UA-1 deferred with empirical trigger; X-4 out of scope** | 6 |
| Maintainability (8) | 8 | 3 — fontbakery-class toolchain weight | **8 — reuses preflight/uharfbuzz/fontTools already in tree** | 6 |
| Migration risk (8) | 10 — no change | 4 — font-set + standard changes | **8 — font set unchanged; renderer defaults tightened, revertible** | 3 — new fonts break byte-identity |
| CI enforceability (8) | 4 — no font gate | 6 | **10 — FA gate step, machine-checkable manifest** | 5 |
| Scope discipline (6) | 10 | 3 — content-adjacent creep (UA-1) | **9 — content contract untouched** | 7 |
| **Weighted total** | **464** | **694** | **932** | **456** |

Option A fails on provenance and determinism with evidence (§3). Option B is
rejected for weight and for mandating PDF/UA-1 today, which the corpus cannot
pass (§5). Option D has no supporting evidence: the current font set renders
the shipped showcase correctly (5 embedded font entries, all subsetted); the
deficit is assurance, not inventory. **C wins.**

## 3. Evidence for the gaps (Phase 0 audit, file:line)

| # | Finding | Evidence |
| --- | --- | --- |
| 1 | Fonts live only in gitignored cache, no manifest/source/hash/license | `.cache/showcase/fonts/Noto*.ttf` (`.gitignore:15` `.cache/`), used by `.cache/showcase/build_reader.py:17,45` |
| 2 | System fonts are eligible fallback by default everywhere | `batch_orchestrator.py:281` `ignore_system_fonts: bool = False`; `typst_renderer.py:58` same default |
| 3 | Figure label font is chosen from *system* font availability | `src/uape_layout/markdown_figures.py:84` (`"DejaVu Sans" if "DejaVu Sans" in families …`), `:161,:201` hardcode `"DejaVu Sans"` — DejaVu Sans (non-mono) is NOT in Typst's embedded set (verified: embedded = Libertinus Serif, New CM, New CM Math, DejaVu Sans Mono — 17 faces via `typst.Fonts(include_system_fonts=False)`) |
| 4 | Documents pin no font list | `master.typ:59` `#set text(...)` has `lang`/`region`/`costs` only; no `font:` anywhere in `master.typ` |
| 5 | Manifest carries `font_primary_te`/`font_sans_te` that nothing enforces | `src/uape_layout/schema.py:126-127`; consumed by no renderer code (grep: 0 uses) |
| 6 | No shaping, metric, or clipping controls for fonts | grep of `tests/` for virama/conjunct/vattulu/top-edge: only substitution-string tests (`tests/test_fig_canov_critic.py:177-191`) |
| 7 | CI provisions unpinned apt fonts and no Telugu font; no font gate step | `.github/workflows/ci.yml:39` (`fonts-dejavu-core fonts-liberation`), no other font step |
| 8 | No font license/NOTICE anywhere | `ls LICENSE* NOTICE*` at repo root: none; no OFL file in tree |
| 9 | Existing strengths (must not regress) | fail-closed unknown-family/coverage preflight (`src/uape_layout/typst_preflight.py:46-69,143-183`), PDF/A-2u + embedding/ToUnicode audit (`qa_gate.py:60-77,229-269`, `typst_renderer.py:114`), substitution critic (`vision_critic.py:490`), zero-fonts fail-closed control (`tests/test_fig_canov_critic.py:396-408`) |

## 4. Source verification (Phase 1) — load-bearing claims

| Claim (from external font reference / requirements) | Official source | Status | Decision |
| --- | --- | --- | --- |
| Typst accepts `.ttf`/`.otf` (not `.woff2`) | typst.app docs, text reference: web app upload `.ttf`/`.otf`; local scanning of font dirs | **verified** (format restriction stated for web app; local font dir scanning reads the same formats; HarfBuzz reads ttf/ttc/otf — harfbuzz.github.io) | FA contract: manifest accepts `.ttf`/`.otf` only; `.woff2` rejected (FA-FMT-001) |
| Typst embeds font subsets; text extraction preserved | PDF reference (PDF/A requires embedding; tagged PDF default); empirical: shipped showcase PDF has subset-tagged Type0 fonts + ToUnicode; `qa_gate.py` audits both | **verified (docs + empirical)** | Keep embedding/ToUnicode gates; FA adds probe-doc control |
| PDF/UA-1 flag exists | PDF reference: valid standards incl. `ua-1`, CLI `--pdf-standard`; `typst-cli/src/args.rs` | **verified** | Adopt as *supported but deferred* — see §5 |
| PDF/X-4 | PDF reference: no PDF/X in the standards list | **verified unsupported** | Out of scope; external preflight if ever required |
| Multiple PDF standards at once | changelog 0.15.0 highlight | **verified** | `pdf_standards=["a-2u"]` kept; UA-1 deferred |
| Variable-font support at pinned version | changelog 0.15.0: "Typst now supports variable fonts"; pinned `typst>=0.15.2,<0.16.0` (`pyproject.toml:34`); empirical: variable Noto pair compiles | **verified** | Manifest records `variable: true` + axes |
| Suffix trimming ("Bold", "Variable", "Var", "VF") | text reference | **verified** | FA-NAME rules: reference clean family names |
| Font priority `--font-path` > system > embedded; `TYPST_FONT_PATHS`; `--ignore-system-fonts`; `typst fonts --variants` | text reference + `typst-cli/src/args.rs` (`FontsCommand.variants`) | **verified** | FA-SYS uses `ignore_system_fonts`; `--variants` command documented (CLI) with Python-binding equivalent (this sandbox has no `typst` binary) |
| `fallback: true` last-resort search; **no warning when glyphs missing** (tofus) | text reference (`fallback` parameter note) | **verified** | Coverage audit MUST compensate (FA-COV) |
| `covers` regex restricted to one-dot/letter/class patterns | text reference | **verified** | FA uses explicit family lists; `covers` only if justified |
| `script: auto` is default and recommended | text reference (`script` parameter) | **verified** | Keep `script: auto`; `lang`/`region` already set (`master.typ:60`) |
| HarfBuzz Indic model covers Telugu; variable fonts supported; not full math typesetting | harfbuzz.github.io | **verified** | uharfbuzz shaping controls for Telugu; math stays with Typst/NCM |
| Telugu block: virama U+0C4D (halant), matras 0C3E–0C4C, digits 0C66–0C6F, length marks 0C55/0C56 | Unicode 18.0 chart U0C00 (unicode.org) | **verified** | FA coverage sets built from these ranges |
| OS/2: sTypo*/usWin*/fsSelection; hhea ascender/descender/lineGap; sTypo recommended for new layout; MVAR for variable metrics | Microsoft OpenType OS/2 + hhea specs | **verified** | FA-MET rules (§FA contract) |
| OFL 1.1 obligations (bundle/embed/redistribute with license; RFN rules) | OFL text from google/fonts `ofl/notosanstelugu/OFL.txt` (verbatim) | **verified** | License vendored; no RFN declared in Noto OFL |
| FontBakery profiles/CI usage | fontbakery.readthedocs.io (1.1.0) | **verified as existing tool** | **Not adopted as a dependency** — heavyweight; optional external, recorded in contract non-claims |
| `pyftsubset`, `TTFont`, `varLib.instancer` | fonttools.readthedocs.io | **verified**; fontTools 4.69.1 present in env (matplotlib transitive) | Used for cmap/metrics reads; declare direct dep if imported by new code |
| Typst package rules on fonts | typst.app/docs/general/packages — **fetch failed twice** | **UNVERIFIED** | Not load-bearing: empirical grep — zero font files under `vendored_packages/` (recorded); no MUST built on it |
| `typst fonts --variants` output | args.rs (above) | **verified** | Documented as expected CLI output; Python binding enumeration used in this sandbox |

## 5. PDF standard disposition (empirical)

Required standard today: **PDF/A-2u** (README:298, `typst_renderer.py:114`,
CI veraPDF `--flavour 2u`). Experiments (2026-12-17, typst-py 0.15.2,
`ignore_system_fonts=True`, repo `fonts/`):

| Probe | Result |
| --- | --- |
| minimal doc, `pdf_standards=["a-2u"]` | **OK** |
| same + `["a-2u","ua-1"]` | **FAIL** `PDF/UA-1 error: missing alt text` (equation present) |
| `image(...)` with `alt:` param, `["ua-1"]` | alt accepted; **FAIL** `missing document title` |
| `#figure(image(...))` (caption, no alt), `["ua-1"]` | **FAIL** `missing alt text` |
| text-only Telugu, `["ua-1"]` | **FAIL** `missing document title` |

`master.typ` already passes `alt: block.alt_text` for images
(`master.typ:151,154,249`) and the schema requires `alt_text`
(`schema.py:63,77`), but **equations have no alt-text channel** — adding one
is a content-contract (CWC) change, which this phase MUST NOT make.

- **PDF/UA-1: deferred with trigger** — reopen on (a) first accessibility
  requirement, or (b) a CWC amendment adding equation alt text; owner:
  repository maintainer (`kvrstudies-droid`). The failing probes above are
  committed as executable negative controls.
- **PDF/X-4: out of scope** — Typst does not implement PDF/X (standards list,
  §4); if ever required, it must be produced/validated by an external preflight
  outside this repository.

## 6. Font set disposition

**Adopt the current set, reduced to an explicit inventory** (no new fonts, no
removals):

1. `Noto Sans Telugu` (variable, wght+wdth) — vendored, Telugu body/figure Latin
2. `Noto Serif Telugu` (variable, wght) — vendored, Telugu display
3. `Libertinus Serif`, `New Computer Modern`, `New Computer Modern Math`,
   `DejaVu Sans Mono` — Typst-embedded (compiler-shipped, pinned by typst wheel)
4. Figure Latin sans source = matplotlib's bundled `DejaVuSans.ttf`
   (pinned by `matplotlib` wheel) — replacing *system* DejaVu Sans dependence
   without changing the rendered typeface

Provenance (byte-exact, 2026-12-17): local files match google/fonts `main`
git-blob SHAs — Sans `e84dfdcd06a9cf32e992ecb96b4f641e8ddf3edd`
(`ofl/notosanstelugu/NotoSansTelugu[wdth,wght].ttf`, 888 808 B), Serif
`2fac5b07ecc07ff007c4cc5d7a4166fc90693c70`
(`ofl/notoseriftelugu/NotoSerifTelugu[wght].ttf`, 543 100 B), computed via
`git hash-object` against the GitHub Contents API. Version 2.005 (name table)
matches upstream release `NotoSansTelugu-v2.005` (google/fonts
`upstream_info.md`, notofonts/telugu @ `af5b949`). SHA-256 recorded in the
manifest (§FA contract).

## 7. Trade-offs, affected surfaces, migration

- **Trade-offs:** vendoring 1.4 MB of fonts into git (accepted: OFL permits
  redistribution; build-time network stays forbidden); figure typeface source
  switches from system DejaVu Sans to matplotlib-bundled DejaVu Sans (same
  typeface family, different provenance — pixel output must be re-verified);
  `ignore_system_fonts` default flip tightens every compile (fail-closed by
  design; revertible in one line per call site).
- **Affected surfaces:** `typst_renderer.py`, `batch_orchestrator.py`,
  `markdown_figures.py`, `master.typ`, CI/pre-commit, AGENTS.md, new
  `fonts/` + `src/uape_layout/font_assurance.py` + `tests/test_font_assurance.py`.
  **Unchanged:** CWC contract/schema/validator/conformance/fuzz suites,
  content front-matter semantics (`font_primary_te` stays data; FA now *checks*
  declared families against the manifest).
- **Owners:** repository maintainer (`kvrstudies-droid`).
- **Migration risk: low; reversibility: high** (each wiring change is an
  isolated default/path edit; fonts/ is additive; no content files modified).

## 8. What would change this decision

1. An accessibility mandate → reopen PDF/UA-1 (trigger already recorded).
2. A second consumer needing different fonts → re-run this gate; font-set
   changes require byte-identity re-verification of the showcase build.
3. Evidence of a shaping defect in the Noto pair (failing FA-SHP control that
   upstream does not fix) → replace font (re-source, re-hash, re-license).
4. Typst dropping PDF/A-2u or variable-font support (changelog watch) →
   reopen standards section.
