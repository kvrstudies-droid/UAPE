# Renderer baseline and evidence map — 2026-12-19 (Phase 1)

**Branch:** `arena/b2f3179e-uape` · **Base tip:** `1bb5316` (main) · **Probe date:** 2026-12-19
**Labels:** VERIFIED-ON-TIP = executed in this session against this checkout ·
RECORDED = from repository artifacts, not re-executed.

## 0. Scope Declaration (repo-governance skill; no Issue tracker available in-session)

- **In scope:** ADR-0013-AMENDMENT eligibility correction (done —
  `docs/adr-0013-amendment-eligibility-2026-12-19.md`); renderer registry + shared
  semantic IR + plugin mechanism; arena-first Typst dialects and sandboxed-Python
  dialects routed through the existing fallback/audit backbone; admission harness;
  packaging verification; this evidence map; final report. Exactly the mission brief's
  Phases 1–9 on branch `arena/b2f3179e-uape`.
- **Out of scope:** default-runtime dependency changes; contract (CWC/FA/LCC/VCC)
  changes; CI changes; font changes; promotions to stable-plugin without scorecard;
  PR #9 merge; any GPL/MPL admission.
- **User outcome:** maximum academic capability surface at zero budget with the
  default artifact unchanged and every claim evidence-backed.
- **Acceptance criteria:** existing suite byte-stable (321 passed baseline preserved);
  every new fence dialect schema-checked + audited + fail-degraded; registry
  machine-readable and consumed by dispatch; offline tests pass; release report
  separates eligible / admitted / shipped.

## 1. Baseline (VERIFIED-ON-TIP)

| Item | Value | Command |
|---|---|---|
| HEAD | `1bb5316` (branch `arena/b2f3179e-uape`) | `git rev-parse --short HEAD` |
| Working tree at baseline | clean | `git status` |
| Full suite (field env) | **321 passed, 1 skipped, 0 failed** (322 collected) | `PYTHONPATH=src:. .venv/bin/python -m pytest -q` |
| Skipped test | `tests/test_stage2_stem.py` bwrap control — **bwrap absent on this host** (CI provisions bubblewrap with `UAPE_REQUIRE_STRICT_TOOLS=1`) | `which bwrap` → empty |
| Suite before Typst package provisioning | 297 passed / 24 failed / 1 skipped — all 24 = `failed to download package (https://packages.typst.org/preview/mitex-0.2.8.tar.gz)` (egress blocked) | `/tmp/baseline_pytest.txt` |
| After offline provisioning (`scripts/provision_typst_packages.py`) | failures clear; wheel-install test needs the documented native env (`PKG_CONFIG_PATH`, `CPATH`, `LDFLAGS`, `LD_LIBRARY_PATH` per AGENTS.md gates) | `/tmp/baseline3_pytest.txt` |
| Environment | Debian bookworm; CPython 3.11.2; typst-py **0.15.2** wrapping **compiler 0.15.1**; matplotlib 3.11.2; numpy 2.4.6; pycairo 1.29.2 built against cairo 1.18.2 field prefix | `importlib.metadata` |

Historical counts in the MOP (318/317/1 @ `c181903`) remain RECORDED / NOT-REVERIFIED
at their source tip and are never presented as current-tip evidence (MOP A12).

## 2. Evidence map (claim → verified status → location → observed value → release impact)

