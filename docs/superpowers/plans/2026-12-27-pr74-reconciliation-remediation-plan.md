# PR #74 reconciliation and remediation plan — 2026-12-27

**Plan status:** Ready for owner-approved execution; implementation requires a writable local workspace with Python, Node.js, and Rust toolchains.
**Parent roadmap:** `docs/superpowers/plans/2026-12-27-uape-implementation-roadmap.md` — Phase 1, order item 2.
**Operating authority:** `AGENTS.md` and `.agents/skills/repo-governance/SKILL.md` v4.0 remain the governing documents; this plan does not replace them.
**Subject:** PR #74 — `feature/studio-mvp01-hardening-track-a` @ `0f3c0cc5a64be349989b37c13d5c2d4b3946a1b0` → `main`.
**Baseline:** `main` @ `26ca5c3daeeb694e6e173ec46280e012893bc1d2` (verified 2026-12-27).

> Guardrails: no history rewrite or force-push of the reviewed branch; no direct commits to `main`; merge requires formal independent review confirming closure (or explicit owner disposition) of all findings; critical findings cannot be waived for shipment.

## 1. Verified current state (2026-12-27)

- PR #74 is open, not draft; `mergeable_state: dirty` — diverged from `main` (ahead 4, behind 1; merge base `21ecaa12ba396771c803d432d59bef81c5ee0ff4`).
- Head checks: Six-Stage Verification Gate runs `52002350547` and `52002346498` — success (backend/domain layers only). No Windows installer or desktop-specific workflow ran on the head.
- Review of record: “Do not merge as-is” — 3 Critical + 7 Important findings (review `6516881865` on head commit `0f3c0cc5`).
- Branch tree verified at `refs/pull/74/head`: `apps/desktop/` (React/Vite frontend), `apps/desktop/src-tauri/` (Rust shell, `binaries/uape-sidecar-x86_64-unknown-linux-gnu` placeholder present, `capabilities/default.json`), `apps/desktop/src/features/{PageSetup,ImportAndFix,LinksNavigation,SeoMetadata,ExportQa,HeaderFooter}.tsx`, `apps/desktop/src/components/{PreviewPane,CodeMirrorEditor,Sidebar}.tsx`, `apps/desktop/src/lib/api.ts`, `apps/desktop/src-tauri/src/main.rs`, and Track A code in root `studio_app.py`.

## 2. Step 1 — Reconcile the branch with current `main`

