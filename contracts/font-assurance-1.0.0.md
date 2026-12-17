# Font Assurance Contract (FA) v1.0.0

- **Contract:** FA-1.0.0 (build-input font assets and renderer font selection)
- **Decision record:** `docs/adr-0003-font-assurance.md` (option C, confidence high)
- **MUST / MUST NOT / SHOULD / MAY:** RFC 2119, capitalized, normative.
- **Falsifiability rule:** every numbered clause appears in the §12 control
  map with at least one test that can fail; `test_contract_matrix_is_enforced`
  fails when a clause is missing from the map or a mapped test does not
  exist. A clause without a failing control is not a clause.

## 1. Scope and precedence

- **R-FA-1.1.** This contract governs **font assets used as build inputs**:
  vendored font files, the font manifest, renderer font selection, fallback
  behavior, and font-driven PDF properties. It does **not** govern content.
- **R-FA-1.2.** CWC v1.0.0 (`contracts/content-wrapping-1.0.0.md`) governs
  content. Where both mention fonts (e.g. front-matter `font_primary_te`),
  the CWC field is **data authored by the writer**; FA governs whether that
  family name resolves to an assured asset. Font work MUST NOT alter CWC
  schema, validator behavior, or conformance results.
- **R-FA-1.3.** Precedence for font matters: this contract > renderer
  configuration (`typst_renderer.py`, `batch_orchestrator.py`,
  `markdown_figures.py`, `master.typ`) > ad-hoc CLI/env settings.
- **R-FA-1.4.** `docs/adr-0004-font-set-triage.md` is the authoritative
  disposition record for every triaged candidate (adopt/reject/defer), and
  MUST retain the corrections of misclassified reference labels (Gupter =
  Latin-only; Chandas/Uttara = Devanagari-only; Gurajada = handwriting).

## 2. Font asset manifest

- **R-FA-2.1.** Every font file used by any repository build MUST have an
  entry in `fonts/manifest.json`. Manifest fields: `family`, `role`
  (`body-te` | `display-te` | `classical-te` | `body-latin` | `body-latin-alt`
  | `math` | `mono` | `figure-latin`),
  `file`, `format` (`.ttf` | `.otf`), `static` (bool), `variable_axes`
  (list, empty for static), `version`, `source_url`, `upstream` (repo +
  release/commit), `git_blob_sha1`, `sha256`, `license` (SPDX id),
  `license_file`, `scripts` (ISO 15924), `fallback_order` (int, lower = tried
  earlier within its script), `embedding` (allowed use), plus the optional
  R-FA-5.4 `required_codepoints` and R-FA-6.4 `desc_asc_ratio_range`.
- **R-FA-2.2.** The manifest MUST be machine-validated by
  `uape_layout.font_assurance.validate_manifest` (pydantic model
  `FontManifest` is the schema; no separate JSON-Schema file is published —
  see non-claims).
- **R-FA-2.3.** Roles MUST map to exactly the fallback order recorded in the
  manifest; `master.typ` and figure code MUST NOT introduce families absent
  from the manifest or the Typst-embedded set.
- **R-FA-2.4.** The manifest license field is an **allowlist**: only
  `OFL-1.1` is admitted (validator + `FA-LIC-001`). GPL-licensed fonts
  (Pothana2000, Vemana2000, Chandas, Uttara, …) MUST NOT enter the manifest
  until the ADR-0004 deferral triggers clear (R-FA-9.5).

## 3. Naming and selection

- **R-FA-3.1.** Fonts MUST be referenced by their cleaned family names —
  Typst trims style suffixes (`Bold`, `Condensed`) and variable suffixes
  (`Variable`, `Var`, `VF`) when unifying families (typst text reference).
- **R-FA-3.2.** Weight, stretch, and style MUST be selected through Typst's
  `weight` / `stretch` / `style` parameters, never by family-name variants.
