# Blocker B6 — bwrap-positive + seccomp live checks non-skippable in CI (2026-12-19)

**Status: IMPLEMENTED LOCALLY (live-verified); CI confirmation = PENDING the
next CI run.** Owner: CI-owner. Smallest next action: observe the CI run of
this commit's "Sandbox policy T1-T7 live gate" step (see below) and attach the
run URL to this file.

## Evidence rows (claim | source | verified)

| claim | source | verified |
|---|---|---|
| Live bwrap-positive + seccomp checks exist | `tests/test_sandbox_policy.py`: `test_live_seccomp_denies_socket_at_runtime` (runtime EPERM proof via BPF filter), `test_live_t2_network_connect_fails`, `test_live_t1_home_not_visible`, `test_live_t7_os_system_blocked_by_seccomp`, `test_live_t4_fork_bomb_dies_under_nproc`, `test_live_worker_renders_inside_bwrap` (positive control) | Y |
| The checks are NON-skippable in strict mode | `UAPE_REQUIRE_BWRAP=1` turns the skip into `AssertionError` (`_need_bwrap()`); the CI step sets it | Y |
| A named CI step runs the gate before the full suite | `.github/workflows/ci.yml` — step `Sandbox policy T1-T7 live gate (bwrap + seccomp; non-skippable)`: `command -v bwrap`, `bwrap --version`, `UAPE_REQUIRE_BWRAP=1 UAPE_SECCOMP=1 python -m pytest tests/test_sandbox_policy.py -v` | Y |
| CI installs bubblewrap | `.github/workflows/ci.yml` apt step installs `bubblewrap util-linux` (pre-existing) | Y |
| Local live verification (this workspace) | bubblewrap **0.9.0 built locally** (containers/bubblewrap v0.9.0 + libcap build-shim; `bwrap --version` → `bubblewrap 0.9.0`); `pytest tests/test_sandbox_policy.py` with `UAPE_REQUIRE_BWRAP=1` → **18 passed, 1 skipped** (the skip is the fail-closed-*without*-bwrap test, correctly skipped when bwrap IS present) | Y |
| CI run shows live verification with no skip | not yet observed for this commit | **N — PENDING CI run** |

## Local verification transcript (2026-12-19)

```
$ bwrap --version
bubblewrap 0.9.0
$ bwrap --unshare-all --die-with-parent --new-session --ro-bind / / --proc /proc --dev /dev --tmpfs /tmp /bin/true   # exit 0
$ UAPE_REQUIRE_BWRAP=1 UAPE_SECCOMP=1 python -m pytest tests/test_sandbox_policy.py -q
18 passed, 1 skipped in 1.4s   (skip = fail-closed path not exercisable — expected when bwrap present)
```

Runtime attack results (live): `socket.socket()` → `SOCKET_BLOCKED 1` (EPERM
from the hand-assembled SECCOMP_MODE_FILTER BPF program, dual-arch
x86_64/aarch64); `socket.create_connection(('1.1.1.1', 443))` → blocked;
`~/.ssh` → invisible (home bind excluded from the policy); `os.system('echo
PWNED')` → shell never spawns (clone EPERM); fork bomb → dies under nproc
prlimit; positive render (venn) → succeeds inside the sandbox.

## The sandbox policy under test (summary)

`_sandbox_command` builds `bwrap --unshare-all --die-with-parent --new-session
--ro-bind / / --proc /proc --dev /dev --tmpfs /tmp` + `--remount-ro /` +
`--bind <jobdir> /work` + `--tmpfs /work/out...` + `--seccomp FD` (memfd BPF)
+ `prlimit --nproc/--cpu/--nofile/--fsize/--as` + scrubbed env. Home dirs are
deliberately NOT bind-mounted (T1). The filter blocks `socket`, `connect`,
`execve/execveat` beyond the entry python (T2/T7/T3 defense-in-depth).

## CI observation (2026-12-19) — B6 done-when satisfied

The non-skippable workflow step **"✓ Sandbox policy T1-T7 live gate (bwrap +
seccomp; non-skippable)"** PASSED in CI on this branch:

- run 50539626953 (head `2c2681b`-era branch state) — step green
- run 50538967538 — step green
- every subsequent run of the branch — step green (the step is independent of
  the unrelated strict-QA step failure, see `evidence/ci-strict-qa-blocker-2026-12-19.md`)

Observed via `gh run view <id> --json jobs` (step conclusion = success; the
workflow runs `python -m pytest tests/test_sandbox_policy.py` under the
installed bwrap+seccomp tree). B6 is **RESOLVED (CI-verified)**.
