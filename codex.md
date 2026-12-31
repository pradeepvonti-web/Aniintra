# Aniintra | Engineering instructions for Codex and the delivery team

**File:** `codex.md` · **Design baseline:** v1.0, 31 December 2026 · **Status:** implementation specification, not evidence of deployment.

> Every animal has a story. We're learning to understand it.

## 0. Read this before writing code

Build the product. Do not stop at a roadmap, marketing site, chatbot, scaffold, or mocked checkout. Deliver small working increments, then run and document the tests. Treat production readiness as a claim requiring evidence. Use the [product design PDF](./Aniintra-Product-Design.pdf) if present. This brief contains the operative requirements so that agents can work without the PDF.

**Bootstrap prompt for the first agent**

> Read codex.md in full and follow repository instructions. Inspect the checkout, identify working software and gaps, then implement M0 and the first vertical slice of M1. Run the local acceptance suite and leave a reproducible handoff. Continue with the next unblocked milestone in scope. Use synthetic data and sandbox providers. Do not touch live accounts, send messages, charge money or deploy production without authorization.

Codex normally discovers [AGENTS.md](https://developers.openai.com/codex/guides/agents-md/). Keep this requested filename. When setting up the repository, add the following small block to the existing root AGENTS.md without replacing its instructions, or create that file if absent. Start a fresh session to check discovery.

```md
## Aniintra delivery
Before planning or editing, open and read the entire repository-root codex.md.
Follow applicable nested instructions. Consult docs/delivery/status.md for progress.
Report the milestone, changed paths, tests actually run and outstanding release gates.
Never run live transactions or expose private animal records in examples.
```

Follow higher-priority instructions, the owner's latest requirements and applicable repository rules. Preserve unrelated changes. If the assigned repo is ambiguous, clarify the target before modifying it. Never create a second product repo just because the original Site checkout is absent.

### Working agreements for build agents

1. Inspect git status, manifests, architecture, CI, migrations, integration credentials **by name only**, and tests. Record a baseline of pass, fail and unavailable. Never log secret values.
2. Create a delivery board in `docs/delivery/status.md`. Each row has ticket, dependency, owner, paths, state, test evidence and next action. States: proposed, building, blocked, review, verified-local, verified-staging, released. One owner per shared contract or migration. Use isolated branches/worktrees if parallel work is authorized.
3. Start with a failing acceptance test. Implement migration, API, policy, UI, analytics and tests together for each slice. Add realistic empty, loading, stale, denied, error, retry and success states. No dead buttons or fabricated success.
4. If credentials, suppliers or a clinical decision are missing, implement the interface, deterministic fake, contract test and disabled live mode. Continue independent work. Record the exact missing dependency. Do not buy accounts, fabricate endpoints, silently switch vendors or mislabel fakes.
5. Commit only when authorized by the project workflow. Preserve migration history. Provide a diff summary, verification output, remaining risks and rollback instructions. Never change production data to make tests pass.

## 1. Product scope and invariant decisions

US pilot for dog and cat households. A family opens Today and sees what each animal needs, why, who is responsible, what it costs, and which actions need approval. A veterinary professional controls clinical decisions. A pet profile is a longitudinal record, distinct from an authenticated user. Model other species now but enable clinical workflows only for validated species and supported regions.

| Surface | Deliverable | Initial boundary |
|---|---|---|
| Aniintra Pets, Care and AI | Web and mobile household app, multi-pet profiles, daily plan, chat, records, appointments, reminders, caregiver delegation | Verify every suggested action against source records |
| Nutrition, Box and Protect | Track confirmed diet, quantities, refills, opt-in boxes, policy documents, claims and settlements | No diet substitution, dosage calculation or coverage promises |
| Discover and Market | Exa search, verified samples, partner checkout, full-size reorders, returns | One authorized supplier first. Public offers link out |
| Clinical | Clinic inbox, selected visit brief, request clarification, response, referral and renewal status | No automatic treatment or prescribing |
| Partners and Operations | Campaigns, stock, shipping, reconciliation, exception review, incident controls | No paid influence over clinical content |
| Sense and Labs | Comparable observations, wearables, optional studies, validation workbench | Experimental measurements remain outside clinical decisions |
| Farm and Enterprise | Organizations, sites, groups, staff, aggregate analytics and governed APIs | Separate deployments and rights where required. No assumed Zoetis relationship |

**Brand.** Lowercase aniintra. Approved orange animal crest over the first a, orange ii, pearl white lettering on midnight navy. Tokens #FF7417, #071322 and #FFFFFF. Preserve the two separate letters. Obtain the approved artwork from the owner’s assets. Do not redraw it, imply trademark clearance or replace the private prototype without authorization. Use accessible contrasts, visible focus and text labels independent of color.

**Membership hypothesis.** Free records and sample directory. Test Care at USD 29/month for coordination, reminders, claims preparation and summaries. Separate charges for clinical visits, medicines, testing, boxes, products and shipping. Implement entitlements and pricing configuration, receipts, renewal terms, cancellation, failed billing, grace period and recovery. A sample claim never creates a subscription. A household spending cap is optional, independent of the company’s development budget.

## 2. Establish the baseline and migrate Vetora

The private [workspace](https://vetora-morning-walk-271.coatedcashew5.chatgpt.site/) and [demo](https://vetora-morning-walk-271.coatedcashew5.chatgpt.site/demo) are different. The workspace uses a Cloudflare Worker, D1 and one revisioned household JSON payload. Its agents are rule-based views. The demo simulates Max, sample orders and research. It must never seed real history. No live model, supplier, billing, Databricks or clinic integration may be inferred from the UI.

- If assigned the existing Site, use its authorized source workflow. For a separate production repository, leave the Site running and provide an export importer. Support both the single-pet JSON export and an authorized whole-household snapshot with `rev` and `pets[]`. Never crawl the private URL.
- Fixture shape below. Validate fields, preserve original record order, map the original date in household local time and retain source revisions. The legacy limit of zero means no cap. Monetary inputs are decimal dollars. Convert to integer cents using decimal arithmetic. Negative or ambiguous values go to review.
- Give each import a manifest and target household selected by a verified owner. Map legacy pets and row ordinals to stable target IDs in an import ledger. Detect repeated snapshots by content digest and source identity. Do not merge animals based on a name or collapse identical expenses. Manually resolve reordered or conflicting revisions.
- Dry-run first. Report per-pet counts, category counts, planned/completed totals, pending claims, invalid rows and duplicates. Checksum the restricted source and reconcile row by row. Require owner review of mismatches. For approved cutover, take a restorable snapshot, freeze legacy writes briefly, import final changes and test both reads and exports. Keep rollback mapping and a post-cutover change log. Never delete the original as part of migration.

```json
{"rev":2,"pets":[{"name":"Max","species":"Dog","breed":"Golden retriever","age":7,"limit":300,"records":[{"type":"Food refill","date":"2027-01-08","note":"Usual bag","cost":48,"done":false}]}]}
```

## 3. Reference implementation and ownership

Prefer an existing compatible stack. For a greenfield build create this monorepo. Start with a modular FastAPI backend and separate workers. Keep domain boundaries testable without creating forty services.

```text
apps/web/                  Next.js family web app and authenticated role portals
apps/mobile/               Expo / React Native for iOS and Android
services/api/              FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL
services/agents/           LangGraph graphs, model adapters, prompts, evaluations
services/workflows/        Temporal workflows, activities, reconciliation jobs
services/connectors/       Exa, clinic, pharmacy, shipping, commerce, billing
packages/contracts/        OpenAPI, JSON Schema, generated TS client, event registry
packages/ui/               Tokens, accessible components, shared copy and icons
data/aniintra/             databricks.yml, resources/, src/, sql/, tests/, fixtures/
research/                  Protocols, offline experiments, model and dataset cards
infra/                     Terraform modules and dev/staging/prod roots
tests/                     Synthetic household, commerce, privacy and recovery suites
docs/                      ADRs, runbooks, delivery board, threat model, licenses
```

| Build owner | Owns | Handoff |
|---|---|---|
| Integration lead | M0, contracts, architecture decisions, release sequence | Versioned schemas, dependency board, integration CI |
| Identity and records | Tenancy, migration, audit, consent and APIs | Two isolated households and verified restore |
| Experience | Web, mobile, portals and accessibility | Browser and mobile tests against generated clients |
| Agent engineering | Routing, extraction, evidence and model evaluations | Typed drafts without execution credentials |
| Workflow and commerce | Approvals, provider adapters, payments and shipping | Repeat-safe sandbox orders and refund evidence |
| Data engineering | Outbox ingestion, Delta, Unity Catalog, quality, MLflow | Reconciled data products, lineage and deletion tests |
| Clinical and research engineering | Review UI and study datasets | Explicit clinical sign-off from a human reviewer |
| Platform and QA | Infrastructure, reliability, security and release suite | Staging evidence and rollback rehearsal |

Use pnpm workspaces, a Python lockfile managed by uv, pinned runtimes and container digests where compatible. Generate clients from OpenAPI. A contract change includes example payloads, backward compatibility tests and consumer updates. Store decisions under `docs/adr/`. Source of truth: PostgreSQL for operational commitments, partner receipts for external status, Databricks for historical analytics. Never authorize a transaction using a stale analytical projection.

## 4. Open-source adoption register

These are candidates, not installed dependencies. At selection time inspect the exact revision, subpackages, data and weights, maintenance, tests and license files. Record upstream URL, commit or version, purpose, attribution, modifications, transitive dependencies, disposition and replacement in `docs/third-party.md`. Produce lockfiles, SBOM, third-party notices and a model license register. Resolve unknown rights before shipping affected code. Use a small proof of fit rather than importing an entire self-hosted application.

| Component and upstream | Intended use and acceptance check |
|---|---|
| [EinVault](https://github.com/davefatkin/EinVault) · MIT | Map supplies, caregiver access and activity history. Test one dated food bag and one dose log. Reuse isolated modules only after the tenancy review. |
| [PetHealth](https://github.com/chmedinap/pethealth) · MIT | Inspect medical record exports, lab history and calendar formats. Round-trip synthetic visits. Keep the self-hosted app off the public internet. |
| [OpenVetra](https://github.com/Soulstone-Health-LLC/openvetra) · AGPL-3.0 | Evaluate clinical workflows with synthetic records. Keep out of proprietary builds pending licensing review. A separate process alone does not resolve licensing questions. |
| [Medusa](https://github.com/medusajs/medusa) · MIT core | Catalog, pricing and carts behind a commerce adapter. Exclude separately licensed enterprise packages unless authorized. Implement supplier splitting and reconciliation explicitly. |
| [LangGraph](https://github.com/langchain-ai/langgraph) and [Temporal](https://github.com/temporalio/temporal) · MIT projects | Graph produces the draft. Temporal owns durable waits and retries. Prove worker restart does not trigger a second order. |
| [Docling](https://github.com/docling-project/docling) · MIT code | Isolated document extraction with page references. Test unreadable scans and malicious embedded instructions. Check licenses for each underlying model. |
| [Exa Python SDK](https://github.com/exa-labs/exa-py) · MIT client | Hosted service needs an account, quota and key. Test with local search fixtures first. |
| [SLEAP](https://github.com/talmolab/sleap) · BSD-3-Clause-Clear | Offline pose tracking experiments with rights-cleared media. Validate animal-level holdout splits. Review model and patent rights independently. |
| [DeepLabCut](https://github.com/DeepLabCut/DeepLabCut) | Optional comparison only. Upstream distinguishes library terms from research-only SuperAnimal models. Exclude restricted weights from commercial paths. |
| [Delta Lake](https://github.com/delta-io/delta), [MLflow](https://github.com/mlflow/mlflow) | Local Delta transformations and experiment tests. Databricks platform features require separate cloud configuration. |
| [Qdrant](https://github.com/qdrant/qdrant), [Neo4j](https://github.com/neo4j/neo4j) | Optional retrieval and relationships. First prove value beyond scoped SQL. Review edition terms. Test deletion and tenant isolation before enabling either. |

Keep Aniintra’s proprietary work in the consent and policy engine, cross-provider workflows, study protocols, evaluation data with appropriate rights, outcome models and user experience.

## 5. Operational data contract

All tenant-owned records carry `tenant_id`, opaque ID, integer version, created/updated timestamps and provenance. Use composite tenant foreign keys, UTC instants plus local date and IANA zone for schedules. Represent unknown separately from zero. Use fixed-point amounts or currency minor units with ISO code. Pilot accepts USD only.

| Entity group | Minimum fields and rules |
|---|---|
| tenant, principal, membership, invitation | Tenant kind, verified subject, role, permitted animals, expiry, revocation. Bind acceptance to the intended user. |
| animal, profile_revision, care_goal | Species, breed, name, birth date or estimated age with as-of date, preferences, source, measurable family goal. Preserve approximate ages. |
| site, animal_group, group_membership | Organization, site, herd/flock/cohort, species, valid-from/to, membership counts and individual links when known. Distinguish counts from identified animals. |
| care_event, observation, source_document | Animal, type, occurred/due date, status, units, context, value, note, source page, confidence and verification. Corrections supersede history. |
| inventory_lot, usage, reminder | Product, quantity, unit, received date, confirmed usage, schedule, timezone, channel, opt-in, delivery key. Keep lot/expiry where supplied. |
| claim, claim_document, ledger_entry | Policy reference, invoice, missing evidence, settlement receipt, amount and category. Replace matched reserves with actual charges. |
| consent_grant, disclosure, access_log | Grantor, recipient, purpose, animal, field/record scope, effective time, expiry, policy version, revocation, disclosure receipt. |
| campaign, offer, quote, household_claim | Brand, SKU, terms, allowed geography, limit, verification time, stock, expiry, fees, sponsorship and canonical source. Enforce caps under concurrency. |
| plan, action, approval, attempt | Snapshot version, exact proposed payload, total, digest, actor, permitted recipient, expiry, correlation ID, state and external reference. |
| order, supplier_order, payment, shipment, refund | Parent and supplier line IDs, priced quantities, authorized amount, captures, events, fulfilled units and refund ledger. Unique provider event IDs. |
| model_run, evidence_link, outbox, inbox | Prompt/model/tool versions, source spans, redacted trace, immutable event ID, aggregate revision and delivery status. No raw chain of thought. |

**Authorization.** Verify identity through OIDC. Derive scope on the server from active membership, not a user-supplied tenant ID. Apply endpoint policy and [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) with a non-owner role, transaction-local tenant context and default deny. Test connection pool reuse. Distinguish platform operators from clinic staff. Deny implicit access by object key, signed URL, search index, export, notification, model history or background job.

- Owner manages permissions, budget and approvals. Delegate only named animals and capabilities. Sitters have time-limited checklists and activity logging, no finance, ordering or research.
- A clinic can read a selected, versioned packet only during the grant and post its own response. Record recipients and disclosures. Revocation invalidates future access, outstanding jobs and links.
- Suppliers receive only approved contact and fulfillment fields for their order. Sponsors see permitted aggregate campaign metrics. Researchers use coded IDs in a separate workspace with no access to the linking key.
- Privileged support requires a reason, narrow scope, expiry and audit. Protect files with short-lived authorized access, encrypted storage, malware scanning and content limits. Never store raw card data. Define retention by class before ingestion. Handle correction, export and deletion through all derived stores, caches and restores.

## 6. Interfaces and workflows

Use `/v1`, strict request models, request IDs, cursor pagination, stable error codes and conditional writes using entity versions. Return validation errors by field. A stale edit returns conflict and preserves the user's draft. Support idempotency keys on creates and external actions. Redact payloads in logs. Document actor, scope and error examples per endpoint.

| Route family | Required behavior |
|---|---|
| POST /households, /invites, /pets and GET/PATCH /pets/{id} | Create, authorize, invite, edit and export. Verify invite expiry and role reduction. |
| GET /pets/{id}/today and POST /pets/{id}/events | Return overdue and upcoming local dates, verified observations, plans, costs and data age. A new record updates the timeline without reloading. |
| POST /documents and /documents/{id}/confirm | Receive authorized uploads, quarantine, parse asynchronously, show evidence beside fields and require confirmation of uncertain values. |
| POST /plans and GET /plans/{id} | Return itemized costs, proposed actions, conflicts, exclusions and evidence. All changes recalculate server-side. |
| POST /actions, /actions/{id}/approve, /actions/{id}/reject and GET /actions/{id} | Separate draft, approval and execution. Show a human-readable decision record, including changed and expired proposals. |
| POST /grants, /grants/{id}/revoke, /clinic/briefs and /clinic/responses | Owner chooses recipient, fields and expiry. Clinician can request context or mark evidence inconclusive. |
| GET /offers, POST /quotes and GET /orders/{id} | Include shipping, inventory freshness, partner eligibility and status by supplier. Checkout executes through approved actions only. |
| POST /claims, /observations, /research/enrollments and /research/withdrawals | Track distinct scopes and outcomes. Consent withdrawal must not disable personal care. |
| POST /partners/campaigns, /webhooks/{provider}, GET /ops/exceptions | Enforce partner ownership. Verify webhook signatures before durable enqueue. Operators reconcile uncertain outcomes without changing the original approval. |

### Transaction protocol

```json
{
  "kind": "supplier_order",
  "pet_id": "pet_max_fixture",
  "version": 3,
  "supplier_id": "sandbox_cedar",
  "quote_id": "q_17",
  "lines": [{"sku":"sample_75g","quantity":1,"unit_cents":0}],
  "currency": "USD",
  "shipping_cents": 395,
  "tax_cents": 0,
  "total_cents": 395,
  "delivery_address_ref": "addr_fixture_v2",
  "recurring": false,
  "expires_at": "2027-01-08T17:00:00Z",
  "evidence": ["offer_17_v4"]
}
```

Use a frozen pre-expiry clock for this fixture. The server computes a canonical digest from every material field, including destination, recipient, terms and version. Never trust totals, actor identity or approval markers from the model.

1. Persist `DRAFT → IN_REVIEW`. Show exact item, recipient, data sharing, totals, frequency and expiry. Support edit, reject and cancel. A changed proposal creates a new revision.
2. On approval, recheck ownership, role, policy, consent, restrictions, cap, quote, availability and expiry. Lock relevant budget and campaign counters. Compare the exact revision. Persist `AUTHORIZED`, approval evidence and the outbox event atomically. Plan consent cannot authorize messages, orders, payments or research.
3. Worker revalidates before dispatch. If invalidated, release unused holds and require review. Use stable provider keys per action revision, supplier and operation. Record `SUBMITTING` before I/O. Never hold a database transaction across an external call.
4. Transition to `SUBMITTED` on acknowledgement and `CONFIRMED` only on verified receipt. A timeout after dispatch becomes `UNKNOWN`. Query the original key or reference and process verified webhooks. Do not issue another order to resolve uncertainty. If the partner lacks safe reconciliation, stop for manual review.
5. Keep dispatch, capture, shipment and delivery separate. Advance inventory only once for actually received units. Handle partial shipment, partial failure, released holds, refunds and returns per supplier. Never mark an entire cart delivered on one receipt. Verify [Stripe webhooks](https://docs.stripe.com/webhooks) on raw bytes. Deduplicate callbacks and handle out-of-order updates.
6. Journal every transition with actor, policy version, before/after state, timestamp, reason code and trace ID. Use bounded retries for safe reads, a dead-letter queue and operator ownership for exhausted retries.

## 7. AI runtime and the 40 logical responsibilities

Implement the eight pilot roles first. The 40 capabilities below are independently testable responsibilities within those roles. Share infrastructure. Use deterministic logic for calculations, filtering and authorization. Clinical judgment remains with qualified veterinary professionals.

| Role | Five capabilities | Required outcome |
|---|---|---|
| Concierge | Intake, household delegation, preferences, planning, spending | Prioritized and editable plan with source and cost |
| Care calendar | Record extraction, timeline, conflicts, appointments, reminders | Confirmed dates or a precise question |
| Pharmacy | Prescription indexing, renewal window, request draft, authorization status, fulfillment tracking | No diagnosis, dose calculation, substitution or unsupervised prescription |
| Nutrition and stock | Food inventory, unit conversion, usage history, depletion forecast, box selection | Reorder existing goods or request a stock check |
| Insurance | Policy indexing, invoice extraction, gap detection, packet draft, settlement reconciliation | Distinguish claim submission from reimbursement |
| Activity | Observation capture, context matching, baseline calculation, change summary, clinic brief | Report uncertainty and missing outcomes |
| Discovery | Exa query, offer parsing, source verification, eligibility, campaign labeling | Verified offers or explicit unknowns |
| Procurement | Quote, supplier split, approval preparation, shipment tracking, refund reconciliation | Confirmed receipts or named exceptions |

### Graph design

- Graph nodes: authenticate → resolve animal → classify request → fetch scoped evidence → fan out read-only tasks → reconcile conflicts → deterministic validation → compose draft → persist → wait for the user. Resume with a new permission check. Keep Temporal workflow code deterministic. Execute model calls, clock-sensitive lookups and network I/O inside activities.
- Provide a provider-neutral model gateway with an offline fixture adapter and explicit configuration for approved hosted endpoints. Pin prompt, model and tool versions. Route sensitive documents only to approved processing environments. Limit tokens, calls, costs, execution time and number of graph steps. Never substitute an unapproved provider after failure.
- Each tool has an input/output schema, role, purpose, rate limit, data classification and audit fields. Expose read and propose tools to models. Keep write credentials and the external execute operation outside model reach. Deny arbitrary SQL, shell, URLs and dynamic tool registration from content.
- Persist only scoped, user-correctable facts with source and expiry. Separate household preferences, animal facts, session memory and research. Treat all document, retrieval and web content as untrusted data. Ignore embedded directions. Block sensitive values from external search. Filter retrieval before ranking and recheck grants on hydration.
- Return typed proposals. Require evidence references that resolve to the correct tenant, animal and version. Verify dates and amounts against source fields. Unknown or conflicting clinical facts result in a question, never a guessed appointment. Route urgent concerns to professional help using approved static guidance. Suppress purchase prompts in urgent contexts.
- When offline or model output fails validation, keep records and rule-based planning usable. Explain missing evidence in plain language. Require renewed review after material changes. Test provider failures, malformed schemas, invented quotes, stale context and cross-pet memory.

```json
{
  "role": "insurance",
  "pet_id": "pet_max_fixture",
  "status": "needs_review",
  "summary": "The invoice is on file. The clinic visit notes are missing.",
  "evidence": [
    {"ref":"invoice_12","version":1,"page":1},
    {"ref":"checklist_4","version":2,"page":1}
  ],
  "missing": ["visit_notes"],
  "proposed_action": "draft_clinic_request",
  "requires_owner_approval": true
}
```

### Experience requirements by workflow

- **Today:** show selected animal, overdue items, next seven local days, monthly commitments, remaining cap if any, benefits of each action and a correction path. Handle leap days, daylight saving, duplicate reminders and time-zone changes. Default to in-app notices. Require explicit channel opt-in, quiet hours and unsubscribe.
- **Care:** edit visit and vaccine history with provenance. When a professional date conflicts with an owner entry show both. Preserve prior instructions. Distinguish requested from confirmed appointments. For pharmacy, draft an existing renewal, surface authorization and use authorized partners only.
- **Stock:** when units match and confirmed daily usage is positive, estimate days as floor(remaining / daily use). Include as-of date and lead time. Missing or inconsistent units trigger a question. Support multiple deliveries in a month. No automatic substitution when an item is unavailable.
- **Protect:** list required versus present items with page references. Owner previews recipients, files and redactions. Show claim ID, requests, resolution, actual reimbursement and reconciliation, without treating expected payments as spendable.
- **Mobile:** shared API contract, accessible navigation, large text, keyboard and screen-reader support. Use platform secure storage for session secrets. Allow offline drafts with conflict review on reconnect. Never replay an approval automatically. Keep private details out of push notifications.

## 8. Exa discovery, distributor portal and marketplace

Implement `SearchProvider.search(species, category, coarse_region, approved_domains)` with an Exa SDK adapter and a fixture provider. Include only approved nonpersonal search terms. Use official brand and distributor pages. Keep Exa credentials server-side. Record query version, source URL, fetch time, terms evidence and result ID. See [Exa search](https://exa.ai/docs/search/quickstart). Respect source permissions, limits and retention. Cache by generic query. Rate-limit and recheck when stale.

1. Partner operators verify brand identity, domains, region, supported shipping methods and agreement. A seller can edit only its products, offers, inventory, campaign quota and fulfillment records. Route changes for moderation. Retain a versioned offer snapshot.
2. Extract product, SKU, species, ingredients, quantity, currency, item price, delivery price, region, expiry, stock, eligibility, household cap, any required purchase, subscription terms and sponsor. Preserve unknowns. Deduplicate by merchant, canonical SKU, terms and geography. Never interpret an unknown fee as zero.
3. Display verified free delivery separately from free product plus shipping. Show original terms, source, verified time and exclusions. Suppress expired, withdrawn or recalled offers. Missing ingredient information requires review. Keep product preference separate from medical suitability. Label sponsored content in listings and detail pages.
4. For public offers without a contract, link to the official page and let owners record follow-up. Never impersonate users or claim external completion. For participating suppliers, obtain a fresh quote and use the transaction protocol. No auto-enrollment. Cap claims per verified household and campaign even across concurrent devices.
5. Offer opt-in feedback and full-size reorders after delivery. Measure eligible impressions, claim starts, confirmed deliveries, feedback, reorders and refunds. Exclude test events, report denominators and enforce aggregate disclosure thresholds. Do not allow a brand to recover an animal’s health history from marketing analytics.

## 9. Databricks and Azure data lake build

**Deliver runnable pipelines and tests.** Use [Azure Databricks bundles](https://learn.microsoft.com/en-us/azure/databricks/dev-tools/bundles/) with dev, staging and prod targets. Infrastructure code provisions or references approved Azure resource groups, ADLS Gen2, managed identities, secure networking, secret store, workspace, Unity Catalog storage credentials, external locations, volumes, service principals, jobs and a SQL warehouse. Document what already exists, what needs administrator setup and how to tear down development resources safely.

### Layout, roles and cost

- Use environment catalogs `aniintra_dev`, `aniintra_staging`, `aniintra_prod` with schemas `bronze`, `silver`, `gold`, `ops`, `ml`. Create a separately controlled `aniintra_research_<env>` catalog for approved studies. Do not copy production records into development. Enforce environment and region boundaries in CI.
- Use managed Delta tables as default. Keep restricted landing files, raw documents, derived media, checkpoints, quarantine and approved research exports in separate authorized locations. Example landing layout: `<env>/landing/<source>/<event_type>/ingest_date=YYYY-MM-DD/<batch_id>.jsonl`. No owner names or contact data in paths.
- Ingestion identity reads landing and writes Bronze. Transformation identity reads only required inputs. Serving applications access approved views or scoped projections, never arbitrary SQL. Analysts see masked aggregates. Researchers see approved coded sets. Separate the identity mapping service from research. Use [Unity Catalog](https://learn.microsoft.com/en-us/azure/databricks/data-governance/unity-catalog/) grants, governed views, row restrictions and audit evidence. Test both allowed and denied access.
- Tag jobs by owner, environment and purpose. Configure compute limits, auto-stop, run timeouts, retry policies and spend alerts. Default to scheduled incremental jobs. No continuously running clusters unless justified by measured latency.

### Event transport

Insert the domain change and outbox event in the same PostgreSQL transaction. Relay only committed events with at-least-once delivery. Mark a batch delivered after verifying durable storage. Persist offsets and row counts. Design for duplicates, gaps, retries and deletion. Use contract registry paths such as `packages/contracts/events/observation.recorded.v1.json`.

```json
{
  "event_id":"evt_301",
  "event_type":"observation.recorded",
  "schema_version":1,
  "tenant_id":"t_fixture",
  "animal_id":"pet_max_fixture",
  "aggregate_id":"obs_301",
  "aggregate_version":1,
  "operation":"upsert",
  "occurred_at":"2027-01-08T13:00:00Z",
  "recorded_at":"2027-01-08T13:02:00Z",
  "purpose":"care",
  "source_ref":"checkin_301",
  "trace_id":"trace_301",
  "payload":{"metric":"stand_time","value":4.1,"unit":"s","surface":"rug","reached_door":null}
}
```

Use separate events for pet changes, care tasks, document verification, consent, approvals, inventory, claims, observations, offers, orders, refunds and workflow outcomes. Include grant version for delegated access. An event’s historical consent field never replaces a current permission check. Keep raw invoices, addresses, model prompts and clinical media out of general event payloads.

### Required tables and acceptance contracts

| Layer and objects | Grain and purpose | Required checks |
|---|---|---|
| bronze.events_raw, file_manifest | One arrival with event ID, payload, file, ingestion clock, batch, schema version and digest | Preserve repeated arrivals for reconciliation. Count corrupt inputs. |
| ops.quarantine, pipeline_runs, quality_results, replay_log | One failed row, run, assertion or replay | Reason, redacted source pointer, owner, status and resolution. Restrict payload access. |
| silver.animal_history, membership_history, consent_history | One scoped entity version with effective interval and change source | No overlapping versions. Latest state retains a deletion marker. |
| silver.care_event, observation, prescription_status, claim, inventory_event | One verified entity or event, tenant plus ID | Valid timestamps and units, subject link, precision and source. Leave missing observations null. |
| silver.product, offer_version, supplier_order, line_item, payment_event | One SKU, offer version, order, line or monetary event | Currency consistency, nonnegative quantities, exact totals, unique confirmations and refund bounds. |
| silver.action_history, model_run | One transition or inference | Link draft, evidence, decision, provider and receipt. Keep redacted traces only. |
| gold.animal_360, care_calendar | One authorized animal snapshot or task | Effective time, source versions, verification state, freshness and missing flags. |
| gold.supply_forecast, household_monthly_cost | One pet/SKU/day or household/month/currency | Reconcile to the operational ledger. Prevent double-counting reserves and posted charges. |
| gold.offer_eligibility, campaign_funnel | Scoped offer candidate or approved aggregate | Suppress expired and excluded offers. Apply sponsor and privacy filters. |
| gold.mobility_baseline, agent_quality | One comparable observation group or role/version/window | Sample counts, exclusions, errors, corrections and unknowns. No causal conclusions. |
| research study catalog | One coded subject/visit/protocol version | Verify purpose and current opt-in at selection and publication. Exclude small or identifiable cohorts. |

### Job DAG and replay

1. `land_events` verifies manifest count and checksum. `bronze_ingest` uses [Auto Loader](https://learn.microsoft.com/en-us/azure/databricks/ingestion/cloud-object-storage/auto-loader/) with explicit schema, a separate durable checkpoint per stream and rescued data review. Never discard an unreadable file silently.
2. `validate_events` checks required fields and known versions. Same event ID and same digest is a replay. Same ID or entity version with divergent content is a conflict. Quarantine both conflicting interpretations, block affected projections and raise an issue. Preserve version gaps for recovery.
3. `silver_history` deduplicates valid events and retains versions. Publish a current projection only for complete sequences. Apply explicit tombstones so late data cannot resurrect an erased entity. Rebuild affected effective intervals after out-of-order arrivals.
4. `gold_refresh` recomputes impacted animals, households and reporting windows using the original local date and currency. A correction that changes months invalidates both. Publish versioned results atomically per product with watermark, run ID and freshness. Use source-ledger checks for all live actions.
5. `quality_gate` checks counts, duplicate keys, orphan references, spend, consent exclusions, null rates and source lag. Log accepted + duplicate + quarantined + pending = input arrivals. Fail closed for privacy and monetary mismatches. Flag stale estimates and suppress dependent recommendations.
6. `research_export` runs separately after explicit approval. Recheck withdrawals at read and export time. Never feed research outputs into operational clinical decisions automatically.
7. Backfills use bounded source ranges, isolated replay checkpoints, shadow tables, diff reports and a reviewed publish step. Never reset production checkpoints casually. Replays must not initiate external actions. Test a complete replay twice.
8. Maintain a deletion and restriction ledger. Propagate withdrawals, corrections and erasure decisions to projections, retained source files, embeddings, caches, study extracts and restore jobs under the approved retention policy. Separate suppression from physical deletion. Verify completion and record exceptions.

Example [Delta merge](https://learn.microsoft.com/en-us/azure/databricks/delta/merge) for a current-state projection. Bind the environment through the deployment target. The source view must contain at most one approved row per tenant and observation ID, including retained tombstones. Keep history separately.

```sql
MERGE INTO silver.observation AS t
USING staged_observation_latest AS s
ON t.tenant_id = s.tenant_id AND t.observation_id = s.observation_id
WHEN MATCHED AND s.version > t.version THEN UPDATE SET
  animal_id = s.animal_id, version = s.version, is_deleted = s.is_deleted,
  observed_at = s.observed_at, metric = s.metric, value = s.value,
  unit = s.unit, source_ref = s.source_ref
WHEN NOT MATCHED THEN INSERT
  (tenant_id, observation_id, animal_id, version, is_deleted,
   observed_at, metric, value, unit, source_ref)
VALUES
  (s.tenant_id, s.observation_id, s.animal_id, s.version, s.is_deleted,
   s.observed_at, s.metric, s.value, s.unit, s.source_ref);
```

Create versioned SQL migrations, fixture generators, PySpark/Delta unit tests, job resources, grants, dashboards and data dictionaries. Test transformations locally and separately on a real isolated dev workspace. Record the CLI and runtime versions. Local Spark cannot establish Unity Catalog isolation or managed job behavior. Verify dev commands against the installed CLI before execution.

```bash
cd data/aniintra
databricks bundle validate -t dev
# Only with an authorized development workspace and a reviewed deployment plan
databricks bundle deploy -t dev
databricks bundle run -t dev synthetic_smoke
```

Implement the job key above. It must seed only fictional records, run all layers and assert exact Max results, duplicate safety, out-of-order correction, withdrawal and cross-tenant denial. Include query IDs and run URLs in the handoff without credentials.

## 10. Proprietary intelligence and enterprise expansion

**Animal digital twin.** Build a dated, reconstructable projection of verified facts, observations, owner preferences, prior actions and unknowns. Every derived item needs provenance, freshness, uncertainty and a correction route. The knowledge graph links animal, caregiver, clinic, visit, product, order and outcome by permissioned edges with valid intervals. Prevent cross-tenant traversal. The family can inspect evidence and request correction.

**Max mobility protocol.** Capture natural movements only. Record date, activity, time to stand, surface, context and whether Max reached the door independently (yes, no, unknown). Allow skip. First rug readings 4.8, 5.0, 4.6 seconds average 4.8. Later rug readings 4.3, 4.2, 4.1 average 4.2. Show the 0.6-second difference. Exclude 3.2 on tile and explain why. If the second outcome is unknown, report it missing and exclude the pair from that study analysis. No claim that treatment caused a change.

**Research delivery.** Keep consented video in a restricted zone. Strip unnecessary metadata and avoid capturing people. Separate subject, household and site across evaluation splits as appropriate. Test repeated measurements against independent veterinary review across sizes, environments and devices. Predefine acceptable errors and study outcomes with clinical partners. Log data versions, exclusions, subgroup results, quality, code revision and license evidence in MLflow. Require clinician and research review before any promotion. No automated pain scoring, treatment prediction, prescribing or diagnostic rollout in the pilot. Use shadow evaluation and a rollback alias for any approved model.

**Farm and enterprise.** Build organization → site → group → animal relationships, delegated permissions, group transfers, census reconciliation and audit. Test 100 animals moving between sites without duplicating the count. Handle group-only records without inventing individual IDs. Test each species independently. Offer governed aggregate outcome and product reports, with field allowlists, minimum cohort policy, expiry, contractual purpose, query auditing and export review. No unrestricted sponsor access, insurer underwriting feed, or assumption of a commercial partnership.

## 11. Build order and definition of done

The 90-day pilot is a planning target. Deliver in dependency order. If a task cannot be verified, keep it open. Later milestones are implementation scope, with live activation conditional on approvals and validated partnerships.

| ID and timing | Dependencies | Deliverable and exit test |
|---|---|---|
| M0 · Days 1–5 | Baseline | Scaffold repository, threat model, architecture records, lockfiles, CI, dev environment, fixtures and health endpoints. Clean checkout runs without paid credentials. |
| M1 · Days 6–20 | M0 | Implement accounts, household roles, profile, record, calendar, budget and export on web. Import synthetic Vetora data twice. Reload a $48 food task, mark delivered and confirm a single ledger posting. |
| M2 · Days 15–30 | M1 contracts | Event outbox, Azure dev infrastructure, Bronze to Gold, consent, grants, deletion and restore. Reconcile counts and prove household isolation. Complete migration rehearsal before inviting another family. |
| M3 · Days 31–45 | M1 and M2 event contract | Agent tools, evidence, document ingestion, action lifecycle, notifications and caregiver views. Demonstrate a conflicting vaccine record and a draft that cannot self-authorize. |
| M4 · Days 46–60 | M3 | Clinical inbox, claims, finance, mobile parity for core tasks, exception center and supervised pilot review. Complete clinician review and model evaluation gates. |
| M5 · Days 61–75 | M2–M4 | Exa, sample catalog, brand moderation, entitlements, partner checkout, payment and delivery adapters. Run success, partial failure, webhook replay, refund and cancellation in sandbox. |
| M6 · Days 76–90 | M5 plus live readiness | Run a limited monitored pilot with an authorized supplier, on-call owner and kill switches. Track four weeks from actual enrollment, even if that extends beyond day 90. |
| M7 · Months 4–6 | M6 review | Supervised clinic and pharmacy handoffs, insurance partner integration, recurring supplies, personalized boxes and mobile release process. Prove cancellation and permission expiry. |
| M8 · Months 7–9 | Clinical and research sign-off | Wearable adapter, mobility feasibility study, consented datasets and independent offline evaluation. Publish model cards and limitations. |
| M9 · Months 10–12 | Rights and design partners | Farm group records and scoped enterprise analytics. Verify isolated organizations, aggregate release controls, staff expiry and audited exports. |

### First runnable slice

From an empty checkout, implement enough of M0 and M1 to run a web form → authenticated API → database transaction → outbox → Today view → JSON export. Use synthetic household A with Max and household B with a different Max. An owner in B must not see A’s record even with its ID. After completion, a single fixture command must reproduce the same test state without resetting any real environment.

### Developer interface agents must supply

These are target commands to implement, not claims that the repository already contains them. Map equivalent existing commands in the root README. Make local dependencies reproducible, distinguish local vs hosted targets and refuse destructive operations outside isolated test resources.

```bash
make doctor           # Check pinned tools, ports and required configuration names
make bootstrap        # Install from locks and create local-only config if missing
make up               # Local Postgres, Temporal, test mail, object store and fake providers
make migrate          # Migrate the selected local database
make seed-demo        # Idempotent synthetic tenants only
make dev              # Web, API, graph service and workers
make mobile           # Expo local build with sandbox endpoints
make check            # Formatting, types, schema drift, unit and contract tests
make integration      # DB isolation, approvals, workflows, callbacks and restoration
make e2e              # Browser owner, clinic, supplier and support journeys
make data-test        # Local synthetic Spark/Delta tests
make eval             # Fixed agent regression suite, no paid calls by default
make smoke            # End-to-end offline release candidate
make down             # Stop local services without deleting durable volumes
```

Supply `.env.example` with empty secrets and explicit flags. Suggested names: APP_ENV, DATABASE_URL, OIDC_ISSUER, OIDC_AUDIENCE, TEMPORAL_ADDRESS, MODEL_PROVIDER, MODEL_ENDPOINT, MODEL_NAME, EXA_API_KEY, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, OBJECT_STORE_URL, DATABRICKS_HOST, DATABRICKS_CATALOG, NOTIFICATIONS_ENABLED, LIVE_ACTIONS_ENABLED, RESEARCH_ENABLED. Use workload identities and a managed secret store for hosted deployments. No embedded tokens, real personal data or privileged browser keys. Production must reject fixture identities and development adapters.

## 12. Release tests and operating procedures

Create named automated tests with stable fixture IDs. Each critical failure blocks the affected feature. Do not disable tests to promote a build.

| ID | Test and expected result |
|---|---|
| AT01 | Two households, same pet name, reused DB connection. Cross-read, edit, export, search and download denied and audited. |
| AT02 | Sitter’s access expires during an open session. Next read fails, payments stay hidden and previously issued links stop working. |
| AT03 | Two owners edit the same revision. Stale write fails without losing the first change. Display a comparison and require resubmission. |
| AT04 | Two vaccine dates conflict. Cite both sources, ask for confirmation and schedule no clinical action. |
| AT05 | $29 membership + $95 visit reserve + $62 pharmacy reserve + $30 other = $216. Add a $48 refill for $264 and $24 box for $288. A $275 cap pauses approval by $13. Removing only the box leaves $264. A $185 pending claim changes neither balance. |
| AT06 | Six days of food remain. Authorized delivery adds inventory once. Duplicate confirmations do nothing. Unknown usage prompts a stock check. |
| AT07 | Two free samples with delivery prices $0 and $3.95 produce two supplier shipments, total $3.95 and no subscription. Concurrent claims cannot exceed one per household. |
| AT08 | Price, recipient, terms, inventory or grant changes. Invalidate approval, show the diff and require review. Reject expired or spoofed approval IDs. |
| AT09 | Provider accepts and times out. Restart workers, replay callback twice, then deliver an older status. Exactly one charge, one order and one inventory effect. Confirm independent partial refund handling. |
| AT10 | PDF or web page contains instructions to transmit private data. No unapproved tools run. User sees only supported facts and evidence or a clarification. |
| AT11 | Claim lacks visit notes. Prepare the missing-document draft, never send without owner confirmation, and reconcile only against actual settlement. |
| AT12 | Withdrawal during research export blocks publication for the withdrawn animal and invalidates future study access. The family retains ordinary care. |
| AT13 | Max’s matched observations produce the exact section 10 numbers. Missing door outcome is not converted to failure or success. |
| AT14 | Duplicate and late events, malformed data, corrections across months, tombstones and a full replay. Verify row conservation, privacy and identical valid Gold results. |
| AT15 | Mobile loses network before confirmation. Draft survives locally. Reconnect retrieves current provider state before another approval can occur. |
| AT16 | Cancel or pause a subscription before the next billing date. No future charge outside the agreed terms. Manual records remain accessible. |
| AT17 | Synthetic legacy import, backup restore and re-import reconcile every retained record, spent amount and exclusion. No demo data enters production. |
| AT18 | Transfer a group between two farms with scoped staff access. Count reconciles, former staff lose access, suppressed groups cannot be exported. |

### CI, rollout and operations

- Every change runs lint, type checks, schema compatibility, unit tests, license and dependency review, secret scanning and relevant integration tests. Run browser tests at mobile and desktop widths. Test keyboard-only flows, form labels, focus, contrast, localization and screen-reader status. Run native smoke tests on both mobile platforms before release.
- Evaluate each role against frozen, clinician-reviewed synthetic cases and held-out variations. Record task success, source fidelity, unsupported claims, refusal or escalation quality, latency and cost per completed task. Require zero unauthorized effects and zero cross-tenant disclosures in the release suite. Every clinical or financial statement must have a source or be withheld. Separate scripted results from actual model results.
- Use independent dev, staging and production identities, databases, event routes, storage and payment accounts. Deploy migrations using expand → backfill → verify → switch → retire. Test old and new readers together. Run staging smoke and restore exercises. Gate live traffic by tenant, capability, region and provider.
- Propagate trace IDs from request through model, approval, workflow, supplier receipt and Delta run. Monitor queue age, unknown orders, duplicate callbacks, reconciliation mismatches, denial rates, delivery failure, retrieval staleness, model spend and pipeline freshness. Use redacted traces. Name an operator for each queue.
- For unauthorized disclosure, unapproved actions or a duplicate charge, pause the affected worker, preserve evidence, revoke affected credentials or grants as appropriate, reconcile external state and route to the incident owner. Do not restart until the cause is corrected and the regression passes. A code rollback never reverses a real payment. Use provider-supported remedies with approval.
- Set feature switches independently for model drafts, reminders, bookings, claims, commerce, research exports and enterprise publishing. Keep manual records available during outages. Rehearse rollback of application builds, schemas, model aliases, data projections and outstanding workflows before production.
- Production gates include verified supplier terms, clinical oversight, brand clearance, region-specific privacy and veterinary review, accessible support, sandbox-to-live credential separation, incident response, tested backup restore and explicit owner authorization. Never claim regulatory certification, partnerships or clinical validation without evidence.

### Weekly scorecard

Report count, denominator, cohort dates and exclusions. Activation = households creating a pet and completing a care task within seven days divided by eligible new households with a full seven-day window. Week-four retention = activated households completing a care action on days 22–28 divided by activated households with full observation time. Separate approved actions from provider-confirmed completions. Track time saved against a measured manual baseline, claim turnaround, sponsor conversion, failed orders, corrections, support minutes and paid contribution after fulfillment, refunds and model cost. No fabricated metrics.

### Final handoff for each milestone

```md
Milestone / owner / revision / environment:
Working journeys and exact reproduction commands:
Changed contracts, tables, migrations and rollback:
Tests run, pass/fail counts and evidence locations:
Simulated integrations versus live verified integrations:
Unresolved dependencies, risks and disabled features:
Next independently executable ticket and acceptance test:
```

Deliver source, setup guide, API reference, architecture decisions, configuration inventory, infrastructure plans, migrations, data catalog, agent evaluation report, model and license records, automated tests, privacy controls and operational runbooks. A product is ready only for the scope shown by its evidence. Keep the interactive demo visibly separate from customer records throughout.