- **R-FA-3.3.** `typst fonts --variants --font-path fonts --ignore-system-fonts`
  (CLI; typst-cli `args.rs` verifies the flag) MUST list every vendored family.
  In environments without the `typst` CLI (this sandbox: typst-py 0.15.2 only),
  the equivalent enumeration is `typst.Fonts(font_paths=[…], include_system_fonts=False)`.
- **R-FA-3.4.** **Variable-font policy.** Variable font files are ADMITTED
  as vendored (ADR-0003 already ships variable Noto files — ground truth);
  no instancing is required. The manifest's `static` / `variable_axes` MUST
  match the file's `fvar` table (`static == not has_fvar`; axes as sets
  equal), enforced by `check_variable_flags` (`FA-PROV-001` on drift).
  Anek Telugu's rejection (ADR-0004) was on role duplication, never on
  variable status.

## 4. Script and shaping assurance

- **R-FA-4.1.** Documents MUST set `lang`/`region` (`master.typ:60` does);
  `script` MUST remain `auto` — the default and recommended setting (typst
  text reference) — unless a future ADR records otherwise.
- **R-FA-4.2.** Telugu shaping MUST be exercised with real Indic sequences:
  conjunct (క + virama + ష → క్ష), vattulu/subscripts (క + virama + ర),
  matra attachment (అ + ఆ-matra), virama halant, ZWJ (U+200D) and ZWNJ
  (U+200C) in Telugu context. Controls shape with `uharfbuzz` against the
  vendored fonts and MUST produce **no `.notdef` (glyph id 0)** and, for
  conjuncts, MUST resequence (glyph count < codepoint count).
- **R-FA-4.3.** The same sequences shaped against a font WITHOUT Telugu
  coverage (matplotlib-bundled DejaVu Sans) MUST yield `.notdef` — this is the
  negative control proving R-FA-4.2 is not vacuous.

## 5. Glyph coverage assurance

- **R-FA-5.1.** Coverage sets (codepoints) per role are normative:
  - `TELUGU_CORE`: U+0C15–U+0C39 (consonants as present in font),
    U+0C3E–U+0C4C (matras), **U+0C4D virama**, U+0C55, U+0C56,
    U+0C66–U+0C6F (digits), U+0C01–U+0C03 (signs).
  - `LATIN_CORE`: U+0020–U+007E, U+00A0–U+00FF, U+2013, U+2014, U+2018–U+201D,
    U+2022, U+2026, U+20B9 (₹), U+2212 (−).
  - `MATH_OPS`: U+002B, U+003D, U+003C, U+003E, U+00D7, U+00F7, U+2212,
    U+00B1, U+221E, U+2211, U+221B, U+221C, U+2248, U+2264, U+2265, U+221A,
    U+222B, U+2213, U+22EF.
- **R-FA-5.2.** Every `TELUGU_CORE` codepoint MUST be in the cmap of **each**
  vendored Telugu font (checked from the explicit frozen literal, never from
  the font itself). `LATIN_CORE` and `MATH_OPS` MUST be present in the union
  of vendored and Typst-embedded fonts, verified by a compile-and-extract
  probe with `ignore_system_fonts=True` (tofu does not survive extraction).
  Missing coverage fails the gate (`FA-COV-001`).
- **R-FA-5.3.** Silent last-resort fallback MUST NOT be relied upon: because
  Typst emits **no warning** for unfound glyphs when fallback is disabled
  (typst text reference, `fallback` note), coverage MUST be verified from
  cmaps before compile (`uape_layout.typst_preflight.audit_text_font_coverage`
  remains the compile-time backstop).
- **R-FA-5.4.** Entries MAY declare frozen `required_codepoints` — per-family
  extras recorded in the manifest and checked like TELUGU_CORE. The literal
  MUST come from an external requirement (e.g. the incumbent family's
  Telugu-block coverage), **never** from the candidate font's own cmap.
  ADR-0004 set Tiro Telugu's to `[U+0C5D]` (TELUGU LETTER NAKAARA POLLU —
  covered by both Noto families, absent from every other triaged candidate).

