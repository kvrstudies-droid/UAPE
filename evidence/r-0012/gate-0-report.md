# Gate 0 Report — Environment restoration and baseline reproduction

Status: **COMPLETE** (2026-12-18, session workspace `/home/REDACTED/UAPE`, branch `arena/e2fdb779-uape`).
This report records facts observed in this workspace only. No observation is merged with the
collaborator's checkout (`arena/b4d9d205-uape`); artifacts move between sandboxes only by
user-mediated transfer with SHA-256 verification.

## 1. Session identity (same-workspace record)

| Field | Value |
|---|---|
| Date | 2026-12-18 (UTC) |
| Branch | `arena/e2fdb779-uape` (fixed session branch; not switched or created by the agent) |
| HEAD | `950defd8d5f772db2efff78e052a9ef5a4ac50b2` — recovery merge (parents `3fd5d0c` + `66a23ff`) restoring the ADR-0010 suite lost to PR #7's stale merge head |
| Base | `3fd5d0c03719bb6d1a34fa27a6bc54d7c40c139c` (branch point) |
| Arena status | active (writes permitted) |
| Worktree | clean; tracked tree byte-identical to `66a23ff` (`git diff HEAD 66a23ff` empty) |
| Interpreter | CPython 3.11.2 (system `/usr/bin/python3.11`; venv `.venv` seeded from it) |
| Platform | Linux 6.1.158+ x86_64 |

## 2. Manifest and environment state

- Archived manifest: `evidence/adr-0010/logs/env-manifest.txt`, 58 pins,
  sha256 `095e5575f1077f03917a7b22c2743e1c527318bee99cc1a41a0b93e27adc6d79`.
- Live environment: `.venv` (Python 3.11.2), `pip list --format=freeze` written to
  `evidence/r-0012/logs/pip-list-freeze.txt`, sha256
  `095e5575f1077f03917a7b22c2743e1c527318bee99cc1a41a0b93e27adc6d79`.
- **Comparison result: byte-identical (same SHA-256), i.e. empty diff.**
- Package-state separation (58 entries):
  - local project: `uape-layout-engine==0.1.0` (editable, `direct_url.json` editable=true — matches pre-Continue state);
  - tooling (6): `pip==23.0.1`, `setuptools==66.1.1`, `meson==1.12.1`, `ninja==1.13.2`, `meson-python==0.22.1`, `patchelf==0.19.3.0`;
  - third-party runtime/test dependencies (51): remaining pins (pytest 8.4.2, hypothesis 6.177.1, typst 0.15.2, pymupdf 1.28.2, pycairo 1.29.2, …).
- Note: archived `setuptools==66.1.1` does **not** satisfy `pyproject.toml` build-system
  `setuptools>=69.0`; editable/project installs therefore run in pip's transient build
  isolation (separate build environment, no change to the pinned runtime set). No silent
  baseline upgrade was performed.

## 3. How the environment was restored (this sandbox)

apt is unusable here (deb.debian.org unreachable — InRelease "Connection failed"), so the
cairo dependency chain was rebuilt from pinned sources. Full pins: `logs/native-build-pins.txt`.

| Component | Version | Source pin | Build |
|---|---|---|---|
| pkgconf (pkg-config) | 3.0.0 | `2bf7a8c…` | `make -f Makefile.lite pkgconf-lite` |
| zlib | 1.3.1 | `51b7f2a…` (tag v1.3.1) | `./configure && make && make install` |
| pixman | 0.44.2 | `46655e1…` (tag pixman-0.44.2) | meson, `-Dlibpng=disabled` |
| libpng | 1.6.59 | `cd952f4…` (tag v1.6.59) | manual `gcc -shared` from source + `pnglibconf.h.prebuilt`; hand-written `libpng16.pc` (matches archived `libpng16.so.16.59.0`) |
| cairo | 1.18.4 | `4541e0c…` (tag 1.18.4) | meson, fontconfig/freetype/xlib/xcb disabled, png enabled, rpath=prefix (matches archived `libcairo.so.2.11804.4`) |
| Python headers | 3.11.2 | codeload tarball sha256 `5ce2b6e8…` (byte-identical to pre-Continue source archive) | `./configure` only |
| pycairo | 1.29.2 | `5617d48…` (tag v1.29.2) | meson-python wheel, rpath=prefix; installed from local wheel via `direct_url.json` (matches pre-Continue mechanism) |

- Runtime closure of `_cairo*.so` and `libcairo.so.2` resolves from the prefix
  (`libz.so.1` → prefix 1.3.1, `libpng16.so.16` → prefix 1.6.59, `libpixman-1.so.0` → prefix 0.44.2)
  via absolute RUNPATH, mirroring the archived wheel's RUNPATH design.
