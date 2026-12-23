# Universal 0-to-Shipment `.agents-proposed/` v3 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `.agents-proposed/` from v2 (7 roles, 11 skills) to v3 (6 sequential gates, 11 canonical tool-isolated roles, 16 composable lenses, 17 vendor-neutral skills incl. mandatory conversation-start `skill-bootstrap`, 5 opt-in Tier 2–3 templates, and fail-closed permission + vendor-neutrality validators) without touching any live `kvrstudies-droid/UAPE` file.

**Architecture:** All changes stay isolated under `.agents-proposed/` on branch `feat/agents-proposed-scaffold`. Methodology stays 100% vendor/model-neutral via abstract Runtime Execution Profiles (`Profile-A`–`D`), while concrete provider quirks stay strictly in dated `PROVIDER-APPENDIX.md`. Python 3 stdlib scripts (`sync_agents.py`, `validate_skills.py`) enforce single-source dual-harness generation, role permission isolation across canonical + generated files, and core vendor-neutrality linting, backed by a zero-dependency `unittest` suite (`scripts/test_validators.py`).

**Tech Stack:** Markdown, YAML frontmatter/templates, JSON (`ruleset-main.json`, `stack-manifest.json`), Python 3.12 stdlib (`argparse`, `json`, `pathlib`, `re`, `shutil`, `subprocess`, `tempfile`, `unittest`). Zero external packages.

**Spec:** [`.agents-proposed/docs/specs/2026-12-23-universal-0-to-shipment-design.md`](../specs/2026-12-23-universal-0-to-shipment-design.md) *(Approved by Owner `2026-12-23` with mandatory `skill-bootstrap` requirement)*

## Global Constraints

- **Isolation:** 100% of created/modified/deleted files must reside under `.agents-proposed/`; `git diff --name-only main` must show zero files outside `.agents-proposed/`.
- **Zero external dependencies:** All scripts and tests run on bare Python 3.12 stdlib (no `pip install`, no PyYAML).
- **Budgets:** `AGENTS.md` ≤150 lines AND ≤8,192 bytes (hard cap 24,000 B); `AGENTS-MICRO.md` ≤25 lines; every `SKILL.md` <500 lines; every Copilot agent body ≤30,000 chars.
- **Role parity:** Edit only `.agents/roles/*.md`, then regenerate `.github/agents/*.agent.md` and `.agents/agents/*.md` via `scripts/sync_agents.py --write` (11 canonical → 11 + 11, zero orphans).
- **Permission isolation (canonical + generated):**
  - Read-only roles (`stack-skeptic`, `security-license-auditor`, `reviewer`): forbid `edit`, `edit_file`, `write_file`, `replace_file_content`.
  - Governance/design-only roles (`coordinator`, `product-domain-framer`, `principal-architect`, `contract-data-engineer`): forbid `execute`, `run_command`.
  - `doc-grounder`: retains `execute` / `run_command` symmetrically for offline read-only `--help`/type/version inspection only; role policy forbids prod edits.
- **Vendor neutrality (core methodology only):** Forbidden literals (case-insensitive word-boundary regex): `claude`, `codex`, `smolswarm`, `arena\.ai`, `arena ai`, `z\.ai`, `ollama`, `llama\.cpp`, `vllm`, `sglang`, `chatgpt`, `gemini`, `copilot`, `antigravity`, `openai`, `anthropic`. Exempt: `PROVIDER-APPENDIX.md`, `PROVENANCE.md`, `PRE-CODE-GATE.md`, `README.md`, `AGENTS.uape-delta.md`, `ADOPTION-LEVELS.md`, `docs/specs/`, `docs/plans/`, `THIRD_PARTY_LICENSES/`, and YAML frontmatter adapter keys (`copilot_tools`, etc.).
- **Preserve upstream MIT skills:** Do not edit `THIRD_PARTY_LICENSES/*` or verbatim upstream skills (`systematic-debugging`, `verification-before-completion`, `wait-what`).
- **Owner authority:** AI agents are strictly advisory; `stack-skeptic` `VETOED` and `security-license-auditor` `CRITICAL`/`HIGH` block autonomous progression unless remediated or explicitly marked `RISK_ACCEPTED` in writing by the human Owner (never allowed for `RED` secrets or unreviewed illegal licenses).
- **Standards cited (verified `2026-12-23`):** OpenAPI `v3.2.1`, JSON Schema Draft `2020-12`, WCAG `2.2`, OpenTelemetry SemConv `1.46.0` (GenAI repo labeled *Development* — pin schema URL), CSA MAESTRO (7 layers), OWASP Top 10 for Agentic/LLM Apps `2026` (do not guess unverified `ASI01` title), SLSA `v1.2`.
- **Mandatory session-start rule:** `skill-bootstrap` must establish skill discovery and invocation **before ANY response, including clarifying questions**.

## Review Focus

1. **`copilot_tools` frontmatter key vs `copilot` prose:** A regex running before stripping YAML frontmatter would false-positive on every canonical role file's `copilot_tools:` key; Task 1 tests that `copilot_tools` in frontmatter passes while `"Use Copilot"` in the markdown body fails.
2. **Dotted vendor names (`arena.ai`, `z.ai`, `llama.cpp`) and `CLAUDE.md`:** Regex escaping or boundary bugs miss `llama.cpp` or accidentally pass `CLAUDE.md` inside `AGENTS.md`; Task 1 tests dotted names, `CLAUDE.md`, and `Antigravity` explicitly.
3. **Generated-file permission drift:** Hand-editing only `.agents/agents/stack-skeptic.md` to add `replace_file_content` bypasses a canonical-only check; Task 1 tests mutation on *both* canonical and generated files.
4. **Non-markdown YAML template leakage:** `docs/templates/*.yaml` has no `---` YAML frontmatter fence; stripping frontmatter naively on a `.yaml` file would either crash or skip scanning; Task 1 tests vendor-leak detection on full text of `docs/templates/risk-signoff-template.yaml`.
5. **Orphan generated files from v2 renames:** Splitting `product-architect` and renaming `builder` / `qa-verifier` leaves 6 stale files across `.github/agents/` and `.agents/agents/` unless removed; Task 2 removes all 9 old files (3 canonical + 6 generated) and Task 1 tests orphan detection in `sync_agents.py --check`.