## 6. Font metrics assurance

- **R-FA-6.1.** Every vendored font MUST expose: `head.unitsPerEm`,
  `hhea.ascent/descent/lineGap`, `OS/2.sTypoAscender/sTypoDescender/
  sTypoLineGap`, `OS/2.usWinAscent/usWinDescent`, `OS/2.fsSelection` (with
  USE_TYPO_METRICS, bit 7, set), and `OS/2.sxHeight/sCapHeight`
  (OpenType ≥ v4 fonts). Absent required fields fail (`FA-MET-001`).
- **R-FA-6.2.** Consistency rules (per vendored font):
  `sTypoAscender == hhea.ascent`, `sTypoDescender == hhea.descent`,
  `sTypoLineGap == hhea.lineGap`, `usWinAscent >= sTypoAscender`,
  `usWinDescent >= |sTypoDescender|`, `0.40 <= |sTypoDescender| /
  sTypoAscender <= 0.75`, `sTypoLineGap >= 0`.
  Violations fail (`FA-MET-002`). Rules are pure functions of metric
  dictionaries so negative controls can feed synthetic violations.
- **R-FA-6.3.** Layout probe: a compiled probe document containing mixed
  Telugu + Latin + math at `par(leading: 0.65em)` MUST place every text span
  bbox inside the page mediabox (tolerance 1 pt) — the clipping control
  (`FA-LAY-001`). `top-edge`/`bottom-edge` remain at Typst defaults (not set
  anywhere in tree; changing them requires an ADR amendment).
- **R-FA-6.4.** The `|desc|/asc` rule defaults to `[0.40, 0.75]`. A family
  whose design metrics legitimately differ MAY declare a scoped
  `desc_asc_ratio_range` in the manifest (bounds validated `0 < lo < hi < 2`).
  Tiro Telugu: `[0.28, 0.38]` for its book metrics (typo 755/−245,
  lineGap 794 — Murty Classical Library book setting, ADR-0004). The default
  bounds still apply to every family without a scoped range.

## 7. Fallback policy

- **R-FA-7.1.** Ordered fallback (manifest `fallback_order`):
  Telugu → `Noto Sans Telugu` / `Noto Serif Telugu` (vendored); Latin prose →
  `Libertinus Serif` (Typst-embedded); math → `New Computer Modern Math`
  (Typst-embedded); mono → `DejaVu Sans Mono` (Typst-embedded); figure labels →
  (`<Telugu family>` , `DejaVu Sans` sourced from matplotlib's bundled
  `DejaVuSans.ttf`, never from the OS); classical/emphasis Telugu →
  `Tiro Telugu` (vendored, opt-in per R-FA-7.4).
- **R-FA-7.2.** Renderer entry points MUST compile with
  `ignore_system_fonts=True` (fail-closed default). Passing
  `ignore_system_fonts=False` MUST require an explicit per-call opt-out and is
  forbidden for archival/CI builds.
- **R-FA-7.3.** `covers` regexes MUST NOT be introduced without an ADR
  amendment (regex grammar is restricted to one dot/letter/class — typst text
  reference — and implicit coverage defeats FA-COV).
- **R-FA-7.4.** Document opt-in: `master.typ` inserts the schema-validated
  front-matter families `font_primary_te` / `font_sans_te` (CWC-allowed
  fields flowing through `ir_json`) into the Telugu slots of the font list,
  ahead of the default `Noto Sans Telugu` tail. When both fields are unset
  the font list MUST equal the pre-ADR-0004 tuple exactly (byte-stable
  default — verified by A/B). A family outside the assured inventory fails
  the render at the Typst unknown-family preflight (`font/unknown-family`,
  fail-closed).

## 8. PDF and accessibility policy

- **R-FA-8.1.** Required output standard: **PDF/A-2u** (`pdf_standards=
  ["a-2u"]`), with subset embedding and ToUnicode verified by the existing
  `qa_gate` (`fonts_all_embedded`, `fonts_all_unicode_mapped`). FA probe docs
  MUST compile under `a-2u` (`FA-PDF-001`).
