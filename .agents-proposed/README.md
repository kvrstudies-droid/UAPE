UNVERIFIED

# `.agents-proposed/` — Universal Multi-Agent Governance & Skills Scaffold (v2)

**Status:** Deep-audited v2 staging folder for Owner review and grilling.  
**Live repo impact:** **None.** Existing `AGENTS.md`, `.agents/skills/repo-governance/`, `skills/`, and `.github/workflows/ci.yml` in `kvrstudies-droid/UAPE` were **not** modified.  
**Branch:** `feat/agents-proposed-scaffold` (branched from `main` at `cf24b02`).  
**Last updated:** `2026-12-21`

> **Why `.agents-proposed/` instead of overwriting `.agents/`?**  
> So no AI client auto-loads draft rules before you approve them, and so you can inspect, grill, edit, or delete any file safely in one place.

---

## Universal 2-Line Owner Commands Card (Works in ANY Tool — Zero Plugins Needed!)

- **Start a task:** `Read AGENTS.md (or AGENTS-MICRO.md) + SCOPE.md + HANDOFF.md. Complete docs/pre-code-gate-template.md first and stop if anything is missing.`
- **Switch tool / hit limit:** `Update HANDOFF.md with branch, gate link, last exit code, and next step. Do not touch main or paste secrets.`

---

## How to Review & Grill This Folder

1. Read [`PRE-CODE-GATE.md`](PRE-CODE-GATE.md) first (this scaffold dogfoods its own Pre-Code Context Gate).
2. Pick your starting size in [`ADOPTION-LEVELS.md`](ADOPTION-LEVELS.md) (**Level 0 Lite** 6 files · **Level 1 Standard** ~16 · **Level 2 Full Org** + project-type overlays).
3. Check [`AGENTS.md`](AGENTS.md) (`<=150` lines / `<=8 KiB`) and [`AGENTS-MICRO.md`](AGENTS-MICRO.md) (`<=25` lines for 8K–16K / chat-only models). Check [`AGENTS.uape-delta.md`](AGENTS.uape-delta.md) for safe non-destructive promotion into `UAPE`.
4. Inspect the **single-source role generator**: edit only [`.agents/roles/`](.agents/roles/), then `scripts/sync_agents.py --write` generates both [`.github/agents/`](.github/agents/) (Copilot) and [`.agents/agents/`](.agents/agents/) (Antigravity) with zero drift!
5. Inspect the **11-skill library** in [`.agents/skills/`](.agents/skills/) and [`PROVENANCE.md`](.agents/skills/PROVENANCE.md) (MIT licenses verbatim in `THIRD_PARTY_LICENSES/`, pinned full 40-char SHAs; `multica-ai/andrej-karpathy-skills` returned HTTP 404 on root `LICENSE`, so only clean-room principles are used).
6. Check the **GitHub enterprise pack** in [`.github/`](.github/) (SHA-pinned Actions, verified `gitleaks` v8.30.1 + `osv-scanner` v2.8.0 in `$RUNNER_TEMP`, ruleset-to-workflow status-check parity, `@<OWNER>` `CODEOWNERS`, PR/Issue templates, `labels.json`, generated `dependabot.yml`).
7. Read [`SANDBOX-PLAYBOOK.md`](SANDBOX-PLAYBOOK.md) (archetype-neutral `A1`–`A5`, 3-Class Data Wall, 24-Hour Exit Test) and dated [`PROVIDER-APPENDIX.md`](PROVIDER-APPENDIX.md) (`Verified: 2026-12-21 · Re-verify: 2027-03-21`).
8. Run all three zero-dependency checks yourself:
   ```bash
   python3 .agents-proposed/scripts/sync_stacks.py --root .agents-proposed --check
   python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --check
   python3 .agents-proposed/scripts/validate_skills.py --root .agents-proposed
   ```

## How to Promote After Approval
- **For `UAPE`:** Follow [`AGENTS.uape-delta.md`](AGENTS.uape-delta.md) in a dedicated PR (never overwrite `UAPE`'s existing `AGENTS.md`!).
- **For a brand-new repo:** Start with Level 0, 1, or 2 from [`ADOPTION-LEVELS.md`](ADOPTION-LEVELS.md), replace `@<OWNER>` in `.github/CODEOWNERS`, run `sync_stacks.py --write` + `sync_agents.py --write` + `validate_skills.py`, and complete `GOVERNANCE.md` §7 UI settings.

Skipped / not checked: owner review and grilling not yet completed; live `UAPE` promotion not executed · Residual risk: draft files remain staged on `feat/agents-proposed-scaffold` pending Owner review.
