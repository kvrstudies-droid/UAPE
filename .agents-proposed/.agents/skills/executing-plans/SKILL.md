---
name: executing-plans
description: Execute an approved written implementation plan task-by-task inline in a single context window, with checkable verification after each step and one independent review at the end. Best default for zero-budget free tiers.
license: MIT
metadata:
  upstream: "obra/superpowers@522986dabe61efd8bee711a6ffe30df679cf6195"
  adaptation: "Self-contained single-context inline edition; removed missing sibling SDD/review scripts and worktree/merge shortcuts."
---

# Executing Plans (Single-Context Zero-Budget Edition)

> Precedence: `AGENTS.md`, `GOVERNANCE.md`, and the Pre-Code Context Gate override this skill. Do **not** switch branches away from the session-assigned branch or merge to `main`.

## When to Use
Use when you have an Owner-approved plan with bite-sized tasks, exact file paths, and checkable verification commands — and you want **lowest token/quota cost** (one context, one final independent review).

## Steps
1. **Verify prerequisites (hard stop if missing):**
   - On an isolated feature branch (never `main`).
   - Pre-Code Context Gate (`docs/pre-code-gate-template.md`) reads `PASS`.
   - Record active task list (in `HANDOFF.md` or task artifact — never rely on chat memory).
2. **Execute one task at a time (no batching):**
   - Read only the files named in the current task.
   - Follow `.agents/skills/tdd/SKILL.md` (failing test → minimal implementation → green test).
   - Run the task's exact verification command; observe exit `0` before marking done.
   - Commit the verified slice using Conventional Commits 1.0.0 (`<type>(<scope>): <summary>`).
   - Update `HANDOFF.md` if approaching free-tier quota limits or ending the session.
3. **Stop immediately when blocked:**
   - Missing docs/API signature, failing unrelated test, unapproved dependency, or unclear requirement → stop, update `HANDOFF.md`, report `BLOCKED` with exact evidence. Never guess past a blocker.
4. **Final independent review (fresh session / different model):**
   - After all tasks pass, run full suite + `scripts/sync_stacks.py --check` + `scripts/sync_agents.py --check` + `scripts/validate_skills.py` + `gitleaks git --config .gitleaks.toml --redact -v .` (if installed).
   - Hand the diff + Issue acceptance criteria + `.agents/roles/reviewer.md` to a **separate** fresh session/model using `.agents/skills/code-review/SKILL.md`.
   - Resolve `BLOCKING` findings, re-verify, and open a PR using `.github/pull_request_template.md`.
