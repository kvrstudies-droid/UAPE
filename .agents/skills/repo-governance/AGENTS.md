# AGENTS.md

This repository enforces `repo-governance`. Read `.agents/skills/repo-governance/SKILL.md` before
any task.

Gate: open every report with one word — `READY`, `UNVERIFIED`, `BLOCKED`, or `HOTFIX` — and close it
with `Skipped / not checked: … · Residual risk: …`.

Never push to `main`. Never commit secrets. Record bounded, owner-approved scope before coding — an
Issue or a Scope Declaration. Never invent APIs or config; check official docs and real-world field
evidence first. Ask the owner before any high-risk action.

Missing an Issue tracker or having a harness-assigned branch is not a reason to stop. Use the
fallback, record the deviation, continue. `BLOCKED` is only for the absence of any safe path.

Templates: `references/implementation-plan.md`, `references/pull-request.md`.