- **R-FA-8.2.** **PDF/UA-1: deferred with trigger** (ADR-0003 §5): Typst
  supports `ua-1` (verified) but the corpus fails it today — equations have no
  alt-text channel and `master.typ` sets no document title. Reopen on first
  accessibility requirement or a CWC amendment adding equation alt text.
  The failing probes are executable negative controls (`FA-PDF-002`).
- **R-FA-8.3.** **PDF/X-4: out of scope.** Typst implements no PDF/X standard
  (PDF reference standards list); any future X-4 requirement is an external
  preflight, recorded by ADR amendment.
- **R-FA-8.4.** Tagged PDF MUST remain enabled (Typst default; never pass
  `--no-pdf-tags`).

## 9. Licensing and provenance

- **R-FA-9.1.** Every vendored font MUST have: an authoritative `source_url`
  (google/fonts path), `upstream` (notofonts repo + release), `git_blob_sha1`
  matching the GitHub Contents API, `sha256` matching file bytes, an SPDX
  license id, and a vendored license file (`fonts/OFL.txt`, SIL OFL 1.1,
  verbatim from google/fonts).
- **R-FA-9.2.** No font may be added, swapped, or upgraded without
  re-recording source, version, license, and SHA-256 (re-provenance).
- **R-FA-9.3.** Build-time network fetch of fonts is **forbidden**; fonts are
  vendored. CI MUST NOT download fonts (no font URL appears in CI or code —
  grep-enforced by `test_font_assurance_no_network_font_fetch`).