---

## File Structure

- **Scripts & Tests:**
  - Modify: `.agents-proposed/scripts/validate_skills.py`
  - Create: `.agents-proposed/scripts/test_validators.py`
- **Canonical Roles (`.agents-proposed/.agents/roles/` — 11 total):**
  - Delete: `product-architect.md`, `builder.md`, `qa-verifier.md` (+ corresponding 6 generated files)
  - Create: `product-domain-framer.md`, `principal-architect.md`, `stack-skeptic.md`, `contract-data-engineer.md`, `core-builder.md`, `qa-evaluator.md`, `sre-release-captain.md`
  - Modify: `coordinator.md`, `doc-grounder.md`, `security-license-auditor.md`, `reviewer.md`
  - Regenerated by `sync_agents.py --write`: `.github/agents/*.agent.md` (11), `.agents/agents/*.md` (11)
- **New Skills (`.agents-proposed/.agents/skills/` — 6 new, 17 total):**
  - Create: `skill-bootstrap/SKILL.md`, `execution-physics/SKILL.md`, `architecture-economics/SKILL.md`, `contracts-and-state/SKILL.md`, `evals-and-improvement/SKILL.md`, `ops-and-release/SKILL.md`
- **Updated First-Party Skills & Provenance:**
  - Modify: `ship-pipeline/SKILL.md`, `doc-grounding/SKILL.md`, `handoff/SKILL.md`, `code-review/SKILL.md`, `executing-plans/SKILL.md`, `PROVENANCE.md`
- **Core Standing Docs & Templates:**
  - Modify: `AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `docs/pre-code-gate-template.md`
  - Create: `docs/templates/{stack-matrix-template.md,risk-signoff-template.yaml,state-delta-template.yaml,ops-telemetry-template.yaml,shipment-manifest-template.md}`
- **Portability, GitHub Templates & Reference Docs:**
  - Modify: `ADOPTION-LEVELS.md`, `SANDBOX-PLAYBOOK.md`, `PROVIDER-APPENDIX.md`, `HANDOFF.md`, `GLOSSARY.md`, `SCOPE.md`, `AGENTS.uape-delta.md`, `README.md`, `CHANGELOG.md`, `.github/pull_request_template.md`, `.github/ISSUE_TEMPLATE/task.md`

---

### Task 1: Validator Invariants & Negative-Control Suite (TDD)

**Files:**
- Modify: `.agents-proposed/scripts/validate_skills.py`
- Create: `.agents-proposed/scripts/test_validators.py`

**Interfaces:**
- Consumes: existing `parse_frontmatter(text: str) -> tuple[dict[str, str], list[str], str]`, `validate_root(root: Path) -> tuple[list[str], list[str]]` in `validate_skills.py`.
- Produces in `validate_skills.py`:
  - `READ_ONLY_ROLES: frozenset[str] = frozenset({"stack-skeptic", "security-license-auditor", "reviewer"})`
  - `NO_EXEC_ROLES: frozenset[str] = frozenset({"coordinator", "product-domain-framer", "principal-architect", "contract-data-engineer"})`
  - `MUTATING_TOOLS: frozenset[str] = frozenset({"edit", "edit_file", "write_file", "replace_file_content"})`
  - `EXEC_TOOLS: frozenset[str] = frozenset({"execute", "run_command"})`
  - `VENDOR_NEUTRAL_RE: re.Pattern[str]` (case-insensitive, word-boundary alternation of the 16 literals listed in Global Constraints)
  - `strip_yaml_frontmatter(text: str) -> str` (strips leading `---\n...\n---\n` if present; leaves non-frontmatter text/YAML unchanged)
  - `check_role_permissions(role_name: str, tools: list[str], path_label: str) -> list[str]`
  - `iter_vendor_neutral_targets(root: Path) -> list[tuple[Path, bool]]` (returns `(path, is_markdown)` for `AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `SANDBOX-PLAYBOOK.md`, `.agents/roles/*.md`, `.agents/skills/*/SKILL.md`, `.agents/skills/*/references/*.md`, `docs/pre-code-gate-template.md`, `docs/templates/*.md` with `is_markdown=True`, and `docs/templates/*.yaml` with `is_markdown=False`)
  - Checks wired inside `validate_root(root)` for: canonical `.agents/roles/*.md` permissions (parsing `copilot_tools` + `agy_tools` inline lists), generated `.github/agents/*.agent.md` + `.agents/agents/*.md` permissions, and `VENDOR_NEUTRAL_RE` scan over `iter_vendor_neutral_targets(root)`.

- [ ] **Step 1: Write failing stdlib tests in `.agents-proposed/scripts/test_validators.py`**

