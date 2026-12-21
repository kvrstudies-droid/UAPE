# Dated Provider & Free-Tier Appendix (`PROVIDER-APPENDIX.md`)

**Verified:** `2026-12-21` · **Re-verify:** `2027-03-21` *(90-day freshness window)*

> Core governance files (`AGENTS.md`, `GOVERNANCE.md`, `SECURITY.md`, `.agents/roles/*`) stay **provider-neutral** using Tool Archetypes `A1`–`A5`. This appendix is the **single dated file** you update when free tiers, quotas, privacy terms, or providers change.

## 1. Provider Snapshot (`2026-12-21` — Free / `$0` Routes Only)

| Provider / Tool | Archetype | Verified Free Capabilities | Key Gotchas, Quotas & Privacy Notes | Re-verify |
|---|---|---|---|---|
| **Google Antigravity** | `A1` | Native `.agents/agents/*.md`, `.agents/skills/`, `/swarm` free on all plans | `/boost` & `/teamwork` paid-only; `.agents/workflows/` deprecated; per-file rule cap 24,000 B; invalid tool names can hang subagents | `2027-03-21` |
| **GitHub Copilot Free** | `A1` | `.github/agents/*.agent.md` (30,000-char body cap); VS Code / CLI integration | Exact monthly numeric free cap varies — check account billing page; no `RED` data without approved retention terms | `2027-03-21` |
| **OpenAI Codex / Claude Code** | `A1` | Codex reads `AGENTS.md` (32 KiB default); Claude Code v2.1.277+ reads `AGENTS.md` if no `CLAUDE.md`, or via `@AGENTS.md` | Free access depends on current account tier/API credits; check provider retention settings | `2027-03-21` |
| **OpenCode / `ZCode` (`zai-org/ZCode`)** | `A1` | Open-source BYOK CLI/desktop harnesses (`ZCode` Apache-2.0); `SKILL.md` + MCP support | Harness is free; model API is separate (e.g., Z.ai free checkpoints `GLM-4.7-Flash` 200K ctx, `GLM-4.5-Flash`, `GLM-4.6V-Flash`; exact cap unpublished) | `2027-03-21` |
| **GitHub Codespaces Free** | `A2` | Persistent Linux container + browser VS Code; **120 core hrs/mo + 15 GB-mo storage** on personal Free | Stop idle codespaces promptly; best deterministic CLI runner (`pytest`, `gitleaks`, `osv-scanner`, `validate_skills.py`) | `2027-03-21` |
| **Arena.ai Agent Mode** | `A3` | Disposable bash sandbox + GitHub OAuth + live diff + PRs; free w/ daily credits | Anonymous/swappable models; **post-merge push lockout** (rescue: append `/download-workspace`); blog mentions direct `main` pushes → enforce `protect-main`!; inputs may be disclosed publicly (**`GREEN` only**) | `2027-03-21` |
| **Google AI Studio Build** | `A3` | Free web app prototyping + GitHub export | Free-tier prompts may be used to improve Google products (**`GREEN` only**) | `2027-03-21` |
| **v0 / Lovable / Bolt.new / Base44** | `A3` | UI prototyping micro-caps (observed: v0 ~7/day, Lovable ~5/day or 30/mo, Bolt ~300K tok/day or 1M/mo, Base44 ~25/mo) | Tight quotas & export friction (hardest exit: Bolt/Replit); export to GitHub immediately | `2027-03-21` |
| **Z.ai Web / Qwen / Kimi / HuggingChat** | `A4` | Free browser chat / artifact sandboxes (`GLM-5.3-Flash` observed on `chat.z.ai`; `GLM-5.4` paid plan) | Manual copy/paste only; no native PR workflow; **`GREEN` only** for pasted diffs/brainstorms | `2027-03-21` |
| **Ollama / `llama.cpp` + small open models** | `A5` | Fully offline/local execution; zero data leaves device | Best for `AGENTS-MICRO.md` isolated unit tests, docs, and single-file edits | `2027-03-21` |
| **Firebase Studio** | *Retired* | **SUNSETTING — DO NOT START NEW WORK** | Closed to new signups **June 22, 2026**; sunset date **March 22, 2027** | `2027-03-21` |

## 2. Notable Research Reference
- **Arena.ai Alignment Index** (`UA`, `FA`, `DC` failure taxonomy) inspired our provider-neutral **Universal Alignment Signals** (`UA`/`FA`/`DC`).
- **Context-file cost study (`arXiv:2602.11988v3`, abstract verified `2026-12-21`):** bloated repo context files did not generally raise solve rates and raised inference cost **>20%** on average — keep `AGENTS.md` lean (`<=150` lines / `<=8 KiB`).
- **Unverified / Unpublished details flagged openly:** exact `chat.z.ai` / `ZCode` free-tier caps & privacy policy; OpenCode exact instruction precedence order; current GitHub Copilot Free monthly request count.
