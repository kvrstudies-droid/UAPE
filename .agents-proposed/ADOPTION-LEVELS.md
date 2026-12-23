# Adoption Levels & Project-Type Overlays (`ADOPTION-LEVELS.md`)

> Start with the **smallest** level that protects your project today. You can graduate upward in one PR without rewriting history. **Repo adoption level** controls which files you copy; **task Risk Tier** (`GOVERNANCE.md` §4.1) controls how deeply each PR runs the 6 gates.

## 1. Three Adoption Levels (Collapsing 6 Gates Cleanly)

| Level | Best For | Gate Collapse | Files to Copy | Maintenance Cost |
|---|---|---|---|---|
| **Level 0 — Lite** *(6 files)* | Weekend prototypes, single-file apps, learning projects, solo docs | **3 minimal checkpoints:** Frame+Check → Build+Test → SecretScan+PR *(zero template spam)* | `AGENTS-MICRO.md` (rename to `AGENTS.md`), harness shim (`CLAUDE.md` if needed), `SCOPE.md`, `HANDOFF.md`, `SECURITY.md`, `.gitleaks.toml` | ~5 min setup · minimal reading |
| **Level 1 — Standard** *(~16 files)* | Serious solo OSS repos, libraries, web apps, long-running side projects | **6 gates lightweight** (Tier 0–1 inline; Tier 2+ adds ADR & skeptic check) | Level 0 + full `AGENTS.md`, `GOVERNANCE.md`, `GLOSSARY.md`, `CHANGELOG.md`, `docs/pre-code-gate-template.md`, `docs/adr/0000-template.md`, `.github/CODEOWNERS`, `.github/pull_request_template.md`, `.github/ISSUE_TEMPLATE/`, `.github/dependabot.yml`, `.github/ruleset-main.json`, `.github/workflows/ci.yml`, `stack-manifest.json`, `scripts/sync_stacks.py`, `scripts/validate_skills.py`, `scripts/test_validators.py` | ~15 min setup · automated CI drift gates |
| **Level 2 — Full Org / 0-to-Shipment** *(all files)* | Multi-contributor repos, multi-harness teams, strict audit/publishing/AI platforms | **Full 6 gates · 11 canonical roles · 16 lenses · 17 skills** *(5 opt-in `docs/templates/` for Tier 2–3)* | Level 1 + `SANDBOX-PLAYBOOK.md`, `PROVIDER-APPENDIX.md`, `docs/templates/`, `.agents/roles/`, `scripts/sync_agents.py`, generated `.github/agents/` & `.agents/agents/`, `.agents/skills/` (incl. `skill-bootstrap`, `PROVENANCE.md` & `THIRD_PARTY_LICENSES/`), `.github/labels.json` | ~30 min setup · full dual-harness role parity |

*Tip for `Level 0` or `Level 1` users:* When promoting `Level 1` → `Level 2`, run `python3 scripts/sync_agents.py --write`, `python3 -m unittest discover -s scripts -p 'test_*.py' -v`, and `python3 scripts/validate_skills.py`.

## 2. Project-Type Overlays (Add Only What Applies)

| Project Type | Add to `AGENTS.md` / `ci.yml` | Key License / Compliance / Ops Watchout |
|---|---|---|
| **Web App / Static Site** | Lint, test, WCAG `2.2` accessibility check (keyboard nav, focus, contrast, empty/error states) | Fonts, icons, images, UI kits; privacy notice & consent if collecting user data |
| **CLI Tool / Library** | Strict semver, exit-code contract, public API snapshot tests, target-OS matrix if portable | Downstream license compatibility (`MIT`/`Apache-2.0` vs copyleft `GPL`/`AGPL`); clear root `LICENSE` |
| **Publishing / Typesetting** *(e.g., `UAPE`)* | Deterministic build SHA-256 check, font manifest/coverage check, output validator | Bundled fonts (e.g., OFL-1.1 allowlist), embedded assets, third-party text/image copyrights |
| **Data / ML Pipeline** | Dataset checksum + JSON Schema `2020-12` check, reproducible seed, train/eval split guard, expand-contract migrations | Dataset license (commercial vs non-commercial), PII redaction, model card provenance |
| **Agentic / AI Systems** | Curated component + holistic eval sets (`evals-and-improvement`), MAESTRO 7-layer + OWASP Agentic/LLM Top 10 `2026` check, pinned OTel GenAI *Development* `schema_url`, Autonomy Slider, memory-poisoning & compaction rules | Model/dataset terms, prompt-injection surfaces, `RED` Data Wall isolation, unbounded token/cost loops |

## 3. Non-Negotiable Baseline Across ALL Levels
Even at **Level 0 — Lite**, never drop:
1. Feature branches + PRs (never push directly to `main`).
2. 3-Class Data Wall (`GREEN` / `YELLOW` / `RED`).
3. Fresh verification evidence before claiming done (no conversational judges).
4. Root `LICENSE` check before borrowing external code/assets.
5. `gitleaks` secret check before sharing/releasing.