Create minimal isolated fixture builder `_make_valid_root(tmp: Path) -> Path` (creates valid `AGENTS.md`, `AGENTS-MICRO.md`, `.agents/skills/skill-bootstrap/SKILL.md`, `PROVENANCE.md`, `docs/templates/risk-signoff-template.yaml`, `stack-skeptic` + `principal-architect` canonical and generated files). Include these exact tests:
```python
class ValidatorInvariantsTest(unittest.TestCase):
    def test_valid_fixture_passes(self) -> None: ...  # errors == []
    def test_frontmatter_copilot_tools_key_allowed(self) -> None: ...  # copilot_tools in frontmatter passes
    def test_readonly_role_forbids_edit_file_canonical(self) -> None: ...  # stack-skeptic + edit_file -> error mentions replace/mutating
    def test_readonly_role_forbids_replace_file_content_generated(self) -> None: ...  # .agents/agents/stack-skeptic.md + replace_file_content -> error
    def test_readonly_role_forbids_edit_copilot_generated(self) -> None: ...  # .github/agents/reviewer.agent.md + edit -> error
    def test_no_exec_role_forbids_execute_canonical(self) -> None: ...  # principal-architect + execute -> error
    def test_no_exec_role_forbids_run_command_generated(self) -> None: ...  # .agents/agents/coordinator.md + run_command -> error
    def test_doc_grounder_allows_exec_tools(self) -> None: ...  # doc-grounder + execute + run_command -> no permission error
    def test_vendor_name_in_skill_body_fails(self) -> None: ...  # "Antigravity" / "Claude" / "SmolSwarm" / "llama.cpp" / "Arena.ai" / "Z.ai" / "OpenAI" / "Anthropic" -> error each
    def test_claude_md_in_agents_md_fails(self) -> None: ...  # "See CLAUDE.md" in AGENTS.md -> error
    def test_vendor_name_in_yaml_template_fails(self) -> None: ...  # "ollama" in docs/templates/risk-signoff-template.yaml -> error
    def test_vendor_name_in_provider_appendix_allowed(self) -> None: ...  # PROVIDER-APPENDIX.md exempt -> no error
    def test_skill_over_500_lines_fails(self) -> None: ...  # 501 lines -> error
    def test_micro_over_25_lines_fails(self) -> None: ...  # 26 lines -> error
    def test_sync_agents_detects_orphan_generated_file(self) -> None: ...  # subprocess sync_agents.py --check with builder.agent.md -> exit 1
```

- [ ] **Step 2: Run tests to verify RED**

Run: `python3 -m unittest discover -s .agents-proposed/scripts -p 'test_*.py' -v`
Expected: FAIL (`ImportError` / missing `check_role_permissions`, `iter_vendor_neutral_targets`, `VENDOR_NEUTRAL_RE`).

- [ ] **Step 3: Implement minimal additions in `.agents-proposed/scripts/validate_skills.py`**

Add the constants and helper functions listed in Interfaces, extract a small `parse_inline_tool_list(val: str) -> list[str]` helper for reading `copilot_tools:` and `agy_tools:` in `.agents/roles/*.md`, wire permission checks on canonical `.agents/roles/*.md`, `.github/agents/*.agent.md`, and `.agents/agents/*.md`, and wire the vendor-neutrality check over `iter_vendor_neutral_targets(root)`. Preserve all existing 12 checks and exact CLI interface (`--root`).

- [ ] **Step 4: Run tests to verify GREEN**

Run: `python3 -m unittest discover -s .agents-proposed/scripts -p 'test_*.py' -v`
Expected: All 15 tests PASS (`OK`, exit `0`).

- [ ] **Step 5: Commit**

```bash
git add .agents-proposed/scripts/validate_skills.py .agents-proposed/scripts/test_validators.py
git commit -m "test(scaffold): add permission-isolation and vendor-neutrality validator checks"
```

---

### Task 2: 11 Canonical Tool-Isolated Roles & Dual-Harness Regeneration

**Files:**
- Delete: `.agents-proposed/.agents/roles/{product-architect,builder,qa-verifier}.md`, `.agents-proposed/.github/agents/{product-architect,builder,qa-verifier}.agent.md`, `.agents-proposed/.agents/agents/{product-architect,builder,qa-verifier}.md`
- Create: `.agents-proposed/.agents/roles/{product-domain-framer,principal-architect,stack-skeptic,contract-data-engineer,core-builder,qa-evaluator,sre-release-captain}.md`
- Modify: `.agents-proposed/.agents/roles/{coordinator,doc-grounder,security-license-auditor,reviewer}.md`
- Regenerate: `.agents-proposed/.github/agents/*.agent.md` (11 files), `.agents-proposed/.agents/agents/*.md` (11 files)

**Interfaces:**
- Consumes: `scripts/sync_agents.py` tool allowlists (`VALID_COPILOT_TOOLS`, `VALID_AGY_TOOLS`), Task 1 permission-isolation rules.
- Produces: 11 canonical role files using the exact frontmatter keys required by `sync_agents.py` and exact tool sets from Spec §5.1:
  - `coordinator`: copilot `["read","search","edit","agent","todo"]` · agy `["read_file","edit_file","write_file","send_message"]` · `agy_main_agent: true`
  - `product-domain-framer`: copilot `["read","search","edit","todo"]` · agy `["read_file","edit_file","write_file","send_message"]` · `agy_main_agent: false`
  - `doc-grounder`: copilot `["read","search","web","edit","execute"]` · agy `["read_file","google_search","edit_file","write_file","run_command","send_message"]` · `agy_main_agent: false`
  - `principal-architect`: copilot `["read","search","edit","todo"]` · agy `["read_file","edit_file","write_file","send_message"]` · `agy_main_agent: false`
  - `stack-skeptic`: copilot `["read","search","web"]` · agy `["read_file","google_search","send_message"]` · `agy_main_agent: false`
  - `contract-data-engineer`: copilot `["read","search","edit","todo"]` · agy `["read_file","edit_file","write_file","send_message"]` · `agy_main_agent: false`
  - `core-builder`: copilot `["read","search","edit","execute"]` · agy `["read_file","edit_file","write_file","run_command","send_message"]` · `agy_main_agent: false`
  - `qa-evaluator`: copilot `["read","search","edit","execute"]` · agy `["read_file","edit_file","write_file","run_command","send_message"]` · `agy_main_agent: false`
  - `security-license-auditor`: copilot `["read","search","execute"]` · agy `["read_file","run_command","send_message"]` · `agy_main_agent: false`
  - `reviewer`: copilot `["read","search","execute"]` · agy `["read_file","run_command","send_message"]` · `agy_main_agent: false`
  - `sre-release-captain`: copilot `["read","search","edit","execute"]` · agy `["read_file","edit_file","write_file","run_command","send_message"]` · `agy_main_agent: false`

