# Shipment Manifest — `<Release / Version / Task>`

> *Optional Tier 2–3 template — not required for Tier 0–1 tasks.*

- **Release / Version:** `<vX.Y.Z>` · **Commit SHA:** `<sha>` · **Risk Tier:** `Tier 2 | Tier 3 | HOTFIX`
- **Owner sign-off:** `<handle>` · **Date:** `<YYYY-MM-DD>`

## 1. Reproducible Build & Supply-Chain Provenance (`L6B`)
- Clean-env build command & exit code: `<command>` → exit `0`
- Container/binary digest / checksums: `<sha256 or N/A>`
- **SLSA `v1.2` provenance target** (`https://slsa.dev/spec/v1.2/`): `N/A | L1 | L2 | L3` (`<attestation link>`)
- SBOM & SPDX license bundle path: `<path or N/A>`
- CI workflow least-privilege & full 40-char SHA pins verified: `Yes | No`

## 2. Config, Secrets & Migration Safety
- `.env.example` updated (non-secret placeholders only): `Yes | N/A`
- Secret scan (`gitleaks`) & CVE scan (`osv-scanner`) exit codes: `<codes>`
- Pre-migration backup verified: `Yes | N/A`
- Migration order (expand → backfill → verify → switch → contract): `<summary or N/A>`

## 3. Rollback Runbook (Tested)
- Abort / stop criteria: `<observable metric/error threshold>`
- Exact rollback steps (tested in non-prod): `<commands>`
- Irreversible effects (data mutations not undone by reverting code): `none` | `<details>`

## 4. Telemetry, Evals & Learning Loop (`L6A`/`L6C`)
- Telemetry contract: `<link to ops-telemetry-template.yaml or summary>`
- Eval regression suite / baseline receipt: `<command, dataset version, pass rate, or N/A>`
- `CHANGELOG.md` & operator `README.md` updated: `Yes | N/A`
- Post-ship feedback / incident owner: `<handle>`
