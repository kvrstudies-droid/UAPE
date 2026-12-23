# Stack, Pairing & Economics Matrix — `<TASK-ID / ADR-NNNN>`

> *Optional Tier 2–3 template — not required for Tier 0–1 tasks.*

- **Status:** `Draft` | `Ratified` | `Superseded`
- **Official-doc ledger link:** `<link to pre-code-gate-template.md / citations>`
- **Approved budget cap:** `$0/month` (default) | `<Owner-approved cap>`

## 1. Candidate Comparison (4 Mandatory Axes)
| Option (exact versions) | Adoptability | Suitability | Sustainability | Scalability | SPDX License / Root `LICENSE` |
|---|---|---|---|---|---|
| **Option A:** `<stack>` | `<score/note>` | `<score/note>` | `<score/note>` | `<score/note>` | `<SPDX / Yes\|No>` |
| **Option B:** `<stack>` | `<score/note>` | `<score/note>` | `<score/note>` | `<score/note>` | `<SPDX / Yes\|No>` |
| **Option C:** `<stack>` | `<score/note>` | `<score/note>` | `<score/note>` | `<score/note>` | `<SPDX / Yes\|No>` |

## 2. Pairing Rationale (What Pairs With What & Why)
- **Chosen pairing:** `<component A + component B + protocol C>`
- **Why this pair fits together:** `<serialization/IPC savings, shared runtime, single deploy unit, failure isolation, operability>`

## 3. Compute, Speed, Memory & Cost Budget
| Dimension | Target / Ceiling | Measurement Method |
|---|---|---|
| Latency / Throughput / Build Time | `<p50/p95/p99 or N/A>` | `<benchmark/test>` |
| Peak RAM / Disk / CPU / GPU | `<ceiling>` | `<profiler/monitor>` |
| Inference Context / KV / Token Budget | `<ceiling or N/A>` | `<usage log>` |
| Infra / API / Storage Cost Curve | `<$0 or estimate @ 1x / 10x>` | `<quota/billing check>` |
| Efficiency Techniques Applied | `<caching, batching, indexing, streaming, local routing, precompute>` | `<design ref>` |

## 4. Rejected Alternatives & Reconsideration Trigger
- **Rejected:** `<Option X — concrete reason lost>`
- **Reconsideration trigger:** `<observable metric, scale threshold, or breaking release that reopens this decision>`
