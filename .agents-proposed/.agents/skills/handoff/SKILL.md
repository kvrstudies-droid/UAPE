---
name: handoff
description: Compact the current conversation into HANDOFF.md so a fresh model, session, or tool archetype can resume cleanly after hitting free-tier limits. User-invoked via /handoff.
disable-model-invocation: true
license: MIT
metadata:
  upstream: "mattpocock/skills@6634aff3416b6cd9cc6ac825ab68349096ff35eb"
  adaptation: "Defaults to repo-tracked HANDOFF.md instead of OS $TMPDIR so state survives A3 disposable sandbox restarts."
---

# Handoff

> Precedence: `AGENTS.md` and `GOVERNANCE.md` override this skill.

Write or update **`HANDOFF.md` at the repository root** (or OS temp dir only if the user explicitly asks for an untracked local note — **never** rely on `/tmp` inside `A3` disposable cloud sandboxes).

1. Start with the exact **UTC date and time** written, warning the next agent to re-verify git branch, PR status, and open issues before acting.
2. Fill every field of `HANDOFF.md`: hierarchy (`project → stage → spec → task`), cycle, branch/last commit, Pre-Code Gate link, `active_gate` (`G0`–`G6`), `active_lens` (`L0`–`L6C`), `runtime_profile` (`Profile-A`–`D`), `last_checkpoint_id`, active role (one of the 11 canonical roles in `.agents/roles/`), last command + verbatim exit code, unmerged files, exact next unchecked step, suggested skills, open blockers, and archetype/sandbox notes (e.g., `A3` PR open — do not merge yet).
3. Reference specs, plans, ADRs, issues, commits, and diffs by path/URL — do not duplicate them.
4. **Redact all sensitive data** (`RED` Data Wall class: API keys, tokens, passwords, private emails, PII).
5. If the user passed arguments, tailor the next-step focus accordingly.
