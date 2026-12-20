# Admission Report — shapely

- Generated: 2026-12-19 by `scripts/admission_harness.py`
- Overall: **PASS** (all release-critical sections must PASS for stable-plugin)

## 1. License integrity — PASS
- licensing: **PASS** — license='BSD-3-Clause'; attribution shipped=True

## 2. Sandbox policy — PASS
- security: **PASS** — ast_guard rejects escapes; worker env scrubbed

## 3. Determinism — PASS
- determinism: **PASS** — 10 runs, unique payloads=1

## 4. Offline — PASS
- offline: **PASS** — pinned wheel (sha256 in licensing/WHEELHOUSE.sha256) from local mirror; no network at render time

## 5. Platform matrix — PASS
- platform-matrix: **PASS** — host=linux-x86_64; supported=['linux-x86_64']; others fail with 'unsupported platform' FigureRenderError

## 6. Semantic fallback — PASS
- semantic-fallback: **PASS** — degrade blocks=['list', 'table']
- failure-semantics: **PASS** — bounded FigureSpecError

## 7. Resource exhaustion — PASS
- resource-exhaustion: **PASS** — disk cap -> FigureRenderError (fail-closed); scratch cleaned up

## 8. Font/layout — PASS
- fonts: **PASS** — probe 'బిందువు' shaped; cmap+measure preflight passed
- domain: **PASS** — 21512 bytes, width 360.0pt
- asset-quality: **PASS** — audit_svg pass; manifest hashed

## Sandbox T1–T7 evidence

See `tests/test_sandbox_policy.py` (layer A–D). In this workspace: layer A/B/C
all enforced; layer D (bwrap-positive assertions) is CI-gated and skipped where
bwrap is absent. Strict mode fails closed without bwrap (no execution = no attack
surface). Seccomp denylist filter is wired on the bwrap path (`--seccomp`),
verified here by structural interpretation only — UNVERIFIED against a live
bwrap until the CI run (recorded blocker).

