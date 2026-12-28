---
name: doc-grounding
description: Retrieves and verifies official documentation, exact API signatures, config schemas, versions, licenses, and error behaviors before writing or suggesting any code. Use before implementing features, calling libraries/APIs, or editing CI/tool configs.
license: MIT
metadata:
  owner: project-owner
  version: "1.0.0"
  invocation: model-invoked
  upstream: "none"
---

# Documentation Grounding (`doc-grounding`)

> Precedence: If this skill conflicts with `AGENTS.md`, `PRE-CODE-GATE.md`, or `.agents/skills/repo-governance/SKILL.md`, repository rules win.

## Hard Rule
Never write or suggest code from model memory. Verify every external API, flag, config key, and dependency against the **official documentation for the exact version installed or targeted**.

## Steps
1. **Pin exact versions first:** Read the repo manifest/lockfile (`pyproject.toml`, `package-lock.json`, `Cargo.lock`, `.github/workflows/*.yml`, etc.) or record the exact proposed version.
2. **Locate primary official docs:** Prefer vendor API reference, official specification, release notes/changelog, and local installed types/source (`inspect`, `.d.ts`, `--help`). Treat blogs and Q&A threads as `[UNVERIFIED]` leads only.
3. **Verify the exact contract:** For every symbol you intend to call, check:
   - Exact import path & method/function name
   - Required vs optional parameters, types, and defaults
   - Return type and error/exception behavior
   - Deprecations or breaking changes in the pinned version
4. **Refuse to invent (or flag offline):** If a method, parameter, flag, or config option is **not** found in official docs or local types, **STOP** and report verbatim:
   `Not found in <library>@<version> official docs: <symbol>. Verification required before coding.`
   If web access is temporarily unavailable, explicitly flag **`[UNVERIFIED_OFFLINE]`** and queue a verification turn before sign-off.
5. **Check license horizon simultaneously:** Confirm root `LICENSE` file presence and SPDX identifier on the official repository/registry page.
6. **Record citations:** Record source URLs, versions, and access date (`YYYY-MM-DD`) in the Pre-Code Context Gate (`PRE-CODE-GATE.md`) or PR/ADR evidence block.

See [gate-checklist.md](references/gate-checklist.md) for the quick pre-code verification checklist.
