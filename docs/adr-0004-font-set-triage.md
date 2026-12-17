# ADR-0004: Font-set triage and expansion — candidate dispositions

- **Status:** Accepted (decision gate — committed BEFORE any implementation)
- **Date:** 2026-12-17
- **Supersedes:** nothing; extends the ADR-0003 font set under FA-1.0.0
- **Phase:** Font-set triage (Plan → Triage → Decide → **here** → Implement → Verify)

## 1. Context

A font reference list proposed 15 additional candidates (body: Tiro Telugu,
Anek Telugu, Hind Guntur; headings: Suranna, Gurajada, Peddana, Gupter,
Ramabhadra, Mallanna, Mandali, NATS; classical: Chandas, Uttara, Pothana2000,
Vemana2000). The list is a **candidate input, not authority**. Every candidate
was verified at official sources and against the frozen FA-1.0.0 controls
(TELUGU_CORE 86-codepoint cmap, HarfBuzz shaping probes, metric rules,
per-font isolated PDF/A-2u compile probe, license/provenance). Branch:
`arena/0ef20f2a-uape` (no deviation).

## 2. Corrections to the reference's labels (confirmed at source)

| Claim | Verdict | Source evidence |
| --- | --- | --- |
| Gupter is a Telugu font (or "Latin + Devanagari") | **REFUTED/CONFIRMED-AGAINST**: Gupter is **Latin-only** — Google Fonts `METADATA.pb` subsets = `latin, menu`; cmap probe found **0 Telugu and 0 Devanagari codepoints**; description: "condensed serif … early 20th century English fonts". There is no Devanagari either. | `ofl/gupter/METADATA.pb`; cmap of `Gupter-Regular.ttf` |
| Chandas is a Telugu/classical-Indology asset | **REFUTED**: Chandas is **Devanagari-only** (Southern/Bombay style), designed for Vedic/Classical Sanskrit, 4,347 glyphs, Mihail Bayaryn, GPL. No Telugu coverage. Not in google/fonts. | Wikipedia "Chandas (typeface)"; Luc Devroye designer page |
| Uttara is a Telugu/classical-Indology asset | **REFUTED**: Uttara is the Northern/Calcutta-style **Devanagari** companion to Chandas, same designer, GPL. No Telugu. Not in google/fonts. | freedevanagarifonts listing; Luc Devroye |
| Gurajada is a serif heading font | **REFUTED**: Gurajada is a **Telugu handwriting** font ("suitable for headings, posters, and invitations"). | `ofl/gurajada/DESCRIPTION.en_us.html` |
| Pothana2000/Vemana2000 are current, verifiable assets | **PARTIALLY REFUTED**: upstream `fedorahosted.org/pothana_vemana` is defunct; homepage `kavya-nandanam.com` legacy; distributions persist only as distro packages. | Fedora Fonts SIG pages |
| FA-1.0.0 vendored a *static* Noto Sans Telugu | **REFUTED**: both vendored Noto files are **variable** (`fvar`: Sans wght 100–900 + wdth 62.5–100; Serif wght 100–900). The manifest already records this as `static: false` + `variable_axes`; R-FA-3.4 (added here) now enforces `fvar` consistency mechanically. | fontTools `fvar` probe on `fonts/*.ttf`; `fonts/manifest.json` |
| Older Telugu fonts may lack 0C55/0C56/0C34/0C5D | **CONFIRMED**: 0C34 = TELUGU LETTER LLLA, 0C5D = TELUGU LETTER NAKAARA POLLU (both assigned, Unicode 18.0). Noto covers all four; among candidates only Tiro Telugu covers 0C5D; Peddana lacks 0C34. | Unicode chart U0C00; per-candidate cmap probes |

## 3. Role matrix (repository's actual needs)

Evidence: `master.typ:63` font list; `november_2026_current_affairs_master_manuscript.md`
(Telugu digits on **147 lines**; `statistic_callout` blocks present);
manifest roles; no poster/invitation/śloka/classical content in the repo.

