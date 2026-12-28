# Phase 5: Channel-Specific Shipment Readiness & Release Matrix (2026-12-28)

**Authority:** `AGENTS.md`, `docs/superpowers/plans/2026-12-27-uape-implementation-roadmap.md` (§3 Phase 5), `.agents/skills/ops-and-release/SKILL.md`.

## 1. Per-Channel Verification Matrix

| Channel | Required Proof | Verification Mechanism | Status |
|---|---|---|---|
| Python package (`wheel` / `sdist`) | Clean isolated install outside checkout; licensing/notices/WHEELHOUSE manifest; core fixture renders | `scripts/build_release_manifest.py` + `Verify all six stages` | **CI-automated** |
| CLI (`uape-render`) | Stdin/stdout byte hygiene; no partial PDF on failure; deterministic output | `tests/test_cli_stream.py` + `windows-installer.yml` frozen `uape-render.exe` smoke | **CI-automated** |
| NiceGUI Studio | 10-tab smoke; atomic preset/cleanup invariants; staged assets | `Studio smoke (Operator Studio, 10-tab render)` + `tests/test_studio_track_a_hardening.py` | **CI-automated** |
| Windows PyInstaller / Inno Setup | Installer build + frozen CLI smoke | `.github/workflows/windows-installer.yml` (`UAPE-Studio-MVP01-Setup.exe`) | **CI-automated** (real Windows host install/uninstall requires human release check) |
| Tauri v2 Desktop + Sidecar | Typecheck/build, `localStorage` negative control, least-privilege capabilities, `cargo check`, Windows frozen sidecar launch/auth/reset/shutdown smoke | `.github/workflows/desktop-ci.yml` (`desktop-frontend`, `desktop-rust`, `sidecar-integration`, `desktop-windows-sidecar`) | **CI-automated** |
| Digital PDF (PDF/A-2u) | Embedded vendored fonts (FA-1.0.0), ToUnicode, veraPDF 1.30.3 validation, dual-channel audit | `Verify all six stages` (veraPDF + `test_font_assurance.py` + `test_design_engine_phase5.py`) | **CI-automated** |
| Print PDF | Separately defined print-target acceptance & physical proof (never conflated with PDF/A-2u) | Ghostscript PDF/X preflight demo (`ci.yml`); physical proof owner-gated | **Owner-gated** (when print customer triggers) |
| Telugu output | FA-1.0.0 `TELUGU_CORE` + Tiro Telugu / Noto Telugu + native-reader review | Machine gate in `ci.yml`; native-reader review by owner | **Owner-gated** (human review) |

## 2. Pre-Release Owner Checklist & Rollback

1. **Human release owner:** Named by repository owner before tagging a public release.
2. **Release manifest:** Run `PYTHONPATH=src python scripts/build_release_manifest.py --outdir dist-release` against the release commit and attach `dist-manifest.json` + SHA-256 checksums + third-party notices.
3. **Changelog:** Update `CHANGELOG.md` (Keep a Changelog + SemVer) for the release tag.
4. **Rollback:**
   - Python package / CLI: yank broken wheel or revert release tag; no DB/schema migrations exist.
   - Windows Installer / Tauri Desktop: re-publish prior signed installer; persisted `studio-state.json` includes `schema_version: "2.0.0"` and atomic backup/rollback.
