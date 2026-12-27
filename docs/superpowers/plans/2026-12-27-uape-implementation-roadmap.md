UNVERIFIED

# UAPE implementation roadmap — 2026-12-27

**Repository:** `kvrstudies-droid/UAPE`  
**Plan status:** Ready for repository-owner execution  
**Scope:** Phased, evidence-led implementation of the recommended roadmap.  
**Baseline commit:** `26ca5c3daeeb694e6e173ec46280e012893bc1d2`  
**Baseline date:** 2026-12-27  

> This plan preserves existing UAPE governance, accepted ADRs, contracts, and engineering invariants. It does not authorize direct commits to `main`, bypassing branch rules, merging an unapproved PR, changing repository permissions, deleting branches, or releasing software.

## 0. Scope declaration

- **User / problem:** UAPE needs to continue from its existing mature engineering baseline toward reliable shipment without duplicating governance, destabilizing its deterministic publishing core, or treating green partial CI as proof of end-to-end product readiness.
- **Goal:** Deliver a sequenced, reviewable set of repository changes and verification evidence that closes existing release-critical work, reconciles portable agent skills, strengthens GitHub governance and CI, and proves each distribution channel independently.
- **In scope:** Baseline preservation; reconciliation of PR #73 and PR #74; selective skill adoption; GitHub controls audit; CI/evidence extensions; Python package, CLI, NiceGUI, desktop, installer, and PDF distribution readiness.
- **Explicitly out of scope:** Replacing `AGENTS.md`; replacing `.agents/skills/repo-governance`; wholesale promotion of `.agents-proposed`; changing CWC/FA/LCC/VCC/CE contracts without separate scoped review; rewriting history; direct push to `main`; merging PRs without required review/checks; branch deletion; production deployment; permission/secret/ruleset changes without explicit owner authorization.
- **Acceptance:** Each phase produces a bounded scope, linked implementation plan, isolated branch and PR, relevant test evidence, review outcome, rollback/recovery note, and explicit human disposition for any residual risk.
- **Scope record:** This plan is the documented Scope Declaration fallback because the GitHub integration rejected Issue creation with HTTP 403 (`Resource not accessible by integration`). The owner's instruction in the active conversation authorizes roadmap execution, but does not override repository protections or separate high-impact approval gates.

## 1. Verified baseline snapshot

### Repository

- Public repository: `https://github.com/kvrstudies-droid/UAPE`
- Default branch: `main`
- Observed `main` SHA: `26ca5c3daeeb694e6e173ec46280e012893bc1d2`
- `main` is reported protected by the branches API.
- Repository metadata reports connected identity permissions `pull=true`, `push=true`, `admin=false`, `maintain=false`; however, the GitHub integration returned HTTP 403 for branch creation and issue creation, and HTTP 403 for branch-protection inspection. Effective write access is therefore **not operationally available through this session**.
- Container `git clone` was attempted but DNS/network access to `github.com` failed. No local checkout or test execution was possible.

### Current authoritative repository assets

- `AGENTS.md` — repository working contract and authority order.
- `.agents/skills/repo-governance/SKILL.md` v4.0 — active engineering governance skill.
- `.agents/skills/repo-governance/references/implementation-plan.md` and `pull-request.md` — required templates.
- `PRE-CODE-GATE.md`, `SECURITY.md`, `CHANGELOG.md` — three adopted governance artifacts.
- `contracts/` — CWC 1.0.0, FA 1.0.0, LCC 1.0.0, VCC 1.0.0 and related schemas/evidence.
- `docs/adr-0001` through `docs/adr-0014` — accepted domain and owner decisions.
- `.github/workflows/ci.yml` — Six-Stage Verification Gate.
- `.github/workflows/windows-installer.yml` — existing PyInstaller/Inno Setup Windows MVP 01 workflow.
- `scripts/build_release_manifest.py` — release artifact, invariant and clean-install verification.
- `src/uape_layout/`, `studio_app.py`, `master.typ`, `typst_renderer.py`, `tests/` — existing publishing engine and Studio.

### Existing governance decision that must remain intact

ADR-0014 D4 explicitly adopted only `SECURITY.md`, `CHANGELOG.md`, and `PRE-CODE-GATE.md` from `.agents-proposed/`. The remainder of `.agents-proposed/` stays reference material. Do not wholesale promote its 6-gate / 11-role / 17-skill scaffold or overwrite the active governance skill. Reuse individual compatible skills only after gap analysis, provenance/license checks, and a separate owner-approved PR.

