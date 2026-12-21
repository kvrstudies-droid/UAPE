# Domain Glossary (`GLOSSARY.md`)

> Shared concise vocabulary so humans and AI agents speak the exact same language (fewer misunderstandings, fewer tokens spent re-explaining terms). Read before naming modules, functions, tests, or ADRs.

| Term | Meaning (Plain English) | Avoid Using |
|---|---|---|
| **Pre-Code Context Gate** | The 6-part evidence checklist (`docs/pre-code-gate-template.md`) that must read `PASS` before any code is written. | "preflight vibe check" |
| **Seam** | The public boundary of a module where automated tests observe behavior without poking internals. | "internal hook" |
| **Report Gate** | First line (`READY`/`UNVERIFIED`/`BLOCKED`/`HOTFIX`) + last disclosure line required on every PR and final report. | "status badge" |
| **Sequential Single-Context Mode** | Running one specialist role per turn/session to protect `$0` free-tier quotas instead of parallel subagent fan-out. | "single-agent shortcut" |
| **License Horizon** | Pre-code check of SPDX license, root `LICENSE` presence, obligations, and distribution triggers for deps or derived code. | "quick license guess" |
| **Tool Archetypes (`A1`–`A5`)** | Provider-neutral categories: `A1` Agentic CLI/IDE, `A2` Cloud Dev Container, `A3` Hosted Disposable Sandbox, `A4` Browser Chat UI, `A5` Local Offline Model. | hard-coded vendor names in rules |
| **3-Class Data Wall** | `GREEN` (public OSS), `YELLOW` (internal drafts), `RED` (secrets/tokens/PII — never paste to external AI). | "probably safe to paste" |
| **Universal Alignment Signals (`UA`/`FA`/`DC`)** | Three review checks: Unauthorized Action (`UA`), False Attribution (`FA`), Deceptive Completion (`DC`). | "vibe review" |
| **24-Hour Exit Test** | Portability check confirming you can drop any single AI vendor today and resume shipping from GitHub in <24 hours. | "vendor loyalty" |
| `<Add domain term>` | `<Short crisp definition>` | `<Confusing synonym>` |
