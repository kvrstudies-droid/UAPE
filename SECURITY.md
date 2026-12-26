# Security Policy (`SECURITY.md`)

## Supported Versions
| Version | Supported |
|---|---|
| `main` / latest tagged release | Yes |
| Older tags | No (upgrade to latest release) |

## Reporting a Vulnerability (Private)
Do **not** open a public issue for security vulnerabilities or leaked secrets.
- **Public GitHub repo:** Use **Security → Advisories → Report a vulnerability** (GitHub Private Vulnerability Reporting — free on public repos).
- **Private repo / fallback:** Contact the repository Owner directly through a private channel.

Include: affected file/commit, reproduction steps, impact, and suggested mitigation (if known).

## Response Expectations (Zero-Budget / Volunteer)
- Best-effort acknowledgement within **7 days** (not an enterprise SLA).
- Verified secret leaks are rotated/revoked **immediately** before history cleanup.

## 3-Class AI Data Wall & Secret Rules
| Data Class | Examples | Allowed Tool Archetypes |
|---|---|---|
| **`GREEN`** | Public OSS code, synthetic fixtures, public docs | Any (`A1`–`A5`) |
| **`YELLOW`** | Unpublished product plans, private repo drafts | `A1`, `A2`, or `A5` only (or verified zero-retention endpoints); **never** `A3`/`A4` anonymous/public chats |
| **`RED`** | `.env` files, API keys, tokens, private keys, personal/user data | **NEVER** paste, print, commit, or transmit to **any** external AI endpoint |

- Deleting a chat does **not** undo third-party provider logging. Always rotate any exposed credential.
- See `PROVIDER-APPENDIX.md` for dated retention/privacy notes on specific free providers.

## Privacy & Regulatory Awareness Note (India DPDP Act 2023)
If your software collects, stores, or processes personal data of individuals in India, review obligations under India's **Digital Personal Data Protection Act, 2023** (consent, purpose limitation, security safeguards, breach notification, and retention limits) **before launch**. This note is engineering awareness only — **not legal advice**.