- [ ] **Step 1: Delete the 3 obsolete v2 roles and their 6 generated harness files**

Run: `git rm .agents-proposed/.agents/roles/{product-architect,builder,qa-verifier}.md .agents-proposed/.github/agents/{product-architect,builder,qa-verifier}.agent.md .agents-proposed/.agents/agents/{product-architect,builder,qa-verifier}.md`
Expected: 9 files staged for removal.

- [ ] **Step 2: Author the 7 new and 4 updated canonical role files in `.agents-proposed/.agents/roles/`**

Every role body must be crisp (~30–45 lines), **zero vendor names**, explicitly state: Gate(s) + Lens code(s) (`L0`–`L6C`), Philosophy/Traits, Runtime Execution Profile fallback (`Profile-A`–`D` / `A1`–`A5`), mandatory `skill-bootstrap` check on fresh session start, concrete Responsibilities (referencing matching `.agents/skills/*/SKILL.md`), Forbidden Actions (incl. `Author ≠ Reviewer`, `no RED secrets`, `doc-grounder` read-only CLI inspection only, `RISK_ACCEPTED` Owner-only override on `stack-skeptic` and `security-license-auditor`), and Output Contract (incl. Report Gate + State Delta fields).

- [ ] **Step 3: Regenerate dual-harness adapters and verify parity**

Run: `python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --write && python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --check`
Expected: `UPDATED: generated 11 Copilot and 11 Antigravity agent file(s).` then `OK: 11 canonical role(s) match 11 Copilot and 11 Antigravity agent file(s).` (exit `0`, no `WARN: orphan`).

- [ ] **Step 4: Commit**

```bash
git add .agents-proposed/.agents/roles .agents-proposed/.github/agents .agents-proposed/.agents/agents
git commit -m "feat(scaffold): expand canonical roles to 11 tool-isolated dual-harness agents"
```

---

### Task 3: 6 New First-Party Vendor-Neutral Skills (incl. `skill-bootstrap`)

**Files:**
- Create:
  - `.agents-proposed/.agents/skills/skill-bootstrap/SKILL.md`
  - `.agents-proposed/.agents/skills/execution-physics/SKILL.md`
  - `.agents-proposed/.agents/skills/architecture-economics/SKILL.md`
  - `.agents-proposed/.agents/skills/contracts-and-state/SKILL.md`
  - `.agents-proposed/.agents/skills/evals-and-improvement/SKILL.md`
  - `.agents-proposed/.agents/skills/ops-and-release/SKILL.md`

**Interfaces:**
- Consumes: `agentskills.io` frontmatter (`name` matching directory, `description` ≤1024 chars, `license: MIT`, `metadata: {owner, version, invocation, upstream}`), Spec §6 content requirements.
- Produces: 6 vendor-neutral skills, each **<500 lines**, zero `VENDOR_NEUTRAL_RE` matches, referenced by role files, `ship-pipeline`, `AGENTS.md`, and `PROVENANCE.md`.

- [ ] **Step 1: Author `skill-bootstrap/SKILL.md` (Owner mandatory conversation-start requirement)**

Include:
- `description`: `"Use when starting any conversation — establishes how to find and use repository skills and phase gates, requiring skill lookup before ANY response including clarifying questions."`
- `invocation: model-invoked`, `version: "1.0.0"`, `upstream: "none"` (clean-room original).
- Mandatory Skill-First Gate (check catalog before replying, asking clarifying questions, exploring files, or running commands); announce `"Using <skill> to <purpose>"`.
- Universal 3-tier discovery fallback (native skill loader → read `.agents/skills/<name>/SKILL.md` → ask user to paste / apply `AGENTS-MICRO.md` in `Profile-D`).
- Priority order (Owner instruction & Data Wall/governance → `skill-bootstrap` & process skills → phase/domain skills).
- Clean-room rationalization / red-flags table ("simple question", "need context first", "quick git check", "overkill", "already know it", "one quick step").
- Owner-waiver rule + prompt-injection safety boundary.

- [ ] **Step 2: Author `execution-physics/SKILL.md`**

Include the 4 abstract Runtime Execution Profiles (`Profile-A: Local-Bounded`, `Profile-B: Rate-Limited-Remote`, `Profile-C: Full-Harness`, `Profile-D: Small-Context-Chat`), 4-Tier Immutable-to-Mutable Prompt Prefix Topology (no timestamps/UUIDs/turn counters in Tiers 1–2), State Delta protocol schema (matching `docs/templates/state-delta-template.yaml`), rolling compaction checkpoint (`RATIFIED_CHECKPOINT_vN`) + re-read Git after compaction, rate-limit backoff (`2s -> 4s -> 8s`, drop to `N=1`), anti-loop escalation (`>3` bounces without new verified evidence → Owner), and "no conversational judge agents" rule. Zero vendor/model/engine names.

- [ ] **Step 3: Author `architecture-economics/SKILL.md`**