| # | Claim | Verified status | File:line or command | Observed value | Release impact |
|---|---|---|---|---|---|
| V1 | Active renderer paths: `python-stem`, `fletcher` (LR DAG), `vega-lite` (bar subset) | VERIFIED-ON-TIP | `src/uape_layout/parsers/markdown_parser.py:406` (`python-stem`), `:417` (`fletcher`/`vega-lite`); `src/uape_layout/markdown_figures.py` | 3 active paths; suite green | default artifact keeps exactly these; no output change |
| V2 | Unsupported diagram languages fail closed (`CW-CTT-002`) | VERIFIED-ON-TIP | `markdown_parser.py:245` `_UNSUPPORTED_DIAGRAM_LANGUAGES`; `:423` raises `FigureSpecError` | mermaid/graphviz/dot/plantuml/d2/tikz/vega/diagram rejected | new dialects must be explicitly allowlisted (registry), never silently accepted |
| V3 | Proposed renderers (researched, not implemented) | VERIFIED-ON-TIP | `docs/adr-0013-stem-renderer-set.md` §1; `docs/adr-0013-cycle3-acceptance-package-v2.md` P2 | lilaq, schemdraw, rdkit, cnsplots, … "ADOPT-PENDING-PROBE"/DEFER/REJECT | eligibility ≠ admission; none in default runtime |
| V4 | Blocked renderers (licence) | VERIFIED-ON-TIP | registry probe 2026-12-19 (AMD-1 §1.1) | energy-dia GPL-3.0-or-later; bone MPL-2.0; typshade GPL-2.0; xenopict GPL-3.0; lcapy LGPL-2.1 | remain NOT ELIGIBLE; not in any profile |
| V5 | Typst imports (master template) | VERIFIED-ON-TIP | `master.typ:2-4` | `@preview/mitex:0.2.8`, `@preview/meander:0.4.6`, `@preview/wrap-it:0.1.1` (+ transitive `hy-dro-gen:0.1.1`; tests add `sheetwise:0.1.0`) | exact vendoring set |
| V6 | Vendored Typst package location + integrity | VERIFIED-ON-TIP | `vendor_typst_packages/` + `VENDOR-RECORD.json`; `scripts/provision_typst_packages.py verify` | 5 packages, per-file SHA-256, LICENSE files present; registry tip `fad4d991…d31b` (= ADR-0013 registry pin) | offline build; release manifest input |
| V7 | Runtime package locations | VERIFIED-ON-TIP | `tests/test_markdown_figures.py:27` (`vendored_packages/`), `~/.cache/typst/packages/preview/` (BUILD.md §6); namespace dir mandatory | provisioned 5/5 both locations | wheel/CI offline compiles |
| V8 | Font inventory | VERIFIED-ON-TIP | `fonts/manifest.json`; `uape_layout.font_assurance` | 4 vendored files (Noto Sans/Serif Telugu 2.005 variable, Tiro Telugu 1.53 ×2), OFL-1.1 only; figure Latin = matplotlib DejaVu | FA gate `font_assurance check` green in suite |
| V9 | Sandbox implementation | VERIFIED-ON-TIP | `src/uape_layout/stem_runner.py:59-70` (`SandboxEnvironmentError`, `SandboxPolicy` strict_bwrap/auto/restricted_subprocess; prlimit cpu/as/fsize; scrubbed env) | bwrap absent → strict mode **fails closed** (suite skips control); restricted_subprocess available | new python renderers must reuse this pipeline (rule 1/4) |
| V10 | AST guard | VERIFIED-ON-TIP | `src/uape_layout/ast_guard.py:50` `validate_stem_ast` | deny-list AST validation; defense-in-depth, **not** the security boundary | keep as-is |
| V11 | Cache implementation | VERIFIED-ON-TIP | `stem_runner.py:91` `compute_stem_cache_key` (schema+mpl+numpy+dpi+palette+code hashed); `:437-452` audit-on-hit, corrupt cache evicted | content-addressed, deterministic | pattern reused for plugin renderers |
| V12 | Audit implementation | VERIFIED-ON-TIP | `rendering_harness.py:135` `audit_svg`, `:221` `audit_png`, `:298` `audit_pdf_figures`; limits `:27` (4 MiB, 20k elements, depth 100) | rejects scripts/external refs/entities/blank output | every new renderer routes through these |
| V13 | Degraded marking + fallback | VERIFIED-ON-TIP | `rendering_harness.py:49-67` (policy/`should_degrade`/`figure_fallback_blocks`); `schema.py:91` `DiagnosticCalloutNode` | auto/strict/diagnostic; strict never degrades spec errors; fallback keeps caption + semantics | degraded is permanent (rule 9) |
| V14 | Stderr bounding | VERIFIED-ON-TIP | `markdown_parser.py:226-243` `_figure_failure` (`stderr_excerpt=str(error)[:600]`) | 600-char bound; no raw traceback to reader | applies to all dialects |
| V15 | Strict-mode behavior | VERIFIED-ON-TIP | `typst_renderer.py` (`figure_policy="strict"` default; `fail_on_warnings=True` — no `--strict` flag exists on the pin) | strict = fail closed on warnings/spec errors | never relaxed (rule 4) |
| V16 | Installed-wheel behavior | VERIFIED-ON-TIP | `tests/test_wheel_install.py` (PASS with documented native env; FAILS without — pycairo sdist needs `libcairo2-dev` class stack) | wheel bundles `master.typ` + fonts; clean-venv render outside checkout works | field env deviation recorded (BUILD.md §10.4) |
| V17 | PDF/A validation path | VERIFIED-ON-TIP | `typst_renderer.py:127-128` (`pdf_standards=["a-2u"]`); `qa_gate.py:106-112` veraPDF `--flavour 2u`, `tool_unavailable` fallback | veraPDF binary absent here → `tool_unavailable` (correct degradation); Typst a-2u path present | never claim PDF/A without verifier evidence |
| V18 | Gate / ADR status | VERIFIED-ON-TIP | `docs/adr-0013-amendment-eligibility-2026-12-19.md`; acceptance package P7 | ADR-0013 **ACCEPTED (eligibility correction only)**; P7 recorded 2026-12-19 | implementation authorized within recorded scope |
| V19 | CeTZ chain "is MIT" | **CONTRADICTED IN PART** | AMD-1 §1.1 (registry probe) | cetz/cetz-plot LGPL-3.0-or-later; energy-dia GPL-3.0-or-later; bone MPL-2.0; rest permissive | C-A1 correction; energy-dia/bone NOT eligible |
| V20 | "NumPy ≥2.1 removed libquadmath" | **CONTRADICTED** | AMD-1 §1.5 (`ldd` + wheel LICENSE.txt) | numpy 2.4.6 vendors `libquadmath…so.0.0.0`, LGPL-2.1-or-later | C-A2 correction; aggregation ruling recorded |
| V21 | RDKit 2026.9.x BSD-3 | VERIFIED-ON-TIP | `curl https://pypi.org/pypi/rdkit/2026.9.3/json` | BSD-3-Clause; wheel sha256 = register hash | ELIGIBLE |
| V22 | schemdraw 0.23 MIT pure-Python | VERIFIED-ON-TIP | `curl https://pypi.org/pypi/schemdraw/0.23/json` | MIT; `py3-none-any`; wheel sha256 = register hash | ELIGIBLE |

## 3. Distinguishments enforced throughout (mission Phase 1 wording)

- **source tree vs installed artifact** — V16 (wheel carries `share/uape_layout/`);
- **declared vs resolved version** — typst-py declares 0.15.2, compiler resolves 0.15.1
  (AGENTS.md corrections note); numpy declared ≥2.4.0, resolved 2.4.6 (V20);
- **Python package vs Typst package** — V5/V6 vs `pyproject.toml`;
- **compiler vs wrapper version** — 0.15.1 vs 0.15.2 (V18 environment row);
- **clean vs degraded result** — V13/V14 (degraded permanent, bounded diagnostics);
- **supported platform vs developer workstation** — CI = strict tools
  (`UAPE_REQUIRE_STRICT_TOOLS=1`); this host = no bwrap/veraPDF/java → skips and
  `tool_unavailable` are environment facts, not passes.
