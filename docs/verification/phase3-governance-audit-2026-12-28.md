# Phase 3: GitHub Governance Audit & Workflow Hardening (2026-12-28)

**Authority:** `AGENTS.md`, `docs/superpowers/plans/2026-12-27-uape-implementation-roadmap.md` (§3 Phase 3), `.agents/skills/ops-and-release/SKILL.md`.

## 1. Repository & Branch Governance Readout (`kvrstudies-droid/UAPE`)

| Surface | Observed State (`gh api`, 2026-12-28) | Notes / Disposition |
|---|---|---|
| Repository visibility & default branch | `public`, `default_branch: main` | Token has `pull=true, push=true, triage=true, maintain=false, admin=false` |
| `branches/main/protection` | HTTP `403` (`Resource not accessible by integration`) | Legacy branch-protection endpoint requires admin; owner/admin readout needed for full legacy view |
| `repos/kvrstudies-droid/UAPE/rulesets` | Active ruleset `id: 30571546`, `name: "01"`, `target: "branch"`, `enforcement: "active"` | Updated `2026-12-26T19:59:13Z`; governs `main` |
| `security_and_analysis` | `null` (non-admin token) | Owner/admin readout required to confirm secret scanning / push protection / Dependabot alerts |

## 2. Workflow Security & Least-Privilege Audit

| Workflow | Top-level `permissions` | Third-party Action Pinning | Untrusted `github.event.*` in `run:` | Pipe-to-shell | Action Taken |
|---|---|---|---|---|---|
| `.github/workflows/ci.yml` | `contents: read`, `statuses: write`, `checks: write` | All 40-char SHA-pinned (`checkout`, `setup-python`, `setup-java`, `upload-artifact`) | None (`0`) | None (`0`) | Wired `python scripts/validate_skills.py` + `tests/test_skills_governance.py` |
| `.github/workflows/windows-installer.yml` | `contents: read` | All 40-char SHA-pinned (`checkout`, `setup-python`, `upload-artifact`) | None (`0`) | None (`0`) | Verified clean |
| `.github/workflows/desktop-ci.yml` | Was missing → **fixed to `contents: read`** | Was `@v4`/`@v5`/`@stable` → **pinned to 40-char SHAs** | None (`0`) | None (`0`) | Hardened in this PR |

## 3. Automated Enforcement

- `scripts/validate_skills.py` now also validates `.github/workflows/*.yml` for top-level `permissions:`, 40-char SHA-pinned `uses:`, absence of `github.event.*` in `run:`, and absence of pipe-to-shell patterns.
- `tests/test_skills_governance.py` includes fail-closed negative controls for missing workflow `permissions:` and unpinned `uses:`.
