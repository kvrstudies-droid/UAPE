# Adopting `.agents-proposed/` v3 Safely Inside `kvrstudies-droid/UAPE`

**Do NOT overwrite `UAPE`'s existing root `AGENTS.md` or `.agents/skills/repo-governance/`.**  
`UAPE` already carries critical domain rules (CWC v1.0.0, ADR-0001..0013, FA-1.0.0, LCC-1.0.0, VCC-1.0.0, and the dated Typst `0.15.1` compiler correction note) that must remain intact.

## Safe Non-Destructive Promotion Plan (for an Owner-Approved PR)

1. **Keep untouched in `UAPE`:**
   - Existing contract authority order & acceptance gates in `AGENTS.md`
   - Dated correction note (`Typst compiler 0.15.1`)
   - Live `.agents/skills/repo-governance/` (`SKILL.md`, `AGENTS.md`, `references/`) — stays authoritative!
   - Legacy `skills/` (`content-wrapping-contract`, `font-assurance`, `layout-composition`)
   - Existing `.github/ISSUE_TEMPLATE/task.md` (merge useful optional fields rather than replacing blindly)

2. **Add new files cleanly (zero conflicts):**
   - Root: `GOVERNANCE.md`, `SECURITY.md`, `CHANGELOG.md`, `GLOSSARY.md`, `SCOPE.md`, `HANDOFF.md`, `SANDBOX-PLAYBOOK.md`, `PROVIDER-APPENDIX.md`, `AGENTS-MICRO.md`, `ADOPTION-LEVELS.md`, `stack-manifest.json`, and a repo `LICENSE` chosen by the Owner
   - Docs: `docs/pre-code-gate-template.md`, `docs/adr/0000-template.md`, `docs/templates/{stack-matrix-template.md,risk-signoff-template.yaml,state-delta-template.yaml,ops-telemetry-template.yaml,shipment-manifest-template.md}` *(opt-in for Tier 2–3)*
   - Scripts & Tests: `scripts/validate_skills.py`, `scripts/sync_stacks.py`, `scripts/sync_agents.py`, `scripts/test_validators.py`
   - GitHub pack: `.github/CODEOWNERS` (**replace `@<OWNER>` with `@kvrstudies-droid`**), `.github/pull_request_template.md`, `.github/ISSUE_TEMPLATE/bug.md`, `.github/labels.json`, `.github/dependabot.yml` (regenerate via `python3 scripts/sync_stacks.py --write` in `UAPE` root!), `.github/ruleset-main.json`, `.gitleaks.toml`
   - Single-source roles & generated adapters (**11 roles**): `.agents/roles/*.md` + `.github/agents/*.agent.md` + `.agents/agents/*.md`
   - Skills (**16 added; live `repo-governance` kept intact = 17 total**): `.agents/skills/{PROVENANCE.md,THIRD_PARTY_LICENSES/,skill-bootstrap/,execution-physics/,architecture-economics/,contracts-and-state/,evals-and-improvement/,ops-and-release/,doc-grounding/,ship-pipeline/,grill-me/,executing-plans/,tdd/,systematic-debugging/,verification-before-completion/,code-review/,handoff/,wait-what/}`

3. **Surgical additions to `UAPE`'s existing `AGENTS.md` (keep ≤24,000 B cap):**
   - Add **Skill-First Gate** pointer at top: load `.agents/skills/skill-bootstrap/SKILL.md` before ANY response (incl. clarifying questions).
   - Add **Mandatory Read Order** pointing to `docs/pre-code-gate-template.md`, `SCOPE.md`, `GLOSSARY.md`, `HANDOFF.md`, `doc-grounding`, and `GOVERNANCE.md` §4 Risk-Tier Matrix + `RISK_ACCEPTED`.
   - Add **Runtime Profiles & Data Wall** summary (linking `SANDBOX-PLAYBOOK.md` and `PROVIDER-APPENDIX.md`).
   - Add `python3 -m unittest discover -s scripts -p 'test_*.py' -v`, `sync_stacks.py --check`, `sync_agents.py --check`, `validate_skills.py`, and `gitleaks git --config .gitleaks.toml --redact -v .` under acceptance checks.
   - Add **Commit & AI Attribution** notes (Conventional Commits 1.0.0, real-only `Co-authored-by:`, human-only `Signed-off-by:`).

4. **Hardening `UAPE`'s existing `.github/workflows/ci.yml`:**
   - Replace floating `@v4`/`@v5` tags with full 40-char SHAs (verified in `.agents-proposed/.github/workflows/ci.yml`, plus resolve `actions/setup-java@v4` & `actions/upload-artifact@v4` SHAs at PR time).
   - Scope `statuses: write` / `checks: write` to the single job that posts the pytest check-run; keep top-level `permissions: contents: read`.
   - Add `test_validators.py`, `sync_stacks.py --check`, `sync_agents.py --check`, `validate_skills.py`, `gitleaks` v8.30.1, and `osv-scanner` v2.8.0 (SHA-256 verified, `"$RUNNER_TEMP"`).
   - Keep `UAPE`'s existing Python `3.11`, Java `21`, `bwrap`, `veraPDF 1.30.3`, CWC, FA, LCC, VCC, and Studio smoke jobs intact.