Include 4 Mandatory Axes (`Adoptability`, `Suitability`, `Sustainability`, `Scalability`), pairing rationale + rejected alternatives + reconsideration trigger, pre-code compute/speed/memory/KV/token/infra budgeting (`$0` first), efficiency techniques (caching, batching, indexing, streaming, local-vs-remote routing), `stack-skeptic` adversarial veto checklist (N+1, cold starts, vendor lock-in, SPOFs, license horizon, over-engineering), threat modeling (STRIDE-style + CSA MAESTRO 7 layers + OWASP Top 10 for Agentic/LLM Apps `2026` citing official URLs without guessing unverified `ASI01` title), and `RISK_ACCEPTED` Owner override rules.

- [ ] **Step 4: Author `contracts-and-state/SKILL.md`**

Include `L1B` pure domain modeling (entities, value objects, ubiquitous language/`GLOSSARY.md`, finite state machines, invariants, failure states — zero tool/DB assumptions), `L3A` interface/API contracts (OpenAPI `v3.2.1`/`3.1`, JSON Schema Draft `2020-12`, Protobuf/gRPC/GraphQL, CLI flags + exit codes, standardized error payloads, versioning), UX/accessibility/agent-interaction (empty/loading/error/degraded states, WCAG `2.2` + `wcag2ict-22`/`wcag2mobile-22`, autonomy slider, sync vs async UX, communicating confidence/uncertainty, proactive-vs-intrusive balance, graceful failure), and `L3B` data/state/concurrency/memory (schemas, indexes, transactions, idempotency, locking, cache invalidation, offline/sync conflicts, expand-contract zero-downtime migrations + rollback limits, agentic short-term vs long-term memory boundaries & poisoning defense).

- [ ] **Step 5: Author `evals-and-improvement/SKILL.md`**

Include `L5A`/`L5B` deterministic + holistic evaluation strategy (unit/integration/contract/property/fuzz/perf/E2E mapped to `AC-XX`; curated eval sets, component evals for tools/planning/memory/learning, holistic E2E/consistency/coherence/hallucination/adversarial evals; never claim one sample proves safety), safe experimentation (shadow mode, canary, A/B, owner approval before fault injection), and `L6C` closed-loop continuous improvement (incidents/feedback/review defects → backlog → code/prompt/tool/ADR fix → permanent regression eval; nonparametric exemplars/repo memory first, offline fine-tuning/SFT/DPO/RLVR only with measured baseline + data/license clearance).

- [ ] **Step 6: Author `ops-and-release/SKILL.md`**

Include `L6A` observability & resilience (structured JSON logs w/ correlation IDs redacting `RED` data, health/readiness/liveness probes, OpenTelemetry SemConv `1.46.0` + GenAI repo explicitly flagged *Development — pin schema URL*, metrics/traces/alerts, distribution-shift & user-feedback signals, metric ownership, timeouts, exponential backoff + jitter, circuit breakers, bulkheads, graceful shutdown, idempotency) and `L6B` release engineering (reproducible builds, containers/binaries, least-privilege SHA-pinned CI/CD, `.env.example`, SLSA `v1.2` build provenance target, SBOM/license bundle, changelog, zero-downtime migration & tested rollback runbooks, operator `README.md`).

- [ ] **Step 7: Verify line counts and vendor-neutrality of all 6 new skills**

Run: `python3 -c 'import pathlib, sys; sys.path.insert(0, ".agents-proposed/scripts"); import validate_skills as v; names=["skill-bootstrap","execution-physics","architecture-economics","contracts-and-state","evals-and-improvement","ops-and-release"]; bad=[]; [bad.append((n,len(t.splitlines()),m.group(0) if (m:=v.VENDOR_NEUTRAL_RE.search(v.strip_yaml_frontmatter(t))) else None)) for n in names for t in [(pathlib.Path(".agents-proposed/.agents/skills")/n/"SKILL.md").read_text()] if len(t.splitlines())>=500 or v.VENDOR_NEUTRAL_RE.search(v.strip_yaml_frontmatter(t))]; assert not bad, bad; print("OK: 6 new skills <500 lines & vendor-neutral")'`
Expected: `OK: 6 new skills <500 lines & vendor-neutral` (exit `0`).

- [ ] **Step 8: Commit**

```bash
git add .agents-proposed/.agents/skills/{skill-bootstrap,execution-physics,architecture-economics,contracts-and-state,evals-and-improvement,ops-and-release}
git commit -m "feat(scaffold): add 6 vendor-neutral lifecycle skills including skill-bootstrap"
```

---

### Task 4: Upgrade Existing First-Party Skills & `PROVENANCE.md`

**Files:**
- Modify:
  - `.agents-proposed/.agents/skills/ship-pipeline/SKILL.md`
  - `.agents-proposed/.agents/skills/doc-grounding/SKILL.md`
  - `.agents-proposed/.agents/skills/handoff/SKILL.md`
  - `.agents-proposed/.agents/skills/code-review/SKILL.md`
  - `.agents-proposed/.agents/skills/executing-plans/SKILL.md`
  - `.agents-proposed/.agents/skills/PROVENANCE.md`

**Interfaces:**
- Consumes: Task 2 role names (11 roles), Task 3 skill names (6 new skills), Spec §5.2–§5.3 & §6.
- Produces: Synchronized first-party skills (zero stale `product-architect`/`builder`/`qa-verifier` refs, zero `Antigravity` literal in `ship-pipeline/SKILL.md:14`), updated `PROVENANCE.md` covering all **17** skills + `2026-12-23` verified standards citations.

- [ ] **Step 1: Check existing skills for stale v2 role names**

