# Delivery board

Scope is local development with fictional records. No live Vetora changes, deployment or real customer migration.

| Ticket | Dependency | Owner | Paths | State | Evidence | Next |
|---|---|---|---|---|---|---|
| M0 | Guide | Platform | Makefile, .github | verified-local | Locked build, OpenAPI drift, lint, TypeScript | Dependency and license review |
| M1.1 | M0 | Identity | services/api, tests/test_family.py, tests/test_pg.py | verified-local | New accounts, scoped invitations, expiry, session revocation, signed token verification, denial audit and PostgreSQL isolation | Hosted identity and key rotation |
| M1.2 | M1.1 | Experience | apps/web, scripts/browser.py | verified-local | Profile and task edits, calendar, budget, reload, $48 delivery and JSON export in Chromium. API conflict and exact ledger replay tests | Accessibility review and broader device coverage |
| M1.3 | M1.1 | Migration | services/api/tools.py, tests/test_import.py | verified-local | Stable row mapping, duplicate rows, bad amount rollback, SQLite backup and restore plus repeat import | Review real source versions, mismatch resolution and supervised cutover |
| M2.1 | M1 | Data | data/aniintra/src, tests/test_lake.py | verified-local | Outbox to checksummed files, local Delta refresh, corrections, conflicts, replay and suppression | Managed incremental ingestion, quarantine storage and erasure |
| M2.2 | M2.1 | Platform | infra/dev, data/aniintra/databricks.yml | building | Terraform init and fmt, local HCL and YAML parsing, synthetic job source | Validate with authorized Azure and Databricks dev identities, test grants, withdrawal, restore and reconcile |

Run make bootstrap, make smoke, make lake-demo and make integration with a dedicated PostgreSQL ani_ci database as described in README. See the data runbook for deployment boundaries. Do not enable research, real clinical care, billing or external orders.
