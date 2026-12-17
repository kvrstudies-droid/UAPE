---
name: font-assurance
description: Design and enforce a font assurance contract between a repository, a Typst renderer, a content pipeline, and external font assets — provenance, coverage, shaping, metrics, PDF standards, determinism — with a falsifiable gate.
---

# Skill: font-assurance

Reusable method used to produce ADR-0003 + FA-1.0.0 (UAPE). Use whenever a
document build must prove *which fonts it used, that they cover the scripts,
and that any machine renders the same bytes* — evidence rather than taste.
This is an assurance contract, not a font selector.

## Inputs (all required; stop and name gaps if missing)

1. Official docs for the **pinned** toolchain, fetched and quoted (Typst text
   + PDF references, changelog for the pinned version, CLI source for flags).
   Repo pins older than latest → record the delta, do not design for latest.
2. The font inventory with **source + version + license + SHA-256** for every
   file (byte-verified against the authoritative repo, e.g. api.github.com
   contents, never a mirror).
3. Script requirements as explicit codepoint sets (frozen literals: Telugu
   core, Latin core, math operators) with Unicode chart citations.
4. Renderer entry points with file:line evidence (defaults, font_paths
   plumbing, coverage preflight, PDF standards flags).
5. A decision gate recorded in an ADR **before any implementation**.
6. Stop conditions stated up front; if any fails, stop and say which:
   non-authoritative source · unclear license/embedding · unknown Typst
   version · unclear PDF standard · unclear script coverage · no documented
   font dir/build command · CI cannot provision fonts deterministically.

## Decision matrix (weighted; score every option, highest wins)

Dimensions used in ADR-0003 (weights sum 100): provenance verifiability (18)
· script coverage assurance (16) · determinism/machine-independence (14) ·
renderer integration cost (12) · licensing clarity (10) · CI reproducibility
(10) · maintenance burden (8) · PDF/standards alignment (6) ·
reversibility (6). Adversarial check: can the runner-up satisfy every stop
condition? If not, say why in one paragraph.

## Font set disposition (template)

| Family | Disposition | Why |
| --- | --- | --- |
| Noto Sans/Serif Telugu | vendored in `fonts/` (byte-verified, OFL.txt) | script coverage with provenance |
| Tiro Telugu Regular/Italic | vendored (`classical-te`, ADR-0004) | only full-core candidate with U+0C5D + Telugu italic; document opt-in via `font_primary_te` |
| Libertinus Serif, New CM, NcM Math, DejaVu Sans Mono | Typst-embedded | no files on disk; enumerated via bindings |
| DejaVu Sans | matplotlib-bundled (`figure_latin`) | figure label Latin |
| system/OS fonts | excluded (`ignore_system_fonts=True`) | machine independence |

## Candidate triage (extension added by ADR-0004 — why)

When a reference list proposes *more* fonts, triage **per role, not per
font**: build a role matrix from actual repo content (grep the manuscript
for digits/callouts/posters), verify every candidate against the frozen
controls (cmap vs TELUGU_CORE, HarfBuzz probes, metric rules, isolated
a-2u probe — one font per `font_paths` or fallback masks failures), then
score options per role (necessity 20 · coverage 16 · license+provenance 16 ·
anti-duplication 12 · metrics 10 · shaping 10 · capability 8 · upstream 8;
adopt only if the challenger beats the incumbent by ≥5 and no stop
condition fires). Two policy rules the triage produced:

- **Variable fonts are admitted as vendored** (R-FA-3.4): no instancing;
  `static`/`variable_axes` must match `fvar`; rejection of a variable
  candidate must be on role/coverage grounds, never variable-ness.
- **License allowlist OFL-1.1 only** (R-FA-2.4, `FA-LIC-001`): GPL fonts
  enter only after written triggers clear (R-FA-9.5) — provenance from a
  defunct upstream never qualifies.

## Manifest template (`fonts/manifest.json`)

