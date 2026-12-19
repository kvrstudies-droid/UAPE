# Arena Computational Backends — Final Report (Shapely + OR-Tools)

- **Date:** 2026-12-19
- **Branch:** `arena/b2f3179e-uape` (base `1bb5316`, PR targeting `main`)
- **Role:** Principal Field Deployment Engineer / Open Source Licensing Auditor / Dependency Governance Lead / Sandbox Security Reviewer / Release Architect
- **Mission:** integrate Shapely and OR-Tools as **arena computational backends feeding the shared semantic IR — not as renderers** — with licensing evidence as a first-class, blocking deliverable
- **Evidence rule applied:** every license claim below carries claim | source | verified (full ledgers in `licensing/AUDIT-*.md`); nothing asserted from memory or from the mission prompt

---

## 1. Licensing verdicts

| Candidate | Verdict | Exact condition |
|---|---|---|
| **shapely 2.2.0** | **ELIGIBLE-WITH-CONDITIONS** | (a) subprocess-only — never import into the document-compiler process (enforced: codegen is pure string building; only the sandbox worker imports it); (b) GEOS LGPL-2.1 — `LICENSE_GEOS` must ship (done: `licensing/notices/shapely-LICENSE_GEOS`, in wheel); (c) GEOS `.so` remain separate replaceable files (`shapely.libs/libgeos-*.so.*`) satisfying the LGPL relink/replace mechanism; (d) determinism compared via **normalized WKT**, not bytes. **Reversal trigger:** a legal ruling that sandboxed-worker dlopen of bundled LGPL libs counts as in-process linking → BLOCK. |
| **ortools 9.15.6755** | **ELIGIBLE-WITH-CONDITIONS** | (a) subprocess-only (as above); (b) COIN-OR EPL components (Cbc/Clp/Cgl/CoinUtils/Osi) — **EPL version UNVERIFIED (1.0 vs 2.0)**; the wheel ships NO third-party notices, so UAPE ships verbatim upstream texts (`licensing/notices/coin-or-Cbc-LICENSE.txt` etc.); (c) **GLPK verified ABSENT** at three levels (no library file; zero `glpk_/glp_` dynsym entries; compiled-out "GLPK is not available" string) — must stay absent forever (`gpl_check` in registry); (d) solver determinism requires pinned seed/time/workers. **UNVERIFIED flags (EPL version, SCIP Apache-2.0 claim) block stable-plugin, warn on arena** (mission Section 0 rule). |
| **rdkit 2026.9.3** | **ELIGIBLE-WITH-CONDITIONS** | Qt/GUI (GPL) **verified absent and unimported** (no Qt libs; `DT_NEEDED` of `libRDKitMolDraw2D` free of Qt/cairo; the PyQt import in `Chem/Draw/__init__.py:28-48` is guarded and unreachable). **Correction recorded:** the mission's "Cairo drawing backend" claim is **contradicted for this pin** — cairo is neither bundled nor linked (the string "cairo" exists only as an optional-feature name); `Draw.MolToSVG`/`MolToImage` use SVG-direct/PIL. Notice gap fixed: the wheel's `LICENSE.md` is the *packager's MIT text*; we ship the upstream BSD-3 (`licensing/notices/rdkit-LICENSE.txt`) + Boost BSL-1.0 (`boost-LICENSE_1_0.txt`). |
| **schemdraw 0.23** | **ELIGIBLE** | MIT, pure Python, no native code, no copyleft. No conditions. |
| **Typst packages (12 vendored)** | **ELIGIBLE** | All permissive: MIT ×8, `MIT OR Apache-2.0` (elembic), Apache-2.0 (mitex), Unlicense (wrap-it) — exact `license =` strings quoted per `typst.toml` in `licensing/AUDIT-typst-packages.md`. CeTZ (LGPL-3.0-or-later) stays build-time-only under RES-1 with attribution + reversal trigger. |
| GPL components | **BLOCKED** (none admitted) | energy-dia/xenopict/lcapy/molpic/paperplot/typshade remain blocked; GLPK absent (verified). |

## 2. Registry table

`renderer-registry.json` (48 entries; additive schema fields `transitive_license`, `copyleft_components`, `lgpl_resolution`, `gpl_check`, `gui_license_exception`, `license_audit`):