### Observed CI evidence on baseline

- Six-Stage Verification Gate, run `52005793236`, completed successfully on `main` SHA `26ca5c3...`.
- Windows MVP 01 Installer, run `52005793342`, completed successfully on `main` SHA `26ca5c3...`.
- The six-stage run contained successful `Verify all six stages` and `Studio smoke (Operator Studio, 10-tab render)` jobs.
- The Windows run contained a successful `Build Windows MVP 01 Installer (PyInstaller + Inno Setup)` job.
- These results verify the observed baseline workflow jobs only. They do not prove untested desktop runtime paths, native-reader Telugu quality, physical print quality, or a human installation exercise.

## 2. Open pull-request dispositions

### PR #73 — Automatic Colour Engine CE-1.0.0

URL: https://github.com/kvrstudies-droid/UAPE/pull/73

- Head: `arena/111f123c-uape` @ `474382a4b7d3dd0e2e72961b98a73b5f13364651`.
- Comparison against current `main`: `ahead` by 3, `behind` by 0; mergeable reported `true`.
- Latest inspected PR workflows: Six-Stage Verification Gate `52005804668` and Windows MVP 01 Installer `52005804673`; both completed successfully.
- Review history: initial council review found seven concrete issues. Author response records reproductions, regression fixes and dispositions in commit `8fb8a89`; a subsequent council sign-off records those findings fixed/dispositioned. The response reports colour-engine tests and related regressions, with one local Cairo-related skip; CI is the remote authoritative evidence.
- **Remaining merge gate:** latest review submissions surfaced by the connector are `COMMENTED`, not `APPROVED`. Obtain the repository's required independent formal approval and verify all branch rules/required checks. This plan does not merge PR #73 or bypass a review requirement.
- **Recommended action:** keep as the first merge candidate after formal approval and a fresh check of the exact head SHA, checks, and review state.

### PR #74 — Studio hardening + Tauri v2 desktop shell

URL: https://github.com/kvrstudies-droid/UAPE/pull/74

- Head: `feature/studio-mvp01-hardening-track-a` @ `0f3c0cc5a64be349989b37c13d5c2d4b3946a1b0`.
- PR contains 49 changed files, approximately 11,868 additions and 40 deletions.
- Comparison against current `main`: diverged; PR is ahead by 4 and behind by 1; mergeable reported `false`. Merge base is `21ecaa12ba396771c803d432d59bef81c5ee0ff4`.
- Latest inspected PR workflow on the head: Six-Stage Verification Gate `52002350547` passed. The observed run list did not show a Windows installer or Tauri desktop workflow for this exact head.
- Existing review explicitly states “Do not merge as-is” and identifies 3 Critical + 7 Important defects. The current fetched files still exhibit several of these findings.
- **Disposition:** HOLD. First reconcile the branch with current `main` without rewriting reviewed history. Then remediate the complete review list in small commits/PRs and add runtime-specific CI. Do not merge based on six-stage backend CI alone.

#### PR #74 — critical findings and closure criteria

1. **State DTO schema mismatch (Critical).** `GET /state` serializes Pydantic model with `by_alias=True`, exposing aliases such as `import` and `doc_meta`, while TypeScript UI expects `import_` and `doc_title`.
   - Closure: define one canonical response DTO or align the frontend types and every consumer to the actual API shape; add contract/integration tests asserting the complete response shape; exercise initial desktop load with real API response.
2. **Reset-invariant bypass (Critical).** `{ "_reset": true }` is routed through generic `set_control()` rather than the established `reset_section()` path.
   - Closure: explicitly route section reset through the canonical reset API with an audited reset control ID/reason; add positive and negative tests proving defaults, persistence, and audit event parity with NiceGUI; reject malformed reset requests.
3. **Non-executable Tauri `externalBin` placeholder (Critical).** The Linux target-suffixed sidecar file is a comment placeholder, not an executable binary.
   - Closure: remove the fake executable from the tracked build path; build a real target-triple PyInstaller sidecar artifact in the appropriate packaging workflow, or implement a documented development fallback that does not package a false binary; verify actual sidecar launch on target OS.