| Role | Status | Filled by |
| --- | --- | --- |
| body serif (Telugu + Latin) | **Filled** | Noto Serif Telugu (vendored) + Libertinus Serif (Typst-embedded) |
| body sans (Telugu + Latin) | **Filled** | Noto Sans Telugu (vendored, in `master.typ`) + Latin fallback |
| heading serif / heading sans | **Filled** | Noto Serif/Sans Telugu bold (current usage) |
| classical / Indology + Telugu emphasis (italic) | **Gap** — no classical face; **no Telugu italic exists in the set** (repo has no italic capability for Telugu prose) | *decision: see §5* |
| display / callout | **Filled-adequately** — `statistic_callout` renders in body fonts; no candidate that passes TELUGU_CORE offers a distinct display role | Noto faces |
| handwriting / invitation | **No use case** in repository content | — |
| math / mono / Latin-only | **Filled** | New CM Math, DejaVu Sans Mono, Libertinus Serif |

## 4. Verification summary (per candidate; full probes in §7)

All google/fonts candidates: OFL-1.1 confirmed (`METADATA.pb license: "OFL"`,
OFL.txt vendored upstream, name ID 13 OFL boilerplate), fsType = 0
(embedding permitted), git-blob SHA-1 captured for provenance.

| Candidate | Script | TELUGU_CORE miss (of 86) | Shaping | Metric violations | Isolated a-2u probe | Latin miss (of 201) |
| --- | --- | --- | --- | --- | --- | --- |
| **Tiro Telugu** (Reg+Ital) | Telugu+Latin | **0** (only candidate with 0C5D) | clean, resequences | desc/asc 0.325 outside default [0.40,0.75] (book metrics, lineGap 794) | **PASS** | 0 |
| Anek Telugu (variable) | Telugu+Latin | **0** | clean | none | PASS | 0 |
| Hind Guntur (5 weights) | Telugu+Latin | **11 — all Telugu digits 0C66–0C6E + 0C5A** | clean | none | **FAIL** (`౦` undisplayable) | 1 |
| Suranna | Telugu(+weak Latin) | 1 (0C5A) | clean | USE_TYPO unset | PASS | 74 |
| Gurajada (handwriting) | Telugu(+Latin) | 1 (0C5A) | clean | USE_TYPO unset | PASS | 10 |
| Peddana | Telugu(+weak Latin) | 2 (**0C34**, 0C5A) | clean | USE_TYPO unset | PASS | 82 |
| Ramabhadra | Telugu(+weak Latin) | 1 (0C5A) | clean | USE_TYPO unset | PASS | 87 |
| Mallanna | Telugu(+weak Latin) | 1 (0C5A) | clean | USE_TYPO unset | PASS | 87 |
| Mandali | Telugu(+weak Latin) | 1 (0C5A) | clean | USE_TYPO unset | PASS | 87 |
| NATS (handwriting) | Telugu(+weak Latin) | 2 (0C1F, 0C5A) | clean | USE_TYPO unset | PASS | 2 |
| Gupter | **Latin only** | **86 (all)** | all probes `.notdef` | desc/asc 0.278 | **FAIL** (క undisplayable) | 0 |
| Chandas | **Devanagari only** | n/a — no Telugu cmap | n/a | n/a | n/a (wrong script) | n/a |
| Uttara | **Devanagari only** | n/a — no Telugu cmap | n/a | n/a | n/a (wrong script) | n/a |
| Pothana2000 | Telugu (+Latin/Devanagari) | **not verifiable** — no file obtainable from an authoritative, reachable source | — | — | — | — |
| Vemana2000 | Telugu (+Latin/Devanagari) | **not verifiable** — same | — | — | — | — |

License/provenance outcomes:

