# Adoption Levels & Project-Type Overlays (`ADOPTION-LEVELS.md`)

> Start with the **smallest** level that protects your project today. You can graduate upward in one PR without rewriting history.

## 1. Three Adoption Levels

| Level | Best For | Files to Copy | Maintenance Cost |
|---|---|---|---|
| **Level 0 — Lite** *(6 files)* | Weekend prototypes, single-file apps, learning projects, solo docs | `AGENTS-MICRO.md` (rename to `AGENTS.md`), `CLAUDE.md`, `SCOPE.md`, `HANDOFF.md`, `SECURITY.md`, `.gitleaks.toml` | ~5 min setup · minimal reading |
| **Level 1 — Standard** *(~16 files)* | Serious solo OSS repos, libraries, web apps, long-running side projects | Level 0 + full `AGENTS.md`, `GOVERNANCE.md`, `GLOSSARY.md`, `CHANGELOG.md`, `docs/pre-code-gate-template.md`, `docs/adr/0000-template.md`, `.github/CODEOWNERS`, `.github/pull_request_template.md`, `.github/ISSUE_TEMPLATE/`, `.github/dependabot.yml`, `.github/ruleset-main.json`, `.github/workflows/ci.yml`, `stack-manifest.json`, `scripts/sync_stacks.py`, `scripts/validate_skills.py` | ~15 min setup · automated CI drift gates |
| **Level 2 — Full Org** *(all files)* | Multi-contributor repos, multi-harness teams, strict audit/publishing pipelines | Level 1 + `SANDBOX-PLAYBOOK.md`, `PROVIDER-APPENDIX.md`, `.agents/roles/`, `scripts/sync_agents.py`, generated `.github/agents/` & `.agents/agents/`, `.agents/skills/` (incl. `PROVENANCE.md` & `THIRD_PARTY_LICENSES/`), `.github/labels.json` | ~30 min setup · full dual-harness role parity |

*Tip for `Level 0` or `Level 1` users:* When you promote from `Level 1` → `Level 2`, run `python3 scripts/sync_agents.py --write` once and verify with `python3 scripts/validate_skills.py`.

## 2. Project-Type Overlays (Add Only What Applies)

| Project Type | Add to `AGENTS.md` / `ci.yml` | Key License / Compliance Watchout |
|---|---|---|
| **Web App / Static Site** | `npm ci && npm run lint && npm test` (or HTML/link check for static); accessibility check (keyboard nav, contrast) | Fonts, icons, images, UI kits; privacy notice & cookie/analytics consent if collecting user data |
| **CLI Tool / Library** | Strict semver, public API snapshot tests, matrix check on target OSes if portable | Downstream license compatibility (`MIT`/`Apache-2.0` vs copyleft `GPL`/`AGPL`); clear root `LICENSE` |
| **Publishing / Typesetting** *(e.g., `UAPE`)* | Deterministic build SHA-256 check, font manifest/coverage check, PDF/output validator | Bundled fonts (e.g., OFL-1.1 allowlist), embedded assets, third-party text/image copyrights |
| **Data / ML Pipeline** | Dataset checksum + schema validation, reproducible seed, train/eval split guard | Dataset license (commercial vs non-commercial/CC-BY-NC), PII redaction, model card provenance |

## 3. Non-Negotiable Baseline Across ALL Levels
Even at **Level 0 — Lite**, never drop:
1. Feature branches + PRs (never push directly to `main`).
2. 3-Class Data Wall (`GREEN` / `YELLOW` / `RED`).
3. Fresh verification evidence before claiming done.
4. Root `LICENSE` check before borrowing external code/assets.
5. `gitleaks` secret check before sharing/releasing.