4. **Export directory mismatch (Important).** `ExportRequest.directory` defaults independently of the sidecar's configured export root.
   - Closure: represent omitted directory as `None`, resolve it against configured `export_dir`, validate target confinement, map invalid user input to stable client errors, and test custom roots.
5. **Sidecar readiness race (Important).** Tauri may emit `sidecar-ready` before React registers the event listener; server announces readiness before Uvicorn is actually listening.
   - Closure: persist readiness in Rust-managed state and expose a synchronous/getter command for late listeners; only publish ready after the bound socket is serving requests (or pass the pre-bound socket to the server); test early-event and port-bind race conditions.
6. **Lifecycle and excessive webview shell capabilities (Important).** Child shutdown can be sent twice and shell permissions are exposed to webview despite Rust owning process control.
   - Closure: make shutdown idempotent; take/drop child handle exactly once; remove unneeded webview shell capabilities; test close/exit and unexpected sidecar termination.
7. **Bearer token in `localStorage` (Important).** Ephemeral token is persisted in browser storage.
   - Closure: keep token in memory only, deliver via Tauri-managed IPC/state, clear on process restart, and test that browser storage/build artifacts contain no token.
8. **Sidecar thread-safety and validation parity (Important).** Mutations lack a shared lock, field-validation parity, and preview stale-state handling.
   - Closure: serialize state writes with a lock or single-writer mechanism; invoke existing field validation before mutation; mark derived preview stale when geometry-affecting state changes; add concurrent-write and invalid-field tests.
9. **NiceGUI Track A defects (Important).** Preset mutation can precede a failing batch commit; staged-source cleanup can run after rollback; cleanup compares raw paths; relative staged asset paths are not rooted into Typst compilation.
   - Closure: stage all state changes and commit atomically; perform file cleanup only after successful state commit and compare resolved paths; pass the controlled import root/assets to compilation; test rollback and shared-reference retention.
10. **Frontend runtime and PDF.js lifecycle defects (Important).** Several operations lack user-visible error handling; folder picker does not stage files; duplicate form IDs exist; PDF.js document/render tasks are not fully destroyed/cancelled; READY may be shown before a successful render.
   - Closure: consistent async error boundaries; real file staging and validation; unique IDs; cancel render tasks and destroy documents on lifecycle changes; clear invalid preview; READY only after successful page render; add component/service tests plus an end-to-end smoke journey.

#### Required PR #74 verification layers

- Python: focused sidecar, Studio, import, asset-staging and state-invariant tests; full six-stage CI.
- Frontend: `npm ci`, `npm run typecheck`, `npm run build`.
- Rust/Tauri: `cargo check` on supported CI platform(s); validate least-privilege capabilities and target-triple sidecar artifact.
- Integration: sidecar start/readiness/auth/state/reset/import/render/export/shutdown; unauthorized requests rejected; no bearer token persisted; desktop UI reaches READY only after real PDF render.
- Platform: actual packaged application launch/install smoke test on Windows at minimum; Linux target only if maintained as a supported distribution.
- Review: independent reviewer re-checks all 10 findings against the latest commit. All must be fixed or explicitly accepted by the owner with bounded residual risk; critical findings cannot be waived for shipment.

## 3. Sequenced roadmap and gates

### Phase 0 — Baseline preservation and open-work reconciliation

**Status:** Repository discovery completed; persistent GitHub tracking/branch publication blocked by integration permissions.

Activities:
- Preserve baseline SHA and existing source-of-truth documents.
- Keep ADR-0014 partial adoption decision intact.
- Record PR #73 and PR #74 dispositions above.
- Identify the current `main` CI run IDs and exact PR head SHAs.
- Do not delete branches or merge PRs during baseline work.

**Exit gate:** This plan is checked into an isolated branch/PR; owners can see immutable baseline references, explicit PR dispositions, risk list, acceptance criteria, and next action. GitHub write access is required to complete this publication gate.

### Phase 1 — Close existing release-critical work

Order:
1. PR #73: request/obtain independent formal approval; refresh head/check/review state; merge only if the repository's merge rules are satisfied.
2. PR #74: resolve divergence against current `main`; split Track A NiceGUI hardening and Track B Tauri shell where practical; fix findings 1–10; add actual desktop CI and smoke verification.
3. Re-run full repository CI and relevant distribution checks on the final candidate commits.

**Exit gate:** PR #73 is merged only with formal approval and required checks. PR #74 has no unresolved critical defects, all important findings have tested closure or owner disposition, runtime gates pass, and required review is complete. Release readiness is not inferred from CI alone.