- **OFL-1.1 (google/fonts, blob-verifiable):** Tiro Telugu (v1.53, upstream
  `github.com/TiroTypeworks/Indigo`, no RFN declared — OFL.txt states names
  are RFN only "if specified after the copyright statement(s)", none are),
  Anek, Hind Guntur, Suranna, Gurajada, Peddana, Ramabhadra, Mallanna,
  Mandali, NATS, Gupter.
- **GPL family (deferred):** Pothana2000 / Vemana2000 — "GPL V.2 or later
  (with Font Exception)" per Fedora Fonts SIG; upstream
  `fedorahosted.org/pothana_vemana` **defunct**; no authoritative reachable
  source for byte-verification; **wheel redistribution of GPL font files is
  not resolved in writing**; iText historically refused to embed Pothana2000
  ("cannot be embedded due to licensing restrictions" — fsType history).
- **GPL family (rejected on script anyway):** Chandas / Uttara —
  "released under GNU General Public License … Latin and Cyrillic glyphs
  added from DejaVu … modified according to GPL"; wrong script regardless.

## 5. Decision gate (weighted; per role, scores 1–5, weights sum 100)

Dimensions: role necessity (20) · coverage vs frozen TELUGU_CORE (16) ·
license+provenance clarity (16) · distinctness from filled roles (12) ·
metrics/line-layout integration (10) · shaping quality (10) · capability
uniqueness (8) · upstream liveness (8).

**Rule:** adopt the challenger only if it beats the incumbent by ≥ 5 points
AND every stop condition is clear.

| Role | Option | Scores (n,cov,lic,dup,met,shp,cap,up) | Weighted /100 |
| --- | --- | --- | --- |
| classical + Telugu italic | **C1 adopt Tiro Telugu** | 3,5,5,5,3,5,5,5 | **88.0** |
| | C0 Noto Serif serves | 3,5,5,2,5,5,1,5 | 78.4 |
| | C2 Pothana2000 | 2,2,1,4,2,2,2,1 | 40.0 (stop conditions fired) |
| | C3 Chandas/Uttara | 1,1,1,4,1,1,2,2 | 30.4 (ineligible: wrong script) |
| body sans | B1 keep Noto Sans Telugu | 5,5,5,5,5,5,4,5 | **98.4** |
| | B2 Anek Telugu | 5,5,5,1,5,5,3,5 | 87.2 |
| | B3 Hind Guntur | 5,1,5,1,5,5,3,4 | 72.8 (coverage fail) |
| heading/display | H1 keep Noto bold | 2,5,5,5,5,5,3,5 | 87.6 |
| | H2 Suranna/Peddana/Mallanna/Mandali/Ramabhadra | 2,1,5,1,1,5,2,5 | 56.4 |
| handwriting | W1 keep none | 1,5,5,5,5,5,1,5 | 78.0 |
| | W2 Gurajada / NATS | 1,1or2,5,4,1,5,2,5 | 55.0 |
| Latin heading | L1 keep Libertinus | 1,5,5,5,5,5,3,5 | 84.0 |
| | L2 Gupter | 1,1,5,1,2,1,1,5 | 42.0 |

**Decision (per role):**

1. **Classical/Indology + Telugu italic → ADOPT Tiro Telugu** (Regular +
   Italic). Margin +9.6 ≥ 5; every stop condition clear (license, provenance,
   role, coverage, shaping, metrics handled by family-scoped bounds).