Run: `rg -n '\b(product-architect|qa-verifier|builder)\b' .agents-proposed/.agents/skills/`
Expected: Shows exact lines in `ship-pipeline`, `executing-plans`, etc. (confirm verbatim upstream skills `systematic-debugging`, `verification-before-completion`, `wait-what` stay untouched).

- [ ] **Step 2: Update `ship-pipeline`, `doc-grounding`, `handoff`, `code-review`, and `executing-plans`**

- `ship-pipeline/SKILL.md`: Remove `Antigravity` literal (replace with `"deprecated legacy workflow files"`); start at `G0` (`skill-bootstrap` + `execution-physics`); encode the **6 Sequential Gates / 11 Roles / 16 Lenses** with `ADOPTION-LEVELS.md` collapse note, Risk-Tier applicability (`Tier 0`–`3`, `HOTFIX`), and `RISK_ACCEPTED` Owner override path.
- `doc-grounding/SKILL.md`: Add `[UNVERIFIED_OFFLINE]` queue-back rule (web search unavailable → flag openly, cannot sign off `G2` until verified or explicitly risk-accepted per policy).
- `handoff/SKILL.md`: Update role enum to 11 roles; add `active_gate`, `active_lens`, `runtime_profile`, and `last_checkpoint_id` instructions.
- `code-review/SKILL.md`: Keep MIT attribution header, two-axis structure, and `UA`/`FA`/`DC` verbatim intact; add one bullet checking `G2`/`G3` ADR/contract drift and `G6` rollback/telemetry presence on Tier 2–3 diffs.
- `executing-plans/SKILL.md`: Replace any stale `builder`/`qa-verifier` role references with `core-builder`/`qa-evaluator` (keep MIT attribution header intact).

- [ ] **Step 3: Update `.agents-proposed/.agents/skills/PROVENANCE.md`**

Add rows for all 6 new first-party skills (`skill-bootstrap`, `execution-physics`, `architecture-economics`, `contracts-and-state`, `evals-and-improvement`, `ops-and-release`), bump `Verified via gh api:` note with `Standards verified: 2026-12-23`, and add a compact **Verified External Standards (`2026-12-23`)** table listing OpenAPI `v3.2.1`, JSON Schema `2020-12`, WCAG `2.2`, OTel SemConv `1.46.0` (GenAI *Development*), CSA MAESTRO, OWASP Top 10 Agentic/LLM `2026`, and SLSA `v1.2`.

- [ ] **Step 4: Commit**

```bash
git add .agents-proposed/.agents/skills/{ship-pipeline,doc-grounding,handoff,code-review,executing-plans,PROVENANCE.md}
git commit -m "docs(scaffold): align existing skills and provenance with 6-gate 17-skill v3"
```

---

### Task 5: Core Standing Docs & Opt-In Tier 2–3 Templates

**Files:**
- Modify:
  - `.agents-proposed/AGENTS.md`
  - `.agents-proposed/AGENTS-MICRO.md`
  - `.agents-proposed/GOVERNANCE.md`
  - `.agents-proposed/docs/pre-code-gate-template.md`
- Create:
  - `.agents-proposed/docs/templates/stack-matrix-template.md`
  - `.agents-proposed/docs/templates/risk-signoff-template.yaml`
  - `.agents-proposed/docs/templates/state-delta-template.yaml`
  - `.agents-proposed/docs/templates/ops-telemetry-template.yaml`
  - `.agents-proposed/docs/templates/shipment-manifest-template.md`

**Interfaces:**
- Consumes: Spec §5.1–§5.3, §6 (`skill-bootstrap`, `execution-physics`, etc.), §7; Task 1 `VENDOR_NEUTRAL_RE` + byte/line budgets.
- Produces: Lean vendor-neutral standing docs + 5 opt-in Tier 2–3 templates (never mandatory for Tier 0–1).

- [ ] **Step 1: Update `AGENTS.md` (≤150 lines / ≤8,192 bytes, zero vendor names)**

Remove `Claude Code` from line 3 HTML comment (replace with `"Keep <=150 lines / <=8 KiB. Thin harness adapter files live outside core methodology."`). Put `skill-bootstrap` as step #1 of Mandatory Read Order (*"On starting ANY conversation, load/invoke `.agents/skills/skill-bootstrap/SKILL.md` before ANY response, including clarifying questions"*). Update references to 6 gates, 11 canonical roles, 17 skills, Runtime Profiles, Risk-Tier Matrix (`GOVERNANCE.md` §4), `RISK_ACCEPTED`, and opt-in `docs/templates/`. Verify byte/line count immediately.

- [ ] **Step 2: Update `AGENTS-MICRO.md` (≤25 lines, zero vendor names)**

Rule #1 = load/apply `skill-bootstrap` (check available skills first before ANY response, incl. clarifying questions). Compactly cover: 6 gates + Domain/4-Axis Stack/Budget check before coding, `[UNVERIFIED_OFFLINE]` rule, State Delta/compaction reminder, Data Wall, `RISK_ACCEPTED` Owner-only floor, 11-role handoff, sync checks, Report Gate.

- [ ] **Step 3: Update `GOVERNANCE.md`**

Update §1 Roles table (note 11 canonical advisory roles, zero agent voting/merge rights), §3–§4 with **Owner `RISK_ACCEPTED` override policy + hard safety floor**, full **Per-Task Risk-Tier Gate Matrix** (`Tier 0/1/2/3/HOTFIX` mirroring Spec §5.3), **Autonomy Slider & Escalation Design** table (suggest / draft-and-confirm / bounded-auto / owner-gate by tier), **Trust Lifecycle & Accountability** bullet list, and §5 note on permission-isolation + vendor-neutrality lint in `validate_skills.py`.

- [ ] **Step 4: Extend `docs/pre-code-gate-template.md`**

