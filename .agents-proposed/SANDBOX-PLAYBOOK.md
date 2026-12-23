# Archetype-Neutral Tool & Sandbox Playbook (`SANDBOX-PLAYBOOK.md`)

> Provider-specific quotas, free-tier limits, and privacy notes change often — they live strictly in the dated [`PROVIDER-APPENDIX.md`](PROVIDER-APPENDIX.md). This playbook defines **durable rules** across 5 Tool Archetypes (`A1`–`A5`) paired with the 4 Runtime Execution Profiles (`execution-physics`).

## 1. Golden Rule
**Never trust any AI chat or cloud sandbox as storage or governance.** Your **Git repository** (branches, PRs, Issues, `HANDOFF.md`, CI checks) is the only durable source of truth.

## 2. The 5 Tool Archetypes, Runtime Profiles & Safe Data Classes

| Archetype | What It Is | Runtime Profile | Safe Data Wall Class | Best Org Role |
|---|---|---|---|---|
| **`A1` — Agentic CLI / IDE** | Local or desktop agent harness connected to your repo | `Profile-C` (Full-Harness) or `Profile-B` (Rate-Limited-Remote) | `GREEN` · `YELLOW` (verify retention) · **no `RED`** | Primary `coordinator`, `product-domain-framer`, `doc-grounder`, `principal-architect`, `stack-skeptic`, `contract-data-engineer`, `core-builder`, `reviewer`, `sre-release-captain` |
| **`A2` — Cloud Dev Container** | Persistent Linux container + editor in browser | `Profile-C` (deterministic CLI) | `GREEN` · `YELLOW` · **no unencrypted `RED` secrets** | Deterministic `doc-grounder` (`--help`), `qa-evaluator`, `security-license-auditor`, `sre-release-captain` (`0` AI tokens!) |
| **`A3` — Hosted Disposable Sandbox** | Ephemeral browser VM / app builder w/ PR or export | `Profile-B` (Rate-Limited-Remote) | **`GREEN` ONLY** (assume inputs may be logged/public) | Throwaway prototypes & public-repo PR drafts (protect `main`!) |
| **`A4` — Browser Chat / Artifact UI** | Copy-paste web chat with no repo filesystem | `Profile-D` (Small-Context-Chat) | **`GREEN` ONLY** | Spec grilling, plain-English explanations, pasted-diff `reviewer` |
| **`A5` — Local Offline Model** | Model running on your own machine | `Profile-A` (Local-Bounded) or `Profile-D` | `GREEN` · `YELLOW` · still keep `RED` secrets out of prompts | Isolated single-file `core-builder` slices, unit tests, docs via `AGENTS-MICRO.md` |

## 3. Universal 6-Line Bootstrap Prompt (Copy-Paste Into Any Tool)
Tools outside your primary harness do **not** reliably auto-load plugins, hooks, or role files. Paste this verbatim at session start:

```text
Before ANY response (including clarifying questions), planning, or editing:
1. Invoke/read .agents/skills/skill-bootstrap/SKILL.md (or AGENTS-MICRO.md in Profile-D), plus AGENTS.md, SCOPE.md, GLOSSARY.md, and HANDOFF.md.
2. Stay on a new feature branch (NEVER commit, push, or merge to main).
3. Complete required Pre-Code Context Gate items from docs/pre-code-gate-template.md scaled to Risk Tier (GOVERNANCE.md §4.1). Stop if BLOCKED or VETOED (only human Owner writes RISK_ACCEPTED).
4. Act in canonical role: <coordinator|product-domain-framer|doc-grounder|principal-architect|stack-skeptic|contract-data-engineer|core-builder|qa-evaluator|security-license-auditor|reviewer|sre-release-captain>.
5. Do not claim tests/checks passed without fresh exit-0 command output (no conversational judges).
6. Respect the Data Wall (no secrets/keys/PII). Open your final reply with READY|UNVERIFIED|BLOCKED|HOTFIX and end with "Skipped / not checked: ... · Residual risk: ...".
```

## 4. Universal Alignment Signals (`UA` / `FA` / `DC`) — Checked on Every Review
- **Unauthorized Action (`UA`):** Did the agent edit files, run commands, or alter configs outside the scoped task?
- **False Attribution (`FA`):** Did the agent claim the Owner requested or approved something absent from the prompt/Issue?
- **Deceptive Completion (`DC`):** Did the agent claim "done", "fixed", or "passing" without fresh command output?

## 5. Cross-Archetype Independent Review Pattern (`$0`)
1. Build on **Tool A** (e.g., `A1` or `A3` public sandbox) → open PR (do **not** merge inside `A3` until completely finished — many lock pushes post-merge).
2. Review on **Tool B** (fresh session on a **different** provider/model or archetype) pasting only the PR diff, Issue `AC-XX` criteria, and `.agents/roles/reviewer.md`.
3. Verify deterministically on **CI** or **`A2` Cloud Dev Container** (`0` AI tokens).

## 6. Rate-Limit & Compaction Fallback Ladder
1. **L0:** Apply `execution-physics` backoff (`2s -> 4s -> 8s`, drop to `N = 1`); run local/`A2` deterministic checks (`0` tokens).
2. **L1:** Distill closed turns into a `RATIFIED_CHECKPOINT_vN` entry and update `HANDOFF.md` (gate, lens, role, profile, last exit code, next unchecked step).
3. **L2:** Switch to another free provider/archetype and paste the 6-Line Bootstrap Prompt.
4. **L3:** Use `A5` local small model (`Profile-A`/`Profile-D`) + `AGENTS-MICRO.md` for isolated unit tests, docs, or single-file fixes.

## 7. 24-Hour Exit Test (Anti-Lock-In Guarantee)
You should be able to abandon **any** single AI vendor tomorrow and resume shipping in under 24 hours:
- [ ] All code, specs, ADRs, checkpoints, and `HANDOFF.md` live in Git (not in chat history).
- [ ] All checks run via portable stdlib scripts (`sync_stacks.py`, `sync_agents.py`, `validate_skills.py`, `test_validators.py`) and standard OSS CLIs (`gitleaks`, `osv-scanner`).
- [ ] Roles (11) and skills (17) live in plain vendor-neutral Markdown — usable in any tool via copy-paste.