- Typst package cache (`~/.cache/typst/packages/preview/`) restored from the official registry
  mirror `github.com/typst/packages` at pin `fad4d9917ceb94e5633fd6e0816c8159b760d31b` for
  `meander`, `mitex`, `wrap-it`, plus transitive `hy-dro-gen` and `xarrow`
  (`logs/typst-registry-mirror-pin.txt`). packages.typst.org is unreachable from this sandbox;
  the mirror is the registry's own source repository.
- pip wheel cache primed for `pycairo==1.29.2` under slot
  `~/.cache/pip/wheels/cd/75/2a/b136fa81ce1940705d0b85aac986aba38c3db56ee9ee13b2b0/` —
  the same cache slot observed pre-Continue; the clean-venv wheel-install test passes through
  this cache (baseline mechanism reproduced; wheel bytes are this sandbox's build, sha256
  recorded in `logs/native-build-pins.txt` context and pip output — not bit-reproducible with
  the original build, consistent with the earlier `da645b24…` rebuild observation).

## 4. Whole-suite run (acceptance evidence)

Runner: `.venv/bin/python -m pytest -q` with `PYTHONPATH=src:.` (never bare `python`).

| Run | Result | Elapsed | Log |
|---|---|---|---|
| 1 (cold caches) | 24 failed, 293 passed, 1 skipped | 44.18 s | `logs/suite-run1.txt` |
| 2 (typst cache warm) | 3 failed, 314 passed, 1 skipped | 51.21 s | `logs/suite-run2.txt` |
| 3 (pip cache warm) — **acceptance run** | **317 passed, 1 skipped, 0 failed, 0 xfailed** | **72.66 s** | `logs/suite-run3.txt` |

Failure causes (both environmental, fixed by restoring caches, no test changes):
1. cold typst package cache → `typst.TypstError: failed to download package (packages.typst.org …)` (21 tests);
2. cold pip wheel cache → clean-venv `pip install` attempted a pycairo sdist metadata build without a usable cairo toolchain (3 tests: wheel-install, stage4a, stage6 — the latter two also needed transitive typst packages).

**Identity of every non-pass in the acceptance run:**
- skipped ×1: `tests/test_stage2_stem.py:212` — `bwrap/prlimit not provisioned on this host
  (environment-conditional, not a product defect: CI provisions bubblewrap and runs this test
  with UAPE_REQUIRE_STRICT_TOOLS=1 …)` — identical to the historical `317+1` shape.
- failed: none. xfailed: none.

No test was deleted, weakened, skipped, or rewritten to obtain this result; no golden was
regenerated. The run reproduces the historical `317 passed, 1 skipped` baseline from an actual
recorded execution (the historical number is comparison, not the acceptance source).

## 5. Baseline and showcase hashes

- `logs/prechange-hashes.txt` (14 entries): all 11 entries whose files exist in this workspace
  match byte-for-byte (no DIFF lines). The 3 non-existent entries are the **untracked**
  uppercase artifacts `showcase/november_2026_showcase.PDF` / `.zip` that were lost with the
  sandbox reset (they were never tracked by git; `showcase/november_2026_showcase.pdf`
  lowercase IS tracked and matches its recorded hash).
- Tracked showcase hashes (current): `showcase/download/november_2026_showcase.pdf`
  sha256 `3f1878045e880e1643aa07bb57c155f014a8b6863d2d09014d6471a5ff902086`;
  `showcase/november_2026_showcase.md` sha256
  `02ed1a5ae7b2faf96569fe8ff80295fe082e7ccbceb3e1e1668e94ed9932308b`.
- Showcase rebuild: **not claimed**. The builder recipe and its inputs have not been restored
  as a validated pipeline; no rebuild claim is made (per instruction: restore builder recipe
  before any showcase rebuild claim).

## 6. Full package-name/version state

See `logs/pip-list-freeze.txt` (58 lines, hash-identical to the archived manifest) for the
complete name==version list; Section 2 gives the local/tooling/third-party separation.
Native (non-pip) components: Section 3 table + `logs/native-build-pins.txt`.
System observations: system `libpng16-16 1.6.39-2+deb12u5` exists but cairo resolves the
prefix libpng via RUNPATH; `fc-list` was present at session start and later disappeared from
`/usr/bin` (unexplained mid-session system change; suite unaffected — no test invokes `fc-*`);
`pdffonts`, `java`, `ghostscript`, `bwrap` are absent, matching baseline test behavior
(only the one conditional skip above).

## 7. Gate 0 verdict

**Baseline environment restored and verified: manifest byte-identical, whole suite
317 passed + 1 skipped from an actual run, hashes checked, non-pass identities recorded.
No historic 317+1 figure was substituted for a run.** Gate 0 complete; Gate 1 next
(ADR-0010 reconciliation from authoritative records + separate scoped draft ADRs +
explicit approver record before any production change).