Keep existing 6 sections intact; add compact Tier-gated fields for `L1B` (Domain Model & State Machines — `N/A` if Tier 0 or unchanged state), `L2B` (4-Axis Stack, Pairing & Compute/Cost Budget — `N/A` unless Tier 2–3 or new dep/API), and `L2C` (Skeptic & Threat Sign-Off: `APPROVED | VETOED | RISK_ACCEPTED | N/A (Tier 0–1)`).

- [ ] **Step 5: Create the 5 opt-in Tier 2–3 templates under `docs/templates/`**

Each template starts with a 1-line note: *Optional Tier 2–3 template — not required for Tier 0–1 tasks.*
1. `stack-matrix-template.md` — 4 axes (Adoptability, Suitability, Sustainability, Scalability), pairing rationale, compute/latency/memory/KV/token/cost budget, rejected options, reconsideration trigger.
2. `risk-signoff-template.yaml` — `status: APPROVED|VETOED|RISK_ACCEPTED`, threat checks (STRIDE-style, CSA MAESTRO layers, OWASP Agentic/LLM Top 10 `2026`), lock-in/N+1/memory/cost/license audit, `owner_override:` block (`rationale`, `trigger`, `approved_by`, `date`, `red_secret_floor_respected: true`).
3. `state-delta-template.yaml` — Append-only blackboard delta (`gate`, `role`, `lens`, `status`, `artifact_id`, `doc_citations`, `summary`, `blocking_issues`, `next_role`) + `RATIFIED_CHECKPOINT_vN` compaction block.
4. `ops-telemetry-template.yaml` — Structured JSON logs, correlation IDs, redaction, health/readiness/liveness, OpenTelemetry SemConv `1.46.0` (+ GenAI *Development* pinned `schema_url` placeholder), SLOs/alerts, timeouts/retries/breakers, drift & feedback signals, metric owner.
5. `shipment-manifest-template.md` — Reproducible build receipt, SLSA `v1.2` provenance level target, SBOM/license bundle, `.env.example` check, migration & tested rollback runbook, eval regression hook, operator `README.md` link.

- [ ] **Step 6: Verify budgets on `AGENTS.md` and `AGENTS-MICRO.md`**

Run: `python3 -c 'import pathlib; a=pathlib.Path(".agents-proposed/AGENTS.md"); m=pathlib.Path(".agents-proposed/AGENTS-MICRO.md"); ab=a.read_bytes(); al=ab.decode().count("\n")+1; ml=len(m.read_text().rstrip("\n").splitlines()); print(f"AGENTS.md: {al} lines / {len(ab)} bytes; AGENTS-MICRO.md: {ml} lines"); assert al<=150 and len(ab)<=8192 and ml<=25'`
Expected: `AGENTS.md: <=150 lines / <=8192 bytes; AGENTS-MICRO.md: <=25 lines` (exit `0`).

- [ ] **Step 7: Commit**

```bash
git add .agents-proposed/AGENTS.md .agents-proposed/AGENTS-MICRO.md .agents-proposed/GOVERNANCE.md .agents-proposed/docs/pre-code-gate-template.md .agents-proposed/docs/templates
git commit -m "feat(scaffold): align standing docs and add 5 opt-in tier 2-3 templates"
```

---

### Task 6: Portability, GitHub Templates & Reference Docs Synchronization

**Files:**
- Modify:
  - `.agents-proposed/ADOPTION-LEVELS.md`
  - `.agents-proposed/SANDBOX-PLAYBOOK.md`
  - `.agents-proposed/PROVIDER-APPENDIX.md`
  - `.agents-proposed/HANDOFF.md`
  - `.agents-proposed/GLOSSARY.md`
  - `.agents-proposed/SCOPE.md`
  - `.agents-proposed/AGENTS.uape-delta.md`
  - `.agents-proposed/README.md`
  - `.agents-proposed/CHANGELOG.md`
  - `.agents-proposed/.github/pull_request_template.md`
  - `.agents-proposed/.github/ISSUE_TEMPLATE/task.md`

**Interfaces:**
- Consumes: Task 2 (11 roles), Task 3 (17 skills incl. `skill-bootstrap`), Task 5 (`docs/templates/*`, Risk-Tier Matrix, `RISK_ACCEPTED`).
- Produces: Consistent counts (`6 gates`, `11 roles`, `16 lenses`, `17 skills`, `5 opt-in templates`), zero broken relative links, zero vendor leaks in `SANDBOX-PLAYBOOK.md`.

- [ ] **Step 1: Update `ADOPTION-LEVELS.md`, `SANDBOX-PLAYBOOK.md`, and `PROVIDER-APPENDIX.md`**

- `ADOPTION-LEVELS.md`: Show L0 Lite collapsing 6 gates → 3 minimal checkpoints (Frame+Check → Build+Test → SecretScan+PR, no template spam); L1 Standard; L2 Full Org / 0-to-Shipment (6 gates, 11 roles, 16 lenses, 17 skills, optional `docs/templates/*`). Add **Agentic / AI Systems** overlay row (eval sets, MAESTRO + OWASP `2026`, OTel GenAI dev, autonomy slider, memory poisoning & compaction).
- `SANDBOX-PLAYBOOK.md`: Map `A1`–`A5` archetypes ↔ `Profile-A`–`D` Runtime Execution Profiles; update 6-Line Bootstrap Prompt (line 1 invokes `skill-bootstrap` before ANY response, line 4 lists all 11 roles); preserve Data Wall & 24-Hour Exit Test. Zero vendor names.
- `PROVIDER-APPENDIX.md`: Add **Runtime Profile** column to snapshot table (keep all vendor/provider names exclusively here; keep `Verified: 2026-12-21 · Re-verify: 2027-03-21` intact).

