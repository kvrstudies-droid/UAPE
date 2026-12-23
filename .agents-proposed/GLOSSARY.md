# Domain Glossary (`GLOSSARY.md`)

> Shared concise vocabulary so humans and AI agents speak the exact same language (fewer misunderstandings, fewer tokens spent re-explaining terms). Read before naming modules, functions, tests, or ADRs.

| Term | Meaning (Plain English) | Avoid Using |
|---|---|---|
| **Skill-First Gate** | Mandatory rule (`skill-bootstrap`): inspect and invoke/read matching skills *before* any response, including clarifying questions or file/git exploration. | "optional playbook" |
| **Pre-Code Context Gate** | Evidence checklist (`docs/pre-code-gate-template.md`, scaled by Risk Tier in `GOVERNANCE.md` §4.1) that must read `PASS` (or Owner `RISK_ACCEPTED`) before `G4` coding. | "preflight vibe check" |
| **Seam** | The public boundary of a module where automated tests observe behavior without poking internals. | "internal hook" |
| **Report Gate** | First line (`READY`/`UNVERIFIED`/`BLOCKED`/`HOTFIX`) + last disclosure line required on every PR and final report. | "status badge" |
| **Runtime Execution Profile** | Vendor-neutral runtime class (`Profile-A` Local-Bounded, `Profile-B` Rate-Limited-Remote, `Profile-C` Full-Harness, `Profile-D` Small-Context-Chat). | hardcoded vendor/model names |
| **State Delta** | Compact append-only blackboard record (`gate`, `role`, `lens`, `status`, `artifact_id`, `doc_citations`, `summary`, `blocking_issues`, `next_role`). | sprawling chat recap |
| **Compaction Checkpoint** | Distilled `RATIFIED_CHECKPOINT_vN` replacing superseded drafts/resolved vetoes when context nears profile cap; always re-read Git afterward. | trusting chat memory |
| **Autonomy Slider** | Risk-calibrated level of agent independence (`suggest` → `draft & confirm` → `bounded auto` → `human-only gate`). | "just let the agent do it" |
| **`RISK_ACCEPTED`** | Written human Owner override of an advisory `VETOED` / `CRITICAL` / `HIGH` hold (with rationale + reconsideration trigger). Never allowed for `RED` secrets or illegal licenses. | silent bypass |
| **License Horizon** | Pre-code check of SPDX license, root `LICENSE` presence, obligations, and distribution triggers for deps or derived code. | "quick license guess" |
| **Tool Archetypes (`A1`–`A5`)** | Provider-neutral categories: `A1` Agentic CLI/IDE, `A2` Cloud Dev Container, `A3` Hosted Disposable Sandbox, `A4` Browser Chat UI, `A5` Local Offline Model. | hardcoded vendor names in rules |
| **3-Class Data Wall** | `GREEN` (public OSS), `YELLOW` (internal drafts), `RED` (secrets/tokens/PII — never paste to external AI). | "probably safe to paste" |
| **Universal Alignment Signals (`UA`/`FA`/`DC`)** | Three review checks: Unauthorized Action (`UA`), False Attribution (`FA`), Deceptive Completion (`DC`). | "vibe review" |
| **MAESTRO** | Cloud Security Alliance 7-layer threat modeling framework for agentic AI systems (`https://labs.cloudsecurityalliance.org/maestro/`). | ad-hoc security guess |
| **SLSA (`v1.2`)** | Build-integrity & provenance framework (`L0`–`L3`) preventing tampering across source and build pipelines (`https://slsa.dev/spec/v1.2/`). | "probably reproducible" |
| **OTel GenAI SemConv (dev)** | Separate OpenTelemetry GenAI semantic conventions repo — **Development status (unstable)**; always pin `schema_url`. | assuming stable schema |
| **24-Hour Exit Test** | Portability check confirming you can drop any single AI vendor today and resume shipping from Git in <24 hours. | "vendor loyalty" |
| `<Add domain term>` | `<Short crisp definition>` | `<Confusing synonym>` |