| id | domain | channel | license | transitive copyleft | execution | status | audit file |
|---|---|---|---|---|---|---|---|
| shapely | geometry | arena | BSD-3-Clause | GEOS LGPL-2.1 (bundled) | sandboxed-subprocess | arena | licensing/AUDIT-shapely.md |
| ortools | layout/optimization | arena | Apache-2.0 | COIN-OR EPL (version UNVERIFIED) | sandboxed-subprocess | arena | licensing/AUDIT-ortools.md |
| rdkit-depict | chemistry | arena | BSD-3-Clause | none (Qt GPL absent; cairo N/A) | sandboxed-subprocess | arena-until-platform-audit | licensing/AUDIT-rdkit.md |
| schemdraw-circuit | circuits | arena | MIT | none | sandboxed-subprocess | arena-until-fixtures | licensing/AUDIT-schemdraw.md |
| lilaq-plot + 3 reasoning | plotting/reasoning | arena | MIT/PSF chain | none | typst-native / sandboxed-subprocess | arena | licensing/AUDIT-typst-packages.md |

Backends declare their own IR versions as instructed: `shapely: ["geometry.v1"]`, `ortools: ["layout.v1", "optimization.v1"]`; fence types `geometry`, `layout`, `optimization`. Fallback policies `semantic-wkt-geojson` / `semantic-table` are implemented as IR-level degrade blocks (WKT list + coordinate table; problem summary + assignment table).

## 3. Evidence (observed)

| Command | Result | Exit |
|---|---|---|
| `.venv/bin/python -m pytest -q` (full suite) | **374 passed, 2 skipped** (baseline 321 + 53 new/evolved; bwrap-gated skips) | 0 |
| `pytest tests/test_sandbox_policy.py` (T1–T7) | **12 passed, 1 skipped** (bwrap-positive = CI gate) | 0 |
| `scripts/admission_harness.py` (8 candidates × 11 checks) | **OVERALL: PASS** — `evidence/adr-0013/admission-report.json` + `admission/<renderer>-REPORT.md` ×8 | 0 |
| `scripts/build_release_manifest.py` | **OVERALL: PASS** — audits + notices + registry in wheel; clean-venv core fixtures; arena-disabled-by-default; missing-plugin degrade | 0 |
| Determinism (backends) | 10 runs each: unique sidecar payloads = 1 (normalized WKT / solver positions); SVGs byte-identical | 0 |
| Offline | renders from pinned wheels (`licensing/WHEELHOUSE.sha256`) + vendored Typst snapshot; no network at render time | 0 |
| GLPK verification | no lib file + 0 dynsym `glpk_` hits + "GLPK is not available" strings | — |
| wheel digests | shapely `5d61088e…3052`, ortools `7a85a68f…bf2a` = PyPI digests | 0 |

**T1–T7 results** (layered; details in `tests/test_sandbox_policy.py` + each REPORT §2):

| Test | Layer A (AST) | Layer B (policy) | Layer C (runtime) | Layer D (bwrap-positive) |
|---|---|---|---|---|
| T1 SSH key read | open()/expanduser blocked | no `$HOME`/dotfile bind source | — | CI-gated (skip) |
| T2 connect 1.1.1.1 | socket import blocked | `--unshare-all` + seccomp socket/connect → EPERM | — | CI-gated |
| T3 symlink output→/etc/passwd | os.symlink blocked | — | **`_require_regular_file` rejects symlink outputs** (verdict: BLOCKED, exercised) | CI-gated |
| T4 fork bomb | os.fork blocked | seccomp clone/fork/vfork/clone3 → EPERM + `--nproc=64` | — | CI-gated |
| T5 fill output beyond cap | — | `ulimit -f` / prlimit `--fsize` | **FigureRenderError fail-closed + scratch cleanup verified** (exercised) | CI-gated |
| T6 planted secret env | — | env allowlist | **secret invisible at runtime** (exercised: worker env dump lacks it) | — |
| T7 non-entrypoint exec | system/popen/exec*/spawn* blocked | seccomp clone-denial + `execveat` denied; `execve` allowed ONLY for bwrap's own entrypoint exec | — | CI-gated |

Fail-closed without bwrap: verified (strict mode raises `…fail-closed`; test skipped only where bwrap exists). Seccomp denylist filter (`_seccomp_bpf`, wired via `bwrap --seccomp`) verified **structurally** (BPF interpreter tests: openat allow, socket/connect/clone errno-1) — **UNVERIFIED against a live bwrap in this workspace** (see blockers).

## 4. Blockers (smallest next action · owner · legal review?)