- [ ] **Step 2: Update `HANDOFF.md`, `GLOSSARY.md`, `SCOPE.md`, `AGENTS.uape-delta.md`, `README.md`, `CHANGELOG.md`**

- `HANDOFF.md`: Add `Active Gate`, `Active Lens`, `Runtime Profile`, `Last Checkpoint ID`; update role enum to 11 roles.
- `GLOSSARY.md`: Add `Skill-First Gate`, `Runtime Execution Profile`, `State Delta`, `Compaction Checkpoint`, `Autonomy Slider`, `RISK_ACCEPTED`, `MAESTRO`, `SLSA`, `OTel GenAI SemConv (dev)`.
- `SCOPE.md`: Align current stage/spec pointer to v3 (`2026-12-23` design spec) without bloat.
- `AGENTS.uape-delta.md`: Update safe non-destructive `UAPE` promotion list for 11 roles, 17 skills, `docs/templates/`, `scripts/test_validators.py`, and `skill-bootstrap` pointer (explicitly noting live `UAPE` `.agents/skills/repo-governance/` stays authoritative!).
- `README.md` & `CHANGELOG.md`: Update v3 summary, counts (`6 gates · 11 roles · 16 lenses · 17 skills`), link to `docs/specs/2026-12-23-universal-0-to-shipment-design.md` and `docs/plans/2026-12-23-universal-0-to-shipment-plan.md`, and add `test_validators.py` command. Keep `UNVERIFIED` / Report Gate opening & closing lines in `README.md`.

- [ ] **Step 3: Update `.github/pull_request_template.md` and `.github/ISSUE_TEMPLATE/task.md`**

Add lightweight optional fields: `Gate(s) / Lens(es)`, `Eval / Telemetry / Rollback` checkbox line (noting `N/A for Tier 0–1`), and `RISK_ACCEPTED` override link line in PR template.

- [ ] **Step 4: Commit**

```bash
git add .agents-proposed/ADOPTION-LEVELS.md .agents-proposed/SANDBOX-PLAYBOOK.md .agents-proposed/PROVIDER-APPENDIX.md .agents-proposed/HANDOFF.md .agents-proposed/GLOSSARY.md .agents-proposed/SCOPE.md .agents-proposed/AGENTS.uape-delta.md .agents-proposed/README.md .agents-proposed/CHANGELOG.md .agents-proposed/.github/pull_request_template.md .agents-proposed/.github/ISSUE_TEMPLATE/task.md
git commit -m "docs(scaffold): synchronize portability layer, glossary, and github templates to v3"
```

---

### Task 7: Full Verification, Live Negative Controls & Fresh-Session Review

**Files:**
- Read/verify only (no unplanned edits).

**Interfaces:**
- Consumes: Tasks 1–6.
- Produces: Observed exit-0 verification receipts + clean `git diff --name-only main` isolation proof + independent `reviewer` report.

- [ ] **Step 1: Run all stdlib validator unit tests and repository checks**

Run:
```bash
python3 -m unittest discover -s .agents-proposed/scripts -p 'test_*.py' -v && \
python3 .agents-proposed/scripts/sync_stacks.py --root .agents-proposed --check && \
python3 .agents-proposed/scripts/sync_agents.py --root .agents-proposed --check && \
python3 .agents-proposed/scripts/validate_skills.py --root .agents-proposed
```
Expected: All exit `0`; final line prints `OK: validated 17 skills, 11 Copilot agents, 11 Antigravity agents, ...`.

- [ ] **Step 2: Verify zero live `UAPE` files modified and clean working tree**

Run: `git status --short && git diff --name-only main | grep -v '^\.agents-proposed/' || echo "ISOLATION_OK"`
Expected: Working tree clean and `ISOLATION_OK` (zero files outside `.agents-proposed/`).

- [ ] **Step 3: Dispatch fresh read-only `reviewer` subagent (independent of author)**

Check full diff (`git diff main...HEAD`) along Standards + Spec axes + `UA`/`FA`/`DC` signals + spot-check `skill-bootstrap` wording & vendor neutrality. Fix any `BLOCKING` finding, re-run Step 1 if anything changed, and report final gate (`READY` or `UNVERIFIED`) with closing disclosure.

---

## Self-Review Check (Completed)

- **Spec coverage:** Every §5 role/tool/override/Risk-Tier requirement → Tasks 1, 2, 5. All 6 new skills (incl. Owner's `skill-bootstrap`) → Task 3. Existing skill updates + `PROVENANCE.md` → Task 4. Standing docs + 5 opt-in templates → Task 5. Portability/GitHub templates/delta/README → Task 6. Full verification + negative controls + isolation + fresh review → Task 7.
- **Step clarity:** Every code step names exact file paths, constants, function signatures, values, and checkable commands; no TBD placeholders.
- **Type/name consistency:** `skill-bootstrap`, `execution-physics`, `architecture-economics`, `contracts-and-state`, `evals-and-improvement`, `ops-and-release`; 11 role names; `READ_ONLY_ROLES`, `NO_EXEC_ROLES`, `MUTATING_TOOLS`, `EXEC_TOOLS`, `VENDOR_NEUTRAL_RE`, `strip_yaml_frontmatter`, `check_role_permissions`, `iter_vendor_neutral_targets` match identically across Tasks 1–7.
- **Review Focus coverage:** All 5 failure modes (`copilot_tools` frontmatter, dotted names + `CLAUDE.md`, generated-file `replace_file_content`, `.yaml` templates, orphan v2 files) have explicit tests in Task 1.
- **Proportion:** Concise task plan (~270 lines) comparable to the spec (~265 lines), zero bloated code transcripts.
