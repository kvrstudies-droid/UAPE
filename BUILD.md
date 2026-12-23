# BUILD.md — Forward Deployed Engineer Build Guide (`uape-layout-engine`)

> **Audience:** an engineer standing up UAPE on a customer site, CI, or a fresh
> workstation. **Definition of done:** all verification gates in §7 pass with
> evidence captured. Written 2026-12-18 from a Mixture-of-Experts review
> (build/release · SRE · prepress/PDF · security · native-deps) combining web
> evidence (§14) with a hands-on full-suite build that produced
> **317 passed / 0 failed** on this exact source tree.
>
> **Revision 2 (2026-12-18, post-audit):** corrections applied from the
> independent audit on `arena/e2fdb779-uape` (commit `48bd8dc`) — §6 package
> phrasing, §8B content-ingestion path added and verified end-to-end, §13.3
> column-balancing status corrected (PR #8207 **is** merged upstream, hours
> after v0.15.1 — see §13.3), §14 citations E5/E9/E14/E16 repaired. The suite
> (317 passed / 1 skipped) was independently re-executed on a second rebuilt
> environment this date.

---

## 1. What you are building

A deterministic 6-stage publishing pipeline (Markdown/DOCX/XLSX/CSV → validated
IR → sandboxed STEM figures → contour telemetry → Typst composition →
closed-loop layout optimization → parallel chapter assembly → archival
**PDF/A-2u**). Read `README.md` §1–3 for scope; this document only covers
**standing the system up**. Operating procedures: `INSTRUCTIONS.md`.
Agent/contract rules: `AGENTS.md`.

## 2. Topology decision tree

| ID | Topology | Root? | Network | Use § |
| :-- | :--- | :-- | :--- | :-- |
| **A** | Developer workstation / full CI runner | yes (or sudo) | open | 3–8 |
| **B** | Air-gapped / network-allowlisted build node | yes | none or allowlist (github.com, pypi.org) | 3–8 + §10 |
| **C** | Restricted no-root sandbox (Arena-style, agent sandboxes) | **no** | allowlist only | §3 + §10.4 last-resort recipe |

All topologies converge on the same gates (§7). CI (GitHub Actions) is topology
A and is the **authoritative** signal; the `.github/workflows/ci.yml` file is
the executable specification of this guide.

## 3. Phase 0 — Preflight probes (all topologies)

Run before installing anything. Each probe maps to a failure mode later.

```bash
python3 --version              # need >= 3.11 (project requires-python)
gcc --version | head -1        # needed only to build pycairo from sdist
git --version
uname -m                       # x86_64 and aarch64 both work; wheel coverage differs
sysctl kernel.apparmor_restrict_unprivileged_userns 2>/dev/null   # Linux only
bwrap --version 2>/dev/null    # optional until Stage 2 strict mode
java -version 2>&1 | head -1   # optional until strict QA
pdffonts -v 2>&1 | head -1     # optional until strict QA
```

