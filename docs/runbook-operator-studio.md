# Runbook — UAPE Operator Studio

One command. Offline-friendly. No cloud, no login, no live data.

## 1. The one command

```bash
scripts/bootstrap_studio.sh     # once per fresh checkout (idempotent)
scripts/run_studio.sh           # -> opens http://localhost:8080
```

`run_studio.sh` starts the studio and opens your browser at
**http://localhost:8080**. Ten tabs, in dependency order, left to right.

## 2. What opens — guided tour (tabs in dependency order)

| Tab | What to look at |
|-----|-----------------|
| 1 Page Setup | paper/orientation/margins/bleed controls with a **live SVG page diagram** that redraws on every change |
| 2 Import | file picker; link-extraction policies; the run report (link candidates + recorded removals) |
| 3 Arrange | TOC + navigation; link-candidate accept/reject/reorder; duplicate resolutions (recorded, never silent) |
| 4 Header | full header formatting + segment editor with a **live SVG strip** and the accepted-only link picker |
| 5 Footer | same surface for the footer (descent, per-segment typography) |
| 6 Marketing | marketing link funneling: stages, platform hints, **UTM builder + final-URL preview**, one-clear-action advisory |
| 7 Community | community destinations: platforms, icons, labels, accepted summary |
| 8 SEO & Metadata | four panels (Search / Social / Structured Data / Document) with authoring-time validation and **SERP + social card previews of the resolved values** |
| 9 Preview | read-only: header/footer strips, page diagram, resolved previews, **live compiled PDF**, audit status + degraded banner |
| 10 Publish | export (pdf / pdfa-2u / html) + **evidence panel** (idempotency key, artifact hash, resolved metadata, fallback records); publication state is backend-owned |

Every control is bound 1:1 to a persisted state field; every action is
audited with before/after values; reload restores the exact configuration
(studio-state.json).

## 3. Flags

```bash
scripts/run_studio.sh                      # http://localhost:8080 (opens browser)
scripts/run_studio.sh --port 9000          # custom port
scripts/run_studio.sh --host 0.0.0.0       # expose on the network (NO authentication)
scripts/run_studio.sh --no-show            # headless: do not open a browser
```

Flags are forwarded to `studio_app.py` (`--host`, `--port`, `--show` /
`--no-show`); later flags win.

## 4. Test suite and release gate

```bash
. .cache/studio-env.sh                     # env: venv, toolchain libs, paths
.venv/bin/python -m pytest -q              # -> 453 passed, 2 skipped (baseline)
PYTHONPATH=src:.:. .venv/bin/python scripts/build_release_manifest.py --outdir dist-release
                                           # -> 33 checks, OVERALL PASS (INV-001..032)
```

## 5. Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ModuleNotFoundError: nicegui` | studio extra not installed | `scripts/bootstrap_studio.sh` (step 3) or `.venv/bin/pip install -e ".[studio]"` |
| typst compile fails on `@preview/…` packages | vendored package snapshot missing | `scripts/bootstrap_studio.sh` (step 5) — restores `vendor_typst_packages/` (offline from `vendored_packages/`, else the typst/packages API at the pinned commit) and re-provisions |
| 2 tests skip ("bwrap present: fail-closed path not exercisable") | bubblewrap absent | `scripts/bootstrap_studio.sh` (step 7) — builds bwrap 0.9.0 + libcap shim when system `bwrap` is missing; skips when present |
| wheelhouse tests fail / `.cache/wheelhouse` empty | wheelhouse wiped | `scripts/bootstrap_studio.sh` (step 6) — re-provisions from PyPI by exact filename and re-runs the rdkit font strip (stripped pin `188df10ed95bead3`) |
| `Dependency "cairo" not found` / pycairo build fails | no cairo headers | `scripts/bootstrap_studio.sh` (step 4) — or `apt-get install libcairo2-dev pkg-config python3-dev` first, then rerun |
| `Address already in use` on 8080 | port taken | `scripts/run_studio.sh --port 8081` |
| `--show` in a headless environment | no browser | `scripts/run_studio.sh --no-show`, then open `http://<host>:<port>` from your own machine |
| ImportError on `cairo` in tests after bootstrap | lib path not exported | `. .cache/studio-env.sh` before running pytest (exports `LD_LIBRARY_PATH` etc.) |
| python headers cannot be copied (pycairo) | no write access to the interpreter include dir | rerun the bootstrap with sudo once, or install `python3-dev` |

## 6. What is not delivered

- **No cloud URL** — the studio runs on your machine only.
- **No login** — there is no authentication layer, so the studio binds
  `127.0.0.1` by default. Pass `--host 0.0.0.0` only on a trusted network.
- **No live data** — everything operates on local files and the persisted
  `studio-state.json`; nothing is fetched at runtime (extraction and
  classification are fetch-free by invariant INV-008/INV-023).
