# ADR 001 · Local pilot boundary

Use Next.js, FastAPI, SQLAlchemy and a revisioned initial schema. SQLite is the zero-service developer profile. PostgreSQL adds FORCE ROW LEVEL SECURITY for tenant tables. Authentication finds a fixture account by token digest before setting transaction scope. Do not deploy this fixture identity model. Move fully to production identity and a separate non-owner runtime role before admitting users.

An event completion compare-and-swap and the ledger's tenant/event primary key prevent duplicate postings. The same database transaction inserts an outbox reference. There is no external consumer yet. Expense month follows the event date, not payment settlement. Dates and caps are per pet in this slice. Pilot imports reject changed snapshots for review.

Next steps include explicit Alembic upgrades, audited role management, a generated TypeScript client, supervised outbox relay, independent environment configuration and restore rehearsals. Never point the build at hosted Vetora. Leave the demo and customer records separate.