Network probe for the Typst package registry (this is the #1 hidden dependency):

```bash
curl -sI https://packages.typst.org/preview/mitex-0.2.8.tar.gz | head -1
# If this fails, you MUST pre-seed the package cache (§6, offline path).
```

## 4. Phase 1 — OS toolchain (topology A/B)

The exact package set CI installs on Ubuntu (evidence: `.github/workflows/ci.yml`):

```bash
sudo apt-get update
sudo apt-get install -y bubblewrap util-linux poppler-utils unzip \
    libcairo2-dev pkg-config python3-dev \
    fonts-dejavu-core fonts-liberation
```

Rationale (native-deps expert): `libcairo2-dev pkg-config python3-dev` are
**hard requirements for pycairo**, which publishes no manylinux wheels — every
Linux install compiles from source via meson and fails with
`Dependency "cairo" not found` without them [E4][E5]. `util-linux` provides
`prlimit` for the Stage 2 sandbox. `fonts-dejavu-core`/`fonts-liberation` are
matplotlib/QA reference fonts (never document fonts — see §9).

### 4.1 Bubblewrap on Ubuntu ≥ 24.04 (security expert — read this)

Ubuntu 24.04 enables `kernel.apparmor_restrict_unprivileged_userns=1` by
default; Bubblewrap then dies with `bwrap: setting up uid map: Permission
denied` or `bwrap: loopback: Failed RTM_NEWADDR` [E7][E8]. Two fixes:

1. **Preferred on persistent hosts:** install the shipped AppArmor profile —
   keeps the kernel hardening and grants namespaces only to bwrap [E6][E7]:
   ```bash
   sudo apt-get install -y apparmor-profiles apparmor-utils
   sudo install -m 0644 /usr/share/apparmor/extra-profiles/bwrap-userns-restrict \
       /etc/apparmor.d/bwrap-userns-restrict
   sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
   ```
2. **Acceptable on ephemeral CI runners only** (what `ci.yml` does):
   ```bash
   sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0
   ```
   Informed intuition: on a throwaway runner the sysctl is low-risk and
   self-healing; on a customer laptop or server it disables a host-wide
   security feature — never ship it there.

## 5. Phase 2 — Python environment

```bash
python3 -m venv .venv
.venv/bin/pip install -U pip setuptools wheel
.venv/bin/pip install -e ".[dev]"
```

All pinned dependencies resolve as binary wheels on CPython 3.11–3.13
(polled on PyPI 2026-12-18) **except pycairo** (sdist-only on Linux) [E4].
If the pycairo build fails:

| Error | Cause | Fix |
| :-- | :-- | :-- |
| `Dependency "cairo" not found, tried pkgconfig and cmake` [E5] | no `libcairo2-dev`/`pkg-config` | §4 apt line; then `pip install --force-reinstall --no-cache-dir pycairo` [E2] |
| `Python.h: No such file` | no `python3-dev` | §4 apt line |
| stale ABI crashes at `import cairo` [E2] | wheel cached against another cairo | `pip install --force-reinstall --no-cache-dir pycairo` |
| no root and no dev headers (topology C) | restricted sandbox | §10.4 last-resort recipe |

## 6. Phase 3 — Typst package provisioning (the #1 build gotcha)

The build/test surface needs exactly five `@preview` packages:
**mitex 0.2.8 · meander 0.4.6 · wrap-it 0.1.1** (direct imports in
`master.typ`), **sheetwise 0.1.0** (direct in print-production tests; also
vendored in-repo as `tests/fixtures/typst_packages/`), and **hy-dro-gen 0.1.1**
(transitive). On first compile Typst downloads the non-fixture set from
`packages.typst.org` and caches under [E3]:

```text
~/.cache/typst/packages/preview/<name>/<version>/     # cache dir  (XDG_CACHE_HOME)
~/.local/share/typst/packages/preview/<name>/<version> # data dir  (XDG_DATA_HOME, wins ties)
```

**Connected host (easy):** compile once (e.g. run the test suite); done.

**Offline / allowlisted host — do one of:**

1. **Vendor tool:** `uvx typvend scan ./master.typ --output <dir>` downloads the
   exact pinned set (it scans `@preview/…:…` imports) [E2-T]; or the newer
   `typst-pack` tool creates self-contained `.typk` project archives that embed
   packages and compile with `--offline` [E1-T].
2. **Registry-by-git (proven in-session, works when only github.com is
   allowed):** the entire package registry is the GitHub repo
   `typst/packages` [E3]; fetch just the pinned directories and place them in
   the cache paths above:
   ```bash
   git clone --depth 1 --filter=blob:none --sparse https://github.com/typst/packages
   cd packages
   git sparse-checkout set packages/preview/mitex/0.2.8 packages/preview/meander/0.4.6 \
       packages/preview/wrap-it/0.1.1 packages/preview/hy-dro-gen/0.1.1 \
       packages/preview/sheetwise/0.1.0
   mkdir -p ~/.cache/typst/packages/preview
   cp -r packages/preview/* ~/.cache/typst/packages/preview/
   ```
   Real-world trap (cost me two debug cycles): the layout is
   `…/packages/preview/<name>/<version>/` — the `preview/` **namespace
   directory is mandatory**. A cache seeded without it is silently ignored and
   Typst falls back to downloading (which fails closed).
3. **Enterprise:** point `TYPST_PACKAGE_CACHE_PATH` / `TYPST_PACKAGE_PATH` at a
   pre-provisioned, hash-pinned directory (supported by the Typst CLI
   [E4-T]); treat package tarballs like any other locked artifact.

Offline compile verification (must produce a PDF with **zero** network access):

```bash
# after seeding, block or absent the registry and compile any fixture; e.g.
PYTHONPATH=src:. .venv/bin/python -m pytest tests/test_stage4_render.py -q
```

## 7. Phase 4 — QA toolchain (prepress expert)

Strict QA needs three external tools. Without them the QA gate reports
`tool_unavailable` and falls back to PyMuPDF checks — **correct behavior for
dev**, but production claims require the real tools (README §13):

1. **Java 21 (Temurin).** veraPDF runs on Java 8/11/17/21; 1.30.1+ also
   supports 25 [E9]. CI installs Temurin 21 and asserts the version.
2. **veraPDF 1.30.3** (Greenfield CLI). Install exactly as `ci.yml` does:
   download `verapdf-greenfield-1.30.3-installer.zip`, verify
   `VERAPDF_ZIP_SHA256`, install CLI-only, verify `VERAPDF_CLI_SHA256`
   (both hashes are pinned in `ci.yml` — copy them, never re-derive).
   Validate with `verapdf --version` → `1.30.3`, and the profile is
   `verapdf -f 2u` (PDF/A-2u) [E9]. Provenance recording is governed by
   ADR-0012: the default `verapdf_provenance` is
   *"third-party mirror, upstream checksum unverified"* and only an
   upstream-signature verification (README §13 TODO) may change that claim.
   Container alternative: `ghcr.io/verapdf/cli` (official Dockerfile,
   version-parameterized) [E10].
3. **Poppler `pdffonts`** (from `poppler-utils`) for the font-embedding audit.

## 8. Phase 5 — Build and verify (the only "it works" signal)

```bash
# 1. Full suite — expect "317 passed" (+1 skip without bwrap)
PYTHONPATH=src:. .venv/bin/python -m pytest -q

# 2. Font assurance — expect "FA gate: PASS", exit 0
PYTHONPATH=src:. .venv/bin/python -m uape_layout.font_assurance check

# 3. CWC schema drift — expect empty diff
PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping dump-schema > /tmp/cwc-schema.json
diff -u contracts/content-wrapping-1.0.0.schema.json /tmp/cwc-schema.json

# 4. Example envelopes — all must print "verdict": "accept"
for f in contracts/examples/valid-*.json; do
  PYTHONPATH=src:. .venv/bin/python -m uape_layout.content_wrapping validate "$f"
done

# 5. Byte-identical renderer gate (requires the showcase builder, §12.6)
.venv/bin/python .cache/showcase/build_reader.py

# 6. Strict mode (must be on in CI; enables hard failures on missing tools)
UAPE_REQUIRE_STRICT_TOOLS=1 PYTHONPATH=src:. .venv/bin/python -m pytest -q
```

Capture the outputs in the deployment evidence bundle (§11).

## 8B. Content ingestion: import folder → digital PDF (the deliverable path)

The system's whole purpose is: **real content in, digital PDF out**. The
supported production pattern is a *hot folder* — the established
document-pipeline idiom where files land in a watched inbox and a downstream
process applies fixed rules and files the output [F1][F2][F3]. UAPE ships this
as `import/` + `scripts/build_from_import.py` (verified end-to-end 2026-12-18,
see §14 session evidence).

### 8B.1 Folder convention

```text
import/                  ← drop real content here (inputs only)
├── README.md            ← convention doc (never ingested)
├── 01-*.md              ← Stage 1 Markdown (math, python-stem fences)
├── 02-*.docx            ← Stage 1 OOXML (images extracted to assets/)
├── 03-*.csv|.xlsx       ← Stage 1 tabular
└── NN-*.json            ← CWC v1.0.0 envelope (governed LLM content)
output/                  ← generated (gitignored)
├── book.pdf             ← digital PDF/A-2u
├── qa_report.json       ← prepress gate report
└── typst_root/          ← per-build working tree
import/processed/        ← sources after --archive (hot-folder backup rule [F3])
```

Files are processed in **sorted filename order** (prefix `01-`, `02-`, …);
level-1 `#` headings become chapters, each optimized independently and
reassembled with clean page breaks.

### 8B.2 Build command

```bash
PYTHONPATH=src:. .venv/bin/python scripts/build_from_import.py \
    --import-dir import --output-dir output --title "My Volume"
# exit 0 = built + QA passed · 1 = ingestion/CWC rejection · 2 = QA failed · 3 = unexpected error
# exit 2 also covers a figure that could not be rendered (see qa_report.json "issues")
```

Flags: `--sandbox-mode auto` (default; `strict_bwrap` on production hosts) ·
`--strict-qa` (fail when pdffonts/veraPDF missing — turn on in production) ·
`--archive` (move consumed sources to `import/processed/`, the standard
backup step for unattended hot folders [F3]).

### 8B.3 Format handling (Stage 1 parsers, code-grounded)

| Drop-in | Parser | Notes |
| :-- | :-- | :-- |
| `.md` | `parse_markdown_to_ir` | `$...$`/`$$...$$` math · `~~~python-stem` → sandboxed figures · raw HTML / `:::` fences fail fast (ADR-0001) |
| `.docx` | `parse_docx_to_ir` | headings, lists, merged tables (`rowspan`/`colspan`), embedded images → `output/typst_root/assets/` |
| `.csv` / `.xlsx` | `parse_csv_to_ir` / `parse_xlsx_to_ir` | become native Typst tables |
| `.json` | CWC v1.0.0 envelope | **governed LLM content path**: `validate_file` enforces structure *and* `content_sha256` (tamper → `reject`, exit 1 — verified), then the envelope's `content` is parsed as Markdown |

### 8B.4 Why the output is a *digital* PDF/A-2u

PDF/A-2u is not only an archival claim — it is the right **digital delivery**
format for born-digital documents: the Library of Congress registers PDF/A-2u
as the long-term preservation format for PDF text with Unicode mapping [F5],
the Smithsonian Institution Archives requests PDF/A as the *primary*
preservation format for born-digital text and spreadsheets [F6], and PDF/A-2u
adds Unicode text mapping to PDF/A-2b, making search/copy/extraction reliable
for on-screen consumption [F7][F8]. Self-containment (all fonts embedded) is
enforced by the §7 QA gate — which is also why the driver's `--strict-qa`
flag exists: a digital deliverable without embedded-font evidence is not done.

### 8B.5 Acceptance evidence (this build, 2026-12-18)

- Demo content (`import/01-oscillators.md` + `02-measurements.md` +
  `03-trials.csv`): **2 chapters, 2 pages**, QA `passed=True`,
  `fonts_all_embedded=True`, sha256 `44fd9fa2…`.
- **Determinism gate:** two runs into different output dirs → byte-identical
  PDFs (same sha256). Run twice on any host before trusting a deployment.
- Multi-format run (`.docx` + `.xlsx` + CWC envelope): 2 chapters, PDF +
  QA pass, sha256 `0ef17464…`.
- Governance negative control: tampered CWC envelope (edited `content`,
  stale digest) → `verdict: reject`, driver exit 1, build aborted
  fail-fast.
- Optional auto-ingest: `watchmedo` hot-folder daemon is the documented
  community pattern for folder-triggered pipelines [F4]; never point the
  watcher at a directory that is also its own output ([F4] caveats: event
  filtering, source==output loops, network-FS flakiness).

## 9. Phase 6 — CI blueprint

`ci.yml` is the reference build. If you replicate it elsewhere (GitLab,
Jenkins, Buildkite), preserve these invariants:

- **Pins:** Python 3.11, Java 21 (Temurin), veraPDF 1.30.3 + both SHA-256s,
  `UAPE_REQUIRE_STRICT_TOOLS=1`, `UAPE_VERAPDF_PROVENANCE` string.
- **Caches to add for speed** (informed intuition; CI currently pays the full
  download each run): pip cache (actions/cache on `~/.cache/pip`) and a Typst
  package cache (actions/cache on `~/.cache/typst/packages`, keyed on a hash
  of `master.typ` + the five package versions). This turns §6 from a
  per-job network dependency into a locked artifact.
- **AppArmor:** runners are ephemeral → the `sysctl` fallback is acceptable
  (§4.1), but wrap it in `|| true` guards and log which path was taken.
- **Do not** weaken: the wheel-install test (`tests/test_wheel_install.py`)
  proves the published wheel renders outside the checkout — it must keep
  running in a clean venv with the same native deps.

## 10. Phase 7 — Production hardening & determinism

1. **Fonts:** only OFL-1.1 families recorded in `fonts/manifest.json`
   (SHA-256, source, version, license). `ignore_system_fonts=True` at every
   compile entry point is a *failing control* — never "fix" a font error by
   opening that door; fix the manifest instead (AGENTS.md).
2. **Byte-determinism:** the renderer gate (§8.5) requires byte-identical PDFs.
   Cross-machine byte-identity of numpy≥2.4 numerics is a documented non-claim
   (contract §11) — compare within one pinned environment.
3. **Network posture:** after Phase 3, builds need no network. A build that
   tries to reach `packages.typst.org` at compile time means your cache is
   wrong (§6 trap).
4. **Last-resort no-root recipe (topology C, proven in-session):** when there
   is no root and no cairo: build a self-contained `libcairo.so` from a
   vendored source tree (zlib → libpng → pixman → cairo 1.18.2, freetype/fontconfig
   disabled, merged static archives), install headers + a `cairo.pc` + a
   `pkg-config` shim into a user prefix, expose it via `PKG_CONFIG_PATH` /
   `PATH` / `LD_LIBRARY_PATH`, and build pycairo against it (cairo ≥ 1.15.10
   satisfies its meson requirement [E5][E12]). Python headers without
   `python3-dev` can be taken from a CPython source checkout (`Include/` +
   `./configure` → `pyconfig.h`) and exposed via `CPATH`. This is a
   **field expedient**, not a supported configuration — re-run the full §7
   gates afterward and record the deviation in the evidence bundle.
5. **Supply chain:** keep ADR-0011 (dependency integrity lock) discipline:
   hashes for veraPDF already pinned; pin the Typst package set by digest when
   vendoring (`typst-pack` records digests natively [E1-T]).

## 11. Evidence bundle (what to hand the customer)

```text
evidence/build-<date>/
├── preflight.txt          # §3 probe outputs
├── pytest-full.txt        # §8.1 (expect 317 passed)
├── fa-gate.txt            # §8.2 (FA gate: PASS)
├── cwc-schema.diff        # §8.3 (empty)
├── cwc-examples.json      # §8.4 outputs
├── showcase-hash.txt      # §8.5 sha256 + "byte-identical"
├── verapdf-report.xml     # verapdf -f 2u output on the shipped PDF
├── verapdf-provenance.txt # ADR-0012 provenance string actually used
└── toolchain.txt          # versions: python, typst wheel, java, verapdf, bwrap, pdffonts
```

## 12. Runbook — symptom → cause → fix

| Symptom | Cause | Fix |
| :-- | :-- | :-- |
| `failed to download package (https://packages.typst.org/…)` | registry unreachable / cache not seeded | §6 offline paths; check the `preview/` namespace trap |
| `Dependency "cairo" not found, tried pkgconfig and cmake` | missing native cairo dev stack | §4 apt line [E5] |
| `bwrap: setting up uid map: Permission denied` | Ubuntu ≥24.04 userns restriction | §4.1 profile (not the sysctl) [E7] |
| tests import-fail on `cairo` after install | pip cached pycairo wheel vs system cairo mismatch | `--force-reinstall --no-cache-dir` [E2] |
| `test_wheel_install` fails while suite passes | clean-venv subprocess lost `PKG_CONFIG_PATH`/`LD_LIBRARY_PATH`/`CPATH` | export them before pytest (topology C) |
| tofu boxes / missing glyphs in Telugu | document names a font outside `fonts/manifest.json` | fix manifest; never system fonts |
| QA says `verapdf_status=tool_unavailable` | Java/veraPDF missing | §7; do NOT claim PDF/A without it |
| `columns: 2` / `balanced` rejected by compiler | pinned Typst lacks the feature (see §13.3) | fail-closed is intended (LCC-CST-001) |

## 13. Informed intuitions (MoE synthesis)

1. **Treat `ci.yml` as law.** Everything in this guide is derived from it; if
   they drift, the workflow file wins.
2. **The five pinned Typst packages are part of the ABI.** Bumping any of them
   (or the typst wheel) invalidates visual baselines → regenerate baselines
   and re-run the convergence suite before shipping (AGENTS.md rule).
3. **Upstream watch list** (evidence-based, revisit quarterly):
   - *Column balancing:* **PR #8207 ("Implement column balancing") merged to
     `main` on 2026-07-17** (merge commit `89495172`) — hours *after* the
     v0.15.1 release was cut [E14]. That timing explains everything at once:
     the 0.15.0/0.15.1 changelogs omit it [E11], the pinned compiler
     (typst-py 0.15.2 wrapping typst 0.15.1) still **rejects** `balanced`
     (probe-verified: `unexpected argument: balanced`), and follow-up polish
     is tracked in #8652 [E13]. Expect `balanced` only in a future release;
     re-probe on every pin bump — and when it lands, treat it as a baseline
     regeneration event like any layout-affecting change.
   - *Color management / print:* krilla (Typst's merged PDF backend, PR #5420)
     already supports custom CMYK ICC profiles and PDF/X-1a requirement docs
     are being drafted in krilla issue #407 [E15]; but Typst still passes no
     CMYK profile, so `cmyk()` + PDF/A fails today (probe-verified on the
     pin: `PDF/A-2u error: the PDF is missing a CMYK profile`; reported as
     typst#9152, which was **closed as a duplicate on 2026-12-08** — do not
     cite it as the standing tracker; use the pin-level probe + krilla #407)
     [E16]. Realistic sequencing: `--pdf-cmyk-profile` lands first, PDF/X
     (#6012, no PR yet [E17]) later. Keep the external Ghostscript PDF/X path
     as the bridge; Amazon KDP/IngramSpark demand PDF/X-1a/X-3 for print [E17].
   - *Accessibility:* PDF/UA-1 is combinable with PDF/A-2a since Typst 0.15
     (multi-standard export [E11]); PDF/UA-2 is planned but not available [E18].
     First accessibility requirement → re-run the R-FA-8.2 canary and consider
     exporting dual-standard files.
4. **Fail-closed beats fail-open everywhere in this stack** (sandbox fallback,
   font checks, columns, QA tooling). When deploying, *remove* fallbacks that
   hide gaps (`UAPE_REQUIRE_STRICT_TOOLS=1`) rather than papering over them.
5. **Determinism is the product.** Any deployment that cannot reproduce
   byte-identical output on its own pinned environment has not finished Phase 8.
6. **Commit the showcase builder.** `AGENTS.md`'s renderer gate references
   `.cache/showcase/build_reader.py`, which is not in the repository — a fresh
   clone cannot run gate 8.5. Move it to `scripts/build_reader.py` (small PR,
   removes a real onboarding cliff).
7. **Budget for Java.** It is the only heavyweight runtime in the QA path. If
   the customer cannot accept a JVM, ship the Docker veraPDF image instead
   [E10] and record the container digest as provenance.
8. **Package the cache, not the network.** In regulated/air-gapped sites, a
   hash-locked `~/.cache/typst/packages/preview` tarball is the difference
   between a 10-minute and a 10-day deployment.

## 14. Evidence appendix

Web sources (consulted 2026-12-18):

- **[E1-T]** typst-pack vendoring tool — <https://github.com/sagikazarmark/typst-pack/blob/main/docs/guides/cli.md>
- **[E2-T]** typvend package vendoring CLI — <https://github.com/dialvarezs/typvend>
- **[E3]** Official Typst package repo: cache/data directory layout, `preview` namespace — <https://github.com/typst/packages>
- **[E4-T]** `TYPST_PACKAGE_CACHE_PATH` semantics — <https://github.com/cestef/baudelaire/issues/11>
- **[E2]** pycairo getting started (pkg-config + cairo headers required) — <https://pycairo.readthedocs.io/en/latest/getting_started.html>
- **[E4]** pycairo sdist-only failure modes on Linux — <https://github.com/pygobject/pycairo/issues/425>
- **[E5]** pycairo build requirement `cairo >= 1.15.10` — `cair_version_req` in the
  project's own meson.build (replaces the earlier Reddit citation, which returned
  HTTP 403 to the auditor) — <https://github.com/pygobject/pycairo/blob/main/meson.build>
- **[E6]** Bubblewrap AppArmor profiles (`bwrap-userns-restrict`) — <https://github.com/dfaerch/bubblewrap-on-ubuntu/blob/main/README.md>
- **[E7]** Ubuntu 24.04 userns restriction, symptoms and fixes — <https://dev.to/gabrielanhaia/ubuntu-2404-restricts-user-namespaces-thats-why-your-agents-sandbox-wont-start-5abm>
- **[E8]** bwrap `--unshare-all` / loopback failure analysis — <https://github.com/styin/kaguya/issues/71>
- **[E9]** veraPDF CLI profiles (`-f 2u`), Java 25 support from 1.30.1 —
  <https://docs.verapdf.org/cli/validation/> ·
  <https://github.com/veraPDF/veraPDF-library/releases/tag/v1.30.1>; the
  "Java 8, 11, 17, 21 or 25" runtime list is from the veraPDF-library README
  (the earlier E9 pair did not contain that sentence — audit correction) —
  <https://github.com/veraPDF/veraPDF-library>
- **[E10]** veraPDF official Docker/CLI packaging — <https://github.com/veraPDF/veraPDF-apps>
- **[E11]** Typst 0.15.0 changelog (multi-standard PDF export; no balancing entry) — <https://typst.app/docs/changelog/0.15.0/> · <https://github.com/typst/typst/releases/tag/v0.15.0>
- **[E12]** pycairo "Dependency cairo not found" diagnostics — <https://github.com/pygobject/pycairo/issues/425>
- **[E13]** typst#8652 column-balancing follow-up (references PR #8207) — <https://github.com/typst/typst/issues/8652>
- **[E14]** typst PR #8207 ("Implement column balancing") — **merged to `main`
  2026-07-17**, merge commit `89495172`, i.e. hours after the v0.15.1 release
  tag (merge status confirmed via GitHub API by the `48bd8dc` audit) —
  <https://github.com/typst/typst/pull/8207>; corroborating ecosystem summary
  <https://zread.ai/typst/typst/3-latest-updates>
- **[E15]** krilla PDF/X-1a requirements work (issue #407) — <https://github.com/LaurenzV/krilla/issues/407>
- **[E16]** typst#9152 — CMYK ICC profile missing for PDF/A export (Dec 2026;
  **closed as duplicate 2026-12-08** — cite the pin-level probe and krilla #407
  as the standing trackers, not this issue) — <https://github.com/typst/typst/issues/9152>
- **[E17]** typst#6012 — PDF/X support request; KDP/IngramSpark constraints — <https://github.com/typst/typst/issues/6012>
- **[E18]** PDF/UA-2 "planned" per Typst docs (forum citation) — <https://forum.typst.app/t/want-to-change-the-tagging-in-accessibility-tagging/9659>

Content-ingestion / hot-folder / digital-PDF sources (§8B):

- **[F1]** Scan-to-folder = "the classic *hot folder* ingestion point for document
  management" with downstream watchers — <https://printerarchive.net/workflows/scan-to-folder>
- **[F2]** ABBYY FineReader Hot Folder: watched folder + pre-defined settings,
  immediate or scheduled processing — <https://pdf.abbyy.com/how-to/optimize-digitization-routines/>
- **[F3]** Watched folder / "digital inbox" idiom: capture → process by rules →
  deliver — <https://compresto.app/blog/document-workflow-automation>
- **[F4]** `watchdog` / `watchmedo` hot-folder recipe and its documented caveats
  (event filtering, source==output loops, network-FS flakiness) —
  <https://ocrmypdf.readthedocs.io/en/v8.1.0/batch.html>
- **[F5]** Library of Congress format registry: PDF/A-2u = long-term preservation
  with Unicode-mapped text — <https://www.loc.gov/preservation/digital/formats/fdd/fdd000319.shtml>
- **[F6]** Smithsonian Institution Archives: PDF/A is the **primary** preservation
  format for born-digital text and spreadsheets —
  <https://siarchives.si.edu/what-we-do/digital-curation/recommended-preservation-formats-electronic-records>
- **[F7]** PDF/A "works well for digitally born documents"; use PDF/A-2u when text
  extraction matters; validate with veraPDF and persist reports —
  <https://www.nutrient.io/blog/what-is-pdf-a/>
- **[F8]** PDF/A self-containment; PDF/A-2u = 2b + Unicode mapping —
  <https://en.wikipedia.org/wiki/PDF/A>
- **[F9]** *(dropped)* Watch-folder backup convention — the ImageRamp source
  (`docufi.com`) was unreachable at both http and https on 2026-12-18 (two
  audits); the backup/filing convention is now cited to [F3] (filing rule moves
  processed files to their permanent home) and [F4] (watchmedo pattern). Do not
  restore this URL without a live re-check.

Session evidence (executed 2026-12-18 on this source tree):

- Full suite `317 passed, 1 skipped` (skip = bwrap-absent environment guard).
- `uape_layout.font_assurance check` → `FA gate: PASS`, exit 0.
- CWC schema dump byte-identical to `contracts/content-wrapping-1.0.0.schema.json`;
  all `contracts/examples/valid-*.json` → `verdict: accept`.
- Offline Typst package seeding via `github.com/typst/packages` sparse checkout
  (including the `preview/` namespace-layout trap) — §6.2.
- No-root cairo 1.18.2 field build + pycairo 1.29.2 from sdist + CPython header
  provisioning — §10.4 (this is how topology C reached a green suite).

Revision-2 addendum (2026-12-18, second independently rebuilt environment —
addresses audit Row 1 "UNVERIFIED" and Row 9):

- Full suite **re-executed: 317 passed, 1 skipped** on a from-scratch
  environment rebuild (venv + native stack + package cache re-provisioned).
- §8B pipeline verified end-to-end: committed `import/` demo → 2-chapter
  digital PDF/A-2u, QA `passed=True`, `fonts_all_embedded=True`
  (sha256 `44fd9fa2…`); **two runs byte-identical** (determinism gate).
- Multi-format run (`.docx` + `.xlsx` + CWC envelope) → PDF + QA pass
  (sha256 `0ef17464…`); tampered CWC envelope (stale `content_sha256`) →
  `verdict: reject`, driver exit 1 (governance negative control).
- Audit reconciliation: corrections 7b (ADR enumeration, INSTRUCTIONS.md),
  Row 4 (package phrasing, §6), Row 8 E5/E9/E14/E16 (this appendix) applied
  from the `48bd8dc` audit report.
- Audit round 2 (same auditor, post-Rev-2 verification): broken cross-reference
  `import/README.md §5.5` → §8B.5 fixed; hot-folder `--archive` race fixed
  (archives only consumed files; mid-build drops stay for the next run);
  exit-code contract sharpened (3 = unexpected error); `import/processed/`
  gitignored (local backup, never tracked); dead citation F9 removed and
  re-cited to F3/F4. All F1–F8 citations independently fetched and verified
  live 2026-12-18.