```json
{
  "manifest_version": "1.0.0",
  "contract": "FA-1.0.0",
  "typst_version": "0.15.2",
  "fonts": [{
    "family": "Noto Sans Telugu", "file": "NotoSansTelugu.ttf",
    "format": ".ttf", "role": "body-te", "version": "2.005",
    "source_url": "https://github.com/google/fonts/...", "upstream": {...},
    "license": "OFL-1.1", "license_file": "OFL.txt", "license_sha256": "...",
    "sha256": "...", "git_blob_sha1": "...", "fs_type": 0,
    "upem": 1000, "typo_ascender": 869, "typo_descender": -483,
    "typo_line_gap": 0, "win_ascent": 869, "win_descent": 483,
    "variable": true, "glyphs": 1247, "scripts": ["telu"]
  }],
  "embedded_families": [{ "family": "...", "source": "typst-py 0.15.2" }],
  "figure_latin": { "family": "DejaVu Sans", "source": "matplotlib" },
  "fallback_order": ["Noto Sans Telugu", "Libertinus Serif", "NcM Math", "DejaVu Sans Mono"]
}
```

Closed schema (pydantic, `extra=forbid`): bare filenames only (no paths),
format ∈ {.ttf, .otf} (`.woff2` rejected), roles from a fixed set,
family names free of style suffixes (Bold/Condensed/Variable/…).

## Commands

```bash
# FA gate (exit 0 pass / 1 fail / 2 usage)
PYTHONPATH=src:. python -m uape_layout.font_assurance check

# Controls
PYTHONPATH=src:. python -m pytest tests/test_font_assurance.py -q   # 46 controls
PYTHONPATH=src:. python -m pytest -q                                # full suite

# CLI equivalents (typst binary may be absent; bindings are authoritative)
typst fonts --variants            # enumerate families/variants (args.rs verified)
```

## Positive / negative controls (one pair per MUST — see contract §12)

- provenance: sha256+blob match vs **tampered byte** → FA-PROV-001
- coverage: vendored cmap ⊇ Telugu core vs **synthetic U+1C89** → FA-COV-001
  (under PDF/A-2u Typst refuses to compile undisplayable text — stronger than
  extraction checking)
- shaping: conjunct/vattu/matra resequence, no `.notdef` vs **Latin font fed
  Telugu** → `.notdef` detected
- metrics: USE_TYPO_METRICS, typo==hhea, win≥typo, 0.40≤desc/asc≤0.75 vs
  **mutated metrics** → rule fires
- layout: probe document spans inside page vs **synthetic out-of-page span**
- PDF: a-2u compile probe passes vs **empty font dir** → FA-PDF-001;
  PDF/UA-1 fails with reason (deferred-with-trigger); `x-4` rejected by Typst
- determinism: renderer/figure entry points default `ignore_system_fonts=True`
  vs **explicit `font_paths=[]`** → coverage preflight fails
- matrix: every contract clause mapped; drift either direction fails

## Exit criteria

- ADR decision gate recorded before implementation (separate commit).
- Every numbered clause has a mapped control; matrix test green.
- FA gate exit 0; full suite green; CWC suite untouched (fonts are build
  inputs, never content semantics).
- A/B: old vs new template byte-identical PDF (phash distance 0, SSIM 1.0).
- CI runs the same gate step; pre-commit hook green; grep sweeps clean
  (no `covers:`, no `--no-pdf-tags`, no network font fetch, no style-suffix
  families, no `script:` override).
- Fonts committed with manifest; wheel ships `share/uape_layout/fonts`.

## Non-claims

No font *design* validation (FontBakery not adopted) · no PDF/UA-1 or PDF/X
certification (trigger/deferred per ADR-0003 §5) · no layout engine
correctness guarantee beyond the probe document · no OCR/text-layer fidelity
beyond extraction probes · no coverage guarantee for scripts outside the
frozen sets · embedded font internals not inspectable (`path=None` —
extraction-probe only) · HarfBuzz probes cover listed sequences, not all
Indic shaping rules.
