# AGENTS.md — repository instructions for agents

This repository enforces the `repo-governance` skill for every AI coding task.
Read `.agents/skills/repo-governance/SKILL.md` before acting. Use its templates:
`.agents/skills/repo-governance/references/implementation-plan.md` and
`.agents/skills/repo-governance/references/pull-request.md`.

Every report opens with one word: `READY`, `UNVERIFIED`, `BLOCKED`, or `HOTFIX`.
Every report closes with `Skipped / not checked: … · Residual risk: …`.
Never commit secrets or push directly to `main`. Record bounded, owner-approved scope before
implementation (an Issue or Scope Declaration); use the skill's documented fallback when a
preferred mechanism is unavailable. Research official documentation and field evidence before
relying on APIs or configuration. Ask the owner before high-risk actions.

This file is the content/working contract for AI agents in this repository
(the repo had none before CWC; see ADR-0002). Humans: see `README.md`.

## Authority order (when documents disagree)

1. **CWC v1.0.0** — `contracts/content-wrapping-1.0.0.md` (external LLM content envelopes)
2. **ADR-0001** — `docs/ingestion-contract-decision.md` (markdown ingestion lints; FICS partial adoption)
3. **ADR-0002** — `docs/adr-0002-content-wrapping-contract.md` (decision gate, citation audit, open questions)
4. **FA-1.0.0** — `contracts/font-assurance-1.0.0.md` (font provenance/coverage/PDF/determinism;
   build inputs only — never content semantics) with **ADR-0003** (`docs/adr-0003-font-assurance.md`)
5. **CE-1.0.0** — `contracts/color-engine-1.0.0.md` with **ADR-0015**
   (`docs/adr-0015-automatic-color-engine.md`): automatic colour engine
   (build inputs only — never content semantics, like FA)
6. FICS-derived syntax rules (already compiled into `src/uape_layout/parsers/markdown_parser.py`)

## If you are authoring content for this pipeline

- Read **`contracts/content-wrapping-authoring-kit.md`** first — it is the complete
  external-author interface (instruction block, field table, executed examples,
  failure examples). You do not need the rest of this repository.
- Deliver **exactly one bare JSON object** (no fences, no prose around it).
- Validate before returning:

  ```bash
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate submission.json
  # exit 0 accept · 1 reject (fix) · 2 quarantine (wait for review) · 3 could-not-evaluate
  ```

- Machine schema: `contracts/content-wrapping-1.0.0.schema.json`
  (generated — never hand-edit; regenerate with `dump-schema`).

## If you are changing the contract, validator, or tests

- Numbered clauses live in the contract; the machine-checkable mapping is
  `contracts/content-wrapping-1.0.0.traceability.csv`.
  After any contract edit or test rename, regenerate and re-verify:

  ```bash
  PATH="$PWD/.venv/bin:$PATH" .venv/bin/python contracts/generate_traceability.py
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest \
      tests/test_content_wrapping.py tests/test_content_wrapping_fuzz.py -q
  ```

- Acceptance gates (all MUST pass):

  ```bash
  PATH="$PWD/.venv/bin:$PATH" PKG_CONFIG_PATH="$PWD/.cache/rendering-deps/prefix/lib/pkgconfig" \
    LD_LIBRARY_PATH="$PWD/.cache/rendering-deps/prefix/lib" PYTHONPATH=src:. \
    .venv/bin/python -m pytest -q                     # full suite
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python .cache/showcase/build_reader.py  # renderer: exit 0 + byte-identical PDF
  ```

- Pre-push fast feedback: `pre-commit run --all-files`
  (config `.pre-commit-config.yaml`; CI enforces the same gates).
- Never claim "contract updated" without the pytest + schema-drift + CLI
  evidence above.

## If you are changing fonts, templates, or the render stack

- Read `contracts/font-assurance-1.0.0.md` first; the decision record is
  `docs/adr-0003-font-assurance.md`. Every vendored font needs
  source + version + license + SHA-256 recorded in `fonts/manifest.json`
  (byte-verified against the authoritative repo — never a mirror).
- Acceptance gates (all MUST pass):

  ```bash
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python -m uape_layout.font_assurance check   # exit 0
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python -m pytest tests/test_font_assurance.py -q
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest -q
  ```

- Rules that are easy to break (each has a failing control):
  `ignore_system_fonts=True` at every compile entry point; `font_paths=None`
  means "vendored default" while explicit `[]` must stay empty (negative
  control); document font lists may only name families in
  `fonts/manifest.json` ∪ Typst-embedded ∪ matplotlib DejaVu; no `covers:`
  descriptors, no `script:` override, no `--no-pdf-tags`, no network font
  fetch, no style-suffix family names, never `typst compile --strict`
  (the flag does not exist).