### Phase 2 — Reconcile portable skills

Activities:
- Inventory active `.agents/skills/repo-governance`, legacy project skills in `skills/`, and all `.agents-proposed` skills.
- Map each proposed skill to an existing active skill, project contract, or real uncovered workflow.
- Preserve upstream provenance and license notices for vendored content.
- Do not copy content from an unlicensed upstream source; clean-room guidance only when justified.
- Prioritize verification-before-completion, TDD, code review, security/license review, documentation grounding, contracts/state, evaluation, and ops/release.
- Adopt only skills that have a clear trigger, input/output, tools, verification steps, owner, tests, and compatibility evidence for the target agent clients.
- Keep provider-specific behavior in dated appendices rather than universal core instructions.

**Exit gate:** No duplicate source of truth; skill metadata/links/provenance validate; negative controls catch permission leaks, missing references and unsupported vendor assumptions; active `AGENTS.md` remains concise and backward-compatible.

### Phase 3 — GitHub governance audit and strengthening

Activities:
- Obtain an owner/admin-mediated readout of effective branch protection/rulesets because this connected integration cannot read the protection endpoint.
- Verify required PR reviews, CODEOWNERS coverage, required status checks, stale-approval dismissal, conversation resolution, force-push/deletion restrictions, and merge queue requirements where applicable.
- Audit workflow-level and job-level `permissions`; reduce permissions to the minimum needed by each job.
- Inspect all untrusted GitHub event input handling and shell interpolation.
- Verify secret scanning/push protection, dependency graph/review, Dependabot, CodeQL or equivalent, and artifact attestations according to actual repository visibility/plan availability. Do not assume feature availability.
- Record the outcome and exact settings evidence; do not change settings without separate owner/admin authorization.

**Exit gate:** An admin-reviewed control matrix records effective settings, exceptions, owner, and remediation; no high-risk permission changes are made without approval.

### Phase 4 — Extend universal quality gates and CI evidence

Activities:
- Preserve current six-stage CI as the backend/domain verification baseline.
- Add repository policy/skill validation only after Phase 2 adopts the relevant scripts and skills.
- Add separate frontend/typecheck/build and Rust/Tauri checks for desktop code.
- Add sidecar API contract, startup/readiness, auth, reset, concurrent state, import/render/export and shutdown integration tests.
- Retain PDF/A veraPDF, font assurance, layout composition, visual critic, sandbox, wheel install and Studio smoke evidence.
- Ensure every gate fails for the defect it claims to catch (negative controls); record exact skip reasons.
- Keep jobs separable so a failure points to the affected subsystem; avoid one monolithic script that obscures diagnosis.

**Exit gate:** Every mandatory check has an explicit name, deterministic trigger, failure semantics and evidence retention; the PR template reports passed/failed/skipped/unavailable honestly.

### Phase 5 — Distribution-specific shipment and operations

Verify each channel independently:

| Channel | Required proof |
|---|---|
| Python package | Wheel/sdist build; clean isolated install outside checkout; dependency/license/notices inventory; consumer fixtures |
| CLI (`uape-render`) | stdin/stdout byte hygiene; no partial PDF on failure; multi-format import; deterministic output; exit-code contract |
| NiceGUI Studio | ten-tab smoke; persistence/reload; atomic controls; import/assets/preview/export; invariant report |
| Windows PyInstaller/Inno Setup | CI build; install/uninstall on real Windows host; first-launch and file-output tests; packaged resource/font/renderer checks |
| Tauri desktop | sidecar lifecycle/security/API contract; React typecheck/build; `cargo check`; packaged target smoke and update/uninstall behavior |
| Digital PDF | embedded fonts/ToUnicode; PDF/A-2u veraPDF evidence where claimed; visual regression; navigation/metadata |
| Print PDF | separately defined print-target acceptance, printer/profile validation and physical proof; do not conflate PDF/A-2u with print production |
| Telugu output | font-assurance machine gate plus native-reader review for actual representative content |

Operational requirements:
- Identify a human release owner and support/contact path.
- Publish exact artifact hashes, version, source commit, build run, verification manifest, dependency and license notices.
- Define rollback/recovery for installers, persisted Studio state, and released packages.
- Monitor user-reported defects and distribution failures; keep runbooks limited to actual operational needs.
- No public release or production deployment without explicit release approval.

