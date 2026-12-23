UNVERIFIED

# `.agents-proposed/` — Universal 0-to-Shipment AI Engineering Scaffold (v3)

**Status:** Upgraded v3 staging folder for Owner review (6 sequential gates · 11 canonical tool-isolated roles · 16 lenses · 17 vendor-neutral skills · 5 opt-in Tier 2–3 templates).  
**Live repo impact:** **None.** Existing `AGENTS.md`, `.agents/skills/repo-governance/`, `skills/`, and `.github/workflows/ci.yml` in `kvrstudies-droid/UAPE` were **not** modified.  
**Branch:** `feat/agents-proposed-scaffold` (branched from `main` at `cf24b02`).  
**Last updated:** `2026-12-23`

> **Why `.agents-proposed/` instead of overwriting `.agents/`?**  
> So no AI client auto-loads draft rules before you approve them, and so you can inspect, grill, edit, or delete any file safely in one place.

---

## Universal 2-Line Owner Commands Card (Works in ANY Tool — Zero Plugins Needed!)

- **Start a task:** `Invoke/read .agents/skills/skill-bootstrap/SKILL.md first, then AGENTS.md (or AGENTS-MICRO.md) + SCOPE.md + HANDOFF.md. Complete required Risk-Tier items in docs/pre-code-gate-template.md before coding.`
- **Switch tool / hit limit:** `Update HANDOFF.md with gate, lens, role, profile, checkpoint, last exit code, and next step. Do not touch main or paste secrets.`

---

## What Changed in v3
- **Approved Design Spec:** [`docs/specs/2026-12-23-universal-0-to-shipment-design.md`](docs/specs/2026-12-23-universal-0-to-shipment-design.md)
- **Implementation Plan:** [`docs/plans/2026-12-23-universal-0-to-shipment-plan.md`](docs/plans/2026-12-23-universal-0-to-shipment-plan.md)
- **Mandatory Session Entry (`skill-bootstrap`):** Requires skill lookup **before ANY response**, including clarifying questions, file reads, or commands.
- **11 Tool-Isolated Roles (6 Gates / 16 Lenses):** Edit only [`.agents/roles/`](.agents/roles/), regenerate [`.github/agents/`](.github/agents/) & [`.agents/agents/`](.agents/agents/) with `sync_agents.py --write` (read-only & no-exec boundaries enforced on both canonical and generated files).
- **17 Vendor-Neutral Skills:** Added `skill-bootstrap`, `execution-physics`, `architecture-economics`, `contracts-and-state`, `evals-and-improvement`, and `ops-and-release`; kept verbatim MIT upstream skills untouched (`PROVENANCE.md` + `THIRD_PARTY_LICENSES/`).
- **Strict Vendor Neutrality:** Core files use abstract `Profile-A`–`D` Runtime Profiles & `A1`–`A5` Tool Archetypes; concrete vendor/model/engine notes stay strictly inside dated [`PROVIDER-APPENDIX.md`](PROVIDER-APPENDIX.md).
- **5 Opt-In Tier 2–3 Templates (`docs/templates/`):** `stack-matrix-template.md`, `risk-signoff-template.yaml`, `state-delta-template.yaml`, `ops-telemetry-template.yaml`, `shipment-manifest-template.md` *(never required for Tier 0–1)*.
- **Zero-Dependency Negative Controls:** [`scripts/test_validators.py`](scripts/test_validators.py) verifies permission bans (incl. `replace_file_content`), vendor-neutrality regex (incl. `CLAUDE.md`, dotted names, `.yaml` templates), frontmatter exemptions, size caps, and orphan detection.

## How to Review & Verify Locally
1. Pick your starting size in [`ADOPTION-LEVELS.md`](ADOPTION-LEVELS.md) (**Level 0 Lite** · **Level 1 Standard** · **Level 2 Full Org / 0-to-Shipment**).
2. Read [`AGENTS.md`](AGENTS.md), [`AGENTS-MICRO.md`](AGENTS-MICRO.md), [`GOVERNANCE.md`](GOVERNANCE.md) (§4 Risk-Tier Matrix + Autonomy Slider + `RISK_ACCEPTED`), and [`SANDBOX-PLAYBOOK.md`](SANDBOX-PLAYBOOK.md).
3. Run all four zero-dependency checks yourself:
   ```bash
   python3 -m unittest discover -s .agents-proposed/scripts -p 'test_*.py' -v
   python3 .agents-proposed/scripts/sync_stacks.py --root .agents-proposed --check
   python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --check
   python3 .agents-proposed/scripts/validate_skills.py --root .agents-proposed
   ```

## How to Promote After Approval
- **For `UAPE`:** Follow [`AGENTS.uape-delta.md`](AGENTS.uape-delta.md) in a dedicated PR (never overwrite `UAPE`'s existing `AGENTS.md` or live `.agents/skills/repo-governance/`!).
- **For a brand-new repo:** Start with Level 0, 1, or 2 from [`ADOPTION-LEVELS.md`](ADOPTION-LEVELS.md), replace `@<OWNER>` in `.github/CODEOWNERS`, run `sync_stacks.py --write` + `sync_agents.py --write` + `test_validators.py` + `validate_skills.py`, and complete `GOVERNANCE.md` §6 UI settings.

Skipped / not checked: live `UAPE` promotion not executed; owner final PR merge review pending · Residual risk: draft files remain staged inside `.agents-proposed/` on `feat/agents-proposed-scaffold`.