- **Font set after ADR-0004 triage:** Noto Sans/Serif Telugu (body/display)
  + **Tiro Telugu** Regular/Italic (`classical-te`, opt into documents via
  front-matter `font_primary_te: "Tiro Telugu"` — the default path stays
  byte-identical). Licenses are an **allowlist: OFL-1.1 only**
  (`FA-LIC-001`); GPL fonts (Pothana2000, Vemana2000, Chandas, Uttara) are
  rejected/deferred per `docs/adr-0004-font-set-triage.md`, which is also
  the authoritative correction record for the reference's mislabels
  (Gupter = Latin-only; Chandas/Uttara = Devanagari-only; Gurajada =
  handwriting). Do not re-litigate these dispositions without new evidence.
- PDF: archival standard is `a-2u`; PDF/UA-1 is deferred-with-trigger
  (first accessibility requirement); PDF/X-4 is out of scope (not a Typst
  standard). Never claim PDF/A without the verifier evidence.

## If you are changing the layout composition engine (LCC)

- Read `contracts/layout-composition-1.0.0.md` first; the decision record
  is `docs/adr-0005-layout-composition.md` (Option B: Python brain + JSON
  layout plan + Typst introspection over the existing convergence loop).
  No implementation without the ADR gate; no plan without the schema.
- Acceptance gates (all MUST pass):

  ```bash
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python -m uape_layout.layout_composition check   # exit 0
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. \
    .venv/bin/python -m pytest tests/test_layout_composition.py -q
  PATH="$PWD/.venv/bin:$PATH" PYTHONPATH=src:. .venv/bin/python -m pytest -q
  ```

- **Opt-in entry point (R-LCC-3.5):** layout composition is opt-in at
  render time — `plan = build_plan(...)` then
  `renderer.render(layout_state=plan_to_layout_state(plan))`. The state
  carries `lcc_plan` provenance + derived `overrides`/`block_order`
  (keys `master.typ` already honours). **Without the opt-in the render
  is byte-identical to the pre-LCC default path** (SHA-256 pinned in
  `tests/baselines/lcc_probe_v1.json`, tested). It is NOT a front-matter
  key — the CWC envelope stays closed (authoring kit §F).
- Rules that are easy to break (each has a failing control): Typst
  `measure`/`query` is the source of truth (Python estimates are hints,
  labelled `*_hint`, never pass/fail); every `family_hint` must be an FA
  manifest family; no wall-clock fields in plan bytes (byte-reproducible);
  no silent upscales (`upscale_required` both directions tested); image
  boxes through kiwisolver with REQUIRED bounds (infeasible →
  `LCC-CST-001`, fail closed); saliency/quiet-zone thresholds are
  calibrated (blob ≥ 5, uniform < 3, quiet = 10 % activity bands) and
  drift-guarded by `tests/baselines/lcc_calibration/`; visual baseline
  `tests/baselines/lcc_probe_v1.{typ,png,json}` is provenance-gated —
  regeneration requires a manifest `reason` or `layout_composition check`
  fails; overlap/overflow use word boxes (4 pt margin tolerance);
  figure-ink collisions belong to `vision_critic` (contract §8.5);
  channel disagreement on a shared fact is `LCC-REC-001`, never a silent
  pass (§9.4). Failure codes are exactly the 14 in contract §10 (`LCC-ENG-001` added by amendment A2, §14 layout energy; `LCC-PRN-001` added by amendment A3, §15.6 external print preflight).

## If you are changing the visual critic (`vision_critic.py`)

VCC-1.0.0 (ADR-0006) is your gate: run
`python -m pytest tests/test_vision_critic_vcc.py tests/test_fig_canov_critic.py -q`.
Contract: `contracts/vision-critic-1.0.0.md`. Rules that bite: every
`DefectKind` must have a constructor site (a control scans for dead
taxonomy); the retired kinds (`arrow_detached`, `connector_crossing`,
`label_overlap`) must not return — those conditions are renderer
rejections (`FigureLayoutError`); both what-landed-where channels must
be consumed by `audit_document_channels` (query-vs-pymupdf disagreement
surfaces as `declaration_mismatch` with `LCC-REC-001`, never silently);
the committed visual baseline is `tests/baselines/vcc_probe.pdf` (hash
pinned in the control). Adding a defect class = new `DefectKind` +
constructor + per-class positive/negative control + a §10 clause row in
the contract.

## If you are changing colour (`src/uape_layout/color_engine.py`)

