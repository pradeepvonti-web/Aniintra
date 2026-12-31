# M0 threat model

Assets are synthetic care data, local keys, tenant scope and ledger integrity. Boundaries are browser to Next.js, API to database, and local file to importer.

| Threat | Current check | Release gap |
|---|---|---|
| Wrong animal or household | Token maps to household, object and role checks, composite keys, PostgreSQL policy tests | OIDC, invitation expiry, scoped export audit, non-owner DB runtime |
| Exposed credentials | Random local seed, key digests in DB, session storage, loopback-only development | Replace session storage with reviewed session handling and revocation. Use managed secrets and secure transport |
| Lost updates or retries | Create key, fingerprint, conditional completion, unique ledger | Durable receipts, full update conflicts and provider reconciliation |
| Imported content | Constrained fields, decimal conversion, all-or-nothing import, changed snapshot refusal | Enforce retention policy, secure review of conflicts and per-row reconciliation |
| Sensitive output | No-store responses and synthetic fixtures | Request and error redaction review, signed exports, audit, incident response testing |

Never share local keys. For a local leak stop services and discard the affected isolated fixture environment. Retain any evidence outside Git. No public deployment, cloud synchronization or live agent effects in this slice.
