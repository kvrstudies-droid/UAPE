#!/usr/bin/env python3
"""Inert Cycle 2 probe gate. No probe implementation is invoked by this script."""

from __future__ import annotations

from pathlib import Path

BANNER = "ADR-0013 PROPOSED — execution blocked until acceptance recorded"
APPROVAL_RECORD = "Decision: **Accept probe authorization only**"
PACKAGE = Path(__file__).resolve().parents[1] / "docs" / "adr-0013-cycle2-acceptance-package.md"


def main() -> int:
    # The runner is intentionally inert in this cycle. Before approval, emit the
    # required gate banner; after probe authorization, report that the stub has no
    # execution implementation. Neither branch invokes a probe or touches assets.
    approved = PACKAGE.exists() and APPROVAL_RECORD in PACKAGE.read_text(encoding="utf-8")
    if approved:
        print("Probe authorization recorded; runner is inert and has no execution implementation.")
        print("Renderer implementation gate remains CLOSED pending probe review and separate approval.")
    else:
        print(BANNER)
        print("No probes execute while ADR-0013 acceptance is unrecorded.")
    print("No packages downloaded; no fixtures executed; no renderer invoked.")
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