CE-1.0.0 (ADR-0015) is your gate: run
`python -m pytest tests/test_color_engine.py -q` and
`python scripts/color_engine_report.py --check` (exit 0), plus
`python -m uape_layout.color_engine check`. Contract:
`contracts/color-engine-1.0.0.md`. Rules that bite: sRGB `#RRGGBB` is the
only interchange form (OKLCH is generation-internal, never serialised);
there is exactly one CIEDE2000 and one WCAG implementation — `vision_critic`
and `layout_composition` delegate, do not re-add local formulas; legacy
presets (`okabe_ito`, `viridis_discrete`, `brand_harmonized`) are frozen
byte-for-byte (a colour change requires a new preset name, or stem cache
keys silently lie); colour tokens reach `master.typ` only as opt-in
`sys.inputs.color_tokens` with the legacy literals as fallback (default
render byte-identical — probe it before claiming otherwise); never emit
`cmyk()` into PDF/A-2u on this pin (external Ghostscript PDF/X-3 only);
the engine module imports stdlib only (AST-controlled). Adding a preset
or token = registry entry + parity/invariant controls + contract clause.

## Decisions already recorded (do not re-litigate without new evidence)

- **Skill locations:** the legacy project playbooks remain at
  `skills/content-wrapping-contract/SKILL.md`, `skills/font-assurance/SKILL.md`,
  `skills/layout-composition/SKILL.md`, and `skills/color-engine/SKILL.md`; they are not automatically discoverable
  as agent skills merely because they are named `SKILL.md`. The repository governance
  workflow is registered at `.agents/skills/repo-governance/SKILL.md` for agent
  surfaces that support that project-skill location. Discovery and instruction-file
  precedence vary across agent clients; verify the current runtime instead of assuming
  every client loads every path. Keep the legacy playbooks in place unless a separate,
  tested migration is approved.
- **Font assurance (ADR-0003, option C hybrid):** Noto Sans/Serif Telugu
  vendored in `fonts/` (byte-verified vs google/fonts, OFL-1.1, manifest with
  SHA-256 + git-blob); Libertinus/New CM/NcM Math/DejaVu Sans Mono are
  Typst-embedded (no files on disk — Latin/math coverage is
  extraction-probe-based); figure Latin = matplotlib-bundled DejaVu Sans;
  OS fonts excluded from all compile entry points. Typst pinned 0.15.2.
  Both vendored Noto files are **variable** (`static: false` + `variable_axes`
  in the manifest) — variable files are admitted by policy (R-FA-3.4).
  > **CORRECTIONS NOTE — 2026-12-19 (Cycle 3, R-1 + X11; visible recorded correction,
  > never a silent edit).** The bullet above records "Typst pinned 0.15.2" — the
  > draft-era conflation reversed by correction **C1** (MOP-STEM-001 v1.0-F §5.5).
  > Recorded ruling, verbatim per MOP-STEM-C3 R-1: *"pin 0.15.2 is the draft error
  > reversed by C1, MOP-STEM-001 v1.0-F §5.5; source: official releases page, fetched
  > 2026-12-19."* Fetched evidence (2026-12-19): latest Typst **compiler** release
  > **v0.15.1** (2026-07-17, tag `9dfd3a0…`, marked "Latest"); the 0.15.x compiler
  > line is 0.15.1 → 0.15.0 → 0.15.0-rc.1; **no 0.15.2 compiler tag, release, or
  > changelog entry exists** (github.com/typst/typst/releases — GitHub API, fetched
  > 2026-12-19). PyPI `typst` **binding** 0.15.2 (uploaded 2026-11-05; no binding
  > 0.15.1 exists — PyPI JSON API, fetched 2026-12-19) wraps compiler 0.15.1
  > (README §13.2, BUILD.md §13.3). The authoritative **compiler-pin constant is
  > 0.15.1** (`evidence/adr-0013/STEM_Authoritative_Extract_Bundle_v1.0.md` E-1).
  > Original text preserved above unchanged.
- **Font-set triage (ADR-0004):** of 15 reference candidates, only **Tiro
  Telugu** was adopted (full TELUGU_CORE, only candidate covering U+0C5D,
  Telugu italic, OFL, blob-verified); 12 rejected (wrong script, core
  failures, role duplication, handwriting-without-use-case); Pothana2000 /
  Vemana2000 **deferred with triggers** T1 (authoritative byte provenance)
  + T2 (written GPL wheel-redistribution clearance).
- **Deferred operational gaps** (accepted-with-owner-deferred, triggers in
  ADR-0002): quarantine queue ownership/SLA; `content_id` → file mapping for
  envelope-consuming builds.
- **Environment-conditional skip:** `tests/test_stage2_stem.py` skips locally
  when `bwrap` is absent; CI provisions bubblewrap and runs it with
  `UAPE_REQUIRE_STRICT_TOOLS=1` (hard-fails if provisioning breaks).