1. **COIN-OR EPL version unverified** (soname-only identification). · action: identify bundled versions from the google/ortools 9.15 build recipe at legal review and swap the notice text accordingly. · owner: licensing lead. · **legal review: YES** (blocks stable-plugin; arena warning on record).
2. **SCIP Apache-2.0 claim not confirmable from the artifact.** · action: obtain upstream SCIP 10 license statement. · owner: licensing lead. · **legal review: YES** (same bar).
3. **Seccomp + bwrap-positive T1–T7 not live-verified** (workspace lacks bwrap/prlimit). · action: run `pytest tests/test_sandbox_policy.py` in the CI image that ships bwrap (no code change expected; if `--seccomp` format is rejected, set `UAPE_SECCOMP=0` and file the format fix). · owner: release architect. · legal review: no.
4. **Restricted-mode residuals (pre-existing/known):** dash `ulimit` has no `-u` (nproc cap is bwrap/prlimit-enforced; fallback tolerant by design) and the `stem_runner` multi-arg `ulimit` line silently no-ops (recorded in the previous report §5.4). · action: apply the three-call `ulimit` fix to `stem_runner` under its own regression gate. · owner: release architect. · legal review: no.
5. **GEOS LGPL "subprocess-only" interpretation** (reversal trigger in §1). · owner: legal. · **legal review: YES** (standing interpretation).

## 5. Promotion plan (arena → stable-plugin for shapely and ortools)

All of the following, forever:

1. **Licensing condition that must remain true forever:** neither library may ever be imported into the document-compiler process (subprocess-only), `LICENSE_GEOS` + COIN-OR notices ship with every artifact, GEOS `.so` stay replaceable files, and **GLPK/GMP/MPFR stay absent from the OR-Tools wheel** (`gpl_check` re-verified at every pin bump). If any flips → **BLOCK** (not "warn").
2. Blockers 1–2 cleared at legal review (UNVERIFIED → verified or the component drops out).
3. `scripts/admission_harness.py --only shapely ortools` PASS × 3 consecutive runs on a promotion corpus (≥ 10 documents / ≥ 20 figures incl. Telugu/mixed-script geometry labels), appended to the scorecard.
4. CI bwrap run green (blocker 3), including layer-D T1–T7 assertions and the seccomp filter.
5. Determinism held across 3 environments (the 10-run sidecar rule + SVG byte-identity).
6. Registry `promotion_status: arena → promoted`, `channel: arena → stable-plugin` via `scripts/generate_renderer_registry.py`, release manifest regenerated; owner sign-off recorded in the cycle-3 acceptance package.

---

## Adaptations to the mission text (fits-into-the-hood record)

| Mission wording | Repo reality | Resolution |
|---|---|---|
| registry **YAML** | `renderer-registry.json` is the established machine-readable format | JSON kept; mission field names added to the schema |
| renderer_id `rdkit`/`schemdraw` | existing `rdkit-depict`/`schemdraw-circuit` referenced by tests/manifests | IDs kept (backward-compat rule 6); prompt fields merged into existing entries |
| `vendor/typst/<name>-<version>`, `attributions/<name>.md` | `vendor_typst_packages/preview/…`, `attribution/*.txt` | existing layout kept (paths recorded in audits) |
| "Vendor wheels … in the wheel/sdist" | repo policy: large wheels stay in the offline wheelhouse (`WHEELHOUSE.sha256` in git; hashes in the release manifest) | wheel-in-wheel avoided (git-weight policy); offline install verified from the hash-pinned mirror |
| rdkit `ir_versions ["molecule.v1"]` | parser emits IR 1.0.0 (ChemistryIR) | kept `["1.0.0"]` + audit note; new backends use geometry.v1/layout.v1/optimization.v1 as instructed |
| "record Cairo as the drawing backend" | evidence shows cairo not bundled/linked in this wheel | recorded as **contradicted** (Section 0: verify, do not assert); condition kept in `gui_license_exception` for future pins |
| channel `stable-plugin-candidate` | enum: core/stable-plugin/arena/blocked | kept `arena` + `promotion_status` notes ("arena-until-platform-audit"/"arena-until-fixtures") |
| EPL notice obligations | OR-Tools wheel ships none | verbatim upstream notices vendored in `licensing/notices/` (EPL-2.0 text + provenance header) |

## Evidence index

| Artifact | Path |
|---|---|
| Licensing audits (5, with claim ledgers) | `licensing/AUDIT-{shapely,ortools,rdkit,schemdraw,typst-packages}.md` |
| Verbatim license notices (9) | `licensing/notices/` |
| Wheelhouse pin hashes | `licensing/WHEELHOUSE.sha256` |
| Admission reports (8 × 8 sections) | `admission/<renderer>-REPORT.md` |
| Admission harness JSON | `evidence/adr-0013/admission-report.json` |
| Release checks + manifest (backends run) | `evidence/adr-0013/release-{checks,manifest}-backends-2026-12-19.json` |
| Evidence checksums | `evidence/adr-0013/backend-evidence.sha256` |
| T1–T7 suite | `tests/test_sandbox_policy.py` |
| IR schemas (geometry.v1 / layout.v1 / optimization.v1) | `src/uape_layout/figure_ir.py` |
