# Cairo/Pycairo prerequisite proposal — deferred trigger

> **PROVENANCE NOTE — 2026-12-19 (Cycle 3; documentation-only replication per delta D-5 mitigation).** This file is copied verbatim from `docs/adr-0013-cairo-prerequisite-proposal.md` at branch `arena/2baf828d-uape` commit `b59da1781c967e188c885c2d9f391ef0973aba47`, which already includes the Cycle-3 addendum (§ Cycle-3 addendum below). The companion record is the Cairo Disposition Appendix (`docs/adr-0013-cairo-disposition-appendix.md`, main). Original text preserved unchanged below this note. Gate remains CLOSED; this copy authorizes nothing.

**Status:** PROPOSED for local development only; CI trigger exercised successfully on 2026-12-19. This is not a dependency decision.
**Observed local blocker (2026-12-19):** no Cairo headers, `pkg-config`, Python development headers, or importable `cairo` module in the restricted sandbox. `sudo -n apt-get update` completed with all Debian bookworm endpoints unreachable. The isolated baseline collection consequently failed on two imports. See `evidence/adr-0013/logs/cycle2-full-baseline-attempt.txt`.
**Trigger evidence:** GitHub Actions run `50479641791` on implementation commit `dc4006fa64b35447956df1ecaa5e767da1c467e2` passed the Linux tools / Python dependencies install and the full six-stage strict verification workflow, demonstrating Cairo/Pycairo prerequisites can be supplied by the approved CI runner. This does not retroactively constitute a pre-change baseline run on base commit `46f5177dee23033a7c205abdb84aac334e178cf4`.

## Trigger

Resume this item when either:

1. a permitted build runner can provision `libcairo2-dev`, `pkg-config`, `python3-dev`, and the pinned `pycairo==1.29.2` from its approved Debian/PyPI mirror; or
2. the documented no-root topology-C recipe in `BUILD.md` §10.4 can provision the pinned Cairo source build and Python headers with recorded source hashes/provenance.

Then, in a fresh isolated environment from exact commit/tree identity:

1. capture apt/mirror or local-toolchain provenance and versions;
2. build/import Pycairo and confirm `cairo.cairo_version_string()`;
3. run `pytest --collect-only -q`, then the full test suite and documented BUILD.md gates;
4. capture all commands, output, source hashes and results under `evidence/adr-0013/`;
5. mark the exact-tip baseline VERIFIED only if every required gate passes. A successful module import alone does not clear the baseline.

Do not add an alternate Cairo binding, vendor native Cairo artifacts, loosen the project’s Pycairo pin, or treat the existing dependency as optional without a separate reviewed decision. This proposal does not block the owner-authorized lilaq/Schemdraw/RDKit opt-in development now that the owner explicitly overrode the baseline prerequisite for that bounded work. It remains a hard gate for release/deployment claims.

## Cycle-3 addendum — 2026-12-19 (auxiliary-environment trigger exercise; dated, visible, additive — the original text above is preserved unchanged)

On 2026-12-19, in the AI-assisted auxiliary sandbox (NOT the approved runner): Cairo C library **1.18.4** present; `pkg-config` present and resolving; **pycairo 1.29.0 importable** (`cairo.cairo_version_string()` = 1.18.4) — inside the project range `>=1.27.0,<2.0.0` (`pyproject.toml`) while NOT matching the CI pin `==1.29.2`; Python 3.12.16; a `pip install --dry-run` resolution of the project dependency set (including pycairo) succeeded. Pycairo upstream latest is 1.29.2 (released 2026-10-04; Windows wheels bundle cairo 1.18.6) per delta D-7 of the Cycle-3 delta list.

These facts are recorded as delta D-8 in `docs/adr-0013-cycle3-audit-delta-list.md` (main) and are cross-referenced by the Cairo Disposition Appendix (`docs/adr-0013-cairo-disposition-appendix.md`, main). Limits, stated without overclaim: the auxiliary sandbox is not the repository's recorded environment (Python 3.11.2 target); the private repository could not be cloned there (no credentials), so no full-suite baseline was collected; neither trigger condition above is satisfied by this observation — condition 1 remains satisfiable only by runner-side evidence, of which GitHub Actions run `50479641791` is the strongest provisioning evidence of record. Per the trigger protocol above, the exact-tip VERIFIED-ON-TIP baseline still requires the approved runner; a successful module import alone does not clear the baseline.