1. Merge `main` (`26ca5c3d`) into `feature/studio-mvp01-hardening-track-a` as a normal merge commit. Do not rebase; reviewed history stays intact.
2. Expect conflicts in `studio_app.py` (main's `26ca5c3d` wave modified it with +251/−27 for the stream/mobile/Windows MVP 01 work; Track A also modifies it). Resolve semantically: Track A hardening (A1–A5) re-applies on top of the MVP 01 stream code; prefer behavior-preserving integration and re-run the Studio smoke job.
3. Contracts (`CWC/FA/LCC/VCC`) are modified by neither side; treat any contract-file conflict as a stop-and-escalate condition.
4. After reconciliation: run the full six-stage CI locally where available and let remote CI confirm on the merged head. Do not proceed to the remediation waves until CI is green on the reconciled head.

## 3. Step 2 — Track split decision

- **Default:** keep PR #74 as the single vehicle and sequence remediation as small, per-finding commits (existing review and CI history remain attached).
- **Optional (owner decision):** split Track A (NiceGUI hardening: `studio_app.py`, `tests/test_studio_track_a_hardening.py`) and Track B (desktop shell: `apps/desktop/**`, `src/uape_layout/sidecar_server.py`, `tests/test_sidecar_server.py`) into two PRs cut from the reconciled head. Do this only if review throughput demands it; each split PR must carry its own CI evidence.

## 4. Remediation waves

One finding per commit where practical; regression tests added in the same commit; six-stage CI green before requesting re-review.

### Wave 1 — Critical (absolute merge blockers)

**F1 — `GET /state` DTO schema mismatch.** `sidecar_server.py` serializes with `by_alias=True` (keys `import`, `doc_meta`) while `apps/desktop/src/lib/api.ts`, `App.tsx`, `ImportAndFix.tsx`, and `SeoMetadata.tsx` expect `import_`/`doc_title`.
- Define one canonical response DTO (or align the frontend types to the actual API shape) and make every consumer match.
- Add contract/integration tests asserting the complete `GET /state` response shape against the frontend types.
- Verify initial desktop load against the real API response (no `TypeError`; state renders).

**F2 — Reset-invariant bypass.** `apps/desktop/src/features/PageSetup.tsx` sends `{ "_reset": true }` through generic `POST /control` → `set_control()`, bypassing `reset_section()` (INV-021).
- Intercept section reset in `sidecar_server.py` (mirror `studio_app.py` behavior): route through the canonical reset API with an audited reset control ID/reason.
- Positive + negative tests: defaults restored, persistence, audit-event parity with NiceGUI, malformed reset requests rejected with a stable client error.

**F3 — Non-executable `externalBin` placeholder.** `apps/desktop/src-tauri/binaries/uape-sidecar-x86_64-unknown-linux-gnu` is a comment stub, not an ELF binary.
- Remove the fake executable from the tracked build path.
- Build a real target-triple PyInstaller sidecar in the packaging workflow (preferred), or implement a documented development fallback that never packages a false binary (`binaries/README.md` updated accordingly).
- Prove actual sidecar launch on the target OS in CI or a recorded manual run; CI must fail if the artifact is missing or not executable.

### Wave 2 — Important (sidecar and Tauri shell)

**F4 — Export directory mismatch.** `ExportRequest.directory` defaults independently of the sidecar's configured `export_dir` (HTTP 500 on custom roots).
- Model an omitted directory as `None`, resolve against the configured `export_dir`, validate target confinement, and map invalid input/compile failures to stable 4xx responses; add tests for custom roots.

**F5 — Readiness races.** Two races: (a) `sidecar-ready` emitted before React registers its listener; (b) server announces `ready` before Uvicorn is listening.
- Persist readiness in Rust-managed state and expose a synchronous getter command for late listeners (`apps/desktop/src-tauri/src/main.rs`).
- Publish readiness only after the bound socket is serving (pass the pre-bound socket to Uvicorn, or emit inside FastAPI lifespan startup) in `src/uape_layout/sidecar_server.py`.
- Tests: early-event and port-bind race conditions.

**F6 — Lifecycle and webview capabilities.** Double `shutdown` writes; `CommandChild` never taken/dropped; `apps/desktop/src-tauri/capabilities/default.json` grants webview shell spawn/stdin/kill although Rust owns the sidecar.
- Make shutdown idempotent (take/drop the child handle exactly once).
- Remove unneeded webview shell capabilities.
- Tests: close/exit paths and unexpected sidecar termination.

**F7 — Bearer token in `localStorage`.** `apps/desktop/src/lib/api.ts` persists `{ baseUrl, token }` to browser storage.
- Keep the token in memory only, delivered via Tauri IPC/state; cleared on process restart.
- Test that browser storage and build artifacts contain no token.

**F8 — Sidecar thread-safety and validation parity.**
- Serialize adapter mutations (lock or single-writer); invoke existing field validation before mutation; mark derived preview stale on geometry-affecting changes.
- Tests: concurrent writes, invalid-field rejection.

### Wave 3 — Important (NiceGUI Track A)

**F9 — Track A atomicity and staging defects** (root `studio_app.py`).
- `apply_media_preset`: `page.media` must not mutate before a successful batch commit (draft/commit ordering).
- `delete_source`: run `_cleanup_staged_source` only after a successful state commit; compare resolved paths, not raw strings.
- Asset staging: pass the controlled import root (`root=IMPORT_DIR`) and staged assets into Typst compilation so relative asset paths resolve.
- Tests: rollback retention, shared-reference cleanup timing, compilation with staged assets.

### Wave 4 — Important (desktop UI)

**F10 — Runtime error handling and PDF.js lifecycle.**
- Consistent async error boundaries + user-visible errors in `PageSetup.tsx`, `ExportQa.tsx`, `HeaderFooter.tsx`, `ImportAndFix.tsx`, `LinksNavigation.tsx`, `SeoMetadata.tsx`.
- `ImportAndFix.tsx` folder picker must actually stage files (with validation), not append a comment.
- Unique element IDs in `LinksNavigation.tsx` (duplicate `mhref`/`mlabel`/`mstage`).
- PDF.js in `apps/desktop/src/components/PreviewPane.tsx`: cancel in-flight render tasks on page/zoom change; `doc.destroy()` on cleanup; clear the canvas on error/empty; show `READY` only after a successful page render.
- Component/service tests plus one end-to-end smoke journey (open → import → edit → preview → export).

## 5. CI additions required before merge (Phase 4 preview)

Separate jobs with unique check names, triggered by paths under `apps/desktop/**` and `src/uape_layout/sidecar_server.py`:

1. `desktop-frontend` — `npm ci`, `npm run typecheck`, `npm run build`.
2. `desktop-rust` — `cargo check` on supported CI platform(s); validate least-privilege capabilities and target-triple sidecar artifact presence/executability at packaging time.
3. `sidecar-integration` — start/readiness/auth/state/reset/import/render/export/shutdown integration tests; unauthorized requests rejected; no bearer token persisted anywhere.
4. Windows packaged smoke (extend `windows-installer.yml` or a new workflow) — build, install, first launch on a real Windows runner.
5. Retain all existing six-stage evidence (veraPDF, font assurance, layout composition, visual critic, sandbox, wheel install, Studio smoke).

Every new gate needs a negative control (it must fail for the defect it claims to catch) and recorded skip reasons where not applicable.

## 6. Required verification layers (from the roadmap)

- Python: focused sidecar, Studio, import, asset-staging, and state-invariant tests; full six-stage CI.
- Frontend: `npm ci`, `npm run typecheck`, `npm run build`.
- Rust/Tauri: `cargo check`; capabilities and sidecar artifact validation.
- Integration: full sidecar lifecycle; unauthorized requests rejected; no token persistence; UI reaches READY only after a real PDF render.
- Platform: packaged app launch/install smoke on Windows at minimum; Linux only if maintained as a supported distribution.
- Review: an independent reviewer re-checks all 10 findings against the final head.

## 7. Review and merge gates

1. All Wave 1–4 commits pushed; CI green including the new desktop jobs.
2. Independent review confirms each of the 10 findings is fixed (or explicitly owner-dispositioned with bounded residual risk; critical findings cannot be waived).
3. The PR reports passed/failed/skipped/unavailable honestly; evidence links included.
4. Merge only when all branch rules are satisfied. The executing agent does not merge.

## 8. Risks and rollback

- Reconciliation conflicts in `studio_app.py`: mitigated by semantic resolution + Studio smoke; stop-and-escalate on contract-file conflicts.
- Long branch age: keep waves small; re-integrate `main` if it moves.
- Rollback: single revert of the eventual merge commit; no schema migrations are involved in this PR; Studio persisted-state invariants are covered by tests.

## 9. Execution order

| # | Step | Depends on | Gate |
|---:|---|---|---|
| 1 | Reconcile branch with `main` (merge commit) | writable workspace | six-stage CI green on merged head |
| 2 | Track split decision | owner | documented choice |
| 3 | Wave 1 (F1–F3) | step 1 | CI green; regression tests added |
| 4 | Wave 2 (F4–F8) | step 3 | CI green; regression tests added |
| 5 | Wave 3 (F9) | step 1 (independent of 3–4) | CI green; regression tests added |
| 6 | Wave 4 (F10) | step 3 (F1 defines the DTO shape) | CI green; regression tests added |
| 7 | CI additions (§5) | steps 3–6 | jobs present with negative controls |
| 8 | Integration + platform verification | step 7 | all layers evidenced |
| 9 | Independent re-review of all findings | step 8 | written closure per finding |
| 10 | Merge gate | step 9 + owner | branch rules satisfied |

## 10. Out of scope

- Changing CWC/FA/LCC/VCC/CE contracts without separate scoped review.
- Production deployment, releases, permission/secret/ruleset changes, branch deletion.
- Wholesale adoption of `.agents-proposed/` content (ADR-0014 remains controlling).

---

Evidence labels: state facts above are Observed (API/tree reads at `refs/pull/74/head` and `main`) or Verified (check-run conclusions). Closure criteria are carried verbatim from the roadmap's PR #74 disposition; file paths are Observed on the PR head tree.
