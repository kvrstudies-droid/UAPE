# Changelog

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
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
