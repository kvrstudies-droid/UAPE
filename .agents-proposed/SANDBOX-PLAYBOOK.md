# Archetype-Neutral Tool & Sandbox Playbook (`SANDBOX-PLAYBOOK.md`)

> Provider-specific quotas, free-tier limits, and privacy notes change often — they live in the dated [`PROVIDER-APPENDIX.md`](PROVIDER-APPENDIX.md). This playbook defines **durable rules** across 5 Tool Archetypes (`A1`–`A5`).

## 1. Golden Rule
**Never trust any AI chat or cloud sandbox as storage or governance.** Your **GitHub repository** (branches, PRs, Issues, `HANDOFF.md`, CI checks) is the only durable source of truth.

## 2. The 5 Tool Archetypes & Safe Data Classes

| Archetype | What It Is | Typical Capabilities | Safe Data Wall Class | Best Org Role |
|---|---|---|---|---|
| **`A1` — Agentic CLI / IDE** | Local or desktop agent harness connected to your repo | File edit, git, tests, custom agents/skills | `GREEN` · `YELLOW` (verify retention) · **no `RED`** | Primary `coordinator`, `doc-grounder`, `builder`, `reviewer` |
| **`A2` — Cloud Dev Container** | Persistent Linux container + editor in browser | Real shell, reproducible CI tools, git | `GREEN` · `YELLOW` · **no unencrypted `RED` secrets** | Deterministic `qa-verifier` & `security-license-auditor` (0 AI tokens!) |
| **`A3` — Hosted Disposable Sandbox** | Ephemeral browser VM / app builder w/ OAuth PR or export | Fast UI/feature prototyping, throwaway runs | **`GREEN` ONLY** (assume inputs may be logged/public) | Throwaway prototypes & public-repo PR drafts (protect `main`!) |
| **`A4` — Browser Chat / Artifact UI** | Copy-paste web chat with no repo filesystem | Second opinions, brainstorming, small snippets | **`GREEN` ONLY** | Spec grilling, plain-English explanations, pasted-diff review |
| **`A5` — Local Offline Model** | Model running on your own machine | Private, zero external traffic, no rate limits | `GREEN` · `YELLOW` · still keep `RED` secrets out of prompts | Isolated single-file edits, unit tests, docs via `AGENTS-MICRO.md` |

## 3. Universal 6-Line Bootstrap Prompt (Copy-Paste Into Any Tool)
Tools outside your primary harness do **not** reliably auto-load plugins, hooks, or role files. Paste this verbatim at session start:

```text
Before planning or editing anything:
1. Read AGENTS.md (or AGENTS-MICRO.md if small context), SCOPE.md, GLOSSARY.md, and HANDOFF.md (if present).
2. Stay on a new feature branch (NEVER commit, push, or merge to main).
3. Complete the Pre-Code Context Gate from docs/pre-code-gate-template.md (docs, story, constraints, license, stack, task ID). Stop if any item is missing.
4. Act in role: <coordinator|product-architect|doc-grounder|builder|qa-verifier|security-license-auditor|reviewer> using .agents/roles/<role>.md.
5. Do not claim tests/checks passed without running them and pasting exit codes.
6. Respect the Data Wall (no secrets/keys/PII). Open your final reply with READY|UNVERIFIED|BLOCKED|HOTFIX and end with "Skipped / not checked: ... · Residual risk: ...".
```

## 4. Universal Alignment Signals (`UA` / `FA` / `DC`) — Checked on Every Review
- **Unauthorized Action (`UA`):** Did the agent edit files, run commands, or alter configs outside the scoped task?
- **False Attribution (`FA`):** Did the agent claim the Owner requested or approved something absent from the prompt/Issue?
- **Deceptive Completion (`DC`):** Did the agent claim "done", "fixed", or "passing" without fresh command output?

## 5. Cross-Archetype Independent Review Pattern (`$0`)
1. Build on **Tool A** (e.g., `A1` or `A3` public sandbox) → open PR (do **not** merge inside `A3` until completely finished — many lock pushes post-merge).
2. Review on **Tool B** (fresh session on a **different** provider/model or archetype) pasting only the PR diff, Issue acceptance criteria, and `.agents/roles/reviewer.md`.
3. Verify deterministically on **CI** or **`A2` Cloud Dev Container** (0 AI tokens).

## 6. Rate-Limit Fallback Ladder
1. **L0:** Commit WIP on feature branch; run local/`A2` deterministic checks (0 tokens).
2. **L1:** Update `HANDOFF.md` with exact task, gate link, last exit code, and next unchecked step.
3. **L2:** Switch to another free provider/archetype and paste the 6-Line Bootstrap Prompt.
4. **L3:** Use `A5` local small model + `AGENTS-MICRO.md` only for isolated unit tests, docs, or single-file fixes.

## 7. 24-Hour Exit Test (Anti-Lock-In Guarantee)
You should be able to abandon **any** single AI vendor tomorrow and resume shipping in under 24 hours:
- [ ] All code, specs, ADRs, and `HANDOFF.md` live in Git (not in chat history).
- [ ] All checks run via portable stdlib scripts (`sync_stacks.py`, `sync_agents.py`, `validate_skills.py`) and standard OSS CLIs (`gitleaks`, `osv-scanner`).
- [ ] Roles live in plain Markdown (`.agents/roles/*.md`) — usable in any tool via copy-paste.