2. **Body sans → keep Noto Sans Telugu; REJECT Anek Telugu** (role
   duplication — Noto Sans Telugu is already variable with a wider width
   axis; no UI product exists) and **REJECT Hind Guntur** (TELUGU_CORE
   failure: no Telugu numerals — disqualifying for this repository's content).
3. **Heading/display → keep Noto faces; REJECT** Suranna, Peddana, Mallanna,
   Mandali, Ramabhadra (all fail TELUGU_CORE on 0C5A, unset
   USE_TYPO_METRICS, Latin coverage 74–87/201 missing, single-weight
   duplication of filled roles).
4. **Handwriting → REJECT** Gurajada (reference mislabeled it as serif
   heading) and NATS (also fails core): no repository use case
   (no posters/invitations), USE_TYPO unset.
5. **Latin heading → REJECT** Gupter (0 Telugu, 0 Devanagari; duplicates
   Libertinus).
6. **Classical Devanagari → REJECT** Chandas and Uttara (wrong script —
   they provide no Telugu coverage; reference labels corrected §2).
7. **Classical Telugu GPL → DEFER-WITH-TRIGGER** Pothana2000 and
   Vemana2000. Triggers (both required): (T1) an authoritative, reachable
   upstream/archive yields the font bytes for SHA-256 + git-blob
   verification, and (T2) written legal confirmation that bundling the
   GPL-2.0+with-font-exception file inside the wheel (and embedding it in
   PDFs) satisfies the redistribution obligations. If fsType forbids
   embedding, the font is rejected outright under FA embedding rules.

## 6. Contract consequences (implemented only after this gate)

- FA-1.0.0 extension, not a fork: role `classical-te`; license allowlist
  (OFL-1.1 only → `FA-LIC-001`); per-family `required_codepoints`
  (Tiro: `[0x0C5D]` — frozen from the *incumbent's* Telugu-block coverage,
  not derived from Tiro's own cmap); per-family `desc_asc_ratio_range`
  (Tiro: [0.28, 0.38] for its book metrics: typo 755/−245, lineGap 794);
  `variable` flag must match `fvar` presence; variable-font policy clause.
- **Variable-font policy (recorded):** variable files are ADMITTED as
  vendored — ADR-0003 already shipped variable Noto files (ground truth);
  no instancing is required; axes are recorded in the manifest; Typst 0.15
  renders them (suffix trimming unifies static/variable). Anek Telugu was
  rejected on role duplication, **not** on variable status.
- Template wiring: `master.typ` reads the existing, CWC-allowed
  `font_primary_te` front-matter field (flows schema → `ir_json` → template)
  so documents can opt into Tiro; **the default path stays byte-identical**
  (non-regression outranks unconditional wiring; §8).
- Docs: this ADR is the authoritative correction record for the reference's
  mislabels; AGENTS.md and the font-assurance skill point at it.

## 7. Evidence commands

```bash
git -C /tmp/gf ls-tree HEAD ofl/tirotelugu/            # upstream blob SHAs
git hash-object fonts/TiroTelugu-*.ttf                  # == tree SHAs
python -m uape_layout.font_assurance check              # extended gate
python -m pytest tests/test_font_assurance.py -q        # extended controls
# per-candidate: cmap vs TELUGU_CORE, hb.shape probes, metric_rule_violations,
# isolated typst a-2u probe (font_paths containing ONLY that family)
```

## 8. Migration risk, reversibility, what would change this decision

- **Migration risk: low.** Additive vendoring; default font list unchanged;
  A/B compile with no `font_primary_te` must remain byte-identical to
  `7bbaf68` output (verified in Phase 5).
- **Reversibility: high.** Removing Tiro = drop2 files + 2 manifest rows +
  role clause; documents that opted in fall back to Noto (declared fallback
  list keeps Noto Sans Telugu as final Telugu entry).
- **Would change the decision:** a concrete classical/śloka publishing
  requirement superseding Tiro (re-score C1); Anek gaining a distinct UI
  product role; any trigger T1/T2 clearing for Pothana/Vemana; a candidate
  passing TELUGU_CORE *and* offering a genuinely unfilled role.

## 9. Non-claims

No legal advice (GPL deferral is a risk posture, not a clearance) · no
aesthetic ranking beyond role fitness · no claim that rejected fonts are
poorly designed — only that they fail coverage/role/license gates ·
visual-regression baselines cover default-path identity, not specimen
comparisons of rejected candidates · Chandas/Uttara were not downloaded
(wrong script; no Telugu cmap to test).