**Exit gate:** Every shipping channel meets its own acceptance criteria and has an owner-approved release record. A success on one channel does not imply another is ready.

## 4. Cross-phase working rules

1. Use the active `AGENTS.md` and `.agents/skills/repo-governance/SKILL.md` as the repository operating authority.
2. Preserve accepted ADRs/contracts and deterministic baselines; modify only when a scoped change requires it.
3. One user outcome and acceptance set per implementation PR; split unrelated work.
4. Keep `main` protected; use isolated branches and PRs; never force-push or rewrite reviewed history.
5. Reuse existing modules/contracts before building new abstractions.
6. Ground library/API/platform claims in current official docs and the exact versions used.
7. Add regression tests for both the successful behavior and the important failure/security boundary.
8. Report observed evidence separately from author claims and recommendations.
9. AI-generated code, tests, and review comments remain unverified until independently checked.
10. Human owner retains authority over merges, policy/permission changes, exceptions, irreversible data actions and releases.

## 5. Immediate execution order

| Order | Task | Depends on | Disposition |
|---:|---|---|---|
| 1 | Publish this Phase 0 plan on an isolated branch and PR | GitHub contents/branch/PR write access | Blocked by integration HTTP 403 |
| 2 | Obtain formal independent approval for PR #73; recheck exact checks/head | PR #73 unchanged and branch rules | Ready for owner/reviewer action; do not merge yet |
| 3 | Build PR #74 reconciliation + remediation plan against current `main` | Checkout/write access and branch merge strategy | Blocked by no local clone/network and GitHub write access |
| 4 | Implement + verify PR #74 critical fixes | Updated branch; test/runtime capability | Not started |
| 5 | Phase 2 skills gap analysis and selective adoption proposal | Phase 1 stabilized | Not started |
| 6 | Phase 3 admin-level governance audit | Repository admin readout | Not started |
| 7 | Phase 4 CI expansion | Phases 1–3 | Not started |
| 8 | Phase 5 channel-specific shipment verification | Product/distribution scope and human release owner | Not started |

## 6. Access and execution blocker

During this execution attempt:
- `mcp__GitHub__create_issue` returned HTTP 403: `Resource not accessible by integration`.
- `mcp__GitHub__create_branch` returned HTTP 403: `Resource not accessible by integration`.
- Branch-protection inspection also returned HTTP 403.
- Container `git clone` failed because the runtime could not resolve `github.com`.

Therefore no GitHub Issue, branch, commit, PR, comment, merge, or settings change was created. `main` remains untouched. The next required enabling action is to reconnect/authorize the GitHub integration for repository content write, branch creation, pull-request creation, and issue write (or provide an approved writable coding-agent workspace). Administrative ruleset inspection still requires repository admin access.

## 7. Evidence references

- Repository: https://github.com/kvrstudies-droid/UAPE
- Baseline commit: https://github.com/kvrstudies-droid/UAPE/commit/26ca5c3daeeb694e6e173ec46280e012893bc1d2
- PR #73: https://github.com/kvrstudies-droid/UAPE/pull/73
- PR #73 six-stage run: https://github.com/kvrstudies-droid/UAPE/actions/runs/52005804668
- PR #73 Windows run: https://github.com/kvrstudies-droid/UAPE/actions/runs/52005804673
- PR #74: https://github.com/kvrstudies-droid/UAPE/pull/74
- PR #74 six-stage run: https://github.com/kvrstudies-droid/UAPE/actions/runs/52002350547
- Main six-stage run: https://github.com/kvrstudies-droid/UAPE/actions/runs/52005793236
- Main Windows installer run: https://github.com/kvrstudies-droid/UAPE/actions/runs/52005793342
- ADR-0014: https://github.com/kvrstudies-droid/UAPE/blob/main/docs/adr-0014-owner-decision-wave-2026-12-26.md
- Active governance: https://github.com/kvrstudies-droid/UAPE/blob/main/.agents/skills/repo-governance/SKILL.md

---

Skipped / not checked: clean local checkout and test execution; GitHub write operations; branch protection/ruleset details; real Windows installation; Tauri runtime; physical print and native Telugu review · Residual risk: PR #73 remains unmerged pending formal approval; PR #74 remains non-mergeable and has unresolved critical/important review findings; roadmap implementation is not yet published to GitHub.
