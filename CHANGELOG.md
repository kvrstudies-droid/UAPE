# Changelog

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Desktop & Studio shipment-readiness track (PR #89–#95):
  - Wave 1–4 desktop shell & sidecar hardening (F1–F10): aligned `GET /state` DTOs, routed resets through `reset_section()`, removed fake sidecar stub in favor of `scripts/build_desktop_sidecar.py`, confined `/export/pdf` with 4xx error mapping, fixed readiness races (`SidecarReadyState` + pre-bound listening socket + `lifespan`), made shutdown idempotent with least-privilege Tauri capabilities, removed `localStorage` token persistence, serialized sidecar state with `RLock` + `validate_field` parity, fixed Track A atomicity/asset staging, and hardened `PreviewPane.tsx` PDF.js lifecycle + feature error boundaries.
  - `.github/workflows/desktop-ci.yml`: `desktop-frontend`, `desktop-rust`, `sidecar-integration`, and `desktop-windows-sidecar` (`scripts/smoke_desktop_sidecar.py` on `windows-latest`).
  - Phase 2–5 governance & shipment artifacts: adopted first-party MIT skills (`doc-grounding`, `ops-and-release`, `contracts-and-state`) with `.agents/skills/PROVENANCE.md`, `scripts/validate_skills.py` + `tests/test_skills_governance.py` (wired into `ci.yml`), Phase 3 governance audit (`docs/verification/phase3-governance-audit-2026-12-28.md`), and Phase 5 per-channel shipment readiness matrix (`docs/verification/phase5-shipment-readiness-2026-12-28.md`).
- Automatic colour engine CE-1.0.0 (ADR-0015): single stdlib-only engine
  (`src/uape_layout/color_engine.py`) — sRGB interchange, OKLCH generation with
  gamut mapping, exact CIEDE2000 + WCAG 2.2 audit, Machado CVD simulation,
  generated categorical/sequential/diverging palettes (`uape_*` presets),
  automatic document themes via opt-in `master.typ` tokens. Legacy STEM presets
  frozen byte-for-byte; `vision_critic`/`layout_composition` formulas delegate
  (exact parity). Default render byte-identical (SHA-256 probe); evidence bundle
  in `docs/verification/color-engine-2026-12-26/`, controls in
  `tests/test_color_engine.py`.
- v3 universal 0-to-shipment methodology staged in `.agents-proposed/`:
  - Approved design spec & implementation plan (`docs/specs/`, `docs/plans/`).
  - 6 sequential gates, 11 canonical tool-isolated roles (22 regenerated dual-harness adapters), and 16 engineering lenses.
  - 6 new vendor-neutral skills (`skill-bootstrap`, `execution-physics`, `architecture-economics`, `contracts-and-state`, `evals-and-improvement`, `ops-and-release`) — 17 total.
  - 5 opt-in Tier 2–3 templates under `docs/templates/`.
  - Risk-Tier Gate Matrix, Autonomy Slider, Owner `RISK_ACCEPTED` override policy + hard safety floor, and verified external standards (`OpenAPI v3.2.1`, `JSON Schema 2020-12`, `WCAG 2.2`, `OTel 1.46.0` + pinned GenAI *Development*, `CSA MAESTRO`, `OWASP 2026`, `SLSA v1.2`).
  - Zero-dependency `scripts/test_validators.py` negative-control suite + role permission-isolation & vendor-neutrality checks in `scripts/validate_skills.py`.

### Changed
- Split `product-architect` into `product-domain-framer` (`G1`) and `principal-architect` (`G2`); renamed `builder` → `core-builder` and `qa-verifier` → `qa-evaluator`; added `stack-skeptic`, `contract-data-engineer`, and `sre-release-captain`.
- Aligned `AGENTS.md`, `AGENTS-MICRO.md`, `GOVERNANCE.md`, `ADOPTION-LEVELS.md`, `SANDBOX-PLAYBOOK.md`, `PROVIDER-APPENDIX.md`, `HANDOFF.md`, `GLOSSARY.md`, `SCOPE.md`, `AGENTS.uape-delta.md`, `PROVENANCE.md`, and GitHub PR/Issue templates.

### Fixed
- Removed 2 vendor literals from core methodology files (`AGENTS.md:3`, `ship-pipeline/SKILL.md:14`).

### Security
- Enforced `replace_file_content` / mutating-tool ban on read-only roles and exec-tool ban on governance/design roles across both canonical and generated agent files.