- **R-FA-9.4.** Redistribution obligations: OFL requires the license accompany
  copies — `fonts/OFL.txt` (Noto) and `fonts/OFL-TiroTelugu.txt` (Tiro) are
  committed alongside their fonts. No Reserved Font Names are declared in
  either OFL text (Tiro: RFN applies only to names "specified as such after
  the copyright statement(s)" — none are); no Modified Versions are produced
  by this repository.
- **R-FA-9.5.** **GPL deferral.** GPL-licensed font files MUST NOT be
  vendored or shipped in the wheel until BOTH ADR-0004 triggers clear in
  writing: (T1) authoritative byte-provenance for the file (SHA-256 +
  git-blob verified against a reachable upstream of record — defunct
  `fedorahosted.org/pothana_vemana` does not qualify), and (T2) written
  confirmation that wheel bundling + PDF embedding satisfy GPL-2.0+with-font-
  exception redistribution duties (and that the file's `fsType` permits
  embedding). Enforced mechanically by the R-FA-2.4 license allowlist.

## 10. Determinism and CI

- **R-FA-10.1.** CI MUST run `python -m uape_layout.font_assurance check`
  (manifest + provenance + coverage + shaping + metrics + probes) and
  `pytest tests/test_font_assurance.py` as part of the contract gate.
- **R-FA-10.2.** Builds are deterministic across machines iff
  R-FA-7.2 holds: font sources = vendored `fonts/` + Typst-embedded +
  matplotlib-bundled, all pinned by the dependency lock (`pyproject.toml`).
- **R-FA-10.3.** Failure codes and exit behavior: CLI `check` exits 0
  (pass), 1 (one or more `FA-*` failures), 2 (usage/internal error). Codes:
  `FA-FMT-001` (format), `FA-PROV-001` (provenance/hash/license),
  `FA-COV-001` (coverage), `FA-SHP-001` (shaping/.notdef),
  `FA-MET-001`, `FA-MET-002` (metrics), `FA-LAY-001` (clipping),
  `FA-PDF-001`, `FA-PDF-002` (PDF standard), `FA-SYS-001` (system-font dependence),
  `FA-NET-001` (network fetch), `FA-DOC-001` (contract↔test matrix),
  `FA-LIC-001` (license outside the OFL allowlist — R-FA-2.4/9.5).

## 11. Security

- **R-FA-11.1.** Vendored font files are third-party binaries parsed on every
  gate run: parsing MUST use lazy reads (`fontTools.ttLib.TTFont(..., lazy=True)`)
  and MUST be bounded — files larger than **4 MiB** are rejected
  (`FA-PROV-001`) before parse.
- **R-FA-11.2.** Font files MUST come only from `fonts/` (manifest paths);
  code MUST NOT open font paths outside the manifest (no glob-scanning of the
  workspace, no temp-dir fonts except in tests constructing synthetic
  negative controls).

## 12. Tests and conformance (clause ↔ control map)

Every numbered clause appears exactly once; `test_contract_matrix_is_enforced`
parses this table, asserts each mapped test exists in `tests/`, and asserts
every bolded `R-FA-*` clause id in this document appears in this table.

| Clause | Positive control | Negative control |
| --- | --- | --- |
| R-FA-1.1 | `test_valid_minimal_file_accepts` (CWC accept path unchanged) | `test_errors_dominate_quarantine_flags` (CWC verdict semantics unchanged) |
| R-FA-1.2 | `test_valid_minimal_file_accepts` | `test_manifest_rejects_unknown_field` (FA never widens schemas) |
| R-FA-1.3 | `test_renderer_entry_points_ignore_system_fonts` | `test_renderer_coverage_gate_fails_with_no_fonts` |
| R-FA-1.4 | `test_adr0004_corrections_documented` | `test_adr0004_corrections_documented` (drift in either direction fails it) |
| R-FA-2.4 | `test_manifest_validates_against_repo_fonts` | `test_manifest_rejects_gpl_license` |
| R-FA-2.1 | `test_manifest_validates_against_repo_fonts` | `test_manifest_rejects_unknown_role`; `test_manifest_rejects_woff2_format` |
| R-FA-2.2 | `test_manifest_validates_against_repo_fonts` | `test_manifest_rejects_unknown_field` |
| R-FA-2.3 | `test_master_template_font_list_is_assured` | `test_font_list_checker_rejects_unknown_family` |
| R-FA-3.1 | `test_vendored_family_names_are_suffix_clean` | `test_manifest_rejects_family_with_style_suffix` |
| R-FA-3.2 | `test_no_style_suffix_families_in_typst_sources` | `test_manifest_rejects_family_with_style_suffix` |
| R-FA-3.3 | `test_manifest_families_enumerable_via_bindings` | — (enumeration emptiness covered by `test_manifest_validates_against_repo_fonts`) |
| R-FA-3.4 | `test_manifest_variable_consistency` | `test_manifest_variable_consistency_detects_drift` |
| R-FA-4.1 | `test_master_template_sets_lang_and_region` | — (`script: auto` is a default; absence of override asserted positively) |
| R-FA-4.2 | `test_telugu_conjunct_vattulu_matra_shape_clean` | — (see R-FA-4.3) |
| R-FA-4.3 | — (see R-FA-4.2) | `test_non_telugu_font_yields_notdef` |
| R-FA-5.1 | `test_coverage_sets_are_explicit_sentinels` | `test_coverage_detects_uncovered_codepoint` |
| R-FA-5.2 | `test_coverage_sets_covered_by_vendored_fonts` | `test_coverage_detects_uncovered_codepoint` |
| R-FA-5.3 | `test_extraction_probe_covers_latin_and_math` | `test_extraction_probe_detects_uncovered_codepoint` |
| R-FA-5.4 | `test_tiro_required_codepoints_present` | `test_required_codepoints_detect_missing` |
| R-FA-6.1 | `test_metrics_fields_present_on_vendored_fonts` | `test_metric_rules_reject_synthetic_violations` |
| R-FA-6.2 | `test_metric_rules_hold_on_vendored_fonts` | `test_metric_rules_reject_synthetic_violations` |
| R-FA-6.3 | `test_probe_document_spans_stay_inside_page` | `test_probe_clipping_failure_is_detected` |
| R-FA-6.4 | `test_family_metric_bounds_admit_tiro` | `test_family_metric_bounds_reject_outside` |
| R-FA-7.1 | `test_master_template_font_list_is_assured` | `test_font_list_checker_rejects_unknown_family` |
| R-FA-7.2 | `test_renderer_entry_points_ignore_system_fonts` | `test_renderer_coverage_gate_fails_with_no_fonts` (existing control in `test_fig_canov_critic.py`) |
| R-FA-7.3 | `test_no_covers_regex_in_typst_sources` | `test_covers_grep_detects_synthetic_source` |
| R-FA-7.4 | `test_master_font_override_wired`; `test_document_font_opt_in_renders_tiro` | `test_unknown_font_opt_in_fails_closed` |
| R-FA-8.1 | `test_probe_compiles_pdf_a2u` | `test_pdf_a2u_probe_fails_on_missing_fonts` |
| R-FA-8.2 | — (deferral is the decision) | `test_pdf_ua1_fails_on_corpus_gap` |
| R-FA-8.3 | `test_pdf_x4_standard_rejected_by_typst` | — (rejection *is* the control) |
| R-FA-8.4 | `test_pdf_tags_not_disabled` | `test_pdf_tags_grep_detects_synthetic_source` |
| R-FA-9.1 | `test_manifest_provenance_matches_files` | `test_tampered_font_fails_provenance` |
| R-FA-9.2 | `test_manifest_records_source_version_license_hash` | `test_tampered_font_fails_provenance` |
| R-FA-9.3 | `test_no_network_font_fetch` | `test_network_grep_detects_synthetic_source` |
| R-FA-9.4 | `test_license_file_vendored_and_matches_hash` | `test_license_missing_fails_provenance` |
| R-FA-9.5 | `test_run_gate_returns_no_issues` | `test_manifest_rejects_gpl_license` |
| R-FA-10.1 | `test_run_gate_returns_no_issues` | `test_run_gate_detects_tampered_copy` |
| R-FA-10.2 | `test_renderer_entry_points_ignore_system_fonts` | `test_renderer_coverage_gate_fails_with_no_fonts` |
| R-FA-10.3 | `test_failure_codes_documented_and_stable` | `test_failure_codes_missing_from_module_fail` |
| R-FA-11.1 | `test_oversize_font_rejected_before_parse` | `test_oversize_font_rejected_before_parse` (the rejection is the failing control) |
| R-FA-11.2 | `test_manifest_rejects_path_traversal_file` | `test_manifest_rejects_path_traversal_file` |
| matrix | `test_contract_matrix_is_enforced` | `test_contract_matrix_is_enforced` (drift in either direction fails it) |

## 13. Non-claims (FA-1.0.0)

- **NC-FA-1.** No claim of PDF/UA-1, PDF/X-4, WCAG, or any accessibility
  certification (see R-FA-8.2/8.3).
- **NC-FA-2.** No claim that cmap coverage + HarfBuzz shaping equals
  linguistic correctness of Telugu text; FA detects missing-glyph and
  substitution *mechanisms*, not prose quality.
- **NC-FA-3.** No claim of visual identity across font *upgrades*: changing a
  vendored font requires re-running the showcase byte-identity build and
  re-recording hashes (R-FA-9.2).
- **NC-FA-4.** FontBakery profiles are **not** run (optional external tool;
  not a dependency); no upstream-foundry certification is claimed for Noto.
- **NC-FA-5.** No published JSON-Schema file for the manifest (the pydantic
  model is the schema); MAY be added if an external consumer appears.
- **NC-FA-6.** Typst package font rules (typst.app/docs/general/packages) are
  **UNVERIFIED** (page unfetchable this session); the only package rule this
  contract relies on is empirical: zero font files under `vendored_packages/`.
- **NC-FA-7.** FA bounds are engineering gates, not rendering-time SLAs;
  probe compiles are correctness controls, not performance benchmarks.
