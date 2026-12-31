# Aniintra delivery

Baseline: newly initialized GitHub repository. No inherited CI, deployment or customer data. Existing Vetora service remains unchanged. Evidence below is local and synthetic.

| Ticket | Dependency | Owner | Paths | State | Evidence | Next |
|---|---|---|---|---|---|---|
| M0.1 | Guide | Integration | Makefile, manifests, packages/contracts | verified-local | Locked bootstrap, API contract, Ruff, strict TS, Next build | Generate client and expand schema governance |
| M0.2 | M0.1 | Platform | docs, scripts, CI | review | Threat model, ADR, local browser harness | Verify hosted CI and dependency policy |
| M1.1 | M0.1 | Identity | services/api/store.py, tests/test_pg.py | verified-local | Isolated SQLite test and PostgreSQL 16 row policy exercised | OIDC, session revocation, caregiver invitations, audit |
| M1.2 | M1.1 | Experience | apps/web, services/api/main.py | verified-local | Browser sign-in, save, reload, delivery, export. API replay posts once | Full record editing, cap reconciliation, accessible mobile controls |
| M1.3 | M1.1 | Data | services/api/tools.py, tests/test_import.py | verified-local | Dry run, repeat import, duplicate rows, invalid amount rollback | Per-row mapping, restore and actual migration review |
| M2 | M1 data contracts | Data | data, infra | proposed | Transactional outbox references only | Define versioned event schemas, relay, Delta tests |

Do not treat this slice as production-ready. Local sign-in keys are fixtures. Live care, clinical decisions, cloud synchronization, reminders, orders, and billing remain off. TestClient may warn about the pending httpx transition. Evaluate migration before the next dependency refresh.
