# M2 development runbook

## Reproduce offline

From the repository root use `make bootstrap`, `make data-test`, then `make lake-demo`. Each demo creates a private, disposable .local/lake-* directory with its own SQLite database, four synthetic landing files and six Delta tables. Expect three animals, a $48 plan and zero posted spend. The integration test separately completes a $48 task, replays all inputs, writes Delta twice and verifies $48 posted once. Remove only the generated demo directory after inspection.

The API commits a versioned outbox snapshot with every pet or task change. No names or notes are projected. Local relay reads by tenant, writes one checksummed JSON envelope per immutable ID, syncs, verifies and records its receipt. It expects a single writer and new revision-2 events. Legacy reference-only events stop processing until a reviewed backfill is available.

| Table | Grain and checks |
|---|---|
| bronze.events_raw | One canonical JSON body and SHA-256 per arrival including replays |
| silver.history | One deduplicated event per complete tenant, entity and version sequence |
| ops.quality | Arrival, accepted, duplicate, pending and quarantine counts per refresh |
| gold.animal_360 | Latest species, estimated age, cap in cents and version by household and animal |
| gold.care_calendar | Latest task, local due date, completion and USD cents by animal |
| gold.household_monthly_cost | Planned and spent cents by tenant and local due month, excluding claims |

The shared Python projector is bounded to 10,000 inputs. Conflicts and gaps suppress Gold. Tombstones suppress an animal from current views even after replay. This does not physically erase retained history. This is a synthetic full refresh with independent table writes. Do not use results for authorization or spending.

## Azure development only

No cloud state or credentials are supplied. Use an approved disposable subscription, a secured state backend, registered Azure resource providers and an authorized infrastructure identity. Review the region, storage firewall and trusted services exception, workspace network access, metastore placement, compute cost limits and budget alerts before provisioning. The default region is eastus2. The premium workspace can incur charges. Do not apply in a shared or production subscription.

1. In infra/dev run `terraform init`, `terraform validate` and `terraform plan -var dev_subscription_id=YOUR_DEV_SUBSCRIPTION -var suffix=UNIQUE_SUFFIX`. The plan requests a separate resource group, HNS storage, private landing container, Databricks workspace and managed identity with container-scoped access. Apply only a reviewed development plan.
2. Attach the workspace to a development Unity Catalog metastore with managed storage. In Catalog Explorer create a storage credential with the connector_id output, then an external location using landing_uri. Validate connectivity from the selected serverless compute. Configure managed private endpoints or approved network connectivity if needed. Keep default deny.
3. Create aniintra_dev and schemas bronze, silver, gold and ops. Create an external volume aniintra_dev.bronze.landing under the external location, using a dedicated child directory. Restrict use to a dedicated synthetic job principal. Grant USE CATALOG, USE SCHEMA and CREATE TABLE on these schemas plus READ VOLUME and WRITE VOLUME on landing. The job identity must own the synthetic tables it rewrites. No serving, analyst or research grants.
4. Authenticate the Databricks CLI to this specific development workspace as the job identity. In data/aniintra run `databricks bundle validate -t dev`, then after review `databricks bundle deploy -t dev` and `databricks bundle run -t dev synthetic_smoke`. Record workspace, run URL, job identity, runtime, table versions and query IDs. Check denial with an unrelated principal. The free target is a separate personal lab.
5. The job generates its own fictional events on the ADLS volume, checks the manifest, runs the shared replay cases, writes managed Delta tables prefixed synthetic_ and asserts the results after reversed input. It never connects to a live household. The local relay and hosted notebook are separate tests. Continuous cloud delivery, Auto Loader, environment isolation, consent withdrawal, deletion propagation, grants testing and restore on Azure remain open.
6. For rollback stop the job and inspect the last table versions. Use `databricks bundle destroy -t dev` only for this deployment. Remove the dedicated test tables, synthetic files and volume, then the location and credential after confirming no dependents. Review `terraform plan -destroy` against the dedicated state before any teardown. Preserve required audit evidence.

## Databricks Free Edition

For a personal non-commercial exercise, import [FreeEdition.ipynb](FreeEdition.ipynb) into a Free Edition workspace and run all cells on serverless. No Azure setup, cloud storage credentials or packages are required. The notebook uses only synthetic fixtures and creates a fresh aniintra_lab_* schema in the current writable catalog. Expect five arrivals, one duplicate, two animals and USD 48 spent once. Inspect or remove that specific schema via Catalog Explorer when finished. There is no schedule or external data connection.

Optional CLI workflow with a profile authenticated to Free Edition only, from this directory, is `databricks bundle validate -t free`, `databricks bundle deploy -t free`, then `databricks bundle run -t free free_lab`. Regenerate from the repository root with `.venv/bin/python -m scripts.free_notebook` when the shared pipeline changes.
