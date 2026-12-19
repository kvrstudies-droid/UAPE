# ADR-0011: Dependency Integrity Lock (Change A)

- **Status: DRAFT — PROPOSED. Not accepted. Not implementable until an explicit
  approver record exists** (ADR-0010 remains PROPOSED; merge ≠ acceptance).
- Scope of this ADR: **Change A only** — dependency integrity. It does not cover Java
  controls (ADR-0012) and does not modify ADR-0010.
- Numbering note: drafts start at 0011 because ADR-0002…0008 and 0010 exist (no 0009).

## 1. Problem

The archived environment (`evidence/adr-0010/logs/env-manifest.txt`, 58 pins, sha256
`095e5575…adc6d79`) records exact name==version only — no hashes, no provenance, no
protection against silent substitution at install time, and no distinction between
reproducible inputs and mutable ones. CI installs unpinned transitive resolution
(`pyproject.toml` build-system `setuptools>=69.0` vs archived `setuptools==66.1.1`).
Gate 0 (2026-12-18) restored and verified the baseline (suite 317 passed + 1 skipped,
manifest byte-identical) but the restoration itself relied on caches (pip wheel slot,
typst package cache) whose cold-miss behaviour fails closed only by accident.

## 2. Exact scope (files)

Production files Change A may touch (each listed; anything else = out of scope):

| File | Change |
|---|---|
| `requirements.lock` (new) | constrained hash-checked lock of the third-party **runtime/test groups used by CI** (project `.[dev]` extras + transitive), scoped to **Linux x86_64 + CPython 3.11 — not a universal lock**; generated from the restored archive manifest; **excludes** the local project `uape-layout-engine`, the build/developer tooling group, and the probe-only group — `seenread`/`unshape`,
AGPL-licensed probe leftovers that must never enter the production lock (see
`evidence/r-0012/manifest-classification.md`) |
| `.github/workflows/ci.yml` | install order only (see §3); no job removal, no skip introduction |
| `README.md` | installation claims updated to the locked path (dev-convenience path documented as secondary) |
| `tests/test_wheel_install.py` | update to exercise the locked path (local wheel `--no-deps`) such that it **cannot resolve unlocked dependencies through build isolation or a clean test venv** |
| `tests/test_dependency_lock.py` (new) | lock-integrity tests (§3 controls) |
| `docs/dependency-management.md` (new) or existing dependency docs section | locked path vs dev-convenience path |
| `evidence/adr-0011/` (new) | lock generation logs, wheel artifact hashes, control results |

Explicitly **not** touched: `pyproject.toml` dependency pins (typst stays `==0.15.2`),
Typst pin, goldens, showcase paths, existing tests other than the listed update, ADR-0010,
src production code.

## 3. Controls (all required; each is a test or a recorded CI step)

1. **Constraint derivation**: candidate lock produced to a **temp path** first, generated
   **from the verified archived version manifest as constraints — ranges are not resolved
   afresh against newest releases**; compared against the restored archive manifest
   (complete resolved package-name/version set); any unexplained addition, removal, or
   change = **stop** (no lock commit).
2. **Typst pin invariant**: `typst==0.15.2` byte-identical in the lock.
3. **Lock tooling**: `pip-tools` pinned (exact version recorded at implementation time
   from PyPI, BSD-3) used **only** as the lock tool; its own version pinned in tooling,
   never as a runtime dependency.
4. **Atomic replacement**: lock enters the repo only as a complete file swap (temp →
   tracked) in one commit; no partial/half locks.
5. **CI order (exact)**: scoped hash lock install (`--require-hashes`, scoped to the
   lock file) → build/install the local project wheel with `--no-deps` → `pip check` →
   `pytest`. Any step failing = job fails.
6. **Build/bootstrap pinning**: build-system requirements pinned; **unpinned
   build-isolation and unpinned editable installs are blocked** in CI (documented,
   tested).
7. **Integrity controls (six, each with an expected outcome recorded)**:
   - GOOD path: unmodified lock installs and suite passes;
   - **resolved-version comparison passes**: after installation, the complete resolved
     name==version set equals the archived manifest's in-scope subset exactly (scope per
     §2 — third-party runtime/test only); any unexplained addition, removal, or change =
     stop;
   - **real hash-tamper**: alter one locked artifact/hash so it fails **specifically on
     hash mismatch** (not on a generic download error) → install must fail;
   - **cold offline install**: empty caches, no index → must **fail clearly** (fail
     closed; no silent fetch);
   - **complete warm platform wheelhouse + index disabled**: every wheel artifact and its
     SHA-256 recorded; the wheelhouse covers the full locked set for the target platform
     and installs with the index disabled; the **local project wheel is verified as a
     separate build-artifact path** (its hash recorded at build time, not derived from
     the lock);
   - **failed lock generation leaves the prior approved lock unchanged** (generation to a
     temp path; only a fully successful, delta-explained candidate replaces the tracked
     lock atomically).
8. **Typst package inventory and lock** (production imports, item 19): inventory and lock
   the Typst packages **actually imported by production** — `@preview/mitex:0.2.8`,
   `@preview/meander:0.4.6`, `@preview/wrap-it:0.1.1`, plus transitive
   `@preview/hy-dro-gen:0.1.1` — recording exact source/registry identity, content
   hashes, and licences for each. **Demonstrate the production compile path uses a local
   snapshot offline, or fails visibly when the snapshot is missing**; a warm cache is not
   proof (the control must run with a cold cache).
9. **Residual inputs recorded, outside the Python lock**: OS packages (apt layer),
   GitHub Actions action tags, the Java distribution, and native wheels (e.g. the
   pycairo local build — `evidence/r-0012/pycairo-artifact.md`) are recorded in evidence
   as residual/mutable inputs, not hash-locked by this change (ADR-0012 covers Java
   details). **Scope guard:** Change A adds no unrelated engines, dependencies, or SBOM
   tools.
10. **Rollback A**: reverting Change A = reverting only Change A's own commits/files
    (listed in §2); no other change depends on A.

## 4. Residual risks (named, not eliminated)

- Hashes prove artifact integrity, not reproducibility of rebuilds (forbidden
  equivalence, ADR-0010 amendments) — local wheels remain a separate build-artifact
  verification path; pycairo wheel builds are known non-bit-reproducible (`0a45bf92…`
  vs `da645b24…` vs this session's builds).
- The lock covers Python/PyPI and Typst package inputs; OS-level packages (apt) remain
  outside any lock — apt is unreachable in both current sandboxes.
- `pip-tools` output is environment-specific; the lock must be regenerated per
  Python/platform (lock target = **Linux x86_64 + CPython 3.11, not universal**).
- Editable development installs remain possible locally (documented convenience path);
  the lock governs CI and reproducible installs.

## 5. Non-claims

Change A does not claim: bit-reproducible wheels; completeness of the Typst licence
inventory beyond recorded packages; protection against a malicious lock author (integrity
is against transit/substitution, not authorship); any ADR-0010 item adoption; offline
build of the full OS layer.

## 6. Rollback

`git revert` of Change A's commits restores: previous CI install lines, removal of lock
files/tests/docs added by A. Rollback must leave the suite at the pre-A count (317+1)
with no residual reference to the lock (grep control recorded at implementation time).
