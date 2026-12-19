# Cairo/Pycairo prerequisite proposal — deferred trigger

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
